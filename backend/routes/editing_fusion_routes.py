"""
EasyEdit Fusion Engine Routes
AI-driven intelligent video editing API
"""

from fastapi import APIRouter, HTTPException
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
import logging

from services.editing_fusion_orchestrator import get_editing_fusion_orchestrator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/easyedit/fusion", tags=["EasyEdit Fusion Engine"])

# ============ Request Models ============

class EditingFusionRequest(BaseModel):
    """Request to create editing fusion"""
    prompt: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Describe the editing you want to perform"
    )
    source_video_url: str = Field(
        ...,
        description="URL of the source video to edit"
    )
    resolution: Optional[str] = Field("1080p", description="Output resolution")
    fps: Optional[int] = Field(30, ge=1, le=120, description="Output FPS")

# ============ Response Models ============

class EditingFusionAnalysisResponse(BaseModel):
    """Response for prompt analysis"""
    selected_tools: list
    reasoning: Dict[str, str]
    total_tools: int
    estimated_complexity: str
    estimated_time_minutes: float

class EditingFusionCreateResponse(BaseModel):
    """Response for fusion creation"""
    fusion_id: str
    status: str
    prompt: str
    source_video_url: str
    analysis: Dict[str, Any]
    message: str
    created_at: str

class EditingFusionStatusResponse(BaseModel):
    """Response for fusion status"""
    fusion_id: str
    prompt: str
    source_video_url: str
    status: str
    analysis: Dict[str, Any]
    current_tool_index: int
    total_tools: int
    progress_percentage: float
    tool_outputs: Dict[str, str]
    final_output: Optional[str]
    error_message: Optional[str]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]

# ============ Endpoints ============

@router.post("/analyze")
async def analyze_prompt(request: EditingFusionRequest):
    """Analyze editing prompt and preview which tools will be used"""
    try:
        orchestrator = get_editing_fusion_orchestrator()
        
        analysis = orchestrator.analyzer.analyze(
            request.prompt,
            {
                "resolution": request.resolution,
                "fps": request.fps
            }
        )
        
        # Estimate time (2 minutes per tool)
        estimated_time = analysis["total_tools"] * 2.0
        
        logger.info(f"Editing prompt analyzed: {analysis['total_tools']} tools selected")
        
        return EditingFusionAnalysisResponse(
            selected_tools=analysis["selected_tools"],
            reasoning=analysis["reasoning"],
            total_tools=analysis["total_tools"],
            estimated_complexity=analysis["estimated_complexity"],
            estimated_time_minutes=estimated_time
        )
        
    except Exception as e:
        logger.error(f"Editing prompt analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create")
async def create_fusion(request: EditingFusionRequest):
    """
    Create and start a new editing fusion
    
    Simply provide your editing instructions and source video:
    - AI analyzes your requirements
    - Selects optimal editing tools
    - Chains them together automatically
    - Returns final edited video
    """
    try:
        orchestrator = get_editing_fusion_orchestrator()
        
        # Create fusion
        parameters = {
            "resolution": request.resolution,
            "fps": request.fps
        }
        
        fusion_id = await orchestrator.create_fusion(
            prompt=request.prompt,
            source_video_url=request.source_video_url,
            parameters=parameters
        )
        
        # Get fusion state
        fusion = orchestrator.get_fusion(fusion_id)
        
        # Start execution
        await orchestrator.start_fusion(fusion_id)
        
        # Get updated state
        fusion = orchestrator.get_fusion(fusion_id)
        
        logger.info(f"Editing Fusion created and started: {fusion_id}")
        
        return EditingFusionCreateResponse(
            fusion_id=fusion["fusion_id"],
            status=fusion["status"],
            prompt=fusion["prompt"],
            source_video_url=fusion["source_video_url"],
            analysis=fusion["analysis"],
            message=f"Video editing started with {fusion['analysis']['total_tools']} tools",
            created_at=fusion["created_at"]
        )
        
    except Exception as e:
        logger.error(f"Editing fusion creation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{fusion_id}")
