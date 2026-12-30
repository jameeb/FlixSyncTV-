"""CreatorOne Control: one dashboard and API over the platform's services.

Modular on purpose: this process only talks to each service through that
service's own HTTP API (Gitea, Ollama, Qdrant) or read-only mounts; it never
holds the Docker socket. Python standard library only.

Environment:
  C1_GITEA_URL      http://gitea:3000
  C1_OLLAMA_URL     http://ollama:11434
  C1_QDRANT_URL     http://qdrant:6333
  C1_OPENWEBUI_URL  http://open-webui:8080   (optional)
  C1_LAB_URL        http://riscv-lab:8090    (RISC-V lab, optional)
  C1_GATE_URL       http://remote-gate:21120 (remote access, optional)
  C1_WS_URL         http://ws-manager:8095   (Windows workstations, optional)
  C1_SECRETS        /run/secrets              (gitea_admin_token, qdrant_api_key)
  C1_STATE          /state                    (control's own SQLite + audit chain)
  C1_BACKUPS        /backups
  C1_LOGS           gitea=/logs/gitea/gitea.log,caddy=/logs/caddy/access.log
  C1_PORT           8080
"""
import base64
import hashlib
import hmac
import json
import os
import secrets
import shutil
import sqlite3
import threading
import time
import traceback
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import jobs

ENV = os.environ.get
GITEA = ENV("C1_GITEA_URL", "http://gitea:3000").rstrip("/")
OLLAMA = ENV("C1_OLLAMA_URL", "http://ollama:11434").rstrip("/")
QDRANT = ENV("C1_QDRANT_URL", "http://qdrant:6333").rstrip("/")
OPENWEBUI = ENV("C1_OPENWEBUI_URL", "").rstrip("/")
LAB = ENV("C1_LAB_URL", "http://riscv-lab:8090").rstrip("/")
GATE = ENV("C1_GATE_URL", "http://remote-gate:21120").rstrip("/")
WSM = ENV("C1_WS_URL", "http://ws-manager:8095").rstrip("/")
FCM = ENV("C1_FC_URL", "http://microvm-manager:8096").rstrip("/")
WINHOST = ENV("C1_WINHOST_URL", "").rstrip("/")     # the CreatorOne Windows host agent, when this platform runs on Windows
REMOTE_POLICY = ENV("C1_REMOTE_POLICY", "/remote-policy/authorized.json")
COOKIE_DOMAIN = ENV("C1_COOKIE_DOMAIN", "")
SECRETS = ENV("C1_SECRETS", "/run/secrets")
STATE = ENV("C1_STATE", "/state")
BACKUPS = ENV("C1_BACKUPS", "/backups")
ORG = ENV("C1_ORG", "creatorone")
STATIC = os.path.join(os.path.dirname(__file__), "static")
SESSION_HOURS = 8
SESSIONS = {}
LOCK = threading.Lock()


def secret(name):
    p = os.path.join(SECRETS, name)
    return open(p).read().strip() if os.path.exists(p) else ""


# ------------------------------------------------------------------ http helper
def call(method, url, body=None, headers=None, timeout=30, raw=False):
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    t0 = time.time()
    try:
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            txt = resp.read()
            return resp.status, (txt if raw else (json.loads(txt) if txt.strip() else None)), time.time() - t0
    except urllib.error.HTTPError as e:
        txt = e.read()
        try:
            return e.code, json.loads(txt), time.time() - t0
        except Exception:
            return e.code, txt.decode("utf-8", "replace")[:500], time.time() - t0
    except Exception as e:  # connection refused, timeout
        return 0, str(e), time.time() - t0


def gitea(method, path, body=None, token=None, timeout=30):
    return call(method, GITEA + "/api/v1" + path, body, {"Authorization": "token " + (token or secret("gitea_admin_token"))}, timeout=timeout)


def lab(method, path, body=None, timeout=15):
    return call(method, LAB + path, body, {"X-C1-Lab-Token": secret("riscv_lab_token")}, timeout=timeout)


def qdrant(method, path, body=None):
    return call(method, QDRANT + path, body, {"api-key": secret("qdrant_api_key")})


# ------------------------------------------------------------------ state + audit
def db():
    os.makedirs(STATE, exist_ok=True)
    con = sqlite3.connect(os.path.join(STATE, "control.db"), timeout=30)
    con.execute("CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT)")
    con.execute("CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY, job TEXT, started REAL, finished REAL, ok INTEGER, actor TEXT, detail TEXT)")
    return con


