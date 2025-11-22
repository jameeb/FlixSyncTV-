"""
EasyEdit Routes
API endpoints for AI-powered video editing
"""

from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List
import logging

from services.easyedit_service import get_easyedit_service, EditingProject

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/easyedit", tags=["EasyEdit"])


# Request/Response Models
class CreateProjectRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Project title")
    mode: str = Field(..., description="Editing mode: 'auto' or 'manual'")
    preset: Optional[str] = Field(None, description="Editing preset (for auto mode)")
    selected_tools: Optional[List[str]] = Field(None, description="Selected editing tools (for manual mode)")
    
    class Config:
        schema_extra = {
            "example": {
                "title": "My Edited Video",
                "mode": "auto",
                "preset": "background_removal"
            }
        }


class UploadVideoRequest(BaseModel):
    video_url: str = Field(..., description="URL to video file")
    duration_seconds: float = Field(..., gt=0, description="Video duration in seconds")


class ProjectResponse(BaseModel):
    project_id: str
    user_id: str
    title: str
    mode: str
    video_url: Optional[str]
    video_duration_seconds: Optional[float]
    selected_tools: List[str]
    preset: Optional[str]
    editing_steps: List[dict]
    status: str
    created_at: str
    updated_at: str
    editing_job_id: Optional[str]
    output_url: Optional[str]


class EditingResponse(BaseModel):
    job_id: str
    project_id: str
    status: str
    mode: str
    tools: List[str]
    total_steps: int
    estimated_time_seconds: int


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
    Create a new editing project
    
    Modes:
    - auto: AI-driven editing with presets
    - manual: Step-by-step manual editing
    
    Editing Tools:
    - keyout: Background removal, green screen keying
    - frame: Frame-by-frame editing, transitions
    - natron: Compositing, effects, color grading
    
    Presets (for auto mode):
    - background_removal: Remove or replace video background
    - color_grade: Professional color correction and grading
    - smooth_transitions: Add professional transitions between scenes
    - full_production: Complete editing pipeline
    """
    try:
        service = get_easyedit_service()
        
        project = service.create_project(
            user_id=user_id,
            title=request.title,
            mode=request.mode,
            preset=request.preset,
            selected_tools=request.selected_tools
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
    Get all editing projects for the current user
    """
    try:
        service = get_easyedit_service()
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
    Get a specific editing project
    """
    try:
        service = get_easyedit_service()
        project = service.get_project(project_id, user_id)
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return ProjectResponse(**project.to_dict())
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get project: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to get project")


@router.post("/projects/{project_id}/upload-video", response_model=ProjectResponse)
async def upload_video(
    project_id: str,
    request: UploadVideoRequest,
    user_id: str = Depends(get_current_user_id)
):
    """
    Upload video to editing project
    
    This will also generate editing steps based on selected tools
    """
    try:
        service = get_easyedit_service()
        project = service.upload_video(
            project_id=project_id,
            user_id=user_id,
            video_url=request.video_url,
            duration_seconds=request.duration_seconds
        )
        
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return ProjectResponse(**project.to_dict())
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to upload video: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to upload video")


@router.post("/projects/{project_id}/edit", response_model=EditingResponse)
async def start_editing(
    project_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Start editing process
    
    This will:
    1. Validate project has video
    2. Create editing job
    3. Start processing editing steps
    4. Return job ID for status tracking
    """
    try:
        service = get_easyedit_service()
        result = service.start_editing(project_id, user_id)
        
        if not result:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return EditingResponse(**result)
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start editing: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to start editing")


@router.get("/status/{job_id}")
async def get_editing_status(
    job_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Get editing job status
    
    Returns progress information for editing process
    """
    # TODO: Implement actual job tracking
    # For now, return mock status
    return {
        "job_id": job_id,
        "status": "processing",
        "progress_percentage": 65,
        "current_step": 2,
        "current_tool": "Frame",
        "total_steps": 3,
        "estimated_time_remaining_seconds": 45,
        "message": "Applying frame-by-frame edits..."
    }


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: str,
    user_id: str = Depends(get_current_user_id)
):
    """
    Delete an editing project
    """
    try:
        service = get_easyedit_service()
        success = service.delete_project(project_id, user_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Project not found")
        
        return {"message": "Project deleted successfully", "project_id": project_id}
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete project: {str(e)}")
        raise HTTPException(status_code=500, detail="Failed to delete project")


@router.get("/tools")
async def get_editing_tools():
    """
    Get available editing tools
    
    Returns information about all editing tools:
    - KeyOut: Background removal, green screen keying
    - Frame: Frame-by-frame editing, transitions
    - Natron: Compositing, effects, color grading
    """
    service = get_easyedit_service()
    tools = service.get_editing_tools()
    
    return {
        "tools": [
            {
                "id": tool_id,
                **tool_info
            }
            for tool_id, tool_info in tools.items()
        ],
        "total_count": len(tools)
    }


@router.get("/presets")
async def get_editing_presets():
    """
    Get available editing presets for auto mode
    
    Presets are pre-configured editing workflows for common tasks
    """
    service = get_easyedit_service()
    presets = service.get_editing_presets()
    
    return {
        "presets": [
            {
                "id": preset_id,
                **preset_info
            }
            for preset_id, preset_info in presets.items()
        ],
        "total_count": len(presets)
    }


@router.get("/info")
async def get_easyedit_info():
    """
    Get EasyEdit platform information
    """
    return {
        "platform": "EasyEdit",
        "description": "AI-powered video editing pipeline with integrated tools",
        "modes": {
            "auto": {
                "name": "Auto Mode",
                "description": "AI-driven editing with intelligent presets",
                "features": [
                    "One-click editing",
                    "Pre-configured workflows",
                    "Intelligent tool selection",
                    "Optimized processing"
                ]
            },
            "manual": {
                "name": "Manual Mode",
                "description": "Step-by-step manual editing control",
                "features": [
                    "Full control over each step",
                    "Custom tool combinations",
                    "Fine-tuned parameters",
                    "Professional workflow"
                ]
            }
        },
        "tools": {
            "keyout": "Background removal and green screen keying",
            "frame": "Frame-by-frame editing and transitions",
            "natron": "Compositing, effects, and color grading"
        },
        "features": [
            "AI-powered editing pipeline",
            "Three integrated editing tools",
            "Auto and manual editing modes",
            "Pre-configured presets",
            "Progress tracking",
            "Edit history"
        ]
    }
