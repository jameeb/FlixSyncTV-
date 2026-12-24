"""CreatorOne microVMs: small isolated Linux machines on Firecracker (Apache-2.0), for the dashboard.

Each microVM is one Firecracker process started through Firecracker's jailer: its own
chroot, its own user id, its own cgroup with hard CPU and memory caps. It has its own
disk file, its own tap network device on its own /30 subnet, and no route anywhere:
microVMs cannot reach each other, the host or the internet. What a microVM may reach
is set per microVM as a policy, and the manager forwards only those ports, only to
the CreatorOne services named in the policy:

  git   CreatorOne Git (Gitea) on the microVM's gateway address, port 3000
  ai    the local AI models (Ollama) on the gateway address, port 11434

Firecracker needs Linux with KVM. It does not run on Windows itself; on a Windows
machine it runs inside the CreatorOne Linux engine (WSL2 with nested virtualization)
when the CPU and Windows allow that, otherwise on a Linux server.

The guest is Firecracker's own CI image (Ubuntu 24.04, pinned and hash-checked) with
the manager's SSH key added. The manager runs commands in a guest over SSH on the
private tap link only.

Python standard library only. Environment:
  C1_FC_STATE          /state                  disks, snapshots, images, jail
  C1_FC_MEM_GB         4                       RAM all microVMs together may use (hard cap)
  C1_FC_CPUS           2                       host cores they may use; vCPUs may be shared 2x
  C1_FC_PORT           8096
  C1_SECRETS           /run/secrets            (fc_manager_token, riscv_lab_git_token)
  C1_GIT               gitea:3000
  C1_AI                ollama:11434
"""
import hashlib
import hmac
import http.client
import json
import os
import re
import secrets
import shutil
import signal
import socket
import subprocess
import threading
import time
import traceback
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENV = os.environ.get
STATE = ENV("C1_FC_STATE", "/state")
MEM_GB = float(ENV("C1_FC_MEM_GB", "4"))
CPUS = float(ENV("C1_FC_CPUS", "2"))
OVERCOMMIT = float(ENV("C1_FC_CPU_OVERCOMMIT", "2"))
SECRETS = ENV("C1_SECRETS", "/run/secrets")
FC_BIN, JAILER = "/usr/local/bin/firecracker", "/usr/local/bin/jailer"
JAIL = os.path.join(STATE, "jail")              # same filesystem as the disks, so files can be hard-linked in
IMAGES = os.path.join(STATE, "images")
VMS = os.path.join(STATE, "vms")
DBF = os.path.join(STATE, "vms.json")
KEY = os.path.join(STATE, "ssh", "id_ed25519")
FC_UID = 1500                                   # Firecracker runs as this user inside its jail
CG_PARENT = "c1fc"
CGV = "2" if os.path.exists("/sys/fs/cgroup/cgroup.controllers") else "1"
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,19}$")
SERVICES = {"git": ("git", ENV("C1_GIT", "gitea:3000"), 3000), "ai": ("ai", ENV("C1_AI", "ollama:11434"), 11434)}
LOCK = threading.RLock()
PROCS, FWD = {}, {}

# Firecracker's CI guest images, pinned (listing firecracker-ci/20261223-b7cee793f541-0, checked Dec 24 2026)
S3 = "https://s3.amazonaws.com/spec.ccfc.min/firecracker-ci/20261223-b7cee793f541-0/x86_64/"
GUEST = {"kernel": ("vmlinux-6.1.188", "9cb9fd35172f639bbdf0ccde6274e0a13175efb8278117fc5d1b0db1f039afef"),
         "rootfs": ("ubuntu-24.04.squashfs", "8176fc807d512b90380c822462141a04f87177c2d6ffb450a6c7805a4f09a06c")}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def sh(cmd, check=True, timeout=600, **kw):
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, **kw)
    if check and p.returncode:
        raise RuntimeError("%s: %s" % (" ".join(cmd), (p.stderr or p.stdout)[-400:]))
    return p


