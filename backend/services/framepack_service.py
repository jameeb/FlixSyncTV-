"""
FramePack video generation service
Image-to-video with next-frame prediction
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import requests
from io import BytesIO

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class FramePackService(VideoGenBaseService):
    """
    FramePack video generation service
    Lightweight image-to-video with frame prediction and motion control
    """
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("FramePack", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load FramePack model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading FramePack model from {model_path_or_msg}")
            
            # Import diffusers pipeline
            try:
                from diffusers import DiffusionPipeline
            except ImportError:
                raise ImportError(
                    "diffusers library not found. Install with: "
                    "pip install diffusers transformers accelerate"
                )
            
            # Load pipeline
            self.pipeline = DiffusionPipeline.from_pretrained(
                model_path_or_msg,
                torch_dtype=torch.float16 if self.device != "cpu" else torch.float32,
                variant="fp16" if self.device != "cpu" else None,
                trust_remote_code=True
            )
            
            # Move to device
            self.pipeline = self.pipeline.to(self.device)
            
            # Enable memory optimizations
            if self.device != "cpu":
                try:
                    self.pipeline.enable_attention_slicing()
                    logger.info("Attention slicing enabled")
                except Exception as e:
                    logger.warning(f"Could not enable attention slicing: {e}")
            
            self.is_loaded = True
            logger.info("FramePack model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading FramePack model: {e}")
            self.is_loaded = False
            return False
    
    def _load_image(self, image_url: str) -> Image.Image:
        """Load image from URL or local path"""
        try:
            if image_url.startswith('http://') or image_url.startswith('https://'):
                response = requests.get(image_url, timeout=10)
                response.raise_for_status()
                image = Image.open(BytesIO(response.content))
            else:
                image = Image.open(image_url)
            
            return image.convert('RGB')
        except Exception as e:
            raise ValueError(f"Error loading image from {image_url}: {e}")
    
    def generate(
        self,
        input_image_url: str,
        prompt: str,
        num_frames: int = 240,
        resolution: str = "720p",
        fps: int = 30,
        motion_intensity: str = "medium",
        guidance_scale: float = 7.5,
        num_inference_steps: int = 20,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate video from image using FramePack
        
        Args:
            input_image_url: Input image URL or path
            prompt: Text description of desired motion/content
            num_frames: Number of frames to generate
            resolution: Output resolution
            fps: Frames per second
            motion_intensity: Motion intensity (low/medium/high)
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        # Validate motion intensity
        motion_intensity_values = {"low": 0.5, "medium": 1.0, "high": 1.5}
        if motion_intensity not in motion_intensity_values:
            logger.warning(f"Unknown motion intensity '{motion_intensity}'. Using 'medium'.")
            motion_intensity = "medium"
        
        motion_scale = motion_intensity_values[motion_intensity]
        
        try:
            # Validate parameters
            params = self.validate_common_params(
                resolution, fps, num_frames, guidance_scale, num_inference_steps
            )
            
            logger.info(
                f"Generating video from image with FramePack: {prompt[:50]}... "
                f"Motion: {motion_intensity}"
            )
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load input image
            input_image = self._load_image(input_image_url)
            logger.info("Loaded input image")
            
            # Generate video frames
            result = self.pipeline(
                prompt=prompt,
                image=input_image,
                num_frames=num_frames,
                height=params['height'],
                width=params['width'],
                guidance_scale=guidance_scale * motion_scale,  # Scale guidance by motion intensity
                num_inference_steps=num_inference_steps,
                generator=generator
            )
            
            # Get generated frames
            frames = result.frames[0] if hasattr(result, 'frames') else result[0]
            
            # Save to video file
            output_path = self.generate_output_filename("mp4")
            success = VideoOutputHandler.save_frames_to_video(
                frames, output_path, fps=fps
            )
            
            if not success:
                raise RuntimeError("Failed to save video file")
            
            # Get video info
            video_info = VideoOutputHandler.get_video_info(output_path)
            
            # Prepare metadata
            metadata = {
                "model": "FramePack",
                "prompt": prompt,
                "resolution": resolution,
                "width": params['width'],
                "height": params['height'],
                "num_frames": num_frames,
                "fps": fps,
                "duration_seconds": params['duration_seconds'],
                "guidance_scale": guidance_scale,
                "num_inference_steps": num_inference_steps,
                "seed": seed,
                "generation_type": "image-to-video",
                "motion_intensity": motion_intensity,
                "video_info": video_info
            }
            
            logger.info(f"Video generated successfully: {output_path}")
            return output_path, metadata
            
        except Exception as e:
            logger.error(f"Error generating video: {e}")
            raise
    
    def estimate_generation_time(
        self,
        resolution: str,
        num_frames: int,
        num_inference_steps: int
    ) -> float:
        """
        Estimate generation time in seconds
        
        Args:
            resolution: Output resolution
            num_frames: Number of frames
            num_inference_steps: Inference steps
            
        Returns:
            Estimated time in seconds
        """
        # FramePack is lightweight and fast
        base_time_per_frame = 0.5  # ~0.5s per frame on RX 7900 XTX
        
        # Resolution multiplier
        resolution_multipliers = {
            "480p": 0.6,
            "720p": 1.0,
            "1080p": 1.8
        }
        
        # Steps multiplier (FramePack uses fewer steps)
        steps_multiplier = num_inference_steps / 20.0
        
        res_mult = resolution_multipliers.get(resolution, 1.0)
        
        estimated_time = num_frames * base_time_per_frame * res_mult * steps_multiplier
        
        # Add overhead
        estimated_time += 8
        
        return round(estimated_time, 1)
