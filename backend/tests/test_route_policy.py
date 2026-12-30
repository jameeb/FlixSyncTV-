"""Default-deny for changes (security/route_policy.py), through the real server.py.

The first test is the rule itself: every route that changes data either checks permissions
on its own, or is on the reviewed public list, or got the central check. It fails the moment
someone adds an unguarded route. Run: python -m pytest -q tests/test_route_policy.py
"""
import os
import secrets
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "policy_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.routing import APIRoute  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import db as _dbmod  # noqa: E402
import server  # noqa: E402
from security import route_policy as rp  # noqa: E402


@pytest.fixture(scope="module")
def app():
    _dbmod.get_db = lambda: server.db
    with TestClient(server.app, raise_server_exceptions=False) as c:
        yield c


def _account(app, role="creator"):
    email = f"{role}{secrets.token_hex(4)}@example.com"
    if role == "admin":
        doc = server.User(email=email, role="admin").model_dump()
        doc["password_hash"] = server.pwd_context.hash("admin-pass-123")
        doc["created_at"] = doc["created_at"].isoformat()
        app.portal.call(server.db.users.insert_one, doc)
        r = TestClient(server.app).post("/api/auth/login", json={"email": email, "password": "admin-pass-123"})
    else:
        r = TestClient(server.app).post("/api/auth/register", json={"email": email, "password": "correct-horse-1", "role": role})
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def test_no_change_route_is_left_unguarded():
    names = {"signed_in_for_changes", "admin_for_changes"}
    loose = []
    for r in server.app.routes:
        if not isinstance(r, APIRoute) or not (set(r.methods) & rp.UNSAFE):
            continue
        guarded = rp.already_guarded(r) or any(getattr(d.call, "__name__", "") in names for d in r.dependant.dependencies)
        if not guarded and r.path_format not in rp.PUBLIC:
            loose.append(f"{sorted(r.methods)} {r.path_format}")
    assert loose == [], loose
    rep = server.ROUTE_POLICY_REPORT
    assert len(rep["signed_in"]) > 100 and len(rep["admin"]) >= 10


def test_public_list_is_short_and_real():
    paths = {r.path_format for r in server.app.routes if isinstance(r, APIRoute)}
    assert rp.PUBLIC <= paths, rp.PUBLIC - paths
    assert len(rp.PUBLIC) <= 15


SIGNED_IN = [("post", "/api/minimax/generate"), ("post", "/api/videogen/wan"), ("post", "/api/upload/image"),
             ("post", "/api/onboarding/profile"), ("post", "/api/pipeline/create"), ("post", "/api/director/generate"),
             ("post", "/api/live/streams"), ("delete", "/api/pipeline/delete/abc"), ("post", "/api/subtitles/parse")]


@pytest.mark.parametrize("method,path", SIGNED_IN)
def test_changes_need_a_session(app, method, path):
    r = app.request(method.upper(), path, json={})
    assert r.status_code == 401, (path, r.status_code, r.text[:200])
    v = _account(app, "viewer")
    assert app.request(method.upper(), path, json={}, headers=v).status_code != 401


ADMIN = [("post", "/api/iptv/refresh"), ("post", "/api/stremio/sync"), ("post", "/api/minimax/update-model"),
         ("post", "/api/videogen/queue/cleanup"), ("delete", "/api/orchestrator/runs"), ("post", "/api/upcoming/admin/create")]


@pytest.mark.parametrize("method,path", ADMIN)
def test_admin_actions_need_an_admin(app, method, path):
    assert app.request(method.upper(), path, json={}).status_code == 401
    assert app.request(method.upper(), path, json={}, headers=_account(app)).status_code == 403
    assert app.request(method.upper(), path, json={}, headers=_account(app, "admin")).status_code not in (401, 403)


def test_reading_and_public_calls_are_untouched(app):
    assert app.get("/api/avatar-cast/health").status_code != 401  # reading is never blocked by the policy
    assert "Not authenticated" not in app.post("/api/payments/webhook/stripe", content=b"{}").text  # its own signature check decides
    r = app.post("/api/distribution/ingest", content=b"{}")
    assert r.status_code == 401 and "Not authenticated" not in r.text  # refused by its own signature check
    assert app.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x"}).status_code == 401
