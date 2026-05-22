"""
CreatorOne Fusion Engine Routes
AI-driven intelligent video generation API
"""

from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
import logging
from datetime import datetime

from services.fusion_orchestrator import get_fusion_orchestrator
from fastapi.responses import FileResponse
import os

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/creatorone/fusion", tags=["CreatorOne Fusion Engine"])

# ============ Request Models ============

class FusionRequest(BaseModel):
    """Request to create fusion generation"""
    prompt: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Describe your cinematic video in detail. The AI will automatically select the best models."
    )
    resolution: Optional[str] = Field("720p", description="Video resolution")
    fps: Optional[int] = Field(24, ge=1, le=60, description="Frames per second")
    guidance_scale: Optional[float] = Field(7.5, ge=1.0, le=20.0, description="Guidance scale")
    num_inference_steps: Optional[int] = Field(50, ge=10, le=100, description="Inference steps")
    
    # PanelVerse mode controls
    mode: Optional[str] = Field("MULTIMEDIA", description="STATIC (comic panel) or MULTIMEDIA (motion).")
    panel_style: Optional[str] = Field(None, description="STATIC only: western | manga | webtoon")

# ============ Response Models ============

class FusionAnalysisResponse(BaseModel):
    """Response for prompt analysis"""
    selected_models: list
    reasoning: Dict[str, str]
    total_models: int
    estimated_complexity: str
    estimated_time_minutes: float

class FusionCreateResponse(BaseModel):
    """Response for fusion creation"""
    fusion_id: str
    status: str
    prompt: str
    analysis: Dict[str, Any]
    message: str
    created_at: str

class FusionStatusResponse(BaseModel):
    """Response for fusion status"""
    fusion_id: str
    prompt: str
    status: str
    analysis: Dict[str, Any]
    current_model_index: int
    total_models: int
    progress_percentage: float
    model_outputs: Dict[str, Optional[str]]
    final_output: Optional[str]
    final_output_url: Optional[str] = None
    output_mode: Optional[str] = None
    error_message: Optional[str]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]

# ============ Endpoints ============

@router.post("/analyze")
async def analyze_prompt(request: FusionRequest):
    """
    Analyze prompt and preview which models will be used
    
    This endpoint lets users see what the AI will do before starting generation.
    No video is generated - just analysis.
    """
    try:
        orchestrator = get_fusion_orchestrator()
        
        analysis = orchestrator.analyzer.analyze(
            request.prompt,
            {
                "resolution": request.resolution,
                "fps": request.fps
            }
        )
        
        # Estimate time (rough: 3 minutes per model)
        estimated_time = analysis["total_models"] * 3.0
        
        logger.info(f"Prompt analyzed: {analysis['total_models']} models selected")
        
        return FusionAnalysisResponse(
            selected_models=analysis["selected_models"],
            reasoning=analysis["reasoning"],
            total_models=analysis["total_models"],
            estimated_complexity=analysis["estimated_complexity"],
            estimated_time_minutes=estimated_time
        )
        
    except Exception as e:
        logger.error(f"Prompt analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create")
