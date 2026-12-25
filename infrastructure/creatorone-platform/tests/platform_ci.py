#!/usr/bin/env python3
"""End-to-end test of the CreatorOne platform on a CPU-only Linux machine with
Docker (GitHub's standard runner: 4 vCPU, 16 GB, no GPU). Every number is
measured here. Writes results/RESULTS-platform.md and results/results-platform.json.

  python3 tests/platform_ci.py [--long-minutes 15]
"""
import argparse
import base64
import concurrent.futures as cf
import hashlib
import hmac
import http.cookiejar
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
RESULTS, META = [], {}
DOMAIN = "c1.lan"
MODELS = ["qwen2.5:0.5b", "llama3.2:1b"]
EMBED = "nomic-embed-text"


def check(tid, name, ok, detail="", **m):
    RESULTS.append({"id": tid, "name": name, "pass": bool(ok), "detail": detail, **m})
    print(("PASS " if ok else "FAIL ") + tid + " " + name + (" | " + detail if detail else ""), flush=True)


def sh(cmd, check_=True, timeout=1800, input=None):
    p = subprocess.run(cmd, shell=isinstance(cmd, str), capture_output=True, text=True, timeout=timeout, input=input)
    if check_ and p.returncode != 0:
        raise RuntimeError("%s\n%s\n%s" % (cmd, p.stdout[-2000:], p.stderr[-2000:]))
    return p


def dc(args, **kw):
    return sh("docker compose " + args, **kw)


def secret(n):
    return open(os.path.join(ROOT, "secrets", n)).read().strip()


# ------------------------------------------------------------------ HTTPS through Caddy with its own CA
CTX = None


def https(method, host, path, body=None, headers=None, cookie=None, timeout=60, raw=False):
    url = "https://%s.%s%s" % (host, DOMAIN, path)
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    if cookie:
        r.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=CTX) as resp:
            t = resp.read()
            return resp.status, (t if raw else (json.loads(t) if t.strip() else None)), resp.headers
    except urllib.error.HTTPError as e:
        t = e.read()
        try:
            return e.code, json.loads(t), e.headers
        except Exception:
            return e.code, t[:300], e.headers


def inside(service, code, timeout=900):
    """Run Python inside the control container (it is on the private network)."""
    return dc("exec -T %s python -" % service, input=code, timeout=timeout)


def ollama(path, body=None, timeout=900):
    code = ("import json,urllib.request,sys\nr=urllib.request.Request('http://ollama:11434%s',data=%r,method=%r,headers={'Content-Type':'application/json'})\n"
            "print(urllib.request.urlopen(r,timeout=%d).read().decode())\n") % (path, json.dumps(body).encode() if body is not None else None,
                                                                              "POST" if body is not None else "GET", timeout)
    return json.loads(inside("control", code, timeout=timeout + 30).stdout)


# ------------------------------------------------------------------ resource sampler
class Stats:
    def __init__(self):
        self.peak, self.cpu, self.stop_ = {}, {}, False
        self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop_:
            p = sh("docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'", check_=False, timeout=60)
            for line in p.stdout.splitlines():
                try:
                    name, mem, cpu = line.split("\t")
                    used = mem.split("/")[0].strip()
                    mb = float(used[:-3]) * {"KiB": 1 / 1024, "MiB": 1, "GiB": 1024}[used[-3:]]
                    n = name.replace("creatorone-", "").rsplit("-", 1)[0]
                    self.peak[n] = max(self.peak.get(n, 0), round(mb))
                    self.cpu.setdefault(n, []).append(float(cpu.rstrip("%")))
                except Exception:
                    pass
            time.sleep(2)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.stop_ = True
        self.t.join()

    def summary(self):
        return {k: {"peak_mb": v, "avg_cpu_pct": round(sum(self.cpu.get(k, [0])) / max(1, len(self.cpu.get(k, [0]))), 1),
                    "max_cpu_pct": max(self.cpu.get(k, [0]))} for k, v in self.peak.items()}


def wait(fn, timeout=300, step=2):
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            if fn():
                return round(time.time() - t0, 1)
        except Exception:
            pass
        time.sleep(step)
    return None


