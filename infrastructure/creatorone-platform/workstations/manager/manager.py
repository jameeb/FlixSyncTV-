"""CreatorOne Windows workstations: creates and runs Windows desktops for the dashboard.

Each workstation is one container of dockur/windows (MIT): Windows in a QEMU/KVM
virtual machine, its screen served to the browser on port 8006 (noVNC). Every
workstation has its own disk volume, so its files survive stops, restarts and
updates of the container.

This is the only CreatorOne service that talks to Docker, and it only does a fixed
set of things to containers it made itself (label creatorone.workstation). The
dashboard reaches it on a private network with a token.

Before a workstation starts, the manager checks that the RAM and CPU cores of all
running workstations plus the new one fit in what is left after the reserve for the
host and the other CreatorOne services (Git, AI, RISC-V, remote access).

Python standard library only. Environment:
  C1_WS_IMAGE          dockurr/windows:<pinned>
  C1_WS_NETWORK        creatorone_workstations
  C1_WS_RESERVE_RAM_GB 8     kept free for the host and the other services
  C1_WS_RESERVE_CPUS   2
  C1_WS_CPU_OVERCOMMIT 2     cores may be shared up to this factor; RAM is never overbooked
  C1_WS_STATE          /state
  C1_WS_PORT           8095
  C1_SECRETS           /run/secrets   (ws_manager_token)
  C1_REMOTE_HOST       remote-hbbs    RustDesk ID server the workstations register with
  C1_REMOTE_RELAY      remote-gate    RustDesk relay (the CreatorOne gate)
  C1_REMOTE_KEY_FILE   /remote-data/id_ed25519.pub
"""
import hmac
import http.client
import io
import json
import os
import re
import secrets
import socket
import tarfile
import threading
import time
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ENV = os.environ.get
IMAGE = ENV("C1_WS_IMAGE", "dockurr/windows:6.06")
NETWORK = ENV("C1_WS_NETWORK", "creatorone_workstations")
RES_RAM = float(ENV("C1_WS_RESERVE_RAM_GB", "8"))
RES_CPU = float(ENV("C1_WS_RESERVE_CPUS", "2"))
# RAM is never overbooked (Windows would swap or be killed). Cores can be shared: by default the
# workstations together may be given up to twice the cores left after the reserve.
CPU_OVERCOMMIT = float(ENV("C1_WS_CPU_OVERCOMMIT", "2"))
STATE = ENV("C1_WS_STATE", "/state")
SECRETS = ENV("C1_SECRETS", "/run/secrets")
PREFIX = "c1-ws-"
LABEL = "creatorone.workstation"
NAME_RE = re.compile(r"^[a-z][a-z0-9-]{1,19}$")
VERSIONS = {"11": "Windows 11 Pro", "11l": "Windows 11 LTSC", "11e": "Windows 11 Enterprise",
            "10": "Windows 10 Pro", "10l": "Windows 10 LTSC", "10e": "Windows 10 Enterprise",
            "2022": "Windows Server 2022", "2025": "Windows Server 2025"}
LOCK = threading.Lock()


# ------------------------------------------------------------------ Docker Engine API over the unix socket
class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path="/var/run/docker.sock", timeout=300):
        super().__init__("docker", timeout=timeout)
        self.path_ = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path_)


def docker(method, path, body=None, raw=None, ctype="application/json", timeout=300):
    c = UnixHTTP(timeout=timeout)
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    c.request(method, "/v1.44" + path, body=data, headers={"Content-Type": ctype} if data is not None else {})
    r = c.getresponse()
    txt = r.read()
    c.close()
    try:
        return r.status, json.loads(txt) if txt.strip() else None
    except ValueError:
        return r.status, txt


# ------------------------------------------------------------------ state (workstation records; secrets kept here, mode 600)
def db():
    p = os.path.join(STATE, "workstations.json")
    return json.load(open(p)) if os.path.exists(p) else {}


