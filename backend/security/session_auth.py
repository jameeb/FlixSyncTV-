"""One place for sign-in tokens, sessions, cookies and CSRF.

Every part of the backend that checks who is signed in goes through this module, so there
is one secret, one token format and one set of rules.

Access tokens: short-lived signed JWTs (type "access", default 30 minutes). Browsers get
them in an HttpOnly cookie; other clients may still send them as a Bearer header.
Refresh tokens: long random strings. Only their SHA-256 hash is stored, in the
`auth_sessions` collection. Each use replaces the token with a new one (rotation); using
an old one again revokes the whole session family (reuse detection).
CSRF: requests that are signed in through the cookie and change something (POST, PUT,
PATCH, DELETE) must echo the readable `fs_csrf` cookie in an `X-CSRF-Token` header.
Requests signed in with a Bearer header are not exposed to CSRF and skip that check.

Configuration (environment variables):
  JWT_SECRET_KEY            signing secret (JWT_SECRET is read as an alias)
  APP_ENV=production        turns weak or missing settings into start-up errors
  AUTH_ACCESS_TTL_MINUTES   default 30
  AUTH_REFRESH_TTL_DAYS     default 30
  AUTH_COOKIE_SECURE        default true in production, false otherwise
  AUTH_COOKIE_SAMESITE      lax (default), strict or none (none forces Secure)
  AUTH_COOKIE_DOMAIN        optional
  AUTH_ACCEPT_LEGACY_TOKENS default true: older 7-day tokens without a type keep working
                            until they expire, so nobody is signed out by the upgrade
  AUTH_BLOCKED_EMAILS       comma list of accounts that may not sign in (e.g. test accounts)
  CORS_ORIGINS              exact comma list; "*" is refused in production
"""
from __future__ import annotations

import hashlib
import hmac
import logging
import os
import secrets
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from jose import JWTError, jwt

log = logging.getLogger("session_auth")

ALGORITHM = "HS256"
ACCESS_COOKIE = "fs_access"
REFRESH_COOKIE = "fs_refresh"
CSRF_COOKIE = "fs_csrf"
CSRF_HEADER = "x-csrf-token"
REFRESH_PATH = "/api/auth"
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}

KNOWN_PLACEHOLDERS = {
    "dev-secret-key-change-in-production", "change-me", "changeme", "secret", "your-secret-key",
    "your_secret_key", "jwt-secret", "jwt_secret", "replace-me", "dev", "development", "test",
}
_DEV_FALLBACK = "dev-only-" + "insecure-" + "signing-key-do-not-deploy"
MIN_SECRET_LEN = 32


class AuthConfigError(RuntimeError):
    """Raised at start-up when production settings are unsafe."""


def is_production() -> bool:
    v = (os.environ.get("APP_ENV") or os.environ.get("ENVIRONMENT") or os.environ.get("ENV") or "").strip().lower()
    return v in {"prod", "production"}


