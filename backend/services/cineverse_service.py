"""
FlixSync CineVerse Service
==========================
The Experience + Playback layer.

10 themed theater nodes. Content routed in by genre. Synchronized playback
(server-clock authoritative). Public access; some theaters are premium-only.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ============ Theater Catalog (per CineVerse spec) ============

THEATER_CATALOG: List[Dict[str, Any]] = [
    {"slug": "titan-arena", "name": "Titan Arena", "genre": "kaiju",
     "description": "Towering colossi, city-shaking battles. Motion seats engaged.",
     "motion_seats": True, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-red-900 via-orange-900 to-amber-900", "icon": "Mountain"},
    {"slug": "velocity-theater", "name": "Velocity Theater", "genre": "action",
     "description": "High-octane chases, crashes, kinetic chaos. Motion seats engaged.",
     "motion_seats": True, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-orange-900 via-red-900 to-yellow-900", "icon": "Zap"},
    {"slug": "dreamscape-cinema", "name": "Dreamscape Cinema", "genre": "fantasy_scifi",
     "description": "Worlds beyond. Dragons, starships, the impossible.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-indigo-900 via-purple-900 to-blue-900", "icon": "Sparkles"},
    {"slug": "velvet-stage", "name": "Velvet Stage", "genre": "drama",
     "description": "Quiet rooms, loud hearts. Performances that linger.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-rose-900 via-pink-900 to-purple-900", "icon": "Theater"},
    {"slug": "shadow-hall", "name": "Shadow Hall", "genre": "horror",
     "description": "Black walls. Cold air. Watch at your own risk.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-slate-900 via-zinc-900 to-black", "icon": "Ghost"},
    {"slug": "laugh-lounge", "name": "Laugh Lounge", "genre": "comedy",
     "description": "Open mic energy. Sit close, laugh louder.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-yellow-900 via-amber-900 to-orange-900", "icon": "Smile"},
    {"slug": "aurora-theater", "name": "Aurora Theater", "genre": "animation",
     "description": "Hand-drawn, cell-shaded, painted reality.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-pink-900 via-fuchsia-900 to-sky-900", "icon": "Palette"},
    {"slug": "indie-loft", "name": "Indie Loft", "genre": "indie",
     "description": "Brick walls, projector hum. Stories no studio would touch.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-stone-900 via-neutral-900 to-zinc-900", "icon": "Film"},
    {"slug": "insight-theater", "name": "Insight Theater", "genre": "documentary",
     "description": "Real worlds, real stakes. Slow lights, slow breath.",
     "motion_seats": False, "hd_only": False, "premium_exclusive": False,
     "color_theme": "from-emerald-900 via-teal-900 to-cyan-900", "icon": "BookOpen"},
    {"slug": "prestige-cinema", "name": "Prestige Cinema", "genre": "luxury",
     "description": "Brass railings. Velvet seats. Premium subscribers only.",
     "motion_seats": False, "hd_only": True, "premium_exclusive": True,
     "color_theme": "from-yellow-700 via-amber-700 to-orange-700", "icon": "Crown"},
]


# ============ Genre routing ============
# Maps free-form content genre/tag → theater slug.
GENRE_TO_THEATER: Dict[str, str] = {
    "kaiju": "titan-arena",
    "monster": "titan-arena",
    "giant": "titan-arena",
    "action": "velocity-theater",
    "thriller": "velocity-theater",
    "chase": "velocity-theater",
    "sci-fi": "dreamscape-cinema",
    "scifi": "dreamscape-cinema",
    "fantasy": "dreamscape-cinema",
    "fantasy_scifi": "dreamscape-cinema",
    "space": "dreamscape-cinema",
    "drama": "velvet-stage",
    "romance": "velvet-stage",
    "horror": "shadow-hall",
    "thriller_horror": "shadow-hall",
    "comedy": "laugh-lounge",
    "humor": "laugh-lounge",
    "animation": "aurora-theater",
    "anime": "aurora-theater",
    "indie": "indie-loft",
    "experimental": "indie-loft",
    "documentary": "insight-theater",
    "doc": "insight-theater",
    "biopic": "insight-theater",
    "luxury": "prestige-cinema",
    "premier": "prestige-cinema",
}


def route_to_theater(genre: Optional[str]) -> str:
    """Return the theater slug for a given content genre. Defaults to Indie Loft."""
    if not genre:
        return "indie-loft"
    key = str(genre).lower().strip().replace(" ", "_").replace("-", "_")
    if key in GENRE_TO_THEATER:
        return GENRE_TO_THEATER[key]
    # Loose substring match
    for tag, slug in GENRE_TO_THEATER.items():
        if tag in key or key in tag:
            return slug
    return "indie-loft"


# ============ Models ============

class TheaterContent(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    theater_slug: str
    title: str
    description: str = ""
    video_url: str
    poster_url: Optional[str] = None
    duration_seconds: int = 60
    genre: str = "indie"
    aspect_ratio: str = "21:9"  # CineVerse enforced
    is_hd: bool = False
    is_exclusive: bool = False
    added_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class TheaterState(BaseModel):
    theater_slug: str
    current_content_id: Optional[str] = None
    started_at: Optional[str] = None  # ISO timestamp when current content began
    viewer_count: int = 0
    updated_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# ============ Service ============

DEMO_CONTENT: List[Dict[str, Any]] = [
    # 2 demos per theater so the queue can rotate
    {"theater_slug": "titan-arena", "title": "Leviathan Rises",
     "description": "A 400-foot beast emerges from the harbor at dawn.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
     "duration_seconds": 596, "genre": "kaiju", "is_hd": True},
    {"theater_slug": "titan-arena", "title": "Concrete Tremor",
     "description": "Two titans clash. The city is the casualty.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4",
     "duration_seconds": 15, "genre": "kaiju"},
    {"theater_slug": "velocity-theater", "title": "Crosswind",
     "description": "Three couriers. One rooftop. Zero brakes.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerEscapes.mp4",
     "duration_seconds": 15, "genre": "action"},
    {"theater_slug": "velocity-theater", "title": "Redline",
     "description": "Underground racers in a city built to outrun them.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerFun.mp4",
     "duration_seconds": 60, "genre": "action"},
    {"theater_slug": "dreamscape-cinema", "title": "The Quiet Star",
     "description": "A signal arrives from a star that should not exist.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerJoyrides.mp4",
     "duration_seconds": 15, "genre": "scifi"},
    {"theater_slug": "dreamscape-cinema", "title": "Verdant Crown",
     "description": "A forest queen, a fallen prince, a contract written in roots.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerMeltdowns.mp4",
     "duration_seconds": 15, "genre": "fantasy"},
    {"theater_slug": "velvet-stage", "title": "Letters We Burn",
     "description": "Two strangers. Forty years of unsent mail.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/Sintel.mp4",
     "duration_seconds": 888, "genre": "drama"},
    {"theater_slug": "shadow-hall", "title": "The Lock On Floor Nine",
     "description": "Someone in this hotel never checked out.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/SubaruOutbackOnStreetAndDirt.mp4",
     "duration_seconds": 60, "genre": "horror"},
    {"theater_slug": "laugh-lounge", "title": "The Wedding Singer's Nephew",
     "description": "He's eight. He has the mic. The wedding has plans.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/TearsOfSteel.mp4",
     "duration_seconds": 734, "genre": "comedy"},
    {"theater_slug": "aurora-theater", "title": "Inkwell Sky",
     "description": "A hand-painted journey through twelve impossible weathers.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/VolkswagenGTIReview.mp4",
     "duration_seconds": 15, "genre": "animation"},
    {"theater_slug": "indie-loft", "title": "Tuesday at the Laundromat",
     "description": "Sixty minutes. One quarter machine. Three lives turn.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WeAreGoingOnBullrun.mp4",
     "duration_seconds": 15, "genre": "indie"},
    {"theater_slug": "insight-theater", "title": "Last Light Salt Mines",
     "description": "Inside the world's deepest commercial salt operation.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/WhatCarCanYouGetForAGrand.mp4",
     "duration_seconds": 15, "genre": "documentary"},
    {"theater_slug": "prestige-cinema", "title": "Auric Hour (Premium)",
     "description": "A masterclass in restraint. One scene. One shot. Forty minutes.",
     "video_url": "https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4",
     "duration_seconds": 653, "genre": "luxury", "is_hd": True, "is_exclusive": True},
]


class CineVerseService:
    """MongoDB-backed Experience/Playback layer."""

    def __init__(self):
        self._seeded = False

    def _db(self):
        from db import db
        return db

    async def ensure_seeded(self):
        if self._seeded:
            return
        db = self._db()
        # Theaters
        for t in THEATER_CATALOG:
            existing = await db.cineverse_theaters.find_one({"slug": t["slug"]}, {"_id": 0})
            if not existing:
                await db.cineverse_theaters.insert_one(dict(t))
        # Content
        existing_count = await db.cineverse_content.count_documents({})
        if existing_count == 0:
            for c in DEMO_CONTENT:
                content = TheaterContent(**c).model_dump()
                await db.cineverse_content.insert_one(content)
        # States — one per theater
        for t in THEATER_CATALOG:
            existing_state = await db.cineverse_states.find_one({"theater_slug": t["slug"]}, {"_id": 0})
            if not existing_state:
                # Pick first content for this theater to start playing
                first = await db.cineverse_content.find_one({"theater_slug": t["slug"]}, {"_id": 0})
                state = TheaterState(
                    theater_slug=t["slug"],
                    current_content_id=first["id"] if first else None,
                    started_at=datetime.now(timezone.utc).isoformat() if first else None,
                ).model_dump()
                await db.cineverse_states.insert_one(state)
        self._seeded = True

    # ----- Reads -----

    async def list_theaters(self) -> List[Dict[str, Any]]:
        await self.ensure_seeded()
        return [t async for t in self._db().cineverse_theaters.find({}, {"_id": 0})]

    async def get_theater(self, slug: str) -> Optional[Dict[str, Any]]:
        await self.ensure_seeded()
        return await self._db().cineverse_theaters.find_one({"slug": slug}, {"_id": 0})

    async def get_queue(self, theater_slug: str) -> List[Dict[str, Any]]:
        cur = self._db().cineverse_content.find(
            {"theater_slug": theater_slug}, {"_id": 0}
        ).sort("added_at", 1)
        return [c async for c in cur]

    async def get_content(self, content_id: str) -> Optional[Dict[str, Any]]:
        return await self._db().cineverse_content.find_one({"id": content_id}, {"_id": 0})

    async def get_state(self, theater_slug: str) -> Dict[str, Any]:
        st = await self._db().cineverse_states.find_one({"theater_slug": theater_slug}, {"_id": 0})
        if not st:
            return TheaterState(theater_slug=theater_slug).model_dump()
        return st

    # ----- Synchronized playback -----

    async def get_sync_state(self, theater_slug: str) -> Dict[str, Any]:
        """Return current playback position computed from server clock."""
        state = await self.get_state(theater_slug)
        now = datetime.now(timezone.utc)
        content = None
        if state.get("current_content_id"):
            content = await self.get_content(state["current_content_id"])

        position_seconds = 0.0
        if content and state.get("started_at"):
            started = datetime.fromisoformat(state["started_at"])
            elapsed = (now - started).total_seconds()
            duration = max(1, content["duration_seconds"])
            # Auto-advance to next in queue when current ends
            if elapsed >= duration:
                content, position_seconds = await self._advance_queue(theater_slug, content, elapsed)
            else:
                position_seconds = elapsed

        return {
            "theater_slug": theater_slug,
            "now_playing": content,
            "position_seconds": round(position_seconds, 2),
            "server_time": now.isoformat(),
            "viewer_count": state.get("viewer_count", 0),
        }

    async def _advance_queue(self, theater_slug: str, finished: Dict[str, Any],
                             total_elapsed: float):
        """Advance to next content in queue (round-robin)."""
        queue = await self.get_queue(theater_slug)
        if not queue:
            return finished, 0.0
        # Find current index
        try:
            idx = next(i for i, c in enumerate(queue) if c["id"] == finished["id"])
        except StopIteration:
            idx = -1
        next_idx = (idx + 1) % len(queue)
        next_content = queue[next_idx]
        # Calculate how far we are into the next content
        overflow = total_elapsed - finished["duration_seconds"]
        # Walk forward through the queue if multiple have elapsed
        cursor_idx = next_idx
        while overflow >= queue[cursor_idx]["duration_seconds"]:
            overflow -= queue[cursor_idx]["duration_seconds"]
            cursor_idx = (cursor_idx + 1) % len(queue)
        next_content = queue[cursor_idx]
        new_started = (datetime.now(timezone.utc) -
                       timedelta(seconds=overflow)).isoformat()
        await self._db().cineverse_states.update_one(
            {"theater_slug": theater_slug},
            {"$set": {
                "current_content_id": next_content["id"],
                "started_at": new_started,
                "updated_at": datetime.now(timezone.utc).isoformat(),
            }}
        )
        return next_content, overflow

    async def increment_viewers(self, theater_slug: str, delta: int = 1) -> int:
        await self._db().cineverse_states.update_one(
            {"theater_slug": theater_slug},
            {"$inc": {"viewer_count": delta},
             "$set": {"updated_at": datetime.now(timezone.utc).isoformat()}}
        )
        st = await self.get_state(theater_slug)
        return st.get("viewer_count", 0)

    # ----- Publishing -----

    async def publish_to_theater(
        self, title: str, description: str, video_url: str,
        genre: Optional[str], duration_seconds: int = 60,
        poster_url: Optional[str] = None,
        is_hd: bool = False, is_exclusive: bool = False,
    ) -> Dict[str, Any]:
        """Auto-route content into the right theater by genre."""
        await self.ensure_seeded()
        slug = route_to_theater(genre)
        content = TheaterContent(
            theater_slug=slug, title=title, description=description,
            video_url=video_url, poster_url=poster_url,
            duration_seconds=max(1, int(duration_seconds)),
            genre=genre or "indie", is_hd=is_hd, is_exclusive=is_exclusive,
        ).model_dump()
        # Copy to avoid Mongo mutating _id into our response dict
        to_insert = dict(content)
        await self._db().cineverse_content.insert_one(to_insert)
        return {"theater_slug": slug, "content": content}


_svc: Optional[CineVerseService] = None


def get_cineverse() -> CineVerseService:
    global _svc
    if _svc is None:
        _svc = CineVerseService()
    return _svc
