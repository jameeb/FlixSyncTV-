# CreatorOne deployment kit

Everything needed to put the CreatorOne platform (Git, local AI, RISC-V lab, remote access,
Windows workstations, one dashboard) on a permanent server, the same way every time.

## Install

On the server, as root, from a copy of this repository:

    sudo C1_DOMAIN=c1.lan C1_BACKUP_DIR=/srv/creatorone-backups bash infrastructure/creatorone-platform/deploy/install.sh

It installs Docker from Ubuntu's own packages, copies the platform to `/opt/creatorone`, makes the
secrets, sizes every service for this machine, builds and starts it, creates the owner account,
downloads the AI models that fit, and sets up start at boot, the watchdog and the backup check.
Running it again keeps all secrets, data and accounts.

| Setting | What it does |
|---|---|
| `C1_DOMAIN` | Names: `git.`, `control.` and `<name>.ws.` under it |
| `C1_TLS` | `internal` (own certificates) or an email address for a public domain |
| `C1_DOCKER_ROOT` | A folder on the big disk for all service data |
| `C1_BACKUP_DIR` | Backups; put it on a second disk |
| `C1_REMOTE_BIND` | The LAN or VPN address remote access listens on |
| `C1_AI_TIER` | `small`, `medium`, `large` or `x-large` to pick the model size yourself |

## What runs where

`deploy/size.py` reads the machine's RAM, cores, virtualization and disk and splits the RAM:
host first, then the always-on services, the RISC-V lab, the AI models, and whole Windows
workstations with what is left. Every share is a hard cap. `python3 deploy/size.py --ram-gb 32 --cpus 8 --kvm yes`
shows the plan for any other machine. The figures it uses are in `measured.json`, from measured runs.

## Start, recovery and backups

- `creatorone.service` starts the platform at boot, after Docker.
- Every service has `restart: unless-stopped`; Docker brings them back after a crash.
- `creatorone-watchdog.timer` runs every 2 minutes: it starts any service that is stopped or
  unhealthy, and runs a backup if the newest one is older than 26 hours.
- The dashboard runs a full backup every night at 03:30, re-checks it at 05:00 and re-hashes
  the protected asset store at 04:30. `scripts/restore.sh` restores everything from a backup.

## Not covered by the sandbox

The test machine is thrown away after each run. Nothing here is running permanently until the
kit is run on the permanent server.
