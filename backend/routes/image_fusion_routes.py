"""
PictureMe Fusion Engine Routes
AI-driven intelligent image generation API
"""

from fastapi import APIRouter, HTTPException
from typing import Optional, Dict, Any
from pydantic import BaseModel, Field
import logging

from services.image_fusion_orchestrator import get_image_fusion_orchestrator

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pictureme/fusion", tags=["PictureMe Fusion Engine"])

# ============ Request Models ============

class ImageFusionRequest(BaseModel):
    """Request to create image fusion generation"""
    prompt: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        description="Describe your cinematic image in detail"
    )
    width: Optional[int] = Field(1024, ge=256, le=2048)
    height: Optional[int] = Field(1024, ge=256, le=2048)
    guidance_scale: Optional[float] = Field(7.5, ge=1.0, le=20.0)
    num_inference_steps: Optional[int] = Field(20, ge=10, le=100)

# ============ Response Models ============

class ImageFusionAnalysisResponse(BaseModel):
    """Response for prompt analysis"""
    selected_models: list
    reasoning: Dict[str, str]
    total_models: int
    estimated_complexity: str
    estimated_time_seconds: float

class ImageFusionCreateResponse(BaseModel):
    """Response for fusion creation"""
    fusion_id: str
    status: str
    prompt: str
    analysis: Dict[str, Any]
    message: str
    created_at: str

class ImageFusionStatusResponse(BaseModel):
    """Response for fusion status"""
    fusion_id: str
    prompt: str
    status: str
    analysis: Dict[str, Any]
    current_model_index: int
    total_models: int
    progress_percentage: float
    model_outputs: Dict[str, str]
    final_output: Optional[str]
    error_message: Optional[str]
    created_at: str
    started_at: Optional[str]
    completed_at: Optional[str]

# ============ Endpoints ============

@router.post("/analyze")
async def analyze_prompt(request: ImageFusionRequest):
    """Analyze prompt and preview which models will be used"""
    try:
        orchestrator = get_image_fusion_orchestrator()
        
        analysis = orchestrator.analyzer.analyze(
            request.prompt,
            {
                "width": request.width,
                "height": request.height
            }
        )
        
        # Estimate time (30 seconds per model)
        estimated_time = analysis["total_models"] * 30.0
        
        logger.info(f"Image prompt analyzed: {analysis['total_models']} models selected")
        
        return ImageFusionAnalysisResponse(
            selected_models=analysis["selected_models"],
            reasoning=analysis["reasoning"],
            total_models=analysis["total_models"],
            estimated_complexity=analysis["estimated_complexity"],
            estimated_time_seconds=estimated_time
        )
        
    except Exception as e:
        logger.error(f"Image prompt analysis failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/create")
