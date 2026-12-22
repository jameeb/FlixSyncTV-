#!/usr/bin/env bash
# Starts FlixSyncTV + CreatorOne Studios as ONE site (one API process, FLIXSYNC_PRODUCT=all, one database, one
# address) and runs the same end-to-end test. Studios still hands finished titles to FlixSyncTV through the signed
# publish step; FlixSyncTV still keeps its own copy of the media. Needs MongoDB on MONGO_URL and ffmpeg.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$(cd "$HERE/../.." && pwd)"
WORK="${E2E_WORK:-/tmp/flixsync_one_site}"
rm -rf "$WORK"; mkdir -p "$WORK"
export MONGO_URL="${MONGO_URL:-mongodb://localhost:27017}" CORS_ORIGINS='*'
export ECOSYSTEM_PUBLISH_SECRET="${ECOSYSTEM_PUBLISH_SECRET:-e2e-shared-secret-0123456789}"
DB=flixsync_site_e2e
PORT="${E2E_PORT:-8103}"
python3 - <<PY
from pymongo import MongoClient
MongoClient("$MONGO_URL").drop_database("$DB")
PY
cd "$BACKEND"
FLIXSYNC_PRODUCT=all DB_NAME=$DB JWT_SECRET_KEY=site-jwt-e2e \
  STUDIO_MEDIA_ROOT="$WORK/studio_media" DISTRIBUTION_MEDIA_ROOT="$WORK/flixsync_media" VOD_MEDIA_ROOT="$WORK/vod" \
  STUDIO_PUBLIC_URL=http://127.0.0.1:$PORT FLIXSYNC_INGEST_URL=http://127.0.0.1:$PORT STUDIO_WORKER_TOKEN=e2e-worker \
  python3 -m uvicorn server:app --port $PORT --workers 1 > "$WORK/site.log" 2>&1 &
P=$!
trap 'kill $P 2>/dev/null || true' EXIT
for i in $(seq 1 120); do curl -sf http://127.0.0.1:$PORT/api/product >/dev/null 2>&1 && break; sleep 1; done
E2E_MODE=one_site E2E_STUDIOS=http://127.0.0.1:$PORT E2E_VIEWER=http://127.0.0.1:$PORT E2E_WORK="$WORK" \
  MONGO_URL="$MONGO_URL" STUDIO_DB=$DB VIEWER_DB=$DB python3 -I "$HERE/test_e2e.py"
