"""
FlixSyncTV — Creator Onboarding API Routes
===========================================

Onboarding choices for new creators:
1. Podcast / Live Events
2. AI Content
3. Indie Film
4. Hybrid

Includes Indie Film upload flow with S.A.C.A.R.R. Analysis.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import logging

from services.onboarding_service import (
    get_onboarding_service,
    CreatorType,
    ContentDestination,
    ContentOrigin,
    FilmUploadStatus,
    CREATOR_FEATURES
)

from ecosystem.common import current_user

logger = logging.getLogger(__name__)


def _acting_as(user: Dict, claimed: Optional[str]) -> str:
    """The id a change is made for. People act for themselves; an admin may act for anyone."""
    me = str(user["id"])
    if claimed and claimed != me and user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="You can only do this for your own account")
    return claimed or me


def _owned_upload(upload_id: str, user: Dict):
    upload = get_onboarding_service().get_film_upload(upload_id)
    if not upload or (str(upload.creator_id) != str(user["id"]) and user.get("role") != "admin"):
        raise HTTPException(status_code=404, detail="Upload not found")   # same answer whether it exists or not
    return upload

router = APIRouter(prefix="/api/onboarding", tags=["Creator Onboarding"])


# =============================================================================
# Request Models
# =============================================================================

class CreateProfileRequest(BaseModel):
    """Request to create creator profile"""
    user_id: str
    creator_type: str  # podcast_live, ai_content, indie_film, hybrid
    display_name: str = ""


class UpdateCreatorTypeRequest(BaseModel):
    """Request to update creator type"""
    user_id: str
    new_type: str


class CreateFilmUploadRequest(BaseModel):
    """Request to create indie film upload"""
    creator_id: str
    title: str
    description: str = ""
    genre: str = ""
    tags: List[str] = Field(default_factory=list)
    content_origin: str = "live_shot"  # ai_generated, live_shot, ai_assisted, mixed
    duration_minutes: int = 90


class PublishFilmRequest(BaseModel):
    """Request to publish film"""
    upload_id: str
    destination: str  # cineverse, flixsynctv, both


# =============================================================================
# ONBOARDING OPTIONS
# =============================================================================

@router.get("/options")
async def get_onboarding_options():
    """
    Get all onboarding options for new creators.
    
    Returns 4 creator types with their features and tools.
    """
    service = get_onboarding_service()
    options = service.get_onboarding_options()
    
    return {
        "options": options,
        "recommendation": "Choose based on your primary content focus. You can upgrade to Hybrid later."
    }


@router.get("/options/{creator_type}")
async def get_creator_type_details(creator_type: str):
    """Get detailed info for a specific creator type"""
    try:
        ct = CreatorType(creator_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid creator type: {creator_type}")
    
    features = CREATOR_FEATURES[ct]
    
    return {
        "type": creator_type,
        "name": features["name"],
        "description": features["description"],
        "features": features["features"],
        "tools": features["tools"],
        "pipelines": features.get("pipelines", []),
        "destinations": features.get("destinations", ["FlixSyncTV"])
    }


# =============================================================================
# CREATOR PROFILES
# =============================================================================

@router.post("/profile")
async def create_creator_profile(request: CreateProfileRequest, user: Dict = Depends(current_user)):
    """
    Create a new creator profile with selected type.
    
    This is the first step in onboarding - choosing your creator type.
    """
    service = get_onboarding_service()
    request.user_id = _acting_as(user, request.user_id)
    
    try:
        ct = CreatorType(request.creator_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid creator type: {request.creator_type}")
    
    # Check if profile already exists
    existing = service.get_creator_profile(request.user_id)
    if existing:
        raise HTTPException(status_code=400, detail="Creator profile already exists")
    
    profile = service.create_creator_profile(
        user_id=request.user_id,
        creator_type=ct,
        display_name=request.display_name
    )
    
    return {
        "profile_id": profile.profile_id,
        "user_id": profile.user_id,
        "creator_type": profile.creator_type.value,
        "display_name": profile.display_name,
        "enabled_features": profile.enabled_features,
        "available_tools": profile.available_tools,
        "onboarding_completed": profile.onboarding_completed,
        "next_step": "Complete your profile setup"
    }


@router.get("/profile/{user_id}")
async def get_creator_profile(user_id: str):
    """Get creator profile by user ID"""
    service = get_onboarding_service()
    profile = service.get_creator_profile(user_id)
    
    if not profile:
        raise HTTPException(status_code=404, detail="Creator profile not found")
    
    return {
        "profile_id": profile.profile_id,
        "user_id": profile.user_id,
        "creator_type": profile.creator_type.value,
        "creator_type_name": CREATOR_FEATURES[profile.creator_type]["name"],
        "display_name": profile.display_name,
        "bio": profile.bio,
        "enabled_features": profile.enabled_features,
        "available_tools": profile.available_tools,
        "onboarding_completed": profile.onboarding_completed,
        "stats": {
            "total_uploads": profile.total_uploads,
            "total_views": profile.total_views,
            "total_projects": profile.total_projects
        },
        "settings": {
            "default_destination": profile.default_destination.value,
            "auto_sacarr_analysis": profile.auto_sacarr_analysis
        }
    }


@router.post("/profile/{user_id}/complete")
async def complete_onboarding(user_id: str, user: Dict = Depends(current_user)):
    """Mark onboarding as complete"""
    service = get_onboarding_service()
    user_id = _acting_as(user, user_id)
    
    try:
        profile = service.complete_onboarding(user_id)
        return {
            "success": True,
            "message": "Onboarding completed!",
            "creator_type": profile.creator_type.value,
            "enabled_features": profile.enabled_features
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/profile/upgrade")
async def upgrade_creator_type(request: UpdateCreatorTypeRequest, user: Dict = Depends(current_user)):
    """
    Upgrade creator type (e.g., from AI Content to Hybrid).
    
    This unlocks additional features.
    """
    service = get_onboarding_service()
    request.user_id = _acting_as(user, request.user_id)
    
    try:
        new_type = CreatorType(request.new_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid creator type: {request.new_type}")
    
    try:
        profile = service.update_creator_type(request.user_id, new_type)
        return {
            "success": True,
            "message": f"Upgraded to {CREATOR_FEATURES[new_type]['name']}",
            "new_type": profile.creator_type.value,
            "enabled_features": profile.enabled_features,
            "available_tools": profile.available_tools
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/profile/{user_id}/features")
async def check_features(user_id: str):
    """Get creator's available features"""
    service = get_onboarding_service()
    profile = service.get_creator_profile(user_id)
    
    if not profile:
        raise HTTPException(status_code=404, detail="Creator profile not found")
    
    return {
        "user_id": user_id,
        "creator_type": profile.creator_type.value,
        "features": {
            feature: True for feature in profile.enabled_features
        },
        "tools": profile.available_tools
    }