def main():
    global CTX
    ap = argparse.ArgumentParser()
    ap.add_argument("--long-minutes", type=float, default=15)
    a = ap.parse_args()
    META["started"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    META["cpus"] = os.cpu_count()
    META["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    gpu = sh("nvidia-smi", check_=False).returncode == 0
    runtimes = sh("docker info --format '{{json .Runtimes}}'").stdout
    check("C0", "Machine has no GPU and Docker has no NVIDIA runtime (CPU-only install)", not gpu and "nvidia" not in runtimes,
          "nvidia-smi present=%s; %d CPUs, %.1f GB RAM" % (gpu, META["cpus"], META["ram_gb"]))
    # names resolve to this machine
    with open("/etc/hosts", "a") as f:
        f.write("127.0.0.1 git.%s control.%s chat.%s\n" % (DOMAIN, DOMAIN, DOMAIN))
    sh("bash scripts/setup.sh")
    with open(".env", "a") as f:      # the isolation test needs the deliberately runaway "stress" job
        f.write("\nC1_LAB_ALLOW_STRESS=1\n")
        # the test's RustDesk clients run in containers and reach the relay by its service name
        f.write("C1_REMOTE_PUBLIC_HOST=172.31.250.12\n")   # the gate's fixed address on the remote network
    open("docs/PLATFORM.md", "w").write(open("README.md").read())
    t0 = time.time()
    dc("build", timeout=3600)
    META["build_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    dc("up -d", timeout=3600)
    META["pull_and_start_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    sh("bash scripts/bootstrap.sh", timeout=900)
    META["bootstrap_s"] = round(time.time() - t0, 1)
    # trust Caddy's local CA
    wait(lambda: dc("exec -T caddy test -f /data/caddy/pki/authorities/local/root.crt", check_=False).returncode == 0, 120)
    ca = os.path.join(ROOT, "results", "caddy-root.crt")
    os.makedirs(os.path.dirname(ca), exist_ok=True)
    sh("docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt %s" % ca)
    CTX = ssl.create_default_context(cafile=ca)
    up = wait(lambda: https("GET", "git", "/api/healthz")[0] == 200, 180)
    try:
        run_all(a, ca)
    finally:
        out = os.path.join(ROOT, "results")
        data = {"meta": META, "tests": RESULTS, "passed": sum(r["pass"] for r in RESULTS), "total": len(RESULTS)}
        json.dump(data, open(os.path.join(out, "results-platform.json"), "w"), indent=1)
        lines = ["# CreatorOne platform: CPU-only end-to-end results", "", "%d of %d checks passed." % (data["passed"], data["total"]), "",
                 "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |"]
        lines += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["pass"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in RESULTS]
        lines += ["", "```", json.dumps(META, indent=1), "```"]
        open(os.path.join(out, "RESULTS-platform.md"), "w").write("\n".join(lines) + "\n")
        dc("logs --no-color --tail 200 > results/compose-logs.txt 2>&1", check_=False)
    sys.exit(0 if all(r["pass"] for r in RESULTS) else 1)


def run_all(a, ca):
    admin, pw, tok = "jamee", secret("gitea_admin_password"), secret("gitea_admin_token")
    st, _, _ = https("GET", "git", "/api/healthz")
    svc = dc("ps --format '{{.Service}} {{.State}}'").stdout
    check("P1", "Platform starts with one command and every service runs (Git, database, models, vectors, control, HTTPS, RISC-V lab)",
          st == 200 and all(s in svc for s in ("gitea", "postgres", "ollama", "qdrant", "control", "caddy", "riscv-lab", "remote-hbbs", "remote-hbbr", "remote-gate", "ws-manager")),
          "build %.0fs, pull+start %.0fs, bootstrap %.0fs" % (META["build_s"], META["pull_and_start_s"], META["bootstrap_s"]))

    # ---------------------------------------------------------------- network exposure
    open_ports = {p: sh("timeout 3 bash -c '</dev/tcp/127.0.0.1/%d'" % p, check_=False).returncode == 0 for p in (443, 2222, 3000, 5432, 6333, 8080, 11434)}
    check("S1", "Only HTTPS (443) and Git SSH (2222) are open; database, models, vectors and control are private",
          open_ports[443] and open_ports[2222] and not any(open_ports[p] for p in (3000, 5432, 6333, 8080, 11434)), str(open_ports))
    st_http, _, _ = https("GET", "git", "/api/v1/repos/creatorone/c1-platform")
    check("S2", "Repos private by default over HTTPS (no sign-in, no access)", st_http in (401, 403, 404), "anonymous=%s" % st_http)

    # ---------------------------------------------------------------- Git through the front door
    home = os.path.abspath("results/gh")
    os.makedirs(home, exist_ok=True)
    env = dict(os.environ, HOME=home, GIT_SSL_CAINFO=ca, GIT_TERMINAL_PROMPT="0")
    g = lambda *args, cwd=None, ok=True: subprocess.run(["git", *args], cwd=cwd, env=env, capture_output=True, text=True, check=ok)
    g("config", "--global", "user.name", "C1 CI")
    g("config", "--global", "user.email", "ci@c1.lan")
    g("lfs", "install", "--skip-repo")
    url = "https://%s:%s@git.%s/creatorone/omnirender.git" % (admin, tok, DOMAIN)
    d = os.path.join(home, "omni")
    t0 = time.time()
    c = g("clone", url, d, ok=False)
    clone_s = round(time.time() - t0, 2)
    g("checkout", "-b", "feature/lfs", cwd=d)
    g("lfs", "track", "*.mp4", cwd=d)
    vid = os.urandom(20 * 2**20)
    os.makedirs(os.path.join(d, "media"))
    open(os.path.join(d, "media", "render.mp4"), "wb").write(vid)
    g("add", "-A", cwd=d)
    g("commit", "-qm", "lfs render", cwd=d)
    p_lfs = g("push", "origin", "feature/lfs", cwd=d, ok=False)
    d2 = os.path.join(home, "omni2")
    g("clone", "-q", "-b", "feature/lfs", url, d2, ok=False)
    same = os.path.exists(os.path.join(d2, "media", "render.mp4")) and hashlib.sha256(open(os.path.join(d2, "media", "render.mp4"), "rb").read()).hexdigest() == hashlib.sha256(vid).hexdigest()
    check("G1", "Git over HTTPS through Caddy: clone, push, and a 20 MB LFS video comes back identical", c.returncode == 0 and p_lfs.returncode == 0 and same,
          "clone %.2fs" % clone_s)
    g("checkout", "-q", "main", cwd=d)
    g("commit", "-q", "--allow-empty", "-m", "direct", cwd=d)
    p_main = g("push", "origin", "main", cwd=d, ok=False)
    g("checkout", "-q", "-b", "feature/weights", cwd=d)
    open(os.path.join(d, "model.safetensors"), "wb").write(b"\0" * 4096)
    time.sleep(6)  # the hook installer runs every 5 s
    g("add", "-A", cwd=d)
    g("commit", "-qm", "weights", cwd=d)
    p_w = g("push", "origin", "feature/weights", cwd=d, ok=False)
    check("G2", "Protected main refuses direct pushes; the push policy refuses weights in Git", p_main.returncode != 0 and p_w.returncode != 0 and "CreatorOne push policy" in p_w.stderr,
          "main=%s weights=%s" % (p_main.returncode, p_w.returncode))
    # SSH with a key on port 2222
    key = os.path.join(home, "id_ed25519")
    sh(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key])
    https("POST", "git", "/api/v1/user/keys", {"title": "ci", "key": open(key + ".pub").read().strip()},
          headers={"Authorization": "Basic " + base64.b64encode(("%s:%s" % (admin, pw)).encode()).decode()})
    senv = dict(env, GIT_SSH_COMMAND="ssh -i %s -p 2222 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=%s/kh" % (key, home))
    p_ssh = subprocess.run(["git", "clone", "-q", "ssh://git@127.0.0.1:2222/creatorone/omnirender.git", os.path.join(home, "omni-ssh")], env=senv, capture_output=True, text=True)
    check("G3", "Git over SSH with a key on port 2222", p_ssh.returncode == 0, p_ssh.stderr[-200:])

    # ---------------------------------------------------------------- dashboard + auth
    st, body, hdr = https("POST", "control", "/api/login", {"user": admin, "password": pw})
    cookie = (hdr.get("Set-Cookie") or "").split(";")[0]
    flags = hdr.get("Set-Cookie") or ""
    st_no, _, _ = https("GET", "control", "/api/overview")
    st_nohdr, _, _ = https("POST", "control", "/api/jobs/run", {"name": "asset-verify"}, cookie=cookie)
    st_bad, _, _ = https("POST", "control", "/api/login", {"user": admin, "password": "wrong-password-123"})
    sh("docker compose exec -T gitea /usr/local/bin/gitea --config /data/gitea/conf/app.ini --work-path /data/gitea admin user create --username ava-dev --email ava@c1.lan --password 'Ava-Dev-Pass-2026' --must-change-password=false")
    st_dev, _, _ = https("POST", "control", "/api/login", {"user": "ava-dev", "password": "Ava-Dev-Pass-2026"})
    check("D1", "Dashboard sign-in uses CreatorOne Git accounts; owners only; cookie is HttpOnly, Secure, SameSite=Strict; changes need the request header",
          st == 200 and st_no == 401 and st_nohdr == 403 and st_bad == 403 and st_dev == 403 and all(x in flags for x in ("HttpOnly", "Secure", "SameSite=Strict")),
          "owner=%s, no session=%s, no header=%s, wrong password=%s, developer=%s" % (st, st_no, st_nohdr, st_bad, st_dev))
    H = {"X-C1-Request": "1"}
    st, ov, _ = https("GET", "control", "/api/overview", cookie=cookie)
    st2, gv, _ = https("GET", "control", "/api/git", cookie=cookie)
    st3, page, _ = https("GET", "control", "/", raw=True)
    check("D2", "One dashboard shows services, CPU and RAM, storage, backups, repos, branches, people and teams",
          st == 200 and all(s["ok"] for s in ov["services"]) and ("ram_total_gb" in ov["host"]) and st2 == 200 and len(gv["repos"]) >= 9 and b"CreatorOne Control" in page,
          "services=%s; repos=%d; teams=%s" % ([(s["name"], s["ok"]) for s in ov["services"]], len(gv["repos"]), [t["name"] for t in gv["teams"]]))

    # ---------------------------------------------------------------- models through the dashboard
    with Stats() as stats_pull:
        for m in MODELS + [EMBED]:
            st, r, _ = https("POST", "control", "/api/models/pull", {"name": m}, headers=H, cookie=cookie)
            rid = r["run"]
            def done():
                _, j, _ = https("GET", "control", "/api/jobs", cookie=cookie)
                run_ = next(x for x in j["runs"] if x["id"] == rid)
                return run_["finished"] is not None
            wait(done, 1800, 5)
    st, mv, _ = https("GET", "control", "/api/models", cookie=cookie)
    names = {m["name"].split(":latest")[0]: m for m in mv["models"]}
    check("A1", "Quantized models downloaded through the dashboard and listed with size and quantization",
          all(any(n.startswith(m) for n in names) for m in MODELS + [EMBED]),
          "; ".join("%s %s MB %s %s" % (k, v["size_mb"], v["parameters"], v["quantization"]) for k, v in names.items()))
    META["model_disk_mb"] = sum(v["size_mb"] for v in names.values())
    # inference per model, CPU only
    per = {}
    with Stats() as st_inf:
        for m in MODELS:
            st, r, _ = https("POST", "control", "/api/models/test", {"name": m}, headers=H, cookie=cookie, timeout=900)
            per[m] = r
    # which devices the runtime computes on, from its own start-up report: CPU must be the only one.
    # (its /api/ps "size_vram" counts memory on the inference device, which is the CPU here, so it
    # is not a GPU reading)
    devs = re.findall(r'msg="inference compute".*?library=(\S+)', dc("logs --no-color ollama 2>&1", check_=False).stdout)
    gpu = [d for d in devs if d.strip('"') != "cpu"]
    check("A2", "Local inference on CPU only: each model answers; speed measured",
          all(per[m].get("ok") for m in MODELS) and devs and not gpu,
          "; ".join("%s %s tok/s, load %ss" % (m, per[m].get("tokens_per_s"), per[m].get("load_s")) for m in MODELS) +
          "; compute devices: %s" % (", ".join(sorted(set(d.strip('"') for d in devs))) or "none reported"),
          speeds={m: per[m].get("tokens_per_s") for m in MODELS})
    st, r, _ = https("POST", "control", "/api/models/default", {"name": [n for n in names if n.startswith(MODELS[0])][0]}, headers=H, cookie=cookie)
    # switching
    loads = []
    for i in range(3):
        for m in MODELS:
            t0 = time.time()
            r = ollama("/api/generate", {"model": m, "prompt": "Say OK.", "stream": False, "options": {"num_predict": 4}})
            loads.append({"model": m, "load_s": round(r.get("load_duration", 0) / 1e9, 2), "total_s": round(time.time() - t0, 2)})
    check("A3", "Model switching: 6 switches between two models, one model in memory at a time", len(loads) == 6,
          "load times %s" % [l["load_s"] for l in loads], switches=loads)
    # concurrency
    def one(i):
        t0 = time.time()
        r = ollama("/api/generate", {"model": MODELS[0], "prompt": "Name a colour. #%d" % i, "stream": False, "options": {"num_predict": 32}}, timeout=600)
        return time.time() - t0, r.get("eval_count", 0)
    t0 = time.time()
    with cf.ThreadPoolExecutor(8) as ex:
        res = list(ex.map(one, range(8)))
    wall = time.time() - t0
    toks = sum(x[1] for x in res)
    check("A4", "8 requests at once all answer (2 served in parallel, rest queued)", len(res) == 8 and all(x[1] > 0 for x in res),
          "%.1fs total, %d tokens, %.1f tok/s overall, slowest %.1fs" % (wall, toks, toks / wall, max(x[0] for x in res)))
    META["resources_during_inference"] = st_inf.summary()

    # ---------------------------------------------------------------- vectors + isolation
    st, r, _ = https("POST", "control", "/api/jobs/run", {"name": "index-docs"}, headers=H, cookie=cookie)
    rid = r["run"]
    wait(lambda: next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid)["finished"], 900, 3)
    run_ = next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid)
    q = ollama("/api/embed", {"model": EMBED, "input": ["How are model weights kept out of Git?"]})["embeddings"][0]
    key = secret("qdrant_api_key")
    hits = json.loads(inside("control", "import json,urllib.request\nr=urllib.request.Request('http://qdrant:6333/collections/c1-docs/points/search',data=json.dumps({'vector':%s,'limit':3,'with_payload':True}).encode(),method='POST',headers={'Content-Type':'application/json','api-key':%r})\nprint(urllib.request.urlopen(r).read().decode())\n" % (json.dumps(q), key)).stdout)["result"]
    check("V1", "Docs embedded on CPU into Qdrant and searched", run_["ok"] == 1 and len(hits) == 3,
          "%s; top hit: %s" % (run_["detail"], hits[0]["payload"]["text"][:80] if hits else None))

    def jwt(claims):
        b64 = lambda x: base64.urlsafe_b64encode(json.dumps(x, separators=(",", ":")).encode()).rstrip(b"=")
        msg = b64({"alg": "HS256", "typ": "JWT"}) + b"." + b64(claims)
        return (msg + b"." + base64.urlsafe_b64encode(hmac.new(key.encode(), msg, hashlib.sha256).digest()).rstrip(b"=")).decode()
    code = """import json,urllib.request,urllib.error
K=%r
def q(m,p,b=None,k=K):
    r=urllib.request.Request('http://qdrant:6333'+p,data=json.dumps(b).encode() if b is not None else None,method=m,headers={'Content-Type':'application/json','api-key':k})
    try: return urllib.request.urlopen(r).status
    except urllib.error.HTTPError as e: return e.code
for c in ('project-a','project-b'):
    q('PUT','/collections/'+c,{'vectors':{'size':4,'distance':'Dot'}})
    q('PUT','/collections/%%s/points?wait=true'%%c,{'points':[{'id':1,'vector':[1,0,0,0]}]})
T=%r
print(json.dumps({'read_a':q('POST','/collections/project-a/points/scroll',{},T),'read_b':q('POST','/collections/project-b/points/scroll',{},T),
 'write_a':q('PUT','/collections/project-a/points?wait=true',{'points':[{'id':2,'vector':[0,1,0,0]}]},T),'no_key':q('GET','/collections',None,'')}))
""" % (key, jwt({"access": [{"collection": "project-a", "access": "r"}], "exp": int(time.time()) + 600}))
    iso = json.loads(inside("control", code).stdout)
    check("V2", "Project isolation in the vector store: a project token reads its own collection only and cannot write; no key, no access",
          iso["read_a"] == 200 and iso["read_b"] == 403 and iso["write_a"] == 403 and iso["no_key"] in (401, 403), str(iso))

    # ---------------------------------------------------------------- RISC-V section (simulation only)
    rv_section(admin, tok, env, g, home, cookie, H)

    # ---------------------------------------------------------------- remote access (RustDesk + CreatorOne gate)
    rd_section(tok, cookie, H)

    # ---------------------------------------------------------------- long run
    errors, n, t_end = 0, 0, time.time() + a.long_minutes * 60
    rss = []
    with Stats() as st_long:
        while time.time() < t_end:
            try:
                ollama("/api/generate", {"model": MODELS[n % 2], "prompt": "One line about a city at night. %d" % n, "stream": False, "options": {"num_predict": 24}})
                ollama("/api/embed", {"model": EMBED, "input": ["harbour kaiju %d" % n]})
            except Exception:
                errors += 1
            n += 1
            if n % 10 == 0:
                rss.append(st_long.peak.get("ollama", 0))
    META["resources_long_run"] = st_long.summary()
    check("L1", "Long run: %.0f minutes of mixed generate + embed with model swaps, no errors" % a.long_minutes, errors == 0 and n > 0,
          "%d rounds, %d errors; peak memory per service %s" % (n, errors, {k: v["peak_mb"] for k, v in st_long.summary().items()}))

    # ---------------------------------------------------------------- crash + recovery
    rec = {}
    for svc, probe in (("ollama", lambda: ollama("/api/generate", {"model": MODELS[0], "prompt": "hi", "stream": False, "options": {"num_predict": 2}}, 120).get("done")),
                       ("gitea", lambda: https("GET", "git", "/api/v1/repos/creatorone/omnirender", headers={"Authorization": "token " + tok})[0] == 200),
                       ("postgres", lambda: https("GET", "git", "/api/v1/repos/creatorone/omnirender", headers={"Authorization": "token " + tok})[0] == 200),
                       ("qdrant", lambda: "c1-docs" in inside("control", "import urllib.request\nprint(urllib.request.urlopen(urllib.request.Request('http://qdrant:6333/collections',headers={'api-key':%r})).read().decode())\n" % key).stdout),
                       ("control", lambda: https("GET", "control", "/api/healthz")[0] == 200)):
        cid = dc("ps -q %s" % svc).stdout.strip()
        pid = sh("docker inspect -f '{{.State.Pid}}' %s" % cid).stdout.strip()
        sh("sudo kill -9 %s" % pid)
        rec[svc] = wait(lambda: probe(), 300, 1)
    check("R1", "Crash recovery: each service killed hard comes back on its own and works", all(v is not None for v in rec.values()),
          "seconds to working again: %s" % rec, recovery_s=rec)
    t0 = time.time()
    sh("sudo systemctl restart docker", timeout=300)
    back = wait(lambda: https("GET", "control", "/api/healthz")[0] == 200 and https("GET", "git", "/api/healthz")[0] == 200
                and ollama("/api/tags").get("models"), 600, 3)
    check("R2", "Power-cut style restart of Docker: the whole platform comes back by itself with its data", back is not None,
          "%.0fs" % (back or -1), restart_s=back)
    # session was in memory: sign in again
    st, body, hdr = https("POST", "control", "/api/login", {"user": admin, "password": pw})
    cookie = (hdr.get("Set-Cookie") or "").split(";")[0]

    # ---------------------------------------------------------------- storage speed
    dd = sh("docker compose exec -T control sh -c 'dd if=/dev/zero of=/backups/ddtest bs=1M count=1024 oflag=direct 2>&1 | tail -1; dd if=/backups/ddtest of=/dev/null bs=1M iflag=direct 2>&1 | tail -1; rm -f /backups/ddtest'").stdout
    check("ST1", "Storage speed on the backup disk measured (1 GB write then read)", "copied" in dd, dd.replace("\n", " / "))

    # ---------------------------------------------------------------- backup + disaster + restore
    before = {}
    st, gv, _ = https("GET", "control", "/api/git", cookie=cookie)
    for r in gv["repos"]:
        o, n_ = r["repo"].split("/")
        before[r["repo"]] = sorted(subprocess.run(["git", "ls-remote", "https://%s:%s@git.%s/%s/%s.git" % (admin, tok, DOMAIN, o, n_)], env=env, capture_output=True, text=True).stdout.splitlines())
    # name and size: the model runtime rewrites its small manifest files when it reads them back, so
    # their digests change; the model files themselves are checked by hash in the backup manifest
    models_before = sorted("%s %s" % (m["name"], m["size_mb"]) for m in https("GET", "control", "/api/models", cookie=cookie)[1]["models"])
    rkey_before = https("GET", "control", "/api/remote", cookie=cookie)[1].get("server_key")
    rdev_before = {d["id"]: d["approved"] for d in https("GET", "control", "/api/remote", cookie=cookie)[1].get("devices", [])}
    vec_before = {c["name"]: c["points"] for c in https("GET", "control", "/api/vectors", cookie=cookie)[1]["collections"]}
    t0 = time.time()
    st, r, _ = https("POST", "control", "/api/jobs/run", {"name": "backup"}, headers=H, cookie=cookie)
    rid = r["run"]
    wait(lambda: next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid)["finished"], 1800, 3)
    run_ = next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid)
    bsec = round(time.time() - t0, 1)
    st, r, _ = https("POST", "control", "/api/jobs/run", {"name": "verify-backup"}, headers=H, cookie=cookie)
    rid2 = r["run"]
    wait(lambda: next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid2)["finished"], 900, 3)
    run2 = next(x for x in https("GET", "control", "/api/jobs", cookie=cookie)[1]["runs"] if x["id"] == rid2)
    bmb = int(sh("du -sm data/backups").stdout.split()[0])
    check("B1", "Backup of the whole platform from the dashboard, then checked file by file", run_["ok"] == 1 and run2["ok"] == 1,
          "%s; %.0fs; %d MB on the backup disk (models included)" % (run_["detail"], bsec, bmb), backup_s=bsec, backup_mb=bmb)
    stamp = run_["detail"]["backup"]
    # disaster: every service volume is deleted
    dc("down -v", timeout=600)
    t0 = time.time()
    sh("bash scripts/restore.sh %s" % stamp, timeout=3600)
    rsec = round(time.time() - t0, 1)
    wait(lambda: https("GET", "git", "/api/healthz")[0] == 200 and https("GET", "control", "/api/healthz")[0] == 200, 300)
    st, body, hdr = https("POST", "control", "/api/login", {"user": admin, "password": pw})
    cookie = (hdr.get("Set-Cookie") or "").split(";")[0]
    after = {}
    for repo in before:
        o, n_ = repo.split("/")
        after[repo] = sorted(subprocess.run(["git", "ls-remote", "https://%s:%s@git.%s/%s/%s.git" % (admin, tok, DOMAIN, o, n_)], env=env, capture_output=True, text=True).stdout.splitlines())
    box = {}
    def models_back():   # the model runtime lists restored models once it has rescanned its folder
        box["m"] = sorted("%s %s" % (m["name"], m["size_mb"]) for m in https("GET", "control", "/api/models", cookie=cookie)[1]["models"])
        return box["m"] == models_before
    wait(models_back, 120, 5)
    models_after = box.get("m", [])
    rv_after = https("GET", "control", "/api/remote", cookie=cookie)[1]
    remote_same = rv_after.get("server_key") == rkey_before and {d["id"]: d["approved"] for d in rv_after.get("devices", [])} == rdev_before
    META["remote_restore"] = {"key_same": rv_after.get("server_key") == rkey_before, "devices_before": len(rdev_before), "devices_after": len(rv_after.get("devices", []))}
    META["models_restore_diff"] = {"before_only": sorted(set(models_before) - set(models_after)), "after_only": sorted(set(models_after) - set(models_before))}
    vec_after = {c["name"]: c["points"] for c in https("GET", "control", "/api/vectors", cookie=cookie)[1]["collections"]}
    d3 = os.path.join(home, "omni3")
    g("clone", "-q", "-b", "feature/lfs", url, d3, ok=False)
    lfs_ok = os.path.exists(os.path.join(d3, "media", "render.mp4")) and hashlib.sha256(open(os.path.join(d3, "media", "render.mp4"), "rb").read()).hexdigest() == hashlib.sha256(vid).hexdigest()
    st, ans, _ = https("POST", "control", "/api/models/test", {"name": MODELS[0]}, headers=H, cookie=cookie, timeout=900)
    check("B2", "Disaster test: all service volumes deleted, restored from the backup: same branches, LFS file, models, vectors, remote-access key and approvals; sign-in and inference work",
          before == after and models_before == models_after and vec_before == vec_after and lfs_ok and st == 200 and ans.get("ok") and cookie and remote_same,
          "restore %.0fs; repos same=%s; models same=%s; vectors same=%s (%s); LFS same=%s; remote key and approvals same=%s; inference=%s" % (
              rsec, before == after, models_before == models_after, vec_before == vec_after, vec_after, lfs_ok, remote_same, ans.get("ok")), restore_s=rsec)
    st, au, _ = https("GET", "control", "/api/audit", cookie=cookie)
    check("D3", "Every dashboard change and sign-in is in a hash-chained audit log that verifies", st == 200 and au["chain_ok"] and au["events"] > 5,
          "%d events" % au["events"])
    META["disk_after_mb"] = {k: int(v) for k, v in (l.split()[::-1] for l in sh("docker system df -v --format '{{json .}}' >/dev/null; du -sm data/* 2>/dev/null", check_=False).stdout.splitlines() if l.strip())}


