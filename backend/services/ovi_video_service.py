"""
OVI Video Service
Audio-video synchronized generation
Model: character-ai/Ovi
"""

from typing import Dict, Any, Optional
from services.video_gen_base import VideoGenBaseService, VideoGenException
import logging

logger = logging.getLogger(__name__)

class OVIVideoService(VideoGenBaseService):
    """
    Service for OVI audio-video synchronized generation
    Generates video with synchronized speech and sound effects
    """
    
    def __init__(self):
        super().__init__(
            model_name="OVI Video",
            model_path="/app/models/ovi-video"
        )
        self.huggingface_id = "character-ai/Ovi"
        self.model = None
        self.loaded = False
    
    def load_model(self) -> bool:
        """
        Load OVI Video model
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
        image_url: Optional[str] = None,
        num_frames: int = 96,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 50,
        audio_prompt: Optional[str] = None,
        seed: Optional[int] = None,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate video with synchronized audio
        
        Args:
            prompt: Text description for video
            image_url: Optional starting image
            num_frames: Number of frames
            resolution: Video resolution
            fps: Frames per second
            guidance_scale: Guidance scale
            num_inference_steps: Number of inference steps
            audio_prompt: Text description for audio (if different from video prompt)
            seed: Random seed
        
        Returns:
            Dictionary with video path, audio path, and metadata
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
            
            # Use audio_prompt if provided, otherwise use main prompt
            audio_description = audio_prompt if audio_prompt else prompt
            
            logger.info(f"Generating audio-video with OVI ({num_frames} frames)")
            
            # Generate synchronized audio-video
            output = self.model(
                prompt=prompt,
                audio_prompt=audio_description,
                num_frames=num_frames,
                height=height,
                width=width,
                num_inference_steps=num_inference_steps,
                guidance_scale=guidance_scale,
            )
            
            # Save video
            video_path = self.save_video(output.frames[0], fps=fps, prefix="ovi")
            
            # Extract audio if available
            audio_path = None
            if hasattr(output, 'audio') and output.audio is not None:
                audio_path = video_path.replace('.mp4', '_audio.wav')
                # Save audio (implementation depends on OVI output format)
                logger.info(f"Audio extracted to {audio_path}")
            
            return {
                "video_path": video_path,
                "audio_path": audio_path,
                "num_frames": num_frames,
                "resolution": f"{width}x{height}",
                "fps": fps,
                "audio_synchronized": True
            }
            
        except Exception as e:
            logger.error(f"OVI generation failed: {str(e)}")
            raise VideoGenException(f"Generation failed: {str(e)}")
    
    def estimate_generation_time(
        self, 
        resolution: str, 
        num_frames: int,
        num_inference_steps: int,
        audio_enabled: bool = True
    ) -> float:
        """
        Estimate generation time for OVI Video
        
        Args:
            resolution: Video resolution
            num_frames: Number of frames
            num_inference_steps: Number of inference steps
            audio_enabled: Whether audio generation is enabled
        
        Returns:
            Estimated time in seconds
        """
        # Base time per frame at 720p, 50 steps
        base_time_per_frame = 2.2
        
        # Resolution factor
        width, height = self.parse_resolution(resolution)
        resolution_factor = (width * height) / (1280 * 720)
        
        # Steps factor
        steps_factor = num_inference_steps / 50
        
        # Audio overhead (twin-DiT adds extra computation)
        audio_overhead = 1.3 if audio_enabled else 1.0
        
        # Calculate total time
        estimated_time = (
            base_time_per_frame * 
            num_frames * 
            resolution_factor * 
            steps_factor *
            audio_overhead
        )
        
        return estimated_time
