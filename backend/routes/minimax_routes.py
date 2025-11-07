from fastapi import APIRouter, HTTPException, BackgroundTasks
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/minimax", tags=["MiniMax Agent M2"])

class TextGenerationRequest(BaseModel):
    prompt: str
    max_length: int = 1024
    temperature: float = 0.7
    top_p: float = 0.9

class ScriptRequest(BaseModel):
    concept: str
    genre: str = "drama"
    length: str = "short"

class StoryRequest(BaseModel):
    prompt: str
    style: str = "cinematic"
    length: int = 1000

class DialogueRequest(BaseModel):
    scene_description: str
    characters: List[str]
    tone: str = "natural"

class ImageGenerationRequest(BaseModel):
    prompt: str
    negative_prompt: str = ""
    width: int = 512
    height: int = 512
    steps: int = 20
    guidance_scale: float = 7.5

class CharacterDesignRequest(BaseModel):
    description: str
    style: str = "anime"

class VideoGenerationRequest(BaseModel):
    prompt: str
    duration: int = 3
    fps: int = 8

class ToolOrchestrationRequest(BaseModel):
    task: str
    tools: List[str]
    params: Dict[str, Any]

@router.get("/status")
async def get_agent_status():
    """Get MiniMax Agent status and system info"""
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        return agent.get_system_info()
    except Exception as e:
        logger.error(f"Failed to get agent status: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/tools")
async def get_available_tools():
    """Get list of available AI tools"""
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        return {
            "tools": agent.get_available_tools(),
            "status": "ready"
        }
    except Exception as e:
        logger.error(f"Failed to get tools: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/generate")
async def generate_text(request: TextGenerationRequest):
    """
    Generate text using local LLM (uncensored)
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.generate_text(
            prompt=request.prompt,
            max_length=request.max_length,
            temperature=request.temperature,
            top_p=request.top_p
        )
        
        return result
    except Exception as e:
        logger.error(f"Text generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/script")
async def write_script(request: ScriptRequest):
    """
    Generate a script based on concept
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.write_script(
            concept=request.concept,
            genre=request.genre,
            length=request.length
        )
        
        return result
    except Exception as e:
        logger.error(f"Script generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/story")
async def generate_story(request: StoryRequest):
    """
    Generate a story
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.generate_story(
            prompt=request.prompt,
            style=request.style,
            length=request.length
        )
        
        return result
    except Exception as e:
        logger.error(f"Story generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/dialogue")
async def generate_dialogue(request: DialogueRequest):
    """
    Generate dialogue for a scene
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.generate_dialogue(
            scene_description=request.scene_description,
            characters=request.characters,
            tone=request.tone
        )
        
        return result
    except Exception as e:
        logger.error(f"Dialogue generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/orchestrate")
async def orchestrate_tools(request: ToolOrchestrationRequest):
    """
    Orchestrate multiple AI tools for complex tasks
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.orchestrate_tools(
            task=request.task,
            tools=request.tools,
            params=request.params
        )
        
        return result
    except Exception as e:
        logger.error(f"Tool orchestration failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/check-updates")
async def check_for_updates():
    """Check for model updates from HuggingFace"""
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.check_for_updates()
        return result
    except Exception as e:
        logger.error(f"Update check failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/image")
async def generate_image(request: ImageGenerationRequest):
    """
    Generate image using Stable Diffusion (local GPU)
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.generate_image(
            prompt=request.prompt,
            negative_prompt=request.negative_prompt,
            width=request.width,
            height=request.height,
            steps=request.steps,
            guidance_scale=request.guidance_scale
        )
        
        return result
    except Exception as e:
        logger.error(f"Image generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/character")
async def design_character(request: CharacterDesignRequest):
    """
    Generate character design
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.design_character(
            description=request.description,
            style=request.style
        )
        
        return result
    except Exception as e:
        logger.error(f"Character design failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/video")
async def generate_video(request: VideoGenerationRequest):
    """
    Generate video (requires 12GB+ VRAM)
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        result = await agent.generate_video(
            prompt=request.prompt,
            duration=request.duration,
            fps=request.fps
        )
        
        return result
    except Exception as e:
        logger.error(f"Video generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/update-model")
async def update_model(background_tasks: BackgroundTasks, model_name: str):
    """
    Download model update from HuggingFace
    Runs in background
    """
    try:
        from services.minimax_agent_v2 import get_minimax_agent
        agent = await get_minimax_agent()
        
        # Run download in background
        background_tasks.add_task(agent.download_model_update, model_name)
        
        return {
            "message": "Model update started in background",
            "model": model_name
        }
    except Exception as e:
        logger.error(f"Model update failed: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
