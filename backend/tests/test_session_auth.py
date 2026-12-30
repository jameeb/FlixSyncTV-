"""Sign-in, sessions, cookies and CSRF, exercised through the REAL server.py routes.

The database is an in-memory MongoDB stand-in (mongomock_motor); everything else is the
production code path: real bcrypt, real JWT signing, real cookies, real route guards.

Run:  python -m pytest -q tests/test_session_auth.py
"""
import base64
import os
import secrets
import sys
from datetime import datetime, timedelta, timezone

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "auth_test")
os.environ["JWT_SECRET_KEY"] = "t3st-" + secrets.token_urlsafe(40)
os.environ.pop("JWT_SECRET", None)
os.environ.pop("APP_ENV", None)
os.environ["CORS_ORIGINS"] = "http://localhost:3000"

import mongomock_motor  # noqa: E402
import motor.motor_asyncio as _motor  # noqa: E402
_motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient

from fastapi.testclient import TestClient  # noqa: E402
from jose import jwt  # noqa: E402

import server  # noqa: E402
from security import session_auth as sa  # noqa: E402


@pytest.fixture()
def client():
    sa.throttle._fail.clear()
    with TestClient(server.app, base_url="http://testserver") as c:
        yield c


def _email():
    return f"u{secrets.token_hex(5)}@example.com"


def _register(c, role="creator", email=None, password="correct-horse-1"):
    email = email or _email()
    r = c.post("/api/auth/register", json={"email": email, "password": password, "role": role})
    assert r.status_code == 200, r.text
    return email, r


def _csrf(c):
    return {"X-CSRF-Token": c.cookies.get(sa.CSRF_COOKIE)}


# ------------------------------------------------------------------ sign in and cookies

def test_register_sets_httponly_cookies_and_short_access_token(client):
    _, r = _register(client)
    set_cookie = " ".join(r.headers.get_list("set-cookie"))
    assert f"{sa.ACCESS_COOKIE}=" in set_cookie and f"{sa.REFRESH_COOKIE}=" in set_cookie and f"{sa.CSRF_COOKIE}=" in set_cookie
    for line in r.headers.get_list("set-cookie"):
        if line.startswith(sa.ACCESS_COOKIE) or line.startswith(sa.REFRESH_COOKIE):
            assert "httponly" in line.lower()
        if line.startswith(sa.CSRF_COOKIE):
            assert "httponly" not in line.lower()
        if line.startswith(sa.REFRESH_COOKIE):
            assert "path=/api/auth" in line.lower()
    body = r.json()
    assert "refresh_token" not in body  # browsers never see the refresh token
    claims = jwt.get_unverified_claims(body["access_token"])
    assert claims["type"] == "access" and claims["sid"]
    assert claims["exp"] - claims["iat"] <= 31 * 60


def test_me_works_with_cookie_and_with_bearer(client):
    email, r = _register(client)
    assert client.get("/api/auth/me").json()["email"] == email
    tok = r.json()["access_token"]
    fresh = TestClient(server.app)
    assert fresh.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).json()["email"] == email
    assert fresh.get("/api/auth/me").status_code == 401


def test_leftover_null_bearer_header_falls_back_to_cookie(client):
    email, _ = _register(client)
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer null"}).json()["email"] == email


def test_existing_bcrypt_accounts_still_sign_in(client):
    email = _email()
    doc = server.User(email=email, role="viewer").model_dump()
    doc["password_hash"] = server.pwd_context.hash("old-password-9")
    doc["created_at"] = doc["created_at"].isoformat()
    client.portal.call(server.db.users.insert_one, doc)
    r = client.post("/api/auth/login", json={"email": email, "password": "old-password-9"})
    assert r.status_code == 200 and r.json()["user"]["role"] == "viewer"
    assert client.post("/api/auth/login", json={"email": email, "password": "wrong"}).status_code == 401


def test_short_passwords_rejected_on_register(client):
    r = client.post("/api/auth/register", json={"email": _email(), "password": "short", "role": "viewer"})
    assert r.status_code == 400


# ------------------------------------------------------------------ CSRF and roles

def test_cookie_write_needs_csrf_header_bearer_write_does_not(client):
    _, r = _register(client, role="creator")
    no = client.post("/api/creator/projects", json={"title": "A", "description": "d"})
    assert no.status_code == 403 and "CSRF" in no.json()["detail"]
    wrong = client.post("/api/creator/projects", json={"title": "A", "description": "d"}, headers={"X-CSRF-Token": "nope"})
    assert wrong.status_code == 403
    ok = client.post("/api/creator/projects", json={"title": "A", "description": "d"}, headers=_csrf(client))
    assert ok.status_code == 200, ok.text
    bearer = TestClient(server.app).post("/api/creator/projects", json={"title": "B", "description": "d"},
                                         headers={"Authorization": f"Bearer {r.json()['access_token']}"})
    assert bearer.status_code == 200


