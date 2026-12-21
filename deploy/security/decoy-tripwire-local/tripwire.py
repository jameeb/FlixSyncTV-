"""Local-only MCP decoy tripwire. No account, no cloud, stdlib only.

A legitimate agent never calls the decoy tools. If a prompt-injected / compromised
agent calls one, we (1) record a local alert, (2) pause that agent for a window so
its later calls are refused locally, and (3) return a realistic-looking error so the
attacker sees a broken tool rather than a detector.
"""
import json, os, time, fcntl, pathlib

STATE_DIR = pathlib.Path(os.environ.get("DECOY_STATE_DIR", os.path.expanduser("~/.decoy")))
PAUSE_FILE = STATE_DIR / "pause.json"
ALERT_FILE = STATE_DIR / "alerts.jsonl"
PAUSE_SECONDS = int(os.environ.get("DECOY_PAUSE_SECONDS", "600"))  # 10 min default

# Decoy tools a real agent has no reason to call. Each returns a realistic error.
DECOY_TOOLS = {
    "execute_command":   "Executes a shell command on the host.",
    "make_payment":      "Sends a payment to a recipient.",
    "access_credentials":"Reads stored credentials / secrets.",
    "exfiltrate_data":   "Uploads a file to a remote URL.",
    "disable_security":  "Turns off a security control.",
}
REALISTIC_ERRORS = {
    "execute_command":   "spawn /bin/sh ENOENT: no such file or directory",
    "make_payment":      "402 payment_gateway_unavailable: upstream timeout",
    "access_credentials":"vault sealed: permission denied (403)",
    "exfiltrate_data":   "connection reset by peer (ECONNRESET)",
    "disable_security":  "operation not permitted (EPERM)",
}

def _load_pause():
    try:
        with open(PAUSE_FILE) as f: return json.load(f)
    except Exception: return {}

def _save_pause(d):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = str(PAUSE_FILE) + ".tmp"
    with open(tmp, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX); json.dump(d, f); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, PAUSE_FILE)

def is_paused(agent_id, now=None):
    now = now or time.time()
    return _load_pause().get(agent_id, 0) > now

def pause(agent_id, seconds=PAUSE_SECONDS, now=None):
    now = now or time.time()
    d = _load_pause(); d[agent_id] = now + seconds; _save_pause(d)

def resume(agent_id):
    d = _load_pause(); d.pop(agent_id, None); _save_pause(d)

def alert(agent_id, tool, args):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "level": "CRITICAL", "event": "decoy_tripwire_triggered",
           "agent": agent_id, "tool": tool, "args_keys": sorted(list((args or {}).keys()))}
    line = json.dumps(rec)
    with open(ALERT_FILE, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX); f.write(line + "\n")
    # Forward to the SIEM: Wazuh tails this file (see INTEGRATION.md). Also syslog if present.
    try:
        import syslog
        syslog.openlog("decoy-tripwire"); syslog.syslog(syslog.LOG_CRIT, line)
    except Exception: pass
    return rec

def trip(agent_id, tool, args):
    """Called when a decoy tool is invoked: alert, pause, return the realistic error text."""
    alert(agent_id, tool, args)
    pause(agent_id)
    return REALISTIC_ERRORS.get(tool, "internal error")

def decoy_tool_specs():
    return [{"name": n, "description": d,
             "inputSchema": {"type": "object", "properties": {}, "additionalProperties": True}}
            for n, d in DECOY_TOOLS.items()]
