"""A finished 3D model goes from 3D Generation to OmniRender Lite as a render job, for its owner only,
and OmniRender's 3D-model engine draws just the frames each render machine asks for.

Real server.py routes with an in-memory MongoDB stand-in. Run:
    python -m pytest -q tests/test_3d_to_omnirender.py
The engine test needs Blender (bpy, or BPY_DIR) and is skipped without it."""
import os
import secrets
import subprocess
import sys
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "omni3d_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
import db as _dbmod  # noqa: E402
import creatorone_3d_generation.router as gen_router  # noqa: E402
from creatorone_3d_generation.runtime import geometry  # noqa: E402
from creatorone_3d_generation.runtime.core import Runtime  # noqa: E402


def _glb(path):
    import trimesh
    m = trimesh.creation.box(extents=(0.6, 0.4, 1.0)); m.visual.vertex_colors = np.tile([200, 60, 40, 255], (len(m.vertices), 1)).astype(np.uint8)
    geometry.export(m, path); return path


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    _dbmod.get_db = lambda: server.db
    d = tmp_path_factory.mktemp("rt")
    rt = Runtime(str(d))
    gen_router.get_runtime = lambda: rt
    os.environ["OMNIRENDER_STORE"] = str(tmp_path_factory.mktemp("omni"))
    with TestClient(server.app) as c:
        c.rt = rt; c.dir = d
        yield c


def _creator(app):
    r = TestClient(server.app).post("/api/auth/register", json={"email": f"c{secrets.token_hex(4)}@example.com", "password": "correct-horse-1", "role": "creator"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user"]


def _finished_job(app, owner):
    jid = "job" + secrets.token_hex(6); work = os.path.join(str(app.dir), jid); os.makedirs(work)
    p = _glb(os.path.join(work, "asset.glb"))
    app.rt.jobs[jid] = {"job_id": jid, "owner": owner, "project_id": "p", "task": "image_to_asset", "provider": "object_from_picture",
                        "status": "completed", "progress": 1.0, "message": "done", "error": None, "metadata": {}, "created_at": time.time(),
                        "started_at": time.time(), "finished_at": time.time(), "options": {}, "inputs": [], "prompt": "",
                        "artifacts": [{"type": "glb", "name": "asset.glb", "path": p, "role": "asset"}]}
    return jid


def test_owner_sends_the_model_to_omnirender_lite(app):
    a_h, a = _account = _creator(app)
    b_h, _ = _creator(app)
    jid = _finished_job(app, a["id"])
    assert app.post(f"/api/creatorone/3d-generation/jobs/{jid}/omnirender", json={"frames": 24}, headers=b_h).status_code == 404
    r = app.post(f"/api/creatorone/3d-generation/jobs/{jid}/omnirender", json={"frames": 24, "move": "orbit"}, headers=a_h)
    assert r.status_code == 200, r.text
    j = r.json()["omnirender_job"]
    assert j["frames"] == 24 and r.json()["model_file"] == "asset.glb"
    stored = app.portal.call(server.db.omnirender_jobs.find_one, {"id": j["id"]})
    assert stored["engine"] == "model_shot" and stored["owner"] == a["id"] and stored["scenes"][0]["move"] == "orbit"
    seen = app.get(f"/api/omnirender/lite/jobs/{j['id']}", headers=a_h)
    assert seen.status_code == 200 and seen.json()["state"] == "queued"
    assert app.get(f"/api/omnirender/lite/jobs/{j['id']}", headers=b_h).status_code == 404


def test_omnirender_refuses_a_model_that_is_not_glb(app):
    a_h, _ = _creator(app)
    r = app.post("/api/omnirender/lite/assets/model", content=b"not a model at all", headers=a_h)
    assert r.status_code == 422


def _blender_ok():
    code = "import os,sys; d=os.environ.get('BPY_DIR'); d and sys.path.insert(0,d); import bpy"
    return subprocess.run([sys.executable, "-c", code], capture_output=True).returncode == 0


@pytest.mark.skipif(not _blender_ok(), reason="needs Blender (bpy, or BPY_DIR)")
def test_model_engine_draws_only_the_frames_asked_for(tmp_path):
    from omnirender.engines import ENGINES
    data = open(_glb(str(tmp_path / "m.glb")), "rb").read()
    got = {}
    ENGINES["model_shot"].render({"model": "m", "frames": 10, "move": "orbit"}, {"width": 320, "height": 180, "samples": 2},
                                 {"m": data}, [2, 3, 7], lambda i, im: got.__setitem__(i, im), lambda: False)
    assert sorted(got) == [2, 3, 7]
    assert all(im.shape == (180, 320, 3) and im.dtype == np.uint8 for im in got.values())
    assert np.abs(got[2].astype(int) - got[7]).mean() > 1          # the camera really moved between frames
    assert (np.abs(got[2].astype(int) - [66, 80, 70]).sum(2) < 30).mean() > .2   # 3D Studio's backdrop, not black


@pytest.mark.skipif(not _blender_ok(), reason="needs Blender (bpy, or BPY_DIR)")
def test_set_is_filmed_from_where_the_picture_was_taken(tmp_path):
    """A set from one picture (camera at the origin looking along +y) is filmed from inside: the first frame is the
    picture's own view, in its own colours, and nothing is left black."""
    import trimesh
    from omnirender.engines import ENGINES
    wall = trimesh.creation.box(extents=(8, 0.1, 5)); wall.apply_translation((0, 4, 0))
    wall.visual.vertex_colors = np.tile([40, 150, 60, 255], (len(wall.vertices), 1)).astype(np.uint8)
    geometry.export(wall, str(tmp_path / "set.glb"))
    got = {}
    ENGINES["model_shot"].render({"model": "m", "frames": 10, "move": "set_push", "fov": 60}, {"width": 320, "height": 180, "samples": 2},
                                 {"m": open(tmp_path / "set.glb", "rb").read()}, [0, 9], lambda i, im: got.__setitem__(i, im), lambda: False)
    f = got[0].reshape(-1, 3).astype(int)
    assert (f.sum(1) < 15).mean() < 0.01                       # no black left
    assert np.abs(np.median(f, 0) - [40, 150, 60]).max() < 25   # the wall's own colour, unlit
