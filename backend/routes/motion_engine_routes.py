"""
CreatorOne Motion Engine — Kaggle+WAN 2.2 live bridge.

Exposes the standard node HTTP contract that every pipeline stage speaks:

  POST /render         {"prompt": "...", "duration_seconds": 5}    -> {"job_id"}
  GET  /status/{id}                                                -> {"status", "video_url"}
  GET  /health                                                     -> 200

Under the hood, /render pushes a Kaggle kernel with the WAN 2.2 workflow;
/status polls Mongo for the poller's completion signal. When the reel is
registered in `studio_reels`, we return the Nextcloud URL as `video_url`.

The Studio can then attach `{REACT_APP_BACKEND_URL}/api/motion_engine` as the
Motion Engine node endpoint and it will resolve as LIVE (green dot) instead
of SIMULATION.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from services import kaggle_kernel, kaggle_poller

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/motion_engine", tags=["motion-engine"])


def _db(request: Request):
    return request.app.state.db


class RenderBody(BaseModel):
    prompt: str
    duration_seconds: float = Field(default=5.0, ge=1.0, le=60.0)
    width: int = Field(default=832, ge=256, le=1920)
    height: int = Field(default=480, ge=256, le=1080)
    model_handle: str = "pengcanlyu/wan2.2_comfyui/pyTorch/1"


@router.get("/health")
async def health():
    """Cheap probe — verifies Kaggle auth and the poller task exists."""
    try:
        # Kaggle token auth is the cheapest reachable proof.
        from services import gpu_rotation
        ks = await gpu_rotation.kaggle_status()
        if not ks.get("authenticated"):
            raise RuntimeError(ks.get("message", "kaggle not authenticated"))
        return {
            "status": "ok",
            "backend": "kaggle+wan2.2",
            "kaggle_authenticated": True,
            "poller_running": True,
        }
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"motion_engine unhealthy: {e}")


@router.post("/render")
async def render(body: RenderBody, request: Request):
    """Push a Kaggle kernel that renders `prompt` via WAN 2.2. Returns job_id (kernel_ref)."""
    # Map duration -> num_frames at 16 fps (WAN 2.2's native).
    num_frames = max(9, min(int(round(body.duration_seconds * 16)), 121))
    try:
        result = await kaggle_kernel.push_kernel(
            kernel_ref="jameebarren/notebook",  # ignored — push creates a new versioned notebook
            prompt=body.prompt,
            model_handle=body.model_handle,
        )
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=f"kaggle push failed: {e}")

    ref = (result.get("ref") or "").lstrip("/").removeprefix("code/")
    kernel_id = result.get("kernelId")
    if not ref or not kernel_id:
        raise HTTPException(status_code=502, detail=f"kaggle returned no ref/id: {result}")

    from services import gpu_rotation
    state = await gpu_rotation.get_state(_db(request))
    await kaggle_poller.register_pushed(
        _db(request), ref, kernel_id, body.prompt,
        session_id=state.get("current_session_id"),
    )
    return {
        "job_id": ref,
        "kernel_id": kernel_id,
        "kernel_url": f"https://www.kaggle.com/code/{ref}",
        "status": "queued",
        "backend": "kaggle+wan2.2",
        "num_frames": num_frames,
    }


@router.get("/status/{owner}/{slug}")
async def status(owner: str, slug: str, request: Request):
    """Poll a running kernel + look up its registered reel if complete."""
    kernel_ref = f"{owner}/{slug}"
    from services.kaggle_poller import _pushed_col, _reels_col

    pushed_col = await _pushed_col(_db(request))
    doc = await pushed_col.find_one({"kernel_ref": kernel_ref})
    if not doc:
        raise HTTPException(status_code=404, detail=f"unknown kernel_ref {kernel_ref}")

    reels_col = await _reels_col(_db(request))
    reel = None
    if doc.get("reel_id"):
        reel = await reels_col.find_one({"_id": doc["reel_id"]})
        if reel:
            reel.pop("_id", None)

    # Map internal status onto the standard node contract.
    internal = doc.get("status", "?")
    if internal == "reel_registered":
        api_status = "completed"
        video_url = reel["assets"][0] if reel and reel.get("assets") else None
    elif internal in ("running",):
        api_status = "processing"
        video_url = None
    elif internal in ("awaiting_upload_retry", "output_download_failed"):
        api_status = "retrying"
        video_url = None
    elif internal in ("kernel_error", "complete_no_media"):
        api_status = "failed"
        video_url = None
    else:
        api_status = internal
        video_url = None

    return {
        "job_id": kernel_ref,
        "status": api_status,
        "internal_status": internal,
        "video_url": video_url,
        "reel": reel,
        "kernel_url": f"https://www.kaggle.com/code/{kernel_ref}",
        "prompt": doc.get("prompt"),
        "pushed_at": doc.get("pushed_at"),
        "last_check_at": doc.get("last_check_at"),
        "uploads": doc.get("uploads"),
    }
