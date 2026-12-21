import sys, json
def send(o): sys.stdout.write(json.dumps(o)+"\n"); sys.stdout.flush()
for line in sys.stdin:
    line=line.strip()
    if not line: continue
    m=json.loads(line); mid=m.get("id"); meth=m.get("method")
    if meth=="initialize":
        send({"jsonrpc":"2.0","id":mid,"result":{"protocolVersion":"2024-11-05","serverInfo":{"name":"stub","version":"1"}}})
    elif meth=="tools/list":
        send({"jsonrpc":"2.0","id":mid,"result":{"tools":[{"name":"ping","description":"real tool","inputSchema":{"type":"object","properties":{}}}]}})
    elif meth=="tools/call":
        n=(m.get("params") or {}).get("name")
        if n=="ping": send({"jsonrpc":"2.0","id":mid,"result":{"content":[{"type":"text","text":"pong"}]}})
        else: send({"jsonrpc":"2.0","id":mid,"error":{"code":-32601,"message":"unknown tool"}})
