"""
Nano-Banana (Qwen) image generation service
Lightweight and fast image generation
"""

import logging
import torch
from typing import Tuple, Dict, Any, Optional
from PIL import Image

from services.image_gen_base import ImageGenBaseService, ModelNotInstalledException

logger = logging.getLogger(__name__)

class NanoBananaService(ImageGenBaseService):
    """
    Nano-Banana (Qwen) image generation service
    Lightweight, fast, and efficient image generation
    """
    
    def __init__(self, model_path: Optional[str] = None, device: Optional[str] = None):
        super().__init__("Nano-Banana", model_path, device)
        self.pipeline = None
    
    def load_model(self) -> bool:
        """
        Load Nano-Banana model
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Check if model is installed
            is_installed, model_path_or_msg = self.check_model_installed()
            if not is_installed:
                raise ModelNotInstalledException(model_path_or_msg)
            
            logger.info(f"Loading Nano-Banana model from {model_path_or_msg}")
            
            # Import diffusers pipeline
            try:
                from diffusers import DiffusionPipeline
            except ImportError:
                raise ImportError(
                    "diffusers library not found. Install with: "
                    "pip install diffusers transformers"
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
            logger.info("Nano-Banana model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error loading Nano-Banana model: {e}")
            self.is_loaded = False
            return False
    
    def generate(
        self,
        prompt: str,
        negative_prompt: str = "low quality, blurry, distorted",
        width: int = 1024,
        height: int = 1024,
        guidance_scale: float = 7.5,
        num_inference_steps: int = 20,
        seed: Optional[int] = None,
        **kwargs
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Generate image using Nano-Banana
        
        Args:
            prompt: Text description of desired image
            negative_prompt: What to avoid in generation
            width: Image width
            height: Image height
            guidance_scale: Classifier-free guidance scale
            num_inference_steps: Number of denoising steps
            seed: Random seed for reproducibility
            
        Returns:
            Tuple of (output_path, metadata)
        """
        if not self.is_loaded:
            raise RuntimeError("Model not loaded. Call load_model() first.")
        
        try:
            logger.info(f"Generating image with Nano-Banana: {prompt[:50]}...")
            
            # Set seed if provided
            generator = None
            if seed is not None:
                generator = torch.Generator(device=self.device).manual_seed(seed)
            
            # Generate image
            result = self.pipeline(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                guidance_scale=guidance_scale,
                num_inference_steps=num_inference_steps,
                generator=generator
            )
            
            # Get generated image
            image = result.images[0]
            
            # Save to file
            output_path = self.generate_output_filename("png")
            success = self.save_image(image, output_path)
            
            if not success:
                raise RuntimeError("Failed to save image file")
            
            # Prepare metadata
            metadata = {
                "model": "Nano-Banana (Qwen)",
                "prompt": prompt,
                "negative_prompt": negative_prompt,
                "width": width,
                "height": height,
                "guidance_scale": guidance_scale,
                "num_inference_steps": num_inference_steps,
                "seed": seed
            }
            
            logger.info(f"Image generated successfully: {output_path}")
            return output_path, metadata
            
        except Exception as e:
            logger.error(f"Error generating image: {e}")
            raise
    
    def estimate_generation_time(
        self,
        width: int,
        height: int,
        num_inference_steps: int
    ) -> float:
        """
        Estimate generation time in seconds
        
        Args:
            width: Image width
            height: Image height
            num_inference_steps: Inference steps
            
        Returns:
            Estimated time in seconds
        """
        # Nano-Banana is lightweight and fast
        base_time = 3.0  # Base time in seconds
        
        # Resolution multiplier
        megapixels = (width * height) / 1000000
        resolution_factor = megapixels / 1.0  # Normalize to 1MP
        
        # Steps multiplier
        steps_multiplier = num_inference_steps / 20.0
        
        estimated_time = base_time * resolution_factor * steps_multiplier
        
        return round(estimated_time, 1)
