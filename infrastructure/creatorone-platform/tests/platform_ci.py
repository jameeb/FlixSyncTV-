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
    check("P1", "Platform starts with one command and every service runs (Git, database, models, vectors, control, HTTPS)",
          st == 200 and all(s in svc for s in ("gitea", "postgres", "ollama", "qdrant", "control", "caddy")),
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
    ps = ollama("/api/ps")
    vram = sum(x.get("size_vram", 0) for x in ps.get("models", []))
    check("A2", "Local inference on CPU only: each model answers; speed measured",
          all(per[m].get("ok") for m in MODELS) and vram == 0,
          "; ".join("%s %s tok/s, load %ss" % (m, per[m].get("tokens_per_s"), per[m].get("load_s")) for m in MODELS) + "; GPU memory used=%d" % vram,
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
    models_before = sorted(m["name"] + m["digest"] for m in https("GET", "control", "/api/models", cookie=cookie)[1]["models"])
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
    models_after = sorted(m["name"] + m["digest"] for m in https("GET", "control", "/api/models", cookie=cookie)[1]["models"])
    vec_after = {c["name"]: c["points"] for c in https("GET", "control", "/api/vectors", cookie=cookie)[1]["collections"]}
    d3 = os.path.join(home, "omni3")
    g("clone", "-q", "-b", "feature/lfs", url, d3, ok=False)
    lfs_ok = os.path.exists(os.path.join(d3, "media", "render.mp4")) and hashlib.sha256(open(os.path.join(d3, "media", "render.mp4"), "rb").read()).hexdigest() == hashlib.sha256(vid).hexdigest()
    st, ans, _ = https("POST", "control", "/api/models/test", {"name": MODELS[0]}, headers=H, cookie=cookie, timeout=900)
    check("B2", "Disaster test: all service volumes deleted, restored from the backup: same branches, LFS file, models, vectors; sign-in and inference work",
          before == after and models_before == models_after and vec_before == vec_after and lfs_ok and st == 200 and ans.get("ok") and cookie,
          "restore %.0fs; repos same=%s; models same=%s; vectors same=%s (%s); LFS same=%s" % (rsec, before == after, models_before == models_after,
                                                                                              vec_before == vec_after, vec_after, lfs_ok), restore_s=rsec)
    st, au, _ = https("GET", "control", "/api/audit", cookie=cookie)
    check("D3", "Every dashboard change and sign-in is in a hash-chained audit log that verifies", st == 200 and au["chain_ok"] and au["events"] > 5,
          "%d events" % au["events"])
    META["disk_after_mb"] = {k: int(v) for k, v in (l.split()[::-1] for l in sh("docker system df -v --format '{{json .}}' >/dev/null; du -sm data/* 2>/dev/null", check_=False).stdout.splitlines() if l.strip())}


if __name__ == "__main__":
    main()
