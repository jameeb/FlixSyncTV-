# Decoy Tripwire (in-house, local-only)

Self-hosted replacement for the hosted `decoy-tripwire` npm package — no account,
no cloud dashboard, stdlib Python only. Satisfies the "no mandatory SaaS" rule while
giving the same protection: decoy MCP tools that a legitimate agent never calls, and
local auto-block + alerting when a compromised/injected agent calls one.

## How it works
`proxy.py` sits between an MCP host (Claude Desktop, Cursor, VS Code, Claude Code, or
the CreatorOne/FlixSyncTV agents) and a real MCP server:
- `tools/list` returns the real server's tools **plus** decoys (`execute_command`,
  `make_payment`, `access_credentials`, `exfiltrate_data`, `disable_security`).
- `tools/call` of a real tool is forwarded unchanged.
- `tools/call` of a decoy -> records a local CRITICAL alert, pauses that agent for
  `DECOY_PAUSE_SECONDS` (default 600), and returns a realistic error so the attacker
  sees a broken tool, not a detector.
- While an agent is paused, all its calls are refused locally with a 503.

## Run
```
DECOY_AGENT_ID=creatorone-host \
python3 proxy.py -- <real-mcp-server-command> [args...]
```
Point your MCP host at `proxy.py` instead of the real server; add one wrapper per server.

## Local state (no network)
- `~/.decoy/pause.json` — paused agents (override dir with `DECOY_STATE_DIR`).
- `~/.decoy/alerts.jsonl` — one JSON line per trip. **Wazuh tails this file** (ships to the
  SIEM); also emitted to syslog. Alerts store argument *keys*, never argument *values*.

## Tested (selftest.py, 8/8 PASS)
real-tool passthrough; 5 decoys injected; decoy trips with realistic error; paused agent
refused; CRITICAL alert recorded; no argument values stored; pause expiry. No network used.
