#!/usr/bin/env bash
# CreatorOne Git: install on an Ubuntu 24.04 (or 22.04) server, as root. One run does it all.
#
#   sudo DOMAIN=git.flixsynctv.com bash deploy/install-host.sh
#
# Settings (environment):
#   DOMAIN       required: the name Git answers on, e.g. git.flixsynctv.com (its DNS A record must point here)
#   PROXY        auto (default) | caddy | existing
#                  auto: if something already listens on 80 or 443 (the site's Coolify/Traefik proxy), use it;
#                        otherwise install our own Caddy on 80 and 443
#                  existing: never touch 80/443; Gitea listens on the Docker bridge address only, and a route for
#                        DOMAIN is written for Coolify's Traefik (or printed for any other proxy)
#   SSH_PORT     2222 (default): Git over SSH
#   OWNER        jamee (default): the Owner account; two-factor sign-in is required at its first sign-in
#   OWNER_EMAIL  the Owner's email (default jamee@DOMAIN, changeable later in the Owner's settings)
#   TLS_INTERNAL 1 = Caddy uses its own certificate (tests only; normally Caddy gets a real one)
#
# What it does: a "git" service account and /srv/c1git/{gitea,assets,backups}; Gitea 28.5.0 for this CPU with
# its checksum checked; the hardened config (two-factor sign-in enforced, no open sign-up); systemd units for
# the server, the nightly backup and the hourly audit seal; the Owner account; the CreatorOne org, teams, repos
# and branch rules; the push policy hook; the claude-bot account and its token; the private repo
# creatorone/handoff for Claude's handoff notes. Safe to run again: what exists is kept.
#
# It does not copy code from GitHub, slim repos, store VISTA checkpoints or change the site's deploys.
# Secrets it makes go only to root-only files in /root/creatorone-git/ and are never printed except the
# Owner's first password, shown once at the end.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root: sudo DOMAIN=... bash deploy/install-host.sh"; exit 1; }
: "${DOMAIN:?set DOMAIN, for example git.flixsynctv.com}"
VERSION="${GITEA_VERSION:-28.5.0}"
PROXY="${PROXY:-auto}"
SSH_PORT="${SSH_PORT:-2222}"
OWNER="${OWNER:-jamee}"
OWNER_EMAIL="${OWNER_EMAIL:-$OWNER@$DOMAIN}"
HERE="$(cd "$(dirname "$0")/.." && pwd)"
SEC=/root/creatorone-git
WORK=/srv/c1git/gitea
G() { sudo -u git -H env GITEA_WORK_DIR=$WORK /usr/local/bin/gitea --config $WORK/custom/conf/app.ini --work-path $WORK "$@"; }
listening() { ss -Htln "sport = :$1" | grep -q .; }
log() { printf '\n== %s\n' "$*"; }

case "$(uname -m)" in
  x86_64) ARCH=amd64 ;;
  aarch64) ARCH=arm64 ;;
  *) echo "unsupported CPU $(uname -m)"; exit 1 ;;
esac

log "1/8 Ports"
FIRST_RUN=1; [ -f $WORK/custom/conf/app.ini ] && FIRST_RUN=0
if [ "$PROXY" = auto ] && [ -s /root/creatorone-git/front-door ]; then PROXY=$(cat /root/creatorone-git/front-door)   # same as the first run
elif [ "$PROXY" = auto ]; then
  if listening 80 || listening 443; then PROXY=existing; else PROXY=caddy; fi
fi
echo "  front door: $PROXY"
if [ $FIRST_RUN = 1 ]; then
  listening 3000 && { echo "  port 3000 is already in use; stop that service or free the port first"; exit 1; }
  listening "$SSH_PORT" && { echo "  port $SSH_PORT is already in use; run again with SSH_PORT=<a free port>"; exit 1; }
fi
HTTP_ADDR=127.0.0.1
if [ $FIRST_RUN = 0 ]; then
  HTTP_ADDR=$(awk -F' = ' '/^HTTP_ADDR/{print $2; exit}' $WORK/custom/conf/app.ini)
elif [ "$PROXY" = existing ]; then
  # a proxy in a container reaches the host through the Docker bridge (host.docker.internal); nothing else can
  BR=$(ip -4 -o addr show docker0 2>/dev/null | awk '{print $4}' | cut -d/ -f1)
  [ -n "$BR" ] && HTTP_ADDR=$BR
fi
echo "  Gitea web side on $HTTP_ADDR:3000 (not reachable from the internet); Git over SSH on port $SSH_PORT"

log "2/8 Packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -q >/dev/null
apt-get install -y -q git git-lfs python3 curl iproute2 sudo >/dev/null
[ "$PROXY" = caddy ] && apt-get install -y -q caddy >/dev/null

