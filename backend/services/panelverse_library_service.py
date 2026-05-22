"""
PanelVerse Library Service
==========================
Reader-facing chapter library with the new monetization model:

  FREE (no account):
    - 10 chapter opens per CALENDAR WEEK (Sun 00:00 UTC reset)
    - ≤10 per title AND ≤2 distinct titles AND ≤10 total per week
    - First 3 chapters of every series are ALWAYS FREE (do not count)
    - Ads served (handled in UI)

  PREMIUM (FlixSyncTV subscription_tier == 'premium'):
    - Unlimited reads, no quota
    - No ads
    - Early-release / exclusive flag respected

  VIRAL SHARE PASS:
    - Single-use redemption (1 chapter free per IP, redeemable once)
    - Issued via `?ref=share` link; tracked in Mongo.

Tracking:
    Anonymous device id via cookie (`pv_did`) — fallback hashed IP.
    Cookie is the source of truth; IP hash is the cross-check.

Persistence:
    Backed by MongoDB collections:
      - panelverse_series
      - panelverse_chapters
      - panelverse_reads
      - panelverse_share_redemptions
    Demo series are upserted on startup (idempotent).
"""

from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone, timedelta
from typing import Any, Dict, List, Optional, Tuple

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

WEEKLY_CHAPTER_LIMIT = 10
WEEKLY_TITLE_LIMIT = 2
PER_TITLE_LIMIT = 10
FREE_PREVIEW_CHAPTERS = 3


