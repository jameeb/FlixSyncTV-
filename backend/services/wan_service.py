"""
WAN 2.2 video generation service
Includes audio-driven variant (WAN S2V)
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image
import requests
from io import BytesIO

from services.video_gen_base import VideoGenBaseService, ModelNotInstalledException, VideoOutputHandler

logger = logging.getLogger(__name__)

class WANService(VideoGenBaseService):
    """
    WAN 2.2 video generation service with Mixture-of-Experts architecture
    Supports text-to-video, image-to-video, and audio-driven generation
    """
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("WAN 2.2", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load WAN 2.2 model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading WAN 2.2 model from {model_path_or_msg}")
            
            # Import DiffSynth-Studio for WAN 2.2
            try:
                from diffsynth import ModelManager, WanVideoPipeline
            except ImportError:
                # Fallback to diffusers if DiffSynth not available
                logger.warning("DiffSynth-Studio not found, using diffusers")
                from diffusers import DiffusionPipeline
                
                self.pipeline = DiffusionPipeline.from_pretrained(
                    model_path_or_msg,
                    torch_dtype=torch.float16 if self.device != "cpu" else torch.float32,
                    variant="fp16" if self.device != "cpu" else None
                )
                self.pipeline = self.pipeline.to(self.device)
                self.is_loaded = True
                logger.info("WAN 2.2 model loaded with diffusers")
                return True
            
            # Load with DiffSynth-Studio (preferred)
            model_manager = ModelManager()
            model_manager.load_model(model_path_or_msg)
            
            self.pipeline = WanVideoPipeline.from_model_manager(
                model_manager,
                torch_dtype=torch.float16 if self.device != "cpu" else torch.float32
            )
            
            # Enable memory optimizations
            if self.device != "cpu":
                try:
                    self.pipeline.enable_attention_slicing()
                    logger.info("Attention slicing enabled")
                except Exception as e:
                    logger.warning(f"Could not enable attention slicing: {e}")
            
            self.is_loaded = True
            logger.info("WAN 2.2 model loaded successfully with DiffSynth-Studio")
            return True
            
        except Exception as e:
            logger.error(f"Error loading WAN 2.2 model: {e}")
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
    
    def _load_audio(self, audio_url: str) -> str:
        """
        Load audio file from URL or return local path
        
        Args:
            audio_url: URL or path to audio file
            
        Returns:
            Path to audio file
        """
        import tempfile
        
        try:
            if audio_url.startswith('http://') or audio_url.startswith('https://'):
                response = requests.get(audio_url, timeout=30)
                response.raise_for_status()
                
                # Save to temp file
                temp_file = tempfile.NamedTemporaryFile(delete=False, suffix='.mp3')
                temp_file.write(response.content)
                temp_file.close()
                
                return temp_file.name
            else:
                return audio_url
        except Exception as e:
            raise ValueError(f"Error loading audio from {audio_url}: {e}")
    
    def generate(
        self,
        prompt: str,
        negative_prompt: str = "static, low quality, blurry",
        image_url: Optional[str] = None,
        end_image_url: Optional[str] = None,
        num_frames: int = 128,
        resolution: str = "720p",
        fps: int = 24,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 25,
        audio_driven: bool = False,
        audio_url: Optional[str] = None,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate video using WAN 2.2
        
        Args:
            prompt: Text description of desired video
            negative_prompt: What to avoid in generation
            image_url: Optional starting image
            end_image_url: Optional ending image for interpolation
            num_frames: Number of frames to generate
            resolution: Output resolution
            fps: Frames per second
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            audio_driven: Whether to use audio-driven generation (WAN S2V)
            audio_url: Audio file URL (required if audio_driven=True)
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        if audio_driven and not audio_url:
            raise ValueError("audio_url is required when audio_driven=True")
        
        try:
            # Validate parameters
            params = self.validate_common_params(
                resolution, fps, num_frames, guidance_scale, num_inference_steps
            )
            
            generation_type = "text-to-video"
            if audio_driven:
                generation_type = "audio-driven (WAN S2V)"
                logger.info(f"Generating audio-driven video with WAN S2V: {prompt[:50]}...")
            elif image_url:
                generation_type = "image-to-video"
                logger.info(f"Generating video from image with WAN 2.2: {prompt[:50]}...")
            else:
                logger.info(f"Generating video with WAN 2.2: {prompt[:50]}...")
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Load initial image if provided
            init_image = None
            if image_url:
                init_image = self._load_image(image_url)
                logger.info("Loaded initial image")
            
            # Load end image if provided
            end_image = None
            if end_image_url:
                end_image = self._load_image(end_image_url)
                logger.info("Loaded end image for interpolation")
            
            # Load audio if audio-driven
            audio_path = None
            if audio_driven:
                audio_path = self._load_audio(audio_url)
                logger.info(f"Loaded audio file: {audio_path}")
            
            # Generate video frames
            if audio_driven:
                # Audio-driven generation (WAN S2V variant)
                result = self.pipeline(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    audio_path=audio_path,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
                    num_inference_steps=num_inference_steps,
                    generator=generator
                )
            elif init_image and end_image:
                # Image-to-image interpolation
                result = self.pipeline(
                    prompt=prompt,
                    negative_prompt=negative_prompt,
                    image=init_image,
                    end_image=end_image,
                    num_frames=num_frames,
                    height=params['height'],
                    width=params['width'],
                    guidance_scale=guidance_scale,
                    num_inference_steps=num_inference_steps,
                    generator=generator
                )
            elif init_image:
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
                "model": "WAN 2.2",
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
                "generation_type": generation_type,
                "audio_driven": audio_driven,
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
        num_inference_steps: int,
        audio_driven: bool = False
    ) -> float:
        """
        Estimate generation time in seconds
        
        Args:
            resolution: Output resolution
            num_frames: Number of frames
            num_inference_steps: Inference steps
            audio_driven: Whether using audio-driven generation
            
        Returns:
            Estimated time in seconds
        """
        # Base time per frame - WAN 2.2 is slightly slower due to MoE
        base_time_per_frame = 1.0  # ~1.0s per frame on RX 7900 XTX
        
        # Audio-driven adds processing time
        if audio_driven:
            base_time_per_frame *= 1.2
        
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
        estimated_time += 15
        
        return round(estimated_time, 1)