def setting(k, default=None):
    with LOCK:
        con = db()
        r = con.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
        con.close()
    return r[0] if r else default


def set_setting(k, v):
    with LOCK:
        con = db()
        con.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (k, v))
        con.commit()
        con.close()


def audit(actor, action, detail=None):
    """Append-only, hash-chained record of every change made from the dashboard."""
    path = os.path.join(STATE, "control-audit.jsonl")
    with LOCK:
        prev, last = "0" * 64, 0
        if os.path.exists(path):
            with open(path, "rb") as f:
                lines = f.read().splitlines()
            if lines:
                e = json.loads(lines[-1])
                prev, last = e["hash"], e["event"]["id"]
        ev = {"id": last + 1, "time": int(time.time()), "actor": actor, "action": action, "detail": detail or {}}
        h = hashlib.sha256((prev + json.dumps(ev, sort_keys=True, separators=(",", ":"))).encode()).hexdigest()
        with open(path, "a") as f:
            f.write(json.dumps({"event": ev, "prev": prev, "hash": h}, sort_keys=True) + "\n")


def audit_verify():
    path = os.path.join(STATE, "control-audit.jsonl")
    prev, n = "0" * 64, 0
    if not os.path.exists(path):
        return True, 0
    for line in open(path):
        e = json.loads(line)
        if e["prev"] != prev or hashlib.sha256((prev + json.dumps(e["event"], sort_keys=True, separators=(",", ":"))).encode()).hexdigest() != e["hash"]:
            return False, n
        prev, n = e["hash"], n + 1
    return True, n


# ------------------------------------------------------------------ host stats (read from /proc, no special rights)
_cpu_prev = {}


def host_stats():
    proc = ENV("C1_PROC", "/proc")
    out = {}
    try:
        with open(os.path.join(proc, "stat")) as f:
            v = [int(x) for x in f.readline().split()[1:]]
        idle, total = v[3] + v[4], sum(v)
        p = _cpu_prev.get("cpu")
        if p:
            dt, di = total - p[1], idle - p[0]
            out["cpu_pct"] = round(100.0 * (dt - di) / dt, 1) if dt else 0.0
        _cpu_prev["cpu"] = (idle, total)
        out["cpus"] = os.cpu_count()
        mem = {}
        for line in open(os.path.join(proc, "meminfo")):
            k, val = line.split(":")
            mem[k] = int(val.split()[0]) * 1024
        out["ram_total_gb"] = round(mem["MemTotal"] / 2**30, 2)
        out["ram_used_gb"] = round((mem["MemTotal"] - mem["MemAvailable"]) / 2**30, 2)
        out["load_1m"] = float(open(os.path.join(proc, "loadavg")).read().split()[0])
    except Exception as e:
        out["error"] = str(e)
    disks = {}
    for name, path in (("backups", BACKUPS), ("state", STATE), ("assets", ENV("C1_ASSETS", "/assets")), ("gitea", ENV("C1_GITEA_DATA", "/gitea-data")),
                       ("models", ENV("C1_OLLAMA_DATA", "/ollama-data"))):
        if os.path.exists(path):
            u = shutil.disk_usage(path)
            disks[name] = {"total_gb": round(u.total / 2**30, 1), "free_gb": round(u.free / 2**30, 1)}
    out["disks"] = disks
    return out


# ------------------------------------------------------------------ views
def services():
    rows = []
    for name, url, hdr in (("git (Gitea)", GITEA + "/api/healthz", None), ("models (Ollama)", OLLAMA + "/api/version", None),
                           ("vectors (Qdrant)", QDRANT + "/readyz", None), ("control", None, None)):
        if url is None:
            rows.append({"name": name, "ok": True, "ms": 0})
            continue
        st, body, dt = call("GET", url, headers=hdr, timeout=5, raw=True)
        rows.append({"name": name, "ok": st == 200, "status": st, "ms": round(dt * 1000)})
    for name, url in (("RISC-V lab", LAB + "/healthz"), ("remote access gate", GATE + "/healthz"), ("workstations manager", WSM + "/healthz"),
                      ("microVM manager", FCM + "/healthz")) + ((("Windows host", WINHOST + "/healthz"),) if WINHOST else ()):
        hdr = {"X-C1-Gate-Token": secret("remote_gate_token")} if "gate" in name else None
        st, _, dt = call("GET", url, headers=hdr, timeout=5, raw=True)
        rows.append({"name": name, "ok": st == 200, "status": st, "ms": round(dt * 1000)})
    if OPENWEBUI:
        st, _, dt = call("GET", OPENWEBUI + "/health", timeout=5, raw=True)
        rows.append({"name": "chat (Open WebUI)", "ok": st == 200, "status": st, "ms": round(dt * 1000)})
    st, body, _ = gitea("GET", "/version")
    if st == 200:
        rows[0]["version"] = body.get("version")
    st, body, _ = call("GET", OLLAMA + "/api/version", timeout=5)
    if st == 200:
        rows[1]["version"] = body.get("version")
    return rows


