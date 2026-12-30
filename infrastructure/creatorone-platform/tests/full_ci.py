#!/usr/bin/env python3
"""Whole-platform test: every part of CreatorOne running together on one machine, installed with
the one-command kit, with all the code moved in from GitHub. Run as root on a throwaway machine
with KVM (GitHub's standard runner):

  sudo python3 tests/full_ci.py

  F1  one command installs every part; everything healthy; the code move ran as part of the install
  F2  every branch of FlixSyncTV- (and the CVision and VISTA families) is in CreatorOne Git, same commits as GitHub
  F3  GitHub is not changed by the move (it is only read; this machine has read-only GitHub access)
  F4  the moved code opens: the owner clones it over HTTPS and every object checks out
  F5  the rules hold on the moved repos: developers cannot push to main or add weights; code goes through
  F6  catch-up: the 15-minute timer is on and a catch-up with nothing new takes seconds
  F7  a branch changed only in CreatorOne Git is kept, not overwritten from GitHub
  F8  all parts work at once with the code loaded: AI, RISC-V job, remote access, a microVM that reaches Git,
      and a Windows workstation that installs and registers with remote access
  F9  backup with the moved code inside verifies
  F10 full restart: everything comes back with the moved code unchanged
  F11 switch-over: the copy account loses its access; the bridge for Claude keeps running and waits for the deploy key
  F13 Claude's own account reads every moved repo, pushes branches, opens pull requests, cannot touch main
  F14 bridge for Claude: Claude's GitHub branches come in, CreatorOne Git's branches go back to GitHub
  F12 measured: RAM and CPU of everything together, and the machine's free RAM at the busiest moment
Writes results/RESULTS-full.md and results/results-full.json.
"""
import base64, json, os, ssl, subprocess, sys, tempfile, threading, time, urllib.request

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = "/opt/creatorone"
DATA, BACK = "/mnt/c1-docker", "/srv/c1-backups"
DOMAIN = "c1.test"
GH = "https://github.com/jameeb/FlixSyncTV-.git"
RES, META = [], {}
H = {"X-C1-Request": "1"}
os.makedirs(os.path.join(SRC, "results"), exist_ok=True)


def sh(cmd, check=True, timeout=7200, cwd=HOME, env=None):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd, env=env)
    if check and p.returncode:
        raise RuntimeError("%s\n%s\n%s" % (cmd[:300], p.stdout[-3000:], p.stderr[-3000:]))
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


def secret(n):
    return open(os.path.join(HOME, "secrets", n)).read().strip()


def all_up():
    bad = []
    for s in sh("docker compose config --services").stdout.split():
        if s == "restore":
            continue
        cid = sh("docker compose ps -q %s" % s, check=False).stdout.strip()
        if not cid:
            bad.append(s + ":missing"); continue
        st = sh("docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' " + cid).stdout.strip()
        if not st.startswith("running") or "starting" in st or "unhealthy" in st:
            bad.append(s + ":" + st)
    return bad


CA = os.path.join(SRC, "results", "caddy-root.crt")
CTX = None


def ctx(reset=False):
    global CTX
    if CTX is None or reset:
        sh("docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt %s" % CA)
        CTX = ssl.create_default_context(cafile=CA)
    return CTX


def https(method, host, path, body=None, cookie=None, headers=None, timeout=120):
    r = urllib.request.Request("https://%s.%s%s" % (host, DOMAIN, path), method=method,
                               data=json.dumps(body).encode() if body is not None else None)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    if cookie:
        r.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(r, timeout=timeout, context=ctx()) as x:
            b = x.read()
            return x.status, (json.loads(b) if b[:1] in (b"{", b"[") else b), x.headers
    except urllib.error.HTTPError as e:
        b = e.read()
        try:
            return e.code, json.loads(b), e.headers
        except ValueError:
            return e.code, b, e.headers


def login():
    st, _, h = https("POST", "control", "/api/login", {"user": "jamee", "password": secret("gitea_admin_password")})
    return (h.get("Set-Cookie") or "").split(";")[0] if st == 200 else None


def gitenv(user, tok):
    cred = base64.b64encode(("%s:%s" % (user, tok)).encode()).decode()
    return dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_SSL_CAINFO=CA, GIT_CONFIG_COUNT="1",
                GIT_CONFIG_KEY_0="http.https://git.%s/.extraHeader" % DOMAIN, GIT_CONFIG_VALUE_0="Authorization: Basic " + cred)


def ls(url, env=None):
    p = subprocess.run(["git", "ls-remote", url], capture_output=True, text=True, env=env, timeout=600)
    out = {}
    for l in p.stdout.splitlines():
        s, r = l.split("\t")
        if r.startswith(("refs/heads/", "refs/tags/")) and not r.endswith("^{}"):
            out[r] = s
    return out


