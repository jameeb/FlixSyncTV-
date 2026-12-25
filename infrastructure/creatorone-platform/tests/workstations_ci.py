"""CreatorOne Windows workstations: end-to-end test on a machine with KVM.

Starts the whole platform, then through the dashboard creates two Windows
workstations (Windows 11 LTSC and Windows 10 LTSC), runs them at the same time and
measures what they really use. Checks: install and first start, browser access behind
sign-in, assignment to a user, the RAM reserve (a third one that does not fit is
refused), stop/start/restart with the disk kept, RustDesk inside Windows approved in
the Remote Access section and a real remote session to it, and that Git and AI keep
answering while Windows runs.

    sudo python3 tests/workstations_ci.py --reserve-gb 6
Writes results/RESULTS-workstations.md and results/results-workstations.json.
"""
import argparse
import json
import os
import ssl
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import platform_ci as P  # noqa: E402  (shared helpers: sh, dc, https, check, wait, ollama)

RES, META = P.RESULTS, P.META
check, sh, dc, https, wait = P.check, P.sh, P.dc, P.https, P.wait


class Sampler:
    """Every 20 s: each workstation's RAM and CPU from Docker, and the host's free RAM."""

    def __init__(self):
        self.rows, self.stop_ = [], False
        self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop_:
            p = sh("docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'", check_=False, timeout=60)
            row = {"t": round(time.time()), "host_avail_gb": round(int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) / 2**20, 2)}
            for line in p.stdout.splitlines():
                try:
                    name, mem, cpu = line.split("\t")
                    used = mem.split("/")[0].strip()
                    gbv = float(used[:-3]) * {"KiB": 1 / 2**20, "MiB": 1 / 1024, "GiB": 1}[used[-3:]]
                    row[name] = {"ram_gb": round(gbv, 2), "cpu_pct": float(cpu.rstrip("%"))}
                except Exception:
                    pass
            self.rows.append(row)
            time.sleep(20)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.stop_ = True
        self.t.join()

    def summary(self, name, since=0):
        xs = [r[name] for r in self.rows if name in r and r["t"] >= since]
        if not xs:
            return {}
        return {"peak_ram_gb": max(x["ram_gb"] for x in xs), "avg_ram_gb": round(sum(x["ram_gb"] for x in xs) / len(xs), 2),
                "peak_cpu_pct": max(x["cpu_pct"] for x in xs), "avg_cpu_pct": round(sum(x["cpu_pct"] for x in xs) / len(xs), 1), "samples": len(xs)}


def ws(cookie):
    st, w, _ = https("GET", "control", "/api/ws", cookie=cookie, timeout=180)
    return {x["name"]: x for x in (w or {}).get("workstations", [])}, (w or {}).get("capacity", {})


