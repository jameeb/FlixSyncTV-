#!/usr/bin/env bash
# Smoke test for a running FlixSyncTV API: register/login creator, upload a generated clip, HLS convert, play.
set -u; B=${1:-http://127.0.0.1:18001}; HOSTH=${2:-}; curl(){ if [ -n "$HOSTH" ]; then command curl -H "Host: $HOSTH" "$@"; else command curl "$@"; fi; }; PASS=0; FAIL=0
ok(){ echo "PASS $1"; PASS=$((PASS+1)); }; bad(){ echo "FAIL $1: $2"; FAIL=$((FAIL+1)); }
E="smoke$(date +%s)@flixsynctv.com"; P="Smoke-$(openssl rand -hex 6)"
r=$(curl -s -w '\n%{http_code}' -H 'content-type: application/json' -d "{\"email\":\"$E\",\"password\":\"$P\",\"role\":\"creator\"}" $B/api/auth/register); c=${r##*$'\n'}; [ "$c" = 200 ] || [ "$c" = 201 ] && ok "register creator ($c)" || bad register "$c ${r%$'\n'*}"
r=$(curl -s -w '\n%{http_code}' -H 'content-type: application/json' -d "{\"email\":\"$E\",\"password\":\"$P\"}" $B/api/auth/login); c=${r##*$'\n'}; body=${r%$'\n'*}
T=$(echo "$body" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('access_token') or d.get('token') or '')" 2>/dev/null); [ -n "$T" ] && ok "login, JWT issued" || bad login "$c $body"
c=$(curl -s -o /dev/null -w '%{http_code}' -H "Authorization: Bearer $T" $B/api/auth/me); [ "$c" = 200 ] && ok "auth/me with JWT" || bad "auth/me" $c
c=$(curl -s -o /tmp/plans.json -w '%{http_code}' $B/api/subscription-plans/); [ "$c" = 200 ] && ok "subscription plans list" || bad plans "$c $(head -c 200 /tmp/plans.json)"
ffmpeg -loglevel error -y -f lavfi -i testsrc2=size=1280x720:rate=24 -f lavfi -i sine=frequency=440 -t 8 -pix_fmt yuv420p -c:v libx264 -c:a aac /tmp/smoke.mp4
r=$(curl -s -w '\n%{http_code}' -H "Authorization: Bearer $T" -F "file=@/tmp/smoke.mp4" $B/api/vod-media/upload); c=${r##*$'\n'}; body=${r%$'\n'*}
J=$(echo "$body" | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('job_id') or d.get('id') or '')" 2>/dev/null); [ -n "$J" ] && ok "VOD upload accepted ($c)" || bad "vod upload" "$c $body"
st=""; for i in $(seq 1 90); do st=$(curl -s -H "Authorization: Bearer $T" $B/api/vod-media/jobs/$J | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('status'))" 2>/dev/null); [ "$st" = completed ] || [ "$st" = done ] || [ "$st" = ready ] || [ "$st" = failed ] && break; sleep 2; done
[ "$st" != failed ] && [ -n "$st" ] && [ "$st" != None ] && ok "HLS transcode finished (status=$st, ${i}x2s)" || bad transcode "$st"
c=$(curl -s -o /tmp/master.m3u8 -w '%{http_code}' -H "Authorization: Bearer $T" $B/api/vod-media/hls/$J/master.m3u8); grep -q EXT-X-STREAM-INF /tmp/master.m3u8 && ok "master playlist ($(grep -c EXT-X-STREAM-INF /tmp/master.m3u8) renditions)" || bad master "$c"
c=$(curl -s -o /dev/null -w '%{http_code}' $B/api/vod-media/hls/$J/master.m3u8); [ "$c" = 401 ] || [ "$c" = 403 ] && ok "playback refused without login ($c)" || bad "anon playback" $c
echo "RESULT pass=$PASS fail=$FAIL"
