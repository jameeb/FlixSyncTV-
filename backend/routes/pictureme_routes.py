from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import Optional, Literal, List
from pydantic import BaseModel, Field
import logging
import uuid
from datetime import datetime

from services.nano_banana_service import NanoBananaService
from services.qwen_image_edit_service import (
    get_qwen_edit_service,
    QwenEditRequest,
    EditMode
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pictureme", tags=["PictureMe - Image & Graphics Generation"])

# Initialize services
nano_banana_service = NanoBananaService()
qwen_edit_service = get_qwen_edit_service()

# Map model names to services
model_services = {
    "Nano-Banana": nano_banana_service,
    "Qwen-Image-Edit-2511": qwen_edit_service
}

# ============ Request Models ============

class NanoBananaRequest(BaseModel):
    prompt: str = Field(..., min_length=10, max_length=500)
    negative_prompt: str = "low quality, blurry, distorted"
    width: int = Field(1024, ge=512, le=2048)
    height: int = Field(1024, ge=512, le=2048)
    guidance_scale: float = Field(7.5, ge=1.0, le=20.0)
    num_inference_steps: int = Field(20, ge=10, le=100)
    seed: Optional[int] = None

# ============ Response Models ============

class ImageGenerationResponse(BaseModel):
    job_id: str
    status: Literal["completed", "failed"]
    message: str
    image_url: Optional[str] = None
    created_at: datetime
    generation_time_seconds: Optional[float] = None

class ModelInfo(BaseModel):
    name: str
    description: str
    parameters: str
    vram_required: str
    typical_generation_time: str
    supported_features: List[str]
    status: Literal["available", "not_installed"]

# ============ Endpoints ============

@router.get("/models")
async def get_available_models():
    """Get list of all available image generation models in PictureMe"""
    # Get service info for implemented models
    services_info = {
        "Nano-Banana": nano_banana_service.get_service_info()
    }
    qwen_caps = qwen_edit_service.get_capabilities()
    
    models = [
        ModelInfo(
            name="Qwen-Image-Edit-2511",
            description="Production-grade image editing with 20B MMDiT architecture. Appearance editing, semantic editing, precise text editing, multi-image support.",
            parameters="20B (MMDiT)",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="5-15 seconds",
            supported_features=["appearance editing", "semantic editing", "text editing", "inpainting", "outpainting", "style transfer", "multi-image input", "LoRA support"],
            status="available" if qwen_caps.get("is_available") else "not_installed"
        ),
        ModelInfo(
            name="Nano-Banana (Qwen) [Legacy]",
            description="Lightweight and fast image generation with Qwen model",
            parameters="Optimized (lightweight)",
            vram_required="8GB (FP16) / 12GB (FP32)",
            typical_generation_time="3-8 seconds for 1024x1024",
            supported_features=["text-to-image", "fast generation", "lightweight"],
            status="available" if services_info["Nano-Banana"]['model_installed'] else "not_installed"
        ),
        ModelInfo(
            name="Dream OmniGen2",
            description="Advanced multi-modal image generation",
            parameters="12B",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="10-20 seconds for 1024x1024",
            supported_features=["text-to-image", "image-to-image", "inpainting", "outpainting"],
            status="not_installed"
        ),
        ModelInfo(
            name="OmniPaint",
            description="Intelligent image editing and inpainting",
            parameters="8B",
            vram_required="12GB (FP16) / 16GB (FP32)",
            typical_generation_time="5-15 seconds",
            supported_features=["inpainting", "outpainting", "image editing", "smart fill"],
            status="not_installed"
        ),
        ModelInfo(
            name="GIMP + PhotoGIMP",
            description="Professional open-source image editor (external tool)",
            parameters="N/A",
            vram_required="N/A (CPU-based)",
            typical_generation_time="Manual editing",
            supported_features=["photo editing", "layers", "filters", "professional tools"],
            status="not_installed"
        ),
        ModelInfo(
            name="Bytedance UMO",
            description="Universal object manipulation and editing",
            parameters="10B",
            vram_required="16GB (FP16) / 24GB (FP32)",
            typical_generation_time="8-15 seconds",
            supported_features=["object manipulation", "style transfer", "image editing"],
            status="not_installed"
        ),
        ModelInfo(
            name="Tencent SRPO",
            description="Super-resolution and photo optimization",
            parameters="6B",
            vram_required="10GB (FP16) / 16GB (FP32)",
            typical_generation_time="5-12 seconds",
            supported_features=["super-resolution", "upscaling", "photo enhancement", "denoising"],
            status="not_installed"
        ),
        ModelInfo(
            name="Hunyuan 3D 3.0",
            description="3D model generation from 2D images",
            parameters="14B",
            vram_required="20GB (FP16) / 32GB (FP32)",
            typical_generation_time="30-60 seconds",
            supported_features=["2D-to-3D", "3D generation", "texture mapping", "mesh optimization"],
            status="not_installed"
        ),
    ]
    
    # Get GPU status
    gpu_msg = services_info["Nano-Banana"]['gpu_message']
    
    # Count implemented models
    implemented_count = len([m for m in models if services_info.get(m.name.split()[0], {}).get('model_installed', False)])
    
    return {
        "models": models,
        "total_count": len(models),
        "implemented_count": implemented_count,
        "gpu_status": gpu_msg,
        "gpu_available": services_info["Nano-Banana"]['gpu_available'],
        "memory_info": services_info["Nano-Banana"]['memory_info']
    }

@router.post("/nano-banana")
async def generate_nano_banana(request: NanoBananaRequest, background_tasks: BackgroundTasks):
    """Generate image using Nano-Banana (Qwen)"""
    try:
        import time
        start_time = time.time()
        
        # Check if model is installed
        service_info = nano_banana_service.get_service_info()
        if not service_info['model_installed']:
            return ImageGenerationResponse(
                job_id=str(uuid.uuid4()),
                status="failed",
                message="Nano-Banana model not yet installed. Install ROCm and download from HuggingFace: Qwen/Nano-Banana",
                image_url=None,
                created_at=datetime.utcnow(),
                generation_time_seconds=None
            )
        
        if not service_info['gpu_available']:
            logger.warning(f"GPU not available: {service_info['gpu_message']}")
        
        # Load model if not loaded
        if not nano_banana_service.is_loaded:
            success = nano_banana_service.load_model()
            if not success:
                raise RuntimeError("Failed to load Nano-Banana model")
        
        # Generate image
        output_path, metadata = nano_banana_service.generate(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            width=request.width,
            height=request.height,
            guidance_scale=request.guidance_scale,
            num_inference_steps=request.num_inference_steps,
            seed=request.seed
        )
        
        generation_time = time.time() - start_time
        
        # TODO: Generate proper URL for image download
        image_url = f"/api/pictureme/download/{output_path.split('/')[-1]}"
        
        logger.info(f"Nano-Banana image generated in {generation_time:.2f}s")
        
        return ImageGenerationResponse(
            job_id=str(uuid.uuid4()),
            status="completed",
            message="Image generated successfully",
            image_url=image_url,
            created_at=datetime.utcnow(),
            generation_time_seconds=round(generation_time, 2)
        )
        
    except Exception as e:
        logger.error(f"Nano-Banana generation failed: {str(e)}")
        return ImageGenerationResponse(
            job_id=str(uuid.uuid4()),
            status="failed",
            message=f"Image generation failed: {str(e)}",
            image_url=None,
            created_at=datetime.utcnow(),
            generation_time_seconds=None
        )

@router.get("/health")
async def health_check():
    """Check PictureMe service health with AMD GPU/ROCm status"""
    service_info = nano_banana_service.get_service_info()
    
    # Check ROCm installation
    rocm_detected = False
    try:
        import subprocess
        rocm_check = subprocess.run(['rocminfo', '--version'], 
                                   capture_output=True, text=True, timeout=2)
        if rocm_check.returncode == 0:
            rocm_detected = True
    except:
        pass
    
    return {
        "status": "ready",
        "service": "PictureMe - Cinematic Image & Graphics Generation",
        "gpu_available": service_info['gpu_available'],
        "gpu_message": service_info['gpu_message'],
        "rocm_detected": rocm_detected,
        "amd_gpu_support": "Radeon Pro W6800, MI250, MI300X, RX 7900 XTX and all ROCm-compatible AMD GPUs",
        "open_source_stack": True,
        "models_installed": service_info['model_installed'],
        "nano_banana_ready": service_info['model_installed'] and service_info['gpu_available'],
        "memory_info": service_info['memory_info'],
        "message": "PictureMe ready with open-source AMD GPU/ROCm stack." if service_info['model_installed'] and service_info['gpu_available'] else "PictureMe ready. Install AMD GPU with ROCm and models for full image generation capabilities."
    }


# ============================================================================
# Qwen-Image-Edit-2511 Endpoints
# ============================================================================

class QwenEditImageRequest(BaseModel):
    """Request for Qwen-Image-Edit-2511"""
    image_urls: List[str] = Field(default_factory=list, max_length=3)
    prompt: str = Field(..., min_length=5, max_length=1000)
    negative_prompt: str = "low quality, blurry, distorted, artifacts"
    edit_mode: str = "appearance"  # appearance, semantic, text, inpaint, outpaint, style_transfer
    size: int = Field(default=1024, ge=256, le=1536)
    guidance_scale: float = Field(default=4.5, ge=1.0, le=15.0)
    num_inference_steps: int = Field(default=28, ge=10, le=50)
    seed: Optional[int] = None


@router.get("/qwen-edit/capabilities")
async def get_qwen_edit_capabilities():
    """
    Get Qwen-Image-Edit-2511 capabilities and features.
    
    Qwen-Image-Edit-2511 is a production-grade image editing model:
    - Appearance editing: Add, remove, modify elements
    - Semantic editing: Style, pose, scene transformations
    - Text editing: Add, delete, replace on-image text
    - Multi-image: Up to 3 input images
    - LoRA support for custom styles
    """
    return qwen_edit_service.get_capabilities()


@router.get("/qwen-edit/presets")
async def get_qwen_edit_presets():
    """
    Get preset configurations for common editing tasks.
    
    Presets: portrait_retouch, background_change, style_artistic,
    text_overlay, product_enhance, scene_transform
    """
    return {"presets": qwen_edit_service.get_presets()}


@router.post("/qwen-edit")
async def qwen_edit_image(request: QwenEditImageRequest):
    """
    Edit image using Qwen-Image-Edit-2511.
    
    Supports multiple edit modes:
    - appearance: Add/remove/modify elements
    - semantic: Style/pose/scene transformations
    - text: On-image text editing
    - inpaint: Fill masked regions
    - outpaint: Extend image boundaries
    - style_transfer: Apply artistic styles
    
    Example request:
    {
        "image_urls": ["https://example.com/image.jpg"],
        "prompt": "Add a red hat to the person",
        "edit_mode": "appearance",
        "size": 1024
    }
    """
    try:
        edit_mode = EditMode(request.edit_mode)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid edit_mode. Must be one of: {[m.value for m in EditMode]}"
        )
    
    edit_request = QwenEditRequest(
        image_urls=request.image_urls,
        prompt=request.prompt,
        negative_prompt=request.negative_prompt,
        edit_mode=edit_mode,
        size=request.size,
        guidance_scale=request.guidance_scale,
        num_inference_steps=request.num_inference_steps,
        seed=request.seed
    )
    
    result = await qwen_edit_service.edit_image(edit_request)
    
    return {
        "success": result.status == "completed",
        "request_id": result.request_id,
        "status": result.status,
        "output_url": result.output_url,
        "metadata": {
            "edit_mode": result.edit_mode,
            "prompt_used": result.prompt_used,
            "seed_used": result.seed_used,
            "size": f"{result.width}x{result.height}",
            "generation_time_seconds": result.generation_time_seconds
        }
    }


