#!/usr/bin/env python3
"""Move the code into CreatorOne Git and keep it in step with GitHub until the switch-over.

GitHub is only read: nothing there is changed, moved or deleted. Each run fetches what is
new on GitHub and adds it to CreatorOne Git, then checks that every moved branch is the same
commit in both places. A branch that was changed only in CreatorOne Git is never overwritten;
it is reported instead.

  sudo python3 deploy/move.py            copy, or catch up (safe to run any time; the timer runs it)
  sudo python3 deploy/move.py --status   show the last result
  sudo python3 deploy/move.py --finish   switch-over: CreatorOne Git becomes the main copy

After the switch-over the same timer keeps a bridge for Claude: Claude's own GitHub branches
(claude/*) come into CreatorOne Git as the claude-bot account, under the normal push rules, and
CreatorOne Git's branches and tags go back to GitHub with this server's own deploy key, so Claude
sessions that work on GitHub see the latest code. Nothing is ever force-pushed either way: a branch
that moved on both sides is left as it is and reported. The deploy key is made by the install
(secrets/github_deploy_key); its public half is shown in the dashboard's Git tab and has to be added
once to the GitHub repo's deploy keys with write access before the push back can work.

What moves where is in deploy/move.json. The copy is pushed by its own account, c1-migrator,
which only this tool uses: it may write the moved branches (also the protected ones) and is the
one account the push policy lets through, because old history is copied as it is.
The result is written to data/move/status.json and shown in the dashboard's Git tab.
"""
import argparse, base64, fcntl, fnmatch, json, os, subprocess, sys, time, urllib.parse

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = json.load(open(os.path.join(HOME, "deploy", "move.json")))
STATE = os.path.join(HOME, "data", "move")
STATUS = os.path.join(STATE, "status.json")
ORG = "creatorone"
BOT = "c1-migrator"
GITEA = "http://127.0.0.1:3000"
CACHE = "/data/c1-move"            # inside the Git service's own disk: GitHub's copy, so catch-ups only fetch what is new
GIT_TUNE = ["-c", "pack.threads=2", "-c", "pack.windowMemory=256m", "-c", "core.bigFileThreshold=32m"]


def dc(args, env=None, timeout=7200, check=True, stdin=None):
    p = subprocess.run(["docker", "compose", *args], cwd=HOME, capture_output=True, text=True, timeout=timeout,
                       env=dict(os.environ, **(env or {})), input=stdin)
    if check and p.returncode:
        raise RuntimeError("docker compose %s failed:\n%s\n%s" % (" ".join(a for a in args if "Authorization" not in a)[:300],
                                                                  p.stdout[-2000:], p.stderr[-2000:]))
    return p


def gitea_cli(*args, check=True):
    return dc(["exec", "-T", "gitea", "/usr/local/bin/gitea", "--config", "/data/gitea/conf/app.ini", "--work-path", "/data/gitea", *args], check=check)


def secret(name):
    p = os.path.join(HOME, "secrets", name)
    return open(p).read().strip() if os.path.exists(p) else ""


def api(method, path, body=None):
    """Gitea's API from inside its own container (no TLS, no name lookup); the token never sits in a command line."""
    p = dc(["exec", "-T", "-e", "C1TOK", "gitea", "sh", "-c",
            'curl -sS -X %s -H "Authorization: token $C1TOK" -H "Content-Type: application/json" --data-binary @- -w "\\n%%{http_code}" "%s/api/v1%s"'
            % (method, GITEA, path)], env={"C1TOK": secret("gitea_admin_token")}, stdin=json.dumps(body) if body is not None else "", check=False)
    out = p.stdout.rsplit("\n", 1)
    try:
        st = int(out[-1])
    except ValueError:
        return 0, p.stderr[-300:]
    try:
        return st, json.loads(out[0]) if out[0].strip() else None
    except ValueError:
        return st, out[0][:300]


def git(args, auth=False, timeout=7200, check=True, extra=None):
    """git inside the Git service, as its own user. auth=True pushes as c1-migrator, auth="claude" as claude-bot
    (token passed by environment, never on a command line)."""
    env, names = dict(extra or {}), []
    if auth:
        who, tok = ("claude-bot", secret("claude_bot_token")) if auth == "claude" else (BOT, secret("c1_migrator_token"))
        cred = base64.b64encode(("%s:%s" % (who, tok)).encode()).decode()
        env.update({"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.%s/.extraHeader" % GITEA,
                    "GIT_CONFIG_VALUE_0": "Authorization: Basic " + cred})
    names = sum((["-e", k] for k in env), [])
    return dc(["exec", "-T", *names, "gitea", "git", *GIT_TUNE, *args], env=env, timeout=timeout, check=check)


