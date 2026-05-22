"""
PanelVerse Routes
=================
Endpoints for the CreatorOne Mode System (STATIC vs MULTIMEDIA).
Mounts under /api/creatorone/panelverse/*
"""

import os
import logging
from typing import Optional, List

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from services.panelverse_service import (
    PanelMode,
    PanelStyle,
    STATIC_PIPELINE,
    MULTIMEDIA_PIPELINE_BASE,
    STATIC_BANNED,
    execute_panel_request,
    select_pipeline,
    select_motion_directives,
    needs_blender,
    PANEL_OUTPUT_DIR,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/creatorone/panelverse", tags=["PanelVerse"])


class PanelGenerateRequest(BaseModel):
    prompt: str = Field(..., description="Scene description")
    mode: PanelMode = Field(PanelMode.STATIC, description="STATIC or MULTIMEDIA")
    style: Optional[PanelStyle] = Field(PanelStyle.WESTERN, description="Panel art style (STATIC only)")
    cinematic: bool = False
    complex_camera: bool = False
    environment_heavy: bool = False
    has_audio: bool = False


class PanelGenerateResponse(BaseModel):
    job_id: Optional[str] = None
    mode: str
    style: Optional[str] = None
    pipeline: List[str]
    motion_directives: Optional[List[str]] = None
    uses_blender: Optional[bool] = None
    audio_route: Optional[str] = None
    output_format: str
    png_url: Optional[str] = None
    psd_url: Optional[str] = None
    layers: Optional[List[str]] = None


@router.get("/info")
async def info():
    """High-level summary of the PanelVerse mode system."""
    return {
        "name": "CreatorOne PanelVerse",
        "modes": {
            "STATIC": {
                "definition": "Reading mode. No animation, no audio, no timeline.",
                "pipeline": STATIC_PIPELINE,
                "output_format": "PNG + PSD (layered)",
                "styles": [s.value for s in PanelStyle],
            },
            "MULTIMEDIA": {
                "definition": "Watching mode. Motion + optional audio + timeline.",
                "pipeline_base": MULTIMEDIA_PIPELINE_BASE,
                "output_format": "video/mp4",
                "blender_triggers": ["complex_camera", "parallax_depth_required", "environment_heavy"],
            },
        },
        "core_laws": [
            "mode is immutable per scene",
            "STATIC blocks Blender, WAN, UniAnimate, LTX, Panels engine, audio",
            "MULTIMEDIA requires timeline + motion directives",
            "Default mode is STATIC when unspecified",
        ],
        "static_banned_engines": sorted(STATIC_BANNED),
    }


@router.get("/modes")
async def list_modes():
    return {
        "modes": [m.value for m in PanelMode],
        "default": PanelMode.STATIC.value,
        "styles": [s.value for s in PanelStyle],
    }


@router.post("/preview-pipeline")
async def preview_pipeline(req: PanelGenerateRequest):
    """Return the pipeline that would run without executing."""
    pipeline = select_pipeline(req.mode, complex_camera=req.complex_camera, environment_heavy=req.environment_heavy)
    motion = select_motion_directives(req.prompt, cinematic=req.cinematic) if req.mode == PanelMode.MULTIMEDIA else None
    use_blender = needs_blender(req.prompt, req.complex_camera, False, req.environment_heavy) if req.mode == PanelMode.MULTIMEDIA else False
    return {
        "mode": req.mode.value,
        "pipeline": pipeline,
        "motion_directives": motion,
        "uses_blender": use_blender,
        "audio_route": "OVI+S2V" if (req.has_audio and req.mode == PanelMode.MULTIMEDIA) else None,
    }


@router.post("/generate", response_model=PanelGenerateResponse)
async def generate(req: PanelGenerateRequest):
    """
    Execute the panel request.
    
    STATIC mode runs end-to-end and returns PNG/PSD URLs.
    MULTIMEDIA mode returns the planned pipeline (use /api/creatorone/fusion/create
    with mode=MULTIMEDIA to execute the full motion pipeline).
    """
    try:
        result = execute_panel_request(
            prompt=req.prompt,
            mode=req.mode,
            style=req.style,
            cinematic=req.cinematic,
            complex_camera=req.complex_camera,
            environment_heavy=req.environment_heavy,
            has_audio=req.has_audio,
        )
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    job_id = result.get("job_id")
    png_url = f"/api/creatorone/panelverse/output/{job_id}.png" if job_id else None
    psd_url = f"/api/creatorone/panelverse/output/{job_id}.psd" if job_id else None
    return PanelGenerateResponse(
        job_id=job_id,
        mode=result["mode"],
        style=result.get("style"),
        pipeline=result["pipeline"],
        motion_directives=result.get("motion_directives"),
        uses_blender=result.get("uses_blender"),
        audio_route=result.get("audio_route"),
        output_format=result["output_format"],
        png_url=png_url,
        psd_url=psd_url,
        layers=result.get("layers"),
    )


@router.get("/output/{filename}")
async def fetch_panel_output(filename: str):
    """Serve the rendered PNG or PSD."""
    # Restrict to whitelisted extensions, no path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not (filename.endswith(".png") or filename.endswith(".psd") or filename.endswith(".tiff")):
        raise HTTPException(status_code=400, detail="Unsupported extension")
    
    # Filename comes as "{job_id}.png" — actual file is "panel_{job_id}.png"
    if not filename.startswith("panel_"):
        filename = f"panel_{filename}"
    
    full = PANEL_OUTPUT_DIR / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Output not found")
    
    if filename.endswith(".png"):
        media = "image/png"
    elif filename.endswith(".psd"):
        media = "image/vnd.adobe.photoshop"
    else:
        media = "image/tiff"
    return FileResponse(full, media_type=media, filename=filename)