def save(d):
    os.makedirs(STATE, exist_ok=True)
    p = os.path.join(STATE, "workstations.json")
    tmp = p + ".tmp"
    with open(tmp, "w") as f:
        json.dump(d, f, indent=1)
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def gb(v):
    return float(str(v).upper().rstrip("GB") or 0)


# ------------------------------------------------------------------ capacity
def host():
    st, info = docker("GET", "/info")
    return {"ram_gb": round(info["MemTotal"] / 2**30, 1), "cpus": info["NCPU"], "kvm": os.path.exists("/hostdev/kvm")} if st == 200 else {}


def running():
    st, cs = docker("GET", "/containers/json?filters=" + json.dumps({"label": [LABEL]}).replace(" ", ""))
    return {c["Labels"].get(LABEL): c for c in (cs or [])} if st == 200 else {}


def capacity(extra=None):
    h, recs, run = host(), db(), running()
    used_ram = sum(gb(recs[n]["ram"]) for n in run if n in recs)
    used_cpu = sum(int(recs[n]["cpus"]) for n in run if n in recs)
    free_ram = h.get("ram_gb", 0) - RES_RAM - used_ram
    free_cpu = (h.get("cpus", 0) - RES_CPU) * CPU_OVERCOMMIT - used_cpu
    out = {"host_ram_gb": h.get("ram_gb"), "host_cpus": h.get("cpus"), "kvm": h.get("kvm"), "reserved_ram_gb": RES_RAM,
           "reserved_cpus": RES_CPU, "cpu_overcommit": CPU_OVERCOMMIT, "workstation_ram_in_use_gb": used_ram, "workstation_cpus_in_use": used_cpu,
           "free_ram_gb": round(free_ram, 1), "free_cpus": free_cpu}
    if extra:
        out["fits"] = gb(extra["ram"]) <= free_ram and int(extra["cpus"]) <= free_cpu
    return out


