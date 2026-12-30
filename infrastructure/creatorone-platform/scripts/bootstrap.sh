#!/usr/bin/env bash
# After the first start: create the owner account and the control token, then
# the CreatorOne org, teams, repos and branch rules. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
ok=0; for i in $(seq 1 200); do docker compose exec -T gitea curl -fsS http://127.0.0.1:3000/api/healthz >/dev/null 2>&1 && { ok=1; break; }; sleep 3; done
[ $ok = 1 ] || { echo "Git did not become ready in 10 minutes"; docker compose logs --tail 30 gitea; exit 1; }
G="docker compose exec -T gitea /usr/local/bin/gitea --config /data/gitea/conf/app.ini --work-path /data/gitea"
$G admin user list | awk '{print $2}' | grep -qx "$C1_ADMIN" || \
  $G admin user create --admin --username "$C1_ADMIN" --email "$C1_ADMIN_EMAIL" --password "$(cat secrets/gitea_admin_password)" --must-change-password=false
if [ ! -s secrets/gitea_admin_token ]; then
  # write in place so the running control service sees it
  $G admin user generate-access-token --username "$C1_ADMIN" --token-name "c1-control" --scopes all --raw | tail -1 | tr -d '\r\n' > secrets/gitea_admin_token
fi
$G admin user list | awk '{print $2}' | grep -qx claude-bot || $G admin user create --username claude-bot --email claude-bot@c1.lan --user-type bot
# Claude's own account: branches and pull requests on every repo; main and release branches only through a merge by an owner
if [ ! -s secrets/claude_bot_token ]; then
  $G admin user generate-access-token --username claude-bot --token-name "claude" --scopes write:repository,write:issue,read:user,read:organization --raw | tail -1 | tr -d '\r\n' > secrets/claude_bot_token
  chmod 600 secrets/claude_bot_token
fi
# read-only account the RISC-V lab uses to clone code (only the RISC-V repos, see bootstrap.py)
$G admin user list | awk '{print $2}' | grep -qx riscv-lab || $G admin user create --username riscv-lab --email riscv-lab@c1.lan --user-type bot
if [ ! -s secrets/riscv_lab_git_token ]; then
  $G admin user generate-access-token --username riscv-lab --token-name "riscv-lab-read" --scopes read:repository --raw | tail -1 | tr -d '\r\n' > secrets/riscv_lab_git_token
fi
docker compose exec -T control python -m c1control.bootstrap
echo "Bootstrap done. Owner: $C1_ADMIN (password in secrets/gitea_admin_password)."
