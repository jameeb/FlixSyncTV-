"""
CineVerse Routes
================
Experience + Playback layer endpoints.

Mounted under /api/cineverse/*
"""

import logging
from typing import Optional

from fastapi import APIRouter, Request, HTTPException
from pydantic import BaseModel, Field

from services.cineverse_service import get_cineverse, route_to_theater

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/cineverse", tags=["CineVerse"])


async def _detect_premium(request: Request) -> bool:
    """Same logic as PanelVerse library — premium subscribers bypass gates."""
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


@router.get("/info")
async def info():
    return {
        "name": "FlixSync CineVerse",
        "tagline": "Virtual Cinema Operating System",
        "layers": [
            "Experience (VR CineVerse Plaza)",
            "Playback (10 themed theaters)",
            "Orchestration (CreatorOne)",
            "Execution (Engine chain)",
            "Infrastructure (Compute + scaling)",
        ],
        "aspect_ratio_enforced": "21:9",
        "resolutions": {"premium": "5120x2160", "standard": "3440x1440", "performance": "2560x1080"},
        "access": "public free · premium for HD/exclusive theaters",
    }


@router.get("/theaters")
async def list_theaters(request: Request):
    """List all 10 theaters with current 'now playing' summaries."""
    svc = get_cineverse()
    theaters = await svc.list_theaters()
    is_premium = await _detect_premium(request)
    out = []
    for t in theaters:
        sync = await svc.get_sync_state(t["slug"])
        out.append({
            **t,
            "now_playing": sync["now_playing"]["title"] if sync["now_playing"] else None,
            "viewer_count": sync.get("viewer_count", 0),
            "accessible": (not t.get("premium_exclusive")) or is_premium,
        })
    return {"count": len(out), "theaters": out, "is_premium_user": is_premium}


@router.get("/theaters/{slug}")
async def theater_detail(slug: str, request: Request):
    svc = get_cineverse()
    t = await svc.get_theater(slug)
    if not t:
        raise HTTPException(status_code=404, detail="Theater not found")
    is_premium = await _detect_premium(request)
    if t.get("premium_exclusive") and not is_premium:
        raise HTTPException(
            status_code=402,
            detail={
                "blocked": True,
                "reason": "premium_only",
                "message": f"{t['name']} is reserved for FlixSyncTV Premium subscribers.",
                "upgrade_url": "/subscribe",
                "upgrade_cta": "Upgrade to FlixSyncTV Premium",
            },
        )
    queue = await svc.get_queue(slug)
    sync = await svc.get_sync_state(slug)
    return {
        "theater": t,
        "queue": queue,
        "sync": sync,
        "is_premium_user": is_premium,
        "hd_locked": t.get("hd_only") and not is_premium,
    }


@router.get("/theaters/{slug}/sync")
async def get_sync(slug: str, request: Request):
    """Get current playback position. Clients poll this for sync."""
    svc = get_cineverse()
    t = await svc.get_theater(slug)
    if not t:
        raise HTTPException(status_code=404, detail="Theater not found")
    is_premium = await _detect_premium(request)
    if t.get("premium_exclusive") and not is_premium:
        raise HTTPException(status_code=402, detail="Premium-only theater")
    return await svc.get_sync_state(slug)


@router.post("/theaters/{slug}/join")
async def join_theater(slug: str, request: Request):
    svc = get_cineverse()
    t = await svc.get_theater(slug)
    if not t:
        raise HTTPException(status_code=404, detail="Theater not found")
    is_premium = await _detect_premium(request)
    if t.get("premium_exclusive") and not is_premium:
        raise HTTPException(status_code=402, detail="Premium-only theater")
    count = await svc.increment_viewers(slug, +1)
    return {"theater_slug": slug, "viewer_count": count}


@router.post("/theaters/{slug}/leave")
async def leave_theater(slug: str):
    svc = get_cineverse()
    count = await svc.increment_viewers(slug, -1)
    return {"theater_slug": slug, "viewer_count": max(0, count)}


# ----- Routing helper -----

@router.get("/route")
async def route_genre(genre: str):
    """Preview which theater a given genre would route to."""
    return {"genre": genre, "theater_slug": route_to_theater(genre)}


# ----- Publishing (creator/admin) -----

class PublishRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=200)
    description: str = ""
    video_url: str
    genre: Optional[str] = "indie"
    duration_seconds: int = Field(60, ge=1, le=36000)
    poster_url: Optional[str] = None
    is_hd: bool = False
    is_exclusive: bool = False


from fastapi import Depends as _Depends
from ecosystem.common import current_admin as _current_admin


@router.post("/publish")
async def publish_to_cineverse(req: PublishRequest, admin: dict = _Depends(_current_admin)):
    """Auto-route a piece of content to the right theater by genre. Admin only (Dec 22 2026): creators publish
    through CreatorOne Studios -> FlixSyncTV review, which keeps the age and approval checks."""
    svc = get_cineverse()
    result = await svc.publish_to_theater(
        title=req.title, description=req.description, video_url=req.video_url,
        genre=req.genre, duration_seconds=req.duration_seconds,
        poster_url=req.poster_url, is_hd=req.is_hd, is_exclusive=req.is_exclusive,
    )
    return {"success": True, **result}