# ------------------------------------------------------------------ the first-start script inside Windows (C:\OEM\install.bat)
def oem_tar(rec):
    key = open(ENV("C1_REMOTE_KEY_FILE", "/remote-data/id_ed25519.pub")).read().strip() if os.path.exists(ENV("C1_REMOTE_KEY_FILE", "/remote-data/id_ed25519.pub")) else ""
    host_, relay = ENV("C1_REMOTE_HOST", "remote-hbbs"), ENV("C1_REMOTE_RELAY", "remote-gate")
    rd = rec.get("rustdesk_version", "1.5.5")
    # by address: the Windows guest sits behind its container's NAT and may not resolve Docker's service names
    host_ = ENV("C1_REMOTE_HOST_IP", "172.31.251.10")
    relay = ENV("C1_REMOTE_RELAY_IP", "172.31.251.12")
    toml = "\r\n".join(["rendezvous_server = '%s:21116'" % host_, "nat_type = 1", "serial = 0", "", "[options]",
                        "custom-rendezvous-server = '%s'" % host_, "relay-server = '%s'" % relay, "key = '%s'" % key,
                        "direct-server = 'N'", "verification-method = 'use-permanent-password'", ""])
    log = r"C:\OEM\c1-setup.log"
    svc_cfg = r"C:\Windows\ServiceProfiles\LocalService\AppData\Roaming\RustDesk\config"
    bat = "\r\n".join([
        "@echo off",
        "rem CreatorOne workstation setup: RustDesk client pointed at CreatorOne's own server.",
        "rem Remote sessions still need an administrator to authorize this device in the dashboard.",
        "echo %%DATE%% %%TIME%% start >> %s" % log,
        "powershell -NoProfile -Command \"[Net.ServicePointManager]::SecurityProtocol='Tls12'; $ProgressPreference='SilentlyContinue'; "
        "for ($i=0; $i -lt 10; $i++) { try { Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/rustdesk/rustdesk/releases/download/%s/rustdesk-%s-x86_64.exe' "
        "-OutFile 'C:\\OEM\\rustdesk.exe'; break } catch { Add-Content %s ('download try ' + $i + ': ' + $_); Start-Sleep 15 } }\"" % (rd, rd, log),
        "if not exist C:\\OEM\\rustdesk.exe (echo no installer >> %s & goto done)" % log,
        "echo downloaded >> %s" % log,
        # RustDesk's own processes keep their output file open, so each of its commands writes its own
        # file; a shared log they held open made every later line of this script fail to start
        "C:\\OEM\\rustdesk.exe --silent-install > C:\\OEM\\rd-install.log 2>&1",
        "timeout /t 60 /nobreak > nul",
        "set RD=\"C:\\Program Files\\RustDesk\\rustdesk.exe\"",
        "if not exist %%RD%% (echo not installed >> %s & goto done)" % log,
        "net stop rustdesk >> %s 2>&1" % log,
        "if not exist \"%s\" mkdir \"%s\"" % (svc_cfg, svc_cfg),
        "copy /Y C:\\OEM\\RustDesk2.toml \"%s\\RustDesk2.toml\" >> %s 2>&1" % (svc_cfg, log),
        "net start rustdesk >> %s 2>&1" % log,
        "timeout /t 10 /nobreak > nul",
        "%%RD%% --option custom-rendezvous-server %s > C:\\OEM\\rd-opt1.log 2>&1" % host_,
        "%%RD%% --option relay-server %s > C:\\OEM\\rd-opt2.log 2>&1" % relay,
        "%%RD%% --option key %s > C:\\OEM\\rd-opt3.log 2>&1" % key,
        "%RD% --option direct-server N > C:\\OEM\\rd-opt4.log 2>&1",
        "%RD% --option verification-method use-permanent-password > C:\\OEM\\rd-opt5.log 2>&1",
        "%%RD%% --password %s > C:\\OEM\\rd-pass.log 2>&1" % rec["rustdesk_password"],
        # stop the service and the user's own RustDesk window, then put the CreatorOne settings in both
        # places RustDesk reads them, so neither copy brings back the public servers
        "net stop rustdesk >> %s 2>&1" % log,
        "taskkill /F /IM rustdesk.exe >> %s 2>&1" % log,
        "copy /Y C:\\OEM\\RustDesk2.toml \"%s\\RustDesk2.toml\" >> %s 2>&1" % (svc_cfg, log),
        "if not exist \"%APPDATA%\\RustDesk\\config\" mkdir \"%APPDATA%\\RustDesk\\config\"",
        "copy /Y C:\\OEM\\RustDesk2.toml \"%%APPDATA%%\\RustDesk\\config\\RustDesk2.toml\" >> %s 2>&1" % log,
        "net start rustdesk >> %s 2>&1" % log,
        "timeout /t 15 /nobreak > nul",
        "type \"%s\\RustDesk2.toml\" >> %s 2>&1" % (svc_cfg, log),
        "timeout /t 10 /nobreak > nul",
        "%RD% --get-id > C:\\OEM\\rustdesk-id.txt 2>&1",
        "echo %%DATE%% %%TIME%% done >> %s" % log,
        ":done",
        ""])
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, data in (("oem/install.bat", bat.encode()), ("oem/RustDesk2.toml", toml.encode())):
            ti = tarfile.TarInfo(name)
            ti.size, ti.mode, ti.mtime = len(data), 0o644, int(time.time())
            t.addfile(ti, io.BytesIO(data))
    return buf.getvalue()


