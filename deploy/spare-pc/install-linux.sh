#!/usr/bin/env bash
# FlixSyncTV + CreatorOne Studios on a spare PC (Ubuntu/Debian), one site, CPU only.
# Run:  curl -fsSL https://raw.githubusercontent.com/jameeb/FlixSyncTV-/ecosystem-arch-dec21/deploy/spare-pc/install-linux.sh | sudo bash
# Safe to run again: it updates the code and restarts the site, and keeps your data and secrets.
set -euo pipefail
REPO=${REPO:-https://github.com/jameeb/FlixSyncTV-.git}
BRANCH=${BRANCH:-ecosystem-arch-dec21}
DIR=${DIR:-/opt/flixsynctv}
PORT=${PORT:-8080}
COMPOSE="deploy/flixsynctv/docker-compose.ecosystem.yml"
EXTRA=${EXTRA_COMPOSE:+-f $EXTRA_COMPOSE}   # optional extra compose file (your own overrides)
say(){ echo; echo "== $*"; }
[ "$(id -u)" = 0 ] || { echo "Run with sudo."; exit 1; }

say "1/5 Docker and git"
command -v git >/dev/null || { apt-get update -y && apt-get install -y git curl openssl; }
if ! command -v docker >/dev/null; then curl -fsSL https://get.docker.com | sh; fi
systemctl enable --now docker >/dev/null 2>&1 || true
docker compose version >/dev/null

say "2/5 Code from GitHub ($BRANCH)"
if [ -d "$DIR/.git" ]; then git -C "$DIR" fetch -q origin "$BRANCH" && git -C "$DIR" checkout -q -B "$BRANCH" "origin/$BRANCH"
else git clone -q --depth 1 -b "$BRANCH" "$REPO" "$DIR"; fi
cd "$DIR"

say "3/5 Secrets (made once, kept in $DIR/.env.site)"
if [ ! -f .env.site ]; then
  umask 077
  { echo "JWT_SECRET=$(openssl rand -hex 32)"
    echo "ECOSYSTEM_PUBLISH_SECRET=$(openssl rand -hex 32)"
    echo "STUDIO_WORKER_TOKEN=$(openssl rand -hex 24)"
    echo "SITE_ORIGIN=${SITE_ORIGIN:-*}"; } > .env.site
fi
[ -n "${CF_TUNNEL_TOKEN:-}" ] && { grep -v '^CF_TUNNEL_TOKEN=' .env.site > .env.tmp || true; echo "CF_TUNNEL_TOKEN=$CF_TUNNEL_TOKEN" >> .env.tmp; mv .env.tmp .env.site; chmod 600 .env.site; }

say "4/5 Build and start the site (first time takes a while)"
sed -i "s/\"8080:80\"/\"$PORT:80\"/" "$COMPOSE"
docker compose --env-file .env.site -p flixsynctv -f "$COMPOSE" $EXTRA up -d --build
git checkout -q -- "$COMPOSE"

# Optional: reach the site from the internet with no router change (Cloudflare Tunnel, free)
if grep -q '^CF_TUNNEL_TOKEN=' .env.site; then
  docker rm -f flixsynctv-tunnel >/dev/null 2>&1 || true
  docker run -d --name flixsynctv-tunnel --restart unless-stopped --network host \
    cloudflare/cloudflared:latest tunnel --no-autoupdate run --token "$(grep '^CF_TUNNEL_TOKEN=' .env.site | cut -d= -f2-)" >/dev/null
fi

say "5/5 Check"
ok=""
for i in $(seq 1 90); do
  c=$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:$PORT/api/subscription-plans/" || true)
  [ "$c" = 200 ] && ok=1 && break; sleep 4
done
IP=$(hostname -I 2>/dev/null | awk '{print $1}')
if [ -n "$ok" ]; then echo "FlixSyncTV is running: http://$IP:$PORT  (this PC: http://localhost:$PORT)"
else echo "Site did not answer yet. Logs: docker compose -p flixsynctv logs --tail 50"; exit 1; fi
