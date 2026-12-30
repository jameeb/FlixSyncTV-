"""Shared helpers for the ecosystem layer: database handle, auth dependencies, small utils."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional

from fastapi import Depends, Header, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from db import db  # lazy proxy, uses MONGO_URL + DB_NAME of *this* deployment

ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


def secret_key() -> str:
    from security.session_auth import jwt_secret
    return jwt_secret()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex}"


def clean(doc: Optional[Dict]) -> Optional[Dict]:
    if doc is None:
        return None
    doc = dict(doc)
    doc.pop("_id", None)
    return doc


async def current_user(request: Request, creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> Dict:
    from security import session_auth as sa
    if sa.extract_credentials(request) is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    uid, _ = await sa.resolve_user_id(db, request)
    user = clean(await db.users.find_one({"id": uid}))
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    user.pop("password_hash", None)
    return user


async def optional_user(request: Request, creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> Optional[Dict]:
    """The signed-in person, or None for a visitor (and for an expired or unknown sign-in)."""
    from security import session_auth as sa
    if sa.extract_credentials(request) is None:
        return None
    try:
        return await current_user(request, creds)
    except HTTPException:
        return None


async def current_creator(user: Dict = Depends(current_user)) -> Dict:
    if user.get("role") not in ("creator", "admin"):
        raise HTTPException(status_code=403, detail="Creator access required")
    return user


async def current_admin(user: Dict = Depends(current_user)) -> Dict:
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


async def current_profile(user: Dict = Depends(current_user),
                          x_profile_id: Optional[str] = Header(None, alias="X-Profile-Id")) -> Dict:
    """The viewing profile for this request. It must belong to the signed-in account.
    Without a profile header the request is treated as the most restricted case (no adult access)."""
    profile = None
    if x_profile_id:
        profile = clean(await db.user_profiles.find_one({"id": x_profile_id, "user_id": user["id"]}))
        if profile is None:
            raise HTTPException(status_code=403, detail="That profile does not belong to this account")
    return {"user": user, "profile": profile}


async def current_user_id(user: Dict = Depends(current_user)) -> str:
    """The signed-in person's id, for routes that take `user_id` as a plain value."""
    return str(user["id"])


async def current_admin_id(user: Dict = Depends(current_admin)) -> str:
    return str(user["id"])
