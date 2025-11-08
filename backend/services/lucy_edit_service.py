"""
Lucy Edit video editing service
Instruction-guided video editing based on Wan 2.2
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
import requests
from io import BytesIO
import cv2
import numpy as np

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class LucyEditService(VideoGenBaseService):
    """
    Lucy Edit video editing service
    Instruction-guided editing with change/add/replace/transform operations
    """
    
    EDIT_TYPES = ["change", "add", "replace", "transform"]
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("Lucy Edit", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load Lucy Edit model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading Lucy Edit model from {model_path_or_msg}")
            
            # Import diffusers pipeline
            try:
                from diffusers import DiffusionPipeline
            except ImportError:
                raise ImportError(
                    "diffusers library not found. Install with: "
                    "pip install diffusers transformers accelerate"
                )
            
            # Load pipeline (Lucy Edit is based on Wan 2.2)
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
            logger.info("Lucy Edit model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading Lucy Edit model: {e}")
            self.is_loaded = False
            return False
    
    def _load_video(self, video_url: str) -> list:
        """
        Load video frames from URL or local path
        
        Args:
            video_url: URL or path to video file
            
        Returns:
            List of frames as numpy arrays
        """
        import tempfile
        
        try:
            # Download video if URL
            if video_url.startswith('http://') or video_url.startswith('https://'):
                response = requests.get(video_url, timeout=60)
                response.raise_for_status()
                
                # Save to temp file
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp4')
                temp_file.write(response.content)
                temp_file.close()
                
                video_path = temp_file.name
            else:
                video_path = video_url
            
            # Load video frames
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                raise RuntimeError(f"Failed to open video: {video_path}")
            
            frames = []
            while True:
                ret, frame = cap.read()
                if not ret:
                    break
                
                # Convert BGR to RGB
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frames.append(frame)
            
            cap.release()
            logger.info(f"Loaded {len(frames)} frames from video")
            
            return frames
            
        except Exception as e:
            raise ValueError(f"Error loading video from {video_url}: {e}")
    
    def generate(
        self,
        source_video_url: str,
        edit_prompt: str,
        edit_type: str = "change",
        strength: float = 0.75,
        guidance_scale: float = 5.0,
        num_inference_steps: int = 25,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Edit video using Lucy Edit
        
        Args:
            source_video_url: Source video URL or path
            edit_prompt: Text instruction for editing
            edit_type: Type of edit (change/add/replace/transform)
            strength: Edit strength (0.0 to 1.0)
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        # Validate edit type
        if edit_type not in self.EDIT_TYPES:
            logger.warning(f"Unknown edit type '{edit_type}'. Using 'change'.")
            edit_type = "change"
        
        # Validate strength
        if not 0.0 <= strength <= 1.0:
            raise ValueError(f"strength must be between 0.0 and 1.0, got {strength}")
        
        try:
            logger.info(
                f"Editing video with Lucy Edit: {edit_prompt[:50]}... "
                f"Type: {edit_type}, Strength: {strength}"
            )
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load source video
            source_frames = self._load_video(source_video_url)
            num_frames = len(source_frames)
            
            # Get video properties
            height, width = source_frames[0].shape[:2]
            
            logger.info(f"Source video: {num_frames} frames, {width}x{height}")
            
            # Edit video frames
            result = self.pipeline(
                prompt=edit_prompt,
                video=source_frames,  # Pass frames directly
                strength=strength,
                guidance_scale=guidance_scale,
                num_inference_steps=num_inference_steps,
                generator=generator,
                edit_type=edit_type  # Custom parameter for Lucy Edit
            )
            
            # Get edited frames
            edited_frames = result.frames[0] if hasattr(result, 'frames') else result[0]
            
            # Detect FPS from source (assume 24 if can't detect)
            fps = 24
            
            # Save to video file
            output_path = self.generate_output_filename("mp4")
            success = VideoOutputHandler.save_frames_to_video(
                edited_frames, output_path, fps=fps
            )
            
            if not success:
                raise RuntimeError("Failed to save video file")
            
            # Get video info
            video_info = VideoOutputHandler.get_video_info(output_path)
            
            # Prepare metadata
            metadata = {
                "model": "Lucy Edit",
                "edit_prompt": edit_prompt,
                "edit_type": edit_type,
                "strength": strength,
                "width": width,
                "height": height,
                "num_frames": num_frames,
                "fps": fps,
                "duration_seconds": num_frames / fps,
                "guidance_scale": guidance_scale,
                "num_inference_steps": num_inference_steps,
                "seed": seed,
                "generation_type": "video-editing",
                "video_info": video_info
            }
            
            logger.info(f"Video edited successfully: {output_path}")
            return output_path, metadata
            
        except Exception as e:
            logger.error(f"Error editing video: {e}")
            raise
    
    def estimate_generation_time(
        self,
        num_frames: int,
        num_inference_steps: int,
        strength: float = 0.75
    ) -> float:
        """
        Estimate generation time in seconds
        
        Args:
            num_frames: Number of frames
            num_inference_steps: Inference steps
            strength: Edit strength
            
        Returns:
            Estimated time in seconds
        """
        # Lucy Edit is relatively fast (based on Wan 2.2 but optimized)
        base_time_per_frame = 0.7  # ~0.7s per frame on RX 7900 XTX
        
        # Strength affects processing time (less strength = faster)
        strength_multiplier = 0.5 + (strength * 0.5)
        
        # Steps multiplier
        steps_multiplier = num_inference_steps / 25.0
        
        estimated_time = num_frames * base_time_per_frame * strength_multiplier * steps_multiplier
        
        # Add overhead for video loading
        estimated_time += 10
        
        return round(estimated_time, 1)
    
    @classmethod
    def get_edit_types(cls) -> list:
        """Get list of available edit types"""
        return cls.EDIT_TYPES.copy()
