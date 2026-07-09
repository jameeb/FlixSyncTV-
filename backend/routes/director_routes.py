"""
Director Engine Routes
======================
Multimodal cinematic generation surface.

Two render modes:

* ``fast``     — instant placeholder MP4 (demo_output_service), useful for
  UX smoke tests where waiting for a full pipeline run would be painful.
* ``standard`` — CreatorOne v4.0 Internal Routing pipeline. All ten
  subsystems route in a background task; the Motion Engine stage executes
  on a self-hosted Open-Sora GPU node when ``OPEN_SORA_ENDPOINT`` is set,
  otherwise it runs in simulation mode. The endpoint returns immediately
  with ``status='queued'`` and clients poll ``GET /api/director/jobs/{job_id}``.

Canonical layer name (per CreatorOne v4.0 rule): "Director Engine".
CreatorOne directs. Subsystems execute. Nothing ties to any vendor.

Mounts under /api/director/*.
"""

from __future__ import annotations

import asyncio
import os
import uuid
import shutil
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Literal

import httpx
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, field_validator

from services.demo_output_service import generate_demo_video
from services import motion_engine
from services.motion_engine import PIPELINE_STAGES, MotionEngineError
from db import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/director", tags=["Director Engine"])

JOBS_COLLECTION = "director_jobs"
NODES_COLLECTION = "render_node_settings"
_overrides_loaded = False


async def _ensure_overrides_loaded() -> None:
    """Lazy-load persisted node endpoint overrides into the registry once."""
    global _overrides_loaded
    if _overrides_loaded:
        return
    _overrides_loaded = True
    try:
        async for doc in db[NODES_COLLECTION].find({}):
            motion_engine.set_runtime_endpoint(doc["stage_id"], doc.get("endpoint") or "")
    except Exception:
        logger.warning("Failed to load render node overrides", exc_info=True)

# Per-request multimodal limits (real provider limits, intentionally honest).
MAX_IMAGES = 9
MAX_VIDEOS = 3
MAX_AUDIO = 3

ALLOWED_ASPECT_RATIOS = ["16:9", "9:16", "1:1", "21:9", "auto"]
ALLOWED_MODES = ["standard", "fast"]
ALLOWED_RESOLUTIONS = ["720p", "1080p"]

REF_DIR = Path(os.environ.get("DIRECTOR_REF_DIR", "/app/backend/static/director_refs"))
REF_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXT = {
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".mov", ".webm"},
    "audio": {".mp3", ".wav", ".m4a", ".aac", ".ogg"},
}


class ReferenceItem(BaseModel):
    """A reference file already uploaded via /upload."""
    ref_tag: str = Field(..., description="Tag inserted into prompt, e.g. [Image1]")
    kind: Literal["image", "video", "audio"]
    file_id: str
    url: str
    label: Optional[str] = None


class PromptParts(BaseModel):
    """Six-part cinematic prompt formula."""
    subject: str = ""
    action: str = ""
    environment: str = ""
    lighting: str = ""
    camera_movement: str = ""
    style_quality: str = ""

    def compose(self) -> str:
        parts = [
            self.subject.strip(),
            self.action.strip(),
            self.environment.strip(),
            self.lighting.strip(),
            self.camera_movement.strip(),
            self.style_quality.strip(),
        ]
        return ". ".join(p for p in parts if p)


class GenerateRequest(BaseModel):
    prompt: str = Field("", description="Free-form prompt; merged with prompt_parts if both given")
    prompt_parts: Optional[PromptParts] = None
    references: List[ReferenceItem] = Field(default_factory=list)
    aspect_ratio: str = "16:9"
    resolution: str = "1080p"
    duration_seconds: int = Field(5, ge=2, le=15)
    mode: str = "standard"
    negative_prompt: str = ""

    @field_validator("aspect_ratio")
    @classmethod
    def _check_ar(cls, v: str) -> str:
        if v not in ALLOWED_ASPECT_RATIOS:
            raise ValueError(f"aspect_ratio must be one of {ALLOWED_ASPECT_RATIOS}")
        return v

    @field_validator("mode")
    @classmethod
    def _check_mode(cls, v: str) -> str:
        if v not in ALLOWED_MODES:
            raise ValueError(f"mode must be one of {ALLOWED_MODES}")
        return v

    @field_validator("resolution")
    @classmethod
    def _check_res(cls, v: str) -> str:
        if v not in ALLOWED_RESOLUTIONS:
            raise ValueError(f"resolution must be one of {ALLOWED_RESOLUTIONS}")
        return v


class GenerateResponse(BaseModel):
    job_id: str
    status: str
    video_url: str
    composed_prompt: str
    aspect_ratio: str
    resolution: str
    duration_seconds: int
    mode: str
    references_used: int
    engine: str = "Director Engine"
    note: str


