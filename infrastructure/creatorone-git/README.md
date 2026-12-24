# CreatorOne Git

CreatorOne's own private Git hosting: Gitea 28 (MIT) as the Git core, plus a
CreatorOne layer (`c1git`) that we own. Prototype only: nothing here is
deployed, and no GitHub repo is changed or deleted by it.

## What is here

| Path | What it is |
| --- | --- |
| `config/app.ini.tmpl` | Hardened Gitea config: private by default, sign-in required, built-in SSH, LFS, audit log on and kept forever, no outside calls |
| `hooks/c1-policy`, `hooks/policy.json` | Server push policy: no files over 20 MB outside LFS, no weights/media/datasets outside LFS or asset pointers, no secrets or `.env`, no change to protected VISTA paths (e.g. `v5a_PRODUCTION.pt`) |
| `c1git/core.py` | Instance setup, API client, org/teams/repos/branch rules as code, hook installer, sealed audit and credential logs, backup/restore, protected asset store, GitHub copy tool |
| `c1git/__main__.py` | Command line: `python3 -m c1git init/bootstrap/hooks/seal/backup/verify-backup/asset-put/asset-verify/mirror` |
| `tests/run_all.py` | Measured test suite (privacy, SSH/HTTPS, branch rules, PRs, roles, Claude bot, LFS, policy, asset store, audit, backup, restore, GitHub copy) |
| `results/` | Results of the last runs (`RESULTS-gitea.md`, `results-gitea.json`; Forgejo results come from GitHub CI) |
| `deploy/` | `install-host.sh` for Ubuntu 24.04 (Oracle free tier or a spare PC), Caddy HTTPS, systemd units for server, nightly backup and hourly audit seal. Not run yet. |

## Run the tests

Run as a normal user (Gitea refuses root). Needs `git`, `git-lfs`, `ssh`, Python 3.

```
C1GIT_BIN=/path/to/gitea python3 tests/run_all.py --work /tmp/c1lab
C1GIT_BIN=/path/to/gitea python3 tests/run_all.py --work /tmp/c1lab --mirror https://github.com/jameeb/FlixSyncTV-
```

`--mirror` copies a GitHub repo into the test server (read only on GitHub) and
checks every branch and tag byte for byte.

## Rules kept

- GitHub repos are only read, never changed or deleted.
- VISTA branches, checkpoints and `v5a_PRODUCTION.pt` are not touched; the policy only blocks changes to them.
- No mandatory external API. CPU only.
- Deploying to a real host waits for Jamee's yes.
