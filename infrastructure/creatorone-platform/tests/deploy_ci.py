#!/usr/bin/env python3
"""Deployment test: a clean Ubuntu machine, one command, then the things a permanent
server has to survive. Run as root on a throwaway machine (GitHub's standard runner).

  sudo python3 tests/deploy_ci.py

Checks
  DP1 one-command install from the repository copy: everything up and healthy
  DP2 service data on the chosen data disk, backups on their own folder
  DP3 the sizing for this machine is what Docker enforces (memory and CPU caps)
  DP4 HTTPS front door: Git and the dashboard answer; the owner signs in
  DP5 install run a second time: same secrets, same owner, same repositories
  DP6 platform removed completely (containers gone), boot unit brings it back with the data
  DP7 power-cut style: Docker killed and started again; everything comes back by itself
  DP8 watchdog: a stopped service is started again within one watchdog run
  DP9 missed nightly backup: the watchdog makes one and it verifies
  M1  memory and speed of each AI model size on this machine (for the sizing table)
  M2  memory of the RISC-V lab during the biggest simulation build (Ibex OpenTitan)
Writes results/RESULTS-deploy.md and results/results-deploy.json.
"""
import hashlib, json, os, ssl, subprocess, sys, threading, time, urllib.request

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = "/opt/creatorone"
DATA = "/mnt/c1-docker"
BACK = "/mnt/c1-backups"
DOMAIN = "c1.test"
RES, META = [], {}
os.makedirs(os.path.join(SRC, "results"), exist_ok=True)


def sh(cmd, check=True, timeout=3600, cwd=HOME, env=None):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
    if check and p.returncode:
        raise RuntimeError("%s\n%s\n%s" % (cmd, p.stdout[-3000:], p.stderr[-3000:]))
    return p


