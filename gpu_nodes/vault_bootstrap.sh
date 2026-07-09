#!/usr/bin/env bash
# CreatorOne — Asset Vault bootstrap (Nextcloud All-in-One)
# Run ON any server with Docker installed (2GB+ RAM). Usage: bash vault_bootstrap.sh
set -euo pipefail

command -v docker >/dev/null || {
  echo "==> Installing Docker"
  curl -fsSL https://get.docker.com | sh
}

echo "==> Starting Nextcloud All-in-One"
docker start nextcloud-aio-mastercontainer 2>/dev/null || docker run -d \
  --name nextcloud-aio-mastercontainer \
  --restart always \
  -p 80:80 -p 8080:8080 -p 8443:8443 \
  -v nextcloud_aio_mastercontainer:/mnt/docker-aio-config \
  -v /var/run/docker.sock:/var/run/docker.sock:ro \
  ghcr.io/nextcloud-releases/all-in-one:latest

PUBLIC_IP=$(curl -sf ifconfig.me || echo "YOUR_SERVER_IP")
echo ""
echo "──────────────────────────────────────────────────────"
echo " Nextcloud AIO is starting."
echo ""
echo " 1. Open   https://$PUBLIC_IP:8080   (accept the self-signed cert)"
echo "    and follow the AIO setup (it prints your admin password)."
echo " 2. Log in to Nextcloud, then create an APP PASSWORD:"
echo "    Settings → Security → Devices & sessions → Create new app password"
echo " 3. In CreatorOne:  Studio → Nodes → Asset Vault"
echo "      URL:          https://$PUBLIC_IP  (or your domain)"
echo "      Username:     your Nextcloud user"
echo "      App password: the one from step 2"
echo "    Save — the dot turns green and archiving starts automatically."
echo "──────────────────────────────────────────────────────"