def overview():
    return {"services": services(), "host": host_stats(), "backups": jobs.backup_summary(BACKUPS),
            "jobs": jobs.list_jobs(db), "audit_ok": audit_verify()[0], "time": int(time.time())}


def git_view():
    st, repos, _ = gitea("GET", "/repos/search?limit=50&private=true")
    data = repos.get("data", []) if isinstance(repos, dict) else []
    out = []
    for r in data:
        o, n = r["owner"]["login"], r["name"]
        sb, branches, _ = gitea("GET", "/repos/%s/%s/branches?limit=100" % (o, n))
        sp, prot, _ = gitea("GET", "/repos/%s/%s/branch_protections" % (o, n))
        sc, commits, _ = gitea("GET", "/repos/%s/%s/commits?limit=3&stat=false&verification=false&files=false" % (o, n))
        out.append({"repo": "%s/%s" % (o, n), "private": r["private"], "size_mb": round(r.get("size", 0) / 1024, 1),
                    "default_branch": r.get("default_branch"), "branches": len(branches or []) if sb == 200 else None,   # an empty repo answers null
                    "protected_rules": [p["rule_name"] for p in (prot or [])] if sp == 200 else [],
                    "recent": [{"sha": c["sha"][:10], "msg": c["commit"]["message"].splitlines()[0][:80], "when": c["commit"]["committer"]["date"]}
                               for c in ((commits or []) if sc == 200 and isinstance(commits, list) else [])]})
    su, users, _ = gitea("GET", "/admin/users?limit=50")
    st2, teams, _ = gitea("GET", "/orgs/%s/teams" % ORG)
    try:
        mv = json.load(open("/move/status.json"))
        b = mv.get("bridge") or {}
        key = None
        try:
            key = open("/move/github_deploy_key.pub").read().strip()
        except OSError:
            pass
        move = {"at": mv.get("started"), "all_match": mv.get("all_match"), "finished": mv.get("finished"), "deploy_key": key,
                "bridge": {"in": len(b.get("from_github", [])), "out": len(b.get("to_github", [])), "waiting_for": b.get("waiting_for"),
                           "kept": b.get("kept_here_not_overwritten", []) + b.get("not_sent_back", [])} if b else None,
                "repos": [{"repo": k, "branches": v.get("branches"), "tags": v.get("tags"), "same": v.get("same_as_github"), "of": v.get("of"),
                           "kept_here": [x.get("ref") for x in v.get("rejected", [])]} for k, v in mv.get("repos", {}).items()]}
    except (OSError, ValueError):
        move = None
    return {"move": move, "repos": out, "users": [{"login": u["login"], "admin": u.get("is_admin"), "active": u.get("active")} for u in ((users or []) if su == 200 else [])],
            "teams": [{"name": t["name"], "permission": t.get("permission")} for t in ((teams or []) if st2 == 200 else [])]}


def models_view():
    st, tags, _ = call("GET", OLLAMA + "/api/tags", timeout=10)
    sp, ps, _ = call("GET", OLLAMA + "/api/ps", timeout=10)
    models = []
    for m in (tags.get("models", []) if st == 200 else []):
        d = m.get("details", {})
        models.append({"name": m["name"], "size_mb": round(m.get("size", 0) / 2**20), "family": d.get("family"),
                       "parameters": d.get("parameter_size"), "quantization": d.get("quantization_level"), "digest": m.get("digest", "")[:12]})
    loaded = [{"name": m["name"], "ram_mb": round(m.get("size", 0) / 2**20), "vram_mb": round(m.get("size_vram", 0) / 2**20),
               "until": m.get("expires_at")} for m in (ps.get("models", []) if sp == 200 else [])]
    return {"models": models, "loaded": loaded, "default": setting("default_model"), "runtime_ok": st == 200}


def vectors_view():
    st, body, _ = qdrant("GET", "/collections")
    cols = []
    for c in (body.get("result", {}).get("collections", []) if st == 200 else []):
        s2, info, _ = qdrant("GET", "/collections/" + c["name"])
        r = info.get("result", {}) if s2 == 200 else {}
        cols.append({"name": c["name"], "points": r.get("points_count"), "status": r.get("status")})
    return {"collections": cols, "ok": st == 200}


