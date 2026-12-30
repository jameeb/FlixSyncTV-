"""Who may call what: Studio projects, admin-only actions, placeholder users, 3D generation.

Real server.py routes with an in-memory MongoDB stand-in. Run:
    python -m pytest -q tests/test_route_guards.py
"""
import io
import os
import secrets
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "guards_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ["CREATORONE_3D_DATA"] = os.path.join("/tmp", "c1_3d_guard_" + secrets.token_hex(4))

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
import db as _dbmod  # noqa: E402
from security import session_auth as sa  # noqa: E402


@pytest.fixture(scope="module")
def app():
    # In a deployment every router reaches the same MongoDB. The in-memory stand-in gives each
    # client its own store, so point the shared `db` helper at the server's handle.
    _dbmod.get_db = lambda: server.db
    with TestClient(server.app) as c:
        yield c


def _account(app, role="creator"):
    email = f"{role}{secrets.token_hex(4)}@example.com"
    c = TestClient(server.app)
    if role == "admin":
        doc = server.User(email=email, role="admin").model_dump()
        doc["password_hash"] = server.pwd_context.hash("admin-pass-123")
        doc["created_at"] = doc["created_at"].isoformat()
        app.portal.call(server.db.users.insert_one, doc)
        r = c.post("/api/auth/login", json={"email": email, "password": "admin-pass-123"})
    else:
        r = c.post("/api/auth/register", json={"email": email, "password": "correct-horse-1", "role": role})
    assert r.status_code == 200, r.text
    tok = r.json()["access_token"]
    return {"Authorization": f"Bearer {tok}"}, r.json()["user"]


# ------------------------------------------------------------------ Studio projects

def test_studio_projects_belong_to_their_owner(app):
    a_h, a = _account(app)
    b_h, b = _account(app)
    anon = TestClient(server.app)
    body = {"owner_id": a["id"], "project_name": "Mine"}
    assert anon.post("/api/studio/projects", json=body).status_code == 401
    assert app.post("/api/studio/projects", json=body, headers=b_h).status_code == 403  # B cannot save as A
    r = app.post("/api/studio/projects", json=body, headers=a_h)
    assert r.status_code == 200, r.text
    pid = r.json()["project_id"]
    assert app.get(f"/api/studio/projects/{pid}", headers=a_h).status_code == 200
    for call in (lambda h: app.get(f"/api/studio/projects/{pid}", headers=h),
                 lambda h: app.put(f"/api/studio/projects/{pid}", json={**body, "owner_id": b["id"]}, headers=h),
                 lambda h: app.delete(f"/api/studio/projects/{pid}", headers=h)):
        assert call(b_h).status_code in (403, 404)
    assert app.get(f"/api/studio/projects?owner_id={a['id']}", headers=b_h).status_code == 403
    assert app.get("/api/studio/projects", headers=b_h).json()["count"] == 0
    assert app.get("/api/studio/projects", headers=a_h).json()["count"] == 1
    assert anon.get(f"/api/studio/projects/{pid}").status_code == 401


# ------------------------------------------------------------------ admin-only actions

ADMIN_ONLY = [
    ("put", "/api/storage/config", {"provider": "local"}),
    ("post", "/api/storage/test", None),
    ("post", "/api/security/enforcement/action", {"user_id": "x", "action": "warn", "reason": "r"}),
    ("post", "/api/security/enforcement/appeal/resolve", {"appeal_id": "x", "decision": "approved"}),
    ("post", "/api/security/alerts/abc/resolve", None),
    ("post", "/api/moderation/review-flag", {"flag_id": "x", "action": "dismiss"}),
    ("delete", "/api/monetization/subscribers/abc", None),
    ("post", "/api/gpu/rotation/week/reset", None),
    ("post", "/api/gpu/rotation/kaggle/kernel/push", {}),
]