def test_viewer_cannot_use_creator_routes(client):
    _register(client, role="viewer")
    assert client.get("/api/creator/projects").status_code == 403


def test_register_cannot_make_admins(client):
    r = client.post("/api/auth/register", json={"email": _email(), "password": "correct-horse-1", "role": "admin"})
    assert r.status_code == 422


# ------------------------------------------------------------------ bad tokens

def _forge(claims, key=None):
    return jwt.encode(claims, key or sa.jwt_secret(), algorithm=sa.ALGORITHM)


def test_expired_wrong_type_and_wrong_key_tokens_are_refused(client):
    email, r = _register(client)
    uid = r.json()["user"]["id"]
    now = datetime.now(timezone.utc)
    bad = {
        "expired": _forge({"sub": uid, "type": "access", "exp": now - timedelta(minutes=1)}),
        "wrong_type": _forge({"sub": uid, "type": "refresh", "exp": now + timedelta(minutes=5)}),
        "wrong_key": _forge({"sub": uid, "type": "access", "exp": now + timedelta(minutes=5)}, key="x" * 40),
        "no_subject": _forge({"type": "access", "exp": now + timedelta(minutes=5)}),
        "alg_none": base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode().rstrip("=") + "." +
                    base64.urlsafe_b64encode(f'{{"sub":"{uid}","type":"access"}}'.encode()).decode().rstrip("=") + ".",
    }
    fresh = TestClient(server.app)
    for name, tok in bad.items():
        assert fresh.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401, name


def test_old_seven_day_tokens_keep_working_until_switched_off(client, monkeypatch):
    _, r = _register(client)
    uid = r.json()["user"]["id"]
    legacy = _forge({"sub": uid, "exp": datetime.now(timezone.utc) + timedelta(days=6)})
    fresh = TestClient(server.app)
    assert fresh.get("/api/auth/me", headers={"Authorization": f"Bearer {legacy}"}).status_code == 200
    monkeypatch.setenv("AUTH_ACCEPT_LEGACY_TOKENS", "false")
    assert fresh.get("/api/auth/me", headers={"Authorization": f"Bearer {legacy}"}).status_code == 401


# ------------------------------------------------------------------ refresh, reuse, logout

def test_refresh_rotates_and_reuse_ends_the_whole_session(client):
    _register(client)
    first_refresh = client.cookies.get(sa.REFRESH_COOKIE, path="/api/auth")
    old_access = client.cookies.get(sa.ACCESS_COOKIE)
    assert client.post("/api/auth/refresh").status_code == 403  # cookie refresh needs CSRF too
    r = client.post("/api/auth/refresh", headers=_csrf(client))
    assert r.status_code == 200, r.text
    second_refresh = client.cookies.get(sa.REFRESH_COOKIE, path="/api/auth")
    assert second_refresh and second_refresh != first_refresh
    assert client.get("/api/auth/me").status_code == 200
    # someone replays the first refresh token
    thief = TestClient(server.app)
    assert thief.post("/api/auth/refresh", json={"refresh_token": first_refresh}).status_code == 401
    # the reuse revoked the family: the real user's tokens stop working too
    assert client.get("/api/auth/me").status_code == 401
    assert thief.get("/api/auth/me", headers={"Authorization": f"Bearer {old_access}"}).status_code == 401
    assert client.post("/api/auth/refresh", headers=_csrf(client)).status_code == 401


def test_logout_revokes_and_clears_cookies(client):
    _, r = _register(client)
    tok = r.json()["access_token"]
    out = client.post("/api/auth/logout", headers=_csrf(client))
    assert out.status_code == 200
    assert any(sa.ACCESS_COOKIE in c and ("max-age=0" in c.lower() or "expires=" in c.lower()) for c in out.headers.get_list("set-cookie"))
    assert TestClient(server.app).get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_logout_everywhere_ends_every_session(client):
    email, _ = _register(client, password="correct-horse-1")
    other = TestClient(server.app)
    t2 = other.post("/api/auth/login", json={"email": email, "password": "correct-horse-1"}).json()["access_token"]
    assert client.post("/api/auth/logout-all", headers=_csrf(client)).status_code == 200
    assert other.get("/api/auth/me", headers={"Authorization": f"Bearer {t2}"}).status_code == 401


