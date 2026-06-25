"""
PictureBoardus — Storyboard Engine
====================================
Section 8 of Creator One Cinema Studios.
Scene → shot breakdown → camera selection → prompt → storyboard frame.

Stub: returns prompt + a placeholder image URL. Real PictureMe integration
plugs in later.

Mounts under /api/storyboard/*.
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/storyboard", tags=["PictureBoardus"])

STORYBOARDS_COLLECTION = "storyboards"


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

class Shot(BaseModel):
    shot_id: Optional[str] = None
    shot_label: str
    lens_mm: str = "35-50mm"
    framing: str = "medium"
    movement: str = "static"
    emotion: str = "neutral"
    notes: str = ""


class BreakdownRequest(BaseModel):
    scene_title: str = Field(..., min_length=1)
    scene_text: str = Field(..., min_length=1)
    shots: Optional[List[Shot]] = None  # If absent, we auto-derive 4 default shots
    resolution: str = "3840x2160"
    art_style: str = "cinematic, photoreal, film grain"


class StoryboardFrame(BaseModel):
    shot_id: str
    shot_label: str
    camera: str
    lens_mm: str
    framing: str
    movement: str
    emotion: str
    resolution: str
    prompt: str
    image_url: str  # Placeholder URL (no real render yet)


class BreakdownResponse(BaseModel):
    storyboard_id: str
    scene_title: str
    frame_count: int
    resolution: str
    art_style: str
    frames: List[StoryboardFrame]


# ─────────────────────────────────────────────────────────────────────────
# Prompt composer
# ─────────────────────────────────────────────────────────────────────────

def _compose_prompt(scene_text: str, shot: Shot, art_style: str, resolution: str) -> str:
    snippet = scene_text.strip().replace("\n", " ")
    if len(snippet) > 220:
        snippet = snippet[:220] + "…"
    return (
        f"{shot.shot_label}: {snippet} "
        f"| Shot: {shot.framing} on {shot.lens_mm}, {shot.movement}. "
        f"Emotion: {shot.emotion}. Style: {art_style}. "
        f"Aspect: {resolution}. {shot.notes}"
    ).strip()


def _placeholder_url(shot_label: str, idx: int) -> str:
    seed = abs(hash(f"{shot_label}-{idx}")) % 10000
    return f"https://picsum.photos/seed/{seed}/1280/720"


def _default_shots() -> List[Shot]:
    return [
        Shot(shot_label="Establishing",   lens_mm="24-35mm", framing="wide",         movement="crane",         emotion="awe",     notes="Set the world."),
        Shot(shot_label="Subject Reveal", lens_mm="35-50mm", framing="medium",       movement="tracking",      emotion="tension", notes="Find the protagonist."),
        Shot(shot_label="Emotional Close",lens_mm="50-85mm", framing="close-up",     movement="slow push-in",  emotion="emotion", notes="Hold the eyes."),
        Shot(shot_label="Closing Beat",   lens_mm="24-35mm", framing="medium wide",  movement="static",        emotion="resolve", notes="Land the scene."),
    ]


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    return {
        "engine": "PictureBoardus",
        "tagline": "Scenes become storyboards — every shot, every lens, every beat.",
        "supported_resolutions": ["1920x1080", "2560x1440", "3840x2160", "2560x1080", "3440x1440", "5120x2160"],
        "art_style_defaults": [
            "cinematic, photoreal, film grain",
            "anime, cell-shaded, 2.5D",
            "ink wash, monochrome",
            "noir, low key lighting",
            "kaiju concept art",
        ],
        "preview_mode": True,
        "preview_note": "Frames are placeholder thumbnails. Real PictureMe render activates on deploy.",
    }


@router.post("/breakdown", response_model=BreakdownResponse)
async def breakdown(req: BreakdownRequest):
    shots = req.shots or _default_shots()
    frames: List[StoryboardFrame] = []
    for idx, s in enumerate(shots):
        sid = s.shot_id or str(uuid.uuid4())
        camera_desc = f"{s.framing} · {s.movement}"
        frames.append(StoryboardFrame(
            shot_id=sid,
            shot_label=s.shot_label,
            camera=camera_desc,
            lens_mm=s.lens_mm,
            framing=s.framing,
            movement=s.movement,
            emotion=s.emotion,
            resolution=req.resolution,
            prompt=_compose_prompt(req.scene_text, s, req.art_style, req.resolution),
            image_url=_placeholder_url(s.shot_label, idx),
        ))
    response = BreakdownResponse(
        storyboard_id=str(uuid.uuid4()),
        scene_title=req.scene_title,
        frame_count=len(frames),
        resolution=req.resolution,
        art_style=req.art_style,
        frames=frames,
    )
    try:
        from datetime import datetime, timezone
        await db[STORYBOARDS_COLLECTION].insert_one({
            **response.model_dump(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        logger.warning("Storyboard persistence failed", exc_info=True)
    return response


@router.get("/list")
async def list_storyboards(limit: int = 20):
    limit = max(1, min(100, limit))
    cursor = db[STORYBOARDS_COLLECTION].find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = [j async for j in cursor]
    return {"count": len(items), "storyboards": items}


@router.get("/list/{storyboard_id}")
async def get_storyboard(storyboard_id: str):
    doc = await db[STORYBOARDS_COLLECTION].find_one({"storyboard_id": storyboard_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Storyboard not found")
    return doc


@router.post("/frame")
async def single_frame(shot: Shot, scene_text: str = "", art_style: str = "cinematic, photoreal", resolution: str = "1920x1080"):
    """Generate a single storyboard frame (for in-place regeneration)."""
    if not scene_text.strip():
        raise HTTPException(status_code=422, detail="scene_text required")
    sid = shot.shot_id or str(uuid.uuid4())
    return StoryboardFrame(
        shot_id=sid,
        shot_label=shot.shot_label,
        camera=f"{shot.framing} · {shot.movement}",
        lens_mm=shot.lens_mm,
        framing=shot.framing,
        movement=shot.movement,
        emotion=shot.emotion,
        resolution=resolution,
        prompt=_compose_prompt(scene_text, shot, art_style, resolution),
        image_url=_placeholder_url(shot.shot_label, abs(hash(sid)) % 1000),
    )