class Chapter(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    series_id: str
    number: int
    title: str
    cover_url: Optional[str] = None
    panels: List[Dict[str, Any]] = Field(default_factory=list)
    panel_style: str = "western"
    requires_premium: bool = False
    published_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Series(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    slug: str
    title: str
    description: str = ""
    cover_url: Optional[str] = None
    author: str = "FlixSync Studios"
    creator_id: Optional[str] = None
    panel_style: str = "western"
    chapter_count: int = 0
    published_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class ReadEvent(BaseModel):
    device_id: str
    ip_hash: str
    series_id: str
    chapter_number: int
    is_free_preview: bool
    is_premium_user: bool
    share_redeemed: bool = False
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ----- Helpers -----

def hash_ip(ip: str) -> str:
    salt = os.environ.get("PV_IP_SALT", "panelverse_ip_salt_v1")
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()[:16]


def start_of_week_utc(now: Optional[datetime] = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    days_back = (now.weekday() + 1) % 7
    return (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)


def next_week_reset_iso() -> str:
    return (start_of_week_utc() + timedelta(days=7)).isoformat()


# ----- Service -----

DEMO_SEED = [
    {"slug": "midnight-vigil", "title": "Midnight Vigil",
     "description": "A masked guardian uncovers a city of buried secrets.",
     "panel_style": "western", "chapters": 12},
    {"slug": "kage-no-kishi", "title": "Kage no Kishi",
     "description": "A warrior bound to shadow steel hunts the seven blades.",
     "panel_style": "manga", "chapters": 8},
    {"slug": "starlit-cafe", "title": "The Starlit Café",
     "description": "Three baristas, a haunted espresso machine, and a love that bends time.",
     "panel_style": "webtoon", "chapters": 6},
]


class PanelVerseLibraryService:
    """MongoDB-backed library service."""

    def __init__(self):
        self._seeded = False

    def _db(self):
        from db import db
        return db

    async def ensure_seeded(self):
        if self._seeded:
            return
        db = self._db()
        for entry in DEMO_SEED:
            existing = await db.panelverse_series.find_one({"slug": entry["slug"]}, {"_id": 0})
            if existing:
                continue
            s = Series(
                slug=entry["slug"],
                title=entry["title"],
                description=entry["description"],
                panel_style=entry["panel_style"],
                chapter_count=entry["chapters"],
            )
            await db.panelverse_series.insert_one(s.model_dump())
            for n in range(1, entry["chapters"] + 1):
                ch = Chapter(
                    series_id=s.id,
                    number=n,
                    title=f"Chapter {n}",
                    panel_style=s.panel_style,
                    requires_premium=(n > entry["chapters"] - 2),
                )
                await db.panelverse_chapters.insert_one(ch.model_dump())
            logger.info(f"Seeded series: {s.slug}")
        self._seeded = True

    # ----- Reads -----

    async def list_series(self) -> List[Dict[str, Any]]:
        await self.ensure_seeded()
        return [s async for s in self._db().panelverse_series.find({}, {"_id": 0})]

    async def get_series_by_slug(self, slug: str) -> Optional[Dict[str, Any]]:
        return await self._db().panelverse_series.find_one({"slug": slug}, {"_id": 0})

    async def get_chapters(self, series_id: str) -> List[Dict[str, Any]]:
        return [c async for c in self._db().panelverse_chapters
                .find({"series_id": series_id}, {"_id": 0}).sort("number", 1)]

    async def get_chapter(self, series_id: str, number: int) -> Optional[Dict[str, Any]]:
        return await self._db().panelverse_chapters.find_one(
            {"series_id": series_id, "number": number}, {"_id": 0}
        )

    # ----- Quota -----

    async def _week_events(self, device_id: str) -> List[Dict[str, Any]]:
        sow = start_of_week_utc().isoformat()
        cur = self._db().panelverse_reads.find(
            {"device_id": device_id, "timestamp": {"$gte": sow}, "is_free_preview": False,
             "share_redeemed": {"$ne": True}},
            {"_id": 0}
        )
        return [e async for e in cur]

    async def quota_status(self, device_id: str, is_premium_user: bool) -> Dict[str, Any]:
        if is_premium_user:
            return {
                "premium": True, "unlimited": True,
                "chapters_used": 0, "chapters_remaining": -1,
                "titles_used": 0, "titles_remaining": -1,
                "per_title_used": {}, "resets_at": next_week_reset_iso(),
                "weekly_limit": None,
            }
        events = await self._week_events(device_id)
        per_title: Dict[str, int] = {}
        for e in events:
            per_title[e["series_id"]] = per_title.get(e["series_id"], 0) + 1
        return {
            "premium": False, "unlimited": False,
            "chapters_used": len(events),
            "chapters_remaining": max(0, WEEKLY_CHAPTER_LIMIT - len(events)),
            "titles_used": len(per_title),
            "titles_remaining": max(0, WEEKLY_TITLE_LIMIT - len(per_title)),
            "per_title_used": per_title,
            "resets_at": next_week_reset_iso(),
            "weekly_limit": WEEKLY_CHAPTER_LIMIT,
        }

    async def can_open_chapter(
        self, device_id: str, is_premium_user: bool,
        series_id: str, chapter_number: int, chapter_requires_premium: bool,
        share_token_valid: bool = False,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        if chapter_requires_premium and not is_premium_user:
            return False, "premium_only", await self.quota_status(device_id, is_premium_user)
        if chapter_number <= FREE_PREVIEW_CHAPTERS:
            return True, "free_preview", await self.quota_status(device_id, is_premium_user)
        if is_premium_user:
            return True, "premium", await self.quota_status(device_id, is_premium_user)
        if share_token_valid:
            return True, "share_pass", await self.quota_status(device_id, is_premium_user)

        events = await self._week_events(device_id)
        if len(events) >= WEEKLY_CHAPTER_LIMIT:
            return False, "weekly_limit", await self.quota_status(device_id, is_premium_user)
        titles_seen = {e["series_id"] for e in events}
        if series_id not in titles_seen and len(titles_seen) >= WEEKLY_TITLE_LIMIT:
            return False, "title_limit", await self.quota_status(device_id, is_premium_user)
        per_title_count = sum(1 for e in events if e["series_id"] == series_id)
        if per_title_count >= PER_TITLE_LIMIT:
            return False, "per_title_limit", await self.quota_status(device_id, is_premium_user)
        return True, "ok", await self.quota_status(device_id, is_premium_user)

    async def record_read(
        self, device_id: str, ip_hash: str, series_id: str,
        chapter_number: int, is_free_preview: bool, is_premium_user: bool,
        share_redeemed: bool = False,
    ) -> Dict[str, Any]:
        evt = ReadEvent(
            device_id=device_id, ip_hash=ip_hash,
            series_id=series_id, chapter_number=chapter_number,
            is_free_preview=is_free_preview, is_premium_user=is_premium_user,
            share_redeemed=share_redeemed,
        ).model_dump()
        await self._db().panelverse_reads.insert_one(evt)
        return evt

    # ----- Recent reads (Continue Reading shelf) -----

    async def recent_reads(self, device_id: str, limit: int = 6) -> List[Dict[str, Any]]:
        """Return the device's most recently-read series with last chapter number."""
        cur = self._db().panelverse_reads.find(
            {"device_id": device_id}, {"_id": 0}
        ).sort("timestamp", -1).limit(200)
        seen: Dict[str, Dict[str, Any]] = {}
        async for r in cur:
            sid = r["series_id"]
            if sid not in seen:
                seen[sid] = r
            if len(seen) >= limit:
                break
        out: List[Dict[str, Any]] = []
        for sid, evt in seen.items():
            s = await self._db().panelverse_series.find_one({"id": sid}, {"_id": 0})
            if s:
                out.append({
                    "series": s,
                    "last_chapter": evt["chapter_number"],
                    "last_read_at": evt["timestamp"],
                })
        return out

    # ----- Share pass redemption -----

    async def has_redeemed_share(self, ip_hash: str, share_token: str) -> bool:
        rec = await self._db().panelverse_share_redemptions.find_one(
            {"ip_hash": ip_hash, "token": share_token}, {"_id": 0}
        )
        return rec is not None

    async def redeem_share(self, ip_hash: str, share_token: str,
                           series_id: str, chapter_number: int) -> None:
        await self._db().panelverse_share_redemptions.insert_one({
            "ip_hash": ip_hash,
            "token": share_token,
            "series_id": series_id,
            "chapter_number": chapter_number,
            "redeemed_at": datetime.now(timezone.utc).isoformat(),
        })

    # ----- Creator publish flow -----

    async def publish_series(
        self, slug: str, title: str, description: str,
        panel_style: str, author: str, creator_id: Optional[str] = None
    ) -> Dict[str, Any]:
        existing = await self._db().panelverse_series.find_one({"slug": slug}, {"_id": 0})
        if existing:
            return existing
        s = Series(
            slug=slug, title=title, description=description,
            panel_style=panel_style, author=author, creator_id=creator_id,
            chapter_count=0,
        )
        await self._db().panelverse_series.insert_one(s.model_dump())
        return s.model_dump()

    async def add_chapter(
        self, series_id: str, title: str, panel_style: str,
        panels: List[Dict[str, Any]], requires_premium: bool = False,
    ) -> Dict[str, Any]:
        s = await self._db().panelverse_series.find_one({"id": series_id}, {"_id": 0})
        if not s:
            raise ValueError("Series not found")
        # Next chapter number = current count + 1
        next_num = (s.get("chapter_count") or 0) + 1
        ch = Chapter(
            series_id=series_id, number=next_num, title=title,
            panel_style=panel_style, panels=panels,
            requires_premium=requires_premium,
        )
        await self._db().panelverse_chapters.insert_one(ch.model_dump())
        await self._db().panelverse_series.update_one(
            {"id": series_id},
            {"$set": {"chapter_count": next_num}}
        )
        return ch.model_dump()


_library: Optional[PanelVerseLibraryService] = None


def get_library() -> PanelVerseLibraryService:
    global _library
    if _library is None:
        _library = PanelVerseLibraryService()
    return _library