def db():
    return json.load(open(DBF)) if os.path.exists(DBF) else {}


def save_db(d):
    tmp = DBF + ".tmp"
    json.dump(d, open(tmp, "w"), indent=1)
    os.replace(tmp, DBF)


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ host setup
def setup_host():
    for d in (JAIL, IMAGES, VMS, os.path.dirname(KEY)):
        os.makedirs(d, exist_ok=True)
    if not os.path.exists(KEY):
        sh(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", KEY])
    # cgroup v2 inside the container: move ourselves to a leaf so the jailer may create microVM cgroups
    root = "/sys/fs/cgroup"
    if CGV == "1":
        log("cgroup v1 host")
        root = None
    try:
        if root is None:
            raise OSError("v1: the jailer makes its own cgroups")
        os.makedirs(os.path.join(root, "manager"), exist_ok=True)
        for pid in open(os.path.join(root, "cgroup.procs")).read().split():
            try:
                open(os.path.join(root, "manager", "cgroup.procs"), "w").write(pid)
            except OSError:
                pass
        open(os.path.join(root, "cgroup.subtree_control"), "w").write("+cpu +memory +pids")
        os.makedirs(os.path.join(root, CG_PARENT), exist_ok=True)
        open(os.path.join(root, CG_PARENT, "cgroup.subtree_control"), "w").write("+cpu +memory +pids")
    except OSError as e:
        log("cgroup setup:", e)
    open("/proc/sys/net/ipv4/ip_forward", "w").write("0")     # microVM traffic is never routed
    # from the microVM side, only the forwarded service ports answer; the manager's API and anything
    # else on this container are closed to microVMs
    rules = [["-A", "INPUT", "-i", "c1fc+", "-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"],
             ["-A", "INPUT", "-i", "c1fc+", "-p", "tcp", "-m", "multiport", "--dports",
              ",".join(str(v[2]) for v in SERVICES.values()), "-j", "ACCEPT"],
             ["-A", "INPUT", "-i", "c1fc+", "-j", "DROP"]]
    sh(["iptables", "-F", "INPUT"], check=False)
    for r in rules:
        sh(["iptables"] + r)


IMG_LOCK = threading.Lock()


def ensure_images():
    """Download the pinned guest kernel and image once, check their hashes, build the base disk."""
    with IMG_LOCK:          # the start-up download and a first create can come at the same time
        return _ensure_images()


def _ensure_images():
    base = os.path.join(IMAGES, "base.ext4")
    kern = os.path.join(IMAGES, GUEST["kernel"][0])
    for k, (fname, digest) in GUEST.items():
        p = os.path.join(IMAGES, fname)
        if os.path.exists(p) and sha256(p) == digest:
            continue
        log("downloading", fname)
        urllib.request.urlretrieve(S3 + fname, p + ".part")
        if sha256(p + ".part") != digest:
            os.remove(p + ".part")
            raise RuntimeError("hash mismatch for " + fname)
        os.replace(p + ".part", p)
    pub = open(KEY + ".pub").read()
    marker = os.path.join(IMAGES, "base.key")
    if not os.path.exists(base) or not os.path.exists(marker) or open(marker).read() != pub:
        work = os.path.join(IMAGES, "root")
        shutil.rmtree(work, ignore_errors=True)
        sh(["unsquashfs", "-q", "-d", work, os.path.join(IMAGES, GUEST["rootfs"][0])])
        os.makedirs(os.path.join(work, "root", ".ssh"), mode=0o700, exist_ok=True)
        open(os.path.join(work, "root", ".ssh", "authorized_keys"), "w").write(pub)
        os.chmod(os.path.join(work, "root", ".ssh", "authorized_keys"), 0o600)
        open(os.path.join(work, "etc", "hostname"), "w").write("c1-microvm\n")
        open(os.path.join(work, "etc", "c1-microvm"), "w").write("CreatorOne microVM\n")
        sh(["truncate", "-s", "2G", base + ".part"])
        sh(["mkfs.ext4", "-q", "-d", work, "-F", base + ".part"])
        os.replace(base + ".part", base)
        open(marker, "w").write(pub)
        shutil.rmtree(work, ignore_errors=True)
    return kern, base


# ------------------------------------------------------------------ Firecracker API over its unix socket
class UConn(http.client.HTTPConnection):
    def __init__(self, path, timeout=30):
        super().__init__("localhost", timeout=timeout)
        self.path_ = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path_)


