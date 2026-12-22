"""
Tests for /api/longform (routes/longform_routes.py + creatorone_runtime). Uses the TEST-ONLY stand-in generator
(ffmpeg placeholder footage, not the CreatorOne Video Model) and a real ffmpeg. Auth is stubbed with two users.
Run:  python tests/test_longform_api.py      (needs fastapi, httpx, python-multipart, numpy, ffmpeg)
"""
import os, subprocess, sys, tempfile, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from fastapi import Depends, FastAPI, Header
from fastapi.testclient import TestClient
from pydantic import BaseModel

class User(BaseModel):
    id: str

def get_current_user(x_test_user: str = Header("alice")):
    return User(id=x_test_user)

sys.modules["auth"] = types.SimpleNamespace(User=User, get_current_user=get_current_user)
os.environ["LONGFORM_DIR"] = tempfile.mkdtemp(prefix="longform-test-")
os.environ.pop("CREATORONE_GENERATOR_CMD", None); os.environ.pop("CREATORONE_GENERATOR_URL", None)
os.environ.pop("CREATORONE_RUNTIME_GENERATOR", None)
import routes.longform_routes as LF  # noqa: E402

app = FastAPI(); app.include_router(LF.router)
c = TestClient(app)
results = []
def check(name, ok, detail=""):
    results.append(ok); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)

def wait(jid, user="alice", timeout=1800):
    t = time.time()
    while time.time() - t < timeout:
        j = c.get(f"/api/longform/jobs/{jid}", headers={"x-test-user": user}).json()
        if j.get("state") in ("completed", "failed"):
            return j
        time.sleep(1)
    return {"state": "timeout"}

f = c.get("/api/longform/formats").json()["formats"]
check("5 runtime formats listed", [x["id"] for x in f] == ["micro_episode", "half_hour_episode", "one_hour_episode", "short_film", "feature_film"])
check("micro episode over 10 min refused", c.post("/api/longform/projects", json={"title": "x", "format": "micro_episode", "minutes": 12}).status_code == 400)
check("feature under 80 min refused", c.post("/api/longform/projects", json={"title": "x", "format": "feature_film", "minutes": 70}).status_code == 400)
r = c.post("/api/longform/projects", json={"title": "Hour", "format": "one_hour_episode", "minutes": 60}).json()
check("60-min episode planned as 6 micro-length segments", len(r["segments"]) == 6 and r["planned_seconds"] == 3600.0, r)
r = c.post("/api/longform/projects", json={"title": "Feature", "format": "feature_film", "minutes": 140}).json()
check("140-min feature planned past 20 segments (no 90-min cap)", len(r["segments"]) == 20 and r["planned_seconds"] == 8400.0, len(r["segments"]))
r = c.post("/api/longform/projects", json={"title": "Old preset", "format": "full_movie"}).json()
check("old Movie Mode name full_movie maps to the feature standard", r["format"] == "feature_film" and r["target_seconds"] == 5400.0, r.get("format"))

p = c.post("/api/longform/projects", json={"title": "Micro", "format": "micro_episode", "width": 320, "height": 180, "fps": 24,
                                          "bible": {"characters": {"A": {"name": "A"}}},
                                          "beats": [{"title": "Pilot", "summary": "Test.", "scenes": [{"scene_id": "SC1", "characters": ["A"]}]}]}).json()
pid = p["project_id"]
check("generate without a generator configured gives 503 with the setting to fix", c.post(f"/api/longform/projects/{pid}/generate").status_code == 503)
os.environ["CREATORONE_RUNTIME_GENERATOR"] = "standin"
j = wait(c.post(f"/api/longform/projects/{pid}/generate").json()["job_id"])
check("generate + render job completes", j["state"] == "completed", j.get("error"))
check("other user cannot see the project", c.get(f"/api/longform/projects/{pid}", headers={"x-test-user": "bob"}).status_code == 404)
e = wait(c.post(f"/api/longform/projects/{pid}/export").json()["job_id"])["result"]
check("export runs the full 10:00 frame-exact", e["status"] == "PASS" and e["duration"] == 600.0 and e["video_frames"] == 14400, e)
seg1 = c.get(f"/api/longform/projects/{pid}").json()["segments"][0]
j = wait(c.post(f"/api/longform/projects/{pid}/segments/S01/regenerate", json={"shots": ["S01-SH005"]}).json()["job_id"])
check("one shot regenerated, segment re-made", j["state"] == "completed" and j["result"]["shots"] == 1 and j["result"]["version"] == 2, j)
# an edited version of the segment (e.g. graded in Cinema Studios) replaces it
tmp = tempfile.mkdtemp(); src = os.path.join(os.environ["LONGFORM_DIR"], "alice", pid, "segments", "S01.v2.mp4")
edited = os.path.join(tmp, "graded.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", "eq=saturation=0.6", "-c:a", "copy", edited], check=True)
with open(edited, "rb") as fh:
    j = wait(c.post(f"/api/longform/projects/{pid}/segments/S01/replace", files={"file": ("graded.mp4", fh, "video/mp4")}).json()["job_id"])
check("edited segment file accepted as version 3", j["state"] == "completed" and j["result"]["version"] == 3, j)
short = os.path.join(tmp, "short.mp4")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-t", "300", "-c", "copy", short], check=True)
with open(short, "rb") as fh:
    j = wait(c.post(f"/api/longform/projects/{pid}/segments/S01/replace", files={"file": ("short.mp4", fh, "video/mp4")}).json()["job_id"])
check("edited file of the wrong length refused (runtime protected)", j["state"] == "failed" and "planned" in j.get("error", ""), j)
e = wait(c.post(f"/api/longform/projects/{pid}/export").json()["job_id"])["result"]
check("second export PASS with segment version 3", e["status"] == "PASS" and e["segment_versions"] == {"S01": 3}, e)
q = wait(c.post(f"/api/longform/projects/{pid}/qc").json()["job_id"])
check("VideoAgent QC runs", q["state"] == "completed" and q["result"]["status"] in ("PASS", "FLAG"), q.get("error"))
d = c.get(f"/api/longform/projects/{pid}/exports/latest")
check("latest export downloads", d.status_code == 200 and len(d.content) > 1_000_000, d.status_code)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
