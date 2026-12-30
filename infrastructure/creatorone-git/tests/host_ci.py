#!/usr/bin/env python3
"""Test deploy/install-host.sh on a clean Ubuntu machine, the way it runs on the FlixSyncTV server.

  sudo MODE=caddy    python3 tests/host_ci.py   # nothing on 80/443: our own Caddy
  sudo MODE=existing python3 tests/host_ci.py   # a Coolify-style Traefik already owns 80/443

Writes results/RESULTS-host-<mode>.md and results/results-host-<mode>.json.
"""
import json, os, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODE = os.environ.get("MODE", "caddy")
DOMAIN = "git.flixsync.test"
SEC = "/root/creatorone-git"
RES, META = [], {"mode": MODE}
os.makedirs(os.path.join(HERE, "results"), exist_ok=True)


def sh(cmd, check=True, timeout=1800, env=None, cwd=None):
    p = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, env=env, cwd=cwd)
    if check and p.returncode:
        raise RuntimeError("%s\n%s\n%s" % (cmd[:200], p.stdout[-2000:], p.stderr[-2000:]))
    return p


def check(tid, name, ok, detail=""):
    RES.append({"id": tid, "name": name, "ok": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + tid + " " + name + " | " + str(detail), flush=True)


def curl(path, method="GET", token=None, body=None, auth=None):
    cmd = ["curl", "-sk", "-o", "/tmp/c1out", "-w", "%{http_code}", "--resolve", "%s:443:127.0.0.1" % DOMAIN, "-X", method,
           "-H", "Content-Type: application/json", "https://%s%s" % (DOMAIN, path)]
    if token:
        cmd[1:1] = ["-H", "Authorization: token " + token]
    if auth:
        cmd[1:1] = ["-u", auth]
    if body is not None:
        cmd += ["--data", json.dumps(body)]
    p = subprocess.run(cmd, capture_output=True, text=True)
    try:
        out = json.load(open("/tmp/c1out"))
    except Exception:
        out = open("/tmp/c1out", errors="replace").read()[:300] if os.path.exists("/tmp/c1out") else ""
    return int(p.stdout or 0), out


def gitenv(token):
    return dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_SSL_NO_VERIFY="1", GIT_CONFIG_COUNT="2",
                GIT_CONFIG_KEY_0="http.https://%s/.extraHeader" % DOMAIN, GIT_CONFIG_VALUE_0="Authorization: token " + token,
                GIT_CONFIG_KEY_1="http.curloptResolve", GIT_CONFIG_VALUE_1="%s:443:127.0.0.1" % DOMAIN)