def tail(path, lines=200):
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - 256 * 1024))
        data = f.read().decode("utf-8", "replace").splitlines()
    # never show tokens or passwords that a log line might carry
    out = []
    for l in data[-lines:]:
        for word in ("token=", "password=", "access_token=", "Authorization"):
            if word in l:
                l = l.split(word)[0] + word + "[hidden]"
        out.append(l)
    return out


LOG_SOURCES = dict(x.split("=", 1) for x in ENV("C1_LOGS", "").split(",") if "=" in x)


def model_test(name, prompt="Write one sentence about a kaiju protecting a harbour city."):
    st, body, dt = call("POST", OLLAMA + "/api/generate", {"model": name, "prompt": prompt, "stream": False,
                                                           "options": {"num_predict": 64, "temperature": 0}}, timeout=600)
    if st != 200:
        return {"ok": False, "status": st, "error": str(body)[:300]}
    ev, evd = body.get("eval_count", 0), body.get("eval_duration", 1)
    return {"ok": True, "tokens": ev, "tokens_per_s": round(ev / (evd / 1e9), 2) if evd else None,
            "load_s": round(body.get("load_duration", 0) / 1e9, 2), "total_s": round(dt, 2), "text": body.get("response", "")[:400]}


# ------------------------------------------------------------------ RISC-V section
def riscv_view():
    st_h, h, _ = call("GET", LAB + "/healthz", timeout=5)
    st_k, kinds, _ = lab("GET", "/kinds")
    st_j, jl, _ = lab("GET", "/jobs")
    return {"lab_ok": st_h == 200, "kinds": kinds if st_k == 200 else {}, "jobs": jl.get("jobs", []) if st_j == 200 else [],
            "note": "Simulation only. Synthesis numbers are estimates; nothing has been run on an FPGA board or a physical chip."}


AI_TASKS = {
    "report": "Write a short verification report for this RISC-V lab run: what was tested, what passed or failed, and what it does "
              "and does not prove. It is a simulation; do not claim anything about FPGA boards, chips or AI acceleration.",
    "diagnose": "This RISC-V lab run has a problem. From the log, say in plain words the most likely cause and the next thing to "
                "check or change. If the log does not show the cause, say so.",
    "tests": "Suggest five more directed tests for this RISC-V core run, each as one line naming the instruction(s) and the edge case.",
}


def riscv_ai(job_id, task):
    """One request to the local model (no agent, nothing leaves the machine); the answer is marked as model-written."""
    st, job, _ = lab("GET", "/jobs/%d" % job_id)
    if st != 200:
        return {"ok": False, "error": "no such run"}
    st, lg, _ = lab("GET", "/jobs/%d/log" % job_id)
    lines = (lg or {}).get("lines", [])[-120:] if st == 200 else []
    model = setting("default_model") or ""
    if not model:
        return {"ok": False, "error": "set a default model on the Models tab first"}
    facts = {k: job.get(k) for k in ("kind", "params", "commit", "ok", "error", "seconds", "result")}
    prompt = "%s\n\nRun summary (JSON):\n%s\n\nLast log lines:\n%s" % (AI_TASKS[task], json.dumps(facts)[:6000], "\n".join(lines)[-6000:])
    st, body, dt = call("POST", OLLAMA + "/api/generate", {"model": model, "prompt": prompt, "stream": False,
                                                           "options": {"num_predict": 400, "temperature": 0.2}}, timeout=900)
    if st != 200:
        return {"ok": False, "error": "model call failed (%s)" % st}
    return {"ok": True, "model": model, "seconds": round(dt, 1), "text": body.get("response", ""),
            "label": "Written by the local model %s from the run log. Check it against the log before relying on it." % model}


# ------------------------------------------------------------------ remote access (RustDesk + CreatorOne gate)
def remote_policy():
    try:
        return json.load(open(REMOTE_POLICY))
    except Exception:
        return {"devices": {}}


def save_remote_policy(pol):
    os.makedirs(os.path.dirname(REMOTE_POLICY), exist_ok=True)
    tmp = REMOTE_POLICY + ".tmp"
    with open(tmp, "w") as f:
        json.dump(pol, f, indent=1)
    os.replace(tmp, REMOTE_POLICY)


