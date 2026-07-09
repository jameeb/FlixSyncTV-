"""
Enhancement System
==================
Section 10 of Creator One Cinema Studios. Resolution upscaling + detail
sharpening + cinematic finish.

Real integration: Nano Banana (Gemini image editing via emergentintegrations)
performs the cinematic-finish pass on a source image. Output is served
back from /api/media/generated/*.

Mounts under /api/enhance/*.
"""

from __future__ import annotations

import logging
import uuid
from typing import List, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from services.nano_banana_image_service import edit_image, NanoBananaError
from services import motion_engine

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
    provider: str = "Nano Banana (Gemini 3.1 Flash Image Preview)"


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


def _compose_prompt(res: dict, quality: str, sharpness: float) -> str:
    quality_line = {
        "balanced": "Preserve the original composition; upscale to crisp clean detail.",
        "detail":   "Restore fine detail (skin pores, fabric texture, hair, foliage) — no smearing.",
        "cinematic": "Cinematic finish: teal-orange grade, subtle film grain, controlled contrast, ARRI-style highlights.",
    }[quality]
    sharpness_line = (
        "Ultra-sharp micro-contrast with clean edges." if sharpness > 0.8
        else "Balanced sharpness with soft roll-off." if sharpness < 0.4
        else "Natural sharpness with a filmic edge."
    )
    return (
        f"Enhance and upscale this image to {res['w']}x{res['h']} ({res['label']}) at cinema-grade quality. "
        f"{quality_line} {sharpness_line} "
        "Preserve the subject, framing, and colour identity of the source. "
        "Output a single high-resolution frame — no watermarks, no text, no borders."
    )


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
        "generator": "Nano Banana (Gemini 3.1 Flash Image Preview)",
        "preview_mode": False,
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
    notes: List[str] = []
    if res["tier"] == "ultra":
        notes.append("Ultra tier: high VRAM usage — best on GPU pods.")
    if req.quality == "cinematic":
        notes.append("Cinematic pass adds color grading and film-grain.")
    if req.sharpness > 0.8:
        notes.append("Sharpness > 0.8 may create halos on flat surfaces.")

    prompt = _compose_prompt(res, req.quality, req.sharpness)

    output_url = None
    status = "completed"
    if motion_engine.node_attached("image_engine"):
        try:
            from services.sd_image_service import enhance_image
            _, output_url, _ = await enhance_image(req.source_url, prompt, width=res["w"], height=res["h"])
            notes.append("Rendered on self-hosted Image Engine node.")
        except Exception as e:  # noqa: BLE001
            logger.warning("Image Engine node failed (%s) — falling back to built-in engine", e)
            output_url = None

    if output_url is None:
        try:
            _, output_url, _ = await edit_image(
                req.source_url,
                prompt,
                session_id=f"enh-{uuid.uuid4().hex[:8]}",
                system_message="You are a cinema-grade image enhancer and colourist.",
            )
            status = "completed"
        except NanoBananaError as e:
            logger.exception("Enhancement built-in engine call failed")
            notes.append(f"Fallback: {e}. Original source URL returned.")
            output_url = req.source_url
            status = "fallback"

    return EnhanceResponse(
        job_id=str(uuid.uuid4()),
        status=status,
        source_url=req.source_url,
        output_url=output_url,
        target_label=req.target_label,
        output_resolution=f"{res['w']}x{res['h']}",
        aspect=req.aspect,
        quality=req.quality,
        sharpness=req.sharpness,
        estimated_seconds=seconds,
        notes=notes,
    )
