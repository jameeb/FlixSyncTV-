"""
MoCha Service
Character replacement with motion transfer
Model: Orange-3DV-Team/MoCha (based on Wan2.1-T2V-14B)
"""

from typing import Dict, Any, Optional, List
from services.video_gen_base import VideoGenBaseService, VideoGenException
import logging

logger = logging.getLogger(__name__)

class MoChaService(VideoGenBaseService):
    """
    Service for MoCha character replacement
    Transfers motion and expressions to new character
    """
    
    def __init__(self):
        super().__init__(
            model_name="MoCha",
            model_path="/app/models/mocha"
        )
        self.huggingface_id = "Orange-3DV-Team/MoCha"
        self.model = None
        self.loaded = False
    
    def load_model(self) -> bool:
        """
        Load MoCha model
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
            
            # Load pipeline (based on Wan2.1-T2V-14B)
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
        source_video_url: str,
        reference_image_urls: List[str],
        first_frame_mask_url: str,
        prompt: Optional[str] = None,
        num_frames: Optional[int] = None,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        seed: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Replace character in video with new character
        
        Args:
            source_video_url: URL of source video with original character
            reference_image_urls: List of reference images of new character
            first_frame_mask_url: Mask marking source character in first frame
            prompt: Optional text prompt for guidance
            num_frames: Number of frames (defaults to source video length)
            resolution: Video resolution
            fps: Frames per second
            guidance_scale: Guidance scale
            num_inference_steps: Number of inference steps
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
            
            logger.info(f"Replacing character with MoCha ({len(reference_image_urls)} reference images)")
            
            # Perform character replacement
            output = self.model(
                source_video=source_video_url,
                reference_images=reference_image_urls,
                first_frame_mask=first_frame_mask_url,
                prompt=prompt,
                height=height,
                width=width,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
            )
            
            # Save video
            video_path = self.save_video(output.frames[0], fps=fps, prefix="mocha")
            
            return {
                "video_path": video_path,
                "num_frames": len(output.frames[0]) if hasattr(output, 'frames') else num_frames,
                "resolution": f"{width}x{height}",
                "fps": fps,
                "character_replaced": True,
                "num_reference_images": len(reference_image_urls)
            }
            
        except Exception as e:
            logger.error(f"MoCha generation failed: {str(e)}")
            raise VideoGenException(f"Generation failed: {str(e)}")
    
    def estimate_generation_time(
        self, 
        resolution: str, 
        num_frames: int,
        num_inference_steps: int,
        num_reference_images: int = 1
    ) -> float:
        """
        Estimate generation time for MoCha
        
        Args:
            resolution: Video resolution
            num_frames: Number of frames
            num_inference_steps: Number of inference steps
            num_reference_images: Number of reference images
        
        Returns:
            Estimated time in seconds
        """
        # Base time per frame at 720p, 50 steps
        base_time_per_frame = 3.0  # Character replacement is computationally intensive
        
        # Resolution factor
        width, height = self.parse_resolution(resolution)
        resolution_factor = (width * height) / (1280 * 720)
        
        # Steps factor
        steps_factor = num_inference_steps / 50
        
        # Reference image overhead (more references = better quality but slower)
        reference_overhead = 1.0 + (num_reference_images * 0.05)
        
        # Calculate total time
        estimated_time = (
            base_time_per_frame * 
            num_frames * 
            resolution_factor * 
            steps_factor *
            reference_overhead
        )
        
        return estimated_time