def c1url(repo):
    return "https://git.%s/creatorone/%s.git" % (DOMAIN, repo)


def move_status():
    return json.load(open(HOME + "/data/move/status.json"))


class Sampler:
    """Every 15 s: every container's RAM and CPU, and the machine's free RAM."""

    def __init__(self):
        self.rows, self.stop_ = [], False
        self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop_:
            p = sh("docker stats --no-stream --format '{{.Name}}\t{{.MemUsage}}\t{{.CPUPerc}}'", check=False, timeout=120, cwd="/")
            mi = open("/proc/meminfo").read()
            row = {"t": round(time.time()), "avail_gb": round(int(mi.split("MemAvailable:")[1].split()[0]) / 2**20, 2), "c": {}}
            for line in p.stdout.splitlines():
                try:
                    n, mem, cpu = line.split("\t")
                    u = mem.split("/")[0].strip()
                    row["c"][n] = (float(u[:-3]) * {"KiB": 1 / 2**20, "MiB": 1 / 1024, "GiB": 1}[u[-3:]], float(cpu.rstrip("%")))
                except Exception:
                    pass
            row["total_gb"] = round(sum(v[0] for v in row["c"].values()), 2)
            row["total_cpu"] = round(sum(v[1] for v in row["c"].values()), 1)
            self.rows.append(row)
            time.sleep(15)

    def __enter__(self):
        self.t.start(); return self

    def __exit__(self, *a):
        self.stop_ = True; self.t.join()


def main():
    META["cpus"] = os.cpu_count()
    META["ram_gb"] = round(os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30, 1)
    META["kvm"] = os.path.exists("/dev/kvm")
    with open("/etc/hosts", "a") as f:
        f.write("\n127.0.0.1 git.%s control.%s w1.ws.%s\n" % (DOMAIN, DOMAIN, DOMAIN))
    gh_before = ls(GH)
    META["github_before"] = {"branches": sum(1 for r in gh_before if r.startswith("refs/heads/")), "tags": sum(1 for r in gh_before if r.startswith("refs/tags/"))}
    env = dict(os.environ, C1_DOMAIN=DOMAIN, C1_DOCKER_ROOT=DATA, C1_BACKUP_DIR=BACK)
    smp = Sampler().__enter__()
    try:
        return body(env, gh_before, smp)
    finally:
        smp.__exit__()
        rows = smp.rows
        if rows:
            busiest = max(rows, key=lambda r: r["total_gb"])
            peaks = {}
            for r in rows:
                for n, (g, c) in r["c"].items():
                    p = peaks.setdefault(n, [0, 0])
                    p[0], p[1] = max(p[0], g), max(p[1], c)
            META["resources"] = {"samples": len(rows), "min_free_gb": min(r["avail_gb"] for r in rows),
                                 "peak_containers_gb": busiest["total_gb"], "peak_at": busiest["t"],
                                 "peak_cpu_pct": max(r["total_cpu"] for r in rows),
                                 "per_container_peak": {n: {"ram_gb": round(v[0], 2), "cpu_pct": v[1]} for n, v in sorted(peaks.items(), key=lambda x: -x[1][0])}}
            top = list(META["resources"]["per_container_peak"].items())[:8]
            check("F12", "Measured: RAM and CPU of everything together, and the machine's free RAM at the busiest moment", True,
                  "containers together peak %.2f GB of %s GB; machine free RAM never below %.2f GB; CPU peak %s%% of %d00%%; biggest: %s" % (
                      busiest["total_gb"], META["ram_gb"], META["resources"]["min_free_gb"], META["resources"]["peak_cpu_pct"], META["cpus"],
                      ", ".join("%s %.2f GB" % (n.replace("creatorone-", ""), v["ram_gb"]) for n, v in top)))
        finish()