log "3/8 Service account, folders and Gitea $VERSION"
id git >/dev/null 2>&1 || adduser --system --group --home /home/git --shell /bin/bash git >/dev/null
install -d -o git -g git -m 750 /srv/c1git /srv/c1git/gitea /srv/c1git/assets /srv/c1git/backups
install -d -o root -g git -m 750 /opt/c1git
cp -r "$HERE/c1git" "$HERE/config" "$HERE/hooks" /opt/c1git/
chown -R root:git /opt/c1git && chmod -R g+rX /opt/c1git
install -d -m 700 $SEC
echo "$PROXY" > $SEC/front-door
if [ "$(/usr/local/bin/gitea --version 2>/dev/null | awk '{print $3}')" != "$VERSION" ]; then
  URL="https://dl.gitea.com/gitea/$VERSION/gitea-$VERSION-linux-$ARCH"
  curl -fsSL -o /tmp/gitea "$URL"
  curl -fsSL -o /tmp/gitea.sha256 "$URL.sha256"
  echo "$(awk '{print $1}' /tmp/gitea.sha256)  /tmp/gitea" | sha256sum -c - >/dev/null
  install -m 755 /tmp/gitea /usr/local/bin/gitea
  echo "  Gitea $VERSION downloaded, checksum matches"
fi

log "4/8 Configuration"
if [ $FIRST_RUN = 1 ]; then
  sudo -u git -H bash -c "cd /opt/c1git && python3 -m c1git init --work $WORK --binary /usr/local/bin/gitea --domain '$DOMAIN' \
    --http-port 3000 --ssh-port $SSH_PORT --http-addr $HTTP_ADDR --ssh-listen 0.0.0.0 --two-factor later" >/dev/null
  echo "  written; two-factor sign-in is switched on at the end of this run"
else
  echo "  kept as it is"
fi

log "5/8 Services: Git, nightly backup, hourly audit seal"
install -m 644 "$HERE/deploy/systemd/"*.service "$HERE/deploy/systemd/"*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now creatorone-git.service c1git-backup.timer c1git-seal.timer >/dev/null 2>&1
for i in $(seq 1 60); do curl -fsS "http://$HTTP_ADDR:3000/api/healthz" >/dev/null 2>&1 && break; sleep 2; done
curl -fsS "http://$HTTP_ADDR:3000/api/healthz" >/dev/null || { echo "  Git did not start; see: journalctl -u creatorone-git"; exit 1; }
echo "  Git is up"

log "6/8 Front door for https://$DOMAIN"
if [ "$PROXY" = caddy ]; then
  { sed "s/{{DOMAIN}}/$DOMAIN/" "$HERE/deploy/Caddyfile"; } > /etc/caddy/Caddyfile
  [ "${TLS_INTERNAL:-0}" = 1 ] && sed -i "s|^$DOMAIN {|$DOMAIN {\n\ttls internal|" /etc/caddy/Caddyfile
  systemctl enable caddy >/dev/null 2>&1; systemctl restart caddy
  echo "  our own Caddy on 80 and 443 (it gets and renews the certificate once DNS points here)"
else
  ROUTE=$(cat <<YAML
# CreatorOne Git, written by infrastructure/creatorone-git/deploy/install-host.sh
http:
  routers:
    creatorone-git:
      rule: "Host(\`$DOMAIN\`)"
      entryPoints: [https]
      service: creatorone-git
      tls:
        certResolver: letsencrypt
    creatorone-git-http:
      rule: "Host(\`$DOMAIN\`)"
      entryPoints: [http]
      middlewares: [creatorone-git-https]
      service: creatorone-git
  middlewares:
    creatorone-git-https:
      redirectScheme: { scheme: https }
  services:
    creatorone-git:
      loadBalancer:
        servers:
          - url: "http://host.docker.internal:3000"
YAML
)
  DYN="${TRAEFIK_DYNAMIC_DIR:-/data/coolify/proxy/dynamic}"
  if [ -d "$DYN" ]; then
    printf '%s\n' "$ROUTE" > "$DYN/creatorone-git.yaml"
    echo "  route for $DOMAIN added to the existing Traefik proxy ($DYN/creatorone-git.yaml); 80 and 443 untouched"
  else
    printf '%s\n' "$ROUTE" > $SEC/traefik-route.yaml
    echo "  80 and 443 belong to another proxy and no Traefik folder was found: point $DOMAIN at http://$HTTP_ADDR:3000 in it"
    echo "  (a ready Traefik route is in $SEC/traefik-route.yaml)"
  fi
fi

log "7/8 Accounts, org, repos, rules"
NEW_PW=""
if ! G admin user list 2>/dev/null | awk '{print $2}' | grep -qx "$OWNER"; then
  NEW_PW="$(head -c 24 /dev/urandom | base64 | tr -d '/+=' | cut -c1-20)"
  G admin user create --admin --username "$OWNER" --email "$OWNER_EMAIL" --password "$NEW_PW" --must-change-password=false >/dev/null