def _flag(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or not v.strip():
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


def secret_problem(secret: Optional[str]) -> Optional[str]:
    if not secret:
        return "missing"
    if secret.strip().lower() in KNOWN_PLACEHOLDERS or secret == _DEV_FALLBACK:
        return "a known placeholder"
    if len(secret) < MIN_SECRET_LEN:
        return f"shorter than {MIN_SECRET_LEN} characters"
    if len(set(secret)) < 8:
        return "too repetitive"
    return None


def jwt_secret() -> str:
    """The one signing secret. Fails closed in production."""
    primary = os.environ.get("JWT_SECRET_KEY", "").strip()
    alias = os.environ.get("JWT_SECRET", "").strip()
    if primary and alias and primary != alias:
        msg = "JWT_SECRET_KEY and JWT_SECRET are both set and differ; set only JWT_SECRET_KEY"
        if is_production():
            raise AuthConfigError(msg)
        log.warning(msg + " (using JWT_SECRET_KEY)")
    secret = primary or alias
    problem = secret_problem(secret)
    if problem:
        if is_production():
            raise AuthConfigError(f"JWT_SECRET_KEY is {problem}; refusing to start in production")
        if secret:
            log.warning("JWT_SECRET_KEY is %s; acceptable only outside production", problem)
            return secret
        log.warning("JWT_SECRET_KEY is not set; using a development-only key")
        return _DEV_FALLBACK
    return secret


def access_ttl() -> timedelta:
    return timedelta(minutes=max(1, int(os.environ.get("AUTH_ACCESS_TTL_MINUTES", "30"))))


def refresh_ttl() -> timedelta:
    return timedelta(days=max(1, int(os.environ.get("AUTH_REFRESH_TTL_DAYS", "30"))))


def cors_origins() -> list[str]:
    raw = [o.strip().rstrip("/") for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()]
    if not raw or "*" in raw:
        if is_production():
            raise AuthConfigError("CORS_ORIGINS must list exact origins in production (\"*\" is not allowed with sign-in cookies)")
        return ["http://localhost:3000", "http://127.0.0.1:3000"]
    return raw


def blocked_emails() -> set[str]:
    return {e.strip().lower() for e in os.environ.get("AUTH_BLOCKED_EMAILS", "").split(",") if e.strip()}


# ---------------------------------------------------------------- tokens

def create_access_token(user_id: str, session_id: Optional[str] = None, now: Optional[datetime] = None) -> str:
    now = now or datetime.now(timezone.utc)
    claims: dict[str, Any] = {"sub": user_id, "type": "access", "iat": int(now.timestamp()),
                              "exp": now + access_ttl(), "jti": uuid.uuid4().hex}
    if session_id:
        claims["sid"] = session_id
    return jwt.encode(claims, jwt_secret(), algorithm=ALGORITHM)


class TokenError(Exception):
    pass


def decode_access_token(token: str) -> dict:
    try:
        payload = jwt.decode(token, jwt_secret(), algorithms=[ALGORITHM])
    except JWTError as exc:
        raise TokenError("invalid or expired token") from exc
    kind = payload.get("type")
    if kind is None:
        if not _flag("AUTH_ACCEPT_LEGACY_TOKENS", True):
            raise TokenError("legacy token no longer accepted")
    elif kind != "access":
        raise TokenError("wrong token type")
    if not payload.get("sub"):
        raise TokenError("token has no subject")
    return payload


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_refresh_token() -> str:
    return secrets.token_urlsafe(48)


# ---------------------------------------------------------------- request helpers

_JUNK_BEARER = {"", "null", "undefined", "none", "false"}


@dataclass
class Credentials:
    token: str
    via: str  # "bearer" or "cookie"


def extract_credentials(request) -> Optional[Credentials]:
    header = request.headers.get("authorization", "")
    if header[:7].lower() == "bearer ":
        tok = header[7:].strip()
        if tok.lower() not in _JUNK_BEARER:
            return Credentials(tok, "bearer")
    tok = request.cookies.get(ACCESS_COOKIE)
    if tok:
        return Credentials(tok, "cookie")
    return None


def csrf_ok(request) -> bool:
    cookie = request.cookies.get(CSRF_COOKIE, "")
    header = request.headers.get(CSRF_HEADER, "")
    return bool(cookie) and bool(header) and hmac.compare_digest(cookie, header)


def require_csrf_if_cookie(request, creds: Optional[Credentials]) -> None:
    from fastapi import HTTPException
    if creds and creds.via == "cookie" and request.method.upper() in UNSAFE_METHODS and not csrf_ok(request):
        raise HTTPException(status_code=403, detail="CSRF check failed")


# ---------------------------------------------------------------- cookies

def _cookie_kwargs() -> dict:
    same = (os.environ.get("AUTH_COOKIE_SAMESITE") or "lax").strip().lower()
    if same not in {"lax", "strict", "none"}:
        same = "lax"
    secure = _flag("AUTH_COOKIE_SECURE", is_production()) or same == "none"
    kw = {"secure": secure, "samesite": same}
    dom = os.environ.get("AUTH_COOKIE_DOMAIN", "").strip()
    if dom:
        kw["domain"] = dom
    return kw


def set_auth_cookies(response, access_token: str, refresh_token: Optional[str]) -> str:
    kw = _cookie_kwargs()
    response.set_cookie(ACCESS_COOKIE, access_token, max_age=int(access_ttl().total_seconds()), httponly=True, path="/", **kw)
    if refresh_token:
        response.set_cookie(REFRESH_COOKIE, refresh_token, max_age=int(refresh_ttl().total_seconds()), httponly=True, path=REFRESH_PATH, **kw)
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(CSRF_COOKIE, csrf, max_age=int(refresh_ttl().total_seconds()), httponly=False, path="/", **kw)
    return csrf


def clear_auth_cookies(response) -> None:
    kw = _cookie_kwargs()
    response.delete_cookie(ACCESS_COOKIE, path="/", **kw)
    response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, **kw)
    response.delete_cookie(CSRF_COOKIE, path="/", **kw)


# ---------------------------------------------------------------- sessions (MongoDB)

def _now() -> datetime:
    return datetime.now(timezone.utc)


def _aware(dt):
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt)
    if dt is not None and dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


async def ensure_session_indexes(db) -> None:
    col = db.auth_sessions
    await col.create_index("token_hash", unique=True)
    await col.create_index("family_id")
    await col.create_index("user_id")
    await col.create_index("expires_at", expireAfterSeconds=0)