def fc(name, method, path, body=None, timeout=60):
    c = UConn(os.path.join(jail_root(name), "run", "fc.sock"), timeout)
    c.request(method, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
    r = c.getresponse()
    t = r.read()
    if r.status >= 300:
        raise RuntimeError("firecracker %s %s: %s %s" % (method, path, r.status, t[:300]))
    return json.loads(t) if t.strip() else None


def jail_dir(name):
    return os.path.join(JAIL, "firecracker", "c1-" + name)


def jail_root(name):
    return os.path.join(jail_dir(name), "root")


def vm_dir(name):
    return os.path.join(VMS, name)


def addr(rec):
    i = rec["slot"]
    return "172.16.%d.1" % i, "172.16.%d.2" % i, "06:00:AC:10:%02X:02" % i, "c1fc%d" % i


# ------------------------------------------------------------------ network: one tap per microVM, ports forwarded by policy
def tap_up(rec):
    gw, _, _, tap = addr(rec)
    sh(["ip", "link", "del", tap], check=False)
    sh(["ip", "tuntap", "add", "dev", tap, "mode", "tap", "user", str(FC_UID)])
    sh(["ip", "addr", "add", gw + "/30", "dev", tap])
    sh(["ip", "link", "set", tap, "up"])


def tap_down(rec):
    sh(["ip", "link", "del", addr(rec)[3]], check=False)


class Forward(threading.Thread):
    """Listens on the microVM's gateway address and passes one service's port through."""
    def __init__(self, bind, port, target):
        super().__init__(daemon=True)
        self.bind, self.port, self.target, self.stop_ = bind, port, target, False
        self.s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        for i in range(50):                 # the previous listener on this address may still be closing
            try:
                self.s.bind((bind, port))
                break
            except OSError:
                if i == 49:
                    raise
                time.sleep(0.1)
        self.s.listen(16)
        self.s.settimeout(1)

    def run(self):
        while not self.stop_:
            try:
                c, _ = self.s.accept()
            except socket.timeout:
                continue
            except OSError:
                break
            threading.Thread(target=self.pipe, args=(c,), daemon=True).start()
        self.s.close()

    def pipe(self, c):
        h, p = self.target.rsplit(":", 1)
        try:
            u = socket.create_connection((h, int(p)), timeout=10)
        except OSError:
            c.close()
            return
        def one(a, b):
            try:
                while True:
                    d = a.recv(65536)
                    if not d:
                        break
                    b.sendall(d)
            except OSError:
                pass
            finally:
                for s in (a, b):
                    try:
                        s.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
        t = threading.Thread(target=one, args=(u, c), daemon=True)
        t.start()
        one(c, u)
        t.join(5)
        c.close(); u.close()


def forwards_up(rec):
    forwards_down(rec["name"])
    gw = addr(rec)[0]
    FWD[rec["name"]] = []
    for p in rec.get("policy", []):
        _, target, port = SERVICES[p]
        f = Forward(gw, port, target)
        f.start()
        FWD[rec["name"]].append(f)


def forwards_down(name):
    fs = FWD.pop(name, [])
    for f in fs:
        f.stop_ = True
        try:
            f.s.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
    for f in fs:
        f.join(3)


# ------------------------------------------------------------------ capacity: RAM never overbooked
def used(skip=None):
    m = c = 0
    for n, r in db().items():
        if n != skip and running(n):
            m += r["mem_mb"] + 64          # Firecracker's own memory per microVM (measured well under 64 MB)
            c += r["vcpus"]
    return m, c


def fits(rec):
    m, c = used(rec["name"])
    if m + rec["mem_mb"] + 64 > MEM_GB * 1024:
        return "not enough RAM for microVMs: %d MB in use of %d MB" % (m, MEM_GB * 1024)
    if c + rec["vcpus"] > CPUS * OVERCOMMIT:
        return "not enough CPU for microVMs: %d vCPUs in use of %g" % (c, CPUS * OVERCOMMIT)
    return None


def running(name):
    p = PROCS.get(name)
    return p is not None and p.poll() is None


# ------------------------------------------------------------------ lifecycle
def spawn(rec, config=True):
    name = rec["name"]
    kern, _ = ensure_images()
    shutil.rmtree(jail_dir(name), ignore_errors=True)
    root = jail_root(name)
    os.makedirs(os.path.join(root, "run"), exist_ok=True)
    os.link(kern, os.path.join(root, "vmlinux"))
    os.link(os.path.join(vm_dir(name), "rootfs.ext4"), os.path.join(root, "rootfs.ext4"))
    for f in ("rootfs.ext4",):
        os.chown(os.path.join(root, f), FC_UID, FC_UID)
    os.chown(os.path.join(root, "run"), FC_UID, FC_UID)
    _, _, mac, tap = addr(rec)
    tap_up(rec)
    args = []
    if config:
        cfg = {"boot-source": {"kernel_image_path": "vmlinux", "boot_args": "console=ttyS0 reboot=k panic=1 pci=off quiet"},
               "drives": [{"drive_id": "rootfs", "path_on_host": "rootfs.ext4", "is_root_device": True, "is_read_only": False}],
               "network-interfaces": [{"iface_id": "eth0", "guest_mac": mac, "host_dev_name": tap}],
               "machine-config": {"vcpu_count": rec["vcpus"], "mem_size_mib": rec["mem_mb"], "smt": False}}
        open(os.path.join(root, "vm.json"), "w").write(json.dumps(cfg))
        os.chown(os.path.join(root, "vm.json"), FC_UID, FC_UID)
        args = ["--config-file", "vm.json"]
    if CGV == "2":
        cg = ["--cgroup", "memory.max=%d" % ((rec["mem_mb"] + 64) * 2**20),
              "--cgroup", "cpu.max=%d 100000" % (rec["vcpus"] * 100000), "--cgroup", "pids.max=64"]
    else:   # hosts still on cgroup v1 (some WSL2 setups)
        cg = ["--cgroup", "memory.limit_in_bytes=%d" % ((rec["mem_mb"] + 64) * 2**20),
              "--cgroup", "cpu.cfs_period_us=100000", "--cgroup", "cpu.cfs_quota_us=%d" % (rec["vcpus"] * 100000),
              "--cgroup", "pids.max=64"]
    cmd = [JAILER, "--id", "c1-" + name, "--exec-file", FC_BIN, "--uid", str(FC_UID), "--gid", str(FC_UID),
           "--chroot-base-dir", JAIL, "--cgroup-version", CGV, "--parent-cgroup", CG_PARENT] + cg + \
          ["--", "--api-sock", "/run/fc.sock"] + args
    con = open(os.path.join(vm_dir(name), "console.log"), "ab")
    con.write(("\n==== start %s\n" % time.strftime("%Y-%m-%d %H:%M:%S")).encode())
    con.flush()
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=con, stderr=subprocess.STDOUT, start_new_session=True)
    PROCS[name] = p
    sock = os.path.join(root, "run", "fc.sock")
    for _ in range(100):
        if os.path.exists(sock) or p.poll() is not None:
            break
        time.sleep(0.05)
    if p.poll() is not None:
        raise RuntimeError("firecracker exited: " + tail(name, 15))
    forwards_up(rec)
    return p