# ------------------------------------------------------------------ operations
def create(b):
    name = str(b.get("name", ""))
    if not NAME_RE.match(name):
        return 400, {"error": "name: 2-20 lower-case letters, digits or dashes, starting with a letter"}
    version = str(b.get("version", "11l"))
    if version not in VERSIONS:
        return 400, {"error": "unknown Windows version"}
    ram, cpus, disk = "%dG" % int(b.get("ram_gb", 4)), int(b.get("cpus", 2)), "%dG" % int(b.get("disk_gb", 64))
    if not (2 <= gb(ram) <= 64 and 1 <= cpus <= 32 and 32 <= gb(disk) <= 512):
        return 400, {"error": "RAM 2-64 GB, 1-32 cores, disk 32-512 GB"}
    with LOCK:
        recs = db()
        if name in recs:
            return 409, {"error": "a workstation with that name exists"}
        rec = {"name": name, "version": version, "ram": ram, "cpus": cpus, "disk": disk, "user": str(b.get("user", ""))[:64],
               "created": int(time.time()), "created_by": str(b.get("by", ""))[:64],
               "windows_user": "c1user", "windows_password": "C1-" + secrets.token_urlsafe(12),
               "rustdesk_password": "C1rd-" + secrets.token_urlsafe(12)}
        spec = {"Image": IMAGE, "Hostname": name,
                "Env": ["VERSION=" + version, "RAM_SIZE=" + ram, "CPU_CORES=%d" % cpus, "DISK_SIZE=" + disk,
                        "USERNAME=" + rec["windows_user"], "PASSWORD=" + rec["windows_password"],
                        # the Windows download and install fill the container's file cache, which counts
                        # against its memory cap; the image's own free-RAM check then refuses to start
                        # Windows. The cap itself (below) still holds, and cache is given back on demand.
                        "RAM_CHECK=N"],
                "Labels": {LABEL: name, "creatorone.module": "workstations"},
                "HostConfig": {"Devices": [{"PathOnHost": d, "PathInContainer": d, "CgroupPermissions": "rwm"} for d in ("/dev/kvm", "/dev/net/tun")],
                               "CapAdd": ["NET_ADMIN"], "Binds": ["c1ws-%s:/storage" % name],
                               "RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": NETWORK,
                               # QEMU itself needs a little more than the guest's RAM
                               "Memory": int((gb(ram) + 1) * 2**30), "NanoCpus": cpus * 10**9, "PidsLimit": 512,
                               "LogConfig": {"Type": "json-file", "Config": {"max-size": "10m", "max-file": "3"}}},
                "StopTimeout": 120}
        st, r = docker("POST", "/containers/create?name=" + PREFIX + name, spec)
        if st == 404:   # image not here yet
            docker("POST", "/images/create?fromImage=" + IMAGE.split(":")[0] + "&tag=" + IMAGE.split(":")[1], timeout=1800)
            st, r = docker("POST", "/containers/create?name=" + PREFIX + name, spec)
        if st != 201:
            return 500, {"error": "create failed: %s" % (r if isinstance(r, str) else (r or {}).get("message"))}
        docker("PUT", "/containers/%s/archive?path=/" % (PREFIX + name), raw=oem_tar(rec), ctype="application/x-tar")
        recs[name] = rec
        save(recs)
    return 201, {"name": name}


def action(name, what, b=None):
    recs = db()
    if name not in recs:
        return 404, {"error": "no such workstation"}
    cid = PREFIX + name
    if what == "start":
        with LOCK:
            if name not in running():
                cap = capacity(recs[name])
                if not cap.get("fits"):
                    return 409, {"error": "not enough free RAM or cores for this workstation", "capacity": cap}
            try:
                fence()
            except Exception:
                traceback.print_exc()
            st, r = docker("POST", "/containers/%s/start" % cid)
    elif what == "stop":
        st, r = docker("POST", "/containers/%s/stop?t=120" % cid, timeout=200)
    elif what == "restart":
        st, r = docker("POST", "/containers/%s/restart?t=120" % cid, timeout=200)
    elif what == "delete":
        docker("POST", "/containers/%s/stop?t=60" % cid, timeout=120)
        st, r = docker("DELETE", "/containers/%s" % cid)
        if (b or {}).get("delete_disk"):
            docker("DELETE", "/volumes/c1ws-%s" % name)
        with LOCK:
            recs = db()
            recs.pop(name, None)
            save(recs)
    elif what == "assign":
        with LOCK:
            recs = db()
            recs[name]["user"] = str((b or {}).get("user", ""))[:64]
            save(recs)
        return 200, {"ok": True}
    else:
        return 400, {"error": "unknown action"}
    ok = st in (204, 304, 200)
    return (200 if ok else 500), {"ok": ok, "status": st, "detail": None if ok else (r if isinstance(r, str) else (r or {}).get("message"))}


