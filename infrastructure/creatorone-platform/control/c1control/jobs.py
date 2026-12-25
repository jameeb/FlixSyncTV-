"""CreatorOne workflows: our own small scheduler and job runner.

n8n's Sustainable Use License only allows internal business or non-commercial
use, so per CreatorOne's rule (no commercial licence -> build our own) the
platform runs its automation here instead. Each job is a plain Python function;
the schedule is a fixed list (no code from users, no outside calls).
"""
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import threading
import time
import urllib.request

ENV = os.environ.get
BACKUPS = ENV("C1_BACKUPS", "/backups")
GITEA_DATA = ENV("C1_GITEA_DATA", "/gitea-data")          # read-only mount of Gitea's data volume
OLLAMA_DATA = ENV("C1_OLLAMA_DATA", "/ollama-data")       # read-only mount of Ollama's model store
ASSETS = ENV("C1_ASSETS", "/assets")
_LOCK = threading.Lock()


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def sh(cmd, env=None, cwd=None):
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, cwd=cwd)
    if p.returncode != 0:
        raise RuntimeError("%s failed: %s" % (cmd[0], (p.stderr or p.stdout)[-400:]))
    return p.stdout


def _secret(name):
    p = os.path.join(ENV("C1_SECRETS", "/run/secrets"), name)
    return open(p).read().strip() if os.path.exists(p) else ""


def _req(method, url, body=None, headers=None, timeout=120, raw=False):
    r = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, method=method)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        data = resp.read()
        return data if raw else (json.loads(data) if data.strip() else None)