@router.get("/info")
async def info():
    """Capability surface of the Director Engine (canonical names only)."""
    await _ensure_overrides_loaded()
    return {
        "engine": "Director Engine",
        "tagline": "Constraint-based cinematic generation. You give references; the camera obeys.",
        "modalities": {
            "image": {"max": MAX_IMAGES, "tag_format": "[Image{n}]", "extensions": sorted(ALLOWED_EXT["image"])},
            "video": {"max": MAX_VIDEOS, "tag_format": "[Video{n}]", "extensions": sorted(ALLOWED_EXT["video"])},
            "audio": {"max": MAX_AUDIO, "tag_format": "[Audio{n}]", "extensions": sorted(ALLOWED_EXT["audio"])},
        },
        "aspect_ratios": ALLOWED_ASPECT_RATIOS,
        "resolutions": ALLOWED_RESOLUTIONS,
        "modes": ALLOWED_MODES,
        "max_duration_seconds": 15,
        "prompt_formula": [
            "Subject",
            "Precise Action Details",
            "Environment / Scene",
            "Lighting & Tone",
            "Camera Movement",
            "Style / Quality",
        ],
        "capabilities": [
            "Native audio-video sync",
            "Director-level control (camera, lighting, shadows, interactions)",
            "Reference-based identity & motion lock",
            "Multi-shot continuity",
        ],
        "preview_mode": False,
        "pipeline": [s["name"] for s in PIPELINE_STAGES],
        "gpu_node_attached": motion_engine.gpu_attached(),
        "render_nodes": motion_engine.nodes_status(),
        "preview_note": "standard mode = full CreatorOne v4.0 routing pipeline; fast mode = instant placeholder MP4.",
    }


def _kind_for_ext(ext: str) -> Optional[str]:
    ext = ext.lower()
    for k, exts in ALLOWED_EXT.items():
        if ext in exts:
            return k
    return None


@router.post("/upload")
async def upload_reference(
    file: UploadFile = File(...),
    label: str = Form(""),
    ref_index: int = Form(1),
):
    """
    Upload a single reference file. Returns the ref_tag the client should
    insert into the prompt, plus a public URL for preview.
    """
    suffix = Path(file.filename or "").suffix.lower()
    kind = _kind_for_ext(suffix)
    if kind is None:
        raise HTTPException(status_code=415, detail=f"Unsupported file type: {suffix}")

    if ref_index < 1:
        raise HTTPException(status_code=422, detail="ref_index must be >= 1")
    per_kind_max = {"image": MAX_IMAGES, "video": MAX_VIDEOS, "audio": MAX_AUDIO}[kind]
    if ref_index > per_kind_max:
        raise HTTPException(status_code=422, detail=f"{kind} ref_index exceeds max ({per_kind_max})")

    file_id = str(uuid.uuid4())
    safe_name = f"{file_id}{suffix}"
    out = REF_DIR / safe_name
    try:
        with out.open("wb") as f:
            shutil.copyfileobj(file.file, f)
    finally:
        await file.close()

    tag = f"[{kind.capitalize()}{ref_index}]"
    return {
        "ref_tag": tag,
        "kind": kind,
        "file_id": file_id,
        "url": f"/api/director/refs/{safe_name}",
        "label": label or file.filename,
    }