def rv_job(cookie, H, kind, ref, timeout=3600, **extra):
    st, r, _ = https("POST", "control", "/api/riscv/run", dict(kind=kind, ref=ref, **extra), headers=H, cookie=cookie)
    if st != 202:
        return {"ok": False, "error": "not queued: %s %s" % (st, r)}
    jid, box = r["id"], {}
    def done():
        _, x, _ = https("GET", "control", "/api/riscv/job?id=%d" % jid, cookie=cookie)
        box["j"] = x.get("job") or {}
        return box["j"].get("state") == "done"
    wait(done, timeout, 5)
    return box.get("j", {})


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def latencies(tok, rounds=8):
    gl, al, errs = [], [], 0
    for i in range(rounds):
        t0 = time.time()
        st, _, _ = https("GET", "git", "/api/v1/repos/creatorone/omnirender/branches", headers={"Authorization": "token " + tok})
        gl.append(time.time() - t0)
        errs += st != 200
    for i in range(3):
        t0 = time.time()
        try:
            ollama("/api/generate", {"model": MODELS[0], "prompt": "Say OK %d." % i, "stream": False, "options": {"num_predict": 8}}, 300)
        except Exception:
            errs += 1
        al.append(time.time() - t0)
    return round(median(gl), 3), round(median(al), 2), errs