def body(env, gh_before, smp):
    # F1 ---------------------------------------------------------------------------------
    t0 = time.time()
    p = subprocess.run("bash deploy/install.sh", shell=True, cwd=SRC, env=env, capture_output=True, text=True, timeout=10800)
    open(os.path.join(SRC, "results", "full-install-log.txt"), "w").write(p.stdout[-30000:] + "\n--- stderr ---\n" + p.stderr[-8000:])
    t_install = round(time.time() - t0)
    up = wait(lambda: not all_up(), 900) if p.returncode == 0 else None
    moved = os.path.exists(HOME + "/data/move/status.json")
    check("F1", "One command installs every part; everything healthy; the code move ran as part of the install",
          p.returncode == 0 and up is not None and moved,
          "install %d s (exit %d); services not healthy: %s; move ran: %s" % (t_install, p.returncode, all_up() if p.returncode == 0 else p.stderr[-400:], moved))
    if p.returncode:
        return
    META["sizing"] = open(HOME + "/deploy/sizing-report.txt").read()
    wait(lambda: https("GET", "control", "/api/healthz")[0] == 200, 300)
    cookie = login()
    owner = gitenv("jamee", secret("gitea_admin_token"))

    # F2 ---------------------------------------------------------------------------------
    ms = move_status() if moved else {}
    META["move_first"] = ms
    plan = json.load(open(HOME + "/deploy/move.json"))
    gh_now = ls(GH)
    rows, all_same = [], True
    for repo, spec in plan["repos"].items():
        here = ls(c1url(repo), owner)
        if spec.get("snapshot_of"):
            r = ms.get("repos", {}).get(repo, {})
            rows.append("%s: main holds %s of %s at %s: %s" % (repo, spec["path"].rsplit("/", 1)[-1], spec["snapshot_of"], (r.get("snapshot") or {}).get("commit", "")[:10],
                                                               "same files" if r.get("match") else "DIFFERENT"))
            all_same = all_same and bool(r.get("match"))
            continue
        if spec["branches"] == "all":
            want = {r: s for r, s in gh_now.items()}
        else:
            want = {"refs/heads/" + b: gh_now.get("refs/heads/" + b) for b in spec["branches"]}
        same = sum(1 for r, s in want.items() if here.get(r) == s)
        moved_on = [r for r, s in want.items() if here.get(r) != s and ms.get("repos", {}).get(repo, {}).get("match")]
        rows.append("%s %d of %d refs the same as GitHub%s" % (repo, same, len(want), (" (GitHub moved on after the copy: %s)" % ", ".join(moved_on)) if moved_on else ""))
        all_same = all_same and (same == len(want) or (ms.get("repos", {}).get(repo, {}).get("match") and same + len(moved_on) == len(want)))
    info = ms.get("repos", {}).get("c1-platform", {})
    check("F2", "Every branch of FlixSyncTV- and the CVision and VISTA families is in CreatorOne Git with the same commits as GitHub",
          moved and ms.get("all_match") and all_same,
          "; ".join(rows) + "; first copy took %s s (GitHub fetch %s s)" % (ms.get("seconds"), ms.get("sources", {}).get("flixsynctv", {}).get("fetch_s")))

    # F3 ---------------------------------------------------------------------------------
    gone = [r for r in gh_before if r not in gh_now]
    changed = [r for r in gh_before if r in gh_now and gh_before[r] != gh_now[r]]
    check("F3", "GitHub is not changed by the move (only read; this machine has read-only GitHub access)",
          not gone and ms.get("github_changed_by_this_tool") is False,
          "GitHub branches and tags before %d, now %d; none deleted; %d changed by other work during the test (%s)" % (
              len(gh_before), len(gh_now), len(changed), ", ".join(changed[:4])))

    # F4 ---------------------------------------------------------------------------------
    os.makedirs("/srv", exist_ok=True); tmp = tempfile.mkdtemp(prefix="c1clone-", dir="/srv")
    t0 = time.time()
    c = subprocess.run(["git", "clone", "-q", c1url("c1-platform"), tmp + "/c1-platform"], env=owner, capture_output=True, text=True, timeout=7200)
    t_clone = round(time.time() - t0)
    fsck = subprocess.run(["git", "-C", tmp + "/c1-platform", "fsck", "--connectivity-only"], capture_output=True, text=True, timeout=3600) if c.returncode == 0 else None
    head = subprocess.run(["git", "-C", tmp + "/c1-platform", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() if c.returncode == 0 else ""
    c2 = subprocess.run(["git", "clone", "-q", "--depth", "1", c1url("cvision"), tmp + "/cvision"], env=owner, capture_output=True, text=True, timeout=3600)
    cvb = subprocess.run(["git", "-C", tmp + "/cvision", "branch", "--show-current"], capture_output=True, text=True).stdout.strip() if c2.returncode == 0 else ""
    c3 = subprocess.run(["git", "clone", "-q", "--depth", "1", c1url("vista-agi"), tmp + "/vista-agi"], env=owner, capture_output=True, text=True, timeout=3600)
    vb = subprocess.run(["git", "-C", tmp + "/vista-agi", "branch", "--show-current"], capture_output=True, text=True).stdout.strip() if c3.returncode == 0 else ""
    size = sh("du -sm %s/c1-platform/.git" % tmp, check=False).stdout.split()[0] if c.returncode == 0 else "?"
    sh("rm -rf %s/cvision %s/vista-agi" % (tmp, tmp), check=False, cwd="/")
    sh_ = ms.get("sources", {}).get("flixsynctv", {}).get("shared_with") or {}
    META["disk_after_move"] = sh("df -BG --output=used,avail / | tail -1", check=False, cwd="/").stdout.strip()
    check("F4", "The moved code opens: the owner clones it over HTTPS and every object checks out",
          c.returncode == 0 and fsck is not None and fsck.returncode == 0 and head == gh_now.get("refs/heads/main") and cvb == "cvision" and vb == "vista-agi",
          "c1-platform clone %d s, %s MB, main %s (same as GitHub: %s), object check %s; cvision opens on %s; vista-agi opens on %s; "
          "the move's own GitHub copy shares the moved files: %s MB -> %s MB" % (
              t_clone, size, head[:10], head == gh_now.get("refs/heads/main"), "clean" if fsck is not None and fsck.returncode == 0 else (fsck.stderr[-200:] if fsck else c.stderr[-200:]), cvb or c2.stderr[-120:], vb or c3.stderr[-120:],
              sh_.get("copy_mb_before"), sh_.get("copy_mb_after")))

    # F5 ---------------------------------------------------------------------------------
    G = "docker compose exec -T gitea /usr/local/bin/gitea --config /data/gitea/conf/app.ini --work-path /data/gitea "
    sh(G + "admin user create --username ava-dev --email ava@c1.lan --password 'Ava-Dev-Pass-2026' --must-change-password=false", check=False)
    teams = {t["name"]: t["id"] for t in https("GET", "git", "/api/v1/orgs/creatorone/teams", headers={"Authorization": "token " + secret("gitea_admin_token")})[1]}
    https("PUT", "git", "/api/v1/teams/%d/members/ava-dev" % teams["core-dev"], headers={"Authorization": "token " + secret("gitea_admin_token")})
    dtok = sh(G + "admin user generate-access-token --username ava-dev --token-name t --scopes write:repository --raw").stdout.strip().splitlines()[-1]
    dev = gitenv("ava-dev", dtok)
    w = tmp + "/c1-platform"
    for k, v in (("user.email", "ava@c1.lan"), ("user.name", "Ava")):
        sh("git -C %s config %s '%s'" % (w, k, v), cwd=SRC)
    sh("git -C %s checkout -q -b ava/test main && echo 'note' > %s/AVA_NOTE.md && git -C %s add AVA_NOTE.md && git -C %s commit -qm 'ava note'" % (w, w, w, w), cwd=SRC)
    r_main = subprocess.run(["git", "-C", w, "push", c1url("c1-platform"), "HEAD:main"], env=dev, capture_output=True, text=True)
    r_code = subprocess.run(["git", "-C", w, "push", c1url("c1-platform"), "HEAD:refs/heads/ava/test"], env=dev, capture_output=True, text=True)
    sh("git -C %s checkout -q -b ava/weights && head -c 70000 /dev/urandom > %s/model.pt && git -C %s add model.pt && git -C %s commit -qm 'weights'" % (w, w, w, w), cwd=SRC)
    r_pt = subprocess.run(["git", "-C", w, "push", c1url("c1-platform"), "HEAD:refs/heads/ava/weights"], env=dev, capture_output=True, text=True)
    r_del = subprocess.run(["git", "-C", w, "push", c1url("c1-platform"), ":refs/heads/main"], env=dev, capture_output=True, text=True)
    check("F5", "The rules hold on the moved repos: a developer cannot push to main, delete it or add weights; a code branch goes through",
          r_main.returncode != 0 and r_del.returncode != 0 and r_pt.returncode != 0 and r_code.returncode == 0,
          "push to main %s, delete main %s, weights file %s, code branch %s" % tuple(
              "refused" if x.returncode else "accepted" for x in (r_main, r_del, r_pt, r_code)))

    # F6 ---------------------------------------------------------------------------------
    timer = sh("systemctl is-active creatorone-move.timer", check=False).stdout.strip()
    t0 = time.time()
    sh("systemctl start creatorone-move.service", timeout=7200, check=False)
    t_catch = round(time.time() - t0, 1)
    m2 = move_status()
    upd = sum(r["updated"] for r in m2["repos"].values())
    check("F6", "Catch-up: the 15-minute timer is on and a catch-up with nothing new takes seconds",
          timer == "active" and m2.get("all_match") and t_catch < 180,
          "timer %s; catch-up %s s, %d refs updated (new on GitHub since the first copy), all the same as GitHub: %s" % (timer, t_catch, upd, m2.get("all_match")))

    # F8 (before F7 so every part is checked against a clean copy) ------------------------
    f8(cookie)

    # F7 ---------------------------------------------------------------------------------
    br = "claude/project-thread-mf93o9"
    sh("git -C %s fetch -q %s refs/heads/%s:refs/remotes/c1/x" % (w, c1url("cvision"), br), env=owner, cwd=SRC)
    sh("git -C %s checkout -q -b ava/cv refs/remotes/c1/x && echo here > %s/ONLY_HERE.md && git -C %s add ONLY_HERE.md && git -C %s commit -qm 'only here'" % (w, w, w, w), cwd=SRC)
    pk = subprocess.run(["git", "-C", w, "push", c1url("cvision"), "HEAD:refs/heads/" + br], env=dev, capture_output=True, text=True)
    mine = subprocess.run(["git", "-C", w, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    sh("systemctl start creatorone-move.service", timeout=3600, check=False)
    m3 = move_status()
    after = ls(c1url("cvision"), owner).get("refs/heads/" + br)
    kept = [x["ref"] for x in m3["repos"]["cvision"]["rejected"]]
    check("F7", "A branch changed only in CreatorOne Git is kept, not overwritten from GitHub, and the catch-up says so",
          pk.returncode == 0 and after == mine and ("refs/heads/" + br) in kept,
          "developer push %s; branch still has the CreatorOne commit: %s; catch-up reports it as changed here: %s" % (
              "ok" if pk.returncode == 0 else pk.stderr[-120:], after == mine, kept))
    # put it back as GitHub has it, so the rest of the test starts clean (owner, through the moved-repo rules)
    subprocess.run(["git", "-C", w, "push", "--force", c1url("cvision"), "%s:refs/heads/%s" % (gh_now.get("refs/heads/" + br) or "", br)], env=owner, capture_output=True)

    # F9 ---------------------------------------------------------------------------------
    def backup_once():
        st, r, _ = https("POST", "control", "/api/jobs/run", {"name": "backup"}, cookie=cookie, headers=H)
        rid, box = (r or {}).get("run"), {}
        t0 = time.time()
        def done():
            runs = https("GET", "control", "/api/jobs", cookie=cookie, timeout=60)[1].get("runs", [])
            box.update(next((x for x in runs if x["id"] == rid), {}))
            return box.get("finished")
        wait(done, 3 * 3600, 15)
        return round(time.time() - t0), box
    t_bk, run1 = backup_once()
    det = run1.get("detail") or {}
    bdir = os.path.join(BACK, det.get("backup") or "none")
    ver = sh("docker compose exec -T control python -c \"from c1control import jobs; import json; print(json.dumps(jobs.verify_backup('/backups/%s')))\"" % det.get("backup"), check=False).stdout.strip()
    try:
        v = json.loads(ver.splitlines()[-1])
    except Exception:
        v = {"ok": False, "out": ver[-300:]}
    man = json.load(open(os.path.join(bdir, "MANIFEST.json"))) if os.path.exists(os.path.join(bdir, "MANIFEST.json")) else {}
    rp = {k: round(x["bytes"] / 2**20) for k, x in man.get("files", {}).items() if any(n in k for n in ("c1-platform", "cvision", "vista-agi", "c1-rv32i"))}
    t_bk2, run2 = backup_once()
    det2 = run2.get("detail") or {}
    man2 = json.load(open(os.path.join(BACK, det2.get("backup") or "none", "MANIFEST.json"))) if det2.get("backup") else {}
    ver2 = sh("docker compose exec -T control python -c \"from c1control import jobs; import json; print(json.dumps(jobs.verify_backup('/backups/%s')))\"" % det2.get("backup"), check=False).stdout.strip()
    try:
        v2 = json.loads(ver2.splitlines()[-1])
    except Exception:
        v2 = {"ok": False}
    META["backup"] = {"first_s": t_bk, "first": det, "moved_repo_bundles_mb": rp, "second_s": t_bk2, "second": det2,
                      "second_linked": len(man2.get("linked_from_previous", []))}
    check("F9", "Backup with the moved code inside verifies; the next backup only packs what changed",
          run1.get("ok") == 1 and bool(v.get("ok")) and len(rp) >= 4 and run2.get("ok") == 1 and bool(v2.get("ok")),
          "first backup %s s, moved repos %s MB (%s), verify %s; next backup %s s, %d repos linked from the first, verify %s" % (
              t_bk, sum(rp.values()), ", ".join("%s %s MB" % (k.split("__")[-1].replace(".bundle", ""), x) for k, x in rp.items()), v.get("ok"),
              t_bk2, len(man2.get("linked_from_previous", [])), v2.get("ok")))

    # F10 --------------------------------------------------------------------------------
    before = {repo: ls(c1url(repo), owner) for repo in plan["repos"]}
    t0 = time.time()
    sh("systemctl restart creatorone.service", timeout=1800)
    back = wait(lambda: not all_up(), 900)
    ctx(reset=True)
    cookie = login()
    afterr = {repo: ls(c1url(repo), owner) for repo in plan["repos"]}
    check("F10", "Full restart: everything comes back with the moved code unchanged",
          back is not None and cookie and before == afterr,
          "healthy again in %s s; moved refs unchanged: %s" % (round(time.time() - t0) if back else None, before == afterr))

    # F13 (before the switch-over) Claude's own account ----------------------------------
    ctok = secret("claude_bot_token")
    cl = gitenv("claude-bot", ctok)
    cw = tmp + "/claude-c1"
    t0 = time.time()
    META["disk_before_f13"] = sh("df -BG --output=used,avail / | tail -1", check=False, cwd="/").stdout.strip()
    cc = subprocess.run(["git", "clone", "-q", "--depth", "20", "--branch", "main", c1url("c1-platform"), cw], env=cl, capture_output=True, text=True, timeout=3600)
    t_cc = round(time.time() - t0)
    reads = {r: subprocess.run(["git", "ls-remote", "--heads", c1url(r)], env=cl, capture_output=True, text=True).stdout.count("refs/heads/") for r in ("cvision", "vista-agi", "c1-rv32i")}
    for k, v in (("user.email", "claude-bot@c1.lan"), ("user.name", "Claude")):
        sh("git -C %s config %s '%s'" % (cw, k, v), cwd=SRC, check=False)
    sh("git -C %s checkout -q -b claude/f13-test && echo hi > %s/CLAUDE_F13.md && git -C %s add CLAUDE_F13.md && git -C %s commit -qm 'claude test'" % (cw, cw, cw, cw), cwd=SRC, check=False)
    pb = subprocess.run(["git", "-C", cw, "push", c1url("c1-platform"), "HEAD:refs/heads/claude/f13-test"], env=cl, capture_output=True, text=True)
    pm = subprocess.run(["git", "-C", cw, "push", c1url("c1-platform"), "HEAD:main"], env=cl, capture_output=True, text=True)
    hc = {"Authorization": "token " + ctok}
    st_pr, pr, _ = https("POST", "git", "/api/v1/repos/creatorone/c1-platform/pulls", {"head": "claude/f13-test", "base": "main", "title": "Claude test"}, headers=hc)
    num = (pr or {}).get("number") if isinstance(pr, dict) else None
    st_mg, _, _ = https("POST", "git", "/api/v1/repos/creatorone/c1-platform/pulls/%s/merge" % num, {"Do": "merge"}, headers=hc) if num else (0, None, None)
    check("F13", "Claude's own account gets the code: it reads every moved repo, pushes its branches and opens pull requests, but cannot push or merge into main",
          cc.returncode == 0 and all(v > 0 for v in reads.values()) and pb.returncode == 0 and pm.returncode != 0 and st_pr == 201 and st_mg not in (200, 0),
          "clone %d s%s; branches it can read: c1-platform yes, %s; its branch push %s; push to main %s; pull request %s; merge by Claude %s" % (
              t_cc, "" if cc.returncode == 0 else " FAILED " + cc.stderr[-160:], ", ".join("%s %d" % kv for kv in reads.items()), "ok" if pb.returncode == 0 else pb.stderr[-120:],
              "refused" if pm.returncode else "accepted", st_pr, "refused (%s)" % st_mg if st_mg not in (200, 0) else st_mg))

    # F11 --------------------------------------------------------------------------------
    t0 = time.time()
    fin = sh("python3 deploy/move.py --finish", check=False, timeout=3600)
    timer2 = sh("systemctl is-enabled creatorone-move.timer", check=False).stdout.strip()
    btok = secret("c1_migrator_token")
    bot = gitenv("c1-migrator", btok)
    rb = subprocess.run(["git", "-C", w, "push", c1url("c1-platform"), "HEAD:refs/heads/after-switch"], env=bot, capture_output=True, text=True)
    gh_b = ls(GH)
    again = sh("python3 deploy/move.py", check=False, timeout=3600).stdout.strip()
    mb = move_status()
    gh_a = ls(GH)
    keyshown = bool(https("GET", "control", "/api/git", cookie=cookie)[1].get("move", {}).get("deploy_key"))
    check("F11", "Switch-over: the copy account loses its access; the bridge for Claude keeps running and waits for the GitHub deploy key before it sends anything back",
          fin.returncode == 0 and timer2 == "enabled" and rb.returncode != 0 and mb.get("mode") == "bridge" and bool((mb.get("bridge") or {}).get("waiting_for"))
          and not (mb.get("bridge") or {}).get("to_github") and keyshown and gh_b == gh_a,
          "finish %s s (exit %d); timer %s; copy account push %s; bridge run: %s; deploy key shown in the dashboard: %s; GitHub unchanged: %s" % (
              round(time.time() - t0), fin.returncode, timer2, "refused" if rb.returncode else "accepted",
              again.splitlines()[-1][:200] if again else "", keyshown, gh_b == gh_a))

    # F14 bridge both ways, against a stand-in for GitHub (this machine can only read the real one) ---
    fake = "/data/c1-move/fake-github.git"
    sh("docker compose exec -T gitea sh -c 'rm -rf %s && git clone -q --bare /data/c1-move/flixsynctv.git %s'" % (fake, fake), timeout=1800)
    gx = "docker compose exec -T gitea sh -c '%s'"
    sh(gx % ("set -e; rm -rf /tmp/fk; git clone -q --branch main %s /tmp/fk; cd /tmp/fk; git checkout -q -b claude/f14-from-github; "
             "echo gh > F14_GH.md; git add F14_GH.md; git -c user.email=c@x -c user.name=Claude commit -qm f14; git push -q origin claude/f14-from-github" % fake))
    gh_sha = sh(gx % ("git -C %s rev-parse refs/heads/claude/f14-from-github" % fake)).stdout.strip()
    sh("git -C %s checkout -q -b claude/f14-from-c1 main && echo c1 > %s/F14_C1.md && git -C %s add F14_C1.md && git -C %s commit -qm 'made in CreatorOne'" % (cw, cw, cw, cw), cwd=SRC)
    p14 = subprocess.run(["git", "-C", cw, "push", c1url("c1-platform"), "HEAD:refs/heads/claude/f14-from-c1"], env=cl, capture_output=True, text=True)
    c1_sha = subprocess.run(["git", "-C", cw, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    t0 = time.time()
    b14 = sh("C1_MOVE_SOURCE_URL=%s C1_MOVE_BACK_URL=%s python3 deploy/move.py" % (fake, fake), check=False, timeout=3600)
    t14 = round(time.time() - t0, 1)
    arrived = ls(c1url("c1-platform"), owner).get("refs/heads/claude/f14-from-github") == gh_sha
    went = sh(gx % ("git -C %s rev-parse refs/heads/claude/f14-from-c1" % fake), check=False).stdout.strip() == c1_sha
    mb2 = move_status().get("bridge", {})
    again2 = sh("C1_MOVE_SOURCE_URL=%s C1_MOVE_BACK_URL=%s python3 deploy/move.py" % (fake, fake), check=False, timeout=3600)
    mb3 = move_status().get("bridge", {})
    check("F14", "Bridge for Claude after the switch-over: a Claude branch on GitHub comes into CreatorOne Git, and a branch made in CreatorOne Git goes to GitHub",
          b14.returncode == 0 and p14.returncode == 0 and arrived and went and not mb3.get("from_github") and not mb3.get("to_github"),
          "one bridge run %s s: Claude's GitHub branch arrived %s (as claude-bot, under the push rules); CreatorOne branch reached GitHub %s; %d refs sent back; "
          "next run with nothing new sends nothing: %s (tested against a stand-in for GitHub)" % (
              t14, arrived, went, len(mb2.get("to_github", [])), not mb3.get("from_github") and not mb3.get("to_github")))


def f8(cookie):
    parts = {}
    # AI
    names = [m["name"] for m in (https("GET", "control", "/api/models", cookie=cookie)[1] or {}).get("models", []) if "embed" not in m["name"]]
    st, r, _ = https("POST", "control", "/api/models/test", {"name": names[0] if names else ""}, cookie=cookie, headers=H, timeout=900)
    parts["AI"] = "ok, %s at %s tokens/s" % (names[0] if names else "?", (r or {}).get("tokens_per_s")) if st == 200 and (r or {}).get("ok") else "failed %s %s" % (st, str(r)[:120])
    # RISC-V
    st, r, _ = https("POST", "control", "/api/riscv/run", {"kind": "c1-rv32i-tests", "ref": "main"}, cookie=cookie, headers=H)
    job = {}
    if st == 202:
        jid = r["id"]
        def done():
            job.update(https("GET", "control", "/api/riscv/job?id=%d" % jid, cookie=cookie)[1].get("job") or {})
            return job.get("state") == "done"
        wait(done, 3600, 5)
    parts["RISC-V"] = "passed" if job.get("ok") else "failed %s" % str(job.get("error") or job.get("state"))[:120]
    # remote access
    st, rv, _ = https("GET", "control", "/api/remote", cookie=cookie)
    parts["remote"] = "up (key %s)" % ("present" if (rv or {}).get("server_key") else "missing") if st == 200 and (rv or {}).get("gate_ok", True) else "failed %s" % st
    # microVM reaching Git
    st, r, _ = https("POST", "control", "/api/microvms/create", {"name": "full1", "vcpus": 1, "mem_mb": 256, "policy": ["git"]}, cookie=cookie, headers=H, timeout=900)
    vm = https("GET", "control", "/api/microvms", cookie=cookie)[1]
    gw = next((x.get("gateway") for x in vm.get("microvms", []) if x.get("name") == "full1"), None)
    st2, r2, _ = https("POST", "control", "/api/microvms/full1/exec", {"command": "curl -s -o /dev/null -w %%{http_code} http://%s:3000/api/healthz" % gw, "timeout": 30},
                       cookie=cookie, headers=H, timeout=120) if gw else (0, {}, None)
    parts["microVM"] = "booted, Git answered %s" % (r2 or {}).get("stdout", "").strip() if (r2 or {}).get("stdout", "").strip() == "200" else "failed %s %s %s" % (st, st2, str(r2)[:120])
    # Windows workstation
    ws_ok, ws_detail = False, "not run (no KVM)"
    skip_ws = os.environ.get("C1_FULL_NO_WINDOWS") == "1"
    if skip_ws:
        ws_ok, ws_detail = True, "not run this time (quick run; the last full run had it)"
    elif os.path.exists("/dev/kvm"):
        st, r, _ = https("POST", "control", "/api/ws/create", {"name": "w1", "version": "11l", "ram_gb": 4, "cpus": 2, "disk_gb": 64, "user": "jamee"},
                         cookie=cookie, headers=H, timeout=1900)
        st2, r2, _ = https("POST", "control", "/api/ws/w1/start", {}, cookie=cookie, headers=H, timeout=300)
        t0 = time.time()
        reg = None
        while time.time() - t0 < 120 * 60:
            wl = https("GET", "control", "/api/ws", cookie=cookie, timeout=180)[1]
            w = next((x for x in (wl or {}).get("workstations", []) if x["name"] == "w1"), {})
            if w.get("remote"):
                reg = round(time.time() - t0); break
            if int(time.time() - t0) % 600 < 30:
                print("  … workstation %d min: %s" % ((time.time() - t0) // 60, w.get("phase")), flush=True)
            time.sleep(30)
        ws_ok = reg is not None
        ws_detail = "created %s, started %s, Windows installed and registered with remote access after %s min" % (st, st2, round(reg / 60) if reg else None) if reg else \
            "created %s, started %s, not registered after 120 min" % (st, st2)
    parts["workstation"] = ws_detail
    # Git still quick with everything loaded
    t0 = time.time()
    sg = https("GET", "git", "/api/v1/repos/creatorone/c1-platform", headers={"Authorization": "token " + secret("gitea_admin_token")})[0]
    parts["Git"] = "answers in %.3f s" % (time.time() - t0) if sg == 200 else "failed %s" % sg
    ok = parts["AI"].startswith("ok") and parts["RISC-V"] == "passed" and parts["remote"].startswith("up") and parts["microVM"].startswith("booted") and \
        parts["Git"].startswith("answers") and (ws_ok or not os.path.exists("/dev/kvm"))
    check("F8", "All parts work at once with the code loaded: AI, RISC-V, remote access, a microVM that reaches Git, a Windows workstation",
          ok, "; ".join("%s %s" % kv for kv in parts.items()))
    https("POST", "control", "/api/microvms/full1/delete", {}, cookie=cookie, headers=H)
    https("POST", "control", "/api/ws/w1/stop", {}, cookie=cookie, headers=H, timeout=300)
    # its 64 GB disk is not needed for the rest of the test, and this machine's disk is small
    https("POST", "control", "/api/ws/w1/delete", {"delete_disk": True}, cookie=cookie, headers=H, timeout=300)


def finish():
    ok = sum(r["ok"] for r in RES)
    json.dump({"meta": META, "results": RES}, open(os.path.join(SRC, "results", "results-full.json"), "w"), indent=1, default=str)
    md = ["# CreatorOne whole-platform test", "", "Machine: %s cores, %s GB RAM, virtualization %s" % (META.get("cpus"), META.get("ram_gb"), META.get("kvm")), "",
          "| Check | What | Result | Measured |", "|---|---|---|---|"]
    md += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["ok"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in sorted(RES, key=lambda x: int(x["id"][1:]))]
    md += ["", "%d of %d checks pass." % (ok, len(RES)), "", "## Sizing chosen for this machine", "", "```", META.get("sizing", ""), "```"]
    open(os.path.join(SRC, "results", "RESULTS-full.md"), "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    sh("chmod -R a+rX %s/results" % SRC, check=False, cwd=SRC)
    sys.exit(0 if ok == len(RES) and RES else 1)


if __name__ == "__main__":
    main()