def test_native_clients_can_use_body_tokens(client):
    email = _email()
    c = TestClient(server.app)
    r = c.post("/api/auth/register", json={"email": email, "password": "correct-horse-1", "role": "viewer"},
               headers={"X-Auth-Mode": "token"})
    rt = r.json()["refresh_token"]
    n = TestClient(server.app)  # no cookies at all
    r2 = n.post("/api/auth/refresh", json={"refresh_token": rt}, headers={"X-Auth-Mode": "token"})
    assert r2.status_code == 200 and r2.json()["refresh_token"] != rt
    assert n.get("/api/auth/me", headers={"Authorization": f"Bearer {r2.json()['access_token']}"}).status_code == 200


# ------------------------------------------------------------------ abuse limits

def test_repeated_wrong_passwords_are_throttled(client):
    email, _ = _register(client)
    c = TestClient(server.app)
    codes = [c.post("/api/auth/login", json={"email": email, "password": f"bad{i}"}).status_code for i in range(10)]
    assert codes[:8] == [401] * 8 and codes[-1] == 429
    assert c.post("/api/auth/login", json={"email": email, "password": "correct-horse-1"}).status_code == 429


def test_blocked_accounts_cannot_sign_in(client, monkeypatch):
    email, _ = _register(client)
    monkeypatch.setenv("AUTH_BLOCKED_EMAILS", email.upper())
    assert TestClient(server.app).post("/api/auth/login", json={"email": email, "password": "correct-horse-1"}).status_code == 401


# ------------------------------------------------------------------ other routers share the same check

def test_profile_and_ecosystem_routers_accept_the_cookie(client, monkeypatch):
    # In a real deployment every router talks to the same MongoDB; the in-memory stand-in
    # gives each client its own store, so point the profile router at the server's.
    from routes import profile_routes
    monkeypatch.setattr(profile_routes, "db_client", server.db)
    _register(client, role="creator")
    assert client.get("/api/profiles").status_code != 401
    from ecosystem import common
    assert common.secret_key() == sa.jwt_secret()


# ------------------------------------------------------------------ configuration fails closed

def test_production_refuses_weak_secrets_and_open_cors(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    for bad in ("", "dev-secret-key-change-in-production", "short", "a" * 64):
        monkeypatch.setenv("JWT_SECRET_KEY", bad)
        with pytest.raises(sa.AuthConfigError):
            sa.jwt_secret()
    monkeypatch.setenv("JWT_SECRET_KEY", "A" + secrets.token_urlsafe(40))
    monkeypatch.setenv("JWT_SECRET", "B" + secrets.token_urlsafe(40))
    with pytest.raises(sa.AuthConfigError):
        sa.jwt_secret()
    monkeypatch.delenv("JWT_SECRET")
    assert sa.jwt_secret().startswith("A")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(sa.AuthConfigError):
        sa.cors_origins()
    monkeypatch.setenv("CORS_ORIGINS", "https://flixsync.example, https://studio.flixsync.example/")
    assert sa.cors_origins() == ["https://flixsync.example", "https://studio.flixsync.example"]
    assert sa._cookie_kwargs()["secure"] is True


def test_cors_answers_only_listed_origins(client):
    ok = client.options("/api/auth/login", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    bad = client.options("/api/auth/login", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert bad.headers.get("access-control-allow-origin") is None


def test_stored_keys_are_encrypted_when_a_master_key_is_set(tmp_path, monkeypatch):
    monkeypatch.setenv("ENCRYPTION_MASTER_KEY", base64.b64encode(os.urandom(32)).decode())
    from security.key_management import KeyManagementService
    k = KeyManagementService(keys_dir=str(tmp_path))
    assert k.store_key("svc", "sk_live_secret_value", "api")
    raw = (tmp_path / "svc.json").read_text()
    assert "sk_live_secret_value" not in raw and '"sealed": true' in raw
    assert k.retrieve_key("svc") == "sk_live_secret_value"
    monkeypatch.delenv("ENCRYPTION_MASTER_KEY")
    monkeypatch.setenv("APP_ENV", "production")
    assert k.store_key("svc2", "x", "api") is False  # refuses to write clear keys in production


def test_csrf_endpoint_keeps_the_existing_token(client):
    _register(client)
    have = client.cookies.get(sa.CSRF_COOKIE)
    assert client.get("/api/auth/csrf").json()["csrf_token"] == have
    fresh = TestClient(server.app)
    t = fresh.get("/api/auth/csrf").json()["csrf_token"]
    assert t and fresh.cookies.get(sa.CSRF_COOKIE) == t