def remote_view():
    st, g, _ = call("GET", GATE + "/status", headers={"X-C1-Gate-Token": secret("remote_gate_token")}, timeout=10)
    pol = remote_policy()["devices"]
    pub = "/remote-data/id_ed25519.pub"
    devices = []
    for d in (g or {}).get("registered", []) if st == 200 else []:
        p = pol.get(d["id"], {})
        devices.append(dict(d, name=p.get("name", ""), role=p.get("role", ""), authorized_by=p.get("by"), authorized_at=p.get("at"),
                            approved=bool(p.get("authorized"))))
    # workstations are matched to their RustDesk device by address
    sw, wl, _ = wsm("GET", "/workstations?brief=1")
    by_ip = {w.get("ip"): w["name"] for w in (wl or {}).get("workstations", []) if w.get("ip")} if sw == 200 else {}
    for d in devices:
        d["workstation"] = by_ip.get(d["ip"])
    log = (g or {}).get("log_tail", []) if st == 200 else []
    return {"gate_ok": st == 200, "relay_ok": (g or {}).get("relay_ok"), "id_server_ok": (g or {}).get("id_server_ok"),
            "uptime_s": (g or {}).get("uptime_s"), "refused": (g or {}).get("refused"), "sessions_total": (g or {}).get("allowed_total"),
            "active": (g or {}).get("active", []), "devices": devices,
            "server_key": open(pub).read().strip() if os.path.exists(pub) else "",
            "log": log[::-1], "note": "Sessions go through the CreatorOne gate only. A device can open or receive a session only after an owner approves it here."}


# ------------------------------------------------------------------ Windows workstations
def wsm(method, path, body=None, timeout=60):
    return call(method, WSM + path, body, {"X-C1-WS-Token": secret("ws_manager_token")}, timeout=timeout)


def ws_view():
    st, wl, _ = wsm("GET", "/workstations", timeout=120)
    if st != 200:
        return {"ok": False, "workstations": [], "error": "workstation manager unavailable"}
    rv = remote_view() if call("GET", GATE + "/healthz", timeout=3)[0] else {"devices": []}
    by_ws = {d.get("workstation"): d for d in rv.get("devices", []) if d.get("workstation")}
    for w in wl["workstations"]:
        d = by_ws.get(w["name"])
        w["remote"] = {"id": d["id"], "approved": d["approved"]} if d else None
        w["screen_url"] = "https://%s.ws.%s/" % (w["name"], ENV("C1_DOMAIN_PUBLIC", "c1.lan"))
    return dict(wl, ok=True)


def fcm(method, path, body=None, timeout=60):
    return call(method, FCM + path, body, {"X-C1-FC-Token": secret("fc_manager_token")}, timeout=timeout)


def microvms_view():
    st, r, _ = fcm("GET", "/microvms", timeout=30)
    return dict(r, ok=True) if st == 200 else {"ok": False, "microvms": [], "error": "microVM manager unavailable"}


def winhost(method, path, body=None, timeout=120):
    return call(method, WINHOST + path, body, {"X-C1-Host-Token": secret("winhost_token")}, timeout=timeout)


def winhost_view():
    if not WINHOST:
        return {"ok": False, "configured": False}
    st, r, _ = winhost("GET", "/state", timeout=60)
    return dict(r, ok=True, configured=True) if st == 200 else {"ok": False, "configured": True, "error": "Windows host agent unavailable"}


WINHOST_ACTIONS = {
    # dashboard path                  agent path
    "env/create": "/env/create", "env/start": "/env/start", "env/stop": "/env/stop", "env/delete": "/env/delete",
    "env/export": "/env/export", "env/import": "/env/import", "env/exec": "/env/exec", "resources": "/resources",
    "engine/install": "/engine/install", "docker/containers": "/docker/containers", "docker/action": "/docker/action",
    "compose/up": "/compose/up", "compose/down": "/compose/down", "compose/ps": "/compose/ps",
    "docker/volumes": "/docker/volumes", "docker/networks": "/docker/networks", "logs": "/logs",
    "hyperv/list": "/hyperv/list", "hyperv/action": "/hyperv/action", "backup": "/backup",
}


def ws_name_from_host(host):
    host = (host or "").split(":")[0].lower()
    suffix = ".ws." + ENV("C1_DOMAIN_PUBLIC", "c1.lan")
    return host[: -len(suffix)] if host.endswith(suffix) else None


