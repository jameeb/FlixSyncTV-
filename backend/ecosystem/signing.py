"""Signed hand-off between the two products. Shared secret: ECOSYSTEM_PUBLISH_SECRET (set the same on both).

Requests carry X-C1-Timestamp and X-C1-Signature = hex HMAC-SHA256(secret, f"{timestamp}.{body}").
Media download links carry exp + sig over f"{path}|{exp}". Nothing else crosses between the products.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
from typing import Optional

MAX_SKEW = 300


class SignatureError(Exception):
    pass


def secret() -> bytes:
    s = os.environ.get("ECOSYSTEM_PUBLISH_SECRET", "")
    if len(s) < 16:
        raise SignatureError("ECOSYSTEM_PUBLISH_SECRET is not set (16+ characters) on this deployment")
    return s.encode()


def sign_body(body: bytes, ts: Optional[int] = None) -> dict:
    ts = int(ts or time.time())
    sig = hmac.new(secret(), f"{ts}.".encode() + body, hashlib.sha256).hexdigest()
    return {"X-C1-Timestamp": str(ts), "X-C1-Signature": sig}


def verify_body(body: bytes, ts: Optional[str], sig: Optional[str]) -> None:
    if not ts or not sig:
        raise SignatureError("missing signature")
    try:
        t = int(ts)
    except ValueError:
        raise SignatureError("bad timestamp")
    if abs(time.time() - t) > MAX_SKEW:
        raise SignatureError("signature expired")
    want = hmac.new(secret(), f"{t}.".encode() + body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, sig):
        raise SignatureError("bad signature")


def sign_path(path: str, ttl: int = 3600) -> dict:
    exp = int(time.time()) + ttl
    sig = hmac.new(secret(), f"{path}|{exp}".encode(), hashlib.sha256).hexdigest()
    return {"path": path, "exp": exp, "sig": sig}


def verify_path(path: str, exp: str, sig: str) -> None:
    try:
        e = int(exp)
    except ValueError:
        raise SignatureError("bad expiry")
    if e < time.time():
        raise SignatureError("link expired")
    want = hmac.new(secret(), f"{path}|{e}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(want, sig or ""):
        raise SignatureError("bad signature")
