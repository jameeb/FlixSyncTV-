#!/usr/bin/env bash
# One-time setup: make the secret files (never committed) and the data folders.
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || cp .env.example .env
mkdir -p secrets data/backups data/assets data/caddy docs
rnd() { python3 -c "import secrets;print(secrets.token_urlsafe($1))"; }
for s in postgres_password:32 qdrant_api_key:32 gitea_admin_password:24 webui_secret:32; do
  n="${s%%:*}"; l="${s##*:}"
  [ -s "secrets/$n" ] || { rnd "$l" > "secrets/$n"; }
done
# filled in by bootstrap.sh once Gitea is up
[ -f secrets/gitea_admin_token ] || : > secrets/gitea_admin_token
chmod 600 secrets/*
chmod 777 data/backups data/assets   # the services run as user 1000 inside their containers
echo "Setup done. Next: docker compose up -d --build && bash scripts/bootstrap.sh"
