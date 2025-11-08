"""
SkyReels video generation service
Human-centric with 33 facial expressions
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import requests
from io import BytesIO

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class SkyReelsService(VideoGenBaseService):
    """
    SkyReels video generation service
    Specialized in human-centric video with facial expressions and head motion
    """
    
    # Available facial expressions
    FACIAL_EXPRESSIONS = [
        "neutral", "smiling", "laughing", "surprised", "shocked", "angry", "sad",
        "crying", "fearful", "disgusted", "confused", "thinking", "determined",
        "happy", "excited", "bored", "tired", "sleepy", "awake", "focused",
        "relaxed", "stressed", "proud", "ashamed", "confident", "shy", "curious",
        "skeptical", "approving", "disapproving", "loving", "hateful", "peaceful"
    ]
    
    # Available head motions
    HEAD_MOTIONS = [
        "still", "nodding", "shaking", "tilting_left", "tilting_right",
        "turning_left", "turning_right", "looking_up", "looking_down",
        "circular", "subtle_movement"
    ]
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("SkyReels", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load SkyReels model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading SkyReels model from {model_path_or_msg}")
            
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
                trust_remote_code=True  # SkyReels may need custom code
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
                    self.pipeline.enable_vae_slicing()
                    logger.info("VAE slicing enabled")
                except Exception as e:
                    logger.warning(f"Could not enable VAE slicing: {e}")
            
            self.is_loaded = True
            logger.info("SkyReels model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading SkyReels model: {e}")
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
        prompt: str,
        reference_image_url: str,
        num_frames: int = 121,
        resolution: str = "720p",
        fps: int = 24,
        facial_expression: Optional[str] = None,
        head_motion: Optional[str] = None,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 25,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate human-centric video using SkyReels
        
        Args:
            prompt: Text description of desired video
            reference_image_url: Reference image of person
            num_frames: Number of frames to generate
            resolution: Output resolution
            fps: Frames per second
            facial_expression: Facial expression from FACIAL_EXPRESSIONS
            head_motion: Head motion from HEAD_MOTIONS
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        # Validate facial expression
        if facial_expression and facial_expression not in self.FACIAL_EXPRESSIONS:
            logger.warning(
                f"Unknown facial expression '{facial_expression}'. "
                f"Using default. Available: {', '.join(self.FACIAL_EXPRESSIONS[:10])}..."
            )
            facial_expression = "neutral"
        
        # Validate head motion
        if head_motion and head_motion not in self.HEAD_MOTIONS:
            logger.warning(
                f"Unknown head motion '{head_motion}'. "
                f"Using default. Available: {', '.join(self.HEAD_MOTIONS)}"
            )
            head_motion = "still"
        
        try:
            # Validate parameters
            params = self.validate_common_params(
                resolution, fps, num_frames, guidance_scale, num_inference_steps
            )
            
            logger.info(
                f"Generating human-centric video with SkyReels: {prompt[:50]}... "
                f"Expression: {facial_expression or 'default'}, Motion: {head_motion or 'default'}"
            )
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load reference image
            reference_image = self._load_image(reference_image_url)
            logger.info("Loaded reference image")
            
            # Prepare control parameters
            control_params = {}
            if facial_expression:
                control_params['facial_expression'] = facial_expression
            if head_motion:
                control_params['head_motion'] = head_motion
            
            # Generate video frames
            result = self.pipeline(
                prompt=prompt,
                image=reference_image,
                num_frames=num_frames,
                height=params['height'],
                width=params['width'],
                guidance_scale=guidance_scale,
                num_inference_steps=num_inference_steps,
                generator=generator,
                **control_params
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
                "model": "SkyReels",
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
                "generation_type": "human-centric",
                "facial_expression": facial_expression,
                "head_motion": head_motion,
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
        # SkyReels is optimized and faster than LTX Studio
        base_time_per_frame = 0.6  # ~0.6s per frame on RX 7900 XTX
        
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
        estimated_time += 8
        
        return round(estimated_time, 1)
    
    @classmethod
    def get_available_expressions(cls) -> list:
        """Get list of available facial expressions"""
        return cls.FACIAL_EXPRESSIONS.copy()
    
    @classmethod
    def get_available_motions(cls) -> list:
        """Get list of available head motions"""
        return cls.HEAD_MOTIONS.copy()
