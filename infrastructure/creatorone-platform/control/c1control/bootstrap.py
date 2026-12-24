"""Create the CreatorOne org, teams, repos and branch rules (idempotent)."""
from .server import gitea

ORG = "creatorone"
UNITS = ["repo.code", "repo.issues", "repo.pulls", "repo.releases", "repo.wiki", "repo.projects", "repo.packages", "repo.actions"]
TEAMS = {"core-dev": ("write", True), "studio-dev": ("write", False), "readers": ("read", True), "bots": ("write", True),
         "riscv-lab": ("read", False)}   # the lab's clone account: read-only, RISC-V repos only
REPOS = [("c1-platform", False), ("creatorone-studios", True), ("cvision", False), ("vista-agi", False), ("omnirender", False),
         ("cinema-studios", True), ("sacarr-cinematography", True), ("magnus-boce", False), ("c1-infra", False),
         ("c1-rv32i", False)]
# Read-only copy of lowRISC Ibex (Apache-2.0), refreshed from GitHub every 24 h. Optional: if GitHub
# cannot be reached the rest of the platform is unaffected and the copy can be added later.
MIRRORS = [("ibex", "https://github.com/lowRISC/ibex.git")]


def ok(st, what):
    if st not in (200, 201, 204):
        raise SystemExit("%s failed: %s" % (what, st))


def main():
    st, _, _ = gitea("GET", "/orgs/" + ORG)
    if st == 404:
        st, _, _ = gitea("POST", "/orgs", {"username": ORG, "visibility": "private", "repo_admin_change_team_access": False})
        ok(st, "create org")
    st, teams, _ = gitea("GET", "/orgs/%s/teams" % ORG)
    have = {t["name"]: t["id"] for t in teams}
    for name, (perm, allrepos) in TEAMS.items():
        if name not in have:
            st, t, _ = gitea("POST", "/orgs/%s/teams" % ORG, {"name": name, "permission": perm, "includes_all_repositories": allrepos,
                                                             "units_map": {u: perm for u in UNITS}})
            ok(st, "team " + name)
            have[name] = t["id"]
    gitea("PUT", "/teams/%d/members/claude-bot" % have["bots"])
    for repo, studio in REPOS:
        st, _, _ = gitea("GET", "/repos/%s/%s" % (ORG, repo))
        if st == 404:
            st, _, _ = gitea("POST", "/orgs/%s/repos" % ORG, {"name": repo, "private": True, "auto_init": repo not in ("c1-platform", "cvision", "vista-agi"),
                                                             "default_branch": "main"})
            ok(st, "repo " + repo)
        if studio:
            gitea("PUT", "/teams/%d/repos/%s/%s" % (have["studio-dev"], ORG, repo))
        st, prot, _ = gitea("GET", "/repos/%s/%s/branch_protections" % (ORG, repo))
        names = {p["rule_name"] for p in prot} if st == 200 else set()
        for rule, n in (("main", 1), ("release/*", 2)):
            if rule not in names:
                st, _, _ = gitea("POST", "/repos/%s/%s/branch_protections" % (ORG, repo), {
                    "rule_name": rule, "enable_push": False, "enable_force_push": False, "required_approvals": n,
                    "enable_merge_whitelist": True, "merge_whitelist_teams": ["Owners", "core-dev"],
                    "enable_approvals_whitelist": True, "approvals_whitelist_teams": ["Owners", "core-dev"],
                    "block_on_rejected_reviews": True, "dismiss_stale_approvals": True,
                    "protected_file_patterns": "*.pt;*.pth;*.ckpt;*.safetensors;vista/checkpoints/**", "block_admin_merge_override": True})
                ok(st, "protect %s %s" % (repo, rule))
    for repo, src in MIRRORS:
        st, _, _ = gitea("GET", "/repos/%s/%s" % (ORG, repo))
        if st == 404:
            st, _, _ = gitea("POST", "/repos/migrate", {"clone_addr": src, "repo_owner": ORG, "repo_name": repo, "mirror": True,
                                                        "mirror_interval": "24h", "private": True, "service": "git"}, timeout=1200)
            print("mirror %s: %s" % (repo, "ok" if st in (200, 201) else "not added (status %s); add it later" % st))
    for repo in ("c1-rv32i",) + tuple(m[0] for m in MIRRORS):
        gitea("PUT", "/teams/%d/repos/%s/%s" % (have["riscv-lab"], ORG, repo))
    gitea("PUT", "/teams/%d/members/riscv-lab" % have["riscv-lab"])
    print("org, teams, %d repos, %d mirrors and branch rules ready" % (len(REPOS), len(MIRRORS)))


if __name__ == "__main__":
    main()