@router.post("/qwen-edit/appearance")
async def qwen_appearance_edit(image_url: str, prompt: str, size: int = 1024):
    """
    Quick appearance editing - add, remove, or modify elements.
    
    Example: Add a hat, remove background clutter, change clothing color
    """
    result = await qwen_edit_service.appearance_edit(image_url, prompt, size)
    return {
        "success": result.status == "completed",
        "request_id": result.request_id,
        "output_url": result.output_url
    }


@router.post("/qwen-edit/semantic")
async def qwen_semantic_edit(image_url: str, prompt: str, size: int = 1024):
    """
    Quick semantic editing - style, pose, scene transformations.
    
    Example: Change to sunset lighting, make it look like anime style
    """
    result = await qwen_edit_service.semantic_edit(image_url, prompt, size)
    return {
        "success": result.status == "completed",
        "request_id": result.request_id,
        "output_url": result.output_url
    }


@router.post("/qwen-edit/text")
async def qwen_text_edit(image_url: str, text_instruction: str, size: int = 1024):
    """
    Quick text editing - add, delete, replace on-image text.
    
    Example: Replace 'SALE' with 'NEW', add company logo text
    """
    result = await qwen_edit_service.text_edit(image_url, text_instruction, size)
    return {
        "success": result.status == "completed",
        "request_id": result.request_id,
        "output_url": result.output_url
    }


@router.post("/qwen-edit/style-transfer")
async def qwen_style_transfer(
    content_image_url: str,
    style_reference_url: str,
    prompt: str,
    size: int = 1024
):
    """
    Apply artistic style from a reference image.
    
    Takes content image + style reference and blends them.
    """
    result = await qwen_edit_service.style_transfer(
        content_image_url, style_reference_url, prompt, size
    )
    return {
        "success": result.status == "completed",
        "request_id": result.request_id,
        "output_url": result.output_url
    }


@router.get("/qwen-edit/status/{request_id}")
async def get_qwen_edit_status(request_id: str):
    """Get status of a Qwen-Image-Edit job"""
    result = qwen_edit_service.get_job_status(request_id)
    
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "request_id": result.request_id,
        "status": result.status,
        "output_url": result.output_url,
        "edit_mode": result.edit_mode
    }

