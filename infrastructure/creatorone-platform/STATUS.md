# CreatorOne platform: where it stands (for any Claude session picking this up)

Branch: `claude/project-thread-a1l7y3` of jameeb/FlixSyncTV- (main untouched, no PR). Code: `infrastructure/creatorone-platform/`
(the whole platform) and `infrastructure/creatorone-git/` (Git-only server kit). Longer log: `/mnt/project-files/creatorone-platform/HANDOFF_STATUS.md`
in the Claude project; results tables in `results/` and the GitHub Actions runs named below.

## Rules from Jamee that stay in force
- Build, test, report results only. CPU only. No paid services, no cloud hosts, nothing to buy, no licence talk.
- No deploy, no merge, no moving repos off GitHub, no change to VISTA checkpoints or the protected v5a model without his yes.
- Code goes only on this branch. Secrets and private media never go in Git.
- It is web-based: everything is used in the browser (dashboard `https://control.<domain>`, Git `https://git.<domain>`, workstation screens).

## What passes (GitHub runs, measured)
| Part | Test | Last result |
| --- | --- | --- |
| Whole platform with a Windows 11 workstation and all code moved in | `creatorone-full` (tests/full_ci.py) | 14/14, run 52785810154 |
| Linux install kit | `creatorone-deploy` (tests/deploy_ci.py) | green, run 52782260599 |
| Platform services | `creatorone-platform` (tests/platform_ci.py) | green |
| Windows host agent, Server 2022 and 2025 | `creatorone-windows`, job `windows` (tests/windows_ci.ps1) | 16/16 and 13/13 |
| Windows workstations (dockur/windows + RustDesk) | `creatorone-workstations` | 9/9 |
| microVMs (Firecracker) | `creatorone-microvms` | 11/11 |
| Git-only server install, own Caddy and behind Coolify-style Traefik | `creatorone-git-host` (creatorone-git/tests/host_ci.py) | 9/9 both ways |

## Not passing yet / next steps
1. **Whole install with the Windows installer, used in the browser**: `creatorone-windows`, job `install`
   (tests/windows_install_ci.ps1, checks WI1-WI8). Runs 1-4 failed and each found a real installer bug, all fixed:
   Windows line endings in Linux scripts (.gitattributes + converted on copy), `C1_DOCKER_ROOT` unset under `set -u`,
   install.sh ending with exit 1 when the code move is skipped, too short a wait for Git in bootstrap.sh.
   Next: read the latest `install` job log (lines starting `  | ` and `Platform install failed. Last steps:`), fix, push, rerun.
2. The Drive kit `creatorone-platform-2026-12-30-21e0513.zip` predates those fixes: rebuild it with
   `git archive --format=zip --prefix=creatorone-platform/ HEAD:infrastructure/creatorone-platform` once job `install` passes,
   and replace it in the Drive folder "CreatorOne Platform builds".
3. Git server on flixsynctv.com: kit and steps are in Drive ("For Dulet: install CreatorOne Git on the FlixSyncTV server").
   DNS `git.flixsynctv.com` already points at the same address as flixsynctv.com. Not installed there yet; no Claude session here has access to that server.

## How to pick it up
- `gh api repos/jameeb/FlixSyncTV-/actions/workflows/<file>.yml/runs?per_page=3` for the latest runs; `gh workflow run <file>.yml --ref claude/project-thread-a1l7y3` to rerun.
- Job logs: `gh api repos/jameeb/FlixSyncTV-/actions/jobs/<id>/logs` (artifact downloads are blocked from Claude's sandbox; the tests print what matters into the log).
- Keep this file current when something changes.