def refs(lines):
    out = {}
    for l in lines.splitlines():
        parts = l.split()
        if len(parts) >= 2 and parts[1].startswith(("refs/heads/", "refs/tags/")) and not parts[1].endswith("^{}"):
            out[parts[1]] = parts[0]
    return out


def ensure_account():
    users = gitea_cli("admin", "user", "list").stdout.split()
    if BOT not in users:
        gitea_cli("admin", "user", "create", "--username", BOT, "--email", BOT + "@c1.lan", "--user-type", "bot")
    if not secret("c1_migrator_token"):
        tok = gitea_cli("admin", "user", "generate-access-token", "--username", BOT, "--token-name", "c1-move-%d" % int(time.time()),
                        "--scopes", "write:repository", "--raw").stdout.strip().splitlines()[-1].strip()
        p = os.path.join(HOME, "secrets", "c1_migrator_token")
        with open(p, "w") as f:
            f.write(tok)
        os.chmod(p, 0o600)


def open_for_copy(repo):
    """c1-migrator may write this repo, and is the only account allowed past its protected-branch rules."""
    st, _ = api("PUT", "/repos/%s/%s/collaborators/%s" % (ORG, repo, BOT), {"permission": "write"})
    if st not in (204, 200):
        raise RuntimeError("could not give %s write access to %s (status %s)" % (BOT, repo, st))
    st, rules = api("GET", "/repos/%s/%s/branch_protections" % (ORG, repo))
    for r in (rules or []) if st == 200 else []:
        if r.get("enable_push") and BOT in (r.get("push_whitelist_usernames") or []):
            continue
        api("PATCH", "/repos/%s/%s/branch_protections/%s" % (ORG, repo, urllib.parse.quote(r["rule_name"], safe="")),
            {"enable_push": True, "enable_push_whitelist": True, "push_whitelist_usernames": [BOT], "push_whitelist_deploy_keys": False})


def close_after_copy(repo):
    st, rules = api("GET", "/repos/%s/%s/branch_protections" % (ORG, repo))
    for r in (rules or []) if st == 200 else []:
        api("PATCH", "/repos/%s/%s/branch_protections/%s" % (ORG, repo, urllib.parse.quote(r["rule_name"], safe="")),
            {"enable_push": False, "enable_push_whitelist": False, "push_whitelist_usernames": []})
    api("DELETE", "/repos/%s/%s/collaborators/%s" % (ORG, repo, BOT))


def fetch(key, url):
    cache = "%s/%s.git" % (CACHE, key)
    if git(["-C", cache, "rev-parse", "--git-dir"], check=False).returncode:
        git(["init", "-q", "--bare", cache])
        git(["-C", cache, "remote", "add", "origin", url])
        git(["-C", cache, "config", "--replace-all", "remote.origin.fetch", "+refs/heads/*:refs/heads/*"])
        git(["-C", cache, "config", "--add", "remote.origin.fetch", "+refs/tags/*:refs/tags/*"])
    git(["-C", cache, "remote", "set-url", "origin", url])
    t0 = time.time()
    if git(["-C", cache, "fetch", "-q", "--prune", "origin"], timeout=7200, check=False).returncode:
        # a damaged copy is thrown away and fetched again; it only ever holds what GitHub has
        dc(["exec", "-T", "gitea", "rm", "-rf", cache])
        return fetch(key, url)
    return cache, round(time.time() - t0, 1), refs(git(["-C", cache, "for-each-ref", "--format=%(objectname) %(refname)"]).stdout)