def ssh(rec, command, timeout=120):
    _, ip, _, _ = addr(rec)
    return subprocess.run(["ssh", "-i", KEY, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null",
                           "-o", "ConnectTimeout=3", "-o", "LogLevel=ERROR", "-o", "BatchMode=yes", "root@" + ip, command],
                          capture_output=True, text=True, timeout=timeout)


def wait_ssh(rec, timeout=90):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if not running(rec["name"]):
            return None
        try:
            if ssh(rec, "true", 10).returncode == 0:
                return round(time.time() - t0, 2)
        except subprocess.TimeoutExpired:
            pass
        time.sleep(0.2)
    return None


def start(name, by=""):
    with LOCK:
        d = db()
        rec = d[name]
        if running(name):
            return 200, {"ok": True, "already": True}
        why = fits(rec)
        if why:
            return 409, {"error": why}
        t0 = time.time()
        spawn(rec)
        rec["desired"] = "running"
        save_db(d)
    up = wait_ssh(rec)
    total = round(time.time() - t0, 2)
    audit(by, "start", name, {"ready_s": total})
    return (200 if up is not None else 500), {"ok": up is not None, "ready_s": total, "error": None if up is not None else tail(name, 20)}


def stop(name, by="", desired="stopped"):
    with LOCK:
        d = db()
        rec = d[name]
        p = PROCS.get(name)
        if p and p.poll() is None:
            try:
                fc(name, "PUT", "/actions", {"action_type": "SendCtrlAltDel"}, 5)
            except Exception:
                pass
            try:
                p.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait(5)
        PROCS.pop(name, None)
        forwards_down(name)
        tap_down(rec)
        shutil.rmtree(jail_dir(name), ignore_errors=True)
        if desired:
            rec["desired"] = desired
            save_db(d)
    audit(by, "stop", name, {})
    return 200, {"ok": True}


