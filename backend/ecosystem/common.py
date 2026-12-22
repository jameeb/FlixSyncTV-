"""Shared helpers for the ecosystem layer: database handle, auth dependencies, small utils."""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timezone
from typing import Dict, Optional

from fastapi import Depends, Header, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt

from db import db  # lazy proxy, uses MONGO_URL + DB_NAME of *this* deployment

ALGORITHM = "HS256"
_bearer = HTTPBearer(auto_error=False)


def secret_key() -> str:
    return os.environ.get("JWT_SECRET_KEY", "dev-secret-key-change-in-production")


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


async def current_user(creds: Optional[HTTPAuthorizationCredentials] = Depends(_bearer)) -> Dict:
    if creds is None:
        raise HTTPException(status_code=401, detail="Sign in required")
    try:
        payload = jwt.decode(creds.credentials, secret_key(), algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    uid = payload.get("sub")
    user = clean(await db.users.find_one({"id": uid})) if uid else None
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    user.pop("password_hash", None)
    return user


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
