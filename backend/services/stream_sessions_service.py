"""
Multiroom / concurrent-stream control for FlixSyncTV (added Dec 21 2026).

Idea taken from the IPTV "multiroom" model: one account, many screens, but only as many
screens playing AT THE SAME TIME as the plan allows. Installing the app on more devices is
fine; the limit is on concurrent streams. Each player opens a session, sends a heartbeat
every ~30 s, and closes it when done. A session with no heartbeat for STALE_SECONDS stops
counting, so a TV that lost power doesn't block the household forever.

Storage: MongoDB collection `stream_sessions` (self-hosted, no external service).
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

STALE_SECONDS = 90


def _now() -> datetime:
    return datetime.now(timezone.utc)


def screens_for_user(user_doc: Dict) -> int:
    """How many screens may play at once for this account.

    1. A paid Stripe plan that is active (users.subscription.plan_id) -> the "N device(s)" in its features.
    2. Otherwise the user's subscription_tier -> models.subscription_plans max_devices.
    3. Otherwise the user's own device_limit field, else 1.
    """
    sub = user_doc.get("subscription") or {}
    if sub.get("status") == "active" and sub.get("plan_id"):
        try:
            from routes.stripe_routes import SUBSCRIPTION_PLANS as STRIPE_PLANS
            plan = STRIPE_PLANS.get(sub["plan_id"]) or {}
            for f in plan.get("features", []):
                m = re.match(r"\s*(\d+)\s+devices?\b", f, re.I)
                if m:
                    return int(m.group(1))
        except Exception:  # pragma: no cover - optional catalog
            pass
    tier = user_doc.get("subscription_tier")
    if tier:
        try:
            from models.subscription_plans import SUBSCRIPTION_PLANS, SubscriptionTier
            return SUBSCRIPTION_PLANS[SubscriptionTier(tier)].max_devices
        except Exception:
            pass
    return int(user_doc.get("device_limit") or 1)


class TooManyScreens(Exception):
    def __init__(self, limit: int, active: List[Dict]):
        super().__init__(f"{len(active)} of {limit} screens already playing")
        self.limit, self.active = limit, active


class StreamSessionService:
    def __init__(self, db):
        self.col = db["stream_sessions"]
        self.users = db["users"]

    async def ensure_indexes(self):
        await self.col.create_index([("user_id", 1), ("ended_at", 1)])
        await self.col.create_index("last_seen", expireAfterSeconds=7 * 24 * 3600)  # keep a week of history

    async def _active(self, user_id: str) -> List[Dict]:
        cutoff = _now() - timedelta(seconds=STALE_SECONDS)
        cur = self.col.find({"user_id": user_id, "ended_at": None, "last_seen": {"$gte": cutoff}}, {"_id": 0})
        return [s async for s in cur]

    async def start(self, user_id: str, device_id: str, content_id: Optional[str] = None,
                    device_name: Optional[str] = None) -> Dict:
        user = await self.users.find_one({"id": user_id}, {"_id": 0}) or {"id": user_id}
        if user.get("billing_status") == "suspended":
            raise PermissionError("account suspended")
        limit = screens_for_user(user)
        active = await self._active(user_id)
        # The same device switching titles reuses its screen instead of taking a new one.
        same = [s for s in active if s["device_id"] == device_id]
        if same:
            s = same[0]
            await self.col.update_one({"session_id": s["session_id"]},
                                      {"$set": {"content_id": content_id, "last_seen": _now()}})
            s.update(content_id=content_id)
            return {**s, "limit": limit, "in_use": len(active)}
        if len(active) >= limit:
            raise TooManyScreens(limit, active)
        s = {"session_id": uuid.uuid4().hex, "user_id": user_id, "device_id": device_id,
             "device_name": device_name or device_id, "content_id": content_id,
             "started_at": _now(), "last_seen": _now(), "ended_at": None}
        await self.col.insert_one(dict(s))
        return {**s, "limit": limit, "in_use": len(active) + 1}

    async def heartbeat(self, user_id: str, session_id: str) -> bool:
        r = await self.col.update_one({"session_id": session_id, "user_id": user_id, "ended_at": None},
                                      {"$set": {"last_seen": _now()}})
        return r.matched_count == 1

    async def stop(self, user_id: str, session_id: str) -> bool:
        r = await self.col.update_one({"session_id": session_id, "user_id": user_id, "ended_at": None},
                                      {"$set": {"ended_at": _now()}})
        return r.matched_count == 1

    async def status(self, user_id: str) -> Dict:
        user = await self.users.find_one({"id": user_id}, {"_id": 0}) or {"id": user_id}
        active = await self._active(user_id)
        return {"limit": screens_for_user(user), "in_use": len(active), "screens": active}
