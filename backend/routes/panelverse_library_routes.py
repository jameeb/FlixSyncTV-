"""
PanelVerse Library Routes
=========================
Public reading endpoints with anonymous quota enforcement,
share-pass redemption, and creator publish flow.

Mounted under /api/panelverse-library/*
"""

import uuid
import logging
import hashlib
from typing import Optional, List

from fastapi import APIRouter, Request, Response, HTTPException, Depends
from pydantic import BaseModel, Field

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
COOKIE_MAX_AGE = 60 * 60 * 24 * 365


def _get_or_set_device_id(request: Request, response: Response) -> str:
    did = request.cookies.get(DEVICE_COOKIE)
    if not did:
        did = str(uuid.uuid4())
        response.set_cookie(
            key=DEVICE_COOKIE, value=did,
            max_age=COOKIE_MAX_AGE, httponly=True,
            samesite="lax", secure=False,
        )
    return did


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "0.0.0.0"


async def _detect_premium(request: Request) -> bool:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return False
    token = auth.split(" ", 1)[1].strip()
    if not token:
        return False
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


async def _detect_user_id(request: Request) -> Optional[str]:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        return None
    token = auth.split(" ", 1)[1].strip()
    if not token:
        return None
    try:
        from server import decode_token  # type: ignore
        payload = decode_token(token)
    except Exception:
        return None
    if not payload:
        return None
    return payload.get("user_id") or payload.get("sub")


# ============ Public Read Endpoints ============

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
    _get_or_set_device_id(request, response)
    lib = get_library()
    series = await lib.list_series()
    return {"count": len(series), "series": series}


@router.get("/series/{slug}")
async def get_series_detail(slug: str, request: Request, response: Response):
    _get_or_set_device_id(request, response)
    lib = get_library()
    s = await lib.get_series_by_slug(slug)
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    chapters = await lib.get_chapters(s["id"])
    is_premium = await _detect_premium(request)
    return {
        "series": s,
        "is_premium_user": is_premium,
        "chapters": [
            {**c, "is_free_preview": c["number"] <= FREE_PREVIEW_CHAPTERS}
            for c in chapters
        ],
    }


@router.get("/quota")
async def get_quota(request: Request, response: Response):
    did = _get_or_set_device_id(request, response)
    is_premium = await _detect_premium(request)
    return await get_library().quota_status(did, is_premium)


@router.get("/recent")
async def recent_reads(request: Request, response: Response, limit: int = 6):
    """Continue-reading shelf — device-local recent reads."""
    did = _get_or_set_device_id(request, response)
    items = await get_library().recent_reads(did, limit=min(max(1, limit), 20))
    return {"count": len(items), "items": items}


@router.get("/share/issue/{slug}/{number}")
async def issue_share_token(slug: str, number: int, request: Request, response: Response):
    """
    Issue a deterministic share token for a chapter. Anyone with this link
    gets ONE free read of this chapter (one redemption per IP, lifetime).
    """
    _get_or_set_device_id(request, response)
    lib = get_library()
    s = await lib.get_series_by_slug(slug)
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    # Deterministic token based on (series_id, number) + salt — so the same
    # link works for everyone but each IP can only redeem once.
    import os
    salt = os.environ.get("PV_IP_SALT", "panelverse_ip_salt_v1")
    token_src = f"share:{s['id']}:{number}:{salt}"
    token = hashlib.sha256(token_src.encode()).hexdigest()[:24]
    return {
        "token": token,
        "share_url": f"/library/{slug}/{number}?ref={token}",
    }