def stats(cid):
    st, s = docker("GET", "/containers/%s/stats?stream=false&one-shot=false" % cid, timeout=30)
    if st != 200 or not s:
        return {}
    try:
        cpu_d = s["cpu_stats"]["cpu_usage"]["total_usage"] - s["precpu_stats"]["cpu_usage"]["total_usage"]
        sys_d = s["cpu_stats"]["system_cpu_usage"] - s["precpu_stats"].get("system_cpu_usage", 0)
        ncpu = s["cpu_stats"].get("online_cpus") or 1
        mem = s["memory_stats"].get("usage", 0) - s["memory_stats"].get("stats", {}).get("inactive_file", 0)
        return {"cpu_pct_of_host": round(cpu_d / sys_d * 100, 1) if sys_d > 0 else 0.0, "cpu_cores_used": round(cpu_d / sys_d * ncpu, 2) if sys_d > 0 else 0.0,
                "ram_used_gb": round(mem / 2**30, 2), "ram_limit_gb": round(s["memory_stats"].get("limit", 0) / 2**30, 1)}
    except (KeyError, TypeError, ZeroDivisionError):
        return {}


def phase(cid):
    """What the Windows machine is doing, from the container's log."""
    c = UnixHTTP(timeout=20)
    c.request("GET", "/v1.44/containers/%s/logs?stdout=1&stderr=1&tail=300" % cid)
    raw = c.getresponse().read()
    c.close()
    # the log stream has an 8-byte header per frame
    out, i = [], 0
    while i + 8 <= len(raw):
        n = int.from_bytes(raw[i + 4:i + 8], "big")
        out.append(raw[i + 8:i + 8 + n].decode("utf-8", "replace"))
        i += 8 + n
    text = "".join(out) if out else raw.decode("utf-8", "replace")
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    ph = "starting"
    for l in lines:
        low = l.lower()
        if "download" in low and "windows" in low:
            ph = "downloading Windows"
        if "extracting" in low or "adding drivers" in low or "building" in low:
            ph = "preparing installer"
        if "booting" in low:
            ph = "booting"
        if "started successfully" in low:
            ph = "running"
        if "error" in low or "failed" in low:
            ph = "problem: " + l[-120:]
    return ph, lines[-15:]


def volume_sizes():
    st, df = docker("GET", "/system/df?type=volume", timeout=120)
    return {v["Name"]: round(v.get("UsageData", {}).get("Size", -1) / 2**30, 2) for v in ((df or {}).get("Volumes") or [])} if st == 200 else {}


def listing(full=True):
    recs, run = db(), running()
    st, allc = docker("GET", "/containers/json?all=1&filters=" + json.dumps({"label": [LABEL]}).replace(" ", ""))
    cs = {c["Labels"].get(LABEL): c for c in (allc or [])} if st == 200 else {}
    sizes = volume_sizes() if full else {}
    rows = []
    for name, r in sorted(recs.items()):
        c = cs.get(name)
        row = {k: r[k] for k in ("name", "version", "ram", "cpus", "disk", "user", "created", "created_by")}
        row["version_name"] = VERSIONS.get(r["version"], r["version"])
        row["state"] = c["State"] if c else "missing"
        # its address on the workstations network: the remote-access section matches devices by it
        row["ip"] = (((c or {}).get("NetworkSettings") or {}).get("Networks") or {}).get(NETWORK, {}).get("IPAddress") if c else None
        row["storage_used_gb"] = sizes.get("c1ws-" + name)
        if name in run and full:
            row["usage"] = stats(PREFIX + name)
            row["phase"], row["log"] = phase(PREFIX + name)
        rows.append(row)
    return {"workstations": rows, "capacity": capacity(), "versions": VERSIONS, "image": IMAGE}


