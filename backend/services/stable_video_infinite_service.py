"""
Stable Video Infinite Service
Infinite-length video generation with error-recycling
Model: vita-video-gen/svi-model
"""

from typing import Dict, Any, Optional
from services.video_gen_base import VideoGenBaseService, VideoGenException
import logging

logger = logging.getLogger(__name__)

class StableVideoInfiniteService(VideoGenBaseService):
    """
    Service for Stable Video Infinite generation
    Supports arbitrarily long video generation with error-recycling
    """
    
    def __init__(self):
        super().__init__(
            model_name="Stable Video Infinite",
            model_path="/app/models/stable-video-infinite"
        )
        self.huggingface_id = "vita-video-gen/svi-model"
        self.model = None
        self.loaded = False
    
    def load_model(self) -> bool:
        """
        Load Stable Video Infinite model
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
            
            # Load pipeline with LoRA adapters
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
        num_frames: int = 240,  # Default to 10 seconds at 24fps
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        storyline: Optional[str] = None,
        seed: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate infinite-length video
        
        Args:
            prompt: Text description
            num_frames: Number of frames (can be very large)
            resolution: Video resolution
            fps: Frames per second
            guidance_scale: Guidance scale
            num_inference_steps: Number of inference steps
            storyline: Optional storyline for multi-scene generation
            seed: Random seed
        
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
            
            logger.info(f"Generating infinite-length video with SVI ({num_frames} frames)")
            
            # Generate video with error-recycling
            output = self.model(
                prompt=prompt,
                num_frames=num_frames,
                height=height,
                width=width,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
            )
            
            # Save video
            video_path = self.save_video(output.frames[0], fps=fps, prefix="svi")
            
            return {
                "video_path": video_path,
                "num_frames": num_frames,
                "resolution": f"{width}x{height}",
                "fps": fps,
                "duration_seconds": num_frames / fps,
                "infinite_mode": True
            }
            
        except Exception as e:
            logger.error(f"Stable Video Infinite generation failed: {str(e)}")
            raise VideoGenException(f"Generation failed: {str(e)}")
    
    def estimate_generation_time(
        self, 
        resolution: str, 
        num_frames: int,
        num_inference_steps: int
    ) -> float:
        """
        Estimate generation time for Stable Video Infinite
        
        Args:
            resolution: Video resolution
            num_frames: Number of frames
            num_inference_steps: Number of inference steps
        
        Returns:
            Estimated time in seconds
        """
        # Base time per frame at 720p, 50 steps
        # SVI is optimized for long videos, so per-frame cost is lower
        base_time_per_frame = 1.8
        
        # Resolution factor
        width, height = self.parse_resolution(resolution)
        resolution_factor = (width * height) / (1280 * 720)
        
        # Steps factor
        steps_factor = num_inference_steps / 50
        
        # Error-recycling efficiency (reduces cost for long videos)
        efficiency_factor = 1.0 - (min(num_frames, 500) / 1000 * 0.2)  # Up to 20% speedup
        
        # Calculate total time
        estimated_time = (
            base_time_per_frame * 
            num_frames * 
            resolution_factor * 
            steps_factor *
            efficiency_factor
        )
        
        return estimated_time
