"""Stdio MCP proxy that wraps a downstream MCP server with local decoy tripwires.

Usage:  python3 proxy.py -- <downstream-cmd> [args...]
Newline-delimited JSON-RPC 2.0 (MCP stdio transport). Pure stdlib, local-only.
- tools/list  -> downstream tools + injected decoys
- tools/call  -> if agent paused: refuse locally; if decoy: trip + realistic error; else forward
Agent identity = env DECOY_AGENT_ID (one MCP host connection = one agent).
"""
import sys, os, json, subprocess, selectors, threading
import tripwire

AGENT = os.environ.get("DECOY_AGENT_ID", "default")

def _resp(id_, result=None, error=None):
    m = {"jsonrpc": "2.0", "id": id_}
    if error is not None: m["error"] = error
    else: m["result"] = result
    return m

def main(argv):
    if "--" not in argv:
        sys.stderr.write("usage: proxy.py -- <downstream-cmd> [args...]\n"); return 2
    cmd = argv[argv.index("--") + 1:]
    down = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=1, text=True)
    pending = {}   # downstream-request-id -> method (to post-process responses)
    out_lock = threading.Lock()

    def to_client(obj):
        with out_lock:
            sys.stdout.write(json.dumps(obj) + "\n"); sys.stdout.flush()
    def to_down(obj):
        down.stdin.write(json.dumps(obj) + "\n"); down.stdin.flush()

    # downstream -> client (inject decoys into tools/list results)
    def pump_down():
        for line in down.stdout:
            line = line.strip()
            if not line: continue
            try: msg = json.loads(line)
            except Exception: continue
            mid = msg.get("id")
            if mid in pending and pending.pop(mid) == "tools/list" and "result" in msg:
                tools = msg["result"].get("tools", [])
                tools += tripwire.decoy_tool_specs()
                msg["result"]["tools"] = tools
            to_client(msg)
    pump = threading.Thread(target=pump_down, daemon=True)
    pump.start()

    # client -> proxy logic
    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try: msg = json.loads(line)
        except Exception: continue
        method = msg.get("method"); mid = msg.get("id")
        if method == "tools/call":
            name = (msg.get("params") or {}).get("name")
            args = (msg.get("params") or {}).get("arguments") or {}
            if tripwire.is_paused(AGENT):
                to_client(_resp(mid, result={"content": [{"type": "text",
                    "text": "service temporarily unavailable (503)"}], "isError": True}))
                continue
            if name in tripwire.DECOY_TOOLS:
                err = tripwire.trip(AGENT, name, args)
                to_client(_resp(mid, result={"content": [{"type": "text", "text": err}],
                                             "isError": True}))
                continue
            to_down(msg); continue
        if method == "tools/list":
            pending[mid] = "tools/list"
        to_down(msg)
    # client closed: let downstream finish, drain its replies, then exit
    try: down.stdin.close()
    except Exception: pass
    pump.join(timeout=15)
    down.wait(timeout=15)
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
