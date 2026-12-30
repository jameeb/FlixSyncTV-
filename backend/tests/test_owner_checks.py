"""People can only change what is theirs: onboarding films, workflows, pipelines, live streams,
casts and export jobs. Admin-only site settings stay admin-only.

Real server.py routes with an in-memory MongoDB stand-in. Run:
    python -m pytest -q tests/test_owner_checks.py
"""
import os
import secrets
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "owner_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
import db as _dbmod  # noqa: E402
from routes import workflow_routes  # noqa: E402


@pytest.fixture(scope="module")
def app():
    _dbmod.get_db = lambda: server.db
    with TestClient(server.app, raise_server_exceptions=False) as c:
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
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["user"]


def test_onboarding_is_for_your_own_account_and_films(app):
    a_h, a = _account(app)
    b_h, b = _account(app)
    assert app.post("/api/onboarding/profile", json={"user_id": a["id"], "creator_type": "indie_film"}, headers=b_h).status_code == 403
    assert app.post("/api/onboarding/profile/%s/complete" % a["id"], headers=b_h).status_code == 403
    assert app.post("/api/onboarding/film/upload", json={"creator_id": a["id"], "title": "A film"}, headers=b_h).status_code == 403
    assert app.post("/api/onboarding/profile", json={"user_id": a["id"], "creator_type": "indie_film"}, headers=a_h).status_code == 200
    r = app.post("/api/onboarding/film/upload", json={"creator_id": a["id"], "title": "A film"}, headers=a_h)
    assert r.status_code == 200, r.text
    uid = r.json()["upload_id"]
    for path in ("analyze", "trailer", "highlights", "metadata"):
        assert app.post(f"/api/onboarding/film/{uid}/{path}", headers=b_h).status_code == 404, path
    assert app.post(f"/api/onboarding/film/{uid}/publish", json={"upload_id": uid, "destination": "flixsynctv"},
                    headers=b_h).status_code == 404
    assert app.post(f"/api/onboarding/film/{uid}/analyze", headers=a_h).status_code != 404


def test_workflows_belong_to_the_project_owner(app):
    a_h, a = _account(app)
    b_h, b = _account(app)
    _c_h, _ = _account(app)
    app.portal.call(workflow_routes._db.projects.insert_one, {"id": "wp-" + a["id"], "creator_id": a["id"]})
    body = {"project_id": "wp-" + a["id"], "workflow_type": "movie", "title": "Mine"}
    assert app.post("/api/workflow/create", json=body, headers=b_h).status_code == 404
    r = app.post("/api/workflow/create", json=body, headers=a_h)
    assert r.status_code == 200, r.text
    wid = r.json()["id"]
    assert app.post(f"/api/workflow/{wid}/next-stage", json={}, headers=b_h).status_code == 404
    assert app.post(f"/api/workflow/{wid}/go-to-stage/concept", headers=b_h).status_code == 404
    assert app.get(f"/api/workflow/{wid}/all-assets", headers=b_h).status_code == 404
    assert app.get(f"/api/workflow/project/wp-{a['id']}", headers=b_h).status_code == 404
    assert app.get(f"/api/workflow/project/wp-{a['id']}", headers=a_h).status_code == 200
    assert app.get(f"/api/workflow/my-workflows?creator_id={a['id']}", headers=b_h).status_code == 403
    assert len(app.get("/api/workflow/my-workflows", headers=a_h).json()) == 1
    assert app.get("/api/workflow/pending-reviews", headers=b_h).status_code == 403
    assert app.post(f"/api/workflow/{wid}/next-stage", json={}, headers=a_h).status_code == 200


def test_pipelines_belong_to_who_made_them(app):
    a_h, a = _account(app)
    b_h, b = _account(app)
    body = {"name": "two steps", "steps": [{"model_name": "LTX Studio", "parameters": {}}]}
    r = app.post("/api/pipeline/create", json=body, headers=a_h)
    assert r.status_code == 200, r.text
    pid = r.json()["pipeline_id"]
    assert app.post(f"/api/pipeline/start/{pid}", headers=b_h).status_code == 404
    assert app.get(f"/api/pipeline/status/{pid}", headers=b_h).status_code == 404
    assert app.delete(f"/api/pipeline/delete/{pid}", headers=b_h).status_code == 404
    assert pid not in [p["pipeline_id"] for p in app.get("/api/pipeline/list", headers=b_h).json()["pipelines"]]
    assert app.get(f"/api/pipeline/list?created_by={a['id']}", headers=b_h).status_code == 403
    assert pid in [p["pipeline_id"] for p in app.get("/api/pipeline/list", headers=a_h).json()["pipelines"]]


def test_stream_keys_are_only_for_the_streams_owner(app):
    a_h, a = _account(app)
    b_h, b = _account(app)
    v_h, _ = _account(app, role="viewer")
    assert app.post("/api/live/streams", json={"title": "x"}, headers=v_h).status_code == 403   # viewers do not stream
    r = app.post("/api/live/streams", json={"title": "Live"}, headers=a_h)
    assert r.status_code == 200, r.text
    s = r.json()
    assert s["creator_id"] == a["id"] and s["stream_key"]
    anon = TestClient(server.app)
    seen = {x["id"]: x for x in anon.get("/api/live/streams").json()}
    assert seen[s["id"]]["stream_key"] is None and seen[s["id"]]["rtmp_ingest_url"] is None
    assert app.get(f"/api/live/streams/{s['id']}", headers=b_h).json()["stream_key"] is None
    assert app.get(f"/api/live/streams/{s['id']}", headers=a_h).json()["stream_key"] == s["stream_key"]
    assert app.post(f"/api/live/streams/{s['id']}/start", headers=b_h).status_code == 404
    assert app.post(f"/api/live/streams/{s['id']}/end", headers=b_h).status_code == 404
    assert app.post(f"/api/live/streams/{s['id']}/start", headers=a_h).status_code == 200


def test_director_controls_are_for_who_cast_it(app):
    a_h, _ = _account(app)
    b_h, _ = _account(app)
    r = app.post("/api/casting/cast-project", json={"script_text": "JOHN walks in. MARY looks up.", "project_id": "p1"}, headers=a_h)
    assert r.status_code == 200, r.text
    cid = r.json()["cast_id"]
    assert app.post(f"/api/casting/director/approve/{cid}", headers=b_h).status_code == 404
    assert app.post(f"/api/casting/director/approve/{cid}", headers=a_h).status_code == 200


def test_site_settings_and_unbuilt_actions(app):
    c_h, _ = _account(app)
    adm_h, _ = _account(app, role="admin")
    assert app.put("/api/director/nodes/anything", json={"endpoint": ""}, headers=c_h).status_code == 403
    assert app.put("/api/director/nodes/anything", json={"endpoint": ""}, headers=adm_h).status_code == 404  # admin passes; unknown stage
    assert app.delete("/api/monetization/subscribers/x", headers=adm_h).status_code == 501