@pytest.mark.parametrize("method,path,body", ADMIN_ONLY)
def test_admin_only_actions(app, method, path, body):
    creator_h, _ = _account(app)
    admin_h, _ = _account(app, "admin")
    anon = TestClient(server.app)
    send = lambda c, h=None: getattr(c, method)(path, **({"json": body} if body is not None else {}), headers=h or {})
    assert send(anon).status_code == 401
    assert send(app, creator_h).status_code == 403
    # past the gate the handler may need services this test does not run (real MongoDB, Kaggle);
    # only the gate is under test here
    loose = TestClient(server.app, raise_server_exceptions=False)
    assert send(loose, admin_h).status_code not in (401, 403)


# ------------------------------------------------------------------ the person comes from the sign-in

def test_placeholder_users_are_gone(app):
    anon = TestClient(server.app)
    assert anon.post("/api/content/passcode/set", json={"content_id": "c", "passcode": "Abcd1234!"}).status_code == 401
    assert anon.post("/api/export/purchase", json={"pack_id": "p"}).status_code == 401
    assert anon.put("/api/content-policy/licensing/update", json={}).status_code in (401, 422)
    # the query string can no longer choose who you are
    assert anon.post("/api/content/passcode/set?user_id=someone", json={"content_id": "c", "passcode": "Abcd1234!"}).status_code == 401


# ------------------------------------------------------------------ 3D generation API

def _png(w=64, h=64):
    import numpy as np, cv2
    im = np.full((h, w, 3), 255, np.uint8); cv2.circle(im, (w // 2, h // 2), w // 4, (20, 90, 200), -1)
    return cv2.imencode(".png", im)[1].tobytes()


def test_3d_generation_is_private_and_checked(app):
    a_h, a = _account(app)
    b_h, _ = _account(app)
    viewer_h, _ = _account(app, "viewer")
    pid = app.post("/api/creator/projects", json={"title": "T", "description": "d"}, headers=a_h).json()["id"]
    assert TestClient(server.app).get("/api/creatorone/3d-generation/capabilities").status_code == 401
    assert app.get("/api/creatorone/3d-generation/capabilities", headers=viewer_h).status_code == 403
    caps = app.get("/api/creatorone/3d-generation/capabilities", headers=a_h).json()
    assert {x["id"] for x in caps["local"]} >= {"object_from_picture", "depth_world", "scene_from_video"}
    assert all("decision" in e and "code_license" in e for e in caps["external"])
    up = lambda h, project, name="ref.png", data=None: app.post(
        "/api/creatorone/3d-generation/references", headers=h, data={"project_id": project},
        files={"file": (name, io.BytesIO(data if data is not None else _png()), "image/png")})
    assert up(b_h, pid).status_code == 404                      # not B's project
    assert up(a_h, pid, "x.exe").status_code == 415             # wrong type
    assert up(a_h, pid, "fake.png", b"GIF89a" + b"0" * 64).status_code == 415  # contents do not match
    ref = up(a_h, pid)
    assert ref.status_code == 200 and ref.json()["visibility"] == "private"
    rid = ref.json()["id"]
    job = {"project_id": pid, "task": "video_to_scene", "reference_ids": [rid]}
    assert app.post("/api/creatorone/3d-generation/jobs", json=job, headers=b_h).status_code == 404
    assert app.post("/api/creatorone/3d-generation/jobs", json={**job, "options": {"image_path": "/etc/passwd"}}, headers=a_h).status_code == 422
    assert app.post("/api/creatorone/3d-generation/jobs", json={**job, "task": "magic"}, headers=a_h).status_code == 422
    r = app.post("/api/creatorone/3d-generation/jobs", json=job, headers=a_h)
    assert r.status_code == 200, r.text
    jid = r.json()["job_id"]
    assert app.get(f"/api/creatorone/3d-generation/jobs/{jid}", headers=b_h).status_code == 404
    assert app.get(f"/api/creatorone/3d-generation/jobs/{jid}", headers=a_h).status_code == 200
    from creatorone_3d_generation.runtime import get_runtime
    done = get_runtime().wait(jid, 120)
    assert done["status"] == "failed" and "3 pictures" in (done["error"] or "")  # one still picture is not a video
