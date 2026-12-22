#!/usr/bin/env bash
# Starts CreatorOne Studios (port 8101) and FlixSyncTV (port 8102) as two separate processes with two separate
# databases, then runs the end-to-end test. Needs MongoDB on MONGO_URL and ffmpeg.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$(cd "$HERE/../.." && pwd)"
WORK="${E2E_WORK:-/tmp/flixsync_e2e}"
rm -rf "$WORK"; mkdir -p "$WORK"
export MONGO_URL="${MONGO_URL:-mongodb://localhost:27017}" CORS_ORIGINS='*'
export ECOSYSTEM_PUBLISH_SECRET="${ECOSYSTEM_PUBLISH_SECRET:-e2e-shared-secret-0123456789}"
STUDIO_DB=creatorone_studios_e2e VIEWER_DB=flixsynctv_e2e
python3 - <<PY
from pymongo import MongoClient
c = MongoClient("$MONGO_URL"); c.drop_database("$STUDIO_DB"); c.drop_database("$VIEWER_DB")
PY
cd "$BACKEND"
FLIXSYNC_PRODUCT=studios DB_NAME=$STUDIO_DB JWT_SECRET_KEY=studio-jwt-e2e STUDIO_MEDIA_ROOT="$WORK/studio_media" \
  STUDIO_PUBLIC_URL=http://127.0.0.1:8101 FLIXSYNC_INGEST_URL=http://127.0.0.1:8102 STUDIO_WORKER_TOKEN=e2e-worker \
  VOD_MEDIA_ROOT="$WORK/studio_vod" python3 -m uvicorn server:app --port 8101 --workers 1 > "$WORK/studios.log" 2>&1 &
S=$!
FLIXSYNC_PRODUCT=viewer DB_NAME=$VIEWER_DB JWT_SECRET_KEY=viewer-jwt-e2e DISTRIBUTION_MEDIA_ROOT="$WORK/viewer_media" \
  VOD_MEDIA_ROOT="$WORK/viewer_vod" python3 -m uvicorn server:app --port 8102 --workers 1 > "$WORK/viewer.log" 2>&1 &
V=$!
trap 'kill $S $V 2>/dev/null || true' EXIT
for i in $(seq 1 90); do
  curl -sf http://127.0.0.1:8101/api/product >/dev/null 2>&1 && curl -sf http://127.0.0.1:8102/api/product >/dev/null 2>&1 && break
  sleep 1
done
E2E_WORK="$WORK" MONGO_URL="$MONGO_URL" STUDIO_DB=$STUDIO_DB VIEWER_DB=$VIEWER_DB python3 -I "$HERE/test_e2e.py"
