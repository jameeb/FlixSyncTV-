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

Tracking:
    Anonymous device id via cookie (`pv_did`) — fallback hashed IP.
    Cookie is the source of truth; IP hash is the cross-check.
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
FREE_PREVIEW_CHAPTERS = 3  # First N chapters of every series are free.


# ============ Models ============

class Chapter(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    series_id: str
    number: int  # 1-indexed
    title: str
    cover_url: Optional[str] = None
    panels: List[Dict[str, Any]] = Field(default_factory=list)  # [{png_url, psd_url, layers}]
    panel_style: str = "western"  # western | manga | webtoon
    requires_premium: bool = False  # early release / exclusive
    published_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class Series(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    slug: str
    title: str
    description: str = ""
    cover_url: Optional[str] = None
    author: str = "FlixSync Studios"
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
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ============ Helpers ============

def hash_ip(ip: str) -> str:
    salt = os.environ.get("PV_IP_SALT", "panelverse_ip_salt_v1")
    return hashlib.sha256(f"{salt}:{ip}".encode()).hexdigest()[:16]


def start_of_week_utc(now: Optional[datetime] = None) -> datetime:
    """Sunday 00:00 UTC of the current week."""
    now = now or datetime.now(timezone.utc)
    # Python's weekday(): Monday=0…Sunday=6. We want days back to last Sunday.
    days_back = (now.weekday() + 1) % 7  # Sun=0 days back
    sow = (now - timedelta(days=days_back)).replace(hour=0, minute=0, second=0, microsecond=0)
    return sow


def next_week_reset_iso() -> str:
    return (start_of_week_utc() + timedelta(days=7)).isoformat()


# ============ Service ============

class PanelVerseLibraryService:
    """In-memory library (persistable to Mongo later). Idempotent seed on init."""

    def __init__(self):
        self.series: Dict[str, Series] = {}
        self.series_by_slug: Dict[str, Series] = {}
        self.chapters_by_series: Dict[str, List[Chapter]] = {}
        self.read_events: List[ReadEvent] = []
        self._seed_demo_content()

    def _seed_demo_content(self):
        """Seed a few example series so the page is alive on first load."""
        demo = [
            {
                "slug": "midnight-vigil",
                "title": "Midnight Vigil",
                "description": "A masked guardian uncovers a city of buried secrets.",
                "panel_style": "western",
                "chapters": 12,
            },
            {
                "slug": "kage-no-kishi",
                "title": "Kage no Kishi",
                "description": "A warrior bound to shadow steel hunts the seven blades.",
                "panel_style": "manga",
                "chapters": 8,
            },
            {
                "slug": "starlit-cafe",
                "title": "The Starlit Café",
                "description": "Three baristas, a haunted espresso machine, and a love that bends time.",
                "panel_style": "webtoon",
                "chapters": 6,
            },
        ]
        for entry in demo:
            s = Series(
                slug=entry["slug"],
                title=entry["title"],
                description=entry["description"],
                panel_style=entry["panel_style"],
                chapter_count=entry["chapters"],
            )
            self.series[s.id] = s
            self.series_by_slug[s.slug] = s
            chapters: List[Chapter] = []
            for n in range(1, entry["chapters"] + 1):
                ch = Chapter(
                    series_id=s.id,
                    number=n,
                    title=f"Chapter {n}",
                    panel_style=s.panel_style,
                    # Last 2 chapters of each series are early-release / premium only.
                    requires_premium=(n > entry["chapters"] - 2),
                )
                chapters.append(ch)
            self.chapters_by_series[s.id] = chapters

    # ----- Reads / Queries -----

    def list_series(self) -> List[Series]:
        return list(self.series.values())

    def get_series_by_slug(self, slug: str) -> Optional[Series]:
        return self.series_by_slug.get(slug)

    def get_chapters(self, series_id: str) -> List[Chapter]:
        return self.chapters_by_series.get(series_id, [])

    def get_chapter(self, series_id: str, number: int) -> Optional[Chapter]:
        for ch in self.get_chapters(series_id):
            if ch.number == number:
                return ch
        return None

    # ----- Quota -----

    def _week_events(self, device_id: str) -> List[ReadEvent]:
        sow = start_of_week_utc().isoformat()
        return [e for e in self.read_events
                if e.device_id == device_id and e.timestamp >= sow and not e.is_free_preview]

    def quota_status(self, device_id: str, is_premium_user: bool) -> Dict[str, Any]:
        """Return current week usage."""
        if is_premium_user:
            return {
                "premium": True,
                "unlimited": True,
                "chapters_used": 0,
                "chapters_remaining": -1,
                "titles_used": 0,
                "titles_remaining": -1,
                "per_title_used": {},
                "resets_at": next_week_reset_iso(),
                "weekly_limit": None,
            }
        events = self._week_events(device_id)
        per_title: Dict[str, int] = {}
        for e in events:
            per_title[e.series_id] = per_title.get(e.series_id, 0) + 1
        return {
            "premium": False,
            "unlimited": False,
            "chapters_used": len(events),
            "chapters_remaining": max(0, WEEKLY_CHAPTER_LIMIT - len(events)),
            "titles_used": len(per_title),
            "titles_remaining": max(0, WEEKLY_TITLE_LIMIT - len(per_title)),
            "per_title_used": per_title,
            "resets_at": next_week_reset_iso(),
            "weekly_limit": WEEKLY_CHAPTER_LIMIT,
        }

    def can_open_chapter(
        self,
        device_id: str,
        is_premium_user: bool,
        series_id: str,
        chapter_number: int,
        chapter_requires_premium: bool,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Returns (allowed, reason, quota_status).
        reason ∈ {"free_preview","premium","ok","premium_only","weekly_limit","title_limit","per_title_limit"}
        """
        # Premium chapter — requires subscription regardless of quota
        if chapter_requires_premium and not is_premium_user:
            return False, "premium_only", self.quota_status(device_id, is_premium_user)

        # Free preview (first N chapters) — always allowed
        if chapter_number <= FREE_PREVIEW_CHAPTERS:
            return True, "free_preview", self.quota_status(device_id, is_premium_user)

        # Premium user — unlimited
        if is_premium_user:
            return True, "premium", self.quota_status(device_id, is_premium_user)

        # Quota checks
        events = self._week_events(device_id)
        if len(events) >= WEEKLY_CHAPTER_LIMIT:
            return False, "weekly_limit", self.quota_status(device_id, is_premium_user)

        titles_seen = {e.series_id for e in events}
        if series_id not in titles_seen and len(titles_seen) >= WEEKLY_TITLE_LIMIT:
            return False, "title_limit", self.quota_status(device_id, is_premium_user)

        per_title_count = sum(1 for e in events if e.series_id == series_id)
        if per_title_count >= PER_TITLE_LIMIT:
            return False, "per_title_limit", self.quota_status(device_id, is_premium_user)

        return True, "ok", self.quota_status(device_id, is_premium_user)

    def record_read(
        self,
        device_id: str,
        ip_hash: str,
        series_id: str,
        chapter_number: int,
        is_free_preview: bool,
        is_premium_user: bool,
    ) -> ReadEvent:
        evt = ReadEvent(
            device_id=device_id,
            ip_hash=ip_hash,
            series_id=series_id,
            chapter_number=chapter_number,
            is_free_preview=is_free_preview,
            is_premium_user=is_premium_user,
        )
        self.read_events.append(evt)
        return evt


_library: Optional[PanelVerseLibraryService] = None


def get_library() -> PanelVerseLibraryService:
    global _library
    if _library is None:
        _library = PanelVerseLibraryService()
    return _library