def create(b):
    name = str(b.get("name", ""))
    if not NAME_RE.match(name):
        return 400, {"error": "name: 2-20 lower-case letters, digits or dashes, starting with a letter"}
    vcpus, mem, disk = int(b.get("vcpus", 1)), int(b.get("mem_mb", 512)), int(b.get("disk_gb", 2))
    policy = sorted(set(b.get("policy") or []))
    if not (1 <= vcpus <= 8 and 128 <= mem <= 16384 and 1 <= disk <= 64) or any(p not in SERVICES for p in policy):
        return 400, {"error": "1-8 vCPUs, 128-16384 MB, 1-64 GB disk; policy may hold git and ai"}
    with LOCK:
        d = db()
        if name in d:
            return 409, {"error": "a microVM with that name exists"}
        slots = {r["slot"] for r in d.values()}
        slot = next(i for i in range(1, 250) if i not in slots)
        _, base = ensure_images()
        os.makedirs(vm_dir(name), exist_ok=True)
        dst = os.path.join(vm_dir(name), "rootfs.ext4")
        sh(["cp", "--sparse=always", base, dst])
        if disk > 2:
            sh(["truncate", "-s", "%dG" % disk, dst])
            sh(["e2fsck", "-fy", dst], check=False)
            sh(["resize2fs", dst])
        rec = {"name": name, "slot": slot, "vcpus": vcpus, "mem_mb": mem, "disk_gb": disk, "policy": policy,
               "created": int(time.time()), "by": str(b.get("by", ""))[:64], "desired": "stopped"}
        d[name] = rec
        save_db(d)
    audit(rec["by"], "create", name, {k: rec[k] for k in ("vcpus", "mem_mb", "disk_gb", "policy")})
    if b.get("start", True):
        return start(name, rec["by"])
    return 200, {"ok": True}


def delete(name, by=""):
    stop(name, by, desired=None)
    with LOCK:
        d = db()
        d.pop(name, None)
        save_db(d)
        shutil.rmtree(vm_dir(name), ignore_errors=True)
    audit(by, "delete", name, {})
    return 200, {"ok": True}


def set_policy(name, b):
    pol = sorted(set(b.get("policy") or []))
    if any(p not in SERVICES for p in pol):
        return 400, {"error": "policy may hold git and ai"}
    with LOCK:
        d = db()
        d[name]["policy"] = pol
        save_db(d)
        if running(name):
            forwards_up(d[name])
    audit(b.get("by", ""), "policy", name, {"policy": pol})
    return 200, {"ok": True, "policy": pol}