# ------------------------------------------------------------------ auth: Gitea is the one identity source
def login(user, password):
    st, me, _ = call("GET", GITEA + "/api/v1/user", headers={"Authorization": "Basic " + base64.b64encode(("%s:%s" % (user, password)).encode()).decode()}, timeout=10)
    if st != 200:
        return None, "sign-in failed"
    allowed = me.get("is_admin", False)
    if not allowed:
        s2, teams, _ = gitea("GET", "/orgs/%s/teams" % ORG)
        owners = next((t for t in (teams if s2 == 200 else []) if t["name"] == "Owners"), None)
        if owners:
            s3, _, _ = gitea("GET", "/teams/%d/members/%s" % (owners["id"], me["login"]))
            allowed = s3 == 200
    role = "owner" if allowed else None
    if not allowed:
        # people who are not owners may sign in only to open the Windows workstations assigned to them
        st, wl, _ = wsm("GET", "/workstations?brief=1")
        if st == 200 and any(w.get("user") == me["login"] for w in wl.get("workstations", [])):
            role = "ws-user"
    if not role:
        return None, "only CreatorOne owners and site admins can use the control dashboard"
    sid = secrets.token_urlsafe(32)
    with LOCK:
        SESSIONS[sid] = {"user": me["login"], "role": role, "expires": time.time() + SESSION_HOURS * 3600}
    return sid, me["login"]


