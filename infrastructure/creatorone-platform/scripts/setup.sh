#!/usr/bin/env bash
# One-time setup: make the secret files (never committed) and the data folders.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env
mkdir -p secrets data/backups data/assets data/caddy docs
rnd() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
for s in postgres_password:32 qdrant_api_key:32 gitea_admin_password:24 webui_secret:32 riscv_lab_token:32 remote_gate_token:32 ws_manager_token:32 fc_manager_token:32; do
  n="${s%%:*}"; l="${s##*:}"
  [ -s "secrets/$n" ] || { rnd "$l" > "secrets/$n"; }
done
# filled in by bootstrap.sh once Gitea is up
[ -f secrets/gitea_admin_token ] || : > secrets/gitea_admin_token
[ -f secrets/riscv_lab_git_token ] || : > secrets/riscv_lab_git_token
# filled in by the Windows installer when this platform runs on a Windows machine
[ -f secrets/winhost_token ] || : > secrets/winhost_token
chmod 600 secrets/*
# Git, control and the backup jobs run as user 1000 inside their containers and
# read these files through Docker secrets, which keep the owner from this folder.
# When setup runs as root (sudo), hand the files to user 1000 so they can read them.
[ "$(id -u)" = 0 ] && chown 1000:1000 secrets/* || true
chmod 777 data/backups data/assets   # the services run as user 1000 inside their containers
echo "Setup done. Next: docker compose up -d --build && bash scripts/bootstrap.sh"