def move_repo(repo, spec, cache, src):
    want = {r: s for r, s in src.items() if (spec["branches"] == "all" and r.startswith("refs/heads/"))
            or (r.startswith("refs/heads/") and r[len("refs/heads/"):] in (spec["branches"] if spec["branches"] != "all" else []))
            or (spec.get("tags") and r.startswith("refs/tags/"))}
    missing_upstream = [b for b in (spec["branches"] if spec["branches"] != "all" else []) if "refs/heads/" + b not in src]
    url = "%s/%s/%s.git" % (GITEA, ORG, repo)
    before = refs(git(["ls-remote", url], auth=True).stdout)
    todo = [r for r, s in want.items() if before.get(r) != s]
    t0 = time.time()
    rejected = []
    for i in range(0, len(todo), 50):
        part = todo[i:i + 50]
        p = git(["-C", cache, "push", "--porcelain", url] + ["%s:%s" % (r, r) for r in part], auth=True, check=False, timeout=7200)
        for line in p.stdout.splitlines():
            bits = line.split("\t")
            if len(bits) >= 3 and bits[0].strip() == "!":
                rejected.append({"ref": bits[1].split(":")[-1], "why": bits[2][:120]})
        if p.returncode and not rejected:
            raise RuntimeError("push to %s failed: %s" % (repo, (p.stderr or p.stdout)[-600:]))
    push_s = round(time.time() - t0, 1)
    after = refs(git(["ls-remote", url], auth=True).stdout)
    if spec.get("default"):
        st, info = api("GET", "/repos/%s/%s" % (ORG, repo))
        if st == 200 and info.get("default_branch") != spec["default"] and "refs/heads/" + spec["default"] in after:
            api("PATCH", "/repos/%s/%s" % (ORG, repo), {"default_branch": spec["default"]})
    same = [r for r, s in want.items() if after.get(r) == s]
    return {"about": spec.get("about", ""), "branches": sum(1 for r in want if r.startswith("refs/heads/")),
            "tags": sum(1 for r in want if r.startswith("refs/tags/")), "updated": len(todo), "push_s": push_s,
            "same_as_github": len(same), "of": len(want), "match": len(same) == len(want),
            "different": sorted(r for r in want if after.get(r) != want[r]), "rejected": rejected,
            "only_in_creatorone": sorted(r for r in after if r not in src)[:50], "not_on_github": missing_upstream}


def move_snapshot(repo, spec, cache, src):
    """One folder of a source branch becomes its own repo: a new commit on top whenever the folder changed."""
    url = "%s/%s/%s.git" % (GITEA, ORG, repo)
    ref = "refs/heads/" + spec.get("to", "main")
    base = src.get("refs/heads/" + spec["snapshot_of"])
    if not base:
        return {"about": spec.get("about", ""), "branches": 1, "tags": 0, "updated": 0, "push_s": 0, "same_as_github": 0, "of": 1, "match": False,
                "different": [ref], "rejected": [], "only_in_creatorone": [], "not_on_github": [spec["snapshot_of"]]}
    tree = git(["-C", cache, "rev-parse", "%s:%s" % (base, spec["path"])]).stdout.strip()
    t0 = time.time()
    have = refs(git(["ls-remote", url], auth=True).stdout).get(ref)
    cur_tree = None
    if have:
        git(["-C", cache, "fetch", "-q", url, "+%s:refs/c1/%s/%s" % (ref, repo, spec.get("to", "main"))], auth=True)
        cur_tree = git(["-C", cache, "rev-parse", have + "^{tree}"]).stdout.strip()
    updated, rejected = 0, []
    if cur_tree != tree:
        ident = {"GIT_AUTHOR_NAME": BOT, "GIT_AUTHOR_EMAIL": BOT + "@c1.lan", "GIT_COMMITTER_NAME": BOT, "GIT_COMMITTER_EMAIL": BOT + "@c1.lan"}
        msg = "%s from %s at %s (%s)" % (repo, spec["snapshot_of"], base[:10], spec["path"])
        new = git(["-C", cache, "commit-tree", tree, "-m", msg] + (["-p", have] if have else []), extra=ident).stdout.strip()
        p = git(["-C", cache, "push", "--porcelain", url, "%s:%s" % (new, ref)], auth=True, check=False)
        if p.returncode:
            rejected.append({"ref": ref, "why": (p.stdout + p.stderr)[-120:]})
        updated = 1
    now = refs(git(["ls-remote", url], auth=True).stdout).get(ref)
    if now and now != have:
        git(["-C", cache, "fetch", "-q", url, "+%s:refs/c1/%s/%s" % (ref, repo, spec.get("to", "main"))], auth=True)
    same = bool(now) and git(["-C", cache, "rev-parse", now + "^{tree}"], check=False).stdout.strip() == tree
    return {"about": spec.get("about", ""), "branches": 1, "tags": 0, "updated": updated, "push_s": round(time.time() - t0, 1),
            "same_as_github": int(same), "of": 1, "match": same, "different": [] if same else [ref], "rejected": rejected,
            "only_in_creatorone": [], "not_on_github": [], "snapshot": {"of": spec["snapshot_of"], "commit": base, "path": spec["path"]}}