# ------------------------------------------------------------------ HTTP API (private network, token)
class H(BaseHTTPRequestHandler):
    server_version = "CreatorOneWorkstations"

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
        p = os.path.join(SECRETS, "ws_manager_token")
        tok = open(p).read().strip() if os.path.exists(p) else ""
        return bool(tok) and hmac.compare_digest(self.headers.get("X-C1-WS-Token", ""), tok)

    def do_GET(self):
        try:
            path = self.path.split("?")[0]
            if path == "/healthz":
                return self.send(200, {"ok": True})
            if not self.authed():
                return self.send(401, {"error": "token needed"})
            if path == "/workstations":
                return self.send(200, listing("brief" not in self.path))
            m = re.match(r"^/workstations/([a-z0-9-]+)/secrets$", path)
            if m and m.group(1) in db():
                r = db()[m.group(1)]
                return self.send(200, {k: r[k] for k in ("windows_user", "windows_password", "rustdesk_password")})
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
            if self.path == "/workstations":
                return self.send(*create(b))
            m = re.match(r"^/workstations/([a-z0-9-]+)/(start|stop|restart|delete|assign)$", self.path)
            if m:
                return self.send(*action(m.group(1), m.group(2), b))
            return self.send(404, {"error": "not found"})
        except Exception:
            traceback.print_exc()
            return self.send(500, {"error": "internal error"})


WS_SUBNET = ENV("C1_WS_SUBNET", "172.31.251.0/24")
FENCE = [["-p", "tcp", "-m", "multiport", "--dports", "21114:21119"], ["-p", "udp", "--dport", "21116"]]


def fence():
    """Windows inside a workstation may reach the internet, but never another remote-desktop server:
    RustDesk traffic from the workstations network goes only to CreatorOne's own server. Without
    this, a RustDesk that lost its settings would sign up with the public servers and be reachable
    from outside. The rule sits in the host's DOCKER-USER chain, set by a short-lived helper
    container (this image) on the host network; it is checked again at every start."""
    script = "I=iptables; $I -L DOCKER-USER -n >/dev/null 2>&1 || I=iptables-legacy; " + " && ".join(
        "($I -C DOCKER-USER -s %s ! -d %s %s -j REJECT 2>/dev/null || $I -I DOCKER-USER -s %s ! -d %s %s -j REJECT)"
        % (WS_SUBNET, WS_SUBNET, " ".join(f), WS_SUBNET, WS_SUBNET, " ".join(f)) for f in FENCE)
    name = "c1-ws-fence"
    docker("DELETE", "/containers/%s?force=1" % name)
    st, me = docker("GET", "/containers/%s/json" % socket.gethostname())
    image = (me or {}).get("Config", {}).get("Image", "creatorone/ws-manager:1") if st == 200 else "creatorone/ws-manager:1"
    st, r = docker("POST", "/containers/create?name=" + name, {"Image": image, "Cmd": ["sh", "-c", script],
                   "HostConfig": {"NetworkMode": "host", "CapAdd": ["NET_ADMIN", "NET_RAW"], "AutoRemove": False}})
    if st != 201:
        print("fence: could not create helper:", st, r, flush=True)
        return False
    docker("POST", "/containers/%s/start" % name)
    st, w = docker("POST", "/containers/%s/wait" % name, timeout=60)
    ok = st == 200 and (w or {}).get("StatusCode") == 0
    if not ok:
        c = UnixHTTP(timeout=20)
        c.request("GET", "/v1.44/containers/%s/logs?stdout=1&stderr=1" % name)
        print("fence: failed", w, c.getresponse().read()[-400:], flush=True)
    docker("DELETE", "/containers/%s?force=1" % name)
    print("fence: RustDesk traffic from workstations limited to CreatorOne's server:", ok, flush=True)
    return ok


def main():
    port = int(ENV("C1_WS_PORT", "8095"))
    try:
        fence()
    except Exception:
        traceback.print_exc()
    print("CreatorOne workstations manager on port", port, "image", IMAGE, flush=True)
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()


if __name__ == "__main__":
    main()