# ------------------------------------------------------------------ snapshots
def snapshot(name, b):
    tag = time.strftime("%Y%m%dT%H%M%S")
    sdir = os.path.join(vm_dir(name), "snapshots", tag)
    os.makedirs(sdir)
    t0 = time.time()
    with LOCK:
        if not running(name):
            shutil.rmtree(sdir)
            return 409, {"error": "start the microVM first"}
        fc(name, "PATCH", "/vm", {"state": "Paused"})
        try:
            fc(name, "PUT", "/snapshot/create", {"snapshot_type": "Full", "snapshot_path": "snap.vmstate", "mem_file_path": "snap.mem"}, 300)
            sh(["cp", "--sparse=always", os.path.join(vm_dir(name), "rootfs.ext4"), os.path.join(sdir, "rootfs.ext4")])
        finally:
            fc(name, "PATCH", "/vm", {"state": "Resumed"})
        for f in ("snap.vmstate", "snap.mem"):
            shutil.move(os.path.join(jail_root(name), f), os.path.join(sdir, f))
    took = round(time.time() - t0, 2)
    size = sum(os.stat(os.path.join(sdir, f)).st_blocks * 512 for f in os.listdir(sdir)) // 2**20
    audit(b.get("by", ""), "snapshot", name, {"snapshot": tag, "s": took})
    return 200, {"ok": True, "snapshot": tag, "took_s": took, "size_mb": size}


def restore(name, b):
    tag = str(b.get("snapshot", ""))
    sdir = os.path.join(vm_dir(name), "snapshots", tag)
    if not re.match(r"^\d{8}T\d{6}$", tag) or not os.path.isdir(sdir):
        return 404, {"error": "no such snapshot"}
    LOCK.acquire()
    try:
        return _restore(name, b, tag, sdir)
    finally:
        LOCK.release()


def _restore(name, b, tag, sdir):
    stop(name, b.get("by", ""), desired=None)
    t0 = time.time()
    if True:
        rec = db()[name]
        why = fits(rec)
        if why:
            return 409, {"error": why}
        sh(["cp", "--sparse=always", os.path.join(sdir, "rootfs.ext4"), os.path.join(vm_dir(name), "rootfs.ext4")])
        spawn(rec, config=False)
        root = jail_root(name)
        for f in ("snap.vmstate", "snap.mem"):
            os.link(os.path.join(sdir, f), os.path.join(root, f))
            os.chown(os.path.join(root, f), FC_UID, FC_UID)
        fc(name, "PUT", "/snapshot/load", {"snapshot_path": "snap.vmstate", "mem_backend": {"backend_type": "File", "backend_path": "snap.mem"},
                                           "resume_vm": True}, 300)
        d = db()
        d[name]["desired"] = "running"
        save_db(d)
    took = round(time.time() - t0, 2)
    up = wait_ssh(rec, 30)
    audit(b.get("by", ""), "restore", name, {"snapshot": tag, "s": took})
    return 200, {"ok": up is not None, "restore_s": took, "reachable_after_s": up}


def snapshots(name):
    sd = os.path.join(vm_dir(name), "snapshots")
    return sorted(os.listdir(sd)) if os.path.isdir(sd) else []


# ------------------------------------------------------------------ work inside a microVM
def exec_(name, b):
    rec = db()[name]
    if not running(name):
        return 409, {"error": "not running"}
    t0 = time.time()
    try:
        p = ssh(rec, str(b.get("command", "true"))[:4000], int(b.get("timeout", 120)))
    except subprocess.TimeoutExpired:
        return 200, {"rc": None, "error": "timed out"}
    audit(b.get("by", ""), "exec", name, {"rc": p.returncode})
    return 200, {"rc": p.returncode, "stdout": p.stdout[-8000:], "stderr": p.stderr[-2000:], "s": round(time.time() - t0, 2)}


