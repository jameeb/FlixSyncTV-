"""
Cinematography API Routes for CreatorOne
Camera Moves x Lenses x Genres x Storyboarding
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.cinematography_service import (
    get_cinematography_service,
    ShotSuggestion
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/cinematography", tags=["Cinematography & Storyboarding"])


# ============================================================================
# Request Models
# ============================================================================

class ShotSuggestionRequest(BaseModel):
    """Request for a single shot suggestion"""
    scene_type: str = "dialogue"  # reveal, establishing, action, chase, dialogue, impact, hero_moment, horror
    genre: str = "drama"
    emotion: str = "emotion"  # epic, scale, fear, action, movement, energy, dialogue, clarity, comedy, emotion, intimacy, drama, power, weight, impact
    is_anime: bool = False


class ShotSequenceRequest(BaseModel):
    """Request for a shot sequence"""
    scene_description: str
    genre: str = "drama"
    duration_seconds: float = Field(default=30.0, ge=5.0, le=300.0)
    is_anime: bool = False


# ============================================================================
# Lens Endpoints
# ============================================================================

@router.get("/lenses")
async def get_all_lenses():
    """
    Get all lens ranges and their emotional meanings.
    
    Master lens guide:
    - 12-18mm: Godlike scale, terror, distortion
    - 18-24mm: Scale, chaos, fear, spectacle
    - 24-35mm: Movement, immersion, action
    - 35-50mm: Realism, clarity, dialogue
    - 50-85mm: Emotion, intimacy, tension
    - 85-135mm: Weight, power, compression
    - 135-200mm: Isolation, psychological pressure
    - 200mm+: Extreme compression, surveillance
    """
    service = get_cinematography_service()
    return {
        "lenses": service.get_all_lenses(),
        "quick_reference": {
            "scale_fear": "18-24mm",
            "movement_action": "24-35mm",
            "dialogue_clarity": "35-50mm",
            "emotion_intimacy": "50-85mm",
            "power_weight": "85-135mm"
        }
    }


@router.get("/lenses/{lens_range}")
async def get_lens_meaning(lens_range: str):
    """
    Get detailed meaning and usage for a specific lens range.
    
    Example: /api/cinematography/lenses/50-85mm
    """
    service = get_cinematography_service()
    lens_info = service.get_lens_meaning(lens_range)
    
    if not lens_info.get("name"):
        raise HTTPException(status_code=404, detail=f"Lens range '{lens_range}' not found")
    
    return lens_info


# ============================================================================
# Camera Move Endpoints
# ============================================================================

@router.get("/moves")
async def get_all_camera_moves():
    """
    Get all camera movements and their emotional effects.
    
    Categories:
    - Static: static, locked_frame
    - Horizontal: pan, whip_pan, tracking, dolly, slider
    - Vertical: tilt, crane, jib, pedestal
    - Depth: push_in, pull_back, dolly_zoom, crash_zoom
    - Circular: orbit, arc, parallax
    - Complex: drone, steadicam, handheld, long_take
    """
    service = get_cinematography_service()
    return {
        "moves": service.get_all_moves(),
        "categories": {
            "static": ["static", "locked_frame"],
            "horizontal": ["pan", "whip_pan", "tracking", "side_tracking", "dolly", "slider"],
            "vertical": ["tilt", "crane", "jib", "pedestal"],
            "depth": ["push_in", "pull_back", "dolly_zoom", "crash_zoom"],
            "circular": ["orbit", "arc", "parallax"],
            "complex": ["drone", "steadicam", "handheld", "long_take"],
            "special": ["vertigo", "whip_zoom", "snap_pan"]
        }
    }


@router.get("/moves/{move}")
async def get_camera_move_info(move: str):
    """
    Get detailed information about a specific camera move.
    
    Example: /api/cinematography/moves/dolly_zoom
    """
    service = get_cinematography_service()
    move_info = service.get_camera_move_info(move)
    
    return move_info


# ============================================================================
# Genre Cinematography Endpoints
# ============================================================================

@router.get("/genres")
async def get_all_genres():
    """
    Get cinematography guides for all supported genres.
    
    Genres:
    - action_superhero
    - martial_arts
    - fantasy_epic
    - sci_fi
    - kaiju
    - horror
    - thriller
    - drama
    - crime_gangster
    - comedy
    - tokusatsu
    """
    service = get_cinematography_service()
    return {
        "genres": service.get_all_genres(),
        "quick_pick": service.get_quick_pick_guide()
    }


@router.get("/genres/{genre}")
async def get_genre_cinematography(genre: str):
    """
    Get cinematography guide for a specific genre.
    
    Returns:
    - Recommended camera moves
    - Lens choices
    - Genre-specific rules
    - Film/show examples
    
    Example: /api/cinematography/genres/kaiju
    """
    service = get_cinematography_service()
    genre_info = service.get_genre_cinematography(genre)
    
    if not genre_info.get("moves"):
        raise HTTPException(status_code=404, detail=f"Genre '{genre}' not found")
    
    return genre_info


# ============================================================================
# Anime Cinematography Endpoints
# ============================================================================

@router.get("/anime")
async def get_anime_cinematography():
    """
    Get complete anime cinematography guide.
    
    Includes:
    - Core philosophy (virtual camera + virtual lens)
    - Virtual lens emotional map
    - Hybrid style (Kaiju × Tokusatsu × Anime)
    - Pure anime style
    - Anime-specific rules
    """
    service = get_cinematography_service()
    return service.get_anime_cinematography()


@router.get("/anime/{style}")
async def get_anime_style(style: str):
    """
    Get specific anime cinematography style.
    
    Styles:
    - hybrid_kaiju_anime: Godzilla Singular Point, Evangelion, Ultraman
    - pure_anime: Jujutsu Kaisen, Naruto, Demon Slayer
    
    Example: /api/cinematography/anime/hybrid_kaiju_anime
    """
    service = get_cinematography_service()
    style_info = service.get_anime_style(style)
    
    if not style_info:
        raise HTTPException(status_code=404, detail=f"Anime style '{style}' not found. Available: hybrid_kaiju_anime, pure_anime")
    
    return style_info


# ============================================================================
# Storyboard Endpoints
# ============================================================================

@router.get("/storyboard/rules")
async def get_storyboard_rules():
    """
    Get all storyboard rules and guidelines.
    
    Includes:
    - General rules
    - Things to avoid
    - Kaiju-specific rules
    - Anime-specific rules
    - Quick genre pick guide
    """
    service = get_cinematography_service()
    return service.get_storyboard_rules()


@router.post("/storyboard/suggest-shot")
async def suggest_shot(request: ShotSuggestionRequest):
    """
    Get a shot suggestion for a specific scene.
    
    Analyzes scene type, genre, and desired emotion to recommend:
    - Camera move
    - Lens choice
    - Emotional intent
    - Notes and rules
    
    Example request:
    {
        "scene_type": "impact",
        "genre": "kaiju",
        "emotion": "power",
        "is_anime": true
    }
    """
    service = get_cinematography_service()
    
    shot = service.suggest_shot_for_scene(
        scene_type=request.scene_type,
        genre=request.genre,
        emotion=request.emotion,
        is_anime=request.is_anime
    )
    
    return {
        "suggestion": shot.model_dump(),
        "genre_guide": service.get_genre_cinematography(request.genre)
    }


@router.post("/storyboard/generate-sequence")
async def generate_shot_sequence(request: ShotSequenceRequest):
    """
    Generate a complete shot sequence for a scene.
    
    Creates a sequence of shots with:
    - Camera moves progression
    - Lens choices per shot
    - Timing breakdown
    - Emotional arc
    
    Example request:
    {
        "scene_description": "A giant monster emerges from the ocean and attacks the city",
        "genre": "kaiju",
        "duration_seconds": 45,
        "is_anime": true
    }
    """
    service = get_cinematography_service()
    
    shots = service.generate_shot_sequence(
        scene_description=request.scene_description,
        genre=request.genre,
        duration_seconds=request.duration_seconds,
        is_anime=request.is_anime
    )
    
    return {
        "scene_description": request.scene_description,
        "genre": request.genre,
        "total_duration": request.duration_seconds,
        "shot_count": len(shots),
        "shots": [shot.model_dump() for shot in shots],
        "genre_rules": service.get_genre_cinematography(request.genre).get("rules", [])
    }


# ============================================================================
# Quick Reference Endpoints
# ============================================================================

@router.get("/quick-pick")
async def get_quick_pick_guide():
    """
    Get quick genre → lens+move recommendations.
    
    Fast reference for common scenarios:
    - action_kaiju: 24-35mm + tracking
    - drama_emotion: 85mm + slow push-in
    - horror: 18mm wide OR long telephoto
    - martial_arts: 35-50mm for clarity
    - epic_fantasy: crane + wides
    """
    service = get_cinematography_service()
    return {
        "quick_guide": service.get_quick_pick_guide(),
        "by_emotion": {
            "epic_scale": {"lens": "18-24mm", "moves": ["crane", "drone"]},
            "action_energy": {"lens": "24-35mm", "moves": ["tracking", "whip_pan"]},
            "dialogue": {"lens": "35-50mm", "moves": ["static", "slider"]},
            "emotion": {"lens": "50-85mm", "moves": ["push_in", "handheld"]},
            "power_weight": {"lens": "85-200mm", "moves": ["push_in", "crash_zoom"]}
        }
    }


@router.get("/pipeline-info")
async def get_pipeline_info():
    """
    Get cinematography's position in CreatorOne pipeline.
    
    The Cinematography Service provides intelligence for:
    - Shot planning in Authority Layer
    - Camera setup in Blender (Physical Reality Layer)
    - Movement execution in Performance Layer
    """
    return {
        "layer": "Intelligence Layer (Cross-cutting)",
        "name": "Cinematography Guide",
        "integrates_with": {
            "authority": "Shot planning & sequencing",
            "blender": "Camera placement, lens setup, movement paths",
            "performance": "Character blocking relative to camera"
        },
        "provides": [
            "Lens selection based on emotion",
            "Camera move recommendations",
            "Genre-specific rules",
            "Anime cinematography patterns",
            "Storyboard generation"
        ],
        "used_by": [
            "SeasonMaker (planning)",
            "VideoGenPanel (shot setup)",
            "CreatorOne (automated decisions)"
        ]
    }