@router.get("/refs/{filename}")
async def fetch_reference(filename: str):
    """Serve an uploaded reference file (no path traversal)."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    full = REF_DIR / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Reference not found")
    return FileResponse(full, filename=filename)


@router.post("/generate", response_model=GenerateResponse)
async def generate(req: GenerateRequest):
    """
    Compose the cinematic prompt + references and start a render job.

    ``mode='fast'``     → produces a placeholder MP4 synchronously (~0.5 s).
    ``mode='standard'`` → queues a full v4.0 routing pipeline run; poll
                          ``GET /jobs/{job_id}`` for stage-by-stage progress.
    """
    await _ensure_overrides_loaded()
    # Validate reference counts
    counts = {"image": 0, "video": 0, "audio": 0}
    for r in req.references:
        counts[r.kind] = counts.get(r.kind, 0) + 1
    if counts["image"] > MAX_IMAGES:
        raise HTTPException(status_code=422, detail=f"Too many image refs (max {MAX_IMAGES})")
    if counts["video"] > MAX_VIDEOS:
        raise HTTPException(status_code=422, detail=f"Too many video refs (max {MAX_VIDEOS})")
    if counts["audio"] > MAX_AUDIO:
        raise HTTPException(status_code=422, detail=f"Too many audio refs (max {MAX_AUDIO})")

    formula = req.prompt_parts.compose() if req.prompt_parts else ""
    base = req.prompt.strip()
    composed = ". ".join(p for p in [base, formula] if p) or "Untitled cinematic shot"
    if req.references:
        composed += " | refs: " + ", ".join(r.ref_tag for r in req.references)

    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()

    # ── FAST MODE (demo MP4, sync) ──────────────────────────────────
    if req.mode == "fast":
        try:
            video_path = generate_demo_video(prompt=composed, fusion_id=job_id, duration_seconds=req.duration_seconds)
        except Exception as e:
            logger.exception("Director demo render failed")
            raise HTTPException(status_code=500, detail=f"Render failed: {e}")
        filename = Path(video_path).name
        response = GenerateResponse(
            job_id=job_id,
            status="completed",
            video_url=f"/api/director/output/{filename}",
            composed_prompt=composed,
            aspect_ratio=req.aspect_ratio,
            resolution=req.resolution,
            duration_seconds=req.duration_seconds,
            mode=req.mode,
            references_used=len(req.references),
            note="Fast preview — placeholder MP4 (pipeline skipped).",
        )
        try:
            await db[JOBS_COLLECTION].insert_one({
                **response.model_dump(),
                "created_at": now,
                "references": [r.model_dump() for r in req.references],
            })
        except Exception:
            logger.warning("Director job persistence failed", exc_info=True)
        return response

    # ── STANDARD MODE (v4.0 routing pipeline, async) ────────────────
    queued = GenerateResponse(
        job_id=job_id,
        status="queued",
        video_url="",
        composed_prompt=composed,
        aspect_ratio=req.aspect_ratio,
        resolution=req.resolution,
        duration_seconds=req.duration_seconds,
        mode=req.mode,
        references_used=len(req.references),
        note="CreatorOne v4.0 pipeline queued. Poll GET /api/director/jobs/{job_id}.",
    )
    try:
        await db[JOBS_COLLECTION].insert_one({
            **queued.model_dump(),
            "created_at": now,
            "started_at": now,
            "references": [r.model_dump() for r in req.references],
            "progress": "queued",
        })
    except Exception:
        logger.warning("Director job persistence failed", exc_info=True)

    # Fire-and-forget the routing pipeline.
    asyncio.create_task(_run_pipeline_job(
        job_id=job_id,
        prompt=composed,
        aspect_ratio=req.aspect_ratio,
        resolution=req.resolution,
        duration_seconds=req.duration_seconds,
    ))
    return queued


async def _run_pipeline_job(*, job_id: str, prompt: str, aspect_ratio: str, resolution: str, duration_seconds: int) -> None:
    """Background task: route the job through all v4.0 subsystems, updating Mongo per stage."""
    loop = asyncio.get_running_loop()
    stages = [{**s, "status": "pending"} for s in PIPELINE_STAGES]

    async def mark(i: int) -> None:
        stages[i]["status"] = "running"
        try:
            await db[JOBS_COLLECTION].update_one(
                {"job_id": job_id},
                {"$set": {
                    "status": "rendering",
                    "progress": stages[i]["id"],
                    "stages": stages,
                    "current_stage": stages[i]["name"],
                    "stage_index": i + 1,
                    "stage_total": len(stages),
                }},
            )
        except Exception:
            logger.warning("Director stage update failed", exc_info=True)

    video_url = ""
    filename = ""
    engine_mode = "simulated"
    meta: dict = {}
    try:
        for i, stage in enumerate(stages):
            await mark(i)
            if stage["id"] == "motion_engine":
                if motion_engine.gpu_attached():
                    filename, video_url, meta = await motion_engine.generate_via_gpu(
                        prompt,
                        job_id=job_id,
                        aspect_ratio=aspect_ratio,
                        duration_seconds=duration_seconds,
                        resolution=resolution,
                    )
                    engine_mode = "gpu"
                else:
                    demo_path = await loop.run_in_executor(
                        None,
                        lambda: generate_demo_video(prompt=prompt, fusion_id=job_id, duration_seconds=duration_seconds),
                    )
                    filename = Path(demo_path).name
                    video_url = f"/api/director/output/{filename}"
                    engine_mode = "simulated"
            elif stage["id"] == "script_intelligence" and motion_engine.node_attached("script_intelligence"):
                try:
                    analysis = await motion_engine.script_intelligence_via_node(
                        f"Decompose this scene prompt into a structured scene graph "
                        f"(subjects, actions, mood, setting, pacing). Be concise.\n\nPROMPT: {prompt}",
                    )
                    await db[JOBS_COLLECTION].update_one(
                        {"job_id": job_id},
                        {"$set": {"stage_outputs.script_intelligence": {"analysis": analysis, "provider": "gpustack"}}},
                    )
                except MotionEngineError as e:
                    logger.warning("Script Intelligence node failed (%s) — continuing in simulation", e)
            elif motion_engine.node_attached(stage["id"]):
                out = await motion_engine.execute_stage_via_node(
                    stage["id"], prompt, job_id=job_id, duration_seconds=duration_seconds,
                )
                await db[JOBS_COLLECTION].update_one(
                    {"job_id": job_id},
                    {"$set": {f"stage_outputs.{stage['id']}": out}},
                )
            else:
                await asyncio.sleep(0.7)
            stages[i]["status"] = "done"

        await db[JOBS_COLLECTION].update_one(
            {"job_id": job_id},
            {"$set": {
                "status": "completed",
                "progress": "completed",
                "stages": stages,
                "current_stage": "Output",
                "stage_index": len(stages),
                "stage_total": len(stages),
                "video_url": video_url,
                "filename": filename,
                "engine": "CreatorOne Motion Engine",
                "engine_mode": engine_mode,
                "provider": meta.get("provider", "creatorone"),
                "note": (
                    "Rendered on the Open-Sora GPU node."
                    if engine_mode == "gpu"
                    else "Routing simulation output — attach an Open-Sora GPU node (OPEN_SORA_ENDPOINT) for real renders."
                ),
                "finished_at": datetime.now(timezone.utc).isoformat(),
            }},
        )
    except MotionEngineError as e:
        logger.warning("Motion Engine job %s failed: %s — falling back to placeholder", job_id, e)
        try:
            demo_path = generate_demo_video(prompt=prompt, fusion_id=job_id, duration_seconds=duration_seconds)
            demo_filename = Path(demo_path).name
            await db[JOBS_COLLECTION].update_one(
                {"job_id": job_id},
                {"$set": {
                    "status": "fallback",
                    "progress": "fallback_demo",
                    "stages": stages,
                    "video_url": f"/api/director/output/{demo_filename}",
                    "engine_mode": "simulated",
                    "error": str(e),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }},
            )
        except Exception:
            logger.exception("Fallback placeholder render also failed for job %s", job_id)
            await db[JOBS_COLLECTION].update_one(
                {"job_id": job_id},
                {"$set": {
                    "status": "failed",
                    "progress": "failed",
                    "error": str(e),
                    "finished_at": datetime.now(timezone.utc).isoformat(),
                }},
            )
    except Exception as e:  # noqa: BLE001
        logger.exception("Unexpected error in pipeline job %s", job_id)
        await db[JOBS_COLLECTION].update_one(
            {"job_id": job_id},
            {"$set": {
                "status": "failed",
                "progress": "failed",
                "error": str(e),
                "finished_at": datetime.now(timezone.utc).isoformat(),
            }},
        )


@router.get("/nodes")
async def get_nodes():
    """Full v4.0 subsystem node registry with attachment status."""
    await _ensure_overrides_loaded()
    return {
        "nodes": motion_engine.nodes_status(),
        "pipeline": PIPELINE_STAGES + motion_engine.SERVICE_NODES,
    }


class NodeEndpointUpdate(BaseModel):
    endpoint: str = ""


@router.put("/nodes/{stage_id}")
async def set_node(stage_id: str, body: NodeEndpointUpdate):
    """Attach/detach a self-hosted inference node for a pipeline stage."""
    await _ensure_overrides_loaded()
    if stage_id not in motion_engine.RENDER_NODES:
        raise HTTPException(status_code=404, detail=f"Unknown stage '{stage_id}'")
    ep = body.endpoint.strip().rstrip("/")
    if ep and not ep.startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="Endpoint must start with http:// or https:// (or be empty to detach)")

    reachable = None
    if ep:
        try:
            async with httpx.AsyncClient(timeout=4) as client:
                r = await client.get(f"{ep}/health")
                reachable = r.status_code == 200
        except httpx.HTTPError:
            reachable = False

    motion_engine.set_runtime_endpoint(stage_id, ep)
    await db[NODES_COLLECTION].update_one(
        {"stage_id": stage_id},
        {"$set": {"stage_id": stage_id, "endpoint": ep, "updated_at": datetime.now(timezone.utc).isoformat()}},
        upsert=True,
    )
    return {
        "stage_id": stage_id,
        "endpoint": ep,
        "attached": motion_engine.node_attached(stage_id),
        "reachable": reachable,
    }


@router.get("/jobs")
async def list_jobs(limit: int = 20):
    """Recent Director Engine jobs."""
    limit = max(1, min(100, limit))
    cursor = db[JOBS_COLLECTION].find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    jobs = [j async for j in cursor]
    return {"count": len(jobs), "jobs": jobs}


@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    doc = await db[JOBS_COLLECTION].find_one({"job_id": job_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Job not found")
    return doc


@router.get("/output/{filename}")
async def fetch_output(filename: str):
    """Serve a generated demo video by filename."""
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not filename.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Unsupported extension")
    demo_dir = Path(os.environ.get("DEMO_OUTPUT_DIR", "/app/backend/static/demo_videos"))
    full = demo_dir / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Output not found")
    return FileResponse(full, media_type="video/mp4", filename=filename)
