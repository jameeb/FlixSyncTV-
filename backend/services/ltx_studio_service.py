"""
LTX Studio (LTX-Video) video generation service
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import requests
from io import BytesIO

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class LTXStudioService(VideoGenBaseService):
    """
    LTX Studio video generation service
    Uses Lightricks/LTX-Video model for high-quality text-to-video and image-to-video generation
    """
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("LTX Studio", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load LTX-Video model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading LTX Studio model from {model_path_or_msg}")
            
            # Import diffusers pipeline
            try:
                from diffusers import LTXVideoPipeline
            except ImportError:
                raise ImportError(
                    "diffusers library not found. Install with: "
                    "pip install diffusers transformers accelerate safetensors"
                )
            
            # Load pipeline
            self.pipeline = LTXVideoPipeline.from_pretrained(
                model_path_or_msg,
                torch_dtype=torch.float16 if self.device != "cpu" else torch.float32,
                variant="fp16" if self.device != "cpu" else None
            )
            
            # Move to device
            self.pipeline = self.pipeline.to(self.device)
            
            # Enable memory optimizations
            if self.device != "cpu":
                try:
                    # Enable flash attention if available
                    self.pipeline.enable_attention_slicing()
                    logger.info("Attention slicing enabled")
                except Exception as e:
                    logger.warning(f"Could not enable attention slicing: {e}")
                
                try:
                    # Enable VAE tiling for large resolutions
                    self.pipeline.enable_vae_tiling()
                    logger.info("VAE tiling enabled")
                except Exception as e:
                    logger.warning(f"Could not enable VAE tiling: {e}")
            
            self.is_loaded = True
            logger.info("LTX Studio model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading LTX Studio model: {e}")
            self.is_loaded = False
            return False
    
    def _load_image(self, image_url: str) -> Image.Image:
        """
        Load image from URL or local path
        
        Args:
            image_url: URL or path to image
            
        Returns:
            PIL Image
        """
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
        prompt: str,
        negative_prompt: str = "low quality, blurry, distorted",
        image_url: Optional[str] = None,
        num_frames: int = 121,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate video using LTX Studio
        
        Args:
            prompt: Text description of desired video
            negative_prompt: What to avoid in generation
            image_url: Optional starting image (for I2V)
            num_frames: Number of frames to generate
            resolution: Output resolution (480p, 720p, 1080p, 4K)
            fps: Frames per second
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        try:
            # Validate parameters
            params = self.validate_common_params(
                resolution, fps, num_frames, guidance_scale, num_inference_steps
            )
            
            logger.info(f"Generating video with LTX Studio: {prompt[:50]}...")
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load initial image if provided
            init_image = None
            if image_url:
                init_image = self._load_image(image_url)
                logger.info("Loaded initial image for image-to-video generation")
            
            # Generate video frames
            if init_image:
                # Image-to-video
                result = self.pipeline(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    image=init_image,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
                    num_inference_steps=num_inference_steps,
                    generator=generator
                )
            else:
                # Text-to-video
                result = self.pipeline(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
                    num_inference_steps=num_inference_steps,
                    generator=generator
                )
            
            # Get generated frames
            frames = result.frames[0]  # First video in batch
            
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
                "model": "LTX Studio",
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "resolution": resolution,
                "width": params['width'],
                "height": params['height'],
                "num_frames": num_frames,
                "fps": fps,
                "duration_seconds": params['duration_seconds'],
                "guidance_scale": guidance_scale,
                "num_inference_steps": num_inference_steps,
                "seed": seed,
                "generation_type": "image-to-video" if image_url else "text-to-video",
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
        # Base time per frame (seconds) - adjust based on benchmarks
        base_time_per_frame = 0.8  # ~0.8s per frame on RX 7900 XTX
        
        # Resolution multiplier
        resolution_multipliers = {
            "480p": 0.6,
            "720p": 1.0,
            "1080p": 1.8,
            "4K": 4.0
        }
        
        # Steps multiplier (more steps = more time)
        steps_multiplier = num_inference_steps / 50.0
        
        res_mult = resolution_multipliers.get(resolution, 1.0)
        
        estimated_time = num_frames * base_time_per_frame * res_mult * steps_multiplier
        
        # Add overhead (model loading, saving, etc.)
        estimated_time += 10
        
        return round(estimated_time, 1)
