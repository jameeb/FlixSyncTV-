#!/usr/bin/env bash
# CreatorOne platform: install on a permanent server (Ubuntu 24.04 or 22.04, run as root).
# Reproducible: the same versions every time (pinned in .env.example and the Dockerfiles).
# Safe to run again: it keeps the secrets, data and owner account that are already there.
#
#   sudo bash deploy/install.sh
#
# Settings (all optional, as environment variables):
#   C1_DOMAIN=c1.lan            names: git.<domain>, control.<domain>, <name>.ws.<domain>
#   C1_TLS=internal             or an email address when a real public domain points here
#   C1_HOME=/opt/creatorone     where the platform files live
#   C1_DOCKER_ROOT=             a folder on a big disk for all service data (Docker's data root)
#   C1_BACKUP_DIR=/srv/creatorone-backups   put this on a second disk
#   C1_REMOTE_BIND=127.0.0.1    the LAN or VPN address remote access listens on
#   C1_AI_TIER=                 small|medium|large|x-large to choose the model size yourself
#   C1_SKIP_MODELS=0            1 = don't download models now
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root: sudo bash deploy/install.sh"; exit 1; }
SRC="$(cd "$(dirname "$0")/.." && pwd)"
C1_HOME="${C1_HOME:-/opt/creatorone}"
C1_BACKUP_DIR="${C1_BACKUP_DIR:-/srv/creatorone-backups}"
log() { printf '\n== %s\n' "$*"; }

log "1/8 Packages (Ubuntu's own Docker; no outside package sources)"
. /etc/os-release
case "$ID:$VERSION_ID" in ubuntu:24.04|ubuntu:22.04) ;; *) echo "Tested on Ubuntu 24.04 and 22.04; this is $PRETTY_NAME. Continuing.";; esac
export DEBIAN_FRONTEND=noninteractive
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  apt-get update -qq
  apt-get install -y -qq docker.io docker-compose-v2 docker-buildx git python3 curl rsync sqlite3 >/dev/null
fi
command -v rsync >/dev/null || { apt-get update -qq; apt-get install -y -qq rsync >/dev/null; }

log "2/8 Docker settings: data folder, log limits, start at boot"
mkdir -p /etc/docker
python3 - "$C1_DOCKER_ROOT" <<'PY'
import json, os, sys
p = "/etc/docker/daemon.json"
d = json.load(open(p)) if os.path.exists(p) and os.path.getsize(p) else {}
d.setdefault("log-driver", "json-file"); d.setdefault("log-opts", {"max-size": "10m", "max-file": "3"})
d["live-restore"] = False          # containers restart cleanly with the daemon
if sys.argv[1]:
    d["data-root"] = sys.argv[1]
new = json.dumps(d, indent=1)
if not os.path.exists(p) or open(p).read() != new:
    open(p, "w").write(new); open("/tmp/c1-docker-changed", "w").write("1")
PY
[ -n "${C1_DOCKER_ROOT:-}" ] && mkdir -p "$C1_DOCKER_ROOT"
systemctl enable docker >/dev/null 2>&1 || true
if [ -f /tmp/c1-docker-changed ]; then rm -f /tmp/c1-docker-changed; systemctl restart docker; fi
for i in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 2; done

log "3/8 Platform files into $C1_HOME"
mkdir -p "$C1_HOME"
if [ "$SRC" != "$C1_HOME" ]; then
  rsync -a --delete --exclude secrets/ --exclude data/ --exclude .env --exclude results/ "$SRC"/ "$C1_HOME"/
fi
cd "$C1_HOME"
mkdir -p "$C1_BACKUP_DIR"

log "4/8 Secrets and settings"
bash scripts/setup.sh >/dev/null
setenv() { grep -q "^$1=" .env && sed -i "s|^$1=.*|$1=$2|" .env || echo "$1=$2" >> .env; }
[ -n "${C1_DOMAIN:-}" ] && setenv C1_DOMAIN "$C1_DOMAIN"
[ -n "${C1_TLS:-}" ] && setenv C1_TLS "$C1_TLS"
[ -n "${C1_REMOTE_BIND:-}" ] && setenv C1_REMOTE_BIND "$C1_REMOTE_BIND" && setenv C1_REMOTE_PUBLIC_HOST "$C1_REMOTE_BIND"
setenv C1_BACKUP_DIR "$C1_BACKUP_DIR"
chown 1000:1000 "$C1_BACKUP_DIR"; chmod 770 "$C1_BACKUP_DIR"

log "5/8 Sizing for this machine"
C1_DOCKER_ROOT="${C1_DOCKER_ROOT:-/var/lib/docker}" python3 deploy/size.py --write .env ${C1_AI_TIER:+--ai "$C1_AI_TIER"} | tee deploy/sizing-report.txt

log "6/8 Build and start (this takes a while the first time)"
docker compose build -q
docker compose up -d --remove-orphans
bash scripts/bootstrap.sh

log "7/8 AI models for this machine's size"
if [ "${C1_SKIP_MODELS:-0}" != 1 ]; then
  for m in $(grep '^C1_MODELS=' .env | cut -d= -f2 | tr ',' ' '); do docker compose exec -T ollama ollama pull "$m" >/dev/null && echo "  $m ready"; done
fi

log "8/8 Start at boot, watchdog and backup check"
sed "s|@C1_HOME@|$C1_HOME|g" deploy/systemd/creatorone.service > /etc/systemd/system/creatorone.service
sed "s|@C1_HOME@|$C1_HOME|g" deploy/systemd/creatorone-watchdog.service > /etc/systemd/system/creatorone-watchdog.service
cp deploy/systemd/creatorone-watchdog.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable creatorone.service creatorone-watchdog.timer >/dev/null 2>&1
systemctl start creatorone-watchdog.timer
systemctl start creatorone.service

echo
echo "CreatorOne is running. Dashboard: https://control.$(grep '^C1_DOMAIN=' .env | cut -d= -f2)"
echo "Owner account: $(grep '^C1_ADMIN=' .env | cut -d= -f2); password in $C1_HOME/secrets/gitea_admin_password"
echo "Sizing for this machine: $C1_HOME/deploy/sizing-report.txt"