@router.get("/series/{slug}/chapter/{number}")
async def read_chapter(
    slug: str, number: int,
    request: Request, response: Response,
    ref: Optional[str] = None,
):
    did = _get_or_set_device_id(request, response)
    is_premium = await _detect_premium(request)
    lib = get_library()
    s = await lib.get_series_by_slug(slug)
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    ch = await lib.get_chapter(s["id"], number)
    if not ch:
        raise HTTPException(status_code=404, detail="Chapter not found")

    # Share-pass validation
    ip_h = hash_ip(_client_ip(request))
    share_valid = False
    if ref:
        import os
        salt = os.environ.get("PV_IP_SALT", "panelverse_ip_salt_v1")
        expected = hashlib.sha256(f"share:{s['id']}:{number}:{salt}".encode()).hexdigest()[:24]
        if ref == expected:
            already = await lib.has_redeemed_share(ip_h, ref)
            if not already:
                share_valid = True

    allowed, reason, quota = await lib.can_open_chapter(
        device_id=did, is_premium_user=is_premium,
        series_id=s["id"], chapter_number=number,
        chapter_requires_premium=ch["requires_premium"],
        share_token_valid=share_valid,
    )

    if not allowed:
        message_map = {
            "premium_only": "This chapter is an early release — available to FlixSyncTV Premium.",
            "weekly_limit": f"You've read {WEEKLY_CHAPTER_LIMIT} chapters this week. Upgrade for unlimited reading.",
            "title_limit": f"Free tier allows up to {WEEKLY_TITLE_LIMIT} different titles per week. Upgrade to read any title.",
            "per_title_limit": f"You've reached {PER_TITLE_LIMIT} chapters of this title this week.",
        }
        return Response(
            content=__build_paywall_json(reason, message_map.get(reason, "Quota exceeded"), quota, "/subscribe"),
            media_type="application/json",
            status_code=402,
        )

    if share_valid:
        await lib.redeem_share(ip_h, ref, s["id"], number)

    await lib.record_read(
        device_id=did, ip_hash=ip_h,
        series_id=s["id"], chapter_number=number,
        is_free_preview=(reason == "free_preview"),
        is_premium_user=is_premium,
        share_redeemed=(reason == "share_pass"),
    )

    soft_prompt = False
    if not is_premium and quota.get("chapters_used", 0) >= 5:
        soft_prompt = True

    return {
        "chapter": ch,
        "access_reason": reason,
        "is_free_preview": reason == "free_preview",
        "is_share_pass": reason == "share_pass",
        "is_premium_user": is_premium,
        "ads_enabled": not is_premium,
        "quota": quota,
        "soft_upgrade_prompt": soft_prompt,
    }


def __build_paywall_json(reason: str, message: str, quota: dict, upgrade_url: str) -> str:
    import json
    return json.dumps({
        "blocked": True,
        "reason": reason,
        "message": message,
        "quota": quota,
        "upgrade_url": upgrade_url,
        "upgrade_cta": "Upgrade to FlixSyncTV Premium",
    })


# ============ Creator Publish Endpoints ============

class PublishSeriesRequest(BaseModel):
    slug: str = Field(..., min_length=3, max_length=80,
                      pattern=r"^[a-z0-9][a-z0-9-]*$",
                      description="URL slug (lowercase, hyphens)")
    title: str = Field(..., min_length=2, max_length=120)
    description: str = ""
    panel_style: str = "western"
    author: Optional[str] = None


class PublishChapterRequest(BaseModel):
    series_id: str
    title: str = Field(..., min_length=1, max_length=200)
    panel_style: str = "western"
    panels: List[dict] = Field(default_factory=list,
                               description="List of panel objects with png_url, psd_url, layers")
    requires_premium: bool = False


@router.post("/publish/series")
async def publish_series(req: PublishSeriesRequest, request: Request, response: Response):
    """Creator publishes a new series. Requires auth (creator role)."""
    user_id = await _detect_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    if req.panel_style not in ("western", "manga", "webtoon"):
        raise HTTPException(status_code=422, detail="panel_style must be western/manga/webtoon")
    lib = get_library()
    s = await lib.publish_series(
        slug=req.slug, title=req.title, description=req.description,
        panel_style=req.panel_style, author=req.author or "Creator",
        creator_id=user_id,
    )
    return {"success": True, "series": s}


@router.post("/publish/chapter")
async def publish_chapter(req: PublishChapterRequest, request: Request):
    """Creator publishes a chapter to a series they own."""
    user_id = await _detect_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    
    from db import db
    s = await db.panelverse_series.find_one({"id": req.series_id}, {"_id": 0})
    if not s:
        raise HTTPException(status_code=404, detail="Series not found")
    if s.get("creator_id") and s.get("creator_id") != user_id:
        raise HTTPException(status_code=403, detail="You can only add chapters to your own series")
    
    lib = get_library()
    ch = await lib.add_chapter(
        series_id=req.series_id, title=req.title,
        panel_style=req.panel_style, panels=req.panels,
        requires_premium=req.requires_premium,
    )
    return {"success": True, "chapter": ch}


@router.get("/my-series")
async def my_series(request: Request):
    """List series owned by the authenticated creator."""
    user_id = await _detect_user_id(request)
    if not user_id:
        raise HTTPException(status_code=401, detail="Authentication required")
    from db import db
    cur = db.panelverse_series.find({"creator_id": user_id}, {"_id": 0})
    items = [s async for s in cur]
    return {"count": len(items), "series": items}