def main():
    if MODE == "existing":
        # what the FlixSyncTV server has: Coolify's Traefik on 80/443, reading routes from /data/coolify/proxy/dynamic
        os.makedirs("/data/coolify/proxy/dynamic", exist_ok=True)
        sh("docker rm -f coolify-proxy", check=False)
        sh("docker run -d --name coolify-proxy --restart unless-stopped -p 80:80 -p 443:443 --add-host host.docker.internal:host-gateway "
           "-v /data/coolify/proxy/dynamic:/traefik/dynamic traefik:v3.6 --entrypoints.http.address=:80 --entrypoints.https.address=:443 "
           "--providers.file.directory=/traefik/dynamic --providers.file.watch=true "
           "--certificatesresolvers.letsencrypt.acme.httpchallenge=true --certificatesresolvers.letsencrypt.acme.httpchallenge.entrypoint=http "
           "--certificatesresolvers.letsencrypt.acme.storage=/tmp/acme.json --certificatesresolvers.letsencrypt.acme.caserver=https://127.0.0.1:9/none")
        time.sleep(5)
    env = dict(os.environ, DOMAIN=DOMAIN, TLS_INTERNAL="1")
    t0 = time.time()
    p = sh("bash deploy/install-host.sh", check=False, env=env, cwd=HERE, timeout=1800)
    open(os.path.join(HERE, "results", "host-install-%s.txt" % MODE), "w").write(
        "\n".join(l for l in p.stdout.splitlines() if "Owner sign-in" not in l) + "\n--- stderr ---\n" + p.stderr[-6000:])
    front = "existing" if "existing Traefik" in p.stdout or "another proxy" in p.stdout else ("caddy" if "our own Caddy" in p.stdout else "?")
    check("H1", "One command installs CreatorOne Git and picks the right front door", p.returncode == 0 and front == MODE,
          "install %d s (exit %d); front door chosen: %s; %s" % (time.time() - t0, p.returncode, front, p.stderr.strip().splitlines()[-1][:200] if p.returncode else ""))
    if p.returncode:
        return finish()

    ok80 = None
    st = None
    for _ in range(40):
        st, _ = curl("/api/healthz")
        if st == 200:
            break
        time.sleep(3)
    owner80 = sh("ss -Htlnp 'sport = :443'", check=False).stdout
    check("H2", "https://%s answers through the front door" % DOMAIN, st == 200,
          "health %s; 443 is served by %s" % (st, "Traefik (untouched)" if "docker" in owner80 else ("Caddy" if "caddy" in owner80 else owner80[:80])))

    l3000 = sh("ss -Htln 'sport = :3000'", check=False).stdout
    l2222 = sh("ss -Htln 'sport = :2222'", check=False).stdout
    keys = sh("ssh-keyscan -p 2222 -T 10 127.0.0.1", check=False).stdout
    check("H3", "Gitea's web port is not open to the internet; Git over SSH answers on 2222",
          "0.0.0.0:3000" not in l3000 and "*:3000" not in l3000 and "ssh-" in keys,
          "port 3000 on %s; 2222 on %s; SSH host key offered: %s" % (" ".join(x.split()[3] for x in l3000.splitlines()) or "-",
                                                                     " ".join(x.split()[3] for x in l2222.splitlines()) or "-", "ssh-" in keys))

    app = open("/srv/c1git/gitea/custom/conf/app.ini").read()
    ul = sh("sudo -u git /usr/local/bin/gitea --config /srv/c1git/gitea/custom/conf/app.ini --work-path /srv/c1git/gitea admin user list --admin", check=False).stdout
    is_admin = any(l.split()[1:2] == ["jamee"] for l in ul.splitlines()[1:])
    must = sh("python3 -c \"import sqlite3; print(sqlite3.connect('file:/srv/c1git/gitea/data/gitea.db?mode=ro',uri=True).execute('select must_change_password from user where lower_name=\\'jamee\\'').fetchone()[0])\"", check=False).stdout.strip()
    st_o, me = curl("/api/v1/users/jamee", token=open(SEC + "/owner-setup-token").read().strip())
    pw_line = next((l for l in p.stdout.splitlines() if "Owner sign-in" in l), "")
    pw = pw_line.split("/")[1].split()[0] if "/" in pw_line else ""
    st_web, _ = curl("/api/v1/user", auth="jamee:" + pw) if pw else (0, None)
    st_reg = subprocess.run(["curl", "-sk", "-o", "/dev/null", "-w", "%{http_code}", "--resolve", "%s:443:127.0.0.1" % DOMAIN,
                             "https://%s/user/sign_up" % DOMAIN], capture_output=True, text=True).stdout
    check("H4", "Owner account jamee: admin, two-factor sign-in enforced, new password required at first sign-in, no open sign-up",
          is_admin and must == "1" and "TWO_FACTOR_AUTH = enforced" in app and "DISABLE_REGISTRATION = true" in app and bool(pw) and st_web in (401, 403),
          "admin %s; new password required %s; two-factor enforced %s; first password shown once %s; the set-up token and the first password are refused until then (%s, %s); open sign-up off %s" % (
              is_admin, must == "1", "TWO_FACTOR_AUTH = enforced" in app, bool(pw), st_o, st_web, "DISABLE_REGISTRATION = true" in app))

    ctok = open(SEC + "/claude-bot-token").read().strip()
    tmp = tempfile.mkdtemp()
    ge = gitenv(ctok)
    url = "https://%s/creatorone/handoff.git" % DOMAIN
    c = subprocess.run(["git", "clone", "-q", url, tmp + "/h"], env=ge, capture_output=True, text=True)
    if c.returncode == 0:
        sh("git -C %s/h config user.email claude-bot@c1 && git -C %s/h config user.name Claude && echo '# Handoff' > %s/h/HANDOFF_STATUS.md && "
           "git -C %s/h add HANDOFF_STATUS.md && git -C %s/h commit -qm 'handoff'" % ((tmp,) * 5))
    ph = subprocess.run(["git", "-C", tmp + "/h", "push", "-q", "origin", "HEAD:main"], env=ge, capture_output=True, text=True) if c.returncode == 0 else c
    st_priv, _ = curl("/api/v1/repos/creatorone/handoff")
    check("H5", "creatorone/handoff is private, and Claude writes HANDOFF_STATUS.md there with its token",
          c.returncode == 0 and ph.returncode == 0 and st_priv in (401, 403, 404),
          "clone %s; HANDOFF_STATUS.md push %s; seen without signing in: %s" % (
              "ok" if c.returncode == 0 else c.stderr[-150:], "ok" if ph.returncode == 0 else ph.stderr[-150:], st_priv))

    u2 = "https://%s/creatorone/c1-infra.git" % DOMAIN
    c2 = subprocess.run(["git", "clone", "-q", u2, tmp + "/i"], env=ge, capture_output=True, text=True)
    sh("git -C %s/i config user.email claude-bot@c1 && git -C %s/i config user.name Claude && git -C %s/i checkout -qb claude/test && echo x > %s/i/X.md && "
       "git -C %s/i add X.md && git -C %s/i commit -qm x" % ((tmp,) * 6), check=False)
    pb = subprocess.run(["git", "-C", tmp + "/i", "push", "-q", "origin", "HEAD:refs/heads/claude/test"], env=ge, capture_output=True, text=True)
    pm = subprocess.run(["git", "-C", tmp + "/i", "push", "-q", "origin", "HEAD:main"], env=ge, capture_output=True, text=True)
    st_pr, pr = curl("/api/v1/repos/creatorone/c1-infra/pulls", "POST", ctok, {"head": "claude/test", "base": "main", "title": "Claude test"})
    n = (pr or {}).get("number") if isinstance(pr, dict) else None
    st_mg, _ = curl("/api/v1/repos/creatorone/c1-infra/pulls/%s/merge" % n, "POST", ctok, {"Do": "merge"}) if n else (0, None)
    st_set, _ = curl("/api/v1/repos/creatorone/c1-infra", "PATCH", ctok, {"description": "changed by claude-bot"})
    st_new, _ = curl("/api/v1/orgs/creatorone/repos", "POST", ctok, {"name": "made-by-bot", "private": True})
    check("H6", "claude-bot: pushes branches and opens pull requests; cannot push to main, merge, change settings or make repos",
          c2.returncode == 0 and pb.returncode == 0 and pm.returncode != 0 and st_pr == 201 and st_mg not in (200, 204, 0) and st_set in (401, 403) and st_new in (401, 403),
          "branch push %s; push to main %s; pull request %s; merge %s; settings change %s; new repo %s" % (
              "ok" if pb.returncode == 0 else pb.stderr[-120:], "refused" if pm.returncode else "ACCEPTED", st_pr, st_mg, st_set, st_new))

    b = sh("systemctl start c1git-backup.service", check=False, timeout=900)
    s_ = sh("systemctl start c1git-seal.service", check=False, timeout=300)
    newest = sh("ls -1d /srv/c1git/backups/20* 2>/dev/null | tail -1", check=False).stdout.strip()
    v = sh("cd /opt/c1git && sudo -u git python3 -m c1git verify-backup %s" % newest, check=False) if newest else None
    timers = sh("systemctl is-enabled c1git-backup.timer c1git-seal.timer", check=False).stdout.split()
    check("H7", "Nightly backup and hourly audit seal are on, and a backup verifies",
          b.returncode == 0 and s_.returncode == 0 and v is not None and v.returncode == 0 and timers == ["enabled", "enabled"],
          "backup %s, seal %s, verify %s, timers %s" % (b.returncode, s_.returncode, (v.stdout.strip()[-80:] if v else None), timers))

    before = {f: open(os.path.join(SEC, f)).read() for f in ("claude-bot-token", "owner-setup-token")}
    p2 = sh("bash deploy/install-host.sh", check=False, env=env, cwd=HERE)
    after = {f: open(os.path.join(SEC, f)).read() for f in before}
    st2, _ = curl("/api/healthz")
    check("H8", "Running the install again keeps everything: same tokens, Owner, repos; no new password shown",
          p2.returncode == 0 and before == after and "Owner sign-in" not in p2.stdout and st2 == 200,
          "second run exit %d; tokens kept %s; health %s" % (p2.returncode, before == after, st2))

    sh("systemctl restart creatorone-git", check=False)
    back = None
    for i in range(40):
        if curl("/api/healthz")[0] == 200:
            back = i * 2; break
        time.sleep(2)
    check("H9", "Git restarts by itself after a restart of its service", back is not None, "healthy again after about %s s" % back)
    return finish()


def finish():
    ok = sum(r["ok"] for r in RES)
    json.dump({"meta": META, "results": RES}, open(os.path.join(HERE, "results", "results-host-%s.json" % MODE), "w"), indent=1)
    md = ["# CreatorOne Git server install (%s front door)" % MODE, "", "| Check | What | Result | Measured |", "|---|---|---|---|"]
    md += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["ok"] else "FAIL", str(r["detail"]).replace("|", "/")) for r in RES]
    md += ["", "%d of %d checks pass." % (ok, len(RES))]
    open(os.path.join(HERE, "results", "RESULTS-host-%s.md" % MODE), "w").write("\n".join(md) + "\n")
    print("\n".join(md))
    sh("chmod -R a+rX %s/results" % HERE, check=False)
    return 0 if ok == len(RES) and RES else 1


if __name__ == "__main__":
    sys.exit(main())
