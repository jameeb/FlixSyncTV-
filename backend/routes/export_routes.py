from fastapi import APIRouter, HTTPException, Depends, Header
from typing import List, Optional, Literal
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/export", tags=["Export"])

class ExportJobCreate(BaseModel):
    project_id: str
    episode_id: Optional[str] = None
    resolution: Literal["1080p", "4K"] = "1080p"
    video_codec: Literal["prores_hq", "h264"] = "h264"
    audio_codec: Literal["pcm_stereo", "pcm_5.1", "aac_stereo", "aac_5.1"] = "aac_stereo"
    include_subtitles: bool = True
    subtitle_format: Literal["srt", "vtt"] = "srt"
    apply_mocha_transfer: bool = False
    mocha_source_video: Optional[str] = None
    style_preset: Optional[str] = None
    # "final" is the only billed kind; trailer / preview / draft exports are free
    export_kind: Literal["final", "trailer", "preview", "draft"] = "final"
    # creatorone | realtimeone | skyreel | longlive (same billing rule for all)
    engine: Optional[str] = "creatorone"
    # Planned runtime, used only to check the balance up front. The charge
    # itself is the measured runtime of the finished file.
    estimated_duration_seconds: Optional[float] = None

class ExportComplete(BaseModel):
    output_path: Optional[str] = None       # file on this server; measured with ffprobe
    duration_seconds: Optional[float] = None  # renderer's own measurement if file is elsewhere
    output_file_url: Optional[str] = None

class WorkerFinishedExport(BaseModel):
    external_id: str                          # renderer's own id for this export (idempotency key)
    creator_id: str                           # FlixSyncTV account the credits come from
    status: Literal["succeeded", "failed"]
    engine: Optional[str] = "creatorone"      # creatorone | realtimeone | skyreel | longlive
    export_kind: Literal["final", "trailer", "preview", "draft"] = "final"
    resolution: str = "1080p"                 # 1080p or 4K credit pool
    output_path: Optional[str] = None         # file on this server (measured here with ffprobe)
    duration_seconds: Optional[float] = None  # renderer's ffprobe measurement when the file is elsewhere
    output_file_url: Optional[str] = None
    project_id: Optional[str] = None
    title: Optional[str] = None
    error: Optional[str] = None
    source: str = "worker"                    # cinema_studios | gpu_node | video_gen_queue ...

class ExportFail(BaseModel):
    reason: str = "export failed"

class ExportJob(BaseModel):
    id: str
    creator_id: str
    project_id: Optional[str] = None
    episode_id: Optional[str]
    resolution: str
    video_codec: str
    audio_codec: str
    include_subtitles: bool
    subtitle_format: Optional[str]
    apply_mocha_transfer: bool
    mocha_source_video: Optional[str]
    style_preset: Optional[str]
    status: str
    progress: int
    export_kind: str = "final"
    engine: Optional[str] = "creatorone"
    external_id: Optional[str] = None
    source: Optional[str] = None
    billing_status: Optional[str] = None
    duration_seconds: Optional[float] = None
    credits_charged: float = 0.0
    estimated_credits: float = 0.0
    created_at: str
    completed_at: Optional[str]
    output_file_url: Optional[str]
    metadata: dict
    estimated_file_size_mb: int

class ExportPackPurchase(BaseModel):
    pack_id: str

class ExportCredits(BaseModel):
    resolution_1080p_remaining: float
    resolution_4k_remaining: float
    purchases: List[dict]

@router.get("/packs")
async def get_export_packs():
    """
    Get available export packs and pricing
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        service = ExportService(db)
        packs = service.get_export_packs()
        return packs
    except Exception as e:
        logger.error(f"Failed to get export packs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get export packs")

@router.get("/styles")
async def get_style_presets():
    """
    Get available style presets for AI generation
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        service = ExportService(db)
        styles = service.get_style_presets()
        return styles
    except Exception as e:
        logger.error(f"Failed to get style presets: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get style presets")

@router.post("/jobs", response_model=ExportJob)
async def create_export_job(job_data: ExportJobCreate):
    """
    Create a new export job
    Requires creator privileges and available export credits
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        # Mock creator ID for now
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        
        # Check the balance up front for final exports only (nothing is taken yet).
        from services.credit_billing import is_billable, credits_hundredths_for_seconds, format_credits
        if is_billable(job_data.export_kind):
            credits = await service.get_creator_export_credits(creator_id)
            # This month's plan credits are used first, then packs. Owner/admin: unlimited.
            have = credits.get(f"{job_data.resolution.lower()}_remaining_hundredths", 0) + \
                (credits.get("plan_credits_remaining_hundredths") or 0)
            need = (credits_hundredths_for_seconds(job_data.estimated_duration_seconds)
                    if job_data.estimated_duration_seconds else 1)
            if not credits.get("owner_unlimited") and have < need:
                raise HTTPException(
                    status_code=402,
                    detail=(f"Not enough {job_data.resolution} export credits: this export needs about "
                            f"{format_credits(need)}, you have {format_credits(have)}. "
                            "1 credit = 1 minute of final video.")
                )
        
        job = await service.create_export_job(
            creator_id=creator_id,
            project_id=job_data.project_id,
            episode_id=job_data.episode_id,
            resolution=job_data.resolution,
            video_codec=job_data.video_codec,
            audio_codec=job_data.audio_codec,
            include_subtitles=job_data.include_subtitles,
            subtitle_format=job_data.subtitle_format,
            apply_mocha_transfer=job_data.apply_mocha_transfer,
            mocha_source_video=job_data.mocha_source_video,
            style_preset=job_data.style_preset,
            export_kind=job_data.export_kind,
            engine=job_data.engine,
            estimated_duration_seconds=job_data.estimated_duration_seconds,
        )
        # No charge here: credits are taken only when the renderer reports a
        # successful final export (POST /api/export/jobs/{id}/complete).
        return job
    
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create export job: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create export job")

@router.get("/jobs", response_model=List[ExportJob])
async def get_export_jobs():
    """
    Get all export jobs for the current creator
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        jobs = await service.get_export_jobs(creator_id)
        return jobs
    except Exception as e:
        logger.error(f"Failed to get export jobs: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get export jobs")