async def start_session(db, user_id: str, user_agent: str = "", ip: str = "") -> tuple[str, str]:
    """New sign-in: returns (family_id, refresh_token)."""
    family = uuid.uuid4().hex
    token = new_refresh_token()
    now = _now()
    await db.auth_sessions.insert_one({
        "id": uuid.uuid4().hex, "family_id": family, "user_id": user_id, "token_hash": hash_token(token),
        "created_at": now, "expires_at": now + refresh_ttl(), "rotated_at": None, "revoked_at": None,
        "user_agent": (user_agent or "")[:200], "ip": (ip or "")[:64],
    })
    return family, token


async def revoke_family(db, family_id: str, reason: str) -> None:
    await db.auth_sessions.update_many({"family_id": family_id, "revoked_at": None},
                                       {"$set": {"revoked_at": _now(), "revoked_reason": reason}})


async def revoke_user(db, user_id: str, reason: str = "logout_all") -> None:
    await db.auth_sessions.update_many({"user_id": user_id, "revoked_at": None},
                                       {"$set": {"revoked_at": _now(), "revoked_reason": reason}})


class RefreshError(Exception):
    pass


async def rotate(db, refresh_token: str, user_agent: str = "", ip: str = "") -> tuple[str, str, str]:
    """Swap a refresh token for a new one. Returns (user_id, family_id, new_refresh_token).

    A token that was already used or revoked counts as stolen: the whole family is revoked.
    """
    if not refresh_token:
        raise RefreshError("no refresh token")
    doc = await db.auth_sessions.find_one({"token_hash": hash_token(refresh_token)}, {"_id": 0})
    if not doc:
        raise RefreshError("unknown refresh token")
    if doc.get("revoked_at") or doc.get("rotated_at"):
        await revoke_family(db, doc["family_id"], "refresh_token_reuse")
        log.warning("refresh token reuse detected; session family revoked (user %s)", doc.get("user_id"))
        raise RefreshError("refresh token reuse")
    if _aware(doc["expires_at"]) <= _now():
        raise RefreshError("refresh token expired")
    new_token = new_refresh_token()
    now = _now()
    claimed = await db.auth_sessions.update_one(
        {"token_hash": doc["token_hash"], "rotated_at": None, "revoked_at": None},
        {"$set": {"rotated_at": now, "replaced_by": hash_token(new_token)}})
    if getattr(claimed, "modified_count", 1) != 1:  # lost a race with another use of the same token
        await revoke_family(db, doc["family_id"], "refresh_token_reuse")
        raise RefreshError("refresh token reuse")
    await db.auth_sessions.insert_one({
        "id": uuid.uuid4().hex, "family_id": doc["family_id"], "user_id": doc["user_id"],
        "token_hash": hash_token(new_token), "created_at": now, "expires_at": _aware(doc["expires_at"]),
        "rotated_at": None, "revoked_at": None, "user_agent": (user_agent or "")[:200], "ip": (ip or "")[:64],
    })
    return doc["user_id"], doc["family_id"], new_token


async def session_active(db, family_id: str) -> bool:
    doc = await db.auth_sessions.find_one({"family_id": family_id, "revoked_at": None}, {"_id": 0, "family_id": 1})
    return doc is not None


async def resolve_user_id(db, request) -> tuple[str, Credentials]:
    """Shared check used by every get_current_user. Raises HTTPException(401/403)."""
    from fastapi import HTTPException
    creds = extract_credentials(request)
    if creds is None:
        raise HTTPException(status_code=401, detail="Not authenticated")
    try:
        payload = decode_access_token(creds.token)
    except TokenError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    sid = payload.get("sid")
    if sid and not await session_active(db, sid):
        raise HTTPException(status_code=401, detail="Session ended")
    require_csrf_if_cookie(request, creds)
    return payload["sub"], creds


# ---------------------------------------------------------------- sign-in throttle

class LoginThrottle:
    """Per-process limit on failed sign-ins (per address+email and per address).

    In-memory, so each backend process counts separately; put a shared limiter (e.g. Redis)
    in front when running several processes.
    """

    def __init__(self, per_account: int = 8, per_ip: int = 40, window_s: int = 900):
        self.per_account, self.per_ip, self.window = per_account, per_ip, window_s
        self._fail: dict[str, deque] = defaultdict(deque)

    def _trim(self, key: str, now: float) -> deque:
        q = self._fail[key]
        while q and now - q[0] > self.window:
            q.popleft()
        return q

    def blocked(self, ip: str, email: str) -> bool:
        now = time.monotonic()
        return (len(self._trim(f"a:{ip}:{email.lower()}", now)) >= self.per_account
                or len(self._trim(f"i:{ip}", now)) >= self.per_ip)

    def failed(self, ip: str, email: str) -> None:
        now = time.monotonic()
        self._fail[f"a:{ip}:{email.lower()}"].append(now)
        self._fail[f"i:{ip}"].append(now)

    def succeeded(self, ip: str, email: str) -> None:
        self._fail.pop(f"a:{ip}:{email.lower()}", None)


throttle = LoginThrottle()


def client_ip(request) -> str:
    return request.client.host if getattr(request, "client", None) else ""