async def create_fusion(request: FusionRequest):
    """
    Create and start a new fusion generation
    
    This is the main endpoint for CreatorOne Fusion Engine.
    Simply provide your prompt and the AI handles everything:
    - Analyzes your prompt
    - Selects optimal models
    - Chains them together automatically
    - Returns one seamless video
    
    Example prompts:
    - "Create a cinematic hero's journey with epic music"
    - "Generate an infinite loop of a warrior battling a dragon"
    - "Make a character animation with facial expressions and audio"
    """
    try:
        # PanelVerse STATIC mode — short-circuit to image generation
        if (request.mode or "").upper() == "STATIC":
            from services.panelverse_service import (
                execute_panel_request, PanelMode, PanelStyle
            )
            style = None
            if request.panel_style:
                try:
                    style = PanelStyle(request.panel_style.lower())
                except ValueError:
                    raise HTTPException(status_code=422,
                                        detail=f"Invalid panel_style '{request.panel_style}'. Use western/manga/webtoon.")
            
            result = execute_panel_request(
                prompt=request.prompt,
                mode=PanelMode.STATIC,
                style=style or PanelStyle.WESTERN,
                has_audio=False,
            )
            job_id = result["job_id"]
            from datetime import datetime
            now = datetime.utcnow().isoformat()
            logger.info(f"STATIC panel generated: {job_id}")
            return FusionCreateResponse(
                fusion_id=job_id,
                status="completed",
                prompt=request.prompt,
                analysis={
                    "selected_models": result["pipeline"],
                    "reasoning": {stage: "STATIC mode pipeline" for stage in result["pipeline"]},
                    "total_models": len(result["pipeline"]),
                    "estimated_complexity": "low",
                    "architecture": "PanelVerse — STATIC",
                    "mode": "STATIC",
                    "style": result.get("style"),
                    "png_url": f"/api/creatorone/panelverse/output/{job_id}.png",
                    "psd_url": f"/api/creatorone/panelverse/output/{job_id}.psd",
                    "layers": result.get("layers", []),
                },
                message=f"Static panel generated in {result.get('style','western')} style ({len(result['pipeline'])} layers)",
                created_at=now
            )
        
        orchestrator = get_fusion_orchestrator()
        
        # Create fusion
        parameters = {
            "resolution": request.resolution,
            "fps": request.fps,
            "guidance_scale": request.guidance_scale,
            "num_inference_steps": request.num_inference_steps
        }
        
        fusion_id = await orchestrator.create_fusion(
            prompt=request.prompt,
            parameters=parameters
        )
        
        # Get fusion state
        fusion = orchestrator.get_fusion(fusion_id)
        
        # Start execution
        await orchestrator.start_fusion(fusion_id)
        
        # Get updated state
        fusion = orchestrator.get_fusion(fusion_id)
        
        logger.info(f"Fusion created and started: {fusion_id}")
        
        return FusionCreateResponse(
            fusion_id=fusion["fusion_id"],
            status=fusion["status"],
            prompt=fusion["prompt"],
            analysis=fusion["analysis"],
            message=f"Fusion generation started with {fusion['analysis']['total_models']} AI models",
            created_at=fusion["created_at"]
        )
        
    except Exception as e:
        logger.error(f"Fusion creation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{fusion_id}")