fi
G admin user list | awk '{print $2}' | grep -qx claude-bot || G admin user create --username claude-bot --email "claude-bot@$DOMAIN" --user-type bot >/dev/null
PENDING=0
if [ ! -f $SEC/.setup-done ]; then
  # set-up runs as the Owner, before two-factor sign-in is on (Gitea gives a person without it no repo access)
  # and with any pending first-password change lifted for the run (Gitea refuses calls while it is pending)
  PENDING=$(python3 -c "import sqlite3,sys; r=sqlite3.connect('file:$WORK/data/gitea.db?mode=ro',uri=True).execute('select must_change_password from user where lower_name=?',(sys.argv[1].lower(),)).fetchone(); print(r[0] if r else 0)" "$OWNER")
  [ "$PENDING" = 1 ] && G admin user must-change-password --unset "$OWNER" >/dev/null
  if [ ! -s $SEC/owner-setup-token ]; then
    G admin user generate-access-token --username "$OWNER" --token-name "c1-setup-$(date +%s)" --scopes all --raw | tail -1 | tr -d '\r\n' > $SEC/owner-setup-token
    chmod 600 $SEC/owner-setup-token
  fi
  OT="$(cat $SEC/owner-setup-token)"
  ( cd /opt/c1git && C1TOK="$OT" sudo -u git -H --preserve-env=C1TOK python3 -c "import os,sys; from c1git.__main__ import main; sys.exit(main(['bootstrap','--url','http://$HTTP_ADDR:3000','--token',os.environ['C1TOK']]))" ) >/dev/null
  # the token goes to curl from a root-only file, never on a command line
  printf 'Authorization: token %s\n' "$OT" > $SEC/.auth-header; chmod 600 $SEC/.auth-header
  api() { curl -sS -o /dev/null -w '%{http_code}' -X "$1" -H @$SEC/.auth-header -H 'Content-Type: application/json' "http://$HTTP_ADDR:3000/api/v1$2" ${3:+--data "$3"} || true; }
  BOTS=$(curl -fsS -H @$SEC/.auth-header "http://$HTTP_ADDR:3000/api/v1/orgs/creatorone/teams" | python3 -c "import json,sys; print(next(t['id'] for t in json.load(sys.stdin) if t['name']=='bots'))")
  api PUT "/teams/$BOTS/members/claude-bot" >/dev/null
  if [ "$(api GET /repos/creatorone/handoff)" != 200 ]; then
    api POST /orgs/creatorone/repos '{"name":"handoff","private":true,"auto_init":true,"default_branch":"main","description":"Claude handoff notes (HANDOFF_STATUS.md)"}' >/dev/null
  fi
  [ "$(api GET /repos/creatorone/handoff)" = 200 ] && touch $SEC/.setup-done
  rm -f $SEC/.auth-header
fi
if [ ! -s $SEC/claude-bot-token ]; then
  # branches and pull requests only: no admin, no settings (the bots team cannot merge into main or release/*)
  G admin user generate-access-token --username claude-bot --token-name "claude-sessions" \
    --scopes write:repository,write:issue,read:organization,read:user --raw | tail -1 | tr -d '\r\n' > $SEC/claude-bot-token
  chmod 600 $SEC/claude-bot-token
fi
( cd /opt/c1git && sudo -u git -H python3 -m c1git hooks --work $WORK ) >/dev/null
[ -f $SEC/.setup-done ] || { echo "  set-up did not finish; run the install again"; exit 1; }
echo "  Owner $OWNER (two-factor sign-in at first sign-in), claude-bot (branches and pull requests only), private repo creatorone/handoff"

if [ -n "$NEW_PW" ] || [ "$PENDING" = 1 ]; then G admin user must-change-password "$OWNER" >/dev/null; fi
# two-factor sign-in on for every person (Gitea exempts bot accounts like claude-bot, which use tokens only)
if ! grep -q "^TWO_FACTOR_AUTH = enforced" $WORK/custom/conf/app.ini; then
  sed -i "0,/^\[security\]/s//[security]\nTWO_FACTOR_AUTH = enforced/" $WORK/custom/conf/app.ini
  systemctl restart creatorone-git
  for i in $(seq 1 60); do curl -fsS "http://$HTTP_ADDR:3000/api/healthz" >/dev/null 2>&1 && break; sleep 2; done
fi

log "8/8 Check"
curl -fsS "http://$HTTP_ADDR:3000/api/healthz" >/dev/null && echo "  Git healthy"
systemctl is-enabled -q c1git-backup.timer && systemctl is-enabled -q c1git-seal.timer && echo "  nightly backup and hourly audit seal on"
echo
echo "CreatorOne Git is installed: https://$DOMAIN  (Git over SSH: port $SSH_PORT)"
if [ -n "$NEW_PW" ]; then
  echo "Owner sign-in: $OWNER / $NEW_PW   (shown once; change it and set up two-factor sign-in at the first sign-in)"
fi
echo "claude-bot token: in $SEC/claude-bot-token (root only). Put it in the Claude sessions' environment settings as C1GIT_TOKEN; never in chat or in a repo."