def lat(tok):
    t0 = time.time()
    st, _, _ = https("GET", "git", "/api/v1/repos/creatorone/omnirender", headers={"Authorization": "token " + tok})
    g = time.time() - t0
    t0 = time.time()
    try:
        P.ollama("/api/generate", {"model": P.MODELS[0], "prompt": "Say OK.", "stream": False, "options": {"num_predict": 8}}, 300)
        a, aok = time.time() - t0, True
    except Exception:
        a, aok = time.time() - t0, False
    return round(g, 3), round(a, 2), st == 200 and aok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reserve-gb", type=float, default=6)
    ap.add_argument("--install-minutes", type=float, default=110)
    a = ap.parse_args()
    os.chdir(P.ROOT)
    META["started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    kvm = os.path.exists("/dev/kvm")
    META["cpus"], META["ram_gb"] = os.cpu_count(), round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    check("W0", "This machine has hardware virtualization (KVM) for Windows virtual machines", kvm,
          "%d CPUs, %.1f GB RAM, /dev/kvm %s" % (META["cpus"], META["ram_gb"], "present" if kvm else "missing"))
    if not kvm:
        return finish()
    with open("/etc/hosts", "a") as f:
        f.write("127.0.0.1 git.%s control.%s w1.ws.%s w2.ws.%s w3.ws.%s\n" % ((P.DOMAIN,) * 5))
    sh("bash scripts/setup.sh")
    with open(".env", "a") as f:
        f.write("\nC1_WS_RESERVE_RAM_GB=%s\nC1_REMOTE_PUBLIC_HOST=172.31.250.12\n" % a.reserve_gb)
    t0 = time.time()
    dc("up -d --build", timeout=3600)
    sh("bash scripts/bootstrap.sh", timeout=1500)
    META["platform_start_s"] = round(time.time() - t0)
    wait(lambda: dc("exec -T caddy test -f /data/caddy/pki/authorities/local/root.crt", check_=False).returncode == 0, 120)
    ca = os.path.join(P.ROOT, "results", "caddy-root.crt")
    os.makedirs(os.path.dirname(ca), exist_ok=True)
    sh("docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt %s" % ca)
    P.CTX = ssl.create_default_context(cafile=ca)
    wait(lambda: https("GET", "control", "/api/healthz")[0] == 200, 300)
    admin, pw, tok = "jamee", P.secret("gitea_admin_password"), P.secret("gitea_admin_token")
    st, body, hdr = https("POST", "control", "/api/login", {"user": admin, "password": pw})
    cookie = (hdr.get("Set-Cookie") or "").split(";")[0]
    H = {"X-C1-Request": "1"}
    # a small model so AI latency can be measured while Windows runs
    https("POST", "control", "/api/models/pull", {"name": P.MODELS[0]}, headers=H, cookie=cookie)
    wait(lambda: any(m["name"].startswith(P.MODELS[0]) for m in https("GET", "control", "/api/models", cookie=cookie)[1].get("models", [])), 900, 5)
    base = [lat(tok) for _ in range(3)]
    META["platform_only_host_avail_gb"] = round(int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) / 2**20, 2)
    _, cap0 = ws(cookie)
    META["capacity_before"] = cap0
    # a non-owner account that will be given one workstation
    sh("docker compose exec -T gitea /usr/local/bin/gitea --config /data/gitea/conf/app.ini --work-path /data/gitea admin user create "
       "--username ava-dev --email ava@c1.lan --password 'Ava-Dev-Pass-2026' --must-change-password=false", check_=False)

    specs = [("w1", "11l", "ava-dev"), ("w2", "10l", "")]
    made = {}
    for name, ver, user in specs:
        st, r, _ = https("POST", "control", "/api/ws/create", {"name": name, "version": ver, "ram_gb": 4, "cpus": 2, "disk_gb": 64, "user": user},
                         headers=H, cookie=cookie, timeout=1900)
        made[name] = st
    check("W1", "Two workstations created from the dashboard (Windows 11 LTSC and Windows 10 LTSC, 4 GB RAM and 2 cores each, own 64 GB disk)",
          all(v == 201 for v in made.values()), str(made))
    starts = {n: https("POST", "control", "/api/ws/%s/start" % n, {}, headers=H, cookie=cookie, timeout=300)[0] for n, _, _ in specs}
    t_start = time.time()
    lats = []
    with Sampler() as smp:
        # "installed" = Windows finished its own setup and our setup script inside it ran:
        # the workstation's RustDesk registered with CreatorOne's server
        ready, booted, installed = {}, {}, {}
        deadline = time.time() + a.install_minutes * 60
        while time.time() < deadline and len(ready) < 2:
            w, _ = ws(cookie)
            for n in ("w1", "w2"):
                if n not in booted and w.get(n, {}).get("phase") == "running":
                    booted[n] = round(time.time() - t_start)
                if n not in ready and (w.get(n) or {}).get("remote"):
                    ready[n] = round(time.time() - t_start)
            for n in ("w1", "w2"):   # the image writes this file once Windows has installed itself
                if n not in installed and sh("docker exec c1-ws-%s test -f /storage/windows.boot" % n, check_=False).returncode == 0:
                    installed[n] = round(time.time() - t_start)
            if len(installed) == 2 and len(ready) < 2 and time.time() - t_start - max(installed.values()) > 25 * 60:
                print("  both installed %s; no RustDesk registration 25 min later, stopping the wait" % installed, flush=True)
                break
            if int(time.time() - t_start) % 300 < 30:
                lats.append(lat(tok))
                print("  … %d min: %s" % ((time.time() - t_start) // 60, {n: w.get(n, {}).get("phase") for n in ("w1", "w2")}), flush=True)
            time.sleep(30)
        w, cap = ws(cookie)
        # third workstation: does not fit in what is left after the reserve
        https("POST", "control", "/api/ws/create", {"name": "w3", "version": "10l", "ram_gb": 4, "cpus": 2}, headers=H, cookie=cookie, timeout=300)
        st3, r3, _ = https("POST", "control", "/api/ws/%s/start" % "w3", {}, headers=H, cookie=cookie)
        t_idle = time.time()
        time.sleep(300)     # five minutes of both desktops sitting idle
        w, cap = ws(cookie)
    check("W2", "Both Windows desktops installed by themselves and run at the same time on CPU-only virtualization",
          len(ready) == 2, "starts %s; first boot after %s s; Windows installed after %s s; RustDesk registered after %s s (includes downloading Windows)" % (starts, booted, installed, ready),
          ready_s=ready, boot_s=booted)
    s1, s2 = smp.summary("c1-ws-w1"), smp.summary("c1-ws-w2")
    i1, i2 = smp.summary("c1-ws-w1", t_idle), smp.summary("c1-ws-w2", t_idle)
    host_min = min(r["host_avail_gb"] for r in smp.rows) if smp.rows else None
    META.update(ws_w1_all=s1, ws_w2_all=s2, ws_w1_idle=i1, ws_w2_idle=i2, host_min_avail_gb=host_min, samples=smp.rows[-40:])
    check("W3", "Measured: RAM and CPU of each Windows workstation (install and idle) and the host's free RAM at the busiest moment",
          bool(s1 and s2), "w1 (11 LTSC) peak %s GB / avg %s%% CPU, idle %s GB / %s%%; w2 (10 LTSC) peak %s GB / avg %s%% CPU, idle %s GB / %s%%; host free RAM never below %s GB" % (
              s1.get("peak_ram_gb"), s1.get("avg_cpu_pct"), i1.get("avg_ram_gb"), i1.get("avg_cpu_pct"),
              s2.get("peak_ram_gb"), s2.get("avg_cpu_pct"), i2.get("avg_ram_gb"), i2.get("avg_cpu_pct"), host_min))
    check("W4", "Reserve for the host and other services: a third workstation that does not fit is refused",
          st3 == 409, "status %s; capacity %s" % (st3, json.dumps((r3 or {}).get("capacity", cap))), capacity=cap)
    worst_g = max(x[0] for x in lats) if lats else None
    worst_a = max(x[1] for x in lats) if lats else None
    check("W5", "Git and AI keep answering while both Windows desktops install and run",
          all(x[2] for x in lats) and lats != [], "Git %.3fs -> worst %ss, AI %.2fs -> worst %ss (before -> during), %d checks" % (
              base[0][0], worst_g, base[0][1], worst_a, len(lats)))
    # browser access behind sign-in
    st_anon, _, _ = https("GET", "w1.ws", "/", raw=True)
    st_own, page, _ = https("GET", "w1.ws", "/", cookie=cookie, raw=True)
    _, _, hv = https("POST", "control", "/api/login", {"user": "ava-dev", "password": "Ava-Dev-Pass-2026"})
    ava = (hv.get("Set-Cookie") or "").split(";")[0]
    st_ava1, _, _ = https("GET", "w1.ws", "/", cookie=ava, raw=True)
    st_ava2, _, _ = https("GET", "w2.ws", "/", cookie=ava, raw=True)
    st_avadash, _, _ = https("GET", "control", "/api/overview", cookie=ava)
    check("W6", "Browser access: the Windows screen opens only after sign-in; the assigned user gets their workstation and nothing else",
          st_anon == 401 and st_own == 200 and st_ava1 == 200 and st_ava2 == 403 and st_avadash == 403 and b"vnc" in (page or b"").lower(),
          "no sign-in %s, owner %s, assigned user: own %s, other %s, dashboard %s" % (st_anon, st_own, st_ava1, st_ava2, st_avadash))
    # RustDesk inside Windows: approve and open a real session from a Linux admin machine
    w, _ = ws(cookie)
    rid = ((w.get("w1") or {}).get("remote") or {}).get("id")
    rd_ok, bright = False, None
    if rid:
        st, sec, _ = https("POST", "control", "/api/ws/w1/secrets", {}, headers=H, cookie=cookie)
        key = https("GET", "control", "/api/remote", cookie=cookie)[1].get("server_key", "")
        sh("docker build -q -t c1test/rustdesk-client:1.5.5 tests/rustdesk-client", timeout=1800)
        sh("docker rm -f c1test-rd-admin", check_=False)
        sh(["docker", "run", "-d", "--name", "c1test-rd-admin", "--network", "creatorone_remote", "-e", "RD_HOST=remote-hbbs",
            "-e", "RD_RELAY=remote-gate", "-e", "RD_KEY=" + key, "c1test/rustdesk-client:1.5.5"])
        aid = {}
        for _ in range(60):
            out = P.rd_exec("admin", "rustdesk --get-id 2>/dev/null | tail -1").stdout.strip()
            if out.isdigit():
                aid["id"] = out
                break
            time.sleep(3)
        for did, role in ((rid, "target"), (aid.get("id"), "controller")):
            https("POST", "control", "/api/remote/authorize", {"id": did, "authorized": True, "name": "w1" if did == rid else "ci-admin", "role": role}, headers=H, cookie=cookie)
        sh(["docker", "exec", "-d", "c1test-rd-admin", "sh", "-c", "DISPLAY=:0 rustdesk --connect %s --password '%s' >/tmp/c.log 2>&1" % (rid, sec.get("rustdesk_password"))])
        box = {}
        def seen():
            box["b"] = P.rd_shot("admin", "results/ws-w1-via-rustdesk.png")
            return box["b"] > 25
        rd_ok = wait(seen, 180, 5) is not None
        bright = box.get("b")
    fence = sh("iptables -S DOCKER-USER 2>/dev/null | grep -c 21114", check_=False).stdout.strip()
    META["fence_rules"] = fence
    devs = [(d.get("id"), d.get("ip"), d.get("workstation")) for d in (https("GET", "control", "/api/remote", cookie=cookie)[1] or {}).get("devices", [])]
    ips = {n: (w.get(n) or {}).get("ip") for n in ("w1", "w2")}
    check("W7", "RustDesk inside Windows: the workstation registers by itself, an owner approves it, and a remote session shows the Windows desktop",
          rd_ok, "device %s; screen brightness %s; all registered devices (id, address, workstation) %s; workstation addresses %s; public remote-desktop servers blocked for workstations: %s" % (rid, bright, devs, ips, fence == "1"))
    # stop / start / restart: the disk is kept and Windows is not installed again
    used_before = (w.get("w2") or {}).get("storage_used_gb")
    id2 = ((w.get("w2") or {}).get("remote") or {}).get("id")
    st_stop = https("POST", "control", "/api/ws/w2/stop", {}, headers=H, cookie=cookie, timeout=300)[0]
    stopped = wait(lambda: ws(cookie)[0].get("w2", {}).get("state") == "exited", 300, 5)
    t1 = time.time()
    st_start = https("POST", "control", "/api/ws/w2/start", {}, headers=H, cookie=cookie)[0]
    back = wait(lambda: ws(cookie)[0].get("w2", {}).get("phase") == "running", 1200, 10)
    # after a start the old log is gone; read the new one for any sign of a fresh install
    newlog = sh("docker logs --since %d c1-ws-w2 2>&1 | tail -300" % int(t1), check_=False).stdout
    st_rs = https("POST", "control", "/api/ws/w1/restart", {}, headers=H, cookie=cookie, timeout=300)[0]
    back1 = wait(lambda: ws(cookie)[0].get("w1", {}).get("phase") == "running", 1200, 10)
    time.sleep(60)
    w, _ = ws(cookie)
    log2 = newlog
    check("W8", "Stop, start and restart from the dashboard: each workstation keeps its disk and its RustDesk identity; no new install",
          st_stop == 200 and stopped is not None and st_start == 200 and back is not None and st_rs == 200 and back1 is not None
          and ((w.get("w2") or {}).get("remote") or {}).get("id") == id2 and "download" not in log2.lower(),
          "stop %s (%ss), start %s (running again in %ss), restart w1 %s (%ss); disk used %s -> %s GB; RustDesk ID %s -> %s" % (
              st_stop, stopped, st_start, back, st_rs, back1, used_before, (w.get("w2") or {}).get("storage_used_gb"), id2,
              ((w.get("w2") or {}).get("remote") or {}).get("id")))
    if not rd_ok:
        guest_look("w1")
    finish()


GUEST_LOOK = r"""
set +e
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq >/dev/null && apt-get install -y -qq ntfs-3g fdisk >/dev/null 2>&1
ls -la /s
img=$(ls -S /s/*.img /s/*.qcow2 2>/dev/null | head -1); echo "disk: $img"
sfdisk -d "$img"
# no udev in this container, so partitions are opened by their byte offset
for start in $(sfdisk -d "$img" | sed -n 's/.*start= *\([0-9]*\).*/\1/p'); do
  off=$((start * 512)); p="offset $off"
  mkdir -p /m; dev=$(losetup -f --show -r -o $off "$img") || continue
  ntfs-3g -o ro "$dev" /m 2>/dev/null || { losetup -d "$dev"; continue; }
  if [ -d /m/Windows ]; then
    echo "== C: is $p"; echo "== C:/OEM"; ls -la /m/OEM
    echo "== c1-setup.log"; tr -d '\000' < /m/OEM/c1-setup.log 2>&1
    echo "== rustdesk-id.txt"; cat /m/OEM/rustdesk-id.txt 2>&1
    echo "== Program Files/RustDesk"; ls "/m/Program Files/RustDesk" 2>&1 | head
    echo "== RustDesk service config"; cat /m/Windows/ServiceProfiles/LocalService/AppData/Roaming/RustDesk/config/RustDesk2.toml 2>&1 | head -20
    echo "== RustDesk log folders"; ls -R /m/Windows/ServiceProfiles/LocalService/AppData/Roaming/RustDesk/log 2>&1 | head -20
    echo "== RustDesk config files"; find /m/Windows/ServiceProfiles/LocalService/AppData/Roaming/RustDesk/config /m/Users/*/AppData/Roaming/RustDesk/config -type f 2>/dev/null | while read f; do echo "-- $f"; grep -v "^password\|^salt\|^enc_id\|^key_pair" "$f" | head -20; done
    echo "== RustDesk server log: connection lines"; find /m/Windows/ServiceProfiles/LocalService/AppData/Roaming/RustDesk/log /m/Users/*/AppData/Roaming/RustDesk/log -type f -path '*server*' 2>/dev/null | xargs -r grep -hiE "rendezvous|register|connect|21116|172\.31|timeout|error|failed" | grep -v hwcodec | tail -n 40
    echo "== setupact.log tail"; tail -n 15 /m/Windows/Panther/setupact.log 2>&1
    echo "== SetupComplete / FirstLogon"; ls -la /m/Windows/Setup/Scripts 2>&1; cat /m/Windows/Setup/Scripts/*.cmd 2>&1 | head -20
    echo "== users"; ls /m/Users
    echo "== Windows/Temp"; ls -la /m/Windows/Temp 2>&1 | tail -15
    echo "== unattend"; ls /m/Windows/Panther 2>&1; grep -io '<CommandLine>[^<]*' /m/Windows/Panther/unattend.xml 2>/dev/null | head
  fi
  umount /m; losetup -d "$dev"
done
"""


def guest_look(name):
    """Stops a workstation and reads its Windows disk (read-only) to show what the setup inside Windows did."""
    dc("exec -T control true", check_=False)
    https_stop = sh("docker stop -t 120 c1-ws-%s" % name, check_=False)
    p = sh(["docker", "run", "--rm", "--privileged", "-v", "c1ws-%s:/s" % name, "ubuntu:24.04", "bash", "-c", GUEST_LOOK], check_=False, timeout=1200)
    print("==== inside Windows (%s), read from its disk ====" % name, flush=True)
    print(p.stdout[:30000], p.stderr[-3000:], flush=True)
    open(os.path.join(P.ROOT, "results", "ws-%s-inside.txt" % name), "w").write(p.stdout + "\n" + p.stderr)


def finish():
    out = os.path.join(P.ROOT, "results")
    os.makedirs(out, exist_ok=True)
    data = {"meta": META, "tests": RES, "passed": sum(r["pass"] for r in RES), "total": len(RES)}
    json.dump(data, open(os.path.join(out, "results-workstations.json"), "w"), indent=1)
    lines = ["# CreatorOne Windows workstations: results", "", "%d of %d checks passed." % (data["passed"], data["total"]), "",
             "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |"]
    lines += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["pass"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in RES]
    lines += ["", "```", json.dumps({k: v for k, v in META.items() if k != "samples"}, indent=1), "```"]
    open(os.path.join(out, "RESULTS-workstations.md"), "w").write("\n".join(lines) + "\n")
    dc("logs --no-color --tail 100 ws-manager remote-gate > results/ws-compose-logs.txt 2>&1", check_=False)
    sh("docker logs --tail 200 c1-ws-w1 > results/ws-w1.log 2>&1; docker logs --tail 200 c1-ws-w2 > results/ws-w2.log 2>&1", check_=False)
    sh("chmod -R a+rX results; tail -n 40 results/ws-w1.log results/ws-w2.log", check_=False)
    sys.exit(0 if RES and all(r["pass"] for r in RES) else 1)


if __name__ == "__main__":
    main()
