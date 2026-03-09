"""
HeartMuLa AI Music Generator API Routes
Open-source music generation for CreatorOne pipeline
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.heartmula_service import (
    get_heartmula_service,
    MusicGenerationRequest,
    MusicGenre,
    MusicMood,
    VocalType,
    MusicDuration
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/heartmula", tags=["HeartMuLa Music Generation"])


# ============================================================================
# Request Models
# ============================================================================

class GenerateMusicRequest(BaseModel):
    """Request to generate music"""
    prompt: Optional[str] = None
    lyrics: Optional[str] = None
    genre: str = "cinematic"
    mood: str = "dramatic"
    vocal_type: str = "instrumental"
    tempo_bpm: int = Field(default=120, ge=60, le=200)
    duration: str = "medium"
    duration_seconds: Optional[int] = None
    style_tags: List[str] = Field(default_factory=list)
    seed: Optional[int] = None
    temperature: float = Field(default=0.8, ge=0.1, le=1.5)
    
    # CreatorOne integration
    scene_id: Optional[str] = None
    project_id: Optional[str] = None
    sync_to_video: bool = False
    video_duration_seconds: Optional[float] = None


class SceneMusicRequest(BaseModel):
    """Request for scene-specific music"""
    scene_description: str
    duration_seconds: float
    mood: str = "dramatic"
    genre: str = "cinematic"


class SoundtrackRequest(BaseModel):
    """Request for full project soundtrack"""
    project_id: str
    scenes: List[Dict[str, Any]]
    overall_mood: str = "dramatic"


# ============================================================================
# Info Endpoints
# ============================================================================

@router.get("/capabilities")
async def get_capabilities():
    """
    Get HeartMuLa capabilities and supported options.
    
    HeartMuLa is an open-source AI music generator that creates
    studio-quality songs from text prompts and lyrics.
    """
    service = get_heartmula_service()
    return service.get_capabilities()


@router.get("/presets")
async def get_presets():
    """
    Get preset configurations for common use cases.
    
    Presets include: scene_background, action_sequence, emotional_moment,
    epic_finale, romantic_scene, mystery_tension, pop_song, lofi_background
    """
    service = get_heartmula_service()
    return {
        "presets": service.get_presets()
    }


@router.get("/genres")
async def get_genres():
    """Get all supported music genres"""
    return {
        "genres": [
            {"id": g.value, "name": g.value.replace("-", " ").title()}
            for g in MusicGenre
        ]
    }


@router.get("/moods")
async def get_moods():
    """Get all supported music moods"""
    return {
        "moods": [
            {"id": m.value, "name": m.value.title()}
            for m in MusicMood
        ]
    }


@router.get("/vocal-types")
async def get_vocal_types():
    """Get all supported vocal types"""
    return {
        "vocal_types": [
            {"id": v.value, "name": v.value.title()}
            for v in VocalType
        ]
    }


# ============================================================================
# Generation Endpoints
# ============================================================================

@router.post("/generate")
async def generate_music(request: GenerateMusicRequest):
    """
    Generate music using HeartMuLa.
    
    Supports:
    - Text-to-music generation
    - Lyrics-conditioned song generation
    - Style tags for fine-grained control
    - Various durations from clips to full songs
    
    Example request:
    {
        "prompt": "An uplifting electronic track for a montage",
        "genre": "electronic",
        "mood": "energetic",
        "vocal_type": "instrumental",
        "tempo_bpm": 128,
        "duration": "medium"
    }
    """
    service = get_heartmula_service()
    
    try:
        # Map string values to enums
        genre = MusicGenre(request.genre) if request.genre else MusicGenre.CINEMATIC
        mood = MusicMood(request.mood) if request.mood else MusicMood.DRAMATIC
        vocal_type = VocalType(request.vocal_type) if request.vocal_type else VocalType.INSTRUMENTAL
        duration = MusicDuration(request.duration) if request.duration else MusicDuration.MEDIUM
        
        music_request = MusicGenerationRequest(
            prompt=request.prompt,
            lyrics=request.lyrics,
            genre=genre,
            mood=mood,
            vocal_type=vocal_type,
            tempo_bpm=request.tempo_bpm,
            duration=duration,
            duration_seconds=request.duration_seconds,
            style_tags=request.style_tags,
            seed=request.seed,
            temperature=request.temperature,
            scene_id=request.scene_id,
            project_id=request.project_id,
            sync_to_video=request.sync_to_video,
            video_duration_seconds=request.video_duration_seconds
        )
        
        result = await service.generate_music(music_request)
        
        return {
            "success": True,
            "request_id": result.request_id,
            "status": result.status,
            "audio_url": result.audio_url,
            "duration_seconds": result.duration_seconds,
            "metadata": {
                "genre": result.genre,
                "mood": result.mood,
                "tempo_bpm": result.tempo_bpm,
                "style_tags": result.style_tags,
                "model_used": result.model_used,
                "seed_used": result.seed_used
            }
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid parameter value: {str(e)}")
    except Exception as e:
        logger.error(f"Music generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Music generation failed: {str(e)}")


@router.post("/generate-scene-music")
async def generate_scene_music(request: SceneMusicRequest):
    """
    Generate background music for a specific scene.
    
    Optimized for CreatorOne pipeline integration.
    Automatically adjusts duration to match video.
    
    Example request:
    {
        "scene_description": "A tense confrontation in a dark alley",
        "duration_seconds": 45.0,
        "mood": "tense",
        "genre": "cinematic"
    }
    """
    service = get_heartmula_service()
    
    try:
        mood = MusicMood(request.mood) if request.mood else MusicMood.DRAMATIC
        genre = MusicGenre(request.genre) if request.genre else MusicGenre.CINEMATIC
        
        result = await service.generate_scene_music(
            scene_description=request.scene_description,
            duration_seconds=request.duration_seconds,
            mood=mood,
            genre=genre
        )
        
        return {
            "success": True,
            "request_id": result.request_id,
            "status": result.status,
            "audio_url": result.audio_url,
            "duration_seconds": result.duration_seconds,
            "scene_music": True
        }
    except Exception as e:
        logger.error(f"Scene music generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Scene music generation failed: {str(e)}")


@router.post("/generate-soundtrack")
async def generate_soundtrack(request: SoundtrackRequest):
    """
    Generate a complete soundtrack for a project.
    
    Creates music for multiple scenes with continuity.
    
    Example request:
    {
        "project_id": "proj_123",
        "scenes": [
            {"description": "Opening scene", "duration_seconds": 30, "mood": "mysterious"},
            {"description": "Chase scene", "duration_seconds": 60, "mood": "energetic"},
            {"description": "Finale", "duration_seconds": 45, "mood": "epic"}
        ],
        "overall_mood": "dramatic"
    }
    """
    service = get_heartmula_service()
    
    try:
        overall_mood = MusicMood(request.overall_mood) if request.overall_mood else MusicMood.DRAMATIC
        
        results = await service.generate_soundtrack(
            project_id=request.project_id,
            scenes=request.scenes,
            overall_mood=overall_mood
        )
        
        return {
            "success": True,
            "project_id": request.project_id,
            "track_count": len(results),
            "tracks": [
                {
                    "request_id": r.request_id,
                    "status": r.status,
                    "audio_url": r.audio_url,
                    "duration_seconds": r.duration_seconds
                }
                for r in results
            ]
        }
    except Exception as e:
        logger.error(f"Soundtrack generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Soundtrack generation failed: {str(e)}")


# ============================================================================
# Status & Management Endpoints
# ============================================================================

@router.get("/status/{request_id}")
async def get_generation_status(request_id: str):
    """Get the status of a music generation job"""
    service = get_heartmula_service()
    
    result = service.get_job_status(request_id)
    
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "request_id": result.request_id,
        "status": result.status,
        "audio_url": result.audio_url,
        "duration_seconds": result.duration_seconds,
        "metadata": {
            "genre": result.genre,
            "mood": result.mood,
            "tempo_bpm": result.tempo_bpm
        }
    }


# ============================================================================
# CreatorOne Integration Endpoints
# ============================================================================

@router.get("/pipeline-info")
async def get_pipeline_info():
    """
    Get HeartMuLa's position in the CreatorOne pipeline.
    
    HeartMuLa operates as the Audio Layer, parallel to the
    Performance Layer (WAN/UniAnimate).
    """
    return {
        "layer": "Audio Layer",
        "name": "HeartMuLa",
        "pipeline_position": "parallel_to_performance",
        "pipeline_flow": {
            "standard": "CreatorOne → FramePack → [HeartMuLa + WAN/UniAnimate] → LTX → Output",
            "with_music": "CreatorOne → FramePack → HeartMuLa (music) + Blender (3D) + WAN (motion) → LTX → Output"
        },
        "owns": [
            "Background music generation",
            "Song creation with lyrics",
            "Sound design",
            "Audio-video synchronization",
            "Mood-based scoring"
        ],
        "never": [
            "Video rendering",
            "Visual effects",
            "Camera control",
            "Scene composition"
        ],
        "integration_points": {
            "input": ["Scene descriptions", "Mood tags", "Duration requirements", "Lyrics"],
            "output": ["WAV audio files", "Timing metadata", "Beat markers"]
        }
    }
