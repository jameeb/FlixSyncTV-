"""c1git command line. Run as the account that owns the Gitea data (never root).

  python3 -m c1git init      --work /srv/c1git/gitea --binary /usr/local/bin/gitea --domain git.example.com
  python3 -m c1git bootstrap --url http://127.0.0.1:3000 --token TOKEN
  python3 -m c1git hooks     --work /srv/c1git/gitea
  python3 -m c1git seal      --work /srv/c1git/gitea --out /srv/c1git/backups/audit
  python3 -m c1git backup    --work /srv/c1git/gitea --binary /usr/local/bin/gitea --out /srv/c1git/backups
  python3 -m c1git verify-backup DIR
  python3 -m c1git asset-put FILE --store /srv/c1git/assets --name vista/v5b.pt --kind checkpoint --protect --actor jamee
  python3 -m c1git asset-verify --store /srv/c1git/assets
  python3 -m c1git mirror    --from https://github.com/OWNER/REPO --cache DIR --to URL_WITH_TOKEN
"""
import argparse
import json
import os
import sys

from .core import (AssetStore, Api, Instance, audit_seal, audit_verify, backup, backup_verify, bootstrap_org,
                   credential_changes, install_policy_hook, mirror_repo, protect_branches)

DEFAULT_REPOS = [
    {"name": "c1-platform", "description": "FlixSyncTV + CreatorOne Studios (one site)", "auto_init": False},
    {"name": "creatorone-studios", "studio": True}, {"name": "vista-agi-code"}, {"name": "omnirender"},
    {"name": "cinema-studios", "studio": True}, {"name": "sacarr-cinematography", "studio": True},
    {"name": "magnus-boce"}, {"name": "c1-infra"},
]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="c1git")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init")
    p.add_argument("--work", required=True); p.add_argument("--binary", required=True)
    p.add_argument("--domain", required=True); p.add_argument("--http-port", type=int, default=3000)
    p.add_argument("--ssh-port", type=int, default=2222)
    p.add_argument("--http-addr", default="127.0.0.1", help="where Gitea's web side listens (127.0.0.1 behind Caddy; the Docker bridge address behind an existing proxy)")
    p.add_argument("--ssh-listen", default="0.0.0.0", help="where Git over SSH listens")
    p.add_argument("--two-factor", choices=["enforced", "later"], default="enforced",
                   help="later: the installer turns it on itself once set-up is done (Gitea gives a person without two-factor no repo access)")
    p = sub.add_parser("bootstrap"); p.add_argument("--url", required=True); p.add_argument("--token", required=True)
    p = sub.add_parser("hooks"); p.add_argument("--work", required=True)
    p = sub.add_parser("seal"); p.add_argument("--work", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("backup"); p.add_argument("--work", required=True); p.add_argument("--binary", required=True); p.add_argument("--out", required=True)
    p = sub.add_parser("verify-backup"); p.add_argument("dir")
    p = sub.add_parser("asset-put"); p.add_argument("file"); p.add_argument("--store", required=True); p.add_argument("--name", required=True)
    p.add_argument("--kind", required=True); p.add_argument("--protect", action="store_true"); p.add_argument("--actor", required=True)
    p = sub.add_parser("asset-verify"); p.add_argument("--store", required=True)
    p = sub.add_parser("mirror"); p.add_argument("--from", dest="src", required=True); p.add_argument("--cache", required=True); p.add_argument("--to", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "init":
        inst = Instance(a.work, a.binary, http_port=a.http_port, ssh_port=a.ssh_port)
        inst.render()
        txt = open(inst.conf).read()
        txt = txt.replace("ROOT_URL = http://127.0.0.1:%d/" % a.http_port, "ROOT_URL = https://%s/" % a.domain)
        txt = txt.replace("DOMAIN = 127.0.0.1", "DOMAIN = %s" % a.domain).replace("SSH_DOMAIN = 127.0.0.1", "SSH_DOMAIN = %s" % a.domain)
        txt = txt.replace("COOKIE_SECURE = false", "COOKIE_SECURE = true")
        if a.two_factor == "enforced":
            txt = txt.replace("[security]\n", "[security]\nTWO_FACTOR_AUTH = enforced\n", 1)
        txt = txt.replace("HTTP_ADDR = 127.0.0.1", "HTTP_ADDR = %s" % a.http_addr).replace("SSH_LISTEN_HOST = 127.0.0.1", "SSH_LISTEN_HOST = %s" % a.ssh_listen)
        open(inst.conf, "w").write(txt)
        inst.migrate()
        print("config written to", inst.conf)
    elif a.cmd == "bootstrap":
        api = Api(a.url, a.token)
        bootstrap_org(api, DEFAULT_REPOS)
        empty = []
        for r in DEFAULT_REPOS:
            if r.get("auto_init", True) is False:
                st, br = api.req("GET", "/repos/%s/%s/branches" % ("creatorone", r["name"]))
                if st != 200 or not br:
                    empty.append(r["name"])      # no branches yet: its rules go on when code arrives
                    continue
            protect_branches(api, r["name"])
        print("org, teams, repos and branch rules ready" + ("; still empty, rules added once code is in: " + ", ".join(empty) if empty else ""))
    elif a.cmd == "hooks":
        inst = Instance(a.work, "gitea")
        print("policy hook installed in", install_policy_hook(inst), "repos")
    elif a.cmd == "seal":
        os.makedirs(a.out, exist_ok=True)
        db = os.path.join(a.work, "data", "gitea.db")
        n1 = audit_seal(db, os.path.join(a.out, "audit-chain.jsonl"))
        n2 = audit_seal(db, os.path.join(a.out, "activity-chain.jsonl"), table="action")
        ev = credential_changes(db, os.path.join(a.out, "cred-state.json"), os.path.join(a.out, "credential-chain.jsonl"))
        ok = all(audit_verify(os.path.join(a.out, f))[0] for f in ("audit-chain.jsonl", "activity-chain.jsonl", "credential-chain.jsonl"))
        print(json.dumps({"audit": n1, "activity": n2, "credentials": len(ev), "chains_verify": ok}))
        return 0 if ok else 2
    elif a.cmd == "backup":
        d, secs = backup(Instance(a.work, a.binary), a.out)
        print(d, "%.1fs" % secs)
    elif a.cmd == "verify-backup":
        ok, bad = backup_verify(a.dir)
        print("ok" if ok else "BAD: %s" % bad)
        return 0 if ok else 2
    elif a.cmd == "asset-put":
        print(json.dumps(AssetStore(a.store).put(a.file, a.name, a.kind, protected=a.protect, actor=a.actor)))
    elif a.cmd == "asset-verify":
        ok, bad = AssetStore(a.store).verify()
        print("ok" if ok else "BAD: %s" % bad)
        return 0 if ok else 2
    elif a.cmd == "mirror":
        print(json.dumps(mirror_repo(a.src, a.cache, a.to)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
