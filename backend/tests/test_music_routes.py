"""Music Studio API: sign-in required, per-user projects, jobs, library, edit, files. Run: python3 tests/test_music_routes.py"""
import os, sys, tempfile, time, shutil, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["CREATORONE_MUSIC_ROOT"] = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ecosystem.common import current_user
from routes import music_routes as M
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
app = FastAPI(); app.include_router(M.router); c = TestClient(app)
check("signed-out request refused", c.get("/api/music/library/p1").status_code == 401)
who = {"id": "u1"}; app.dependency_overrides[current_user] = lambda: who
check("bad project name refused", c.get("/api/music/library/..%2Fx").status_code in (400, 404))
r = c.get("/api/music/library/p1"); check("empty library", r.status_code == 200 and r.json()["tracks"] == {})
src = os.environ.get("TEST_MUSIC_FILE")
if src:
    ms = M._studio(who, "p1"); dst = os.path.join(ms.dir, "t1.wav"); shutil.copyfile(src, dst); ms.d["tracks"]["t1"] = {"req": {"caption": "x"}, "file": dst}; ms._save()
    r = c.post("/api/music/edit", json={"project": "p1", "track": "t1", "steps": [["trim", 0, 5]]}); check("edit through the API", r.status_code == 200 and r.json()["track"] == "t1_edit1")
    check("audio file served to its owner", c.get("/api/music/file/p1/t1_edit1").status_code == 200)
    who["id"] = "u2"; check("another user cannot see it", c.get("/api/music/file/p1/t1").status_code == 404); who["id"] = "u1"
r = c.post("/api/music/generate", json={"project": "p1", "caption": "x", "seconds": 1}); check("invalid length refused", r.status_code == 422)
if os.path.isfile(os.path.join(os.environ.get("ACESTEP_ROOT", "/dev/shm/ace15"), "checkpoints/acestep-v15-turbo/q8/index.json")):
    j = c.post("/api/music/score", json={"project": "p1", "scenes": [{"id": "s1", "emotion": "tense", "seconds": 6}]}).json()["job"]
    while (s := c.get("/api/music/jobs/" + j).json())["state"] == "running": time.sleep(5)
    check("VISTA-style score job through the API", s["state"] == "done" and s["result"]["cues"][0]["status"] == "ok")
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