async def create_fusion(request: ImageFusionRequest):
    """
    Create and start a new image fusion generation
    
    Simply provide your prompt and the AI handles everything:
    - Analyzes your prompt
    - Selects optimal models  
    - Chains them together automatically
    - Returns one seamless image
    """
    try:
        orchestrator = get_image_fusion_orchestrator()
        
        # Create fusion
        parameters = {
            "width": request.width,
            "height": request.height,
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
        
        logger.info(f"Image Fusion created and started: {fusion_id}")
        
        return ImageFusionCreateResponse(
            fusion_id=fusion["fusion_id"],
            status=fusion["status"],
            prompt=fusion["prompt"],
            analysis=fusion["analysis"],
            message=f"Image generation started with {fusion['analysis']['total_models']} AI models",
            created_at=fusion["created_at"]
        )
        
    except Exception as e:
        logger.error(f"Image fusion creation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/status/{fusion_id}")
async def get_fusion_status(fusion_id: str):
    """Get current status of an image fusion generation"""
    try:
        orchestrator = get_image_fusion_orchestrator()
        
        fusion = orchestrator.get_fusion(fusion_id)
        
        if not fusion:
            raise HTTPException(status_code=404, detail="Fusion not found")
        
        # Calculate progress
        total_models = fusion["analysis"]["total_models"]
        current_index = fusion["current_model_index"]
        progress = (current_index / total_models * 100) if total_models > 0 else 0
        
        return ImageFusionStatusResponse(
            fusion_id=fusion["fusion_id"],
            prompt=fusion["prompt"],
            status=fusion["status"],
            analysis=fusion["analysis"],
            current_model_index=current_index,
            total_models=total_models,
            progress_percentage=progress,
            model_outputs=fusion.get("model_outputs", {}),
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
    """Get example prompts for inspiration"""
    examples = [
        {
            "title": "Cinematic Portrait",
            "prompt": "Create a cinematic portrait with dramatic lighting and artistic painting style, enhanced quality and 4K resolution",
            "capabilities": ["Base Generation", "Scene Synthesis", "Painting Style", "Enhancement", "Super-Resolution"],
            "complexity": "high"
        },
        {
            "title": "3D Product Render",
            "prompt": "Generate a 3D product render with depth and volumetric lighting, high resolution details",
            "capabilities": ["Base Generation", "3D Rendering", "Super-Resolution"],
            "complexity": "medium"
        },
        {
            "title": "Artistic Landscape",
            "prompt": "Paint a detailed artistic landscape with oil painting texture and atmospheric mood",
            "capabilities": ["Base Generation", "Painting Style", "Enhancement"],
            "complexity": "medium"
        },
        {
            "title": "Photo Composite",
            "prompt": "Create and composite multiple elements into a single enhanced high-quality image",
            "capabilities": ["Base Generation", "Editing", "Enhancement"],
            "complexity": "medium"
        },
        {
            "title": "High-Res Concept Art",
            "prompt": "Generate cinematic concept art with detailed scene synthesis, enhanced quality and upscaled to 8K resolution",
            "capabilities": ["Base Generation", "Scene Synthesis", "Enhancement", "Super-Resolution"],
            "complexity": "high"
        },
        {
            "title": "Simple Generation",
            "prompt": "Create a beautiful image with good composition",
            "capabilities": ["Base Generation"],
            "complexity": "low"
        }
    ]
    
    return {
        "examples": examples,
        "total_count": len(examples)
    }

@router.get("/capabilities")
async def get_fusion_capabilities():
    """Get list of all capabilities available in PictureMe Fusion Engine"""
    capabilities = [
        {
            "capability": "Base Image Generation",
            "models": ["Nano-Banana (Qwen)"],
            "keywords": ["generate", "create", "image", "picture"],
            "description": "Creates base images from text descriptions"
        },
        {
            "capability": "Scene & Style Synthesis",
            "models": ["Dream OmniGen2"],
            "keywords": ["scene", "style", "artistic", "cinematic", "atmosphere"],
            "description": "Advanced scene composition and artistic style synthesis"
        },
        {
            "capability": "Detailed Painting",
            "models": ["OmniPaint"],
            "keywords": ["paint", "painting", "artistic", "detailed", "texture"],
            "description": "Applies detailed painting styles with artistic textures"
        },
        {
            "capability": "Image Editing & Compositing",
            "models": ["GIMP + PhotoGIMP"],
            "keywords": ["edit", "composite", "adjust", "retouch", "blend"],
            "description": "Professional editing and multi-layer compositing"
        },
        {
            "capability": "Image Enhancement",
            "models": ["Bytedance UMO+"],
            "keywords": ["enhance", "improve", "quality", "clarity", "better"],
            "description": "Enhances image quality, clarity, and overall appearance"
        },
        {
            "capability": "Super-Resolution",
            "models": ["Tencent SRPO"],
            "keywords": ["super resolution", "upscale", "4K", "8K", "high res"],
            "description": "Upscales images to higher resolutions with detail enhancement"
        },
        {
            "capability": "3D Depth Rendering",
            "models": ["Hunyuan 3D 3.0"],
            "keywords": ["3D", "depth", "dimension", "volumetric", "perspective"],
            "description": "Depth-aware 3D object rendering and spatial composition"
        }
    ]
    
    return {
        "capabilities": capabilities,
        "total_count": len(capabilities),
        "total_models": 7
    }