def live_check(url, src, wanted):
    """GitHub as it is right now, so the report says whether it moved on during the copy."""
    p = subprocess.run(["git", "ls-remote", url], capture_output=True, text=True, timeout=300)
    if p.returncode:
        return None
    live = refs(p.stdout)
    return sorted(r for r in wanted if live.get(r) != src.get(r))


def share(key, cache, results):
    """The copy of GitHub that catch-ups fetch into borrows its files from the moved repo that holds every
    branch, so the platform keeps one copy of the history, not two. Only done once that repo matches."""
    full = next((r for r, sp in PLAN["repos"].items() if sp.get("from") == key and sp.get("branches") == "all"), None)
    if not full or not results.get(full, {}).get("match"):
        return None
    objs = "/data/git/repositories/%s/%s.git/objects" % (ORG, full)
    have = dc(["exec", "-T", "gitea", "cat", cache + "/objects/info/alternates"], check=False).stdout.strip()
    if have != objs:
        dc(["exec", "-T", "gitea", "sh", "-c", "echo %s > %s/objects/info/alternates" % (objs, cache)])
    before = dc(["exec", "-T", "gitea", "du", "-sm", cache], check=False).stdout.split()[:1]
    git(["-C", cache, "-c", "pack.threads=1", "-c", "pack.windowMemory=64m", "-c", "pack.deltaCacheSize=32m",
         "repack", "-a", "-d", "-l", "-q"], timeout=7200, check=False)
    git(["-C", cache, "prune-packed"], check=False)
    after = dc(["exec", "-T", "gitea", "du", "-sm", cache], check=False).stdout.split()[:1]
    return {"repo": full, "copy_mb_before": int(before[0]) if before else None, "copy_mb_after": int(after[0]) if after else None}


def source_url(key):
    return os.environ.get("C1_MOVE_SOURCE_URL") or PLAN["sources"][key]       # override only for tests


def match(ref, pats):
    name = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else None
    return name is not None and any(fnmatch.fnmatchcase(name, p) for p in pats)


def deploy_key():
    """This server's own key for pushing back to GitHub; the public half is shown in the dashboard."""
    priv = os.path.join(HOME, "secrets", "github_deploy_key")
    if not os.path.exists(priv):
        subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "creatorone-git-push-back", "-f", priv], check=True)
        os.chmod(priv, 0o600)
    pub = open(priv + ".pub").read().strip()
    with open(os.path.join(STATE, "github_deploy_key.pub"), "w") as f:
        f.write(pub + "\n")
    if dc(["exec", "-T", "gitea", "test", "-s", CACHE + "/github_deploy_key"], check=False).returncode:
        dc(["exec", "-T", "gitea", "sh", "-c", "umask 077; cat > %s/github_deploy_key" % CACHE], stdin=open(priv).read())
    if dc(["exec", "-T", "gitea", "test", "-s", CACHE + "/known_hosts"], check=False).returncode:
        # GitHub's own published host keys, so the push never trusts an unknown host
        p = dc(["exec", "-T", "gitea", "curl", "-fsS", "https://api.github.com/meta"], check=False)
        try:
            keys = json.loads(p.stdout).get("ssh_keys", [])
        except ValueError:
            keys = []
        if keys:
            dc(["exec", "-T", "gitea", "sh", "-c", "cat > %s/known_hosts" % CACHE], stdin="".join("github.com %s\n" % k for k in keys))
    return pub


