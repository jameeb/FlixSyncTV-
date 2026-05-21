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
    Analyzes user prompts to determine which v4.0 layers/engines run.
    
    Output is the CreatorOne v4.0 Internal Routing Architecture pipeline —
    not legacy raw model brand names. The frontend renders the returned
    `selected_models` list directly as the user-visible pipeline.
    """

    # CreatorOne v4.0 full pipeline (in execution order)
    # Engine display names match the v4.0 spec exactly.
    V4_FULL_PIPELINE = [
        # I. Script Intelligence
        "Script Intelligence",
        "NUMINA",
        # II. Temporal Foundation (anchors)
        "FramePack",
        # III. Human & Identity (if humans)
        "MagaHuman",
        "Lynx (Anchor)",
        # II. Temporal Foundation continued
        "FFGO",
        "Multishot",
        "RealisMotion",
        # V. Physical World
        "Blender",
        "GPTBlender",
        "Physical Realism",
        # VI. Motion & Performance
        "Open-Sora",
        "UniAnimate",
        "Mocha",
        # VII. Facial Intelligence (if dialogue/faces)
        "OVI",
        "EmotionSync",
        "OmniVoice",
        "SyncMaster",
        "Lynx (Final)",
        # Acceleration
        "FastVideo",
        # VIII. Audio
        "HeartLib",
        # IX. Continuity
        "SkyReel",
        "LongLive",
        # X. Output
        "Encoder",
    ]

    def analyze(self, prompt: str, user_preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Analyze prompt and return the v4.0 layered pipeline.
        """
        prompt_lower = (prompt or "").lower()

        # Detect features (drive which layers are active)
        has_humans = any(w in prompt_lower for w in [
            "character", "person", "human", "hero", "protagonist", "actor",
            "man", "woman", "people", "face", "portrait"
        ])
        has_dialogue = any(w in prompt_lower for w in [
            "speak", "speaking", "talking", "dialogue", "say", "voice",
            "speech", "audio", "singing", "narration"
        ])
        needs_3d = any(w in prompt_lower for w in [
            "3d", "world", "environment", "landscape", "scene", "physics",
            "explosion", "fluid", "fire", "smoke", "destruction"
        ])
        vr_output = any(w in prompt_lower for w in ["vr", "immersive", "openxr", "360"])

        # Build the ordered pipeline based on which layers should run
        pipeline: List[str] = []

        # Layer I — always
        pipeline.extend(["Script Intelligence", "NUMINA"])
        # Layer II — temporal foundation (always start anchor)
        pipeline.append("FramePack")
        # Layer III — humans (conditional)
        if has_humans:
            pipeline.extend(["MagaHuman", "Lynx (Anchor)"])
        # Layer II continued
        pipeline.extend(["FFGO", "Multishot", "RealisMotion"])
        # Layer V — physical world (default on for scenes/3D)
        if needs_3d or has_humans:
            pipeline.extend(["Blender", "GPTBlender", "Physical Realism"])
        # Layer VI — motion & performance
        pipeline.append("Open-Sora")
        if has_humans:
            pipeline.extend(["UniAnimate", "Mocha"])
        # Layer VII — facial intelligence (if dialogue or human faces)
        if has_dialogue or has_humans:
            pipeline.extend([
                "OVI", "EmotionSync", "OmniVoice", "SyncMaster", "Lynx (Final)"
            ])
        # Acceleration
        pipeline.append("FastVideo")
        # Layer VIII — audio
        pipeline.append("HeartLib")
        # Layer IX — continuity
        pipeline.extend(["SkyReel", "LongLive"])
        # Layer X — output
        pipeline.append("OpenXR" if vr_output else "Encoder")

        # Build per-stage reasoning
        reasoning: Dict[str, str] = {
            "Script Intelligence": "Understand intent, decompose the prompt",
            "NUMINA": "Reason through prompt, generate scene graph",
            "FramePack": "Define start & end frames (Temporal Foundation)",
            "FFGO": "Lock first-frame composition (pose, lighting, framing)",
            "Multishot": "Plan shot sequence (Cinematic Planning)",
            "RealisMotion": "Control keyframes, pacing & transitions",
            "Open-Sora": "Execute motion (Motion Engine)",
            "FastVideo": "Accelerate processing",
            "HeartLib": "Compose music, score & emotional audio",
            "SkyReel": "Preserve scene continuity",
            "LongLive": "Preserve longform story memory",
            "Encoder": "Standard video output",
            "OpenXR": "Immersive VR / 360 output",
        }
        if has_humans:
            reasoning.update({
                "MagaHuman": "Human creation (deVinic MagaHuman)",
                "Lynx (Anchor)": "Pre-generation identity anchor",
                "UniAnimate": "Human performance animation",
                "Mocha": "Motion retargeting / character refinement",
            })
        if needs_3d or has_humans:
            reasoning.update({
                "Blender": "Build physical reality (geometry)",
                "GPTBlender": "Enhance 3D world with AI",
                "Physical Realism": "Enforce physical realism",
            })
        if has_dialogue or has_humans:
            reasoning.update({
                "OVI": "Timing authority — when speech happens",
                "EmotionSync": "Facial expressions & emotional transitions",
                "OmniVoice": "Voice intelligence (phonemes, tone, vocal emotion)",
                "SyncMaster": "Final face fusion (adaptive)",
                "Lynx (Final)": "Final identity correction pass",
            })

        return {
            "selected_models": pipeline,
            "reasoning": reasoning,
            "total_models": len(pipeline),
            "estimated_complexity": (
                "high" if len(pipeline) > 18 else
                "medium" if len(pipeline) > 10 else
                "low"
            ),
            "architecture": "CreatorOne v4.0 — Final System",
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
    
    # v4.0 engines that map to a runnable raw model in the video gen queue.
    # Anything not in this map is treated as a simulated/orchestration-only stage.
    V4_RUNNABLE_MAP = {
        "FramePack": "FramePack",
        "Open-Sora": "LTX Studio",          # base motion executor
        "UniAnimate": "UniAnimate-DiT",
        "Mocha": "MoCha",
        "OVI": "OVI Video",
        "SyncMaster": "SkyReels",
        "Lynx (Anchor)": "Lynx",
        "Lynx (Final)": "Lynx",
    }

    # Cloud inference fallback (option c — enable by setting env vars).
    # Map a v4.0 stage to a cloud provider so it produces real video even
    # when local GPU is unavailable. Example:
    #   CLOUD_INFERENCE_OPEN_SORA=fal:fal-ai/ltxv-13b-098-distilled
    # When set, the stage routes through the cloud connector instead of the
    # local queue. (Connector implementation is a follow-up.)
    CLOUD_INFERENCE_ENV_PREFIX = "CLOUD_INFERENCE_"

    async def _execute_next_model(self, fusion: Dict[str, Any]) -> bool:
        """
        Execute the next v4.0 stage in the fusion sequence.

        - If the stage maps to a runnable model, it is scheduled on the video
          gen queue.
        - Otherwise (orchestration-only stage), it is auto-completed
          synchronously so the visual pipeline progresses correctly.
        """
        models = fusion["analysis"]["selected_models"]
        current_index = fusion["current_model_index"]

        if current_index >= len(models):
            await self._complete_fusion(fusion)
            return False

        stage_name = models[current_index]
        runnable = self.V4_RUNNABLE_MAP.get(stage_name)

        # Orchestration-only stage — simulate completion immediately
        if not runnable:
            fusion["model_outputs"][stage_name] = None  # no media output
            fusion["current_model_index"] += 1
            self._save_fusion(fusion)
            logger.info(
                f"Fusion {fusion['fusion_id']} — stage {current_index + 1}/{len(models)}: "
                f"{stage_name} (orchestration) auto-completed"
            )
            # Recurse to advance to next stage
            return await self._execute_next_model(fusion)

        try:
            params = fusion["parameters"].copy()
            params["prompt"] = fusion["prompt"]

            if current_index > 0:
                previous_stage = models[current_index - 1]
                previous_output = fusion["model_outputs"].get(previous_stage)
                if previous_output:
                    params = self._chain_parameters(runnable, params, previous_output)

            job_id = await self.queue.create_job(runnable, params)

            if "model_jobs" not in fusion:
                fusion["model_jobs"] = {}
            fusion["model_jobs"][stage_name] = job_id

            self._save_fusion(fusion)

            logger.info(
                f"Fusion {fusion['fusion_id']} — stage {current_index + 1}/{len(models)}: "
                f"{stage_name} → runnable={runnable} (job: {job_id})"
            )
            return True

        except Exception as e:
            logger.error(f"Stage {stage_name} (runnable {runnable}) failed: {str(e)}")
            # Don't block whole fusion on a single stage failure — advance and log.
            fusion["model_outputs"][stage_name] = None
            fusion["current_model_index"] += 1
            self._save_fusion(fusion)
            return await self._execute_next_model(fusion)
    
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
        
        current_stage = models[current_index]
        job_id = fusion.get("model_jobs", {}).get(current_stage)
        
        if job_id:
            job = self.queue.get_job(job_id)
            
            if job:
                if job.status.value == "completed":
                    fusion["model_outputs"][current_stage] = job.output_path
                    fusion["current_model_index"] += 1
                    await self._execute_next_model(fusion)
                    self._save_fusion(fusion)
                
                elif job.status.value == "failed":
                    # Don't fail entire fusion — advance to next stage
                    logger.warning(f"Stage {current_stage} failed: {job.error_message}; advancing")
                    fusion["model_outputs"][current_stage] = None
                    fusion["current_model_index"] += 1
                    await self._execute_next_model(fusion)
                    self._save_fusion(fusion)
        
        # Auto-include progress_percentage for UI
        if len(models) > 0:
            fusion["progress_percentage"] = (fusion["current_model_index"] / len(models)) * 100
            fusion["total_models"] = len(models)
        
        return fusion
    
    async def _complete_fusion(self, fusion: Dict[str, Any]):
        """Complete fusion and set final output"""
        fusion["status"] = "completed"
        fusion["completed_at"] = datetime.utcnow().isoformat()
        
        # Find any real output produced by a runnable stage
        models = fusion["analysis"]["selected_models"]
        real_output = None
        for stage in reversed(models):
            out = fusion["model_outputs"].get(stage)
            if out:
                real_output = out
                break
        
        if real_output:
            fusion["final_output"] = real_output
            fusion["output_mode"] = "real"
        else:
            # Demo fallback — generate placeholder video so creators can play
            # back the result in preview environments without GPU.
            try:
                from services.demo_output_service import generate_demo_video, is_demo_mode_enabled
                if is_demo_mode_enabled():
                    demo_path = generate_demo_video(
                        prompt=fusion["prompt"],
                        fusion_id=fusion["fusion_id"]
                    )
                    fusion["final_output"] = demo_path
                    fusion["output_mode"] = "demo"
                    logger.info(f"Demo output generated for fusion {fusion['fusion_id']}: {demo_path}")
                else:
                    fusion["final_output"] = None
                    fusion["output_mode"] = "none"
            except Exception as e:
                logger.error(f"Demo video generation failed: {e}")
                fusion["final_output"] = None
                fusion["output_mode"] = "none"
        
        self._save_fusion(fusion)
        logger.info(f"Fusion completed: {fusion['fusion_id']} (mode={fusion.get('output_mode')})")
    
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
