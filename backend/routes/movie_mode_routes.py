"""
Movie Mode Routes
API endpoints for long-form video creation
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from services.movie_mode_service import get_movie_mode_service, MovieProject

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/moviemode", tags=["Movie Mode"])


# Request/Response Models
class CreateProjectRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Movie title")
    mode: str = Field(..., description="Generation mode: 'video' or 'audio_only'")
    duration_preset: str = Field(..., description="Runtime preset: micro_episode, half_hour_episode, one_hour_episode, short_film, feature_film")
    script: Optional[str] = Field(None, description="Optional script/story text")
    
    class Config:
        schema_extra = {
            "example": {
                "title": "Epic Space Adventure",
                "mode": "video",
                "duration_preset": "half_hour_episode",
                "script": "In a distant galaxy, a brave explorer discovers an ancient civilization..."
            }
        }


class UpdateScriptRequest(BaseModel):
    script: str = Field(..., min_length=1, description="Script/story text")


class ProjectResponse(BaseModel):
    project_id: str
    user_id: str
    title: str
    mode: str
    duration_preset: str
    duration_minutes: int
    script: str
    scenes: List[dict]
    status: str
    created_at: str
    updated_at: str
    generation_job_id: Optional[str]
    output_url: Optional[str]


class GenerationResponse(BaseModel):
    job_id: str
    project_id: str
    status: str
    mode: str
    duration_minutes: int
    total_scenes: int
    estimated_time_minutes: int


# Dependency to get current user ID (mock for now)
def get_current_user_id() -> str:
    """Get current user ID - mock implementation"""
    # TODO: Integrate with actual auth system
    return "user_123"


@router.post("/create", response_model=ProjectResponse)
async def create_project(
    request: CreateProjectRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Create a new movie project
    
    Modes:
    - video: Long-form video generation using CreatorOne models
    - audio_only: Audio stories with synced animations
    
    Runtime presets (CreatorOne runtime standards):
    - micro_episode: 10 minutes
    - half_hour_episode: 22 minutes
    - one_hour_episode: 45-60 minutes
    - short_film: 10-60 minutes
    - feature_film: 80-90+ minutes
    """
    try:
        service = get_movie_mode_service()
        
        project = service.create_project(
            user_id=user_id,
            title=request.title,
            mode=request.mode,
            duration_preset=request.duration_preset,
            script=request.script
        )
        
        return ProjectResponse(**project.to_dict())
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to create project: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to create project")


@router.get("/projects", response_model=List[ProjectResponse])
async def get_projects(user_id: str = Depends(get_current_user_id)):
    """
    Get all movie projects for the current user
    """
    try:
        service = get_movie_mode_service()
        projects = service.get_user_projects(user_id)
        
        return [ProjectResponse(**p.to_dict()) for p in projects]
        
    except Exception as e:
        logger.error(f"Failed to get projects: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get projects")


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get a specific movie project
    """
    try:
        service = get_movie_mode_service()
        project = service.get_project(project_id, user_id)
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return ProjectResponse(**project.to_dict())
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get project: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get project")


@router.post("/projects/{project_id}/script", response_model=ProjectResponse)
async def update_script(
    project_id: str,
    request: UpdateScriptRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Update project script and regenerate scene breakdown
    """
    try:
        service = get_movie_mode_service()
        project = service.update_script(project_id, user_id, request.script)
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return ProjectResponse(**project.to_dict())
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to update script: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to update script")


@router.post("/projects/{project_id}/generate", response_model=GenerationResponse)
async def start_generation(
    project_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Start movie generation process
    
    This will:
    1. Validate project has script and scenes
    2. Create generation job
    3. Start processing scenes sequentially or in parallel
    4. Return job ID for status tracking
    """
    try:
        service = get_movie_mode_service()
        result = service.start_generation(project_id, user_id)
        
        if not result:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return GenerationResponse(**result)
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start generation: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to start generation")


@router.get("/status/{job_id}")
async def get_generation_status(
    job_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get generation job status
    
    Returns progress information for long-running movie generation
    """
    # TODO: Implement actual job tracking
    # For now, return mock status
    return {
        "job_id": job_id,
        "status": "processing",
        "progress_percentage": 45,
        "current_scene": 5,
        "total_scenes": 12,
        "estimated_time_remaining_minutes": 15,
        "message": "Generating scene 5 of 12..."
    }


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Delete a movie project
    """
    try:
        service = get_movie_mode_service()
        success = service.delete_project(project_id, user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return {"message": "Project deleted successfully", "project_id": project_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete project: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete project")


@router.get("/presets")
async def get_duration_presets():
    """
    Get available duration presets
    """
    service = get_movie_mode_service()
    presets = service.get_duration_presets()
    
    return {
        "presets": [
            {"id": "micro_episode", "label": "Micro Episode", "duration_minutes": presets["micro_episode"], "range": "10 min"},
            {"id": "half_hour_episode", "label": "Half-Hour Episode", "duration_minutes": presets["half_hour_episode"], "range": "22 min"},
            {"id": "one_hour_episode", "label": "One-Hour Episode", "duration_minutes": presets["one_hour_episode"], "range": "45-60 min"},
            {"id": "short_film", "label": "Short Film", "duration_minutes": presets["short_film"], "range": "10-60 min"},
            {"id": "feature_film", "label": "Feature Film", "duration_minutes": presets["feature_film"], "range": "80-90+ min"},
        ],
        "long_form_api": "/api/longform (segments, continuity, single-segment redo, full-runtime export)"
    }


@router.get("/info")
async def get_movie_mode_info():
    """
    Get Movie Mode platform information
    """
    return {
        "platform": "Movie Mode",
        "description": "Long-form video creation with AI-powered generation",
        "modes": {
            "video": {
                "name": "Video Mode",
                "description": "Full video generation using CreatorOne's 11 video models",
                "features": [
                    "High-quality cinematic video",
                    "Multiple video generation models",
                    "Scene-by-scene generation",
                    "Automatic scene transitions"
                ]
            },
            "audio_only": {
                "name": "Audio-Only Mode",
                "description": "Audio stories with synced animations",
                "features": [
                    "High-quality audio narration",
                    "Synchronized visual animations",
                    "Faster generation time",
                    "Ideal for storytelling and podcasts"
                ]
            }
        },
        "duration_presets": {
            "micro_episode": "10 minutes",
            "half_hour_episode": "22 minutes (2-3 micro episodes)",
            "one_hour_episode": "45-60 minutes (5-6 micro episodes)",
            "short_film": "10-60 minutes",
            "feature_film": "80-90+ minutes (13-20+ segments)"
        },
        "features": [
            "Script upload and management",
            "Automatic scene breakdown",
            "Progress tracking",
            "Multiple duration options",
            "Two generation modes (Video / Audio-Only)",
            "Project saving and management"
        ]
    }
