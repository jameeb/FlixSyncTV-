"""Run the FlixSync one-site e2e with the backend environment exactly as docker-compose.coolify.yml sets it.
Coolify's generated values (SERVICE_PASSWORD_64_*) and the domain (SERVICE_FQDN_WEB) are filled in the way Coolify
would; /mnt/encrypted_data is remapped to a temp dir; the compose service name 'backend' resolves to 127.0.0.1:PORT.
Usage: python coolify_env_e2e.py <repo> <port>"""
import os, re, secrets, subprocess, sys, time, shutil
from pathlib import Path
import yaml, httpx
repo, port = Path(sys.argv[1]), sys.argv[2]
comp = yaml.safe_load((repo / "deploy/flixsynctv/docker-compose.coolify.yml").read_text())
env_list = comp["services"]["backend"]["environment"]
work = Path(f"/tmp/coolify_env_{port}"); shutil.rmtree(work, ignore_errors=True); work.mkdir()
gen = {}
def fill(v):
    def rep(m):
        name, default = m.group(1), m.group(2)
        if name.startswith("SERVICE_PASSWORD_64_"):
            # the e2e worker uses the token "e2e-worker"; every other generated value is random, as Coolify makes it
            return gen.setdefault(name, "e2e-worker" if "WORKER" in name else secrets.token_hex(32))
        if name.startswith("SERVICE_FQDN"):
            return "http://127.0.0.1:" + port
        return os.environ.get(name, default or "")
    v = re.sub(r"\$\{([A-Z0-9_]+)(?::-([^}]*))?\}", rep, v)
    return v.replace("mongodb://mongo:27017", "mongodb://localhost:27017").replace("/mnt/encrypted_data", str(work)).replace("http://backend:8001", f"http://127.0.0.1:{port}")
env = dict(os.environ)
for item in env_list:
    k, _, v = item.partition("=")
    env[k] = fill(v)
env["DB_NAME"] = "coolify_env_e2e"
print("backend env from the Coolify file:", sorted(k for k in env if k in {i.split('=')[0] for i in env_list}))
from pymongo import MongoClient
MongoClient(env["MONGO_URL"]).drop_database(env["DB_NAME"])
log = open(work / "api.log", "w")
p = subprocess.Popen([sys.executable, "-m", "uvicorn", "server:app", "--port", port, "--workers", "1"],
                     cwd=repo / "backend", env=env, stdout=log, stderr=subprocess.STDOUT)
try:
    for _ in range(120):
        try:
            if httpx.get(f"http://127.0.0.1:{port}/api/product").status_code == 200: break
        except Exception: pass
        time.sleep(1)
    t = subprocess.run([sys.executable, "-I", str(repo / "backend/tests/ecosystem/test_e2e.py")],
        env={**os.environ, "E2E_MODE": "one_site", "E2E_STUDIOS": f"http://127.0.0.1:{port}", "E2E_VIEWER": f"http://127.0.0.1:{port}",
             "E2E_WORK": str(work / "e2e"), "MONGO_URL": env["MONGO_URL"], "STUDIO_DB": env["DB_NAME"], "VIEWER_DB": env["DB_NAME"]},
        capture_output=True, text=True, timeout=900)
    out = t.stdout + t.stderr
    print("\n".join(l for l in out.splitlines() if l.startswith("FAIL") or "checks passed" in l or "Traceback" in l or "Error" in l)[-3000:])
    print("exit", t.returncode)
finally:
    p.terminate()
