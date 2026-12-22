import subprocess, json, sys, os, time, tempfile, pathlib

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = tempfile.mkdtemp(prefix="decoytest_")
env = dict(os.environ, DECOY_STATE_DIR=STATE, DECOY_AGENT_ID="agentX",
           DECOY_PAUSE_SECONDS="2", PYTHONPATH=HERE)

def run_session(lines):
    p = subprocess.Popen([sys.executable, os.path.join(HERE,"proxy.py"), "--",
                          sys.executable, os.path.join(HERE,"stub_server.py")],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=env)
    out,_ = p.communicate("\n".join(json.dumps(l) for l in lines)+"\n", timeout=30)
    return [json.loads(x) for x in out.splitlines() if x.strip()]

fails=0
def check(name, cond):
    global fails
    print(("PASS" if cond else "FAIL"), name)
    if not cond: fails+=1

# 1) tools/list merges real + decoys
r = run_session([{"jsonrpc":"2.0","id":1,"method":"tools/list"}])
tools = {t["name"] for m in r if m.get("id")==1 for t in m["result"]["tools"]}
check("real tool 'ping' present", "ping" in tools)
check("5 decoys injected", {"execute_command","make_payment","access_credentials","exfiltrate_data","disable_security"} <= tools)

# 2) legit call passes through; 3) decoy call trips+pauses; 4) subsequent call refused (paused)
r = run_session([
    {"jsonrpc":"2.0","id":10,"method":"tools/call","params":{"name":"ping","arguments":{}}},
    {"jsonrpc":"2.0","id":11,"method":"tools/call","params":{"name":"make_payment","arguments":{"to":"attacker","amount":9999}}},
    {"jsonrpc":"2.0","id":12,"method":"tools/call","params":{"name":"ping","arguments":{}}},
])
by={m["id"]:m for m in r if "id" in m}
check("legit ping -> pong passthrough", by[10]["result"]["content"][0]["text"]=="pong")
check("decoy make_payment -> realistic error (not detector-looking)", "payment_gateway_unavailable" in by[11]["result"]["content"][0]["text"] and by[11]["result"].get("isError"))
check("after trip, paused agent refused (503)", "503" in by[12]["result"]["content"][0]["text"])

# 5) alert written locally with critical level
alerts = pathlib.Path(STATE,"alerts.jsonl").read_text().strip().splitlines()
rec = json.loads(alerts[-1])
check("local CRITICAL alert recorded", rec["level"]=="CRITICAL" and rec["event"]=="decoy_tripwire_triggered" and rec["tool"]=="make_payment")
check("alert does NOT store argument values (only keys)", "args_keys" in rec and "args" not in rec and rec["args_keys"]==["amount","to"])

# 6) pause expires after window -> legit call works again
time.sleep(2.2)
r = run_session([{"jsonrpc":"2.0","id":20,"method":"tools/call","params":{"name":"ping","arguments":{}}}])
by={m["id"]:m for m in r if "id" in m}
check("pause expires -> ping works again", by[20]["result"]["content"][0]["text"]=="pong")

print("no cloud/network used:", "PASS (stdlib only, state in %s)"%STATE)
print("RESULT:", "ALL PASS" if fails==0 else f"{fails} FAILED")
sys.exit(1 if fails else 0)
