"""
Pipeline Routes
API endpoints for video generation pipelines
"""

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from typing import List, Optional, Literal, Dict, Any
from pydantic import BaseModel, Field
import logging
from datetime import datetime

from services.pipeline_orchestrator import get_pipeline_orchestrator, PipelineOrchestrator
from ecosystem.common import current_user


def _owned_pipeline(orchestrator, pipeline_id: str, user: Dict) -> Dict[str, Any]:
    """The pipeline if it belongs to the signed-in person (or they are an admin); otherwise 404."""
    pipeline = orchestrator.get_pipeline(pipeline_id)
    if not pipeline or (str(pipeline.get("created_by")) != str(user["id"]) and user.get("role") != "admin"):
        raise HTTPException(status_code=404, detail="Pipeline not found")
    return pipeline

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pipeline", tags=["Video Generation Pipelines"])

# ============ Request Models ============

class PipelineStepRequest(BaseModel):
    """Definition of a single pipeline step"""
    model_name: Literal[
        "LTX Studio",
        "WAN 2.2",
        "UniAnimate-DiT",
        "HoloCine",
        "SkyReels",
        "OVI Video",
        "Stable Video Infinite",
        "MoCha",
        "FramePack",
        "Lynx",
        "Lucy Edit"
    ]
    parameters: Dict[str, Any] = Field(
        ...,
        description="Model-specific parameters (prompt, resolution, etc.)"
    )

class CreatePipelineRequest(BaseModel):
    """Request to create a new pipeline"""
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    steps: List[PipelineStepRequest] = Field(..., min_items=1, max_items=10)

class StartPipelineRequest(BaseModel):
    """Request to start a pipeline"""
    pipeline_id: str

# ============ Response Models ============

class PipelineStepResponse(BaseModel):
    """Response for a pipeline step"""
    step_id: str
    model_name: str
    parameters: Dict[str, Any]
    status: Literal["pending", "processing", "completed", "failed"]
    job_id: Optional[str]
    output_path: Optional[str]
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]

class PipelineResponse(BaseModel):
    """Response for pipeline status"""
    pipeline_id: str
    name: str
    steps: List[Dict[str, Any]]
    created_by: Optional[str]
    status: Literal["pending", "processing", "completed", "failed", "paused"]
    current_step_index: int
    progress_percentage: float
    created_at: datetime
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    final_output_path: Optional[str]
    error_message: Optional[str]
    total_steps: int
    completed_steps: int

class PipelineListResponse(BaseModel):
    """Response for listing pipelines"""
    pipelines: List[PipelineResponse]
    total_count: int

class PipelineEstimateResponse(BaseModel):
    """Response for pipeline time estimation"""
    estimated_time_seconds: int
    estimated_time_minutes: float
    total_steps: int
    breakdown: List[Dict[str, Any]]

# ============ Endpoints ============