def bridge(old):
    """After the switch-over: Claude's GitHub branches in, CreatorOne Git's branches out. Never forced."""
    a = PLAN["after_switch"]
    repo, key = a["repo"], PLAN["repos"][a["repo"]]["from"]
    t0 = time.time()
    out = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "finished": old.get("finished"), "mode": "bridge",
           "repos": old.get("repos", {}), "sources": old.get("sources", {}), "all_match": True, "github_changed_by_this_tool": None}
    cache, fs, gh = fetch(key, source_url(key))
    url = "%s/%s/%s.git" % (GITEA, ORG, repo)
    here = refs(git(["ls-remote", url], auth="claude").stdout)
    # 1. Claude's GitHub branches come in as claude-bot (the push rules apply to it like anyone)
    want = {r: s for r, s in gh.items() if match(r, a["from_github"]) and here.get(r) != s}
    came_in, kept_in = [], []
    for r in sorted(want):
        p = git(["-C", cache, "push", "--porcelain", url, "%s:%s" % (r, r)], auth="claude", check=False)
        (came_in if p.returncode == 0 else kept_in).append(r)
    # 2. CreatorOne Git's branches and tags go back to GitHub
    back = os.environ.get("C1_MOVE_BACK_URL") or a.get("to_github")
    went_out, kept_out, waiting = [], [], None
    if back:
        git(["-C", cache, "fetch", "-q", url, "+refs/heads/*:refs/c1/%s/heads/*" % repo, "+refs/tags/*:refs/c1/%s/tags/*" % repo], auth="claude")
        mine = {r.replace("refs/c1/%s/" % repo, "refs/"): s for r, s in
                refs_any(git(["-C", cache, "for-each-ref", "--format=%(objectname) %(refname)", "refs/c1/%s/" % repo]).stdout).items()}
        extra = {}
        if back.startswith(("git@", "ssh://")):
            deploy_key()
            extra = {"GIT_SSH_COMMAND": "ssh -i %s/github_deploy_key -o IdentitiesOnly=yes -o BatchMode=yes -o StrictHostKeyChecking=yes "
                                        "-o UserKnownHostsFile=%s/known_hosts" % (CACHE, CACHE)}
        lr = git(["ls-remote", back], extra=extra, check=False, timeout=600)
        gh_now = refs(lr.stdout) if lr.returncode == 0 else gh
        todo = sorted(r for r, s in mine.items() if gh_now.get(r) != s)
        for i in range(0, len(todo), 50):
            part = todo[i:i + 50]
            p = git(["-C", cache, "push", "--porcelain", back] + ["refs/c1/%s/%s:%s" % (repo, r[len("refs/"):], r) for r in part],
                    extra=extra, check=False, timeout=3600)
            ok = {l.split("\t")[1].split(":")[-1] for l in p.stdout.splitlines() if l[:1] in ("*", " ", "+", "=", "-") and "\t" in l}
            went_out += [r for r in part if r in ok]
            kept_out += [r for r in part if r not in ok]
            if p.returncode and not ok and ("denied" in p.stderr.lower() or "publickey" in p.stderr):
                waiting = "this server's deploy key (shown in the Git tab) added to the GitHub repo with write access"
                break
        out["github_changed_by_this_tool"] = bool(went_out)
    out["bridge"] = {"github_fetch_s": fs, "from_github": came_in, "kept_here_not_overwritten": kept_in,
                     "to_github": went_out, "not_sent_back": kept_out[:50], "waiting_for": waiting,
                     "deploy_key": open(os.path.join(STATE, "github_deploy_key.pub")).read().strip() if os.path.exists(os.path.join(STATE, "github_deploy_key.pub")) else None}
    out["seconds"] = round(time.time() - t0, 1)
    tmp = STATUS + ".tmp"
    json.dump(out, open(tmp, "w"), indent=1)
    os.replace(tmp, STATUS)
    print(summary(out))
    return 0


def refs_any(lines):
    out = {}
    for l in lines.splitlines():
        parts = l.split()
        if len(parts) >= 2:
            out[parts[1]] = parts[0]
    return out


