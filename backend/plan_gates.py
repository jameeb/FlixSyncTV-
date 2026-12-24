"""Plan gates for CreatorOne Studios tools (Dec 24 2026).

Connects each studio tool to the plan rules in models/creator_subscription_plans.py:
- check_feature(user, feature): raise 403 (plan_upgrade_required) when the creator's plan lacks the tool.
- plan_gate(feature, paths): FastAPI dependency for whole routers. It checks writes only (POST/PUT/PATCH/DELETE),
  so info and listing pages stay readable; writes need a signed-in creator whose plan includes the tool.
- use_weekly_minutes / refund_weekly_seconds: the shared OmniAnime + PanelVerse weekly minutes (Pro: 60 a week,
  Premium/Ultimate: full access, Basic: none). Owner/admin accounts are never limited.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone
from typing import Dict, Iterable, Optional

from fastapi import Depends, HTTPException, Request

from models.creator_subscription_plans import (
    FEATURES, CreatorTier, can_use_feature, get_creator_plan_features, is_owner_or_admin, tier_for_user,
    weekly_minutes_limit,
)

LABELS = {
    "creatorone": "CreatorOne", "realtimeone": "Realtimeone", "easyedit": "EasyEdit",
    "realtime_easyedit": "RealTimeEasyEdit", "pictureme": "PictureMe", "filmhub_export": "Filmhub export",
    "flixsynctv_publishing": "Publishing to FlixSyncTV", "season_maker": "Season Maker", "movie_maker": "Movie Maker",
    "public_mode": "Public Mode", "reality_tv_show_maker": "Reality TV Show Maker", "pipeline_studio": "Pipeline Studio",
    "omnianime": "OmniAnime", "panelverse": "PanelVerse", "cineverse": "CineVerse", "skyreel": "SkyReel",
    "longlive": "LongLive",
}
PLAN_NAMES = {CreatorTier.BASIC: "Basic", CreatorTier.PRO: "Pro", CreatorTier.PREMIUM: "Premium",
              CreatorTier.ULTIMATE: "Ultimate"}
_ORDER = [CreatorTier.BASIC, CreatorTier.PRO, CreatorTier.PREMIUM, CreatorTier.ULTIMATE]
WRITE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
WEEKLY_COLLECTION = "studio_weekly_usage"
WEEKLY_GROUP = "omnianime_panelverse"


def lowest_plan(feature: str) -> CreatorTier:
    for t in _ORDER:
        if FEATURES[feature](get_creator_plan_features(t)):
            return t
    return CreatorTier.ULTIMATE


def check_feature(user: Optional[Dict], feature: str) -> None:
    if can_use_feature(user, feature):
        return
    have, need = PLAN_NAMES[tier_for_user(user)], PLAN_NAMES[lowest_plan(feature)]
    label = LABELS.get(feature, feature)
    raise HTTPException(status_code=403, detail={
        "error": "plan_upgrade_required", "feature": feature, "tool": label, "your_plan": have, "needed_plan": need,
        "message": f"{label} isn't included in the {have} plan. It starts on {need}.",
    })


def plan_gate(feature: str, paths: Optional[Iterable[str]] = None):
    """Router dependency: writes need a signed-in user whose plan includes `feature`.
    With `paths`, only request paths ending in one of them are gated."""
    from ecosystem.common import _bearer, current_user  # same JWT secret and user lookup as the rest of the API

    suffixes = tuple(paths or ())

    async def _gate(request: Request, creds=Depends(_bearer)):
        if request.method not in WRITE_METHODS:
            return None
        if suffixes and not request.url.path.rstrip("/").endswith(suffixes):
            return None
        user = await current_user(creds)
        check_feature(user, feature)
        request.state.plan_user = user
        return user

    _gate.__name__ = f"plan_gate_{feature}"
    return _gate


def week_key(now: Optional[datetime] = None) -> str:
    y, w, _ = (now or datetime.now(timezone.utc)).isocalendar()
    return f"{y}-W{w:02d}"


async def _ensure_index(db) -> None:
    try:
        await db[WEEKLY_COLLECTION].create_index([("user_id", 1), ("group", 1), ("week", 1)], unique=True)
    except Exception:  # index already there, or a mock database without index support
        pass


async def use_weekly_minutes(db, user: Optional[Dict], tool: str, seconds: float,
                             now: Optional[datetime] = None) -> Dict:
    """Take `seconds` from the creator's weekly OmniAnime/PanelVerse allowance, or raise 403."""
    check_feature(user, tool)
    limit_min = weekly_minutes_limit(user, tool)
    if limit_min < 0:
        return {"unlimited": True, "seconds_charged": 0}
    cap, secs = limit_min * 60, int(math.ceil(max(0.0, float(seconds))))
    key = {"user_id": (user or {}).get("id"), "group": WEEKLY_GROUP, "week": week_key(now)}

    def _limit_error(used: int):
        raise HTTPException(status_code=403, detail={
            "error": "weekly_limit_reached", "tool": LABELS[tool], "limit_minutes": limit_min,
            "used_minutes": round(used / 60, 2), "requested_minutes": round(secs / 60, 2),
            "message": f"This would go past your {limit_min} minutes a week of OmniAnime and PanelVerse. "
                       f"Premium has full access.",
        })

    if secs > cap:
        _limit_error(0)
    await _ensure_index(db)
    try:
        await db[WEEKLY_COLLECTION].update_one(key, {"$setOnInsert": {"seconds_used": 0}}, upsert=True)
    except Exception as exc:  # two first-uses racing: the other one created the row
        if "duplicate" not in str(exc).lower() and "E11000" not in str(exc):
            raise
    r = await db[WEEKLY_COLLECTION].update_one({**key, "seconds_used": {"$lte": cap - secs}},
                                                {"$inc": {"seconds_used": secs}})
    if getattr(r, "modified_count", 0) != 1:
        doc = await db[WEEKLY_COLLECTION].find_one(key) or {}
        _limit_error(int(doc.get("seconds_used", 0)))
    doc = await db[WEEKLY_COLLECTION].find_one(key) or {}
    return {"unlimited": False, "seconds_charged": secs, "seconds_used": int(doc.get("seconds_used", 0)),
            "limit_seconds": cap, "week": key["week"]}


async def refund_weekly_seconds(db, user: Optional[Dict], charge: Dict, now: Optional[datetime] = None) -> None:
    """Give back a weekly charge when the render it paid for failed."""
    secs = int((charge or {}).get("seconds_charged") or 0)
    if secs <= 0 or is_owner_or_admin(user):
        return
    key = {"user_id": (user or {}).get("id"), "group": WEEKLY_GROUP, "week": charge.get("week") or week_key(now)}
    await db[WEEKLY_COLLECTION].update_one({**key, "seconds_used": {"$gte": secs}}, {"$inc": {"seconds_used": -secs}})