@router.post("/create")
async def create_pipeline(request: CreatePipelineRequest, user: Dict = Depends(current_user)):
    """
    Create a new video generation pipeline
    
    A pipeline chains multiple models together, passing output from one to the next.
    Example: LTX Studio → MoCha → Lucy Edit
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        
        # Convert steps to dict format
        steps = [
            {
                "model_name": step.model_name,
                "parameters": step.parameters
            }
            for step in request.steps
        ]
        
        # Create pipeline
        pipeline_id = await orchestrator.create_pipeline(
            name=request.name,
            steps=steps,
            created_by=str(user["id"])
        )
        
        logger.info(f"Pipeline created: {pipeline_id} with {len(steps)} steps")
        
        return {
            "pipeline_id": pipeline_id,
            "name": request.name,
            "total_steps": len(steps),
            "status": "pending",
            "message": f"Pipeline '{request.name}' created successfully with {len(steps)} steps"
        }
        
    except Exception as e:
        logger.error(f"Failed to create pipeline: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/start/{pipeline_id}")
async def start_pipeline(pipeline_id: str, background_tasks: BackgroundTasks, user: Dict = Depends(current_user)):
    """
    Start executing a pipeline
    
    The pipeline will begin executing step by step, chaining outputs automatically.
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        _owned_pipeline(orchestrator, pipeline_id, user)

        # Start pipeline execution
        success = await orchestrator.start_pipeline(pipeline_id)
        
        if not success:
            raise HTTPException(status_code=400, detail="Failed to start pipeline")
        
        # Get updated status
        pipeline = orchestrator.get_pipeline(pipeline_id)
        
        logger.info(f"Pipeline started: {pipeline_id}")
        
        return {
            "pipeline_id": pipeline_id,
            "status": "processing",
            "message": "Pipeline execution started",
            "current_step": pipeline["current_step_index"] + 1,
            "total_steps": pipeline["total_steps"]
        }
        
    except HTTPException:
        raise
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"Failed to start pipeline: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{pipeline_id}")
async def get_pipeline_status(pipeline_id: str, user: Dict = Depends(current_user)):
    """
    Get current status of a pipeline
    
    Returns detailed status including progress, current step, and outputs.
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        _owned_pipeline(orchestrator, pipeline_id, user)

        # Check progress and update
        pipeline = await orchestrator.check_pipeline_progress(pipeline_id)
        
        if not pipeline:
            raise HTTPException(status_code=404, detail="Pipeline not found")
        
        return PipelineResponse(**pipeline)
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get pipeline status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/list")
async def list_pipelines(created_by: Optional[str] = None, user: Dict = Depends(current_user)):
    """
    List all pipelines
    
    Optionally filter by creator.
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        
        if user.get("role") != "admin":
            if created_by and created_by != str(user["id"]):
                raise HTTPException(status_code=403, detail="You can only list your own pipelines")
            created_by = str(user["id"])
        pipelines = orchestrator.list_pipelines(created_by=created_by)
        
        return PipelineListResponse(
            pipelines=[PipelineResponse(**p) for p in pipelines],
            total_count=len(pipelines)
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to list pipelines: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/estimate")
async def estimate_pipeline_time(request: CreatePipelineRequest):
    """
    Estimate execution time for a pipeline
    
    Provides time estimate before actually creating/running the pipeline.
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        
        # Convert steps
        steps = [
            {
                "model_name": step.model_name,
                "parameters": step.parameters
            }
            for step in request.steps
        ]
        
        # Estimate time
        total_time = orchestrator.estimate_pipeline_time(steps)
        
        # Create breakdown
        breakdown = []
        for i, step in enumerate(steps):
            breakdown.append({
                "step": i + 1,
                "model": step["model_name"],
                "estimated_seconds": 180  # Default per step
            })
        
        return PipelineEstimateResponse(
            estimated_time_seconds=total_time,
            estimated_time_minutes=total_time / 60,
            total_steps=len(steps),
            breakdown=breakdown
        )
        
    except Exception as e:
        logger.error(f"Failed to estimate pipeline time: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/delete/{pipeline_id}")
async def delete_pipeline(pipeline_id: str, user: Dict = Depends(current_user)):
    """
    Delete a pipeline
    
    Note: Can only delete pipelines that are completed or failed.
    """
    try:
        orchestrator = get_pipeline_orchestrator()
        
        pipeline = _owned_pipeline(orchestrator, pipeline_id, user)

        if pipeline["status"] in ["processing", "pending"]:
            raise HTTPException(
                status_code=400,
                detail="Cannot delete active pipeline. Please wait for completion or cancel first."
            )
        
        orchestrator.delete_pipeline(pipeline_id)

        return {
            "pipeline_id": pipeline_id,
            "message": "Pipeline deleted successfully"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete pipeline: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/templates")
async def get_pipeline_templates():
    """
    Get predefined pipeline templates
    
    These are common pipeline configurations for quick use.
    """
    templates = [
        {
            "id": "cinematic-character",
            "name": "Cinematic Character Story",
            "description": "Generate base video, add character animation, enhance with multi-shot narrative",
            "models": ["LTX Studio", "UniAnimate-DiT", "HoloCine"],
            "estimated_time_minutes": 15
        },
        {
            "id": "infinite-audio-sync",
            "name": "Infinite Audio-Synced Video",
            "description": "Create infinite-length video with synchronized audio",
            "models": ["Stable Video Infinite", "OVI Video"],
            "estimated_time_minutes": 12
        },
        {
            "id": "character-transfer-edit",
            "name": "Character Transfer & Edit",
            "description": "Replace character and apply editing effects",
            "models": ["MoCha", "Lucy Edit"],
            "estimated_time_minutes": 10
        },
        {
            "id": "image-to-cinematic",
            "name": "Image to Cinematic Video",
            "description": "Convert single image to full cinematic video with motion",
            "models": ["FramePack", "WAN 2.2", "Lucy Edit"],
            "estimated_time_minutes": 12
        },
        {
            "id": "personalized-narrative",
            "name": "Personalized Multi-Shot Narrative",
            "description": "Create personalized character video with multi-shot storytelling",
            "models": ["Lynx", "HoloCine"],
            "estimated_time_minutes": 10
        },
        {
            "id": "full-production",
            "name": "Full Production Pipeline",
            "description": "Complete pipeline: base generation → character → motion → editing → effects",
            "models": ["LTX Studio", "MoCha", "UniAnimate-DiT", "Lucy Edit", "SkyReels"],
            "estimated_time_minutes": 25
        }
    ]
    
    return {
        "templates": templates,
        "total_count": len(templates)
    }
