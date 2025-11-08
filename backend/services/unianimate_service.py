"""
UniAnimate-DiT video generation service
Human animation with pose-driven generation
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import requests
from io import BytesIO
import json

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class UniAnimateService(VideoGenBaseService):
    """
    UniAnimate-DiT video generation service
    Specialized in human animation from pose sequences
    """
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("UniAnimate-DiT", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load UniAnimate-DiT model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading UniAnimate-DiT model from {model_path_or_msg}")
            
            # Import diffusers pipeline
            try:
                from diffusers import DiffusionPipeline
            except ImportError:
                raise ImportError(
                    "diffusers library not found. Install with: "
                    "pip install diffusers transformers accelerate"
                )
            
            # Load pipeline (UniAnimate-DiT is based on Wan2.1)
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
                
                try:
                    self.pipeline.enable_vae_tiling()
                    logger.info("VAE tiling enabled")
                except Exception as e:
                    logger.warning(f"Could not enable VAE tiling: {e}")
            
            self.is_loaded = True
            logger.info("UniAnimate-DiT model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading UniAnimate-DiT model: {e}")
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
    
    def _load_pose_sequence(self, pose_url: Optional[str]) -> Optional[list]:
        """
        Load pose sequence from URL or local path
        
        Args:
            pose_url: URL or path to pose sequence JSON
            
        Returns:
            List of pose keypoints or None if not provided
        """
        if not pose_url:
            return None
        
        try:
            if pose_url.startswith('http://') or pose_url.startswith('https://'):
                response = requests.get(pose_url, timeout=10)
                response.raise_for_status()
                pose_data = response.json()
            else:
                with open(pose_url, 'r') as f:
                    pose_data = json.load(f)
            
            logger.info(f"Loaded pose sequence with {len(pose_data)} frames")
            return pose_data
            
        except Exception as e:
            logger.warning(f"Error loading pose sequence from {pose_url}: {e}")
            return None
    
    def generate(
        self,
        prompt: str,
        reference_image_url: str,
        pose_sequence_url: Optional[str] = None,
        num_frames: int = 128,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 25,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate human animation using UniAnimate-DiT
        
        Args:
            prompt: Text description of desired animation
            reference_image_url: Reference image of person to animate
            pose_sequence_url: Optional pose sequence JSON file
            num_frames: Number of frames to generate
            resolution: Output resolution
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
            
            logger.info(
                f"Generating human animation with UniAnimate-DiT: {prompt[:50]}..."
            )
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load reference image
            reference_image = self._load_image(reference_image_url)
            logger.info("Loaded reference image")
            
            # Load pose sequence if provided
            pose_sequence = self._load_pose_sequence(pose_sequence_url)
            
            # Generate video frames
            if pose_sequence:
                # Pose-driven generation
                result = self.pipeline(
                    prompt=prompt,
                    image=reference_image,
                    pose_sequence=pose_sequence,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
                    num_inference_steps=num_inference_steps,
                    generator=generator
                )
            else:
                # Automatic pose generation
                result = self.pipeline(
                    prompt=prompt,
                    image=reference_image,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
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
                "model": "UniAnimate-DiT",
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
                "generation_type": "pose-driven" if pose_sequence else "auto-pose",
                "has_pose_sequence": pose_sequence is not None,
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
        # UniAnimate-DiT similar to LTX Studio in speed
        base_time_per_frame = 0.8  # ~0.8s per frame on RX 7900 XTX
        
        # Resolution multiplier
        resolution_multipliers = {
            "480p": 0.6,
            "720p": 1.0,
            "1080p": 1.8
        }
        
        # Steps multiplier
        steps_multiplier = num_inference_steps / 25.0
        
        res_mult = resolution_multipliers.get(resolution, 1.0)
        
        estimated_time = num_frames * base_time_per_frame * res_mult * steps_multiplier
        
        # Add overhead
        estimated_time += 12
        
        return round(estimated_time, 1)
