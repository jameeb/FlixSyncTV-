from fastapi import APIRouter, HTTPException, BackgroundTasks, File, UploadFile
from typing import Optional, Literal, List
from pydantic import BaseModel, Field
import logging
import uuid
from datetime import datetime

from services.video_gen_queue import get_video_gen_queue, JobStatus
from services.video_gen_base import VideoGenBaseService
from services.ltx_studio_service import LTXStudioService
from services.wan_service import WANService
from services.skyreels_service import SkyReelsService
from services.framepack_service import FramePackService
from services.lucy_edit_service import LucyEditService
from services.unianimate_service import UniAnimateService
from services.holocine_service import HoloCineService
from services.ovi_video_service import OVIVideoService
from services.stable_video_infinite_service import StableVideoInfiniteService
from services.mocha_service import MoChaService
from services.lynx_service import LynxService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/videogen", tags=["Video Generation Suite"])

# Initialize services
ltx_service = LTXStudioService()
wan_service = WANService()
skyreels_service = SkyReelsService()
framepack_service = FramePackService()
lucy_edit_service = LucyEditService()
unianimate_service = UniAnimateService()
holocine_service = HoloCineService()
ovi_video_service = OVIVideoService()
stable_video_infinite_service = StableVideoInfiniteService()
mocha_service = MoChaService()
lynx_service = LynxService()

# Map model names to services
model_services = {
    "LTX Studio": ltx_service,
    "WAN 2.2": wan_service,
    "SkyReels": skyreels_service,
    "FramePack": framepack_service,
    "Lucy Edit": lucy_edit_service,
    "UniAnimate-DiT": unianimate_service,
    "HoloCine": holocine_service,
    "OVI Video": ovi_video_service,
    "Stable Video Infinite": stable_video_infinite_service,
    "MoCha": mocha_service,
    "Lynx": lynx_service
}

# ============ Request Models ============

class LTXStudioRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    negative_prompt: str = "low quality, blurry, distorted"
    image_url: Optional[str] = None
    num_frames: int = Field(121, ge=24, le=257)
    resolution: Literal["480p", "720p", "1080p", "4K"] = "720p"
    fps: int = Field(24, ge=8, le=60)
    guidance_scale: float = Field(7.5, ge=1.0, le=20.0)
    num_inference_steps: int = Field(50, ge=20, le=100)
    seed: Optional[int] = None

class WANRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    negative_prompt: str = "static, low quality, blurry"
    image_url: Optional[str] = None
    end_image_url: Optional[str] = None
    num_frames: int = Field(128, ge=24, le=256)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    audio_driven: bool = False
    audio_url: Optional[str] = None
    seed: Optional[int] = None

class UniAnimateRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    reference_image_url: str
    pose_sequence_url: Optional[str] = None
    num_frames: int = Field(128, ge=24, le=240)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

class HoloCineRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=1000)
    negative_prompt: str = "low quality, artifacts"
    num_shots: int = Field(4, ge=1, le=8)
    shot_duration: float = Field(3.0, ge=1.0, le=10.0)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    style: Literal["cinematic", "documentary", "animation", "action"] = "cinematic"
    camera_movement: bool = True
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

class SkyReelsRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    reference_image_url: str
    num_frames: int = Field(121, ge=24, le=240)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    facial_expression: Optional[str] = None  # e.g., "smiling", "surprised", "angry"
    head_motion: Optional[str] = None  # e.g., "nodding", "shaking", "tilting"
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

class OVIVideoRequest(BaseModel):
    audio_url: str
    reference_image_url: Optional[str] = None
    prompt: Optional[str] = None
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    sync_quality: Literal["low", "medium", "high"] = "high"
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

class StableVideoInfiniteRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    initial_image_url: Optional[str] = None
    num_frames: int = Field(128, ge=24, le=600)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    loop_seamlessly: bool = True
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