# =============================================================================
# INDIE FILM UPLOADS
# =============================================================================

@router.post("/film/upload")
async def create_film_upload(request: CreateFilmUploadRequest, user: Dict = Depends(current_user)):
    """
    Create a new indie film upload.
    
    First step in the Indie Film flow:
    1. Upload → 2. S.A.C.A.R.R. Analysis → 3. Publish
    """
    service = get_onboarding_service()
    request.creator_id = _acting_as(user, request.creator_id)
    
    try:
        origin = ContentOrigin(request.content_origin)
    except ValueError:
        origin = ContentOrigin.LIVE_SHOT
    
    try:
        upload = service.create_film_upload(
            creator_id=request.creator_id,
            title=request.title,
            description=request.description,
            genre=request.genre,
            tags=request.tags,
            content_origin=origin,
            duration_minutes=request.duration_minutes
        )
        
        return {
            "upload_id": upload.upload_id,
            "title": upload.title,
            "status": upload.status.value,
            "content_origin": upload.content_origin.value,
            "next_step": "Run S.A.C.A.R.R. analysis using POST /api/onboarding/film/{upload_id}/analyze"
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/film/{upload_id}")
async def get_film_upload(upload_id: str):
    """Get film upload details"""
    service = get_onboarding_service()
    upload = service.get_film_upload(upload_id)
    
    if not upload:
        raise HTTPException(status_code=404, detail="Upload not found")
    
    return {
        "upload_id": upload.upload_id,
        "creator_id": upload.creator_id,
        "title": upload.title,
        "description": upload.description,
        "genre": upload.genre,
        "tags": upload.tags,
        "age_rating": upload.age_rating.value if upload.age_rating else None,
        "content_origin": upload.content_origin.value,
        "duration_minutes": upload.duration_minutes,
        "status": upload.status.value,
        "sacarr_score": upload.sacarr_score,
        "sacarr_passed": upload.sacarr_passed,
        "destination": upload.destination.value if upload.destination else None,
        "published_at": upload.published_at.isoformat() if upload.published_at else None,
        "has_trailer": upload.has_trailer,
        "has_highlights": upload.has_highlights
    }


@router.post("/film/{upload_id}/analyze")
async def run_sacarr_analysis(upload_id: str, user: Dict = Depends(current_user)):
    """
    Run S.A.C.A.R.R. Analysis on an indie film upload.
    
    S.A.C.A.R.R. = Scene Assessment, Content Analysis, Rating, Rendering
    
    This determines if the film can be published to CineVerse or FlixSyncTV.
    """
    service = get_onboarding_service()
    _owned_upload(upload_id, user)
    
    try:
        result = service.run_sacarr_analysis(upload_id)
        
        return {
            "analysis_id": result.analysis_id,
            "upload_id": result.upload_id,
            "overall_score": result.overall_score,
            "approved": result.approved,
            "scene_assessment": {
                "scene_count": result.scene_count,
                "quality_score": result.scene_quality_score
            },
            "content_analysis": {
                "violence_level": result.violence_level,
                "adult_content": result.adult_content,
                "language_rating": result.language_rating
            },
            "rating": {
                "suggested": result.suggested_rating.value,
                "rationale": result.rating_rationale
            },
            "rendering_quality": result.rendering_quality,
            "next_step": (
                f"Publish using POST /api/onboarding/film/{upload_id}/publish"
                if result.approved else
                "Review rejection reasons and resubmit"
            ),
            "notes": result.approval_notes if result.approved else result.rejection_reasons
        }
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/film/{upload_id}/publish")
async def publish_film(upload_id: str, request: PublishFilmRequest, user: Dict = Depends(current_user)):
    """
    Publish approved film to CineVerse or FlixSyncTV.
    
    Destinations:
    - CineVerse: Curated VR Movie Theater experience
    - FlixSyncTV: General streaming platform
    - Both: Publish to both platforms
    """
    service = get_onboarding_service()
    _owned_upload(upload_id, user)
    
    try:
        dest = ContentDestination(request.destination)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid destination: {request.destination}")
    
    try:
        upload = service.publish_film(upload_id, dest)
        
        destination_info = {
            ContentDestination.CINEVERSE: "VR Movie Theater (CineVerse)",
            ContentDestination.FLIXSYNCTV: "General Streaming (FlixSyncTV)",
            ContentDestination.BOTH: "Both CineVerse and FlixSyncTV"
        }
        
        return {
            "success": True,
            "upload_id": upload.upload_id,
            "title": upload.title,
            "destination": upload.destination.value,
            "destination_description": destination_info[dest],
            "published_at": upload.published_at.isoformat(),
            "status": upload.status.value
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/film/creator/{creator_id}")
async def get_creator_uploads(creator_id: str):
    """Get all uploads for a creator"""
    service = get_onboarding_service()
    uploads = service.get_creator_uploads(creator_id)
    
    return {
        "creator_id": creator_id,
        "uploads": [
            {
                "upload_id": u.upload_id,
                "title": u.title,
                "status": u.status.value,
                "sacarr_passed": u.sacarr_passed,
                "destination": u.destination.value if u.destination else None,
                "published_at": u.published_at.isoformat() if u.published_at else None
            }
            for u in uploads
        ],
        "total": len(uploads)
    }


# =============================================================================
# OPTIONAL EDITING
# =============================================================================

@router.post("/film/{upload_id}/trailer")
async def create_trailer(upload_id: str, user: Dict = Depends(current_user)):
    """Create auto-generated trailer for film"""
    service = get_onboarding_service()
    _owned_upload(upload_id, user)
    
    try:
        result = service.create_trailer(upload_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/film/{upload_id}/highlights")
async def create_highlights(upload_id: str, count: int = Query(default=5, le=10), user: Dict = Depends(current_user)):
    """Create highlight clips from film"""
    service = get_onboarding_service()
    _owned_upload(upload_id, user)
    
    try:
        result = service.create_highlights(upload_id, count)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/film/{upload_id}/metadata")
async def generate_metadata(upload_id: str, user: Dict = Depends(current_user)):
    """Auto-generate metadata for discoverability"""
    service = get_onboarding_service()
    _owned_upload(upload_id, user)
    
    try:
        result = service.generate_metadata(upload_id)
        return result
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


# =============================================================================
# STATS & INFO
# =============================================================================

@router.get("/stats")
async def get_onboarding_stats():
    """Get onboarding service statistics"""
    service = get_onboarding_service()
    return service.get_stats()


@router.get("/destinations")
async def get_destinations():
    """Get available publishing destinations"""
    return {
        "destinations": [
            {
                "id": "cineverse",
                "name": "CineVerse",
                "description": "Curated VR Movie Theater experience",
                "features": ["VR viewing", "Premium placement", "Theater experience"]
            },
            {
                "id": "flixsynctv",
                "name": "FlixSyncTV",
                "description": "General streaming platform",
                "features": ["Wide reach", "Standard streaming", "Discovery algorithms"]
            },
            {
                "id": "both",
                "name": "Both Platforms",
                "description": "Publish to both CineVerse and FlixSyncTV",
                "features": ["Maximum reach", "Multiple experiences"]
            }
        ]
    }


@router.get("/content-origins")
async def get_content_origins():
    """Get content origin types"""
    return {
        "origins": [
            {
                "id": "ai_generated",
                "name": "AI Generated",
                "description": "Content fully created using AI tools"
            },
            {
                "id": "live_shot",
                "name": "Live Shot",
                "description": "Traditional live-action filming"
            },
            {
                "id": "ai_assisted",
                "name": "AI Assisted",
                "description": "Live shot with AI enhancement/editing"
            },
            {
                "id": "mixed",
                "name": "Mixed",
                "description": "Combination of AI and live elements"
            }
        ]
    }