async def get_fusion_status(fusion_id: str):
    """Get current status of an editing fusion"""
    try:
        orchestrator = get_editing_fusion_orchestrator()
        
        fusion = orchestrator.get_fusion(fusion_id)
        
        if not fusion:
            raise HTTPException(status_code=404, detail="Fusion not found")
        
        # Calculate progress
        total_tools = fusion["analysis"]["total_tools"]
        current_index = fusion["current_tool_index"]
        progress = (current_index / total_tools * 100) if total_tools > 0 else 0
        
        return EditingFusionStatusResponse(
            fusion_id=fusion["fusion_id"],
            prompt=fusion["prompt"],
            source_video_url=fusion["source_video_url"],
            status=fusion["status"],
            analysis=fusion["analysis"],
            current_tool_index=current_index,
            total_tools=total_tools,
            progress_percentage=progress,
            tool_outputs=fusion.get("tool_outputs", {}),
            final_output=fusion.get("final_output"),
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

@router.get("/examples")
async def get_example_prompts():
    """Get example editing prompts for inspiration"""
    examples = [
        {
            "title": "Remove Background",
            "prompt": "Remove the background and isolate the main subject with clean edges",
            "tools": ["KeyOut", "Natron"],
            "complexity": "medium"
        },
        {
            "title": "Smooth Slow Motion",
            "prompt": "Create smooth slow motion with frame interpolation and temporal cleanup",
            "tools": ["Frame", "Natron"],
            "complexity": "medium"
        },
        {
            "title": "Color Grade + VFX",
            "prompt": "Apply cinematic color grading with enhanced contrast and add glow effects",
            "tools": ["Natron"],
            "complexity": "low"
        },
        {
            "title": "Complete Cinematic Edit",
            "prompt": "Remove background, add smooth frame interpolation, apply cinematic color grading with effects and final composite",
            "tools": ["KeyOut", "Frame", "Natron"],
            "complexity": "high"
        },
        {
            "title": "Style Transfer",
            "prompt": "Apply artistic style blending across frames with temporal consistency",
            "tools": ["Frame", "Natron"],
            "complexity": "medium"
        },
        {
            "title": "Green Screen Composite",
            "prompt": "Remove green screen background, stabilize footage, and composite with effects",
            "tools": ["KeyOut", "Frame", "Natron"],
            "complexity": "high"
        }
    ]
    
    return {
        "examples": examples,
        "total_count": len(examples)
    }

@router.get("/capabilities")
async def get_fusion_capabilities():
    """Get list of all capabilities available in EasyEdit Fusion Engine"""
    capabilities = [
        {
            "capability": "Background Removal & Object Isolation",
            "tools": ["KeyOut"],
            "keywords": ["background", "remove background", "green screen", "isolate", "cutout"],
            "description": "Smart background removal and object isolation using KeyOut"
        },
        {
            "capability": "Frame Interpolation & Temporal Processing",
            "tools": ["Frame"],
            "keywords": ["interpolation", "slow motion", "smooth", "temporal", "cleanup"],
            "description": "Frame interpolation, scene reconstruction, and temporal cleanup"
        },
        {
            "capability": "Style Transfer & Blending",
            "tools": ["Frame"],
            "keywords": ["style", "blend", "style transfer", "artistic"],
            "description": "Apply artistic styles with temporal consistency across frames"
        },
        {
            "capability": "Color Grading",
            "tools": ["Natron"],
            "keywords": ["color grade", "color correction", "brightness", "contrast", "saturation"],
            "description": "Professional node-based color grading and correction"
        },
        {
            "capability": "Visual Effects",
            "tools": ["Natron"],
            "keywords": ["effects", "vfx", "glow", "blur", "sharpen"],
            "description": "Add professional visual effects including glow, blur, sharpen, etc."
        },
        {
            "capability": "Compositing",
            "tools": ["Natron"],
            "keywords": ["composite", "compositing", "blend", "layers"],
            "description": "Node-based compositing for combining multiple elements"
        },
        {
            "capability": "Final Render & Post Production",
            "tools": ["Natron"],
            "keywords": ["render", "final", "post production", "finishing"],
            "description": "Final render passes with professional post-production finishing"
        }
    ]
    
    return {
        "capabilities": capabilities,
        "total_count": len(capabilities),
        "total_tools": 3
    }
