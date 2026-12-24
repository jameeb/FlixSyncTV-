"""CreatorOne Git admin toolkit: instance setup, API client, org/team/branch
setup, policy hook installer, sealed audit trail, backups, protected asset
store and GitHub mirroring. Python 3 standard library only.
"""
import base64
import hashlib
import json
import os
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import tarfile
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run(cmd, cwd=None, env=None, check=True, input=None):
    p = subprocess.run(cmd, cwd=cwd, env=env, input=input, capture_output=True, text=isinstance(input, str) or input is None)
    if check and p.returncode != 0:
        raise RuntimeError("command failed (%s): %s\n%s\n%s" % (p.returncode, " ".join(cmd), p.stdout, p.stderr))
    return p


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def sha256_file(path, bufsize=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(bufsize)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


# --------------------------------------------------------------------------
# Instance: render config, migrate database, start and stop the server
# --------------------------------------------------------------------------
class Instance:
    def __init__(self, work, binary, http_port=None, ssh_port=None, static_root=None, flavor="gitea"):
        self.work = os.path.abspath(work)
        self.binary = binary
        self.http_port = http_port or free_port()
        self.ssh_port = ssh_port or free_port()
        self.static_root = static_root
        self.flavor = flavor
        self.proc = None
        self.conf = os.path.join(self.work, "custom", "conf", "app.ini")

    @property
    def url(self):
        return "http://127.0.0.1:%d" % self.http_port

    def env(self):
        e = dict(os.environ)
        e["GITEA_WORK_DIR"] = self.work
        e["HOME"] = os.path.join(self.work, "home")
        for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
            # the server itself needs no outside access
            e.pop(k, None)
        return e

    def cli(self, *args, check=True):
        return run([self.binary, "--config", self.conf, "--work-path", self.work, *args], env=self.env(), check=check)

    def render(self):
        for d in ("custom/conf", "data", "repos", "log", "home"):
            os.makedirs(os.path.join(self.work, d), exist_ok=True)
        tmpl = open(os.path.join(HERE, "config", "app.ini.tmpl")).read()
        gen = lambda kind: run([self.binary, "generate", "secret", kind]).stdout.strip()
        vals = {
            "RUN_USER": os.environ.get("USER") or run(["id", "-un"]).stdout.strip(),
            "WORK": self.work,
            "HTTP_ADDR": "127.0.0.1",
            "HTTP_PORT": str(self.http_port),
            "SSH_PORT": str(self.ssh_port),
            "DOMAIN": "127.0.0.1",
            "ROOT_URL": self.url + "/",
            "SECRET_KEY": gen("SECRET_KEY"),
            "INTERNAL_TOKEN": gen("INTERNAL_TOKEN"),
            "JWT_SECRET": gen("JWT_SECRET"),
            "COOKIE_SECURE": "false",
            "STATIC_ROOT_LINE": ("STATIC_ROOT_PATH = %s" % self.static_root) if self.static_root else "",
        }
        for k, v in vals.items():
            tmpl = tmpl.replace("{{%s}}" % k, v)
        with open(self.conf, "w") as f:
            f.write(tmpl)
        os.chmod(self.conf, 0o600)
        pol = open(os.path.join(HERE, "hooks", "policy.json")).read().replace("{{WORK}}", self.work)
        with open(os.path.join(self.work, "custom", "conf", "c1-policy.json"), "w") as f:
            f.write(pol)

    def migrate(self):
        self.cli("migrate")

    def start(self, timeout=90):
        logf = open(os.path.join(self.work, "log", "stdout.log"), "a")
        self.proc = subprocess.Popen([self.binary, "--config", self.conf, "--work-path", self.work, "web"],
                                     env=self.env(), stdout=logf, stderr=subprocess.STDOUT, start_new_session=True)
        t0 = time.time()
        while time.time() - t0 < timeout:
            try:
                with urllib.request.urlopen(self.url + "/api/healthz", timeout=2) as r:
                    if r.status == 200:
                        return time.time() - t0
            except Exception:
                pass
            if self.proc.poll() is not None:
                raise RuntimeError("server exited; see " + logf.name)
            time.sleep(0.3)
        raise RuntimeError("server did not become healthy")

    def stop(self):
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            try:
                self.proc.wait(20)
            except subprocess.TimeoutExpired:
                os.killpg(self.proc.pid, signal.SIGKILL)
        self.proc = None

    def rss_mb(self):
        out = {}
        try:
            for line in open("/proc/%d/status" % self.proc.pid):
                if line.startswith(("VmRSS", "VmHWM")):
                    out[line.split(":")[0]] = round(int(line.split()[1]) / 1024, 1)
        except Exception:
            pass
        return out

    def create_user(self, name, email, password=None, admin=False, bot=False, must_change=False):
        args = ["admin", "user", "create", "--username", name, "--email", email]
        if bot:
            args += ["--user-type", "bot"]
        else:
            args += ["--password", password, "--must-change-password=%s" % ("true" if must_change else "false")]
        if admin:
            args.append("--admin")
        self.cli(*args)

    def token(self, user, name, scopes):
        p = self.cli("admin", "user", "generate-access-token", "--username", user, "--token-name", name,
                     "--scopes", scopes, "--raw")
        return p.stdout.strip().splitlines()[-1]


# --------------------------------------------------------------------------
# REST client
# --------------------------------------------------------------------------
class Api:
    def __init__(self, base, token=None, user=None, password=None):
        self.base = base.rstrip("/") + "/api/v1"
        self.token, self.user, self.password = token, user, password

    def req(self, method, path, body=None, raw=False):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(self.base + path, data=data, method=method)
        r.add_header("Content-Type", "application/json")
        if self.token:
            r.add_header("Authorization", "token " + self.token)
        elif self.user:
            r.add_header("Authorization", "Basic " + base64.b64encode(("%s:%s" % (self.user, self.password)).encode()).decode())
        try:
            with urllib.request.urlopen(r, timeout=120) as resp:
                txt = resp.read()
                return resp.status, (txt if raw else (json.loads(txt) if txt else None))
        except urllib.error.HTTPError as e:
            txt = e.read()
            try:
                return e.code, json.loads(txt)
            except Exception:
                return e.code, txt.decode("utf-8", "replace")

    def ok(self, method, path, body=None, expect=(200, 201, 204)):
        st, b = self.req(method, path, body)
        if st not in expect:
            raise RuntimeError("%s %s -> %s %s" % (method, path, st, b))
        return b


# --------------------------------------------------------------------------
# Organisation, teams, repos, branch protection
# --------------------------------------------------------------------------
ORG = "creatorone"
PUBLIC_ORG = "creatorone-public"  # public repos live in their own org, so the main org stays private
TEAMS = {
    # name: (permission, includes_all_repos, can_create_repos)
    "core-dev": ("write", True, False),
    "studio-dev": ("write", False, False),
    "readers": ("read", True, False),
    "bots": ("write", True, False),
}
UNITS = ["repo.code", "repo.issues", "repo.pulls", "repo.releases", "repo.wiki", "repo.ext_wiki", "repo.ext_issues", "repo.projects", "repo.packages", "repo.actions"]


def bootstrap_org(api, repos):
    st, _ = api.req("GET", "/orgs/" + ORG)
    if st == 404:
        api.ok("POST", "/orgs", {"username": ORG, "full_name": "CreatorOne", "visibility": "private",
                                  "repo_admin_change_team_access": False})
    team_ids = {}
    existing = {t["name"]: t["id"] for t in api.ok("GET", "/orgs/%s/teams" % ORG)}
    team_ids["Owners"] = existing.get("Owners")
    for name, (perm, all_repos, create) in TEAMS.items():
        if name in existing:
            team_ids[name] = existing[name]
            continue
        units_map = {u: perm for u in UNITS}
        t = api.ok("POST", "/orgs/%s/teams" % ORG, {"name": name, "permission": perm, "includes_all_repositories": all_repos,
                                                    "can_create_org_repo": create, "units_map": units_map})
        team_ids[name] = t["id"]
    st, _ = api.req("GET", "/orgs/" + PUBLIC_ORG)
    if st == 404:
        api.ok("POST", "/orgs", {"username": PUBLIC_ORG, "full_name": "CreatorOne (public)", "visibility": "public",
                                  "repo_admin_change_team_access": False})
    for r in repos:
        if r.get("public"):
            st, _ = api.req("GET", "/repos/%s/%s" % (PUBLIC_ORG, r["name"]))
            if st == 404:
                api.ok("POST", "/orgs/%s/repos" % PUBLIC_ORG, {"name": r["name"], "private": False, "auto_init": True, "default_branch": "main"})
            continue
        st, _ = api.req("GET", "/repos/%s/%s" % (ORG, r["name"]))
        if st == 404:
            api.ok("POST", "/orgs/%s/repos" % ORG, {"name": r["name"], "private": True, "auto_init": r.get("auto_init", True),
                                                    "default_branch": "main", "description": r.get("description", "")})
        if r.get("studio"):
            api.ok("PUT", "/teams/%d/repos/%s/%s" % (team_ids["studio-dev"], ORG, r["name"]))
    return team_ids


def protect_branches(api, repo, approvals=1, org=ORG):
    teams = ["Owners", "core-dev"] if org == ORG else ["Owners"]
    """main: no direct pushes, no force pushes, 1 approval, owners merge.
    release/*: same, 2 approvals. Weight files can never change there."""
    rules = [("main", approvals), ("release/*", max(2, approvals))]
    have = {p["rule_name"] for p in api.ok("GET", "/repos/%s/%s/branch_protections" % (org, repo))}
    for rule, n in rules:
        if rule in have:
            continue
        api.ok("POST", "/repos/%s/%s/branch_protections" % (org, repo), {
            "rule_name": rule,
            "enable_push": False,
            "enable_force_push": False,
            "enable_merge_whitelist": True,
            "merge_whitelist_teams": teams,
            "required_approvals": n,
            "enable_approvals_whitelist": True,
            "approvals_whitelist_teams": teams,
            "block_on_rejected_reviews": True,
            "block_on_outdated_branch": False,
            "dismiss_stale_approvals": True,
            "protected_file_patterns": "*.pt;*.pth;*.ckpt;*.safetensors;vista/checkpoints/**",
            "block_admin_merge_override": True,
        })


# --------------------------------------------------------------------------
# Server-side policy hook
# --------------------------------------------------------------------------
def install_policy_hook(inst):
    """Install hooks/c1-policy into every repo's pre-receive.d. Idempotent."""
    src = os.path.join(HERE, "hooks", "c1-policy")
    pol = os.path.join(inst.work, "custom", "conf", "c1-policy.json")
    n = 0
    for owner in sorted(os.listdir(os.path.join(inst.work, "repos"))):
        odir = os.path.join(inst.work, "repos", owner)
        for repo in sorted(os.listdir(odir)):
            hookd = os.path.join(odir, repo, "hooks", "pre-receive.d")
            if not os.path.isdir(hookd):
                continue
            dst = os.path.join(hookd, "c1-policy")
            with open(src) as f:
                body = f.read()
            body = body.replace('os.environ.get("C1_POLICY")', 'os.environ.get("C1_POLICY") or %r' % pol, 1)
            with open(dst, "w") as f:
                f.write(body)
            os.chmod(dst, 0o755)
            n += 1
    return n


# --------------------------------------------------------------------------
# Sealed audit trail: hash-chained copy of Gitea's audit events
# --------------------------------------------------------------------------
def audit_seal(db_path, out_path, table="audit_event"):
    last_id, prev = 0, "0" * 64
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                e = json.loads(line)
                last_id, prev = e["event"]["id"], e["hash"]
    con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM %s WHERE id > ? ORDER BY id" % table, (last_id,)).fetchall()
    con.close()
    n = 0
    with open(out_path, "a") as f:
        for r in rows:
            ev = {k: r[k] for k in r.keys()}
            payload = json.dumps(ev, sort_keys=True, separators=(",", ":"))
            h = hashlib.sha256((prev + payload).encode()).hexdigest()
            f.write(json.dumps({"event": ev, "prev": prev, "hash": h}, sort_keys=True) + "\n")
            prev, n = h, n + 1
    return n


def credential_changes(db_path, state_path, chain_path):
    """Log SSH key and token adds/removes into a sealed chain. Covers the gap
    that Gitea 28.5 leaves (API key adds and CLI tokens are not audited).
    Run it every minute from cron or after each webhook."""
    con = sqlite3.connect("file:%s?mode=ro" % db_path, uri=True)
    now = {}
    for i, owner, fp, name in con.execute("SELECT id, owner_id, fingerprint, name FROM public_key"):
        now["key:%d" % i] = {"kind": "ssh_key", "id": i, "owner_id": owner, "fingerprint": fp, "name": name}
    for i, uid, name, scope in con.execute("SELECT id, uid, name, scope FROM access_token"):
        now["token:%d" % i] = {"kind": "access_token", "id": i, "owner_id": uid, "name": name, "scope": scope}
    con.close()
    old = json.load(open(state_path)) if os.path.exists(state_path) else {}
    events = [dict(v, change="add") for k, v in now.items() if k not in old] + [dict(v, change="remove") for k, v in old.items() if k not in now]
    prev, last = "0" * 64, 0
    if os.path.exists(chain_path):
        for line in open(chain_path):
            e = json.loads(line)
            prev, last = e["hash"], e["event"]["id"]
    with open(chain_path, "a") as f:
        for ev in events:
            last += 1
            body = {"id": last, "time": int(time.time()), **ev}
            payload = json.dumps(body, sort_keys=True, separators=(",", ":"))
            h = hashlib.sha256((prev + payload).encode()).hexdigest()
            f.write(json.dumps({"event": body, "prev": prev, "hash": h}, sort_keys=True) + "\n")
            prev = h
    json.dump(now, open(state_path, "w"))
    return events


def audit_verify(out_path):
    prev, n = "0" * 64, 0
    with open(out_path) as f:
        for i, line in enumerate(f, 1):
            e = json.loads(line)
            payload = json.dumps(e["event"], sort_keys=True, separators=(",", ":"))
            if e["prev"] != prev or hashlib.sha256((prev + payload).encode()).hexdigest() != e["hash"]:
                return False, i
            prev, n = e["hash"], n + 1
    return True, n


# --------------------------------------------------------------------------
# Backups: full dump + per-repo bundles + checksum manifest; restore test
# --------------------------------------------------------------------------
def backup(inst, dest):
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    bdir = os.path.join(dest, stamp)
    os.makedirs(os.path.join(bdir, "bundles"), exist_ok=True)
    t0 = time.time()
    dump = os.path.join(bdir, "gitea-dump.tar.gz")
    tmpd = os.path.join(inst.work, "tmp-dump")
    os.makedirs(tmpd, exist_ok=True)
    inst.cli("dump", "--type", "tar.gz", "--file", dump, "--tempdir", tmpd)
    refs = {}
    root = os.path.join(inst.work, "repos")
    for owner in sorted(os.listdir(root)):
        for repo in sorted(os.listdir(os.path.join(root, owner))):
            g = os.path.join(root, owner, repo)
            name = "%s__%s" % (owner, repo[:-4] if repo.endswith(".git") else repo)
            r = run(["git", "-C", g, "for-each-ref", "--format=%(objectname) %(refname)"], check=False).stdout
            refs[name] = sorted(r.split("\n")) if r.strip() else []
            if r.strip():
                run(["git", "-C", g, "bundle", "create", os.path.join(bdir, "bundles", name + ".bundle"), "--all"])
    manifest = {"created": stamp, "refs": refs, "files": {}}
    for dp, _, fs in os.walk(bdir):
        for fn in fs:
            p = os.path.join(dp, fn)
            manifest["files"][os.path.relpath(p, bdir)] = {"sha256": sha256_file(p), "bytes": os.path.getsize(p)}
    with open(os.path.join(bdir, "MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
    return bdir, time.time() - t0


def backup_verify(bdir):
    m = json.load(open(os.path.join(bdir, "MANIFEST.json")))
    bad = [k for k, v in m["files"].items() if sha256_file(os.path.join(bdir, k)) != v["sha256"]]
    return not bad, bad


def restore(bdir, work, binary, static_root=None):
    """Restore a dump into a new, empty instance directory and start it."""
    inst = Instance(work, binary, static_root=static_root)
    os.makedirs(work, exist_ok=True)
    x = os.path.join(work, "_extract")
    with tarfile.open(os.path.join(bdir, "gitea-dump.tar.gz")) as t:
        t.extractall(x, filter="data")
    inst.render()  # fresh config, new secrets except those that must match
    # keep SECRET_KEY / INTERNAL_TOKEN / JWT from the dumped config so 2FA, tokens and sessions keep working
    old_conf = os.path.join(x, "app.ini")
    if os.path.exists(old_conf):
        old = dict(l.split("=", 1) for l in open(old_conf).read().splitlines() if "=" in l and not l.startswith(";"))
        new_txt = open(inst.conf).read().splitlines()
        keep = {k.strip(): v.strip() for k, v in old.items() if k.strip() in ("SECRET_KEY", "INTERNAL_TOKEN", "JWT_SECRET")}
        out = []
        for l in new_txt:
            k = l.split("=", 1)[0].strip() if "=" in l else None
            out.append("%s = %s" % (k, keep[k]) if k in keep else l)
        open(inst.conf, "w").write("\n".join(out) + "\n")
    shutil.rmtree(os.path.join(work, "repos"), ignore_errors=True)
    shutil.move(os.path.join(x, "repos"), os.path.join(work, "repos"))
    if os.path.isdir(os.path.join(x, "data", "lfs")):
        shutil.rmtree(os.path.join(work, "data", "lfs"), ignore_errors=True)
        shutil.move(os.path.join(x, "data", "lfs"), os.path.join(work, "data", "lfs"))
    sql = [os.path.join(x, f) for f in os.listdir(x) if f.endswith("-db.sql")][0]  # gitea-db.sql or forgejo-db.sql
    dbfile = os.path.join(work, "data", "gitea.db")
    try:
        con = sqlite3.connect(dbfile)
        con.executescript(open(sql).read())
        con.commit()
        con.close()
    except sqlite3.OperationalError:
        # The SQL export can use functions newer than this Python's SQLite (Forgejo uses unistr()).
        # Fall back to the database file the dump also carries.
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(dbfile + suffix):
                os.remove(dbfile + suffix)
            src = os.path.join(x, "data", "gitea.db" + suffix)
            if os.path.exists(src):
                shutil.copyfile(src, dbfile + suffix)
    inst.cli("admin", "regenerate", "hooks")
    return inst


# --------------------------------------------------------------------------
# Protected asset store (weights, datasets, media): content addressed,
# write-once, checksummed; repos hold small c1asset pointer files instead.
# --------------------------------------------------------------------------
class AssetStore:
    def __init__(self, root):
        self.root = root
        os.makedirs(os.path.join(root, "objects"), exist_ok=True)
        self.manifest_path = os.path.join(root, "manifest.jsonl")

    def _entries(self):
        if not os.path.exists(self.manifest_path):
            return []
        return [json.loads(l) for l in open(self.manifest_path)]

    def find(self, name):
        if not hasattr(self, "_index"):
            self._index = {}
            for e in self._entries():
                self._index[e["name"]] = e
        return self._index.get(name)

    def put(self, src, name, kind, protected=False, actor="unknown"):
        cur = self.find(name)
        if cur and cur.get("protected"):
            raise PermissionError("%s is protected: write-once, cannot be replaced" % name)
        digest = sha256_file(src)
        obj = os.path.join(self.root, "objects", digest[:2], digest)
        if not os.path.exists(obj):
            os.makedirs(os.path.dirname(obj), exist_ok=True)
            tmp = obj + ".tmp"
            shutil.copyfile(src, tmp)
            if sha256_file(tmp) != digest:
                os.remove(tmp)
                raise IOError("copy check failed")
            os.replace(tmp, obj)
            os.chmod(obj, 0o444)
        entry = {"name": name, "sha256": digest, "bytes": os.path.getsize(src), "kind": kind, "protected": protected,
                 "actor": actor, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        with open(self.manifest_path, "a") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")
        self.find(name)
        self._index[name] = entry
        return entry

    def pointer(self, entry):
        return "c1asset v1\nname %s\nsha256 %s\nbytes %d\nkind %s\n" % (entry["name"], entry["sha256"], entry["bytes"], entry["kind"])

    def verify(self):
        bad, seen = [], {}
        latest = {}
        for e in self._entries():
            latest[e["name"]] = e
        for e in latest.values():
            if e["sha256"] in seen:
                if not seen[e["sha256"]]:
                    bad.append(e["name"])
                continue
            p = os.path.join(self.root, "objects", e["sha256"][:2], e["sha256"])
            good = os.path.exists(p) and sha256_file(p) == e["sha256"]
            seen[e["sha256"]] = good
            if not good:
                bad.append(e["name"])
        return not bad, bad


def asset_backup(store_root, dest):
    """Copy the asset store (objects + manifest) into a dated backup folder with
    its own checksum list. Objects are content-addressed, so a later backup can
    hard-link unchanged ones (incremental) when on the same disk."""
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    bdir = os.path.join(dest, "assets-" + stamp)
    t0 = time.time()
    shutil.copytree(store_root, bdir, copy_function=shutil.copy2)
    sums = {}
    for dp, _, fs in os.walk(os.path.join(bdir, "objects")):
        for fn in fs:
            sums[fn] = sha256_file(os.path.join(dp, fn))
    bad = [k for k, v in sums.items() if k != v]
    with open(os.path.join(bdir, "BACKUP_CHECK.json"), "w") as f:
        json.dump({"objects": len(sums), "bad": bad, "manifest_sha256": sha256_file(os.path.join(bdir, "manifest.jsonl"))}, f)
    return bdir, time.time() - t0, bad


def asset_restore(bdir, new_root):
    shutil.copytree(bdir, new_root, copy_function=shutil.copy2)
    return AssetStore(new_root)


# --------------------------------------------------------------------------
# GitHub -> CreatorOne Git mirror (copy only; GitHub is never changed)
# --------------------------------------------------------------------------
def mirror_repo(src_url, mirror_dir, push_url, lfs=True):
    t = {}
    t0 = time.time()
    if not os.path.isdir(mirror_dir):
        run(["git", "clone", "--mirror", src_url, mirror_dir])
    else:
        run(["git", "-C", mirror_dir, "fetch", "--prune", "origin"])
    t["fetch_s"] = round(time.time() - t0, 1)
    t0 = time.time()
    run(["git", "-C", mirror_dir, "push", push_url, "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*"])
    t["push_s"] = round(time.time() - t0, 1)
    if lfs:
        lf = run(["git", "-C", mirror_dir, "lfs", "ls-files", "--all"], check=False).stdout.strip()
        t["lfs_objects"] = len(lf.splitlines()) if lf else 0
        if lf:
            run(["git", "-C", mirror_dir, "lfs", "fetch", "--all", "origin"])
            run(["git", "-C", mirror_dir, "lfs", "push", "--all", push_url])
    return t


def ref_map(lines):
    out = {}
    for l in lines:
        if not l.strip():
            continue
        sha, ref = l.split()[:2]
        if ref.startswith(("refs/heads/", "refs/tags/")):
            out[ref] = sha
    return out