@router.get("/jobs/{job_id}", response_model=ExportJob)
async def get_export_job(job_id: str):
    """
    Get a specific export job
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        job = await service.get_export_job(job_id, creator_id)
        
        if not job:
            raise HTTPException(status_code=404, detail="Export job not found")
        
        return job
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get export job: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get export job")

@router.post("/purchase")
async def purchase_export_pack(purchase: ExportPackPurchase):
    """
    Purchase an export pack
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        result = await service.purchase_export_pack(creator_id, purchase.pack_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to purchase export pack: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to purchase export pack")

@router.get("/credits")
async def get_export_credits():
    """
    Get remaining export credits for the current creator
    """
    try:
        from services.export_service import ExportService
        from db import db
        
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        credits = await service.get_creator_export_credits(creator_id)
        return credits
    except Exception as e:
        logger.error(f"Failed to get export credits: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get export credits")


def _check_worker_token(token: Optional[str]):
    """Only the export renderer may report results. Set EXPORT_WORKER_TOKEN on the
    server and send it as X-Export-Worker-Token. Without it the endpoints are off."""
    import os, hmac
    expected = os.environ.get("EXPORT_WORKER_TOKEN")
    if not expected:
        raise HTTPException(status_code=503, detail="Export worker reporting is not configured")
    if not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=403, detail="Invalid worker token")


def _check_output_path(path: Optional[str]):
    """Measured files must sit under EXPORT_OUTPUT_DIR."""
    import os
    if not path:
        return
    root = os.path.realpath(os.environ.get("EXPORT_OUTPUT_DIR", "/data/exports"))
    real = os.path.realpath(path)
    if os.path.commonpath([root, real]) != root:
        raise HTTPException(status_code=400, detail="output_path is outside the export folder")


@router.post("/jobs/{job_id}/complete", response_model=ExportJob)
async def complete_export_job(job_id: str, body: ExportComplete,
                              x_export_worker_token: Optional[str] = Header(None)):
    """
    Renderer reports a finished export. Final exports are charged here, by the
    measured runtime: seconds / 60 credits, to 2 decimals.
    """
    _check_worker_token(x_export_worker_token)
    _check_output_path(body.output_path)
    from services.export_service import ExportService
    from db import db
    try:
        return await ExportService(db).complete_export_job(
            job_id, output_path=body.output_path,
            duration_seconds=body.duration_seconds, output_file_url=body.output_file_url)
    except ValueError as e:
        raise HTTPException(status_code=409 if "already" in str(e) else 404, detail=str(e))


@router.post("/jobs/{job_id}/fail", response_model=ExportJob)
async def fail_export_job(job_id: str, body: ExportFail,
                          x_export_worker_token: Optional[str] = Header(None)):
    """Renderer reports a failed export. Failed exports never use credits."""
    _check_worker_token(x_export_worker_token)
    from services.export_service import ExportService
    from db import db
    try:
        return await ExportService(db).fail_export_job(job_id, body.reason)
    except ValueError as e:
        raise HTTPException(status_code=409 if "already" in str(e) else 404, detail=str(e))


@router.post("/jobs/{job_id}/retry-billing", response_model=ExportJob)
async def retry_export_billing(job_id: str):
    """After buying credits, release an export that finished while the balance was too low."""
    from services.export_service import ExportService
    from db import db
    creator_id = "mock-creator-id"
    service = ExportService(db)
    job = await service.get_export_job(job_id, creator_id)
    if not job:
        raise HTTPException(status_code=404, detail="Export job not found")
    return await service.retry_billing(job_id)


@router.post("/worker/finished", response_model=ExportJob)
async def worker_finished_export(body: WorkerFinishedExport,
                                 x_export_worker_token: Optional[str] = Header(None)):
    """
    A renderer that ran the export itself (Cinema Studios, a GPU node, an AI worker)
    reports the result here. Successful final exports are charged by runtime
    (seconds / 60 credits, 2 decimals); failed ones and trailers/previews/drafts are free.
    """
    _check_worker_token(x_export_worker_token)
    _check_output_path(body.output_path)
    if body.status == "succeeded" and not body.output_path and body.duration_seconds is None:
        raise HTTPException(status_code=422, detail="succeeded export needs output_path or duration_seconds")
    from services.export_service import ExportService
    from db import db
    try:
        return await ExportService(db).record_finished_export(
            creator_id=body.creator_id, external_id=body.external_id,
            succeeded=body.status == "succeeded", engine=body.engine, export_kind=body.export_kind,
            resolution=body.resolution, output_path=body.output_path,
            duration_seconds=body.duration_seconds, output_file_url=body.output_file_url,
            project_id=body.project_id, title=body.title, error=body.error, source=body.source)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/worker/balance")
async def worker_balance(creator_id: str, resolution: str = "1080p",
                         x_export_worker_token: Optional[str] = Header(None)):
    """Lets a renderer warn the creator before a long export that credits are low."""
    _check_worker_token(x_export_worker_token)
    from services.export_service import ExportService
    from db import db
    return await ExportService(db).balance_for(creator_id, resolution)
