#!/usr/bin/env bash
# When the platform runs inside WSL2 on Windows: point the dashboard at the Windows host agent.
# Windows' address on the WSL network can change after a restart, so this runs before each start.
cd "$(dirname "$0")/.."
grep -qi microsoft /proc/version 2>/dev/null || exit 0
[ -s secrets/winhost_token ] || exit 0
gw=$(ip route show default | awk '{print $3; exit}')
[ -n "$gw" ] || exit 0
url="http://$gw:8098"
if grep -q '^C1_WINHOST_URL=' .env; then sed -i "s|^C1_WINHOST_URL=.*|C1_WINHOST_URL=$url|" .env; else echo "C1_WINHOST_URL=$url" >> .env; fi