# ------------------------------------------------------------------ backup
def backup_platform():
    """Consistent backup of the whole platform into BACKUPS/<stamp>/ :
    PostgreSQL (Gitea's database) via pg_dump, every Git repo as a bundle,
    Git LFS objects, Qdrant snapshots, Ollama models (content-addressed, so only
    new blobs are copied), the asset store, and a checksum manifest."""
    stamp = datetime.datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    # the newest complete backup: a repo whose branches have not moved since is linked from it, not packed again
    prev, prev_m = None, {}
    for n in sorted((n for n in os.listdir(BACKUPS) if n[:2] == "20"), reverse=True) if os.path.isdir(BACKUPS) else []:
        if os.path.exists(os.path.join(BACKUPS, n, "MANIFEST.json")):
            prev = os.path.join(BACKUPS, n)
            try:
                prev_m = json.load(open(os.path.join(prev, "MANIFEST.json")))
            except ValueError:
                prev, prev_m = None, {}
            break
    reused = {}
    out = os.path.join(BACKUPS, stamp)
    os.makedirs(out)
    t0 = time.time()
    env = dict(os.environ, PGPASSWORD=_secret("postgres_password"))
    sh(["pg_dump", "-h", ENV("C1_PG_HOST", "postgres"), "-U", ENV("C1_PG_USER", "gitea"), "-d", ENV("C1_PG_DB", "gitea"),
        "-Fc", "-f", os.path.join(out, "gitea.pgdump")], env=env)
    repos_root = os.path.join(GITEA_DATA, "git", "repositories")
    refs = {}
    os.makedirs(os.path.join(out, "repos"))
    if os.path.isdir(repos_root):
        for owner in sorted(os.listdir(repos_root)):
            for repo in sorted(os.listdir(os.path.join(repos_root, owner))):
                g = os.path.join(repos_root, owner, repo)
                name = "%s__%s" % (owner, repo)
                lines = sh(["git", "-c", "safe.directory=*", "-C", g, "for-each-ref", "--format=%(objectname) %(refname)"]).strip()
                refs[name] = sorted(lines.splitlines()) if lines else []
                rel = os.path.join("repos", name + ".bundle")
                old = prev_m.get("files", {}).get(rel)
                if lines and prev and old and prev_m.get("refs", {}).get(name) == refs[name] and os.path.exists(os.path.join(prev, rel)):
                    try:
                        os.link(os.path.join(prev, rel), os.path.join(out, rel))
                        reused[rel] = old
                        continue
                    except OSError:
                        pass
                if lines:
                    # bounded memory: packing a large history (e.g. the Ibex copy) must fit the control container
                    sh(["git", "-c", "safe.directory=*", "-c", "pack.windowMemory=64m", "-c", "pack.threads=1", "-c", "pack.deltaCacheSize=32m",
                        "-c", "core.packedGitLimit=128m", "-C", g, "bundle", "create", os.path.join(out, "repos", name + ".bundle"), "--all"])
    lfs = os.path.join(GITEA_DATA, "lfs")
    if os.path.isdir(lfs):
        with tarfile.open(os.path.join(out, "lfs.tar"), "w") as t:
            t.add(lfs, arcname="lfs")
    for f in ("gitea/conf/app.ini",):
        p = os.path.join(GITEA_DATA, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(out, "app.ini"))
    # Qdrant snapshots
    qd = ENV("C1_QDRANT_URL", "http://qdrant:6333").rstrip("/")
    hdr = {"api-key": _secret("qdrant_api_key")}
    os.makedirs(os.path.join(out, "qdrant"))
    cols = _req("GET", qd + "/collections", headers=hdr)["result"]["collections"]
    for c in cols:
        snap = _req("POST", qd + "/collections/%s/snapshots?wait=true" % c["name"], headers=hdr, timeout=600)["result"]["name"]
        data = _req("GET", qd + "/collections/%s/snapshots/%s" % (c["name"], snap), headers=hdr, raw=True, timeout=600)
        open(os.path.join(out, "qdrant", c["name"] + ".snapshot"), "wb").write(data)
        _req("DELETE", qd + "/collections/%s/snapshots/%s" % (c["name"], snap), headers=hdr)
    # Ollama models: manifests per backup, blobs shared and copied once
    mstore = os.path.join(BACKUPS, "_model-blobs")
    os.makedirs(mstore, exist_ok=True)
    mdir = os.path.join(OLLAMA_DATA, "models")
    if os.path.isdir(mdir):
        shutil.copytree(os.path.join(mdir, "manifests"), os.path.join(out, "ollama-manifests"))
        for b in os.listdir(os.path.join(mdir, "blobs")):
            dst = os.path.join(mstore, b)
            if not os.path.exists(dst):
                shutil.copy2(os.path.join(mdir, "blobs", b), dst)
    # asset store: objects shared and copied once, manifest per backup
    if os.path.isdir(ASSETS):
        astore = os.path.join(BACKUPS, "_asset-objects")
        for dp, _, fs in os.walk(os.path.join(ASSETS, "objects")):
            for fn in fs:
                dst = os.path.join(astore, fn[:2], fn)
                if not os.path.exists(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(os.path.join(dp, fn), dst)
        if os.path.exists(os.path.join(ASSETS, "manifest.jsonl")):
            shutil.copy2(os.path.join(ASSETS, "manifest.jsonl"), os.path.join(out, "assets-manifest.jsonl"))
    # control's own state: settings, job history and the dashboard audit chain
    state = ENV("C1_STATE", "/state")
    os.makedirs(os.path.join(out, "control"))
    import sqlite3
    src = sqlite3.connect(os.path.join(state, "control.db"))
    dst = sqlite3.connect(os.path.join(out, "control", "control.db"))
    src.backup(dst)
    dst.close()
    src.close()
    if os.path.exists(os.path.join(state, "control-audit.jsonl")):
        shutil.copy2(os.path.join(state, "control-audit.jsonl"), os.path.join(out, "control", "control-audit.jsonl"))
    # remote access: the server's key pair (so devices keep trusting it), device table,
    # approvals and the session log. The backup folder stays on this machine.
    rem = os.path.join(out, "remote")
    if os.path.isdir("/remote-data"):
        os.makedirs(rem)
        for fn in ("id_ed25519", "id_ed25519.pub"):
            if os.path.exists(os.path.join("/remote-data", fn)):
                shutil.copy2(os.path.join("/remote-data", fn), os.path.join(rem, fn))
        if os.path.exists("/remote-data/db_v2.sqlite3"):
            src = sqlite3.connect("file:/remote-data/db_v2.sqlite3?mode=ro", uri=True)
            dst = sqlite3.connect(os.path.join(rem, "db_v2.sqlite3"))
            try:
                src.backup(dst)
            except sqlite3.Error:
                pass
            dst.close()
            src.close()
        for d, fn in (("/remote-policy", "authorized.json"), ("/remote-logs", "sessions.jsonl")):
            if os.path.exists(os.path.join(d, fn)):
                shutil.copy2(os.path.join(d, fn), os.path.join(rem, fn))
    files = {}
    for dp, _, fs in os.walk(out):
        for fn in fs:
            p = os.path.join(dp, fn)
            rel = os.path.relpath(p, out)
            files[rel] = reused.get(rel) or {"sha256": sha256_file(p), "bytes": os.path.getsize(p)}
    manifest = {"created": stamp, "seconds": round(time.time() - t0, 1), "refs": refs, "files": files, "linked_from_previous": sorted(reused),
                "qdrant": [c["name"] for c in cols]}
    json.dump(manifest, open(os.path.join(out, "MANIFEST.json"), "w"), indent=1, sort_keys=True)
    prune(BACKUPS)
    return {"backup": stamp, "seconds": manifest["seconds"], "repos": len(refs), "files": len(files)}


def verify_backup(path):
    m = json.load(open(os.path.join(path, "MANIFEST.json")))
    bad = [k for k, v in m["files"].items() if not os.path.exists(os.path.join(path, k)) or sha256_file(os.path.join(path, k)) != v["sha256"]]
    blobs_bad = []
    mstore = os.path.join(BACKUPS, "_model-blobs")
    if os.path.isdir(mstore):
        for b in os.listdir(mstore):
            if b.startswith("sha256-") and sha256_file(os.path.join(mstore, b)) != b.split("-", 1)[1]:
                blobs_bad.append(b)
    return {"ok": not bad and not blobs_bad, "bad_files": bad, "bad_model_blobs": blobs_bad}


def latest_backup(root=BACKUPS):
    names = sorted(n for n in os.listdir(root) if n[:2] == "20") if os.path.isdir(root) else []
    return os.path.join(root, names[-1]) if names else None


def verify_latest():
    p = latest_backup()
    if not p:
        raise RuntimeError("no backup yet")
    r = verify_backup(p)
    if not r["ok"]:
        raise RuntimeError("backup check failed: %s" % r)
    return r


def prune(root, keep_daily=7):
    names = sorted(n for n in os.listdir(root) if n[:2] == "20")
    for n in names[:-keep_daily]:
        shutil.rmtree(os.path.join(root, n), ignore_errors=True)


def backup_summary(root):
    p = latest_backup(root)
    if not p:
        return {"latest": None}
    try:
        m = json.load(open(os.path.join(p, "MANIFEST.json")))
        size = sum(v["bytes"] for v in m["files"].values())
        return {"latest": m["created"], "seconds": m["seconds"], "repos": len(m["refs"]), "mb": round(size / 2**20, 1)}
    except Exception:
        return {"latest": os.path.basename(p), "incomplete": True}


# ------------------------------------------------------------------ other jobs
def asset_verify():
    man = os.path.join(ASSETS, "manifest.jsonl")
    if not os.path.exists(man):
        return {"entries": 0}
    latest, bad, seen = {}, [], {}
    for l in open(man):
        e = json.loads(l)
        latest[e["name"]] = e
    for e in latest.values():
        if e["sha256"] not in seen:
            p = os.path.join(ASSETS, "objects", e["sha256"][:2], e["sha256"])
            seen[e["sha256"]] = os.path.exists(p) and sha256_file(p) == e["sha256"]
        if not seen[e["sha256"]]:
            bad.append(e["name"])
    if bad:
        raise RuntimeError("asset check failed for %d files" % len(bad))
    return {"entries": len(latest), "objects": len(seen)}


def pull_model(ollama, name):
    t0 = time.time()
    _req("POST", ollama + "/api/pull", {"model": name, "stream": False}, timeout=3600)
    return {"model": name, "seconds": round(time.time() - t0, 1)}


def index_docs(collection="c1-docs"):
    """Embed the platform's own Markdown docs into Qdrant so CreatorOne tools can
    search them (retrieval only; no agent)."""
    ollama = ENV("C1_OLLAMA_URL", "http://ollama:11434").rstrip("/")
    qd = ENV("C1_QDRANT_URL", "http://qdrant:6333").rstrip("/")
    hdr = {"api-key": _secret("qdrant_api_key")}
    model = ENV("C1_EMBED_MODEL", "nomic-embed-text")
    docs_dir = ENV("C1_DOCS", "/docs")
    chunks = []
    for dp, _, fs in os.walk(docs_dir):
        for fn in sorted(fs):
            if fn.endswith(".md"):
                text = open(os.path.join(dp, fn), errors="ignore").read()
                for i, para in enumerate(p for p in text.split("\n\n") if len(p.strip()) > 40):
                    chunks.append({"file": fn, "n": i, "text": para.strip()[:2000]})
    vecs = _req("POST", ollama + "/api/embed", {"model": model, "input": [c["text"] for c in chunks]}, timeout=1800)["embeddings"]
    try:
        _req("DELETE", qd + "/collections/" + collection, headers=hdr)
    except Exception:
        pass
    _req("PUT", qd + "/collections/" + collection, {"vectors": {"size": len(vecs[0]), "distance": "Cosine"}}, headers=hdr)
    pts = [{"id": i + 1, "vector": v, "payload": c} for i, (v, c) in enumerate(zip(vecs, chunks))]
    for i in range(0, len(pts), 64):
        _req("PUT", qd + "/collections/%s/points?wait=true" % collection, {"points": pts[i:i + 64]}, headers=hdr)
    return {"collection": collection, "chunks": len(pts), "dim": len(vecs[0])}


JOBS = {
    "backup": {"fn": backup_platform, "every": "daily 03:30", "about": "Back up Git, database, vectors, models and assets"},
    "verify-backup": {"fn": verify_latest, "every": "daily 05:00", "about": "Re-check every file in the newest backup"},
    "asset-verify": {"fn": asset_verify, "every": "daily 04:30", "about": "Re-hash the protected asset store"},
    "index-docs": {"fn": index_docs, "every": "manual", "about": "Embed platform docs into the vector store"},
}


# ------------------------------------------------------------------ runner
def start(dbf, name, actor, fn):
    con = dbf()
    cur = con.execute("INSERT INTO runs (job, started, actor) VALUES (?,?,?)", (name, time.time(), actor))
    rid = cur.lastrowid
    con.commit()
    con.close()

    def go():
        ok, detail = 1, None
        try:
            with _LOCK:
                detail = fn()
        except Exception as e:
            ok, detail = 0, {"error": str(e)[:500]}
        con2 = dbf()
        con2.execute("UPDATE runs SET finished=?, ok=?, detail=? WHERE id=?", (time.time(), ok, json.dumps(detail), rid))
        con2.commit()
        con2.close()

    threading.Thread(target=go, daemon=True).start()
    return rid


def recent_runs(dbf, n=30):
    con = dbf()
    rows = con.execute("SELECT id, job, started, finished, ok, actor, detail FROM runs ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    con.close()
    return [{"id": r[0], "job": r[1], "started": r[2], "finished": r[3], "ok": r[4], "actor": r[5],
             "detail": json.loads(r[6]) if r[6] else None} for r in rows]


def list_jobs(dbf):
    runs = recent_runs(dbf, 200)
    out = []
    for name, j in JOBS.items():
        last = next((r for r in runs if r["job"] == name), None)
        out.append({"name": name, "every": j["every"], "about": j["about"], "last": last})
    return out


def start_scheduler(dbf):
    def loop():
        done = set()
        while True:
            now = datetime.datetime.now()
            for name, j in JOBS.items():
                if not j["every"].startswith("daily "):
                    continue
                hh, mm = map(int, j["every"].split()[1].split(":"))
                key = (name, now.date())
                if now.hour == hh and now.minute == mm and key not in done:
                    done.add(key)
                    start(dbf, name, "scheduler", j["fn"])
            time.sleep(20)
    threading.Thread(target=loop, daemon=True).start()
