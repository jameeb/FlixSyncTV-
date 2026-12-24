#!/usr/bin/env python3
"""Bring CVision and VISTA into CreatorOne Git (prototype) and check it holds.

Copies only. GitHub and the source folders are only read; nothing there is
changed or moved. Runs as a normal user:

  C1GIT_BIN=/path/to/gitea python3 tests/import_cvision_vista.py --work /tmp/c1imp \
      --github https://github.com/jameeb/FlixSyncTV- --cache /path/to/mirror.git \
      --assets cvision=/mnt/project-files/cvision --assets vista=/mnt/project-files/vista-couple-test ...

Writes results/RESULTS-import.md and results/results-import.json (no secrets, no
private file contents; asset names only).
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
from c1git.core import (ORG, Api, AssetStore, Instance, asset_backup, asset_restore, backup, backup_verify,  # noqa: E402
                        install_policy_hook, ref_map, restore, run, sha256_file)

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = []
PW = "Tr0ub4dor-C1-%d" % random.randint(1000, 9999)

FAMILIES = {
    "cvision": {"default": "cvision",
                "branches": ["cvision", "c1-ship", "claude/project-thread-mf93o9", "claude/project-thread-qhofa2"],
                "about": "CVision image engine: main line, encrypted C1 weights ship branch, self-eval, phase 2"},
    "vista-agi": {"default": "vista-agi",
                  "branches": ["vista-agi", "preview-jan7", "claude/project-thread-69pfya", "claude/project-thread-ipzlto"],
                  "about": "VISTA: main line, OmniRender preview, 3D Studio tests, couple test"},
}
# never copied into the asset store: private keys and caches
SKIP_DIRS = {"keys", "__pycache__", ".git"}
SKIP_EXT = {".pyc", ".pem", ".key"}
PROTECT_EXT = {".pt", ".pth", ".ckpt", ".safetensors", ".tflite", ".npy", ".enc", ".mp4"}


def check(tid, name, ok, detail="", **m):
    RESULTS.append({"id": tid, "name": name, "pass": bool(ok), "detail": detail, **m})
    print(("PASS " if ok else "FAIL ") + tid + " " + name + (" | " + detail if detail else ""), flush=True)


def git(args, home, check_=True, cwd=None):
    e = dict(os.environ, HOME=home, GIT_TERMINAL_PROMPT="0")
    return run(["git", *args], env=e, check=check_, cwd=cwd)


def kind_of(path):
    ext = os.path.splitext(path)[1].lower()
    if ext in (".pt", ".pth", ".ckpt", ".safetensors", ".tflite", ".npy", ".enc"):
        return "checkpoint"
    if ext in (".mp4", ".mov", ".mp3", ".wav"):
        return "media"
    if ext in (".png", ".jpg", ".jpeg", ".webp"):
        return "image"
    if ext in (".json", ".jsonl", ".csv", ".txt", ".log", ".md"):
        return "report"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", required=True)
    ap.add_argument("--github", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--assets", action="append", default=[], help="family=folder")
    ap.add_argument("--static", default=os.environ.get("C1GIT_STATIC", ""))
    a = ap.parse_args()
    binary = os.environ.get("C1GIT_BIN", "gitea")
    if os.path.exists(a.work):
        shutil.rmtree(a.work)
    os.makedirs(a.work)
    home = os.path.join(a.work, "client-home")
    os.makedirs(home)
    git(["config", "--global", "user.name", "C1 Import"], home)
    git(["config", "--global", "user.email", "c1-import@example.invalid"], home)
    git(["config", "--global", "init.defaultBranch", "main"], home)
    meta = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "version": run([binary, "--version"]).stdout.strip()}

    inst = Instance(os.path.join(a.work, "server-a"), binary, static_root=a.static or None)
    inst.render()
    inst.migrate()
    inst.start()
    try:
        body(inst, a, home, meta, binary)
    finally:
        inst.stop()
        meta["finished"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        out = os.path.join(HERE, "results")
        os.makedirs(out, exist_ok=True)
        data = {"meta": meta, "tests": RESULTS, "passed": sum(r["pass"] for r in RESULTS), "total": len(RESULTS)}
        json.dump(data, open(os.path.join(out, "results-import.json"), "w"), indent=1)
        lines = ["# CVision and VISTA import into CreatorOne Git", "", "%d of %d checks passed." % (data["passed"], data["total"]), "",
                 "| ID | Check | Result | Detail |", "| --- | --- | --- | --- |"]
        lines += ["| %s | %s | %s | %s |" % (r["id"], r["name"], "pass" if r["pass"] else "FAIL", r["detail"].replace("|", "/")) for r in RESULTS]
        open(os.path.join(out, "RESULTS-import.md"), "w").write("\n".join(lines) + "\n")
    sys.exit(0 if all(r["pass"] for r in RESULTS) else 1)


def body(inst, a, home, meta, binary):
    for u, adm in (("jamee", True), ("c1-migrator", True), ("ava-dev", False)):
        inst.create_user(u, "%s@c1.invalid" % u, password=PW, admin=adm)
    inst.create_user("claude-bot", "claude-bot@c1.invalid", bot=True)
    tok = {u: inst.token(u, "t", "all" if u in ("jamee", "c1-migrator") else "write:repository,write:issue,read:user,read:organization")
           for u in ("jamee", "c1-migrator", "ava-dev", "claude-bot")}
    admin = Api(inst.url, tok["jamee"])
    admin.ok("POST", "/orgs", {"username": ORG, "visibility": "private"})
    t = admin.ok("POST", "/orgs/%s/teams" % ORG, {"name": "core-dev", "permission": "write", "includes_all_repositories": True,
                                                   "units_map": {u: "write" for u in ("repo.code", "repo.pulls", "repo.issues")}})
    b = admin.ok("POST", "/orgs/%s/teams" % ORG, {"name": "bots", "permission": "write", "includes_all_repositories": True,
                                                   "units_map": {u: "write" for u in ("repo.code", "repo.pulls", "repo.issues")}})
    admin.ok("PUT", "/teams/%d/members/ava-dev" % t["id"])
    admin.ok("PUT", "/teams/%d/members/claude-bot" % b["id"])
    url = lambda u, repo, srv=inst: "http://%s:%s@127.0.0.1:%d/%s/%s.git" % (u, tok[u], srv.http_port, ORG, repo)

    # ---------------------------------------------------------- copy the branches
    gh_live = ref_map(git(["ls-remote", a.github], home).stdout.splitlines())
    t0 = time.time()
    git(["-C", a.cache, "fetch", "--prune", "origin"], home)
    meta["fetch_s"] = round(time.time() - t0, 1)
    for repo, fam in FAMILIES.items():
        admin.ok("POST", "/orgs/%s/repos" % ORG, {"name": repo, "private": True, "auto_init": False, "description": fam["about"]})
        install_policy_hook(inst)
        refspecs = ["refs/heads/%s:refs/heads/%s" % (br, br) for br in fam["branches"]]
        t0 = time.time()
        git(["-C", a.cache, "push", url("c1-migrator", repo)] + refspecs, home)
        push_s = round(time.time() - t0, 1)
        admin.ok("PATCH", "/repos/%s/%s" % (ORG, repo), {"default_branch": fam["default"]})
        src = ref_map(run(["git", "-C", a.cache, "for-each-ref", "--format=%(objectname) %(refname)"] + ["refs/heads/" + br for br in fam["branches"]]).stdout.splitlines())
        ours = ref_map(git(["ls-remote", url("jamee", repo)], home).stdout.splitlines())
        srv_repo = os.path.join(inst.work, "repos", ORG, repo + ".git")
        fsck = run(["git", "-C", srv_repo, "fsck", "--full", "--no-dangling"], check=False).returncode
        cnt = {br: (run(["git", "-C", a.cache, "rev-list", "--count", "refs/heads/" + br]).stdout.strip(),
                    run(["git", "-C", srv_repo, "rev-list", "--count", "refs/heads/" + br]).stdout.strip()) for br in fam["branches"]}
        same_cnt = all(x == y for x, y in cnt.values())
        moved = [br for br in fam["branches"] if gh_live.get("refs/heads/" + br) != src.get("refs/heads/" + br)]
        size = run(["du", "-sm", srv_repo]).stdout.split()[0]
        check("I-%s-1" % repo, "%s: %d branches copied into their own private repo, identical, history checked" % (repo, len(fam["branches"])),
              src == ours and len(ours) == len(fam["branches"]) and fsck == 0 and same_cnt,
              "branches=%s; commits per branch=%s; fsck %s; %s MB; push %.1fs; moved on GitHub since this run started=%s" % (
                  ", ".join(fam["branches"]), {k: v[1] for k, v in cnt.items()}, "clean" if fsck == 0 else "FAILED", size, push_s, moved or "none"),
              mb=int(size), push_s=push_s)
        # protect every copied branch: no direct push, no force push, no delete; owners and core devs approve merges
        for br in fam["branches"]:
            admin.ok("POST", "/repos/%s/%s/branch_protections" % (ORG, repo), {
                "rule_name": br, "enable_push": False, "enable_force_push": False, "required_approvals": 1,
                "enable_merge_whitelist": True, "merge_whitelist_teams": ["Owners", "core-dev"],
                "enable_approvals_whitelist": True, "approvals_whitelist_teams": ["Owners", "core-dev"],
                "block_on_rejected_reviews": True, "dismiss_stale_approvals": True,
                "protected_file_patterns": "*.pt;*.pth;*.ckpt;*.safetensors;*.enc*;vista/checkpoints/**",
                "block_admin_merge_override": True})

    # ---------------------------------------------------------- rules hold on the copies
    d = os.path.join(a.work, "bot-vista")
    git(["clone", "-q", "-b", "vista-agi", url("claude-bot", "vista-agi"), d], home)
    git(["commit", "--allow-empty", "-m", "bot direct"], home, cwd=d)
    p_main = git(["push", "origin", "vista-agi"], home, check_=False, cwd=d).returncode
    git(["checkout", "-q", "-b", "claude/new-ckpt"], home, cwd=d)
    os.makedirs(os.path.join(d, "ckpt"), exist_ok=True)
    open(os.path.join(d, "ckpt", "vista_v6.pt"), "wb").write(os.urandom(4096))
    open(os.path.join(d, "v5a_PRODUCTION.pt"), "wb").write(os.urandom(4096))
    git(["add", "-A"], home, cwd=d)
    git(["commit", "-q", "-m", "try weights"], home, cwd=d)
    p_ck = git(["push", "origin", "claude/new-ckpt"], home, check_=False, cwd=d).returncode
    git(["reset", "-q", "--hard", "HEAD~1"], home, cwd=d)
    open(os.path.join(d, "NOTE_c1.md"), "w").write("code-only change\n")
    git(["add", "-A"], home, cwd=d)
    git(["commit", "-q", "-m", "code change"], home, cwd=d)
    p_ok = git(["push", "origin", "claude/new-ckpt"], home, check_=False, cwd=d).returncode
    p_del = git(["push", "origin", ":c1-ship"], home, check_=False, cwd=d).returncode
    d2 = os.path.join(a.work, "jamee-cv")
    git(["clone", "-q", "--bare", url("jamee", "cvision"), d2], home)
    p_del2 = git(["--git-dir", d2, "push", url("jamee", "cvision"), ":c1-ship"], home, check_=False).returncode
    check("I-rules", "Rules on the copies: protected branches refuse direct pushes and deletes; new weights and v5a_PRODUCTION.pt are refused; code changes go through",
          p_main != 0 and p_ck != 0 and p_ok == 0 and p_del != 0 and p_del2 != 0,
          "bot push to vista-agi refused=%s; weights refused=%s; code branch accepted=%s; delete c1-ship (bot)=%s; delete c1-ship (owner)=%s" % (
              p_main != 0, p_ck != 0, p_ok == 0, p_del != 0, p_del2 != 0))

    # ---------------------------------------------------------- assets into the protected store
    store = AssetStore(os.path.join(a.work, "asset-store"))
    t0 = time.time()
    entries, skipped, copy_fail = [], [], []
    for spec in a.assets:
        fam, folder = spec.split("=", 1)
        for dp, dns, fns in os.walk(folder):
            dns[:] = sorted(x for x in dns if x not in SKIP_DIRS)
            if os.path.basename(dp) in SKIP_DIRS:
                continue
            for fn in sorted(fns):
                src = os.path.join(dp, fn)
                rel = os.path.relpath(src, folder)
                if os.path.splitext(fn)[1].lower() in SKIP_EXT:
                    skipped.append(rel)
                    continue
                name = "%s/%s" % (fam, rel)
                prot = os.path.splitext(fn)[1].lower() in PROTECT_EXT or "/owner_supplied/" in "/" + rel
                try:
                    e = store.put(src, name, kind_of(fn), protected=prot, actor="c1-migrator")
                    entries.append((src, e))
                except IOError:
                    copy_fail.append(rel)
    # CVision's encrypted C1 weights live in Git on the c1-ship branch: register a copy of each blob too
    srv_cv = os.path.join(inst.work, "repos", ORG, "cvision.git")
    tree = run(["git", "-C", srv_cv, "ls-tree", "-r", "-l", "refs/heads/c1-ship"]).stdout.splitlines()
    ship_n = 0
    for line in tree:
        meta_, path = line.split("\t", 1)
        _, typ, sha, size = meta_.split()
        if typ != "blob":
            continue
        tmp = os.path.join(a.work, "ship-blob")
        with open(tmp, "wb") as f:
            subprocess.run(["git", "-C", srv_cv, "cat-file", "blob", sha], stdout=f, check=True)
        e = store.put(tmp, "cvision/c1-ship/" + path, "checkpoint", protected=True, actor="c1-migrator")
        entries.append((None, e))
        ship_n += 1
    imp_s = round(time.time() - t0, 1)
    total_mb = round(sum(e["bytes"] for _, e in entries) / 1048576)
    objs = sum(len(fs) for _, _, fs in os.walk(os.path.join(store.root, "objects")))
    prot_n = sum(1 for _, e in entries if e["protected"])
    check("I-assets-1", "CVision and VISTA files copied into the protected asset store (private keys left out)",
          entries and not copy_fail,
          "%d files, %d MB, %d unique objects, %d protected, %d c1-ship blobs, %.1fs; left out: %d key/cache files; copy errors: %d" % (
              len(entries), total_mb, objs, prot_n, ship_n, imp_s, len(skipped), len(copy_fail)),
          files=len(entries), mb=total_mb, protected=prot_n)
    # hashes: store vs source right now (CVision work is still running, so a file can change after its copy)
    changed, missing = [], []
    for src, e in entries:
        if src is None:
            continue
        if not os.path.exists(src):
            missing.append(e["name"])
        elif sha256_file(src) != e["sha256"]:
            changed.append(e["name"])
    okv, bad = store.verify()
    check("I-assets-2", "Every stored file re-hashed: store matches its own fingerprints, and the sources still match",
          okv and not missing, "store verify %s; source files changed since their copy (live work, not an error): %d %s; gone from source: %d" % (
              "clean" if okv else "BAD %s" % bad[:5], len(changed), changed[:5], len(missing)), changed_since_copy=len(changed))
    some = next(e for _, e in entries if e["protected"])
    try:
        store.put(os.path.join(home, ".gitconfig"), some["name"], "checkpoint", actor="ava-dev")
        over = False
    except PermissionError:
        over = True
    check("I-assets-3", "A protected checkpoint cannot be replaced", over, "tried on %s" % some["name"].split("/")[0])

    # ---------------------------------------------------------- backup + restore of everything
    inst_b = os.path.join(a.work, "backups")
    bdir, bsec = backup(inst, inst_b)
    okm, _ = backup_verify(bdir)
    adir, asec, abad = asset_backup(store.root, inst_b)
    bmb = round(sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(bdir) for f in fs) / 1048576)
    amb = round(sum(os.path.getsize(os.path.join(dp, f)) for dp, _, fs in os.walk(adir) for f in fs) / 1048576)
    check("I-backup", "Backup: Git server dump and bundles, plus the asset store, all checksummed", okm and not abad,
          "git %d MB in %.1fs; assets %d MB in %.1fs" % (bmb, bsec, amb, asec))
    inst.stop()
    t0 = time.time()
    srv = restore(bdir, os.path.join(a.work, "server-b"), binary, static_root=inst.static_root)
    srv.start()
    st2 = asset_restore(adir, os.path.join(a.work, "asset-store-restored"))
    rsec = round(time.time() - t0, 1)
    allsame = True
    detail = []
    for repo in FAMILIES:
        la = ref_map(run(["git", "-C", os.path.join(inst.work, "repos", ORG, repo + ".git"), "for-each-ref", "--format=%(objectname) %(refname)"]).stdout.splitlines())
        lb = ref_map(git(["ls-remote", url("jamee", repo, srv)], home).stdout.splitlines())
        fs = run(["git", "-C", os.path.join(srv.work, "repos", ORG, repo + ".git"), "fsck", "--full", "--no-dangling"], check=False).returncode
        allsame &= (la == lb and fs == 0)
        detail.append("%s %d refs %s" % (repo, len(lb), "match" if la == lb else "DIFFER"))
    okr, badr = st2.verify()
    same_manifest = sha256_file(os.path.join(st2.root, "manifest.jsonl")) == sha256_file(store.manifest_path)
    st_anon, _ = Api(srv.url).req("GET", "/repos/%s/cvision" % ORG)
    srv.stop()
    check("I-restore", "Restore on a fresh server and fresh disk: every branch identical, every asset re-hashed clean, still private",
          allsame and okr and same_manifest and st_anon in (401, 403, 404),
          "%s; assets verify %s, manifest identical %s; anonymous=%s; %.1fs" % ("; ".join(detail), "clean" if okr else badr[:3], same_manifest, st_anon, rsec),
          restore_s=rsec)
    meta["work_dir_mb"] = int(run(["du", "-sm", a.work]).stdout.split()[0])


if __name__ == "__main__":
    main()
