from fastapi import APIRouter, HTTPException, Depends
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

class ExportJob(BaseModel):
    id: str
    creator_id: str
    project_id: str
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
    created_at: str
    completed_at: Optional[str]
    output_file_url: Optional[str]
    metadata: dict
    estimated_file_size_mb: int

class ExportPackPurchase(BaseModel):
    pack_id: str

class ExportCredits(BaseModel):
    resolution_1080p_remaining: int
    resolution_4k_remaining: int
    purchases: List[dict]

@router.get("/packs")
async def get_export_packs():
    """
    Get available export packs and pricing
    """
    try:
        from services.export_service import ExportService
        from server import db
        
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
        from server import db
        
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
        from server import db
        
        # Mock creator ID for now
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        
        # Check export credits
        credits = await service.get_creator_export_credits(creator_id)
        resolution_key = f"{job_data.resolution.lower()}_remaining"
        
        if credits.get(resolution_key, 0) <= 0:
            raise HTTPException(
                status_code=402,
                detail=f"No export credits remaining for {job_data.resolution}. Please purchase an export pack."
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
            style_preset=job_data.style_preset
        )
        
        # Deduct credit
        await service.deduct_export_credit(creator_id, job_data.resolution)
        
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
        from server import db
        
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
        from server import db
        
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
        from server import db
        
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
        from server import db
        
        creator_id = "mock-creator-id"
        
        service = ExportService(db)
        credits = await service.get_creator_export_credits(creator_id)
        return credits
    except Exception as e:
        logger.error(f"Failed to get export credits: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get export credits")
