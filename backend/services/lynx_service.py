"""
Lynx Service
Identity preservation for personalized video generation
Model: ByteDance/lynx
"""

from typing import Dict, Any, Optional
from services.video_gen_base import VideoGenBaseService, VideoGenException
import logging

logger = logging.getLogger(__name__)

class LynxService(VideoGenBaseService):
    """
    Service for Lynx personalized video generation
    Maintains subject identity and features across frames
    """
    
    def __init__(self):
        super().__init__(
            model_name="Lynx"
        )
        self.huggingface_id = "ByteDance/lynx"
        self.model = None
    
    def load_model(self) -> bool:
        """
        Load Lynx model with ID-Adapter and Ref-Adapter
        Returns True if successful, False otherwise
        """
        try:
            if self.is_loaded:
                return True
            
            installed, where = self.check_model_installed()
            if not installed:
                logger.warning(f"{self.model_name}: {where}")
                return False
            
            has_gpu, why = self.check_gpu_available()
            if not has_gpu:
                logger.warning(f"{self.model_name}: {why}")
                return False
            
            # Import required libraries
            from diffusers import DiffusionPipeline
            import torch
            
            logger.info(f"Loading {self.model_name} model from {where}")
            
            # Load pipeline with adapters
            self.model = DiffusionPipeline.from_pretrained(
                where,
                torch_dtype=torch.float16,
                use_safetensors=True
            )
            
            # Move to GPU
            self.model = self.model.to(self.device)
            
            # Enable memory optimizations
            self.save_memory()
            
            self.is_loaded = True
            logger.info(f"{self.model_name} model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load {self.model_name}: {str(e)}")
            return False
    
    async def generate(
        self,
        prompt: str,
        reference_image_url: str,
        num_frames: int = 96,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        identity_strength: float = 0.8,
        seed: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate personalized video with identity preservation
        
        Args:
            prompt: Text description of the video
            reference_image_url: URL of reference image (subject to preserve)
            num_frames: Number of frames
            resolution: Video resolution
            fps: Frames per second
            guidance_scale: Guidance scale
            num_inference_steps: Number of inference steps
            identity_strength: Strength of identity preservation (0.0-1.0)
            seed: Random seed
        
        Returns:
            Dictionary with video path and metadata
        """
        if not self.load_model():
            raise VideoGenException("Model not loaded")
        
        try:
            import torch
            from PIL import Image
            import requests
            from io import BytesIO
            
            # Set seed
            if seed is not None:
                torch.manual_seed(seed)
            
            # Parse resolution
            width, height = self.parse_resolution(resolution)
            
            # Load reference image
            response = requests.get(reference_image_url)
            reference_image = Image.open(BytesIO(response.content))
            
            logger.info(f"Generating personalized video with Lynx ({num_frames} frames, identity_strength={identity_strength})")
            
            # Generate video with identity preservation
            output = self.model(
                prompt=prompt,
                reference_image=reference_image,
                num_frames=num_frames,
                height=height,
                width=width,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
                identity_strength=identity_strength,
            )
            
            # Save video
            video_path = self.save_video(output.frames[0], fps=fps, prefix="lynx")
            
            return {
                "video_path": video_path,
                "num_frames": num_frames,
                "resolution": f"{width}x{height}",
                "fps": fps,
                "identity_preserved": True,
                "identity_strength": identity_strength
            }
            
        except Exception as e:
            logger.error(f"Lynx generation failed: {str(e)}")
            raise VideoGenException(f"Generation failed: {str(e)}")
    
    def estimate_generation_time(
        self, 
        resolution: str, 
        num_frames: int,
        num_inference_steps: int
    ) -> float:
        """
        Estimate generation time for Lynx
        
        Args:
            resolution: Video resolution
            num_frames: Number of frames
            num_inference_steps: Number of inference steps
        
        Returns:
            Estimated time in seconds
        """
        # Base time per frame at 720p, 50 steps
        base_time_per_frame = 2.8  # ID-Adapter and Ref-Adapter add overhead
        
        # Resolution factor
        width, height = self.parse_resolution(resolution)
        resolution_factor = (width * height) / (1280 * 720)
        
        # Steps factor
        steps_factor = num_inference_steps / 50
        
        # Identity preservation overhead
        identity_overhead = 1.2  # Adapter processing adds 20% overhead
        
        # Calculate total time
        estimated_time = (
            base_time_per_frame * 
            num_frames * 
            resolution_factor * 
            steps_factor *
            identity_overhead
        )
        
        return estimated_time