def check(tid, name, ok, detail=""):
    RES.append({"id": tid, "name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + tid + " " + name + " | " + str(detail), flush=True)


def wait(fn, timeout=600, step=3):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(step)
    return None


def services():
    return sh("docker compose config --services").stdout.split()


def all_up():
    bad = []
    for s in services():
        if s == "restore":
            continue
        cid = sh("docker compose ps -q %s" % s, check=False).stdout.strip()
        if not cid:
            bad.append(s + ":missing"); continue
        st = sh("docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' " + cid).stdout.strip()
        if not st.startswith("running") or "starting" in st or "unhealthy" in st:
            bad.append(s + ":" + st)
    return bad


CTX = None


def ctx():
    global CTX
    if CTX is None:
        ca = sh("docker compose exec -T caddy cat /data/caddy/pki/authorities/local/root.crt").stdout
        CTX = ssl.create_default_context(cadata=ca)
    return CTX


def https(method, host, path, body=None, cookie=None):
    r = urllib.request.Request("https://%s.%s%s" % (host, DOMAIN, path), method=method,
                               data=json.dumps(body).encode() if body is not None else None)
    r.add_header("Content-Type", "application/json")
    if cookie:
        r.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(r, timeout=30, context=ctx()) as x:
            return x.status, x.read(), x.headers
    except urllib.error.HTTPError as e:
        return e.code, e.read(), e.headers


def login():
    pw = open(HOME + "/secrets/gitea_admin_password").read().strip()
    st, b, h = https("POST", "control", "/api/login", {"user": "jamee", "password": pw})
    return st, (h.get("Set-Cookie") or "").split(";")[0]


def digest(paths):
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(open(p, "rb").read())
    return h.hexdigest()[:16]


class Peak:
    def __init__(self, names):
        self.names, self.peak, self.stop_ = names, {}, False
        self.t = threading.Thread(target=self.run, daemon=True)

    def run(self):
        while not self.stop_:
            p = sh("docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}' " + " ".join(self.names), check=False)
            for line in p.stdout.splitlines():
                try:
                    n, mem, cpu = line.split("\t")
                    u = mem.split("/")[0].strip()
                    mb = float(u[:-3]) * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}[u[-3:]]
                    self.peak[n] = max(self.peak.get(n, 0), round(mb))
                except Exception:
                    pass
            time.sleep(1)

    def __enter__(self):
        self.t.start(); return self

    def __exit__(self, *a):
        self.stop_ = True; self.t.join()


def main():
    META["cpus"] = os.cpu_count()
    META["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    META["kvm"] = os.path.exists("/dev/kvm")
    with open("/etc/hosts", "a") as f:
        f.write("\n127.0.0.1 git.%s control.%s chat.%s\n" % (DOMAIN, DOMAIN, DOMAIN))
    env = dict(os.environ, C1_DOMAIN=DOMAIN, C1_DOCKER_ROOT=DATA, C1_BACKUP_DIR=BACK)

    # DP1
    t0 = time.time()
    p = subprocess.run("bash deploy/install.sh", shell=True, cwd=SRC, env=env, capture_output=True, text=True, timeout=5400)
    open(os.path.join(SRC, "results", "install-log.txt"), "w").write(p.stdout[-20000:] + "\n--- stderr ---\n" + p.stderr[-8000:])
    t_install = round(time.time() - t0)
    up_s = wait(lambda: not all_up(), 600) if p.returncode == 0 else None
    check("DP1", "One command installs the whole platform on a clean machine and every service comes up healthy",
          p.returncode == 0 and up_s is not None, "install %d s (exit %d); %d services; not healthy: %s" %
          (t_install, p.returncode, len(services()) if p.returncode == 0 else 0, all_up() if p.returncode == 0 else p.stderr[-400:]))
    if p.returncode:
        return finish()
    META["sizing"] = open(HOME + "/deploy/sizing-report.txt").read()

    # DP2
    root = sh("docker info -f '{{.DockerRootDir}}'").stdout.strip()
    vols = sh("docker volume inspect -f '{{.Mountpoint}}' $(docker volume ls -q --filter label=com.docker.compose.project=creatorone)").stdout.split()
    on_disk = all(v.startswith(DATA) for v in vols)
    bk_mount = sh("docker inspect -f '{{range .Mounts}}{{.Source}}={{.Destination}} {{end}}' $(docker compose ps -q control)").stdout
    check("DP2", "All service data lives on the chosen data disk; backups go to their own folder",
          root == DATA and on_disk and (BACK + "=/backups") in bk_mount,
          "Docker data folder %s; %d volumes, all on it: %s; backups folder mounted: %s" % (root, len(vols), on_disk, (BACK + "=/backups") in bk_mount))

    # DP3
    envf = dict(l.split("=", 1) for l in open(HOME + "/.env").read().splitlines() if "=" in l and not l.startswith("#"))

    def lim(s):
        o = sh("docker inspect -f '{{.HostConfig.Memory}} {{.HostConfig.NanoCpus}}' $(docker compose ps -q %s)" % s).stdout.split()
        return int(o[0]) // 2**20, int(o[1]) / 1e9

    def mb(v):
        return int(v[:-1]) * (1024 if v.endswith("g") else 1)
    o_mem, _ = lim("ollama"); l_mem, l_cpu = lim("riscv-lab")
    ok3 = o_mem == mb(envf["OLLAMA_MEM"]) and l_mem == mb(envf["C1_LAB_MEM"]) and l_cpu == float(envf["C1_LAB_CPUS"])
    wsr = sh("docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $(docker compose ps -q ws-manager)").stdout
    ok3 = ok3 and ("C1_WS_RESERVE_RAM_GB=" + envf["C1_WS_RESERVE_RAM_GB"]) in wsr
    check("DP3", "The sizing chosen for this machine is what Docker enforces",
          ok3, "AI cap %d MB (plan %s), RISC-V lab cap %d MB and %.0f cores (plan %s, %s), workstations keep %s GB back; models %s" %
          (o_mem, envf["OLLAMA_MEM"], l_mem, l_cpu, envf["C1_LAB_MEM"], envf["C1_LAB_CPUS"], envf["C1_WS_RESERVE_RAM_GB"], envf.get("C1_MODELS")))

    # DP4
    st_g, b_g, _ = https("GET", "git", "/api/healthz")
    st_c, b_c, _ = https("GET", "control", "/")
    st_l, cookie = login()
    st_s, b_s, _ = https("GET", "control", "/api/overview", cookie=cookie) if cookie else (0, b"", None)
    check("DP4", "HTTPS front door with the platform's own certificate: Git and the dashboard answer; the owner signs in",
          st_g == 200 and st_c == 200 and st_l == 200 and st_s == 200,
          "git %s, dashboard %s, sign-in %s, dashboard data %s" % (st_g, st_c, st_l, st_s))

    # DP5
    sec = [os.path.join(HOME, "secrets", f) for f in os.listdir(HOME + "/secrets")]
    before = digest(sec)
    repos0 = sh("docker compose exec -T gitea sh -c 'ls /data/git/repositories/*/ | wc -l'", check=False).stdout.strip()
    p2 = subprocess.run("bash deploy/install.sh", shell=True, cwd=SRC, env=dict(env, C1_SKIP_MODELS="1"), capture_output=True, text=True, timeout=3600)
    wait(lambda: not all_up(), 600)
    repos1 = sh("docker compose exec -T gitea sh -c 'ls /data/git/repositories/*/ | wc -l'", check=False).stdout.strip()
    CTX_reset()
    st_l2, _ = login()
    check("DP5", "Running the install again changes nothing that exists: same secrets, owner and repositories",
          p2.returncode == 0 and digest(sec) == before and repos0 == repos1 and st_l2 == 200,
          "second run exit %d; secrets same %s; repositories %s -> %s; sign-in %s" % (p2.returncode, digest(sec) == before, repos0, repos1, st_l2))

    # DP6 (the watchdog timer is paused so it cannot start things while we test the boot path)
    sh("systemctl stop creatorone-watchdog.timer")
    sh("systemctl stop creatorone.service")
    sh("docker compose down", timeout=600)
    gone = sh("docker compose ps -q").stdout.strip() == ""
    t0 = time.time()
    sh("systemctl start creatorone.service", timeout=900)
    back = wait(lambda: not all_up(), 600)
    CTX_reset()
    st_l3, _ = login()
    repos2 = sh("docker compose exec -T gitea sh -c 'ls /data/git/repositories/*/ | wc -l'", check=False).stdout.strip()
    check("DP6", "Platform removed completely, then the boot unit starts it again with all data kept",
          gone and back is not None and st_l3 == 200 and repos2 == repos1,
          "containers removed %s; healthy again in %s s; sign-in %s; repositories %s" % (gone, round(time.time() - t0) if back else None, st_l3, repos2))

    # DP7
    sh("systemctl kill -s KILL docker.service", check=False)
    time.sleep(3)
    t0 = time.time()
    sh("systemctl start docker.service", timeout=300)
    sh("systemctl restart creatorone.service", timeout=900)   # what boot does
    back = wait(lambda: not all_up(), 600)
    CTX_reset()
    st_l4, _ = login()
    check("DP7", "Power-cut style: Docker killed and started again; everything comes back by itself",
          back is not None and st_l4 == 200, "healthy again in %s s; sign-in %s" % (round(time.time() - t0) if back else None, st_l4))

    sh("systemctl start creatorone-watchdog.timer")
    # DP8
    sh("docker compose stop gitea")
    t0 = time.time()
    sh("systemctl start creatorone-watchdog.service", timeout=900)
    back = wait(lambda: not all_up(), 300)
    jl = sh("journalctl -u creatorone-watchdog.service --no-pager -n 30", check=False).stdout
    check("DP8", "Watchdog: a stopped service is started again within one watchdog run",
          back is not None and "gitea" in jl, "back in %s s; watchdog log mentions it: %s" % (round(time.time() - t0) if back else None, "gitea" in jl))

    # DP9
    before_n = len([d for d in os.listdir(BACK) if d.startswith("20")]) if os.path.isdir(BACK) else 0
    sh("find %s -maxdepth 1 -name '20*' -exec touch -d '2 days ago' {} +" % BACK, check=False)
    t0 = time.time()
    sh("systemctl start creatorone-watchdog.service", timeout=1800)
    names = sorted(d for d in os.listdir(BACK) if d.startswith("20"))
    ver = sh("docker compose exec -T control python -c \"from c1control import jobs; import json; print(json.dumps(jobs.verify_backup(jobs.latest_backup())))\"",
             check=False).stdout.strip()
    try:
        v = json.loads(ver.splitlines()[-1]); vok = bool(v.get("ok"))
    except Exception:
        v, vok = ver[-300:], False
    check("DP9", "Missed nightly backup: the watchdog makes one and it verifies",
          len(names) > before_n and vok, "backups %d -> %d in %d s; verify %s" % (before_n, len(names), round(time.time() - t0), v))

    # M2 (before M1, while the platform has all its memory)
    m2()
    # M1
    m1()
    return finish()


def CTX_reset():
    global CTX
    CTX = None


def m2():
    code = r'''
import json, time, urllib.request
tok = open("/run/secrets/riscv_lab_token").read().strip()
def call(m, p, b=None):
    r = urllib.request.Request("http://127.0.0.1:8090" + p, method=m, data=json.dumps(b).encode() if b else None, headers={"X-C1-Lab-Token": tok, "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(r, timeout=30).read())
j = call("POST", "/jobs", {"kind": "ibex-sim", "params": {"config": "opentitan"}, "by": "deploy-test"})["id"]
while True:
    s = call("GET", "/jobs/%d" % j)
    if s["state"] in ("done", "failed"):
        print(json.dumps({"state": s["state"], "result": s.get("result"), "error": s.get("error")})); break
    time.sleep(5)
'''
    t0 = time.time()
    with Peak(["creatorone-riscv-lab-1"]) as pk:
        p = sh("docker compose exec -T riscv-lab python3 -c '%s'" % code.replace("'", "'\"'\"'"), check=False, timeout=3600)
    try:
        r = json.loads(p.stdout.strip().splitlines()[-1])
    except Exception:
        r = {"state": "unknown", "out": (p.stdout + p.stderr)[-400:]}
    cap = sh("docker inspect -f '{{.HostConfig.Memory}}' $(docker compose ps -q riscv-lab)").stdout.strip()
    META["m2"] = {"peak_mb": pk.peak.get("creatorone-riscv-lab-1"), "cap_mb": int(cap) // 2**20, "seconds": round(time.time() - t0), "job": r}
    check("M2", "RISC-V lab memory during the biggest build (Ibex OpenTitan config) under this machine's lab cap",
          r.get("state") == "done", "peak %s MB of %s MB cap, %d s, job %s" % (META["m2"]["peak_mb"], META["m2"]["cap_mb"], META["m2"]["seconds"], r.get("state")))


def m1():
    ver = dict(l.split("=", 1) for l in open(HOME + "/.env").read().splitlines() if "=" in l and not l.startswith("#"))["OLLAMA_VERSION"]
    sh("docker compose stop ollama riscv-lab open-webui", check=False)
    sh("docker rm -f c1-measure", check=False)
    sh("docker run -d --name c1-measure -p 127.0.0.1:11500:11434 -v /mnt/c1-measure:/root/.ollama ollama/ollama:%s" % ver)
    wait(lambda: urllib.request.urlopen("http://127.0.0.1:11500/api/version", timeout=5).status == 200, 120)
    rows = []
    for model in ["qwen2.5:0.5b", "llama3.2:1b", "qwen2.5:3b", "qwen2.5:7b", "qwen2.5:14b"]:
        free_gb = int(open("/proc/meminfo").read().split("MemAvailable:")[1].split()[0]) / 2**20
        t0 = time.time()
        pull = sh("docker exec c1-measure ollama pull %s" % model, check=False, timeout=3600)
        t_pull = round(time.time() - t0)
        if pull.returncode:
            rows.append({"model": model, "error": "pull failed"}); continue
        with Peak(["c1-measure"]) as pk:
            body = json.dumps({"model": model, "prompt": "Write three sentences about a film studio.", "stream": False,
                               "options": {"num_predict": 128, "temperature": 0}}).encode()
            try:
                r = json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:11500/api/generate", data=body,
                                                                             headers={"Content-Type": "application/json"}), timeout=1800).read())
                tps = round(r["eval_count"] / (r["eval_duration"] / 1e9), 1)
                load = round(r.get("load_duration", 0) / 1e9, 1)
                err = None
            except Exception as e:
                tps, load, err = None, None, str(e)[:120]
        size = json.loads(urllib.request.urlopen("http://127.0.0.1:11500/api/tags").read())
        disk = next((round(m["size"] / 2**30, 2) for m in size["models"] if m["name"] == model), None)
        rows.append({"model": model, "ram_peak_gb": round(pk.peak.get("c1-measure", 0) / 1024, 2), "tokens_per_s": tps, "load_s": load,
                     "disk_gb": disk, "pull_s": t_pull, "free_ram_before_gb": round(free_gb, 1), "error": err})
        print("model", rows[-1], flush=True)
        sh("curl -s http://127.0.0.1:11500/api/generate -d '{\"model\":\"%s\",\"keep_alive\":0}'" % model, check=False)
        time.sleep(3)
        sh("docker exec c1-measure ollama rm %s" % model, check=False)
    META["m1"] = rows
    sh("docker rm -f c1-measure", check=False)
    sh("docker compose up -d", check=False)
    check("M1", "Memory and speed of each AI model size on this machine (CPU only)",
          all(r.get("tokens_per_s") for r in rows),
          "; ".join("%s %s GB RAM, %s tok/s" % (r["model"], r.get("ram_peak_gb"), r.get("tokens_per_s")) for r in rows))


def finish():
    ok = sum(r["ok"] for r in RES)
    json.dump({"meta": META, "results": RES}, open(os.path.join(SRC, "results", "results-deploy.json"), "w"), indent=1)
    md = ["# CreatorOne deployment test", "", "Machine: %s cores, %s GB RAM, virtualization %s" % (META.get("cpus"), META.get("ram_gb"), META.get("kvm")), "",
          "| Check | What | Result | Measured |", "|---|---|---|---|"]
    md += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["ok"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in RES]
    md += ["", "%d of %d checks pass." % (ok, len(RES)), "", "## Sizing chosen for this machine", "", "```", META.get("sizing", ""), "```"]
    open(os.path.join(SRC, "results", "RESULTS-deploy.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    return 0 if ok == len(RES) else 1


if __name__ == "__main__":
    sys.exit(main())
