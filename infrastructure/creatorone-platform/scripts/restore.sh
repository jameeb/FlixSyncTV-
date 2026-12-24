#!/usr/bin/env bash
# Restore the whole platform from data/backups/<stamp>. Replaces current data.
#   bash scripts/restore.sh 20261224T153000Z
set -euo pipefail
cd "$(dirname "$0")/.."
STAMP="${1:?backup folder name, e.g. 20261224T153000Z}"
[ -f "data/backups/$STAMP/MANIFEST.json" ] || { echo "no such backup: $STAMP"; exit 1; }
docker compose stop
docker compose up -d postgres
for i in $(seq 1 40); do docker compose exec -T postgres pg_isready -U gitea -d gitea >/dev/null 2>&1 && break; sleep 2; done
docker compose --profile restore run --rm --no-deps restore python -m c1control.restore files "/backups/$STAMP"
docker compose up -d
docker compose exec -T gitea /usr/local/bin/gitea --config /data/gitea/conf/app.ini --work-path /data/gitea admin regenerate hooks
for i in $(seq 1 40); do docker compose exec -T control python -c "import urllib.request;urllib.request.urlopen('http://qdrant:6333/readyz',timeout=3)" >/dev/null 2>&1 && break; sleep 2; done
docker compose exec -T control python -m c1control.restore finish "/backups/$STAMP"
echo "Restore from $STAMP done."