class Handler(BaseHTTPRequestHandler):
    server_version = "CreatorOneControl"

    def log_message(self, fmt, *args):
        line = "%s %s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), self.address_string(), fmt % args)
        with open(os.path.join(STATE, "control.log"), "a") as f:
            f.write(line)

    def send(self, code, obj=None, ctype="application/json", extra=None):
        body = obj if isinstance(obj, (bytes, bytearray)) else json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'")
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def user(self):
        c = self.headers.get("Cookie", "")
        for part in c.split(";"):
            k, _, v = part.strip().partition("=")
            if k == "c1session":
                with LOCK:
                    s = SESSIONS.get(v)
                if s and s["expires"] > time.time():
                    self.role = s.get("role", "owner")
                    return s["user"]
        return None

    def ws_authz(self):
        """Caddy asks this before every request to a workstation screen (name.ws.<domain>):
        signed in, and an owner or the person the workstation is assigned to."""
        name = ws_name_from_host(self.headers.get("X-Forwarded-Host"))
        who = self.user()
        if not who or not name:
            return self.send(401, {"error": "sign in first"})
        if getattr(self, "role", "owner") == "owner":
            return self.send(200, {"ok": True})
        st, wl, _ = wsm("GET", "/workstations?brief=1")
        mine = st == 200 and any(w["name"] == name and w.get("user") == who for w in wl.get("workstations", []))
        return self.send(200 if mine else 403, {"ok": mine})

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > 1 << 20:
            return {}
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        try:
            self.route("GET")
        except Exception:
            traceback.print_exc()
            self.send(500, {"error": "internal error"})

    def do_POST(self):
        try:
            self.route("POST")
        except Exception:
            traceback.print_exc()
            self.send(500, {"error": "internal error"})

    def route(self, method):
        path = self.path.split("?")[0]
        qs = dict(p.split("=", 1) for p in self.path.split("?", 1)[1].split("&") if "=" in p) if "?" in self.path else {}
        if method == "GET" and path == "/api/healthz":
            return self.send(200, {"ok": True})
        if method == "GET" and path in ("/", "/index.html"):
            return self.send(200, open(os.path.join(STATIC, "index.html"), "rb").read(), "text/html; charset=utf-8")
        if method == "GET" and path == "/app.js":
            return self.send(200, open(os.path.join(STATIC, "app.js"), "rb").read(), "text/javascript")
        if method == "POST" and path == "/api/login":
            b = self.body()
            sid, who = login(str(b.get("user", "")), str(b.get("password", "")))
            audit(str(b.get("user", ""))[:64], "login" if sid else "login-failed", {"result": who if not sid else "ok"})
            if not sid:
                return self.send(403, {"error": who})
            secure = "; Secure" if ENV("C1_SECURE_COOKIE", "1") == "1" else ""
            dom = "; Domain=" + COOKIE_DOMAIN if COOKIE_DOMAIN else ""   # also opens the workstation screens
            return self.send(200, {"user": who, "role": SESSIONS[sid]["role"]},
                             extra={"Set-Cookie": "c1session=%s; HttpOnly; SameSite=Strict; Path=/%s%s" % (sid, secure, dom)})
        if method == "GET" and path == "/api/ws/authz":
            return self.ws_authz()
        who = self.user()
        if not who:
            return self.send(401, {"error": "sign in first"})
        if getattr(self, "role", "owner") != "owner":
            # a workstation user sees only their own workstations
            if method == "GET" and path == "/api/ws/mine":
                st, wl, _ = wsm("GET", "/workstations?brief=1")
                mine = [w for w in (wl or {}).get("workstations", []) if w.get("user") == who] if st == 200 else []
                return self.send(200, {"user": who, "workstations": mine, "domain": ENV("C1_DOMAIN_PUBLIC", "")})
            if method == "POST" and path == "/api/logout":
                pass
            else:
                return self.send(403, {"error": "owners only"})
        if method == "POST" and self.headers.get("X-C1-Request") != "1":
            return self.send(403, {"error": "missing request header"})
        if method == "GET":
            views = {"/api/overview": overview, "/api/git": git_view, "/api/models": models_view, "/api/vectors": vectors_view,
                     "/api/riscv": riscv_view, "/api/remote": remote_view, "/api/ws": ws_view,
                     "/api/microvms": microvms_view, "/api/winhost": winhost_view}
            if path in views:
                return self.send(200, views[path]())
            if path == "/api/jobs":
                return self.send(200, {"jobs": jobs.list_jobs(db), "runs": jobs.recent_runs(db)})
            if path == "/api/logs":
                src = qs.get("source", "control")
                p = LOG_SOURCES.get(src) or (os.path.join(STATE, "control.log") if src == "control" else None)
                return self.send(200, {"source": src, "lines": tail(p, min(int(qs.get("lines", 200)), 1000)) if p else []})
            if path == "/api/riscv/job":
                jid = int(qs.get("id", "0") or 0)
                st, j, _ = lab("GET", "/jobs/%d" % jid)
                st2, lg, _ = lab("GET", "/jobs/%d/log" % jid)
                return self.send(200 if st == 200 else 404, {"job": j if st == 200 else None, "log": (lg or {}).get("lines", []) if st2 == 200 else []})
            if path == "/api/audit":
                ok, n = audit_verify()
                p = os.path.join(STATE, "control-audit.jsonl")
                recent = [json.loads(l)["event"] for l in open(p).read().splitlines()[-50:]] if os.path.exists(p) else []
                return self.send(200, {"chain_ok": ok, "events": n, "recent": recent})
            return self.send(404, {"error": "not found"})
        b = self.body()
        if path == "/api/logout":
            with LOCK:
                for k in [k for k, v in SESSIONS.items() if v["user"] == who]:
                    SESSIONS.pop(k, None)
            return self.send(200, {"ok": True})
        if path == "/api/models/pull":
            name = str(b.get("name", ""))
            if not name or len(name) > 100:
                return self.send(400, {"error": "model name needed"})
            audit(who, "model-pull", {"model": name})
            rid = jobs.start(db, "model-pull", who, lambda: jobs.pull_model(OLLAMA, name))
            return self.send(202, {"run": rid})
        if path == "/api/models/delete":
            name = str(b.get("name", ""))
            st, body, _ = call("DELETE", OLLAMA + "/api/delete", {"model": name})
            audit(who, "model-delete", {"model": name, "status": st})
            return self.send(200 if st == 200 else 400, {"ok": st == 200})
        if path == "/api/models/default":
            name = str(b.get("name", ""))
            if name not in [m["name"] for m in models_view()["models"]]:
                return self.send(400, {"error": "model is not installed"})
            set_setting("default_model", name)
            audit(who, "model-default", {"model": name})
            return self.send(200, {"default": name})
        if path == "/api/models/test":
            name = str(b.get("name") or setting("default_model") or "")
            r = model_test(name)
            audit(who, "model-test", {"model": name, "ok": r.get("ok")})
            return self.send(200, r)
        if path == "/api/riscv/run":
            kind = str(b.get("kind", ""))
            ref = str(b.get("ref") or ("master" if kind == "ibex-sim" else "main"))   # Ibex's own default branch is master
            params = {"ref": ref}
            for k in ("random", "config", "repo", "what", "seconds", "mb"):
                if k in b:
                    params[k] = b[k]
            st, r, _ = lab("POST", "/jobs", {"kind": kind, "params": params, "by": who})
            audit(who, "riscv-run", {"kind": kind, "ref": ref, "status": st, "id": (r or {}).get("id") if isinstance(r, dict) else None})
            return self.send(202 if st == 202 else 400, r if isinstance(r, dict) else {"error": "lab unavailable"})
        if path == "/api/riscv/ai":
            task = str(b.get("task", "report"))
            if task not in AI_TASKS:
                return self.send(400, {"error": "unknown task"})
            r = riscv_ai(int(b.get("id", 0) or 0), task)
            audit(who, "riscv-ai", {"id": b.get("id"), "task": task, "ok": r.get("ok"), "model": r.get("model")})
            return self.send(200, r)
        if path == "/api/remote/authorize":
            did = str(b.get("id", ""))
            if not did.isdigit() or len(did) > 12:
                return self.send(400, {"error": "device ID needed"})
            with LOCK:
                pol = remote_policy()
                d = pol["devices"].setdefault(did, {})
                d.update(authorized=bool(b.get("authorized")), name=str(b.get("name") or d.get("name") or "")[:60],
                         role=str(b.get("role") or d.get("role") or "target")[:20], by=who, at=int(time.time()))
                save_remote_policy(pol)
            call("POST", GATE + "/reload", headers={"X-C1-Gate-Token": secret("remote_gate_token")}, timeout=10)
            audit(who, "remote-authorize" if d["authorized"] else "remote-revoke", {"device": did, "name": d["name"], "role": d["role"]})
            return self.send(200, {"ok": True, "device": did, "authorized": d["authorized"]})
        if path == "/api/ws/create":
            body = {k: b[k] for k in ("name", "version", "ram_gb", "cpus", "disk_gb", "user") if k in b}
            body["by"] = who
            st, r, _ = wsm("POST", "/workstations", body, timeout=1900)
            audit(who, "ws-create", {"name": body.get("name"), "status": st})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "workstation manager unavailable"})
        if path.startswith("/api/ws/") and path.rsplit("/", 1)[-1] in ("start", "stop", "restart", "delete", "assign"):
            parts = path.split("/")           # /api/ws/<name>/<action>
            if len(parts) != 5:
                return self.send(404, {"error": "not found"})
            st, r, _ = wsm("POST", "/workstations/%s/%s" % (parts[3], parts[4]), {k: b[k] for k in ("user", "delete_disk") if k in b}, timeout=300)
            audit(who, "ws-" + parts[4], {"name": parts[3], "status": st, "user": b.get("user")})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "workstation manager unavailable"})
        if path == "/api/microvms/create":
            body = {k: b[k] for k in ("name", "vcpus", "mem_mb", "disk_gb", "policy", "start") if k in b}
            body["by"] = who
            st, r, _ = fcm("POST", "/microvms", body, timeout=600)
            audit(who, "microvm-create", {"name": body.get("name"), "status": st, "policy": body.get("policy")})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "microVM manager unavailable"})
        if path.startswith("/api/microvms/") and path.count("/") == 4:
            _, _, _, name, act = path.split("/")
            if act not in ("start", "stop", "restart", "delete", "snapshot", "restore", "policy", "exec", "riscv"):
                return self.send(404, {"error": "not found"})
            body = {k: b[k] for k in ("snapshot", "policy", "command", "timeout", "random", "ref") if k in b}
            body["by"] = who
            st, r, _ = fcm("POST", "/microvms/%s/%s" % (name, act), body, timeout=1200)
            audit(who, "microvm-" + act, {"name": name, "status": st, "command": str(b.get("command", ""))[:200] if act == "exec" else None})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "microVM manager unavailable"})
        if path.startswith("/api/winhost/"):
            key = path[len("/api/winhost/"):]
            if not WINHOST or key not in WINHOST_ACTIONS:
                return self.send(404, {"error": "not found"})
            b["by"] = who
            st, r, _ = winhost("POST", WINHOST_ACTIONS[key], b, timeout=1800)
            audit(who, "winhost-" + key.replace("/", "-"), {"status": st, "name": b.get("name"), "action": b.get("action")})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "Windows host agent unavailable"})
        if path.startswith("/api/ws/") and path.endswith("/secrets"):
            st, r, _ = wsm("GET", "/workstations/%s/secrets" % path.split("/")[3])
            audit(who, "ws-secrets-viewed", {"name": path.split("/")[3]})
            return self.send(st if st else 502, r if isinstance(r, dict) else {"error": "unavailable"})
        if path == "/api/jobs/run":
            name = str(b.get("name", ""))
            if name not in jobs.JOBS:
                return self.send(400, {"error": "unknown job"})
            audit(who, "job-run", {"job": name})
            rid = jobs.start(db, name, who, lambda: jobs.JOBS[name]["fn"]())
            return self.send(202, {"run": rid})
        return self.send(404, {"error": "not found"})


def main():
    os.makedirs(STATE, exist_ok=True)
    jobs.start_scheduler(db)
    port = int(ENV("C1_PORT", "8080"))
    srv = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("CreatorOne Control on port", port, flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
