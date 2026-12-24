#!/usr/bin/env python3
"""CreatorOne Git prototype test suite. Every number in the results is measured
on the machine that runs this file. Run as a normal (non-root) user:

  C1GIT_BIN=/path/to/gitea  python3 tests/run_all.py --work /tmp/c1lab [--mirror https://github.com/OWNER/REPO]

Writes results/results.json and results/RESULTS.md next to this file's parent.
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from c1git.core import (ORG, PUBLIC_ORG, Api, credential_changes, AssetStore, Instance, audit_seal, audit_verify, backup, backup_verify,  # noqa: E402
                        bootstrap_org, install_policy_hook, mirror_repo, protect_branches, ref_map, restore, run, sha256_file)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = []
PW = "Tr0ub4dor-C1-%d" % random.randint(1000, 9999)


def check(tid, name, ok, detail="", **measured):
    RESULTS.append({"id": tid, "name": name, "pass": bool(ok), "detail": detail, **measured})
    print(("PASS " if ok else "FAIL ") + tid + " " + name + (" | " + detail if detail else ""), flush=True)


def git(args, cwd=None, env=None, check_=True, home=None):
    e = dict(os.environ)
    if home:
        e["HOME"] = home
    e["GIT_TERMINAL_PROMPT"] = "0"
    if env:
        e.update(env)
    return run(["git", *args], cwd=cwd, env=e, check=check_)


def url_with(inst, user, token, repo):
    return "http://%s:%s@127.0.0.1:%d/%s/%s.git" % (user, token, inst.http_port, ORG, repo)


def write_file(path, data):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="/tmp/c1lab")
    ap.add_argument("--mirror", default="")
    ap.add_argument("--mirror-cache", default="")
    ap.add_argument("--static", default=os.environ.get("C1GIT_STATIC", ""))
    a = ap.parse_args()
    binary = os.environ.get("C1GIT_BIN", "gitea")
    flavor = os.environ.get("C1GIT_FLAVOR", "gitea")
    if os.path.exists(a.work):
        shutil.rmtree(a.work)
    os.makedirs(a.work)
    home = os.path.join(a.work, "client-home")
    os.makedirs(home)
    git(["config", "--global", "user.name", "C1 Test"], home=home)
    git(["config", "--global", "user.email", "c1-test@example.invalid"], home=home)
    git(["config", "--global", "init.defaultBranch", "main"], home=home)
    git(["lfs", "install", "--skip-repo"], home=home)
    meta = {"binary": binary, "flavor": flavor, "version": run([binary, "--version"]).stdout.strip(),
            "host_cpus": os.cpu_count(), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

    # ------------------------------------------------------------------ setup
    inst = Instance(os.path.join(a.work, "server-a"), binary, static_root=a.static or None, flavor=flavor)
    inst.render()
    t0 = time.time()
    inst.migrate()
    meta["db_migrate_s"] = round(time.time() - t0, 1)
    meta["startup_s"] = round(inst.start(), 1)
    time.sleep(3)
    meta["idle_rss_mb"] = inst.rss_mb()
    try:
        suite(inst, a, home, meta, binary, flavor)
    finally:
        meta["end_rss_mb"] = inst.rss_mb()
        inst.stop()
        meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        write_results(meta)
    sys.exit(0 if all(r["pass"] for r in RESULTS) else 1)


def suite(inst, a, home, meta, binary, flavor):
    users = {"jamee": dict(admin=True), "ava-dev": {}, "sam-studio": {}, "rio-reader": {}, "oz-outsider": {},
             "c1-migrator": dict(admin=True)}
    for u, kw in users.items():
        inst.create_user(u, "%s@c1.invalid" % u, password=PW, **kw)
    bot_ok = True
    try:
        inst.create_user("claude-bot", "claude-bot@c1.invalid", bot=True)
    except RuntimeError as e:
        bot_ok = False
        inst.create_user("claude-bot", "claude-bot@c1.invalid", password=PW)
    check("T00", "Bot account type for Claude", bot_ok, "created as a bot (no password, token only)" if bot_ok else "this server has no bot type; made a normal user")
    tok = {"jamee": inst.token("jamee", "setup", "all"), "c1-migrator": inst.token("c1-migrator", "import", "all")}
    for u in ("sam-studio", "rio-reader", "oz-outsider"):
        tok[u] = inst.token(u, "dev", "write:repository,write:issue,write:user,read:organization")
    # ava makes her own token through the API with her password, the way a person would (this path is audited)
    st, body = Api(inst.url, user="ava-dev", password=PW).req("POST", "/users/ava-dev/tokens",
                                                             {"name": "ava-laptop", "scopes": ["write:repository", "write:issue", "write:user", "read:organization"]})
    tok["ava-dev"] = body["sha1"]
    tok["claude-bot"] = inst.token("claude-bot", "claude-dev", "write:repository,write:issue,read:user,read:organization")
    admin = Api(inst.url, tok["jamee"])
    api = {u: Api(inst.url, t) for u, t in tok.items()}
    anon = Api(inst.url)

    repos = [{"name": "c1-platform", "description": "FlixSyncTV + CreatorOne Studios site"},
             {"name": "creatorone-studios", "studio": True}, {"name": "vista-agi-code"}, {"name": "omnirender"},
             {"name": "cinema-studios", "studio": True}, {"name": "sacarr-cinematography", "studio": True},
             {"name": "magnus-boce"}, {"name": "c1-infra"}, {"name": "c1-public-sdk", "public": True}]
    t0 = time.time()
    teams = bootstrap_org(admin, repos)
    for user, team in (("ava-dev", "core-dev"), ("sam-studio", "studio-dev"), ("rio-reader", "readers"), ("claude-bot", "bots")):
        admin.ok("PUT", "/teams/%d/members/%s" % (teams[team], user))
    admin.ok("PUT", "/teams/%d/members/jamee" % teams["Owners"]) if teams.get("Owners") else None
    n_hooks = install_policy_hook(inst)
    for r in repos:
        protect_branches(admin, r["name"], org=PUBLIC_ORG if r.get("public") else ORG)
    meta["bootstrap_s"] = round(time.time() - t0, 1)
    check("T01", "Private org with 4 teams and 8 repos, a separate public org, branch rules and policy hook on every repo", n_hooks == len(repos),
          "%d repos got the policy hook" % n_hooks, seconds=meta["bootstrap_s"])

    # ---------------------------------------------------------- privacy
    st_anon, _ = anon.req("GET", "/repos/%s/c1-platform" % ORG)
    st_oz, _ = api["oz-outsider"].req("GET", "/repos/%s/c1-platform" % ORG)
    st_rio, _ = api["rio-reader"].req("GET", "/repos/%s/c1-platform" % ORG)
    st_nope, _ = api["oz-outsider"].req("GET", "/repos/%s/does-not-exist" % ORG)
    priv = admin.ok("GET", "/repos/%s/c1-platform" % ORG)["private"]
    check("T02", "Repos private by default; strangers get the same 404 as a missing repo",
          priv and st_anon in (401, 403, 404) and st_oz == 404 and st_nope == 404 and st_rio == 200,
          "anonymous=%s outsider=%s missing=%s reader=%s" % (st_anon, st_oz, st_nope, st_rio))
    st_pub, _ = api["oz-outsider"].req("GET", "/repos/%s/c1-public-sdk" % PUBLIC_ORG)
    st_pub_anon, _ = anon.req("GET", "/repos/%s/c1-public-sdk" % PUBLIC_ORG)
    check("T03", "Public repos live in a separate public org; any signed-in account can read them", st_pub == 200,
          "signed-in outsider=%s, anonymous=%s (sign-in stays required; GitHub can stay the world-facing copy)" % (st_pub, st_pub_anon))

    # ---------------------------------------------------------- HTTPS + SSH
    work = os.path.join(a.work, "clients")
    os.makedirs(work)
    c_ava = os.path.join(work, "ava")
    t0 = time.time()
    p = git(["clone", url_with(inst, "ava-dev", tok["ava-dev"], "c1-platform"), c_ava], home=home, check_=False)
    clone_s = round(time.time() - t0, 2)
    p2 = git(["clone", "http://127.0.0.1:%d/%s/c1-platform.git" % (inst.http_port, ORG), os.path.join(work, "anon")], home=home, check_=False)
    check("T04", "HTTPS clone with token works; without sign-in it is refused", p.returncode == 0 and p2.returncode != 0,
          "clone %.2fs" % clone_s)

    keyf = os.path.join(home, "id_ava")
    run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", keyf])
    # key changes are made with the person's password (Forgejo refuses tokens for this)
    ava_pw = Api(inst.url, user="ava-dev", password=PW)
    ava_pw.ok("POST", "/user/keys", {"title": "ava laptop", "key": open(keyf + ".pub").read().strip()})
    ssh_env = {"GIT_SSH_COMMAND": "ssh -i %s -p %d -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=%s/known_hosts" % (keyf, inst.ssh_port, home)}
    c_ssh = os.path.join(work, "ava-ssh")
    p = git(["clone", "ssh://git@127.0.0.1:%d/%s/c1-platform.git" % (inst.ssh_port, ORG), c_ssh], env=ssh_env, home=home, check_=False)
    ok_clone = p.returncode == 0
    if ok_clone:
        git(["checkout", "-b", "feature/ssh-test"], cwd=c_ssh, home=home)
        write_file(os.path.join(c_ssh, "ssh.txt"), b"pushed over ssh\n")
        git(["add", "."], cwd=c_ssh, home=home)
        git(["commit", "-m", "ssh test"], cwd=c_ssh, home=home)
        p3 = git(["push", "origin", "feature/ssh-test"], cwd=c_ssh, env=ssh_env, home=home, check_=False)
    check("T05", "SSH clone and push with a key (built-in SSH server)", ok_clone and p3.returncode == 0, (p.stderr or "")[-200:] if not ok_clone else "")

    # ---------------------------------------------------------- branch protection
    write_file(os.path.join(c_ava, "app.py"), b"print('hello creatorone')\n")
    git(["add", "."], cwd=c_ava, home=home)
    git(["commit", "-m", "direct to main"], cwd=c_ava, home=home)
    p = git(["push", "origin", "main"], cwd=c_ava, home=home, check_=False)
    check("T06", "Direct push to protected main is refused for a developer", p.returncode != 0, p.stderr.strip().splitlines()[-1][:160] if p.stderr else "")
    c_j = os.path.join(work, "jamee")
    git(["clone", url_with(inst, "jamee", tok["jamee"], "c1-platform"), c_j], home=home)
    git(["commit", "--allow-empty", "-m", "rewrite"], cwd=c_j, home=home)
    git(["reset", "--hard", "HEAD~1"], cwd=c_j, home=home)
    write_file(os.path.join(c_j, "x.txt"), b"rewritten history\n")
    git(["add", "."], cwd=c_j, home=home)
    git(["commit", "--amend", "-m", "rewritten"], cwd=c_j, home=home)
    p = git(["push", "--force", "origin", "main"], cwd=c_j, home=home, check_=False)
    check("T07", "Force-push to main is refused even for the owner/admin", p.returncode != 0, p.stderr.strip().splitlines()[-1][:160] if p.stderr else "")
    p = git(["push", "origin", ":main"], cwd=c_j, home=home, check_=False)
    check("T08", "Deleting protected main is refused", p.returncode != 0)

    # ---------------------------------------------------------- pull requests
    git(["reset", "--hard", "origin/main"], cwd=c_ava, home=home)
    git(["checkout", "-b", "feature/player"], cwd=c_ava, home=home)
    write_file(os.path.join(c_ava, "player.py"), b"def play():\n    return 'ok'\n")
    git(["add", "."], cwd=c_ava, home=home)
    git(["commit", "-m", "add player"], cwd=c_ava, home=home)
    git(["push", "origin", "feature/player"], cwd=c_ava, home=home)
    pr = api["ava-dev"].ok("POST", "/repos/%s/c1-platform/pulls" % ORG, {"title": "Add player", "head": "feature/player", "base": "main"})
    st_m1, _ = api["ava-dev"].req("POST", "/repos/%s/c1-platform/pulls/%d/merge" % (ORG, pr["number"]), {"Do": "merge"})
    api["rio-reader"].req("POST", "/repos/%s/c1-platform/pulls/%d/reviews" % (ORG, pr["number"]), {"event": "APPROVED", "body": "lgtm"})
    st_m2, _ = api["ava-dev"].req("POST", "/repos/%s/c1-platform/pulls/%d/merge" % (ORG, pr["number"]), {"Do": "merge"})
    admin.ok("POST", "/repos/%s/c1-platform/pulls/%d/reviews" % (ORG, pr["number"]), {"event": "APPROVED", "body": "Approved by Jamee"})
    st_m3, _ = api["ava-dev"].req("POST", "/repos/%s/c1-platform/pulls/%d/merge" % (ORG, pr["number"]), {"Do": "merge"})
    merged = admin.ok("GET", "/repos/%s/c1-platform/pulls/%d" % (ORG, pr["number"]))["merged"]
    check("T09", "Pull request needs an approval from an owner or core dev before it can merge",
          st_m1 != 200 and st_m2 != 200 and st_m3 == 200 and merged,
          "no approval=%s, reader approval=%s, owner approval=%s" % (st_m1, st_m2, st_m3))

    # ---------------------------------------------------------- roles
    c_bot = os.path.join(work, "bot")
    git(["clone", url_with(inst, "claude-bot", tok["claude-bot"], "c1-platform"), c_bot], home=home)
    git(["checkout", "-b", "claude/fix-typo"], cwd=c_bot, home=home)
    write_file(os.path.join(c_bot, "README.md"), b"# c1-platform\nFixed by Claude.\n")
    git(["add", "."], cwd=c_bot, home=home)
    git(["commit", "-m", "Fix typo"], cwd=c_bot, home=home)
    p_push = git(["push", "origin", "claude/fix-typo"], cwd=c_bot, home=home, check_=False)
    st_pr, bpr = api["claude-bot"].req("POST", "/repos/%s/c1-platform/pulls" % ORG, {"title": "Fix typo", "head": "claude/fix-typo", "base": "main"})
    st_bm, _ = api["claude-bot"].req("POST", "/repos/%s/c1-platform/pulls/%d/merge" % (ORG, bpr["number"]), {"Do": "merge"}) if st_pr == 201 else (0, None)
    admin.ok("POST", "/repos/%s/c1-platform/pulls/%d/reviews" % (ORG, bpr["number"]), {"event": "APPROVED", "body": "ok"}) if st_pr == 201 else None
    st_bm2, _ = api["claude-bot"].req("POST", "/repos/%s/c1-platform/pulls/%d/merge" % (ORG, bpr["number"]), {"Do": "merge"}) if st_pr == 201 else (0, None)
    git(["checkout", "main"], cwd=c_bot, home=home)
    git(["commit", "--allow-empty", "-m", "bot to main"], cwd=c_bot, home=home)
    p_main = git(["push", "origin", "main"], cwd=c_bot, home=home, check_=False)
    st_set, _ = api["claude-bot"].req("PATCH", "/repos/%s/c1-platform" % ORG, {"private": False})
    st_del, _ = api["claude-bot"].req("DELETE", "/repos/%s/c1-platform" % ORG)
    check("T10", "Claude bot: can push a branch and open a PR; cannot merge, push main, change settings or delete",
          p_push.returncode == 0 and st_pr == 201 and st_bm != 200 and st_bm2 != 200 and p_main.returncode != 0 and st_set in (403, 404) and st_del in (403, 404),
          "push=%s pr=%s merge=%s merge_after_approval=%s main=%s settings=%s delete=%s" % (p_push.returncode, st_pr, st_bm, st_bm2, p_main.returncode, st_set, st_del))
    c_rio = os.path.join(work, "rio")
    git(["clone", url_with(inst, "rio-reader", tok["rio-reader"], "c1-platform"), c_rio], home=home)
    git(["checkout", "-b", "reader-try"], cwd=c_rio, home=home)
    git(["commit", "--allow-empty", "-m", "x"], cwd=c_rio, home=home)
    p = git(["push", "origin", "reader-try"], cwd=c_rio, home=home, check_=False)
    check("T11", "Reader can clone but cannot push", p.returncode != 0)
    def can_push(user, repo):
        d = os.path.join(work, "%s-%s" % (user, repo))
        q = git(["clone", url_with(inst, user, tok[user], repo), d], home=home, check_=False)
        if q.returncode != 0:
            return False
        git(["checkout", "-b", "try-%s" % user], cwd=d, home=home)
        git(["commit", "--allow-empty", "-m", "try"], cwd=d, home=home)
        return git(["push", "origin", "try-%s" % user], cwd=d, home=home, check_=False).returncode == 0
    s1, s2 = can_push("sam-studio", "creatorone-studios"), can_push("sam-studio", "vista-agi-code")
    check("T12", "Studio dev can work on Studios repos only, not VISTA code", s1 and not s2, "studios=%s vista=%s" % (s1, s2))

    # ---------------------------------------------------------- LFS + policy
    c_lfs = os.path.join(work, "ava-lfs")
    git(["clone", url_with(inst, "ava-dev", tok["ava-dev"], "omnirender"), c_lfs], home=home)
    git(["checkout", "-b", "feature/lfs"], cwd=c_lfs, home=home)
    git(["lfs", "track", "*.mp4"], cwd=c_lfs, home=home)
    vid = os.urandom(25 * 1024 * 1024)
    write_file(os.path.join(c_lfs, "media", "trailer_test.mp4"), vid)
    src_sha = sha256_file(os.path.join(c_lfs, "media", "trailer_test.mp4"))
    git(["add", "."], cwd=c_lfs, home=home)
    git(["commit", "-m", "lfs video"], cwd=c_lfs, home=home)
    t0 = time.time()
    p = git(["push", "origin", "feature/lfs"], cwd=c_lfs, home=home, check_=False)
    lfs_push_s = round(time.time() - t0, 2)
    c_lfs2 = os.path.join(work, "rio-lfs")
    t0 = time.time()
    q = git(["clone", "-b", "feature/lfs", url_with(inst, "rio-reader", tok["rio-reader"], "omnirender"), c_lfs2], home=home, check_=False)
    lfs_clone_s = round(time.time() - t0, 2)
    same = q.returncode == 0 and sha256_file(os.path.join(c_lfs2, "media", "trailer_test.mp4")) == src_sha
    check("T13", "Git LFS: 25 MB video pushed and cloned back byte-identical", p.returncode == 0 and same,
          "push %.2fs, clone %.2fs" % (lfs_push_s, lfs_clone_s), lfs_push_s=lfs_push_s, lfs_clone_s=lfs_clone_s)

    def try_push(name, files, lfs_track=None):
        d = os.path.join(work, "pol-" + name)
        git(["clone", url_with(inst, "ava-dev", tok["ava-dev"], "vista-agi-code"), d], home=home)
        git(["checkout", "-b", "pol/" + name], cwd=d, home=home)
        if lfs_track:
            git(["lfs", "track", lfs_track], cwd=d, home=home)
        for path, data in files.items():
            write_file(os.path.join(d, path), data)
        git(["add", "-A"], cwd=d, home=home)
        git(["commit", "-m", name], cwd=d, home=home)
        r = git(["push", "origin", "pol/" + name], cwd=d, home=home, check_=False)
        return r.returncode == 0, r.stderr
    fake_key = b"aws_key = 'AKIA" + b"ABCDEFGHIJKLMNOP" + b"'\n"
    cases = [
        ("big-blob", {"data/big.dat": os.urandom(25 * 1024 * 1024)}, None, False),
        ("weights-in-git", {"models/tiny.safetensors": b"\0" * 2048}, None, False),
        ("secret", {"config/settings.py": fake_key}, None, False),
        ("dotenv", {".env": b"DB_PASS=hunter2\n"}, None, False),
        ("protected-path", {"vista/checkpoints/v5b.pt": os.urandom(1024 * 64)}, "*.pt", False),
        ("v5a-name", {"weights/v5a_PRODUCTION.pt": os.urandom(4096)}, "*.pt", False),
        ("weights-via-lfs", {"models/demo.safetensors": os.urandom(1024 * 512)}, "*.safetensors", True),
        ("c1asset-pointer", {"models/vista_demo.pt": b"c1asset v1\nname vista/demo.pt\nsha256 " + b"a" * 64 + b"\nbytes 5242880\nkind checkpoint\n"}, None, True),
        ("normal-code", {"src/train.py": b"import torch\n"}, None, True),
    ]
    detail = []
    allok = True
    for name, files, track, expect in cases:
        ok, err = try_push(name, files, track)
        detail.append("%s=%s" % (name, "accepted" if ok else "rejected"))
        allok &= (ok == expect)
    check("T14", "Push policy: blocks big files, weights/media outside LFS, secrets, .env and protected VISTA paths; allows LFS, pointers and code",
          allok, ", ".join(detail))

    # ---------------------------------------------------------- protected asset store
    store = AssetStore(os.path.join(a.work, "asset-store"))
    ck = os.path.join(a.work, "fake_v5b_checkpoint.pt")
    write_file(ck, os.urandom(5 * 1024 * 1024))
    e = store.put(ck, "vista/v5b-test.pt", "checkpoint", protected=True, actor="jamee")
    try:
        store.put(ck, "vista/v5b-test.pt", "checkpoint", actor="ava-dev")
        overwrite_blocked = False
    except PermissionError:
        overwrite_blocked = True
    ok_v, _ = store.verify()
    obj = os.path.join(store.root, "objects", e["sha256"][:2], e["sha256"])
    os.chmod(obj, 0o644)
    with open(obj, "r+b") as f:
        f.write(b"X")
    bad_v, bad = store.verify()
    check("T15", "Asset store: protected checkpoint is write-once; corruption is detected", overwrite_blocked and ok_v and not bad_v,
          "overwrite blocked=%s, clean verify=%s, corrupt detected=%s" % (overwrite_blocked, ok_v, not bad_v))

    # ---------------------------------------------------------- audit
    dbp = os.path.join(inst.work, "data", "gitea.db")
    import sqlite3
    con = sqlite3.connect(dbp)
    try:
        acts = [r[0] for r in con.execute("SELECT action FROM audit_event")]
        has_audit = True
    except sqlite3.OperationalError:
        acts, has_audit = [], False
    pushes = con.execute("SELECT count(*) FROM action").fetchone()[0]
    con.close()
    want = ["repository:create", "user:accesstoken:add", "repository:branch:protection:add", "organization:team:member:add", "pr:merge"]
    missing = [w for w in want if w not in acts]
    check("T16", "Audit log records repo creation, tokens, team changes, branch rules and PR merges", has_audit and not missing,
          "%d audit events; missing=%s" % (len(acts), missing), audit_events=len(acts))
    gaps = [g for g in ("user:key:ssh:add",) if g not in acts]
    RESULTS.append({"id": "T16b", "name": "Known gap: SSH keys added through the API are not in the audit log (web UI adds are)",
                    "pass": True, "info": True, "detail": "not recorded via API: %s; covered by CreatorOne's own key-change log" % gaps if gaps else "recorded"})
    print("INFO T16b", gaps, flush=True)
    if has_audit:
        chain = os.path.join(a.work, "backups", "audit-chain.jsonl")
        os.makedirs(os.path.dirname(chain), exist_ok=True)
        n1 = audit_seal(dbp, chain)
        n2 = audit_seal(dbp, os.path.join(a.work, "backups", "activity-chain.jsonl"), table="action")
        ok1, _ = audit_verify(chain)
        lines = open(chain).read().splitlines()
        t = json.loads(lines[len(lines) // 2])
        t["event"]["actor_id"] = 999
        lines[len(lines) // 2] = json.dumps(t, sort_keys=True)
        open(chain + ".tampered", "w").write("\n".join(lines) + "\n")
        ok2, where = audit_verify(chain + ".tampered")
        check("T17", "Sealed audit copy: hash chain verifies, and an edited line is caught", ok1 and not ok2,
              "%d audit + %d activity events sealed; tamper caught at line %s" % (n1, n2, where))
        st_path, cc_path = os.path.join(a.work, "backups", "cred-state.json"), os.path.join(a.work, "backups", "credential-chain.jsonl")
        ev1 = credential_changes(dbp, st_path, cc_path)
        kid = ava_pw.ok("GET", "/user/keys")[0]["id"]
        ava_pw.ok("DELETE", "/user/keys/%d" % kid)
        ev2 = credential_changes(dbp, st_path, cc_path)
        okc, nc = audit_verify(cc_path)
        check("T17b", "CreatorOne credential log covers the gap: SSH key and token adds and removes are sealed",
              any(e["kind"] == "ssh_key" and e["change"] == "add" for e in ev1) and any(e["kind"] == "ssh_key" and e["change"] == "remove" for e in ev2) and okc,
              "%d changes logged, chain verifies=%s" % (nc, okc))
        ava_pw.ok("POST", "/user/keys", {"title": "ava laptop", "key": open(keyf + ".pub").read().strip()})

    # ---------------------------------------------------------- backup + restore + recovery
    feature_sha = git(["rev-parse", "HEAD"], cwd=c_ssh, home=home).stdout.strip()
    bdir, bsec = backup(inst, os.path.join(a.work, "backups"))
    okm, badm = backup_verify(bdir)
    size_mb = round(sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(bdir) for f in fs) / 1048576, 1)
    check("T18", "Backup: full dump + per-repo bundles + checksums", okm, "%.1f s, %.1f MB" % (bsec, size_mb), backup_s=round(bsec, 1), backup_mb=size_mb)
    # accident: developer deletes a branch on the server
    git(["push", "origin", ":feature/ssh-test"], cwd=c_ssh, env=ssh_env, home=home)
    gone = git(["ls-remote", url_with(inst, "ava-dev", tok["ava-dev"], "c1-platform"), "refs/heads/feature/ssh-test"], home=home).stdout.strip() == ""
    bundle = os.path.join(bdir, "bundles", "creatorone__c1-platform.bundle")
    rec = os.path.join(work, "recover")
    git(["clone", "--mirror", bundle, rec], home=home)
    git(["push", url_with(inst, "ava-dev", tok["ava-dev"], "c1-platform"), "refs/heads/feature/ssh-test:refs/heads/feature/ssh-test"], cwd=rec, home=home)
    back = git(["ls-remote", url_with(inst, "ava-dev", tok["ava-dev"], "c1-platform"), "refs/heads/feature/ssh-test"], home=home).stdout.split()
    check("T19", "Recovery: an accidentally deleted branch comes back from the backup with the same commit",
          gone and back and back[0] == feature_sha, "commit %s" % feature_sha[:10])

    inst.stop()
    t0 = time.time()
    b = restore(bdir, os.path.join(a.work, "server-b"), binary, static_root=a.static or None)
    b.start()
    restore_s = round(time.time() - t0, 1)
    inst.start()
    ra = {}
    mismatched = []
    for r in repos:
        ua, ub = url_with(inst, "jamee", tok["jamee"], r["name"]), url_with(b, "jamee", tok["jamee"], r["name"])
        if r.get("public"):
            ua, ub = ua.replace("/%s/" % ORG, "/%s/" % PUBLIC_ORG), ub.replace("/%s/" % ORG, "/%s/" % PUBLIC_ORG)
        la = ref_map(git(["ls-remote", ua], home=home).stdout.splitlines())
        lb = ref_map(git(["ls-remote", ub], home=home).stdout.splitlines())
        ra[r["name"]] = len(la)
        if la != lb:
            mismatched.append(r["name"])
    c_rb = os.path.join(work, "restored-lfs")
    q = git(["clone", "-b", "feature/lfs", url_with(b, "rio-reader", tok["rio-reader"], "omnirender"), c_rb], home=home, check_=False)
    lfs_same = q.returncode == 0 and sha256_file(os.path.join(c_rb, "media", "trailer_test.mp4")) == src_sha
    st_tok, _ = Api(b.url, tok["claude-bot"]).req("GET", "/user")
    st_priv, _ = Api(b.url).req("GET", "/repos/%s/c1-platform" % ORG)
    b.stop()
    check("T20", "Restore into a brand-new server: every branch and tag matches, LFS video intact, tokens and privacy kept",
          not mismatched and lfs_same and st_tok == 200 and st_priv in (401, 403, 404),
          "restore %.1fs; %d refs compared; mismatched=%s; token=%s; anon=%s" % (restore_s, sum(ra.values()), mismatched, st_tok, st_priv), restore_s=restore_s)

    # ---------------------------------------------------------- mirror his GitHub repo
    if a.mirror:
        mirror_test(inst, a, home, tok, admin, work)
    meta["work_dir_mb"] = round(int(run(["du", "-sm", inst.work]).stdout.split()[0]), 1)


def mirror_test(inst, a, home, tok, admin, work):
    name = "flixsynctv"
    admin.ok("POST", "/orgs/%s/repos" % ORG, {"name": name, "private": True, "auto_init": False, "description": "Copy of GitHub " + a.mirror})
    install_policy_hook(inst)
    mdir = a.mirror_cache or os.path.join(a.work, "github-mirror.git")
    push_url = url_with(inst, "c1-migrator", tok["c1-migrator"], name)
    t0 = time.time()
    with TreeRSS(inst.proc.pid) as m:
        timing = mirror_repo(a.mirror, mdir, push_url)
    total = round(time.time() - t0, 1)
    timing["push_peak_server_mb"] = round(m.peak / 1048576)
    snap = ref_map(run(["git", "-C", mdir, "for-each-ref", "--format=%(objectname) %(refname)"]).stdout.splitlines())
    ours = ref_map(git(["ls-remote", push_url], home=home).stdout.splitlines())
    diff = sorted(set(snap.items()) ^ set(ours.items()))
    server_repo = os.path.join(inst.work, "repos", ORG, name + ".git")
    fsck = run(["git", "-C", server_repo, "fsck", "--full", "--no-dangling"], check=False)
    cnt_src = run(["git", "-C", mdir, "rev-list", "--branches", "--tags", "--count"]).stdout.strip()
    cnt_dst = run(["git", "-C", server_repo, "rev-list", "--all", "--count"]).stdout.strip()
    tree_src = run(["git", "-C", mdir, "rev-list", "--objects", "--branches", "--tags"]).stdout.count("\n")
    tree_dst = run(["git", "-C", server_repo, "rev-list", "--objects", "--all"]).stdout.count("\n")
    size = run(["du", "-sm", server_repo]).stdout.split()[0]
    pr_refs = run(["git", "-C", mdir, "for-each-ref", "refs/pull/"]).stdout.count("\n")
    check("T21", "Copy of GitHub repo %s: every branch and tag identical to the snapshot copied, history verified" % a.mirror.rsplit("/", 1)[-1],
          not diff and fsck.returncode == 0 and cnt_src == cnt_dst and tree_src == tree_dst and len(snap) > 0,
          "%d branches+tags match, %s commits and %d objects on both sides, fsck %s, %s MB on disk, fetch %.1fs + push %.1fs (server peak %d MB), LFS objects %s; %d GitHub pull-request refs not copied (PR pages stay on GitHub)" % (
              len(snap), cnt_dst, tree_dst, "clean" if fsck.returncode == 0 else "FAILED", size, timing["fetch_s"], timing["push_s"], timing["push_peak_server_mb"], timing.get("lfs_objects"), pr_refs),
          refs=len(snap), commits=int(cnt_dst), objects=tree_dst, mirror_mb=int(size), mirror_total_s=total)
    # GitHub is live (other work pushes to it), so catch up once and compare with GitHub as it is right now
    t0 = time.time()
    mirror_repo(a.mirror, mdir, push_url)
    sync_s = round(time.time() - t0, 1)
    gh = ref_map(git(["ls-remote", a.mirror], home=home).stdout.splitlines())
    ours = ref_map(git(["ls-remote", push_url], home=home).stdout.splitlines())
    moved = sorted(k for k in set(gh) | set(ours) if gh.get(k) != ours.get(k))
    check("T21b", "Catch-up sync: after one incremental sync the copy matches GitHub live", not moved,
          "sync %.1fs; branches different from GitHub right now: %s" % (sync_s, moved or "none"), sync_s=sync_s)
    protect_branches(admin, name)
    d = os.path.join(work, "mirror-dev")
    t0 = time.time()
    with TreeRSS(inst.proc.pid) as m:
        git(["clone", url_with(inst, "ava-dev", tok["ava-dev"], name), d], home=home)
    clone_s = round(time.time() - t0, 1)
    clone_peak_mb = round(m.peak / 1048576)
    git(["checkout", "-b", "feature/new-demo"], cwd=d, home=home)
    write_file(os.path.join(d, "backend", "static", "demo_videos", "new_demo.mp4"), os.urandom(3 * 1024 * 1024))
    git(["add", "."], cwd=d, home=home)
    git(["commit", "-m", "new demo video"], cwd=d, home=home)
    p = git(["push", "origin", "feature/new-demo"], cwd=d, home=home, check_=False)
    check("T22", "After the copy, new pushes follow the rules: a new mp4 outside LFS is refused", p.returncode != 0,
          "developer clone of the copy took %.1fs; server plus git peak memory during it %d MB" % (clone_s, clone_peak_mb),
          mirror_clone_s=clone_s, clone_peak_server_mb=clone_peak_mb)
    # full-size backup and restore with the real repo in it
    bdir, bsec = backup(inst, os.path.join(a.work, "backups-full"))
    okm, _ = backup_verify(bdir)
    bmb = round(sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(bdir) for f in fs) / 1048576)
    inst.stop()
    t0 = time.time()
    c = restore(bdir, os.path.join(a.work, "server-c"), inst.binary, static_root=inst.static_root)
    c.start()
    rsec = round(time.time() - t0, 1)
    inst.start()
    la = ref_map(git(["ls-remote", url_with(inst, "jamee", tok["jamee"], name)], home=home).stdout.splitlines())
    lc = ref_map(git(["ls-remote", url_with(c, "jamee", tok["jamee"], name)], home=home).stdout.splitlines())
    fsck_c = run(["git", "-C", os.path.join(c.work, "repos", ORG, name + ".git"), "fsck", "--full", "--no-dangling"], check=False).returncode
    c.stop()
    check("T23", "Full backup with the 2.8 GB repo inside, restored to a new server and checked",
          okm and la == lc and fsck_c == 0, "backup %.1fs, %d MB; restore %.1fs; %d refs match; fsck %s" % (bsec, bmb, rsec, len(lc), "clean" if fsck_c == 0 else "FAILED"),
          full_backup_s=round(bsec, 1), full_backup_mb=bmb, full_restore_s=rsec)


class TreeRSS:
    """Samples the summed memory of the server and every git process it starts."""
    def __init__(self, pgid):
        import threading
        self.pgid, self.peak, self.stop_ = pgid, 0, False
        self.t = threading.Thread(target=self.loop, daemon=True)

    def loop(self):
        while not self.stop_:
            tot = 0
            for pid in os.listdir("/proc"):
                if not pid.isdigit():
                    continue
                try:
                    st = open("/proc/%s/stat" % pid).read().rsplit(")", 1)[1].split()
                    if int(st[2]) == self.pgid:
                        tot += int(st[21]) * 4096
                except Exception:
                    pass
            self.peak = max(self.peak, tot)
            time.sleep(0.2)

    def __enter__(self):
        self.t.start()
        return self

    def __exit__(self, *a):
        self.stop_ = True
        self.t.join()


def write_results(meta):
    out = os.path.join(HERE, "results")
    os.makedirs(out, exist_ok=True)
    tag = meta.get("flavor", "gitea")
    data = {"meta": meta, "tests": RESULTS, "passed": sum(r["pass"] for r in RESULTS), "total": len(RESULTS)}
    json.dump(data, open(os.path.join(out, "results-%s.json" % tag), "w"), indent=1)
    lines = ["# CreatorOne Git prototype results (%s)" % tag, "", "%d of %d checks passed." % (data["passed"], data["total"]), "",
             "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |"]
    for r in RESULTS:
        lines.append("| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["pass"] else "FAIL", r["detail"].replace("|", "/")))
    lines += ["", "```", json.dumps(meta, indent=1), "```"]
    open(os.path.join(out, "RESULTS-%s.md" % tag), "w").write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
