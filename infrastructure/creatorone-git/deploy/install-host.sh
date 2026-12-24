#!/usr/bin/env bash
# CreatorOne Git: install on a fresh Ubuntu 24.04 host (Oracle Cloud free-tier
# Ampere VM, or a spare PC). NOT RUN YET: needs Jamee's yes and a host first.
#
#   sudo DOMAIN=git.example.com bash deploy/install-host.sh
#
# What it does: makes a "git" service account and /srv/c1git/{gitea,assets,backups},
# downloads Gitea 28.5.0 for this CPU and checks its checksum, installs Caddy for
# HTTPS, writes the hardened config, installs systemd units for the server, the
# nightly backup and the hourly audit seal. It opens nothing but 80, 443 and 2222.
set -euo pipefail
: "${DOMAIN:?set DOMAIN, for example git.creatorone.example}"
VERSION="${GITEA_VERSION:-28.5.0}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"

case "$(uname -m)" in
  x86_64) ARCH=amd64 ;;
  aarch64) ARCH=arm64 ;;
  *) echo "unsupported CPU $(uname -m)"; exit 1 ;;
esac

apt-get update -q
apt-get install -y -q git git-lfs python3 caddy curl

id git >/dev/null 2>&1 || adduser --system --group --home /home/git --shell /bin/bash git
install -d -o git -g git -m 750 /srv/c1git /srv/c1git/gitea /srv/c1git/assets /srv/c1git/backups
install -d -o root -g git -m 750 /opt/c1git
cp -r "$HERE/c1git" "$HERE/config" "$HERE/hooks" /opt/c1git/
chown -R root:git /opt/c1git && chmod -R g+rX /opt/c1git

URL="https://dl.gitea.com/gitea/$VERSION/gitea-$VERSION-linux-$ARCH"
curl -fsSL -o /tmp/gitea "$URL"
curl -fsSL -o /tmp/gitea.sha256 "$URL.sha256"
echo "$(awk '{print $1}' /tmp/gitea.sha256)  /tmp/gitea" | sha256sum -c -
install -m 755 /tmp/gitea /usr/local/bin/gitea

sudo -u git -H bash -c "cd /opt/c1git && python3 -m c1git init --work /srv/c1git/gitea --binary /usr/local/bin/gitea --domain '$DOMAIN' --http-port 3000 --ssh-port 2222"

install -m 644 "$HERE/deploy/systemd/"*.service "$HERE/deploy/systemd/"*.timer /etc/systemd/system/
sed "s/{{DOMAIN}}/$DOMAIN/" "$HERE/deploy/Caddyfile" > /etc/caddy/Caddyfile
systemctl daemon-reload
systemctl enable --now creatorone-git.service c1git-backup.timer c1git-seal.timer
systemctl restart caddy
echo "Done. Next: create the owner account with"
echo "  sudo -u git gitea --config /srv/c1git/gitea/custom/conf/app.ini --work-path /srv/c1git/gitea admin user create --admin --username jamee --email YOU --random-password"
echo "then run: python3 -m c1git bootstrap --url http://127.0.0.1:3000 --token <owner token>  and  python3 -m c1git hooks --work /srv/c1git/gitea"
