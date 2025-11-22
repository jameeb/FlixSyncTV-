"""
CreatorOne Fusion Engine
AI-driven intelligent video generation that automatically selects and combines models
"""

import asyncio
import logging
import uuid
from typing import List, Dict, Any, Optional, Set
from datetime import datetime
from pathlib import Path

from services.video_gen_queue import get_video_gen_queue, JobStatus
from services.video_gen_base import VideoGenException

logger = logging.getLogger(__name__)

class PromptAnalyzer:
    """
    Analyzes user prompts to determine which models are needed
    Uses keyword and intent detection to intelligently select models
    """
    
    # Model capability keywords
    MODEL_KEYWORDS = {
        "LTX Studio": [
            "cinematic", "scene", "landscape", "environment", "background",
            "create", "generate", "base video", "foundation", "starting"
        ],
        "WAN 2.2": [
            "enhance", "improve", "dramatic", "lighting", "atmosphere",
            "quality", "refine", "polish", "beautify"
        ],
        "UniAnimate-DiT": [
            "character", "person", "human", "figure", "body",
            "animation", "movement", "pose", "gesture", "action"
        ],
        "HoloCine": [
            "multi-shot", "shots", "narrative", "story", "sequence",
            "scenes", "montage", "chapters", "acts"
        ],
        "SkyReels": [
            "face", "facial", "expression", "emotion", "smile",
            "frown", "eyes", "mouth", "head motion"
        ],
        "OVI Video": [
            "audio", "sound", "music", "voice", "speech",
            "soundtrack", "score", "dialogue", "talking", "singing"
        ],
        "Stable Video Infinite": [
            "infinite", "long", "extended", "continuous", "endless",
            "loop", "seamless", "perpetual", "ongoing"
        ],
        "MoCha": [
            "replace", "transfer", "swap", "change character",
            "different person", "substitute", "retarget"
        ],
        "FramePack": [
            "from image", "image to video", "photo to video",
            "still to motion", "animate image"
        ],
        "Lynx": [
            "consistent", "same person", "identity", "personalized",
            "specific character", "maintain appearance", "preserve identity"
        ],
        "Lucy Edit": [
            "edit", "modify", "change", "adjust", "clothes",
            "clothing", "outfit", "costume", "attire", "style"
        ]
    }
    
    # Model dependencies (if model A is selected, consider model B)
    MODEL_DEPENDENCIES = {
        "UniAnimate-DiT": ["LTX Studio"],  # Character animation needs base video
        "SkyReels": ["UniAnimate-DiT"],    # Facial expressions need character
        "Lucy Edit": ["LTX Studio"],        # Editing needs base video
        "MoCha": ["LTX Studio"],            # Character transfer needs source
        "Lynx": ["LTX Studio"]              # Identity preservation needs base
    }
    
    # Default model selection for common scenarios
    DEFAULT_MODELS = ["LTX Studio", "WAN 2.2"]  # Always good to have base + enhancement
    
    def analyze(self, prompt: str, user_preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Analyze prompt and return recommended models
        
        Args:
            prompt: User's text prompt
            user_preferences: Optional user preferences (resolution, length, etc.)
        
        Returns:
            Dictionary with selected models and reasoning
        """
        prompt_lower = prompt.lower()
        selected_models: Set[str] = set()
        reasoning: Dict[str, str] = {}
        
        # Score each model based on keyword matches
        model_scores = {}
        for model_name, keywords in self.MODEL_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in prompt_lower)
            if score > 0:
                model_scores[model_name] = score
                logger.info(f"Model {model_name} scored {score} points")
        
        # Select models above threshold
        threshold = 1
        for model_name, score in model_scores.items():
            if score >= threshold:
                selected_models.add(model_name)
                reasoning[model_name] = f"Detected {score} relevant keywords in prompt"
        
        # Check for specific requirements
        
        # Audio requirement
        if any(word in prompt_lower for word in ["audio", "sound", "music", "voice", "speech"]):
            selected_models.add("OVI Video")
            reasoning["OVI Video"] = "Audio/sound generation required"
        
        # Infinite/long video requirement
        if any(word in prompt_lower for word in ["infinite", "long", "extended", "loop"]):
            selected_models.add("Stable Video Infinite")
            reasoning["Stable Video Infinite"] = "Long/infinite video requested"
        
        # Character/human requirement
        if any(word in prompt_lower for word in ["character", "person", "human", "hero", "protagonist"]):
            selected_models.add("UniAnimate-DiT")
            reasoning["UniAnimate-DiT"] = "Character/human animation needed"
        
        # Multi-shot narrative requirement
        if any(word in prompt_lower for word in ["story", "narrative", "sequence", "journey"]):
            selected_models.add("HoloCine")
            reasoning["HoloCine"] = "Multi-shot narrative detected"
        
        # Add dependencies
        models_to_add = set()
        for model in selected_models:
            if model in self.MODEL_DEPENDENCIES:
                for dependency in self.MODEL_DEPENDENCIES[model]:
                    if dependency not in selected_models:
                        models_to_add.add(dependency)
                        reasoning[dependency] = f"Required as dependency for {model}"
        
        selected_models.update(models_to_add)
        
        # Always include defaults if nothing selected
        if not selected_models:
            selected_models.update(self.DEFAULT_MODELS)
            reasoning["LTX Studio"] = "Default base video generation"
            reasoning["WAN 2.2"] = "Default enhancement"
        
        # Determine execution order
        execution_order = self._determine_execution_order(list(selected_models))
        
        return {
            "selected_models": execution_order,
            "reasoning": reasoning,
            "total_models": len(execution_order),
            "estimated_complexity": "high" if len(execution_order) > 5 else "medium" if len(execution_order) > 2 else "low"
        }
    
    def _determine_execution_order(self, models: List[str]) -> List[str]:
        """
        Determine optimal execution order for selected models
        
        Priority:
        1. Base generation (LTX Studio, FramePack)
        2. Character animation (UniAnimate-DiT, MoCha, Lynx)
        3. Effects and enhancements (WAN 2.2, SkyReels, Lucy Edit)
        4. Audio (OVI Video)
        5. Extensions (Stable Video Infinite, HoloCine)
        """
        order_priority = {
            "LTX Studio": 1,
            "FramePack": 1,
            "UniAnimate-DiT": 2,
            "MoCha": 2,
            "Lynx": 2,
            "WAN 2.2": 3,
            "SkyReels": 3,
            "Lucy Edit": 3,
            "OVI Video": 4,
            "Stable Video Infinite": 5,
            "HoloCine": 5
        }
        
        return sorted(models, key=lambda m: order_priority.get(m, 999))


class FusionOrchestrator:
    """
    Orchestrates fusion of multiple video generation models
    Creates seamless videos by intelligently combining model outputs
    """
    
    def __init__(self):
        self.analyzer = PromptAnalyzer()
        self.queue = get_video_gen_queue()
        self.active_fusions: Dict[str, Dict[str, Any]] = {}
        self.storage_path = Path("/mnt/encrypted_data/fusion")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        logger.info("Fusion Orchestrator initialized")
    
    async def create_fusion(
        self,
        prompt: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Create a new fusion generation
        
        Args:
            prompt: User's creative prompt
            parameters: Optional parameters (resolution, fps, etc.)
        
        Returns:
            Fusion ID
        """
        fusion_id = str(uuid.uuid4())
        
        # Analyze prompt to select models
        analysis = self.analyzer.analyze(prompt, parameters)
        
        # Prepare default parameters
        if parameters is None:
            parameters = {}
        
        default_params = {
            "resolution": "720p",
            "fps": 24,
            "guidance_scale": 7.5,
            "num_inference_steps": 50
        }
        default_params.update(parameters)
        
        # Create fusion state
        fusion_state = {
            "fusion_id": fusion_id,
            "prompt": prompt,
            "parameters": default_params,
            "analysis": analysis,
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
            "started_at": None,
            "completed_at": None,
            "current_model_index": 0,
            "model_outputs": {},
            "final_output": None,
            "error_message": None
        }
        
        self.active_fusions[fusion_id] = fusion_state
        self._save_fusion(fusion_state)
        
        logger.info(f"Fusion created: {fusion_id} with {analysis['total_models']} models")
        return fusion_id
    
    async def start_fusion(self, fusion_id: str) -> bool:
        """
        Start fusion execution
        
        Args:
            fusion_id: Fusion ID
        
        Returns:
            True if started successfully
        """
        fusion = self.active_fusions.get(fusion_id)
        if not fusion:
            raise ValueError(f"Fusion not found: {fusion_id}")
        
        fusion["status"] = "processing"
        fusion["started_at"] = datetime.utcnow().isoformat()
        self._save_fusion(fusion)
        
        # Start first model
        await self._execute_next_model(fusion)
        
        logger.info(f"Fusion started: {fusion_id}")
        return True
    
    async def _execute_next_model(self, fusion: Dict[str, Any]) -> bool:
        """
        Execute the next model in the fusion sequence
        
        Args:
            fusion: Fusion state dictionary
        
        Returns:
            True if model was started successfully
        """
        models = fusion["analysis"]["selected_models"]
        current_index = fusion["current_model_index"]
        
        if current_index >= len(models):
            # All models complete
            await self._complete_fusion(fusion)
            return False
        
        model_name = models[current_index]
        
        try:
            # Prepare parameters for this model
            params = fusion["parameters"].copy()
            params["prompt"] = fusion["prompt"]
            
            # If not first model, use previous output as input
            if current_index > 0:
                previous_model = models[current_index - 1]
                previous_output = fusion["model_outputs"].get(previous_model)
                if previous_output:
                    params = self._chain_parameters(model_name, params, previous_output)
            
            # Create job for this model
            job_id = await self.queue.create_job(model_name, params)
            
            # Store job ID
            if "model_jobs" not in fusion:
                fusion["model_jobs"] = {}
            fusion["model_jobs"][model_name] = job_id
            
            self._save_fusion(fusion)
            
            logger.info(f"Fusion {fusion['fusion_id']} - Model {current_index + 1}/{len(models)}: "
                       f"{model_name} started (job: {job_id})")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to execute model {model_name}: {str(e)}")
            fusion["status"] = "failed"
            fusion["error_message"] = f"Model {model_name} failed: {str(e)}"
            self._save_fusion(fusion)
            return False
    
    def _chain_parameters(
        self,
        model_name: str,
        params: Dict[str, Any],
        previous_output: str
    ) -> Dict[str, Any]:
        """Update parameters to use previous model's output"""
        # Similar to pipeline orchestrator
        input_param_map = {
            "LTX Studio": "image_url",
            "WAN 2.2": "image_url",
            "FramePack": "input_image_url",
            "Lucy Edit": "source_video_url",
            "MoCha": "source_video_url",
            "SkyReels": "reference_image_url",
            "UniAnimate-DiT": "reference_image_url",
            "Lynx": "reference_image_url",
            "OVI Video": "reference_image_url",
            "HoloCine": None,
            "Stable Video Infinite": "initial_image_url"
        }
        
        input_param = input_param_map.get(model_name)
        if input_param:
            params[input_param] = f"file://{previous_output}"
        
        return params
    
    async def check_fusion_progress(self, fusion_id: str) -> Dict[str, Any]:
        """
        Check fusion progress and update status
        
        Args:
            fusion_id: Fusion ID
        
        Returns:
            Fusion status dictionary
        """
        fusion = self.active_fusions.get(fusion_id)
        if not fusion:
            raise ValueError(f"Fusion not found: {fusion_id}")
        
        if fusion["status"] != "processing":
            return fusion
        
        models = fusion["analysis"]["selected_models"]
        current_index = fusion["current_model_index"]
        
        if current_index >= len(models):
            return fusion
        
        current_model = models[current_index]
        job_id = fusion.get("model_jobs", {}).get(current_model)
        
        if job_id:
            job = self.queue.get_job(job_id)
            
            if job:
                if job.status.value == "completed":
                    # Model completed
                    fusion["model_outputs"][current_model] = job.output_path
                    fusion["current_model_index"] += 1
                    
                    # Start next model
                    await self._execute_next_model(fusion)
                    self._save_fusion(fusion)
                
                elif job.status.value == "failed":
                    # Model failed
                    fusion["status"] = "failed"
                    fusion["error_message"] = f"Model {current_model} failed: {job.error_message}"
                    self._save_fusion(fusion)
        
        return fusion
    
    async def _complete_fusion(self, fusion: Dict[str, Any]):
        """Complete fusion and set final output"""
        fusion["status"] = "completed"
        fusion["completed_at"] = datetime.utcnow().isoformat()
        
        # Final output is last model's output
        models = fusion["analysis"]["selected_models"]
        if models:
            last_model = models[-1]
            fusion["final_output"] = fusion["model_outputs"].get(last_model)
        
        self._save_fusion(fusion)
        logger.info(f"Fusion completed: {fusion['fusion_id']}")
    
    def get_fusion(self, fusion_id: str) -> Optional[Dict[str, Any]]:
        """Get fusion by ID"""
        return self.active_fusions.get(fusion_id)
    
    def _save_fusion(self, fusion: Dict[str, Any]):
        """Save fusion state to disk"""
        import json
        fusion_file = self.storage_path / f"{fusion['fusion_id']}.json"
        with open(fusion_file, 'w') as f:
            json.dump(fusion, f, indent=2)


# Global instance
_fusion_orchestrator = None

def get_fusion_orchestrator() -> FusionOrchestrator:
    """Get or create global fusion orchestrator"""
    global _fusion_orchestrator
    if _fusion_orchestrator is None:
        _fusion_orchestrator = FusionOrchestrator()
    return _fusion_orchestrator