RV_JOB = r'''
set -e
rm -rf /tmp/c1rv && mkdir -p /tmp/c1rv && cd /tmp/c1rv
curl -fsS -H "Authorization: token $T" "http://%(gw)s:3000/api/v1/repos/creatorone/c1-rv32i/archive/%(ref)s.tar.gz" -o src.tgz
tar xzf src.tgz && cd c1-rv32i
python3 - <<'PY'
import hashlib, json, sys, time
sys.path.insert(0, "tools"); import rv32i as r
t0 = time.time(); h = hashlib.sha256(); n = 0; ok = True
progs = list(r.directed().items()) + [("random-%%d" %% s, r.random_prog(s)) for s in range(%(n)d)]
for name, prog in progs:
    x, sig, steps = r.iss([r.enc(i) for i in r.based(prog)])
    if name == "sum-1-to-9": ok = ok and x[14] == 45
    h.update(json.dumps([name, x, sig]).encode()); n += 1
print(json.dumps({"programs": n, "sha256": h.hexdigest(), "sum_1_to_9_ok": ok, "s": round(time.time() - t0, 2)}))
PY
'''


def riscv_job(name, b):
    """Runs our RISC-V core's reference model on its own tests inside the microVM, with the code
    fetched from CreatorOne Git through the microVM's git policy (read-only token, lab account)."""
    rec = db()[name]
    if "git" not in rec.get("policy", []):
        return 409, {"error": "this microVM has no git access in its policy"}
    tok = open(os.path.join(SECRETS, "riscv_lab_git_token")).read().strip()
    gw = addr(rec)[0]
    n = max(0, min(5000, int(b.get("random", 1000))))
    ref = str(b.get("ref", "main"))
    if not re.match(r"^[A-Za-z0-9._/-]{1,80}$", ref):
        return 400, {"error": "bad ref"}
    t0 = time.time()
    p = subprocess.run(
        ["ssh", "-i", KEY, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null", "-o", "LogLevel=ERROR",
         "-o", "BatchMode=yes", "root@" + addr(rec)[1], "T='%s' bash -s" % tok],
        input=RV_JOB % {"gw": gw, "ref": ref, "n": n}, capture_output=True, text=True, timeout=900)
    try:
        res = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        return 200, {"ok": False, "rc": p.returncode, "error": (p.stderr or p.stdout)[-600:]}
    res.update({"ok": p.returncode == 0, "total_s": round(time.time() - t0, 2)})
    audit(b.get("by", ""), "riscv-job", name, res)
    return 200, res


# ------------------------------------------------------------------ monitoring and recovery
def stats(name):
    cg = os.path.join("/sys/fs/cgroup", CG_PARENT, "c1-" + name) if CGV == "2" else "/nonexistent"
    out = {}
    try:
        out["mem_mb"] = round(int(open(os.path.join(cg, "memory.current")).read()) / 2**20, 1)
        out["mem_peak_mb"] = round(int(open(os.path.join(cg, "memory.peak")).read()) / 2**20, 1) if os.path.exists(os.path.join(cg, "memory.peak")) else None
        for line in open(os.path.join(cg, "cpu.stat")):
            if line.startswith("usage_usec"):
                out["cpu_s"] = round(int(line.split()[1]) / 1e6, 2)
    except OSError:
        p = PROCS.get(name)
        if p and p.poll() is None:
            for line in open("/proc/%d/status" % p.pid):
                if line.startswith("VmRSS"):
                    out["mem_mb"] = round(int(line.split()[1]) / 1024, 1)
    return out


def tail(name, n=40):
    p = os.path.join(vm_dir(name), "console.log")
    return "\n".join(open(p, errors="replace").read().splitlines()[-n:]) if os.path.exists(p) else ""


