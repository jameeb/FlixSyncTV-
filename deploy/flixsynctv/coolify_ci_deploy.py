"""Deploy the FlixSyncTV + CreatorOne Studios one-site stack through a REAL Coolify (GitHub CI, Dec 2026).

Uses Coolify's own API, exactly like a person clicking through the dashboard would:
  validate the localhost server (starts Coolify's proxy) -> create a project -> create a Docker Compose service
  from deploy/flixsynctv/docker-compose.coolify.yml (prebuilt local images, no build) -> wait until the site answers
  through Coolify's proxy. Coolify itself generates the JWT, publishing and worker secrets.
Env: COOLIFY_TOKEN, COOLIFY_URL (default http://127.0.0.1:8000), SITE_HOST (default flixsync.localhost).
Writes E2E_WORKER_TOKEN and COOLIFY_SERVICE_UUID to $GITHUB_ENV for the next step."""
import base64, json, os, sys, time
import httpx, yaml

API = os.environ.get("COOLIFY_URL", "http://127.0.0.1:8000").rstrip("/") + "/api/v1"
HOST = os.environ.get("SITE_HOST", "flixsync.localhost")
H = {"Authorization": f"Bearer {os.environ['COOLIFY_TOKEN']}", "Accept": "application/json"}
c = httpx.Client(headers=H, timeout=60)


def call(method, path, **kw):
    r = c.request(method, API + path, **kw)
    if r.status_code >= 400:
        print(f"::error::Coolify API {method} {path} -> {r.status_code}: {r.text[:500]}")
        sys.exit(1)
    return r.json() if r.content else {}


def gh_env(k, v, secret=False):
    if secret:
        print(f"::add-mask::{v}")
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a") as f:
            f.write(f"{k}={v}\n")


print("Coolify version:", httpx.get(API.replace("/api/v1", "/api/v1/version"), headers=H).text[:40])
servers = call("GET", "/servers")
srv = next((s for s in servers if s.get("name") == "localhost"), servers[0])
print("server:", srv["name"], srv["uuid"], srv.get("ip"))
call("POST", f"/servers/{srv['uuid']}/validate", json={"install": True})
for i in range(90):
    s = call("GET", f"/servers/{srv['uuid']}")
    st = s.get("settings") or {}
    if st.get("is_reachable") and st.get("is_usable"):
        break
    time.sleep(5)
else:
    print("::error::Coolify could not validate its localhost server:", json.dumps(s)[:800]); sys.exit(1)
print("server validated (reachable + usable)")

proj = call("POST", "/projects", json={"name": "flixsync-one-site-ci", "description": "CI"})
comp = yaml.safe_load(open("deploy/flixsynctv/docker-compose.coolify.yml"))
for svc in comp["services"].values():
    svc.pop("build", None)            # images were built on this machine in the step before
comp["services"]["mongo"]["ports"] = ["127.0.0.1:27019:27017"]   # CI only: lets the test read the database
raw = base64.b64encode(yaml.safe_dump(comp, sort_keys=False).encode()).decode()
svc = call("POST", "/services", json={
    "name": "flixsync", "project_uuid": proj["uuid"], "environment_name": "production",
    "server_uuid": srv["uuid"], "docker_compose_raw": raw, "instant_deploy": True,
    "urls": [{"name": "web", "url": f"http://{HOST}"}]})
uuid = svc["uuid"]
gh_env("COOLIFY_SERVICE_UUID", uuid)
print("service created:", uuid)

for i in range(180):                  # up to 15 min: Coolify pulls mongo and starts the stack
    try:
        r = httpx.get(f"http://{HOST}/api/product", timeout=10)
        if r.status_code == 200 and r.json().get("product") == "all":
            break
    except Exception:
        pass
    time.sleep(5)
else:
    print(f"::error::the site never answered through Coolify's proxy at http://{HOST}/api/product"); sys.exit(1)
print("site is up through Coolify's proxy:", r.json())

envs = call("GET", f"/services/{uuid}/envs")
vals = {e["key"]: e.get("value") or e.get("real_value") for e in envs}
for k in ("SERVICE_PASSWORD_64_PUBLISH", "SERVICE_PASSWORD_64_WORKER", "SERVICE_PASSWORD_64_JWT"):
    if not vals.get(k) or len(vals[k]) < 16:
        print(f"::error::Coolify did not generate {k}"); sys.exit(1)
print("Coolify generated the JWT, publishing and worker secrets")
gh_env("E2E_WORKER_TOKEN", vals["SERVICE_PASSWORD_64_WORKER"], secret=True)
