"""
PanelVerse Library Routes
=========================
Public reading endpoints with anonymous quota enforcement.

Mounted under /api/panelverse-library/*
"""

import uuid
import logging
from typing import Optional

from fastapi import APIRouter, Request, Response, HTTPException, Header

from services.panelverse_library_service import (
    get_library,
    hash_ip,
    FREE_PREVIEW_CHAPTERS,
    WEEKLY_CHAPTER_LIMIT,
    WEEKLY_TITLE_LIMIT,
    PER_TITLE_LIMIT,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/panelverse-library", tags=["PanelVerse Library"])

DEVICE_COOKIE = "pv_did"
COOKIE_MAX_AGE = 60 * 60 * 24 * 365  # 1 year


def _get_or_set_device_id(request: Request, response: Response) -> str:
    """Read pv_did cookie or set a new one."""
    did = request.cookies.get(DEVICE_COOKIE)
    if not did:
        did = str(uuid.uuid4())
        response.set_cookie(
            key=DEVICE_COOKIE,
            value=did,
            max_age=COOKIE_MAX_AGE,
            httponly=True,
            samesite="lax",
            secure=False,  # preview environment may be http
        )
    return did


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "0.0.0.0"


async def _detect_premium(request: Request) -> bool:
    """Detect if the requester has a premium FlixSyncTV subscription.

    The Authorization header is optional. If present and valid, we look up the
    user's subscription_tier from Mongo. Anonymous requests are always non-premium.
    """
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    token = auth.split(" ", 1)[1].strip()
    if not token:
        return False
    # Try to decode without raising — auth is optional here.
    try:
        from server import decode_token  # type: ignore
        payload = decode_token(token)
    except Exception:
        return False
    if not payload:
        return False
    user_id = payload.get("user_id") or payload.get("sub")
    if not user_id:
        return False
    try:
        from db import db
        user = await db.users.find_one({"id": user_id}, {"_id": 0, "subscription_tier": 1})
        return bool(user and user.get("subscription_tier") == "premium")
    except Exception:
        return False


# ============ Endpoints ============

@router.get("/info")
async def info():
    return {
        "name": "PanelVerse Library",
        "model": "free_or_premium",
        "free_tier": {
            "account_required": False,
            "weekly_chapter_limit": WEEKLY_CHAPTER_LIMIT,
            "weekly_title_limit": WEEKLY_TITLE_LIMIT,
            "per_title_limit": PER_TITLE_LIMIT,
            "free_preview_chapters": FREE_PREVIEW_CHAPTERS,
            "ads": True,
            "reset": "Sunday 00:00 UTC",
        },
        "premium_tier": {
            "name": "FlixSyncTV Premium",
            "unlimited_reading": True,
            "ads": False,
            "early_releases": True,
            "high_quality_panels": True,
            "streaming_included": True,
        },
    }


@router.get("/series")
async def list_series(request: Request, response: Response):
    """List all available series."""
    _get_or_set_device_id(request, response)
    lib = get_library()
    series = lib.list_series()
    return {
        "count": len(series),
        "series": [s.model_dump() for s in series],
    }


@router.get("/series/{slug}")
async def get_series_detail(slug: str, request: Request, response: Response):
    """Series detail with chapter list (free-preview flags included)."""
    _get_or_set_device_id(request, response)
    lib = get_library()
    s = lib.get_series_by_slug(slug)
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    chapters = lib.get_chapters(s.id)
    is_premium = await _detect_premium(request)
    return {
        "series": s.model_dump(),
        "is_premium_user": is_premium,
        "chapters": [
            {
                **c.model_dump(),
                "is_free_preview": c.number <= FREE_PREVIEW_CHAPTERS,
            }
            for c in chapters
        ],
    }


@router.get("/quota")
async def get_quota(request: Request, response: Response):
    """Anonymous device's remaining weekly quota."""
    did = _get_or_set_device_id(request, response)
    is_premium = await _detect_premium(request)
    return get_library().quota_status(did, is_premium)


@router.get("/series/{slug}/chapter/{number}")
async def read_chapter(slug: str, number: int, request: Request, response: Response):
    """
    Open a chapter. Enforces:
      - First N chapters always free (don't count)
      - ≤10 weekly total · ≤2 distinct titles · ≤10 per title
      - Premium subscribers bypass everything
      - requires_premium chapters need a premium user
    """
    did = _get_or_set_device_id(request, response)
    is_premium = await _detect_premium(request)
    lib = get_library()
    s = lib.get_series_by_slug(slug)
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    ch = lib.get_chapter(s.id, number)
    if not ch:
        raise HTTPException(status_code=404, detail="Chapter not found")

    allowed, reason, quota = lib.can_open_chapter(
        device_id=did,
        is_premium_user=is_premium,
        series_id=s.id,
        chapter_number=number,
        chapter_requires_premium=ch.requires_premium,
    )

    if not allowed:
        upgrade_url = "/subscriptions"
        message_map = {
            "premium_only": "This chapter is an early release — available to FlixSyncTV Premium.",
            "weekly_limit": f"You've read {WEEKLY_CHAPTER_LIMIT} chapters this week. Upgrade for unlimited reading.",
            "title_limit": f"Free tier allows up to {WEEKLY_TITLE_LIMIT} different titles per week. Upgrade to read any title.",
            "per_title_limit": f"You've reached {PER_TITLE_LIMIT} chapters of this title this week.",
        }
        return Response(
            content=__build_paywall_json(reason, message_map.get(reason, "Quota exceeded"), quota, upgrade_url),
            media_type="application/json",
            status_code=402,
        )

    # Record the read
    ip_h = hash_ip(_client_ip(request))
    lib.record_read(
        device_id=did,
        ip_hash=ip_h,
        series_id=s.id,
        chapter_number=number,
        is_free_preview=(reason == "free_preview"),
        is_premium_user=is_premium,
    )
    # Soft prompt: nudge sign-up when they're invested.
    soft_prompt = False
    if not is_premium and quota.get("chapters_used", 0) >= 5:
        soft_prompt = True

    return {
        "chapter": ch.model_dump(),
        "access_reason": reason,
        "is_free_preview": reason == "free_preview",
        "is_premium_user": is_premium,
        "ads_enabled": not is_premium,
        "quota": quota,
        "soft_upgrade_prompt": soft_prompt,
    }


def __build_paywall_json(reason: str, message: str, quota: dict, upgrade_url: str) -> str:
    """Helper to build a 402 paywall response body."""
    import json
    return json.dumps({
        "blocked": True,
        "reason": reason,
        "message": message,
        "quota": quota,
        "upgrade_url": upgrade_url,
        "upgrade_cta": "Upgrade to FlixSyncTV Premium",
    })