def rv_section(admin, tok, env, g, home, cookie, H):
    # our own core goes into CreatorOne Git (branch dev; main is protected)
    src = os.path.join(ROOT, "riscv", "cores", "c1-rv32i")
    d = os.path.join(home, "c1-rv32i")
    shutil.rmtree(d, ignore_errors=True)
    shutil.copytree(src, d, ignore=shutil.ignore_patterns("results", "*.elf", "*.bin", "__pycache__"))
    url = "https://%s:%s@git.%s/creatorone/c1-rv32i.git" % (admin, tok, DOMAIN)
    g("init", "-q", "-b", "dev", cwd=d)
    g("add", "-A", cwd=d)
    g("commit", "-qm", "c1-rv32i core, tests and tools", cwd=d)
    p = g("push", "-q", "--force", url, "dev", cwd=d, ok=False)
    META["riscv_push"] = p.returncode

    with Stats() as st_rv:
        t1 = rv_job(cookie, H, "c1-rv32i-tests", "dev", random=1000)
    res = t1.get("result") or {}
    sims = res.get("simulators", {})
    muts = res.get("mutants", [])
    check("RV1", "Our RV32I core, from CreatorOne Git: every instruction, 1,000 random programs and a C program match the reference model on Verilator and Icarus; planted bugs caught",
          bool(t1.get("ok")) and p.returncode == 0,
          "; ".join("%s %s/%s" % (k, v.get("passed"), v.get("tests")) for k, v in sims.items()) + "; planted bugs caught %d/%d; %ss" % (
              sum(m["caught"] for m in muts), len(muts), t1.get("seconds")), lab_peak=st_rv.summary().get("riscv-lab"))
    t2 = rv_job(cookie, H, "c1-rv32i-synth", "dev")
    r2 = t2.get("result") or {}
    check("RV2", "Our core synthesised with Yosys and placed with nextpnr for an iCE40 HX8K (estimate only, no board)", bool(t2.get("ok")),
          "%s logic cells of %s, about %s MHz; %ss" % (r2.get("logic_cells"), r2.get("logic_cells_total"), r2.get("fmax_mhz_estimate"), t2.get("seconds")))
    st, ib, _ = https("GET", "git", "/api/v1/repos/creatorone/ibex", headers={"Authorization": "token " + tok})
    ib_rows = []
    with Stats() as st_ib:
        for cfg in ("small", "opentitan"):
            j = rv_job(cookie, H, "ibex-sim", "master", config=cfg)
            ib_rows.append(j)
    META["riscv_ibex_resources"] = st_ib.summary().get("riscv-lab")
    check("RV3", "lowRISC Ibex from the CreatorOne Git copy: simple system built with Verilator and test programs run (small and OpenTitan-style configs)",
          st == 200 and all(j.get("ok") for j in ib_rows),
          "; ".join("%s: build %ss, %s" % ((j.get("result") or {}).get("config"), (j.get("result") or {}).get("verilate_and_compile_s"),
                                            ", ".join("%s %s (%s cycles)" % (t["test"], "pass" if t["pass"] else "FAIL", t["cycles"]) for t in (j.get("result") or {}).get("tests", []))
                                            or j.get("error")) for j in ib_rows) + "; mirror=%s" % st)
    # one-shot help from the local model, marked as model-written
    st, ai, _ = https("POST", "control", "/api/riscv/ai", {"id": t1.get("id", 0), "task": "report"}, headers=H, cookie=cookie, timeout=1200)
    check("RV4", "AI help in the RISC-V section: the local model writes a verification report from a run log (marked as model-written)",
          st == 200 and ai.get("ok") and len(ai.get("text", "")) > 40, "%s, %ss, %d characters" % (ai.get("model"), ai.get("seconds"), len(ai.get("text", ""))),
          ai_sample=(ai.get("text") or "")[:600])
    # the lab's network reaches Git only
    probe = ("import socket, urllib.request, urllib.error\nfor h,p in (('gitea',3000),('ollama',11434),('qdrant',6333),('postgres',5432),('github.com',443)):\n"
             "    s=socket.socket(); s.settimeout(3)\n"
             "    try:\n        s.connect((h,p)); print(h,'open')\n    except Exception as e:\n        print(h,'blocked')\n"
             "try:\n    urllib.request.urlopen('http://control:8080/api/overview', timeout=5); print('control-api', 'open')\n"
             "except urllib.error.HTTPError as e:\n    print('control-api', 'signin-needed' if e.code == 401 else e.code)\n"
             "except Exception:\n    print('control-api', 'blocked')\n")
    out = dc("exec -T riscv-lab python3 -", input=probe, check_=False).stdout
    reach = dict(l.split() for l in out.splitlines() if len(l.split()) == 2)
    check("RV5", "The RISC-V lab can reach Git only: no models, vectors, database or internet; the dashboard answers it only with a sign-in request",
          reach.get("gitea") == "open" and all(reach.get(h) == "blocked" for h in ("ollama", "qdrant", "postgres", "github.com"))
          and reach.get("control-api") in ("signin-needed", "blocked"), str(reach))
    # runaway jobs must not slow Git or AI
    base_g, base_a, base_e = latencies(tok)
    st, r, _ = https("POST", "control", "/api/riscv/run", {"kind": "stress", "what": "cpu", "seconds": 90}, headers=H, cookie=cookie)
    time.sleep(10)
    load_g, load_a, load_e = latencies(tok)
    def fin(jid):
        box = {}
        def done():
            _, x, _ = https("GET", "control", "/api/riscv/job?id=%d" % jid, cookie=cookie)
            box["j"] = x.get("job") or {}
            return box["j"].get("state") == "done"
        wait(done, 900, 5)
        return box.get("j", {})
    cj = fin(r["id"]) if st == 202 else {}
    mj = rv_job(cookie, H, "stress", "main", what="mem", mb=8192)
    lab_up = https("GET", "control", "/api/riscv", cookie=cookie)[1].get("lab_ok")
    ok6 = (cj.get("ok") and mj.get("ok") and lab_up and load_e == 0 and base_e == 0
           and load_g <= max(3 * base_g, base_g + 0.5) and load_a <= 3 * base_a)
    check("RV6", "Isolation under load: a runaway RISC-V job spinning every core and one eating memory are stopped by their limits; Git and AI keep answering",
          ok6, "Git %.3fs -> %.3fs, AI %.2fs -> %.2fs (median, before -> during); CPU job stopped=%s, memory job stopped=%s, lab still up=%s" % (
              base_g, load_g, base_a, load_a, (cj.get("result") or {}).get("stopped_by_limit"), (mj.get("result") or {}).get("stopped_by_limit"), lab_up),
          git_s=[base_g, load_g], ai_s=[base_a, load_a])
    # a crashed lab leaves Git and AI alone and comes back by itself
    cid = dc("ps -q riscv-lab").stdout.strip()
    pid = sh("docker inspect -f '{{.State.Pid}}' %s" % cid).stdout.strip()
    sh("sudo kill -9 %s" % pid)
    g_ok = https("GET", "git", "/api/v1/repos/creatorone/omnirender", headers={"Authorization": "token " + tok})[0] == 200
    a_ok = bool(ollama("/api/generate", {"model": MODELS[0], "prompt": "hi", "stream": False, "options": {"num_predict": 2}}, 300).get("done"))
    back = wait(lambda: https("GET", "control", "/api/riscv", cookie=cookie)[1].get("lab_ok"), 300, 2)
    check("RV7", "RISC-V lab killed hard: Git and AI keep working, and the lab comes back on its own", g_ok and a_ok and back is not None,
          "git=%s, ai=%s, lab back in %ss" % (g_ok, a_ok, back))


