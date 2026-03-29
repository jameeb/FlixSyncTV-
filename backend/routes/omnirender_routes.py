"""
OmniRender Core Engine API Routes
Dual-Style Fusion Rendering System

Two Versions:
- Owner Full: Full infrastructure with all render layers
- Creator Lite: Optimized for speed and efficiency
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.omnirender_service import (
    get_omnirender_service,
    RenderRequest,
    RenderStyle,
    RenderTier,
    AnimeInspiration,
    LiveActionInspiration,
    INFRASTRUCTURE,
    ANIME_LAYERS_FULL,
    ANIME_LAYERS_LITE,
    LIVE_ACTION_LAYERS_FULL,
    LIVE_ACTION_LAYERS_LITE
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/omnirender", tags=["OmniRender - Dual-Style Fusion Engine"])


# ============================================================================
# Request Models
# ============================================================================

class SubmitRenderRequest(BaseModel):
    """Request to submit a render job"""
    scene_id: str
    project_id: Optional[str] = None
    
    # Style
    style: str = "adaptive"  # anime, live_action, hybrid, adaptive
    tier: str = "creator_lite"  # owner_full, creator_lite
    
    # Inspirations
    anime_inspiration: Optional[str] = None
    live_action_inspiration: Optional[str] = None
    
    # Layer control
    enabled_layers: List[str] = Field(default_factory=list)
    layer_intensities: Dict[str, float] = Field(default_factory=dict)
    
    # Quality
    resolution: List[int] = Field(default=[1920, 1080])
    fps: int = Field(default=24, ge=12, le=120)
    samples: int = Field(default=128, ge=32, le=4096)
    
    # Output
    output_format: str = "exr"
    output_passes: List[str] = Field(default_factory=lambda: ["beauty", "depth", "normal"])
    
    # Priority
    priority: int = Field(default=50, ge=1, le=100)


# ============================================================================
# Info Endpoints
# ============================================================================

@router.get("/capabilities")
async def get_capabilities():
    """
    Get OmniRender capabilities for both tiers.
    
    OmniRender is a dual-style fusion rendering system that handles
    both anime and live-action at top-tier cinematic quality.
    
    Tiers:
    - Owner Full: All layers, maximum quality, virtual production
    - Creator Lite: Optimized for speed while maintaining quality
    """
    service = get_omnirender_service()
    return service.get_capabilities()


@router.get("/infrastructure")
async def get_infrastructure():
    """
    Get infrastructure component status.
    
    Components:
    - OpenCue: Render job scheduling
    - MoonRay: DreamWorks path tracer
    - CrowdRender: Distributed rendering
    - MinIO + Ceph: Storage
    - Kubernetes + Docker: Orchestration
    - Ray: Distributed computing
    - Grafana + Prometheus: Monitoring
    - Argo Workflows: Pipeline orchestration
    - Redis: Caching and queuing
    """
    service = get_omnirender_service()
    return service.get_infrastructure_status()


@router.get("/layer-priority")
async def get_layer_priority():
    """
    Get the shared layer priority order.
    
    Order: Art Base → Lighting → Detail → FX → Motion → 
           Stylization → Depth & Atmosphere → Contrast & Mood → 
           Real-Time Adaptation → Adaptive Balancing
    """
    service = get_omnirender_service()
    return {
        "priority_order": service.get_layer_priority(),
        "description": "Scenes dynamically prioritize layers to match tone, genre, and mood"
    }


# ============================================================================
# Style & Layer Endpoints
# ============================================================================

@router.get("/styles")
async def get_styles():
    """Get available render styles"""
    return {
        "styles": [
            {
                "id": "anime",
                "name": "Anime Style",
                "description": "Hand-painted, soft, stylized, expressive, cinematic",
                "inspirations": [a.value for a in AnimeInspiration]
            },
            {
                "id": "live_action",
                "name": "Live-Action Style",
                "description": "Realistic, atmospheric, high-scale, VFX-integrated",
                "inspirations": [l.value for l in LiveActionInspiration]
            },
            {
                "id": "hybrid",
                "name": "Hybrid Style",
                "description": "Blend of anime and live-action elements",
                "inspirations": []
            },
            {
                "id": "adaptive",
                "name": "Adaptive Style",
                "description": "Dynamically switches per scene, action, dialogue, or climax",
                "inspirations": []
            }
        ]
    }


@router.get("/tiers")
async def get_tiers():
    """Get available render tiers (Owner Full vs Creator Lite)"""
    return {
        "tiers": [
            {
                "id": "owner_full",
                "name": "OmniRender Full (Owner)",
                "description": "Full infrastructure with all render layers",
                "features": [
                    "All anime layers (6 layers)",
                    "All live-action layers (7 layers)",
                    "Virtual production support",
                    "Real-time preview",
                    "Up to 8K resolution",
                    "Up to 4096 samples",
                    "Full infrastructure access"
                ],
                "anime_layers": len(ANIME_LAYERS_FULL),
                "live_action_layers": len(LIVE_ACTION_LAYERS_FULL)
            },
            {
                "id": "creator_lite",
                "name": "OmniRender Lite (Creator)",
                "description": "Optimized for speed and efficiency",
                "features": [
                    "Optimized anime layers (4 layers)",
                    "Optimized live-action layers (4 layers)",
                    "Real-time preview",
                    "Up to 4K resolution",
                    "Up to 512 samples",
                    "Efficient GPU usage"
                ],
                "anime_layers": len(ANIME_LAYERS_LITE),
                "live_action_layers": len(LIVE_ACTION_LAYERS_LITE)
            }
        ]
    }


@router.get("/layers/anime")
async def get_anime_layers(tier: str = "creator_lite"):
    """
    Get anime style layers.
    
    Full (Owner):
    - 1A: Base Layer — Painted Reality (Ghibli + CloverWorks)
    - 2A: Lighting Layer — Soft Cinematic Illumination (Kyoto + Wit)
    - 3A: Detail Layer — Selective Realism (MAPPA + Madhouse)
    - 4A: FX Layer — Cinematic Effects (Ufotable)
    - 5A: Motion Layer — Animated Priority (Bones)
    - 6A: Stylization Override — Controlled Chaos (Trigger)
    
    Lite (Creator):
    - 1A: Base Layer (combined)
    - 2A: Lighting & Detail Layer (combined)
    - 3A: FX & Motion Layer (combined)
    - 4A: Stylization Override
    """
    service = get_omnirender_service()
    render_tier = RenderTier.OWNER_FULL if tier == "owner_full" else RenderTier.CREATOR_LITE
    
    return {
        "tier": tier,
        "style": "anime",
        "layers": service.get_anime_layers(render_tier),
        "final_output": "Hand-painted, soft, stylized, expressive, cinematic"
    }


@router.get("/layers/live-action")
async def get_live_action_layers(tier: str = "creator_lite"):
    """
    Get live-action style layers.
    
    Full (Owner):
    - 1L: Base Lighting — Natural & Organic (A24 + Universal)
    - 2L: Cinematic Depth & Composition (Paramount)
    - 3L: Clean VFX & CGI Integration (Marvel + Lucasfilm)
    - 4L: Scale & Atmospheric Layer (Legendary)
    - 5L: Dark Mode / Contrast & Mood (Warner + Blumhouse)
    - 6L: Real-Time & Virtual Production (Lucasfilm)
    - 7L: Adaptive Balancing (Universal)
    
    Lite (Creator):
    - 1L: Base & Lighting Layer (combined)
    - 2L: Depth & VFX Layer (combined)
    - 3L: Scale, Atmosphere & Mood (combined)
    - 4L: Real-Time & Adaptive Balancing
    """
    service = get_omnirender_service()
    render_tier = RenderTier.OWNER_FULL if tier == "owner_full" else RenderTier.CREATOR_LITE
    
    return {
        "tier": tier,
        "style": "live_action",
        "layers": service.get_live_action_layers(render_tier),
        "final_output": "Realistic, atmospheric, high-scale, VFX-integrated"
    }


@router.get("/inspirations/anime")
async def get_anime_inspirations():
    """Get anime studio inspirations"""
    inspirations = {
        "ghibli": {"name": "Studio Ghibli", "feel": "Hand-painted, soft, whimsical"},
        "cloverworks": {"name": "CloverWorks", "feel": "Clean linework, gradients"},
        "kyoto": {"name": "Kyoto Animation", "feel": "Emotional lighting, detail"},
        "wit": {"name": "Wit Studio", "feel": "Atmospheric depth, epic scale"},
        "mappa": {"name": "MAPPA", "feel": "Selective realism, dynamic"},
        "madhouse": {"name": "Madhouse", "feel": "PBR-adapted, cinematic"},
        "ufotable": {"name": "Ufotable", "feel": "Cinematic FX, glow, particles"},
        "bones": {"name": "Bones", "feel": "Motion clarity, fluid action"},
        "trigger": {"name": "Studio Trigger", "feel": "Bold, explosive, stylized"}
    }
    return {"inspirations": inspirations}


@router.get("/inspirations/live-action")
async def get_live_action_inspirations():
    """Get live-action studio inspirations"""
    inspirations = {
        "a24": {"name": "A24", "feel": "Intimate, grounded, artistic"},
        "universal": {"name": "Universal", "feel": "Adaptive, balanced, versatile"},
        "paramount": {"name": "Paramount", "feel": "Classic depth, cinematic framing"},
        "marvel": {"name": "Marvel Studios", "feel": "Clean VFX, polished"},
        "lucasfilm": {"name": "Lucasfilm", "feel": "Virtual production, immersive"},
        "legendary": {"name": "Legendary", "feel": "Epic scale, atmospheric"},
        "warner": {"name": "Warner Bros.", "feel": "Dark, dramatic, contrast"},
        "blumhouse": {"name": "Blumhouse", "feel": "Horror-ready, tension"}
    }
    return {"inspirations": inspirations}


# ============================================================================
# Render Endpoints
# ============================================================================

@router.post("/render")
async def submit_render(request: SubmitRenderRequest):
    """
    Submit a render job.
    
    Example request (Creator Lite - Anime):
    {
        "scene_id": "scene_001",
        "style": "anime",
        "tier": "creator_lite",
        "anime_inspiration": "ufotable",
        "resolution": [1920, 1080],
        "samples": 256
    }
    
    Example request (Owner Full - Live Action):
    {
        "scene_id": "scene_001",
        "style": "live_action",
        "tier": "owner_full",
        "live_action_inspiration": "legendary",
        "resolution": [3840, 2160],
        "samples": 1024
    }
    """
    service = get_omnirender_service()
    
    try:
        style = RenderStyle(request.style)
        tier = RenderTier(request.tier)
        
        anime_insp = None
        if request.anime_inspiration:
            anime_insp = AnimeInspiration(request.anime_inspiration)
        
        la_insp = None
        if request.live_action_inspiration:
            la_insp = LiveActionInspiration(request.live_action_inspiration)
        
        render_request = RenderRequest(
            scene_id=request.scene_id,
            project_id=request.project_id,
            style=style,
            tier=tier,
            anime_inspiration=anime_insp,
            live_action_inspiration=la_insp,
            enabled_layers=request.enabled_layers,
            layer_intensities=request.layer_intensities,
            resolution=request.resolution,
            fps=request.fps,
            samples=request.samples,
            output_format=request.output_format,
            output_passes=request.output_passes,
            priority=request.priority
        )
        
        job = await service.submit_render(render_request)
        
        return {
            "success": True,
            "job_id": job.job_id,
            "request_id": job.request_id,
            "status": job.status,
            "tier": request.tier,
            "style": request.style,
            "estimated_time_seconds": job.estimated_time_remaining_seconds,
            "nodes_assigned": job.nodes_assigned
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid parameter: {str(e)}")
    except Exception as e:
        logger.error(f"Render submission failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/render/{job_id}")
async def get_render_status(job_id: str):
    """Get render job status"""
    service = get_omnirender_service()
    
    job = await service.get_job_status(job_id)
    
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress_percent": job.progress_percent,
        "current_layer": job.current_layer,
        "frames_completed": job.frames_completed,
        "frames_total": job.frames_total,
        "estimated_time_remaining_seconds": job.estimated_time_remaining_seconds,
        "nodes_assigned": job.nodes_assigned,
        "output_url": job.output_url,
        "preview_url": job.preview_url
    }


# ============================================================================
# Pipeline Integration
# ============================================================================

@router.get("/pipeline-info")
async def get_pipeline_info():
    """
    Get OmniRender's position in the CreatorOne pipeline.
    
    OmniRender is the final visual rendering layer that takes
    composed scenes and produces the final output.
    """
    return {
        "layer": "Output Rendering Layer",
        "name": "OmniRender Core Engine",
        "pipeline_position": "After LTX refinement, before final encoding",
        "pipeline_flow": "CreatorOne → FramePack → MagaHuman → Blender → UniAnimate → LTX → OmniRender → Output",
        "receives_from": {
            "LTX": "Refined frames with polished textures and expressions",
            "Blender": "3D scene data for hybrid rendering",
            "HeartMuLa": "Audio timing for sync rendering"
        },
        "outputs_to": {
            "Film Encoder": "EXR/DPX sequences",
            "VR Pipeline": "Stereo renders",
            "Preview": "Compressed playback"
        },
        "dual_style": {
            "anime": "Hand-painted, soft, stylized, expressive, cinematic",
            "live_action": "Realistic, atmospheric, high-scale, VFX-integrated",
            "adaptive": "Switch seamlessly per scene, action, dialogue, or climax"
        },
        "essence": "OmniRender produces both anime and live-action at top-tier cinematic quality—flexible, adaptive, immersive, and instantly genre-ready."
    }
