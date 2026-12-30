"""Private media through the real upload routes: owner-only files, signed expiring links.
Run: python -m pytest -q tests/test_private_media.py"""
import io
import os
import secrets
import sys
import tempfile
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "media_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))
os.environ.setdefault("CORS_ORIGINS", "http://localhost:3000")
os.environ["MEDIA_DIR"] = tempfile.mkdtemp(prefix="media_")

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.testclient import TestClient  # noqa: E402

import db as _dbmod  # noqa: E402
import server  # noqa: E402
from security import private_media as pm  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 200
MP4 = b"\x00\x00\x00\x18ftypmp42" + bytes(range(256)) * 40


@pytest.fixture(scope="module")
def app():
    _dbmod.get_db = lambda: server.db
    import routes.upload_routes as ur
    ur.db = server.db
    with TestClient(server.app) as c:
        yield c


def _acct(role="creator"):
    r = TestClient(server.app).post("/api/auth/register", json={"email": f"m{secrets.token_hex(4)}@example.com", "password": "correct-horse-1", "role": role})
    return {"Authorization": "Bearer " + r.json()["access_token"]}


def _up(app, h, name="a.png", data=PNG, kind="image", **form):
    return app.post(f"/api/upload/{kind}", headers=h, data=form, files={"file": (name, io.BytesIO(data), "application/octet-stream")})


def test_owner_only_and_signed_links(app):
    a, b = _acct(), _acct()
    assert TestClient(server.app).post("/api/upload/image", files={"file": ("a.png", io.BytesIO(PNG))}).status_code == 401
    r = _up(app, a)
    assert r.status_code == 200, r.text
    fid, url = r.json()["file_id"], r.json()["url"]
    assert r.json()["visibility"] == "private" and url == f"/api/upload/files/{fid}"
    assert app.get(url, headers=a).content == PNG
    assert app.get(url, headers=b).status_code == 404
    assert TestClient(server.app).get(url).status_code == 401
    assert [f["id"] for f in app.get("/api/upload/files", headers=b).json()["files"]] == []
    assert "path" not in app.get("/api/upload/files", headers=a).json()["files"][0]
    assert app.post(f"/api/upload/files/{fid}/link", headers=b).status_code == 404
    link = app.post(f"/api/upload/files/{fid}/link?ttl_s=60", headers=a).json()["url"]
    anon = TestClient(server.app)
    got = anon.get(link)
    assert got.status_code == 200 and got.content == PNG and "no-store" in got.headers["cache-control"]
    assert anon.get(link.replace("sig=", "sig=0")).status_code == 403
    exp = int(time.time()) - 5
    assert anon.get(f"/api/media/{fid}?exp={exp}&sig={pm.sign(fid, exp)}").status_code == 403
    other = _up(app, a).json()["file_id"]
    assert anon.get(link.replace(fid, other)).status_code == 403  # a link names one file
    assert app.delete(url, headers=b).status_code == 404
    assert app.delete(url, headers=a).status_code == 200 and app.get(url, headers=a).status_code == 404


def test_contents_type_size_and_project_are_checked(app, monkeypatch):
    a, b = _acct(), _acct()
    assert _up(app, a, "x.exe").status_code == 400
    assert _up(app, a, "fake.png", b"GIF89a" + b"0" * 64).status_code == 415
    assert _up(app, a, "empty.png", b"").status_code == 415
    monkeypatch.setenv("MEDIA_MAX_IMAGE_MB", "0")
    assert _up(app, a).status_code == 413
    monkeypatch.delenv("MEDIA_MAX_IMAGE_MB")
    pid = app.post("/api/creator/projects", json={"title": "T", "description": "d"}, headers=a).json()["id"]
    assert _up(app, b, project_id=pid).status_code == 404
    assert _up(app, a, project_id=pid).status_code == 200
    assert not [p for p in os.listdir(os.path.join(os.environ["MEDIA_DIR"], "image")) if p.endswith(".png") and os.path.getsize(os.path.join(os.environ["MEDIA_DIR"], "image", p)) == 0]


def test_video_seeks_through_a_signed_link(app):
    a = _acct()
    fid = _up(app, a, "clip.mp4", MP4, "video").json()["file_id"]
    link = app.post(f"/api/upload/files/{fid}/link", headers=a).json()["url"]
    r = TestClient(server.app).get(link, headers={"Range": "bytes=100-199"})
    assert r.status_code == 206 and r.content == MP4[100:200]