async def get_fusion_status(fusion_id: str):
    """
    Get current status of a fusion generation
    
    Returns detailed progress including:
    - Which models have completed
    - Current model being processed
    - Overall progress percentage
    - Final output (when complete)
    """
    try:
        orchestrator = get_fusion_orchestrator()
        
        # Check progress
        fusion = await orchestrator.check_fusion_progress(fusion_id)
        
        if not fusion:
            raise HTTPException(status_code=404, detail="Fusion not found")
        
        # Calculate progress
        total_models = fusion["analysis"]["total_models"]
        current_index = fusion["current_model_index"]
        progress = (current_index / total_models * 100) if total_models > 0 else 0
        
        # Build a streamable URL for the final output (if any)
        final_output = fusion.get("final_output")
        final_output_url = None
        if final_output:
            final_output_url = f"/api/creatorone/fusion/output/{fusion['fusion_id']}"
        
        return FusionStatusResponse(
            fusion_id=fusion["fusion_id"],
            prompt=fusion["prompt"],
            status=fusion["status"],
            analysis=fusion["analysis"],
            current_model_index=current_index,
            total_models=total_models,
            progress_percentage=progress,
            model_outputs=fusion.get("model_outputs", {}),
            final_output=final_output,
            final_output_url=final_output_url,
            output_mode=fusion.get("output_mode"),
            error_message=fusion.get("error_message"),
            created_at=fusion["created_at"],
            started_at=fusion.get("started_at"),
            completed_at=fusion.get("completed_at")
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get fusion status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/output/{fusion_id}")
async def stream_fusion_output(fusion_id: str):
    """
    Stream the final video output of a completed fusion.
    Works for both demo-mode outputs and real GPU-generated videos.
    """
    orchestrator = get_fusion_orchestrator()
    fusion = orchestrator.get_fusion(fusion_id)
    if not fusion:
        raise HTTPException(status_code=404, detail="Fusion not found")
    
    final_output = fusion.get("final_output")
    if not final_output:
        raise HTTPException(status_code=404, detail="No output available yet")
    
    if not os.path.exists(final_output):
        raise HTTPException(status_code=404, detail="Output file missing on disk")
    
    return FileResponse(
        final_output,
        media_type="video/mp4",
        filename=f"creatorone_{fusion_id}.mp4"
    )


@router.get("/examples")
async def get_example_prompts():
    """
    Get example prompts for inspiration
    
    These showcase different capabilities of the Fusion Engine.
    """
    examples = [
        {
            "title": "Epic Hero's Journey",
            "prompt": "Create a cinematic hero's journey video with a warrior character walking through dramatic landscapes, facial expressions showing determination, and epic orchestral music",
            "capabilities": ["Character Animation", "Facial Expressions", "Audio", "Cinematic Scenes"],
            "complexity": "high"
        },
        {
            "title": "Infinite Dragon Battle",
            "prompt": "Generate an infinite seamless loop of a dragon flying through stormy skies with continuous lightning and thunder sounds",
            "capabilities": ["Infinite Loop", "Audio", "Dramatic Effects"],
            "complexity": "medium"
        },
        {
            "title": "Character Portrait Animation",
            "prompt": "Animate a still portrait photo with realistic facial expressions, eye movements, and subtle head motion",
            "capabilities": ["Image to Video", "Facial Animation", "Character Consistency"],
            "complexity": "medium"
        },
        {
            "title": "Multi-Shot Narrative",
            "prompt": "Create a multi-shot cinematic story of a space explorer discovering a new planet, with dramatic music and scene transitions",
            "capabilities": ["Multi-Shot", "Narrative", "Audio", "Scene Generation"],
            "complexity": "high"
        },
        {
            "title": "Character Outfit Change",
            "prompt": "Take a video of a person and change their clothing to a medieval knight's armor while maintaining their identity and movements",
            "capabilities": ["Character Transfer", "Clothing Edit", "Identity Preservation"],
            "complexity": "high"
        },
        {
            "title": "Simple Scene Enhancement",
            "prompt": "Create a beautiful cinematic landscape video with dramatic lighting and atmospheric effects",
            "capabilities": ["Scene Generation", "Enhancement"],
            "complexity": "low"
        }
    ]
    
    return {
        "examples": examples,
        "total_count": len(examples)
    }

@router.get("/capabilities")
async def get_fusion_capabilities():
    """
    Get list of all capabilities available in Fusion Engine
    
    Shows what the AI can detect and which models handle each capability.
    """
    capabilities = [
        {
            "capability": "Cinematic Scene Generation",
            "models": ["LTX Studio", "WAN 2.2"],
            "keywords": ["cinematic", "scene", "landscape", "dramatic lighting"],
            "description": "Creates beautiful base video with professional cinematography"
        },
        {
            "capability": "Character Animation",
            "models": ["UniAnimate-DiT", "SkyReels"],
            "keywords": ["character", "person", "human", "animation", "facial expressions"],
            "description": "Animates human characters with realistic movement and expressions"
        },
        {
            "capability": "Audio Synchronization",
            "models": ["OVI Video"],
            "keywords": ["audio", "music", "sound", "voice", "speech"],
            "description": "Generates synchronized audio including music, speech, and sound effects"
        },
        {
            "capability": "Infinite Length Generation",
            "models": ["Stable Video Infinite"],
            "keywords": ["infinite", "loop", "continuous", "extended", "long"],
            "description": "Creates seamless infinite or very long videos"
        },
        {
            "capability": "Multi-Shot Narrative",
            "models": ["HoloCine"],
            "keywords": ["story", "narrative", "multi-shot", "sequence", "journey"],
            "description": "Creates cohesive multi-shot cinematic sequences"
        },
        {
            "capability": "Character Transfer & Identity",
            "models": ["MoCha", "Lynx"],
            "keywords": ["replace", "transfer", "consistent", "identity", "same person"],
            "description": "Transfers characters or maintains consistent identity across scenes"
        },
        {
            "capability": "Style & Clothing Edit",
            "models": ["Lucy Edit"],
            "keywords": ["edit", "change", "clothes", "clothing", "outfit", "style"],
            "description": "Modifies clothing, style, and appearance while preserving motion"
        },
        {
            "capability": "Image to Video",
            "models": ["FramePack"],
            "keywords": ["from image", "photo to video", "animate image", "still to motion"],
            "description": "Converts static images into animated videos"
        }
    ]
    
    return {
        "capabilities": capabilities,
        "total_count": len(capabilities),
        "total_models": 11
    }
