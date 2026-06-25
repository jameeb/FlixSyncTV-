"""
Enhancement System
==================
Section 10 of Creator One Cinema Studios. Resolution upscaling + detail
sharpening + cinematic finish.

Stub: returns target resolution + processing time estimate + placeholder
output URL.

Mounts under /api/enhance/*.
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Literal, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/enhance", tags=["Enhancement"])


# Supported resolutions per the spec
RESOLUTIONS_16_9 = [
    {"label": "1080p",  "w": 1920, "h": 1080, "tier": "standard"},
    {"label": "1440p",  "w": 2560, "h": 1440, "tier": "high"},
    {"label": "4K",     "w": 3840, "h": 2160, "tier": "ultra"},
]
RESOLUTIONS_21_9 = [
    {"label": "Ultrawide HD", "w": 2560, "h": 1080, "tier": "standard"},
    {"label": "Ultrawide 1440p", "w": 3440, "h": 1440, "tier": "high"},
    {"label": "5K Cinema",    "w": 5120, "h": 2160, "tier": "ultra"},
]

Quality = Literal["balanced", "detail", "cinematic"]


class EnhanceRequest(BaseModel):
    source_url: str = Field(..., min_length=1)
    target_label: str = "4K"
    quality: Quality = "cinematic"
    sharpness: float = Field(0.6, ge=0.0, le=1.0)
    aspect: Literal["16:9", "21:9"] = "16:9"


class EnhanceResponse(BaseModel):
    job_id: str
    status: str
    source_url: str
    output_url: str
    target_label: str
    output_resolution: str
    aspect: str
    quality: str
    sharpness: float
    estimated_seconds: int
    notes: List[str]


def _find_resolution(label: str, aspect: str) -> dict:
    table = RESOLUTIONS_21_9 if aspect == "21:9" else RESOLUTIONS_16_9
    for r in table:
        if r["label"] == label:
            return r
    raise HTTPException(status_code=422, detail=f"Unknown target_label '{label}' for aspect {aspect}")


def _estimate_seconds(tier: str, quality: str) -> int:
    base = {"standard": 6, "high": 18, "ultra": 42}[tier]
    multiplier = {"balanced": 1.0, "detail": 1.4, "cinematic": 1.8}[quality]
    return int(base * multiplier)


@router.get("/info")
async def info():
    return {
        "engine": "Enhancement System",
        "tagline": "Upscale, sharpen, finish — cinematic-grade output.",
        "minimum_output": "1080p+",
        "resolutions": {
            "16:9": RESOLUTIONS_16_9,
            "21:9": RESOLUTIONS_21_9,
        },
        "qualities": ["balanced", "detail", "cinematic"],
        "preview_mode": True,
        "preview_note": "Returns a stub output URL. Real upscaler activates on deploy.",
    }


@router.get("/resolutions")
async def resolutions(aspect: str = "16:9"):
    if aspect not in ("16:9", "21:9"):
        raise HTTPException(status_code=422, detail="aspect must be 16:9 or 21:9")
    return {"aspect": aspect, "resolutions": RESOLUTIONS_21_9 if aspect == "21:9" else RESOLUTIONS_16_9}


@router.post("/process", response_model=EnhanceResponse)
async def process(req: EnhanceRequest):
    res = _find_resolution(req.target_label, req.aspect)
    seconds = _estimate_seconds(res["tier"], req.quality)
    notes = []
    if res["tier"] == "ultra":
        notes.append("Ultra tier: high VRAM usage — best on GPU pods.")
    if req.quality == "cinematic":
        notes.append("Cinematic pass adds color grading and film-grain.")
    if req.sharpness > 0.8:
        notes.append("Sharpness > 0.8 may create halos on flat surfaces.")
    return EnhanceResponse(
        job_id=str(uuid.uuid4()),
        status="completed",
        source_url=req.source_url,
        output_url=req.source_url + f"?enhanced={res['label']}",
        target_label=req.target_label,
        output_resolution=f"{res['w']}x{res['h']}",
        aspect=req.aspect,
        quality=req.quality,
        sharpness=req.sharpness,
        estimated_seconds=seconds,
        notes=notes,
    )
