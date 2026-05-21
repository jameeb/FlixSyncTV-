"""
MiniMax Agent M2 - Uncensored AI Orchestration Agent
Coordinates all AI tools, manages GPU jobs, auto-updates models
"""

import torch
import logging
import asyncio
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass
from enum import Enum
import json
from pathlib import Path

logger = logging.getLogger(__name__)

class TaskType(Enum):
    VIDEO_GENERATION = "video_generation"
    CHARACTER_ANIMATION = "character_animation"
    IMAGE_GENERATION = "image_generation"
    IMAGE_EDITING = "image_editing"
    AUDIO_GENERATION = "audio_generation"
    VIDEO_3D = "3d_generation"
    INFINITE_VIDEO = "infinite_video"
    MULTI_SHOT = "multi_shot"

@dataclass
class ModelCapability:
    """Defines what a model can do"""
    name: str
    task_types: List[TaskType]
    vram_required_gb: int
    avg_latency_s: float
    quality_score: float  # 0-10
    priority: int  # Lower is higher priority

class AgentM2:
    """
    MiniMax Agent M2 - Uncensored AI orchestration system
    
    Features:
    - Uncensored prompt handling (no filtering)
    - Intelligent tool selection
    - GPU job scheduling
    - Model auto-updating
    - Pipeline optimization
    - Stremio integration
    """
    
    def __init__(
        self,
        models_dir: str,
        gpu_devices: List[str],
        uncensored: bool = True,
        auto_update: bool = True
    ):
        self.models_dir = Path(models_dir)
        self.gpu_devices = gpu_devices
        self.uncensored = uncensored
        self.auto_update = auto_update
        
        # Track loaded models
        self.loaded_models = {}
        self.model_capabilities = self._define_capabilities()
        
        # GPU scheduler
        self.gpu_allocations = {device: None for device in gpu_devices}
        self.job_queue = asyncio.Queue()
        
        logger.info(f"Agent M2 initialized ({'UNCENSORED' if uncensored else 'FILTERED'} mode)")
        
    def _define_capabilities(self) -> Dict[str, ModelCapability]:
        """Define capabilities of each model"""
        return {
            "ltx-2": ModelCapability(
                name="LTX-2",
                task_types=[TaskType.VIDEO_GENERATION],
                vram_required_gb=24,
                avg_latency_s=12.0,
                quality_score=9.5,
                priority=1
            ),
            "ltx-studio": ModelCapability(
                name="LTX Studio",
                task_types=[TaskType.VIDEO_GENERATION],
                vram_required_gb=20,
                avg_latency_s=10.0,
                quality_score=9.0,
                priority=2
            ),
            "holocine": ModelCapability(
                name="HoloCine",
                task_types=[TaskType.MULTI_SHOT, TaskType.VIDEO_GENERATION],
                vram_required_gb=16,
                avg_latency_s=20.0,
                quality_score=9.0,
                priority=1
            ),
            "unianimate": ModelCapability(
                name="UniAnimate-DiT",
                task_types=[TaskType.CHARACTER_ANIMATION],
                vram_required_gb=14,
                avg_latency_s=7.0,
                quality_score=8.5,
                priority=1
            ),
            "skyreel-v2": ModelCapability(
                name="SkyReel v2",
                task_types=[TaskType.INFINITE_VIDEO],
                vram_required_gb=18,
                avg_latency_s=15.0,
                quality_score=8.8,
                priority=1
            ),
            "longlive": ModelCapability(
                name="LongLive",
                task_types=[TaskType.INFINITE_VIDEO],
                vram_required_gb=10,
                avg_latency_s=5.0,
                quality_score=8.0,
                priority=2
            ),
            "omnigen2": ModelCapability(
                name="Dream OmniGen2",
                task_types=[TaskType.IMAGE_GENERATION, TaskType.IMAGE_EDITING],
                vram_required_gb=14,
                avg_latency_s=3.0,
                quality_score=9.0,
                priority=1
            ),
            "wan-2.2": ModelCapability(
                name="WAN 2.2",
                task_types=[TaskType.VIDEO_GENERATION],
                vram_required_gb=12,
                avg_latency_s=4.0,
                quality_score=8.5,
                priority=3
            ),
            "framepack": ModelCapability(
                name="FramePack",
                task_types=[TaskType.VIDEO_GENERATION],
                vram_required_gb=16,
                avg_latency_s=8.0,
                quality_score=8.0,
                priority=4
            ),
            "hunyuan3d": ModelCapability(
                name="Hunyuan 3D",
                task_types=[TaskType.VIDEO_3D],
                vram_required_gb=16,
                avg_latency_s=30.0,
                quality_score=8.5,
                priority=1
            ),
        }
    
    async def execute(
        self,
        prompt: str,
        task_type: Optional[TaskType] = None,
        style: str = "realistic",
        duration: float = 5.0,
        resolution: str = "1024x576",
        quality: str = "high",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Execute AI task with automatic tool selection
        
        Args:
            prompt: User prompt (UNCENSORED - no filtering)
            task_type: Optional task type hint
            style: Visual style (anime/realistic/cinematic)
            duration: Video duration in seconds
            resolution: Output resolution
            quality: Quality preset (draft/high/ultra)
            **kwargs: Additional model-specific parameters
            
        Returns:
            Result dictionary with outputs and metadata
        """
        logger.info(f"Agent M2 executing: {prompt[:100]}...")
        
        # Analyze prompt to determine task type if not provided
        if task_type is None:
            task_type = self._analyze_prompt(prompt)
            
        # Select optimal models for task
        selected_models = self._select_models(task_type, quality)
        
        # Check GPU availability
        available_gpu = await self._allocate_gpu(selected_models[0])
        if not available_gpu:
            logger.warning("No GPU available, queueing job")
            await self.job_queue.put((prompt, task_type, style, duration, resolution, quality, kwargs))
            return {"status": "queued", "message": "Job queued, GPU busy"}
            
        # Execute pipeline
        try:
            result = await self._execute_pipeline(
                prompt=prompt,
                models=selected_models,
                task_type=task_type,
                style=style,
                duration=duration,
                resolution=resolution,
                gpu=available_gpu,
                **kwargs
            )
            return result
        finally:
            # Release GPU
            self._release_gpu(available_gpu)
    
    def _analyze_prompt(self, prompt: str) -> TaskType:
        """Analyze prompt to determine task type"""
        prompt_lower = prompt.lower()
        
        # Check for keywords
        if any(word in prompt_lower for word in ["character", "person", "human", "animate"]):
            if "move" in prompt_lower or "walk" in prompt_lower or "dance" in prompt_lower:
                return TaskType.CHARACTER_ANIMATION
                
        if any(word in prompt_lower for word in ["infinite", "endless", "long", "extended"]):
            return TaskType.INFINITE_VIDEO
            
        if any(word in prompt_lower for word in ["scene", "shots", "sequence", "multi"]):
            return TaskType.MULTI_SHOT
            
        if any(word in prompt_lower for word in ["image", "picture", "photo", "illustration"]):
            if "edit" in prompt_lower or "change" in prompt_lower:
                return TaskType.IMAGE_EDITING
            return TaskType.IMAGE_GENERATION
            
        if any(word in prompt_lower for word in ["3d", "model", "object"]):
            return TaskType.VIDEO_3D
            
        # Default to video generation
        return TaskType.VIDEO_GENERATION
    
    def _select_models(self, task_type: TaskType, quality: str) -> List[str]:
        """Select optimal models for task"""
        # Find models that can handle this task
        capable_models = [
            (model_id, cap) 
            for model_id, cap in self.model_capabilities.items()
            if task_type in cap.task_types
        ]
        
        # Sort by priority and quality
        capable_models.sort(key=lambda x: (x[1].priority, -x[1].quality_score))
        
        # Select top model(s)
        if quality == "ultra" and len(capable_models) > 1:
            # Use multiple models for ultra quality
            return [m[0] for m in capable_models[:2]]
        else:
            return [capable_models[0][0]] if capable_models else ["ltx-studio"]
    
    async def _allocate_gpu(self, model_id: str) -> Optional[str]:
        """Allocate GPU for model"""
        capability = self.model_capabilities[model_id]
        
        # Find free GPU with enough VRAM
        for device in self.gpu_devices:
            if self.gpu_allocations[device] is None:
                # Check available VRAM
                if torch.cuda.is_available():
                    device_idx = int(device.split(":")[1])
                    free_memory = torch.cuda.mem_get_info(device_idx)[0] / 1024**3
                    
                    if free_memory >= capability.vram_required_gb:
                        self.gpu_allocations[device] = model_id
                        return device
                else:
                    # Development mode - allow CPU
                    self.gpu_allocations[device] = model_id
                    return device
                    
        return None
    
    def _release_gpu(self, device: str):
        """Release GPU allocation"""
        if device in self.gpu_allocations:
            self.gpu_allocations[device] = None
            logger.info(f"Released GPU {device}")
    
    async def _execute_pipeline(
        self,
        prompt: str,
        models: List[str],
        task_type: TaskType,
        style: str,
        duration: float,
        resolution: str,
        gpu: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Execute model pipeline"""
        logger.info(f"Executing pipeline with models: {models}")
        
        # TODO: Load and execute actual models
        # For now, return mock result
        
        return {
            "status": "completed",
            "prompt": prompt,
            "task_type": task_type.value,
            "models_used": models,
            "output_url": f"https://storage.example.com/output_{hash(prompt)}.mp4",
            "metadata": {
                "style": style,
                "duration": duration,
                "resolution": resolution,
                "gpu_used": gpu,
                "uncensored": self.uncensored
            }
        }
    
    async def auto_update_models(self):
        """Auto-update models from GitHub/HuggingFace"""
        if not self.auto_update:
            return
            
        logger.info("Checking for model updates...")
        
        # TODO: Check each model repository for updates
        # Pull new versions if available
        # Run smoke tests before deploying
        
        logger.info("Model update check complete")
    
    def get_status(self) -> Dict[str, Any]:
        """Get agent status"""
        return {
            "mode": "UNCENSORED" if self.uncensored else "FILTERED",
            "loaded_models": list(self.loaded_models.keys()),
            "gpu_allocations": self.gpu_allocations,
            "queue_size": self.job_queue.qsize(),
            "auto_update": self.auto_update
        }

# Singleton instance
_agent_instance: Optional[AgentM2] = None

def get_agent() -> AgentM2:
    """Get or create Agent M2 singleton"""
    global _agent_instance
    if _agent_instance is None:
        _agent_instance = AgentM2(
            models_dir="/mnt/encrypted_data/models",
            gpu_devices=["cuda:0", "cuda:1", "cuda:2", "cuda:3"],
            uncensored=True,
            auto_update=True
        )
    return _agent_instance