class MoChaRequest(BaseModel):
    source_video_url: str
    source_mask_url: str
    reference_image_1_url: str
    reference_image_2_url: Optional[str] = None
    prompt: Optional[str] = None
    num_inference_steps: int = Field(25, ge=10, le=100)
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    seed: Optional[int] = None

class FramePackRequest(BaseModel):
    input_image_url: str
    prompt: str = Field(..., min_length=10, max_length=500)
    num_frames: int = Field(240, ge=24, le=600)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(30, ge=8, le=60)
    motion_intensity: Literal["low", "medium", "high"] = "medium"
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(20, ge=10, le=100)
    seed: Optional[int] = None

class LynxRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    reference_image_url: str
    negative_prompt: str = "low quality, distorted face"
    num_frames: int = Field(121, ge=24, le=240)
    resolution: Literal["480p", "720p", "1080p"] = "720p"
    fps: int = Field(24, ge=8, le=30)
    identity_strength: float = Field(0.8, ge=0.0, le=1.0)
    guidance_scale: float = Field(7.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(50, ge=20, le=100)
    seed: Optional[int] = None

class LucyEditRequest(BaseModel):
    source_video_url: str
    edit_prompt: str = Field(..., min_length=10, max_length=500)
    edit_type: Literal["change", "add", "replace", "transform"] = "change"
    strength: float = Field(0.75, ge=0.0, le=1.0)
    guidance_scale: float = Field(5.0, ge=1.0, le=15.0)
    num_inference_steps: int = Field(25, ge=10, le=100)
    seed: Optional[int] = None

# ============ Response Models ============

class VideoGenerationResponse(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    message: str
    created_at: datetime
    estimated_time_seconds: Optional[int] = None

class VideoStatusResponse(BaseModel):
    job_id: str
    status: Literal["queued", "processing", "completed", "failed"]
    progress: float  # 0.0 to 1.0
    video_url: Optional[str] = None
    thumbnail_url: Optional[str] = None
    error_message: Optional[str] = None
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Optional[dict] = None

class ModelInfo(BaseModel):
    name: str
    description: str
    parameters: str
    vram_required: str
    typical_generation_time: str
    supported_features: List[str]
    status: Literal["available", "downloading", "not_installed"]

# ============ Endpoints ============

@router.get("/models")
async def get_available_models():
    """Get list of all available video generation models"""
    # Get service info for all implemented models
    services_info = {
        "LTX Studio": ltx_service.get_service_info(),
        "WAN 2.2": wan_service.get_service_info(),
        "SkyReels": skyreels_service.get_service_info(),
        "FramePack": framepack_service.get_service_info(),
        "Lucy Edit": lucy_edit_service.get_service_info(),
        "UniAnimate-DiT": unianimate_service.get_service_info(),
        "HoloCine": holocine_service.get_service_info(),
        "OVI Video": ovi_video_service.get_service_info(),
        "Stable Video Infinite": stable_video_infinite_service.get_service_info(),
        "MoCha": mocha_service.get_service_info(),
        "Lynx": lynx_service.get_service_info()
    }
    
    models = [
        ModelInfo(
            name="LTX Studio",
            description="High-fidelity text/image-to-video generation with DiT architecture",
            parameters="13B",
            vram_required="24GB (FP16) / 40GB (FP32)",
            typical_generation_time="2-5 minutes for 5 seconds @ 720p",
            supported_features=["text-to-video", "image-to-video", "4K output", "50 FPS"],
            status="available" if services_info["LTX Studio"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="WAN 2.2",
            description="Mixture-of-Experts video generation with audio-driven variant",
            parameters="14B + MoE",
            vram_required="24GB (quantized) / 48GB (full)",
            typical_generation_time="3-6 minutes for 5 seconds @ 720p",
            supported_features=["text-to-video", "image-to-video", "audio-driven", "long videos"],
            status="available" if services_info["WAN 2.2"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="UniAnimate-DiT",
            description="Human animation with pose-driven generation",
            parameters="14B (Wan2.1 base)",
            vram_required="24GB (FP16) / 48GB (FP32)",
            typical_generation_time="2-4 minutes for 5 seconds @ 720p",
            supported_features=["pose-to-video", "human animation", "long video support"],
            status="available" if services_info["UniAnimate-DiT"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="HoloCine",
            description="Multi-shot narrative video generation",
            parameters="14B",
            vram_required="32GB (optimized) / 64GB (full)",
            typical_generation_time="4-8 minutes for multi-shot @ 720p",
            supported_features=["multi-shot", "narrative", "camera control", "FlashAttention-3"],
            status="available" if services_info["HoloCine"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="SkyReels",
            description="Human-centric video with facial expressions",
            parameters="5B (optimized)",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="2-3 minutes for 5 seconds @ 720p",
            supported_features=["facial expressions", "head motion", "human-centric", "33 expressions"],
            status="available" if services_info["SkyReels"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="OVI Video",
            description="Synchronized audio-video generation",
            parameters="Twin-backbone architecture",
            vram_required="20GB (optimized) / 32GB (full)",
            typical_generation_time="3-5 minutes for 5 seconds @ 720p",
            supported_features=["audio-sync", "lip-sync", "audio-driven", "video-audio generation"],
            status="available" if services_info["OVI Video"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="Stable Video Infinite",
            description="Infinite-length video with error recycling",
            parameters="Based on Stable Video Diffusion",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="Variable (depends on length)",
            supported_features=["infinite length", "seamless looping", "error recycling"],
            status="available" if services_info["Stable Video Infinite"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="MoCha",
            description="Character replacement without structural guidance",
            parameters="14B + adapters",
            vram_required="24GB (FP16) / 40GB (FP32)",
            typical_generation_time="3-6 minutes for 5 seconds @ 720p",
            supported_features=["character transfer", "face replacement", "identity preservation"],
            status="available" if services_info["MoCha"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="FramePack",
            description="Next-frame prediction video generation",
            parameters="Variable (optimized)",
            vram_required="12GB (FP16) / 20GB (FP32)",
            typical_generation_time="2-4 minutes for 5 seconds @ 720p",
            supported_features=["image-to-video", "motion control", "frame prediction"],
            status="available" if services_info["FramePack"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="Lynx",
            description="Personalized video with identity preservation",
            parameters="14B + ID adapters",
            vram_required="24GB (FP16) / 40GB (FP32)",
            typical_generation_time="3-5 minutes for 5 seconds @ 720p",
            supported_features=["personalization", "identity preservation", "single-image reference"],
            status="available" if services_info["Lynx"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="Lucy Edit",
            description="Instruction-guided video editing",
            parameters="5B (based on Wan 2.2)",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="2-4 minutes for 5 seconds @ 720p",
            supported_features=["video editing", "instruction-guided", "change/add/replace/transform"],
            status="available" if services_info["Lucy Edit"]['model_installed'] else "not_installed"
        ),
    ]
    
    # Get GPU status (use any service, they all check the same GPU)
    gpu_msg = services_info["LTX Studio"]['gpu_message']
    
    # Count implemented models
    implemented_count = len([m for m in models if services_info.get(m.name, {}).get('model_installed', False)])
    
    return {
        "models": models,
        "total_count": len(models),
        "implemented_count": implemented_count,
        "gpu_status": gpu_msg,
        "gpu_available": services_info["LTX Studio"]['gpu_available'],
        "memory_info": services_info["LTX Studio"]['memory_info']
    }

@router.post("/ltx-studio")
async def generate_ltx_studio(request: LTXStudioRequest, background_tasks: BackgroundTasks):
    """Generate video using LTX Studio"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "negative_prompt": request.negative_prompt,
            "image_url": request.image_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("LTX Studio", params)
        
        # Estimate generation time
        estimated_time = ltx_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"LTX Studio generation queued: {job_id}")
        
        # Check if model is installed
        service_info = ltx_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. LTX Studio model not yet installed. Install ROCm and download model from HuggingFace: Lightricks/LTX-Video"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"LTX Studio generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/wan")
async def generate_wan(request: WANRequest, background_tasks: BackgroundTasks):
    """Generate video using WAN 2.2"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "negative_prompt": request.negative_prompt,
            "image_url": request.image_url,
            "end_image_url": request.end_image_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "audio_driven": request.audio_driven,
            "audio_url": request.audio_url,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("WAN 2.2", params)
        
        # Estimate generation time
        estimated_time = wan_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps,
            request.audio_driven
        )
        
        logger.info(f"WAN 2.2 generation queued: {job_id}")
        
        # Check if model is installed
        service_info = wan_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. WAN 2.2 model not yet installed. Install ROCm and download from HuggingFace: Wan-AI/Wan2.2"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"WAN generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/unianimate")
async def generate_unianimate(request: UniAnimateRequest, background_tasks: BackgroundTasks):
    """Generate human animation using UniAnimate-DiT"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "reference_image_url": request.reference_image_url,
            "pose_sequence_url": request.pose_sequence_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("UniAnimate-DiT", params)
        
        # Estimate generation time
        estimated_time = unianimate_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"UniAnimate-DiT generation queued: {job_id}")
        
        # Check if model is installed
        service_info = unianimate_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. UniAnimate-DiT model not yet installed. Install ROCm and download from HuggingFace: ali-vilab/UniAnimate-DiT"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"UniAnimate generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/holocine")
async def generate_holocine(request: HoloCineRequest, background_tasks: BackgroundTasks):
    """Generate multi-shot narrative using HoloCine"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "negative_prompt": request.negative_prompt,
            "num_shots": request.num_shots,
            "frames_per_shot": int(request.shot_duration * 24),
            "shot_duration": request.shot_duration,
            "resolution": request.resolution,
            "style": request.style,
            "camera_movement": request.camera_movement,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("HoloCine", params)
        
        # Calculate frames per shot for estimation (shot_duration * fps)
        frames_per_shot = int(request.shot_duration * 24)  # Assume 24 fps for estimation
        
        # Estimate generation time
        estimated_time = holocine_service.estimate_generation_time(
            request.resolution,
            request.num_shots,
            frames_per_shot,
            request.num_inference_steps
        )
        
        logger.info(f"HoloCine generation queued: {job_id}")
        
        # Check if model is installed
        service_info = holocine_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. HoloCine model not yet installed. Install ROCm and download from HuggingFace: hlwang06/HoloCine"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"HoloCine generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/skyreels")
async def generate_skyreels(request: SkyReelsRequest, background_tasks: BackgroundTasks):
    """Generate human-centric video using SkyReels"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "reference_image_url": request.reference_image_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "facial_expression": request.facial_expression,
            "head_motion": request.head_motion,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("SkyReels", params)
        
        # Estimate generation time
        estimated_time = skyreels_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"SkyReels generation queued: {job_id}")
        
        # Check if model is installed
        service_info = skyreels_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. SkyReels model not yet installed. Install ROCm and download from HuggingFace: SkyworkAI/SkyReels-V1"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"SkyReels generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ovi")
async def generate_ovi(request: OVIVideoRequest, background_tasks: BackgroundTasks):
    """Generate audio-synced video using OVI"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "audio_url": request.audio_url,
            "image_url": request.reference_image_url,
            "prompt": request.prompt or "",
            "resolution": request.resolution,
            "fps": request.fps,
            "sync_quality": request.sync_quality,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("OVI Video", params)
        
        # Estimate generation time (assume default num_frames for audio-video sync)
        num_frames_estimate = 96  # Default for audio-video sync
        estimated_time = ovi_video_service.estimate_generation_time(
            request.resolution,
            num_frames_estimate,
            request.num_inference_steps,
            audio_enabled=True
        )
        
        logger.info(f"OVI Video generation queued: {job_id}")
        
        # Check if model is installed
        service_info = ovi_video_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. OVI Video model not yet installed. Install ROCm and download from HuggingFace: character-ai/Ovi"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"OVI generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/stable-video-infinite")
async def generate_stable_infinite(request: StableVideoInfiniteRequest, background_tasks: BackgroundTasks):
    """Generate infinite-length video using Stable Video Infinite"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "initial_image_url": request.initial_image_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "loop_seamlessly": request.loop_seamlessly,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("Stable Video Infinite", params)
        
        # Estimate generation time
        estimated_time = stable_video_infinite_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"Stable Video Infinite generation queued: {job_id}")
        
        # Check if model is installed
        service_info = stable_video_infinite_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. Stable Video Infinite model not yet installed. Install ROCm and download from HuggingFace: vita-video-gen/svi-model"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"Stable Video Infinite generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/mocha")
async def generate_mocha(request: MoChaRequest, background_tasks: BackgroundTasks):
    """Character replacement using MoCha"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "source_video_url": request.source_video_url,
            "first_frame_mask_url": request.source_mask_url,
            "reference_image_urls": [u for u in (request.reference_image_1_url, request.reference_image_2_url) if u],
            "prompt": request.prompt,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("MoCha", params)
        
        # Estimate generation time (assume default num_frames for character replacement)
        num_frames_estimate = 120  # Default for character replacement
        estimated_time = mocha_service.estimate_generation_time(
            "720p",  # Default resolution for estimation
            num_frames_estimate,
            request.num_inference_steps,
            2 if request.reference_image_2_url else 1  # Number of reference images
        )
        
        logger.info(f"MoCha generation queued: {job_id}")
        
        # Check if model is installed
        service_info = mocha_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. MoCha model not yet installed. Install ROCm and download from HuggingFace: Orange-3DV-Team/MoCha"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"MoCha generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/framepack")
async def generate_framepack(request: FramePackRequest, background_tasks: BackgroundTasks):
    """Generate video using FramePack"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "input_image_url": request.input_image_url,
            "prompt": request.prompt,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "motion_intensity": request.motion_intensity,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("FramePack", params)
        
        # Estimate generation time
        estimated_time = framepack_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"FramePack generation queued: {job_id}")
        
        # Check if model is installed
        service_info = framepack_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. FramePack model not yet installed. Install ROCm and download from HuggingFace: lllyasviel/FramePack"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"FramePack generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/lynx")
async def generate_lynx(request: LynxRequest, background_tasks: BackgroundTasks):
    """Generate personalized video using Lynx"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "prompt": request.prompt,
            "reference_image_url": request.reference_image_url,
            "num_frames": request.num_frames,
            "resolution": request.resolution,
            "fps": request.fps,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "identity_strength": request.identity_strength,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("Lynx", params)
        
        # Estimate generation time
        estimated_time = lynx_service.estimate_generation_time(
            request.resolution,
            request.num_frames,
            request.num_inference_steps
        )
        
        logger.info(f"Lynx generation queued: {job_id}")
        
        # Check if model is installed
        service_info = lynx_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video generation queued. Lynx model not yet installed. Install ROCm and download from HuggingFace: ByteDance/lynx"
        elif not service_info['gpu_available']:
            message = f"Video generation queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video generation queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"Lynx generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/lucy-edit")
async def generate_lucy_edit(request: LucyEditRequest, background_tasks: BackgroundTasks):
    """Edit video using Lucy Edit"""
    try:
        queue = get_video_gen_queue()
        
        # Prepare parameters
        params = {
            "source_video_url": request.source_video_url,
            "edit_prompt": request.edit_prompt,
            "edit_type": request.edit_type,
            "strength": request.strength,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps,
            "seed": request.seed
        }
        
        # Create job
        job_id = await queue.create_job("Lucy Edit", params)
        
        # Estimate generation time (Lucy Edit needs num_frames, estimate based on 5 seconds @ 24fps)
        estimated_num_frames = 120  # Assume ~5 seconds for estimation
        estimated_time = lucy_edit_service.estimate_generation_time(
            estimated_num_frames,
            request.num_inference_steps,
            request.strength
        )
        
        logger.info(f"Lucy Edit generation queued: {job_id}")
        
        # Check if model is installed
        service_info = lucy_edit_service.get_service_info()
        if not service_info['model_installed']:
            message = "Video editing queued. Lucy Edit model not yet installed. Install ROCm and download from HuggingFace: DecartAI/Lucy-Edit"
        elif not service_info['gpu_available']:
            message = f"Video editing queued. Warning: {service_info['gpu_message']}"
        else:
            message = "Video editing queued and will begin processing shortly."
        
        return VideoGenerationResponse(
            job_id=job_id,
            status="queued",
            message=message,
            created_at=datetime.utcnow(),
            estimated_time_seconds=int(estimated_time)
        )
    except Exception as e:
        logger.error(f"Lucy Edit generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{job_id}")
async def get_job_status(job_id: str):
    """Get status of video generation job"""
    try:
        queue = get_video_gen_queue()
        job = queue.get_job(job_id)
        
        if not job:
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
        
        # Convert output paths to URLs if available
        video_url = None
        thumbnail_url = None
        
        if job.output_path:
            # TODO: Generate proper URL for video download
            video_url = f"/api/videogen/download/{job_id}"
        
        if job.thumbnail_path:
            thumbnail_url = f"/api/videogen/thumbnail/{job_id}"
        
        return VideoStatusResponse(
            job_id=job.job_id,
            status=job.status.value,
            progress=job.progress,
            video_url=video_url,
            thumbnail_url=thumbnail_url,
            error_message=job.error_message,
            created_at=job.created_at,
            started_at=job.started_at,
            completed_at=job.completed_at,
            metadata=job.metadata
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/queue/stats")
async def get_queue_statistics():
    """Get queue statistics"""
    try:
        queue = get_video_gen_queue()
        stats = queue.get_statistics()
        active_jobs = queue.get_active_jobs()
        
        return {
            "statistics": stats,
            "active_jobs": [job.to_dict() for job in active_jobs]
        }
    except Exception as e:
        logger.error(f"Failed to get queue stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/queue/cleanup")
async def cleanup_old_jobs(days: int = 7):
    """Clean up old completed/failed jobs"""
    try:
        queue = get_video_gen_queue()
        deleted_count = queue.cleanup_old_jobs(days)
        
        return {
            "message": f"Cleaned up {deleted_count} old jobs",
            "deleted_count": deleted_count
        }
    except Exception as e:
        logger.error(f"Failed to cleanup jobs: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/health")
async def health_check():
    """Check video generation service health with AMD GPU/ROCm status"""
    queue = get_video_gen_queue()
    service_info = ltx_service.get_service_info()
    queue_stats = queue.get_statistics()
    
    # Check ROCm installation
    rocm_detected = False
    rocm_version = None
    try:
        import subprocess
        rocm_check = subprocess.run(['rocminfo', '--version'], 
                                   capture_output=True, text=True, timeout=2)
        if rocm_check.returncode == 0:
            rocm_detected = True
            rocm_version = rocm_check.stdout.strip()
    except:
        pass
    
    return {
        "status": "ready",
        "gpu_available": service_info['gpu_available'],
        "gpu_message": service_info['gpu_message'],
        "rocm_detected": rocm_detected,
        "rocm_version": rocm_version,
        "amd_gpu_support": "Radeon Pro W6800, MI250, MI300X, RX 7900 XTX and all ROCm-compatible AMD GPUs",
        "open_source_stack": True,
        "models_installed": service_info['model_installed'],
        "ltx_studio_ready": service_info['model_installed'] and service_info['gpu_available'],
        "queue_statistics": queue_stats,
        "memory_info": service_info['memory_info'],
        "message": "CreatorOne ready with open-source AMD GPU/ROCm stack." if service_info['model_installed'] and service_info['gpu_available'] else "CreatorOne ready. Install AMD GPU with ROCm and models for full video generation capabilities."
    }