def listing():
    m, c = used()
    vms = []
    for n, r in sorted(db().items()):
        gw, ip, _, _ = addr(r)
        vms.append(dict(r, state="running" if running(n) else "stopped", ip=ip, gateway=gw, snapshots=snapshots(n),
                        stats=stats(n) if running(n) else {}))
    return {"microvms": vms, "capacity": {"mem_mb": MEM_GB * 1024, "mem_used_mb": m, "vcpus": CPUS * OVERCOMMIT, "vcpus_used": c},
            "kvm": os.path.exists("/dev/kvm"), "firecracker": sh([FC_BIN, "--version"], check=False).stdout.split("\n")[0]}


def audit(by, action, name, detail):
    with open(os.path.join(STATE, "audit.jsonl"), "a") as f:
        f.write(json.dumps({"t": int(time.time()), "by": by, "action": action, "vm": name, "detail": detail}) + "\n")


def supervisor():
    """Brings back every microVM that should be running: after the manager restarts and when one crashes."""
    while True:
        try:
            for n in list(db()):
                with LOCK:
                    r = db().get(n)
                    if not r or r.get("desired") != "running" or running(n):
                        continue
                    log("bringing back", n)
                    stop(n, "supervisor", desired=None)
                    if fits(r) is None:
                        spawn(r)
                        audit("supervisor", "recovered", n, {})
        except Exception:
            traceback.print_exc()
        time.sleep(5)


# ------------------------------------------------------------------ HTTP API (dashboard only, token)
class H(BaseHTTPRequestHandler):
    def log_message(self, fmt, *a):
        pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def authed(self):
        p = os.path.join(SECRETS, "fc_manager_token")
        tok = open(p).read().strip() if os.path.exists(p) else ""
        return bool(tok) and hmac.compare_digest(self.headers.get("X-C1-FC-Token", ""), tok)

    def do_GET(self):
        try:
            path = self.path.split("?")[0]
            if path == "/healthz":
                return self.send(200, {"ok": True})
            if not self.authed():
                return self.send(401, {"error": "token needed"})
            if path == "/microvms":
                return self.send(200, listing())
            m = re.match(r"^/microvms/([a-z0-9-]+)/console$", path)
            if m and m.group(1) in db():
                return self.send(200, {"lines": tail(m.group(1), 200).splitlines()})
            return self.send(404, {"error": "not found"})
        except Exception:
            traceback.print_exc()
            return self.send(500, {"error": "internal error"})

    def do_POST(self):
        try:
            if not self.authed():
                return self.send(401, {"error": "token needed"})
            n = int(self.headers.get("Content-Length") or 0)
            b = json.loads(self.rfile.read(min(n, 65536)) or b"{}")
            if self.path == "/microvms":
                return self.send(*create(b))
            m = re.match(r"^/microvms/([a-z0-9-]+)/(start|stop|restart|delete|snapshot|restore|policy|exec|riscv)$", self.path)
            if not m or m.group(1) not in db():
                return self.send(404, {"error": "not found"})
            name, act, by = m.group(1), m.group(2), str(b.get("by", ""))[:64]
            if act == "start":
                return self.send(*start(name, by))
            if act == "stop":
                return self.send(*stop(name, by))
            if act == "restart":
                stop(name, by)
                return self.send(*start(name, by))
            if act == "delete":
                return self.send(*delete(name, by))
            fn = {"snapshot": snapshot, "restore": restore, "policy": set_policy, "exec": exec_, "riscv": riscv_job}[act]
            return self.send(*fn(name, b))
        except Exception as e:
            traceback.print_exc()
            return self.send(500, {"error": str(e)[:300]})


def main():
    setup_host()

    def prepare():
        try:
            ensure_images()
        except Exception as e:
            log("guest images not ready yet:", e)
    threading.Thread(target=prepare, daemon=True).start()
    threading.Thread(target=supervisor, daemon=True).start()
    port = int(ENV("C1_FC_PORT", "8096"))
    log("CreatorOne microVM manager on port", port, sh([FC_BIN, "--version"], check=False).stdout.split("\n")[0],
        "kvm" if os.path.exists("/dev/kvm") else "NO /dev/kvm")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
