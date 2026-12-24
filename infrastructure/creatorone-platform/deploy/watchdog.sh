#!/usr/bin/env bash
# CreatorOne watchdog (runs every 2 minutes from systemd):
#  - starts the platform if it is down, restarts any service that is unhealthy or stopped
#  - runs a backup when the newest one is older than 26 hours (missed the nightly 03:30 run)
set -uo pipefail
cd "$(dirname "$0")/.."
NOW=$(date +%s)
docker info >/dev/null 2>&1 || exit 0
want=$(docker compose config --services 2>/dev/null | grep -vx restore)
for s in $want; do
  id=$(docker compose ps -a -q "$s" 2>/dev/null | head -1)
  if [ -z "$id" ]; then echo "watchdog: $s missing, starting it"; docker compose up -d "$s" >/dev/null 2>&1; continue; fi
  st=$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$id")
  case "$st" in
    running\ unhealthy) echo "watchdog: $s unhealthy, restarting"; docker restart "$id" >/dev/null ;;
    exited*|dead*|created*) echo "watchdog: $s $st, starting"; docker compose up -d "$s" >/dev/null 2>&1 ;;
  esac
done
BK=$(grep '^C1_BACKUP_DIR=' .env | cut -d= -f2-); BK=${BK:-./data/backups}
last=$(ls -1d "$BK"/20* 2>/dev/null | sort | tail -1)
age=$(( NOW - $( [ -n "$last" ] && stat -c %Y "$last" || echo 0 ) ))
if [ "$age" -gt $((26*3600)) ] && [ -n "$(docker compose ps -q control)" ]; then
  echo "watchdog: newest backup is $((age/3600)) h old, running one now"
  docker compose exec -T control python -c "from c1control import jobs; jobs.backup_platform()" && echo "watchdog: backup done"
fi
exit 0
