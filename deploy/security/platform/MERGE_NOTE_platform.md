# Security merge note for the unified-platform thread (branch claude/project-thread-a1l7y3)

This is a NOTE, not an edit to your branch. The security configs live on branch
security-stack-dec24 under deploy/security/ (core) and deploy/security/platform/ (this).
All tested (see /mnt/project-files/security-stack-dec21/results/platform_test.txt).

## What to adopt into infrastructure/creatorone-platform/
1. **Monitors overlay** — deploy `deploy/security/platform/docker-compose.security.platform.yml`
   next to your `compose.yml`. It attaches to your existing named volumes
   (`creatorone_gitea-data`, `creatorone_caddy-logs`) read-only and the `creatorone_c1` network.
   No change to your compose needed.
   - Falco: alerts only (shell-in-container, unexpected `/run/secrets` read, egress from ollama/qdrant).
   - Fail2Ban: owns host nftables bans for Gitea web login + git-ssh on 2222.
   - CrowdSec: reads Caddy access log; remediation via a **Caddy bouncer** at the proxy only.
   - Wazuh: single SIEM; receives Gitea audit, Caddy, Falco and CrowdSec. No active firewall response.
2. **Secrets from OpenBao (authoritative).** Your compose already uses docker secret *files*
   (`postgres_password`, `qdrant_api_key`, `gitea_admin_token`, `riscv_lab_token`, `riscv_lab_git_token`).
   Generate those files from OpenBao at boot (OpenBao agent template -> tmpfs), instead of static files.
   Infisical only for dev/app env. age/SOPS for the bootstrap secret that unseals OpenBao.
3. **Restic.** Keep your `scripts/restore.sh`; point a scheduled `deploy/security/restic/backup.sh`
   at your `pg_dump` + `gitea-data` + `qdrant-data` + `control-state` + Caddy CA, to SEPARATE storage.
   Tested: Gitea-style data backup + byte-for-byte restore passes.
4. **MCP protection.** Put the local decoy-tripwire proxy (`deploy/security/decoy-tripwire-local/`)
   in front of any MCP server the control dashboard / local AI exposes. Its CRITICAL alerts already
   parse into Wazuh (rule 100210, tested). decoy-scan runs as the CI gate over MCP configs.
5. **Protect the monitors themselves:** Wazuh/OpenBao/Infisical internal-only (behind Caddy on the
   private net, never the two public ports); configs root-owned; audit on; monitor configs SOPS-encrypted.

## Dedup guarantee
One firewall writer per surface: Fail2Ban = host nftables (SSH 2222 + Gitea web). CrowdSec = Caddy
bouncer (L7) only. Falco + Wazuh never ban. One alert stream into Wazuh. No rule clashes.