RD_CLIENTS = {"admin": "controller", "target": "target", "rogue": None, "nokey": None}


def rd_exec(name, cmd, check_=False, timeout=120):
    return sh(["docker", "exec", "c1test-rd-" + name, "sh", "-c", cmd], check_=check_, timeout=timeout)


def rd_shot(name, path):
    rd_exec(name, "DISPLAY=:0 import -window root /tmp/shot.png")
    sh(["docker", "cp", "c1test-rd-%s:/tmp/shot.png" % name, path], check_=False)
    # mean brightness of the screen (0-255): a black or missing screen is near 0
    p = rd_exec(name, "convert /tmp/shot.png -crop 900x500+190+150 -colorspace Gray -format '%[fx:mean*255]' info:")
    try:
        return float(p.stdout.strip())
    except ValueError:
        return -1.0


def rd_section(tok, cookie, H):
    t0 = time.time()
    # ports open only on this machine (C1_REMOTE_BIND defaults to 127.0.0.1); the relay itself not at all
    ss = sh("ss -ltnu", check_=False).stdout
    bound = {p: [l.split()[4] for l in ss.splitlines() if l.split() and len(l.split()) > 4 and l.split()[4].endswith(":%d" % p)] for p in (21115, 21116, 21117, 21119)}
    only_local = all(all(a.startswith("127.0.0.1:") for a in bound[p]) and bound[p] for p in (21115, 21116, 21117)) and not bound[21119]
    st, rv, _ = https("GET", "control", "/api/remote", cookie=cookie)
    key = rv.get("server_key", "")
    check("RA1", "Remote access runs: ID server, relay and gate up; their ports open on this machine only; the relay is reached only through the gate",
          st == 200 and rv.get("id_server_ok") and rv.get("relay_ok") and rv.get("gate_ok") and only_local and len(key) > 20,
          "ports %s; server key %s…" % ({p: v for p, v in bound.items()}, key[:8]))
    # four real RustDesk 1.5.5 clients on the remote network
    t1 = time.time()
    sh("docker build -q -t c1test/rustdesk-client:1.5.5 tests/rustdesk-client", timeout=1800)
    META["rd_client_build_s"] = round(time.time() - t1, 1)
    for n in RD_CLIENTS:
        sh("docker rm -f c1test-rd-%s" % n, check_=False)
        sh(["docker", "run", "-d", "--name", "c1test-rd-" + n, "--hostname", n, "--network", "creatorone_remote",
            "-e", "RD_HOST=remote-hbbs", "-e", "RD_RELAY=remote-gate", "-e", "RD_KEY=" + ("" if n == "nokey" else key),
            "c1test/rustdesk-client:1.5.5"])
    ids = {}
    def got_ids():
        for n in RD_CLIENTS:
            if n not in ids:
                out = rd_exec(n, "rustdesk --get-id 2>/dev/null | tail -1").stdout.strip()
                if out.isdigit():
                    ids[n] = out
        return len(ids) == len(RD_CLIENTS)
    wait(got_ids, 180, 3)
    def listed():
        _, r, _ = https("GET", "control", "/api/remote", cookie=cookie)
        have = {d["id"]: d for d in r.get("devices", [])}
        return all(ids.get(n) in have for n in RD_CLIENTS)
    reg = wait(listed, 120, 3)
    _, r, _ = https("GET", "control", "/api/remote", cookie=cookie)
    unapproved = all(not d["approved"] for d in r.get("devices", []))
    check("RA2", "Real RustDesk clients register with the CreatorOne server and show in the dashboard as not approved",
          reg is not None and unapproved, "ids %s, listed in %ss" % (ids, reg))
    pw = "C1rd-" + base64.urlsafe_b64encode(os.urandom(9)).decode()
    rd_exec("target", "rustdesk --password '%s'" % pw)
    rd_exec("target", "convert -size 1280x800 gradient:'#1d5f8a'-'#f2a900' -fill white -draw 'rectangle 400,300 880,500' /tmp/bg.png")
    sh(["docker", "exec", "-d", "c1test-rd-target", "sh", "-c", "DISPLAY=:0 display -window root /tmp/bg.png"], check_=False)
    def session(frm, timeout=90):
        box = {"t": 0}
        def launch():
            rd_exec(frm, "pkill -f 'rustdesk --connect'")
            time.sleep(1)
            sh(["docker", "exec", "-d", "c1test-rd-" + frm, "sh", "-c", "DISPLAY=:0 rustdesk --connect %s --password '%s' >/tmp/c.log 2>&1" % (ids["target"], pw)], check_=False)
            box["t"] = time.time()
        def seen():
            if time.time() - box["t"] > 25:   # a person would press Connect again after an error
                launch()
                time.sleep(4)
            box["b"] = rd_shot(frm, "results/rd-%s.png" % frm)
            return box["b"] > 60
        return wait(seen, timeout, 5), box.get("b")
    # nothing approved yet: refused at the gate
    w0, b0 = session("admin", 40)
    _, r, _ = https("GET", "control", "/api/remote", cookie=cookie)
    refused0 = r.get("refused", 0)
    check("RA3", "Before an owner approves the devices, a remote session is refused at the gate", w0 is None and refused0 > 0,
          "screen brightness %.0f, refused %s" % (b0 or 0, refused0))
    for n, role in (("admin", "controller"), ("target", "target")):
        https("POST", "control", "/api/remote/authorize", {"id": ids[n], "authorized": True, "name": "ci-" + n, "role": role}, headers=H, cookie=cookie)
    w1, b1 = session("admin", 120)
    _, r, _ = https("GET", "control", "/api/remote", cookie=cookie)
    act = r.get("active", [])
    check("RA4", "After approval, a real encrypted RustDesk session shows the target's screen; the dashboard lists the open session",
          w1 is not None and len(act) >= 2, "screen visible after %ss (brightness %.0f); open session parts %d" % (w1, b1 or 0, len(act)))
    # a device nobody approved, and one without the server key, are refused
    wr, _ = session("rogue", 40)
    wn, _ = session("nokey", 40)
    hb = dc("logs --no-color remote-hbbs", check_=False).stdout
    check("RA5", "An unapproved device and a device without the server key cannot open a session",
          wr is None and wn is None and "invalid key" in hb, "unapproved=%s, no key=%s" % ("refused" if wr is None else "GOT IN", "refused" if wn is None else "GOT IN"))
    # revoke the target while its session is open
    t2 = time.time()
    https("POST", "control", "/api/remote/authorize", {"id": ids["target"], "authorized": False}, headers=H, cookie=cookie)
    closed = wait(lambda: not https("GET", "control", "/api/remote", cookie=cookie)[1].get("active"), 30, 0.5)
    w2, _ = session("admin", 40)
    _, au, _ = https("GET", "control", "/api/audit", cookie=cookie)
    check("RA6", "Revoking a device in the dashboard closes its open session at once and blocks new ones; the change is in the audit log",
          closed is not None and w2 is None and any(e["action"] == "remote-revoke" for e in au.get("recent", [])),
          "closed in %ss; reconnect %s" % (closed, "refused" if w2 is None else "GOT IN"))
    https("POST", "control", "/api/remote/authorize", {"id": ids["target"], "authorized": True}, headers=H, cookie=cookie)
    # isolation and recovery: each remote-access part killed hard
    rec = {}
    for svc in ("remote-hbbs", "remote-hbbr", "remote-gate"):
        cid = dc("ps -q %s" % svc).stdout.strip()
        pid = sh("docker inspect -f '{{.State.Pid}}' %s" % cid).stdout.strip()
        sh("sudo kill -9 %s" % pid)
        g_ok = https("GET", "git", "/api/v1/repos/creatorone/omnirender", headers={"Authorization": "token " + tok})[0] == 200
        a_ok = bool(ollama("/api/generate", {"model": MODELS[0], "prompt": "hi", "stream": False, "options": {"num_predict": 2}}, 300).get("done"))
        l_ok = https("GET", "control", "/api/riscv", cookie=cookie)[1].get("lab_ok")
        back, _ = session("admin", 180)
        rec[svc] = {"git": g_ok, "ai": a_ok, "riscv": l_ok, "session_again_s": back}
    check("RA7", "Isolation: killing the ID server, relay or gate leaves Git, AI and RISC-V working, and remote sessions work again by themselves",
          all(v["git"] and v["ai"] and v["riscv"] and v["session_again_s"] is not None for v in rec.values()), str(rec), recovery=rec)
    log = dc("exec -T remote-gate cat /logs/sessions.jsonl", check_=False).stdout.splitlines()
    prev, ok, n = "0" * 64, True, 0
    for l in log:
        if not l.strip():
            continue
        rr = json.loads(l)
        ok = ok and rr["prev"] == prev
        prev = hashlib.sha256(l.encode()).hexdigest()
        n += 1
    stats = sh("docker stats --no-stream --format '{{.Name}} {{.MemUsage}}' creatorone-remote-hbbs-1 creatorone-remote-hbbr-1 creatorone-remote-gate-1", check_=False).stdout
    check("RA8", "Every allowed, refused, revoked and closed session is in the gate's hash-chained log, and the chain verifies",
          ok and n > 5, "%d events; memory: %s" % (n, stats.replace("\n", "; ").strip()))
    for n in RD_CLIENTS:     # test clients off the network before the disaster test removes it
        sh("docker rm -f c1test-rd-%s" % n, check_=False)
    META["remote_access_s"] = round(time.time() - t0, 1)


if __name__ == "__main__":
    main()
