"""
HoloCine Service
Multi-shot cinematic narrative video generation
Model: hlwang06/HoloCine
"""

from typing import Dict, Any, Optional
from services.video_gen_base import VideoGenBaseService, VideoGenException
import logging

logger = logging.getLogger(__name__)

class HoloCineService(VideoGenBaseService):
    """
    Service for HoloCine multi-shot narrative generation
    Supports minute-scale video with shot transitions and narrative coherence
    """
    
    def __init__(self):
        super().__init__(
            model_name="HoloCine",
            model_path="/app/models/holocine"
        )
        self.huggingface_id = "hlwang06/HoloCine"
        self.model = None
        self.loaded = False
    
    def load_model(self) -> bool:
        """
        Load HoloCine model
        Returns True if successful, False otherwise
        """
        try:
            if self.loaded:
                return True
            
            if not self.check_model_installed():
                logger.warning(f"{self.model_name} model not installed at {self.model_path}")
                return False
            
            if not self.check_gpu_available():
                logger.warning(f"No GPU available for {self.model_name}")
                return False
            
            # Import required libraries
            from diffusers import DiffusionPipeline
            import torch
            
            logger.info(f"Loading {self.model_name} model from {self.model_path}")
            
            # Load pipeline
            self.model = DiffusionPipeline.from_pretrained(
                self.model_path,
                torch_dtype=torch.float16,
                use_safetensors=True
            )
            
            # Move to GPU
            device = self.get_device()
            self.model = self.model.to(device)
            
            # Enable memory optimizations
            self.model.enable_attention_slicing()
            self.model.enable_vae_tiling()
            
            self.loaded = True
            logger.info(f"{self.model_name} model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load {self.model_name}: {str(e)}")
            return False
    
    async def generate(
        self,
        prompt: str,
        num_shots: int = 3,
        frames_per_shot: int = 64,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        seed: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate multi-shot cinematic video
        
        Args:
            prompt: Text description of the narrative
            num_shots: Number of shots in the narrative (1-10)
            frames_per_shot: Frames per shot (32-128)
            resolution: Video resolution
            fps: Frames per second
            guidance_scale: Guidance scale for generation
            num_inference_steps: Number of inference steps
            seed: Random seed for reproducibility
        
        Returns:
            Dictionary with video path and metadata
        """
        if not self.load_model():
            raise VideoGenException("Model not loaded")
        
        try:
            import torch
            
            # Set seed
            if seed is not None:
                torch.manual_seed(seed)
            
            # Parse resolution
            width, height = self.parse_resolution(resolution)
            
            # Calculate total frames
            total_frames = num_shots * frames_per_shot
            
            logger.info(f"Generating {num_shots} shots with HoloCine ({total_frames} frames total)")
            
            # Generate video
            output = self.model(
                prompt=prompt,
                num_frames=total_frames,
                height=height,
                width=width,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
            )
            
            # Save video
            video_path = self.save_video(output.frames[0], fps=fps, prefix="holocine")
            
            return {
                "video_path": video_path,
                "num_shots": num_shots,
                "frames_per_shot": frames_per_shot,
                "total_frames": total_frames,
                "resolution": f"{width}x{height}",
                "fps": fps
            }
            
        except Exception as e:
            logger.error(f"HoloCine generation failed: {str(e)}")
            raise VideoGenException(f"Generation failed: {str(e)}")
    
    def estimate_generation_time(
        self, 
        resolution: str, 
        num_shots: int,
        frames_per_shot: int,
        num_inference_steps: int
    ) -> float:
        """
        Estimate generation time for HoloCine
        
        Args:
            resolution: Video resolution
            num_shots: Number of shots
            frames_per_shot: Frames per shot
            num_inference_steps: Number of inference steps
        
        Returns:
            Estimated time in seconds
        """
        # Base time per frame at 720p, 50 steps
        base_time_per_frame = 2.5
        
        # Resolution factor
        width, height = self.parse_resolution(resolution)
        resolution_factor = (width * height) / (1280 * 720)
        
        # Steps factor (linear)
        steps_factor = num_inference_steps / 50
        
        # Total frames
        total_frames = num_shots * frames_per_shot
        
        # Multi-shot overhead (window cross-attention adds complexity)
        multi_shot_overhead = 1.0 + (num_shots * 0.05)  # 5% overhead per shot
        
        # Calculate total time
        estimated_time = (
            base_time_per_frame * 
            total_frames * 
            resolution_factor * 
            steps_factor *
            multi_shot_overhead
        )
        
        return estimated_time
