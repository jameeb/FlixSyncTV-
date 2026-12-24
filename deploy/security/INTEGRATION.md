# CreatorOne / FlixSyncTV security stack — integration & responsibilities

Scope: CreatorOne AI Studios, CreatorHub, CreatorOne Cinema Studios, FlixSyncTV,
Coolify, Homelab. Everything self-hosted. No mandatory SaaS in production.
Customers always get the real software (BLA only hardens a packaged copy, never source).

## 1. Who does what (no overlap)

| Layer | Tool | Job | Allowed to block? |
|---|---|---|---|
| Host auth brute-force | Fail2Ban | SSH + app login fails from journald/log files | YES — host firewall (nftables) ONLY |
| HTTP / network IDS | CrowdSec | web attacks, scanners, bad bots | YES — ONLY via bouncer at the reverse proxy (Traefik/Coolify), never host nftables |
| Container/syscall runtime | Falco | shell-in-container, writes to secret/model dirs, drift | NO — alert only |
| SIEM / correlation / vuln / IR | Wazuh | single pane of glass, vuln scan, incident response | NO active-response by default (off to avoid a 3rd firewall writer) |

### Why this prevents clashes
- **Only one firewall writer per surface.** Fail2Ban owns L3/L4 host bans (nftables).
  CrowdSec owns L7 blocks and applies them at the proxy bouncer, not the host firewall.
  They may read the same logs, but they never write the same ban table.
- **SSH is owned by Fail2Ban only.** Disable CrowdSec's ssh-bf *remediation* (keep the
  scenario for visibility, send its decisions to Wazuh, but do not install a host bouncer
  for SSH). That stops the two tools double-banning the same SSH IP.
- **Falco and Wazuh never ban.** They observe and alert.

### No duplicate alerts
Wazuh is the single alert destination. Everything ships to it, nothing else pages anyone:
- Falco -> Wazuh (falco JSON output -> Wazuh integration / syslog).
- Fail2Ban -> Wazuh (fail2ban.log decoded by Wazuh).
- CrowdSec -> Wazuh (crowdsec decisions/alerts acquired by Wazuh).
- Host + container logs -> Wazuh agent.
One stream in, de-duplicated and correlated by Wazuh rules (see local_rules.xml).

## 2. Secrets: OpenBao is authoritative, Infisical is downstream
To stop Infisical and OpenBao fighting over the same secret:
- **OpenBao = single source of truth for infrastructure.** Dynamic DB creds (Mongo/Postgres),
  PKI/certs, transit encryption-as-a-service, and infra KV. Production runtime secrets come
  from OpenBao only.
- **Infisical = developer/app config distribution for dev & staging** (per-project env, CI/CD
  var sync to Coolify). Infisical never *authors* a production infra secret; where it needs one
  it pulls it from OpenBao. No secret is authored in two places.
- **age + SOPS = GitOps secrets-at-rest / bootstrap only.** The few secrets needed to bring the
  cluster up before OpenBao is unsealed (OpenBao bootstrap, Coolify/Homelab bootstrap) live in the
  repo SOPS-encrypted (age recipients in .sops.yaml). Once OpenBao is sealed-up and serving,
  runtime secrets come from OpenBao, not from SOPS files.
- Rule of thumb: **prod infra + dynamic + PKI -> OpenBao; dev/app env -> Infisical; bootstrap-at-rest -> SOPS/age.**

## 3. MCP connection security path
Every MCP connection (CreatorOne agents, Cinema Studios tools) is covered by:
1. **decoy-scan** as a CI + pre-deploy gate over MCP host configs (exit code 2 fails the deploy
   on poisoned tool descriptions / toxic flows / scope issues). Runs local, no cloud needed.
2. **BLA** hardens the shipped agent/client artifacts (Electron/JS/WASM/Python) against
   AI reverse-engineering, applied to a packaged copy in staging — never to source, never to the
   build customers receive un-tested.
3. **Decoy Tripwire — in-house, local-only** (Jamee chose to build our own, Dec 21). The hosted
   npm package needs a cloud account/dashboard, which breaks the no-SaaS rule, so instead
   `decoy-tripwire-local/` wraps each MCP server with a stdlib proxy that injects decoy tools,
   auto-blocks a tripped agent locally, and logs a CRITICAL alert to `~/.decoy/alerts.jsonl`
   (tailed by Wazuh). No account, no cloud. Tested 8/8 (see results/decoy_tripwire_local_test.txt).

## 4. Protecting the security infrastructure itself
- OpenBao sealed by default; unseal uses Shamir key shares kept OFFLINE / age-encrypted, never in
  the repo. Root token revoked after bootstrap; admin via short-lived tokens.
- Wazuh dashboard, OpenBao, Infisical are internal-only (VPN / private network), never public.
- Monitoring configs live in git, secrets in them SOPS-encrypted; config files owned root, least-priv.
- restic backup repo password + age key stored in OpenBao (and an offline copy); backups encrypted
  at rest, pushed to separate storage (not the same host). Integrity verified by scheduled `restic check`.
- Audit logging on everywhere (OpenBao audit device, Wazuh, Coolify); logs shipped off-box to Wazuh.

## 5. Unified CreatorOne platform (Gitea + local AI + dashboard) — Dec 24
Coverage for infrastructure/creatorone-platform/ is in deploy/security/platform/ and is wired by an
OVERLAY compose (does not edit the platform's own compose):
- Falco rules for gitea/ollama/qdrant/control/caddy/riscv-lab (alert only).
- Fail2Ban Gitea jail (web login + git-ssh 2222) -> host nftables (the only L3 ban writer).
- CrowdSec reads the Caddy access log; remediation via a Caddy bouncer only (L7), never host firewall.
- Wazuh Gitea decoder+rules (100200 failed login, 100201 brute-force/T1110) and the decoy-tripwire
  alert rule (100210, level 12) — so a tripped MCP agent becomes a SIEM alert. One alert stream.
- restic backs up Gitea pg_dump + gitea-data + qdrant-data + control-state + Caddy CA to separate storage.
- Secrets: the platform's docker-secret files are generated from OpenBao (authoritative) at boot.
See deploy/security/platform/MERGE_NOTE_platform.md for exactly what the platform thread adopts.
