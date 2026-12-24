"""Restore the platform from a backup folder made by the backup job.

Run with the stack stopped except PostgreSQL, from the control image as root,
with Gitea's, Ollama's and the asset store's volumes mounted read-write
(scripts/restore.sh does this). Then start everything and run --finish to load
the Qdrant snapshots once Qdrant is up.
"""
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request

from .jobs import _secret, sha256_file, sh, verify_backup


def files(bdir):
    r = verify_backup(bdir)
    if not r["ok"]:
        raise SystemExit("backup does not verify, refusing to restore: %s" % r)
    env = dict(os.environ, PGPASSWORD=_secret("postgres_password"))
    sh(["pg_restore", "-h", "postgres", "-U", "gitea", "-d", "gitea", "--clean", "--if-exists", "--no-owner", os.path.join(bdir, "gitea.pgdump")], env=env)
    g = "/gitea-data"
    os.makedirs(os.path.join(g, "gitea", "conf"), exist_ok=True)
    shutil.copy2(os.path.join(bdir, "app.ini"), os.path.join(g, "gitea", "conf", "app.ini"))
    pol = os.path.join(g, "gitea", "conf", "c1-policy.json")
    man = json.load(open(os.path.join(bdir, "MANIFEST.json")))
    for name in man["refs"]:
        owner, repo = name.split("__", 1)
        dst = os.path.join(g, "git", "repositories", owner, repo)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        b = os.path.join(bdir, "repos", name + ".bundle")
        if os.path.exists(b):
            sh(["git", "clone", "--mirror", "-q", b, dst])
            sh(["git", "-C", dst, "remote", "remove", "origin"])
        else:
            sh(["git", "init", "--bare", "-q", dst])
    if os.path.exists(os.path.join(bdir, "lfs.tar")):
        shutil.rmtree(os.path.join(g, "lfs"), ignore_errors=True)
        with tarfile.open(os.path.join(bdir, "lfs.tar")) as t:
            t.extractall(g, filter="data")
    subprocess.run(["chown", "-R", "1000:1000", g], check=True)
    # models
    m = "/ollama-data/models"
    os.makedirs(os.path.join(m, "blobs"), exist_ok=True)
    if os.path.isdir(os.path.join(bdir, "ollama-manifests")):
        shutil.rmtree(os.path.join(m, "manifests"), ignore_errors=True)
        shutil.copytree(os.path.join(bdir, "ollama-manifests"), os.path.join(m, "manifests"))
        store = os.path.join(os.path.dirname(bdir), "_model-blobs")
        for b in os.listdir(store):
            dst = os.path.join(m, "blobs", b)
            if not os.path.exists(dst):
                shutil.copy2(os.path.join(store, b), dst)
    # assets
    if os.path.exists(os.path.join(bdir, "assets-manifest.jsonl")):
        a = "/assets"
        shutil.copy2(os.path.join(bdir, "assets-manifest.jsonl"), os.path.join(a, "manifest.jsonl"))
        src = os.path.join(os.path.dirname(bdir), "_asset-objects")
        for dp, _, fs in os.walk(src):
            for fn in fs:
                dst = os.path.join(a, "objects", fn[:2], fn)
                if not os.path.exists(dst):
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(os.path.join(dp, fn), dst)
                    os.chmod(dst, 0o444)
        subprocess.run(["chown", "-R", "1000:1000", a], check=True)
    if os.path.isdir(os.path.join(bdir, "control")):
        for fn in os.listdir(os.path.join(bdir, "control")):
            shutil.copy2(os.path.join(bdir, "control", fn), os.path.join("/state", fn))
        subprocess.run(["chown", "-R", "1000:1000", "/state"], check=True)
    rem = os.path.join(bdir, "remote")
    if os.path.isdir(rem) and os.path.isdir("/remote-data"):
        for fn, d in (("id_ed25519", "/remote-data"), ("id_ed25519.pub", "/remote-data"), ("db_v2.sqlite3", "/remote-data"),
                      ("authorized.json", "/remote-policy"), ("sessions.jsonl", "/remote-logs")):
            if os.path.exists(os.path.join(rem, fn)) and os.path.isdir(d):
                for old in (fn + "-wal", fn + "-shm"):
                    if os.path.exists(os.path.join(d, old)):
                        os.remove(os.path.join(d, old))
                shutil.copy2(os.path.join(rem, fn), os.path.join(d, fn))
        for d in ("/remote-data", "/remote-policy", "/remote-logs"):
            if os.path.isdir(d):
                subprocess.run(["chown", "-R", "1000:1000", d], check=True)
        if os.path.exists("/remote-data/id_ed25519"):
            os.chmod("/remote-data/id_ed25519", 0o600)
    print(json.dumps({"restored_repos": len(man["refs"]), "from": man["created"]}))


def finish(bdir):
    qd = os.environ.get("C1_QDRANT_URL", "http://qdrant:6333")
    key = _secret("qdrant_api_key")
    out = {}
    for fn in os.listdir(os.path.join(bdir, "qdrant")):
        col = fn[:-len(".snapshot")]
        data = open(os.path.join(bdir, "qdrant", fn), "rb").read()
        boundary = "c1snapshotboundary"
        body = (b"--" + boundary.encode() + b"\r\nContent-Disposition: form-data; name=\"snapshot\"; filename=\"" + fn.encode() +
                b"\"\r\nContent-Type: application/octet-stream\r\n\r\n" + data + b"\r\n--" + boundary.encode() + b"--\r\n")
        r = urllib.request.Request(qd + "/collections/%s/snapshots/upload?priority=snapshot&wait=true" % col, data=body, method="POST")
        r.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
        r.add_header("api-key", key)
        with urllib.request.urlopen(r, timeout=600) as resp:
            out[col] = resp.status
    print(json.dumps({"qdrant_restored": out}))


if __name__ == "__main__":
    {"files": files, "finish": finish}[sys.argv[1]](sys.argv[2])