def run(finish=False):
    os.makedirs(STATE, exist_ok=True)
    lock = open(os.path.join(STATE, "move.lock"), "w")
    fcntl.flock(lock, fcntl.LOCK_EX)
    old = json.load(open(STATUS)) if os.path.exists(STATUS) else {}
    if old.get("finished") and not finish:
        return bridge(old) if PLAN.get("after_switch") else 0
    t0 = time.time()
    ensure_account()
    dc(["exec", "-T", "gitea", "mkdir", "-p", CACHE])
    if str((PLAN.get("after_switch") or {}).get("to_github", "")).startswith(("git@", "ssh://")):
        deploy_key()          # ready ahead of the switch-over, so its public half can be added to GitHub any time
    out = {"started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "repos": {}, "sources": {}}
    caches = {}
    for key in PLAN["sources"]:
        url = source_url(key)
        cache, fs, src = fetch(key, url)
        caches[key] = (cache, src)
        out["sources"][key] = {"url": url, "fetch_s": fs, "branches": sum(1 for r in src if r.startswith("refs/heads/")),
                               "tags": sum(1 for r in src if r.startswith("refs/tags/"))}
    for repo, spec in PLAN["repos"].items():
        st, _ = api("GET", "/repos/%s/%s" % (ORG, repo))
        if st == 404:
            api("POST", "/orgs/%s/repos" % ORG, {"name": repo, "private": True, "auto_init": False})
        open_for_copy(repo)
        cache, src = caches[spec["from"]]
        out["repos"][repo] = move_snapshot(repo, spec, cache, src) if spec.get("snapshot_of") else move_repo(repo, spec, cache, src)
    for key in PLAN["sources"]:
        out["sources"][key]["shared_with"] = share(key, caches[key][0], out["repos"])
    for key in PLAN["sources"]:
        url = source_url(key)
        wanted = set()
        for repo, spec in PLAN["repos"].items():
            if spec["from"] == key:
                if spec.get("snapshot_of"):
                    wanted.add("refs/heads/" + spec["snapshot_of"])
                elif spec["branches"] == "all":
                    wanted |= {r for r in caches[key][1] if r.startswith("refs/heads/") or spec.get("tags")}
                else:
                    wanted |= {"refs/heads/" + b for b in spec["branches"]}
        out["sources"][key]["moved_on_since_fetch"] = live_check(url, caches[key][1], wanted)
    out["seconds"] = round(time.time() - t0, 1)
    out["all_match"] = all(r["match"] for r in out["repos"].values())
    out["github_changed_by_this_tool"] = False      # it only reads GitHub (fetch and ls-remote)
    if finish:
        for repo in PLAN["repos"]:
            close_after_copy(repo)
        if not PLAN.get("after_switch"):
            subprocess.run(["systemctl", "disable", "--now", "creatorone-move.timer"], capture_output=True)
        out["finished"] = out["started"]
    tmp = STATUS + ".tmp"
    json.dump(out, open(tmp, "w"), indent=1)
    os.replace(tmp, STATUS)
    print(summary(out))
    return 0 if out["all_match"] else 1


def summary(s):
    lines = ["CreatorOne Git move, %s (%s s)" % (s.get("started"), s.get("seconds"))]
    for repo, r in s.get("repos", {}).items():
        lines.append("  %-12s %d branches, %d tags: %d of %d the same as GitHub, %d updated in %s s%s%s" % (
            repo, r["branches"], r["tags"], r["same_as_github"], r["of"], r["updated"], r["push_s"],
            "; changed only here, kept: " + ", ".join(x["ref"] for x in r["rejected"]) if r["rejected"] else "",
            "; not on GitHub: " + ", ".join(r["not_on_github"]) if r["not_on_github"] else ""))
    for key, x in s.get("sources", {}).items():
        mv = x.get("moved_on_since_fetch")
        lines.append("  GitHub %s: %d branches, %d tags; %s" % (key, x["branches"], x["tags"],
                     "could not re-check" if mv is None else ("unchanged during the copy" if not mv else "moved on during the copy: " + ", ".join(mv[:5]) + " (next run copies it)")))
    if s.get("finished"):
        lines.append("  Switch-over done %s: CreatorOne Git is the main copy; c1-migrator removed from the moved repos." % s["finished"])
    b = s.get("bridge")
    if b:
        lines.append("  Bridge for Claude: %d Claude branches in from GitHub%s; %d branches and tags back to GitHub%s%s" % (
            len(b["from_github"]), (" (changed here, kept: %s)" % ", ".join(b["kept_here_not_overwritten"])) if b["kept_here_not_overwritten"] else "",
            len(b["to_github"]), (" (moved on at GitHub, not forced: %s)" % ", ".join(b["not_sent_back"][:5])) if b["not_sent_back"] and not b["waiting_for"] else "",
            ("; waiting: " + b["waiting_for"]) if b["waiting_for"] else ""))
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--finish", action="store_true")
    a = ap.parse_args()
    if a.status:
        print(summary(json.load(open(STATUS))) if os.path.exists(STATUS) else "No move has run yet.")
        sys.exit(0)
    sys.exit(run(finish=a.finish))
