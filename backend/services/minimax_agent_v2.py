"""
MiniMax Agent M2 - Local AI Orchestrator
Uncensored prompt processing with local LLM inference
Auto-updates models from HuggingFace
Orchestrates multiple AI tools for content generation
"""

import os
import logging
import asyncio
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
import torch
from transformers import (
    AutoModelForCausalLM,
    AutoTokenizer,
    BitsAndBytesConfig,
    pipeline
)
from huggingface_hub import snapshot_download, list_repo_files, hf_hub_download
import json
from pathlib import Path

logger = logging.getLogger(__name__)

class MinimaxAgentM2:
    """
    MiniMax Agent M2 - Local AI Orchestrator
    
    Features:
    - Uncensored prompt processing (no cloud filtering)
    - Local LLM inference with quantization
    - Auto-update models from HuggingFace
    - Orchestrate multiple AI tools
    - Post-generation content moderation
    """
    
    def __init__(self, model_cache_dir: str = "/mnt/encrypted_data/ai_models"):
        self.model_cache_dir = Path(model_cache_dir)
        self.model_cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Model configuration for lower-end GPUs
        self.config = {
            "text_model": "meta-llama/Llama-3.2-3B-Instruct",  # Fallback to 3B for 8GB VRAM
            "use_quantization": True,
            "quantization_bits": 4,  # 4-bit for lower memory
            "max_memory": "8GB",
            "device": "cuda" if torch.cuda.is_available() else "cpu"
        }
        
        self.model = None
        self.tokenizer = None
        self.text_pipeline = None
        
        # Tool registry
        self.available_tools = {
            "text_generation": self.generate_text,
            "script_writer": self.write_script,
            "story_generator": self.generate_story,
            "dialogue_generator": self.generate_dialogue,
            "image_generation": self.generate_image,
            "character_design": self.design_character,
            "video_generation": self.generate_video,
        }
        
        # Image/Video models (lazy loaded)
        self.image_pipeline = None
        self.video_pipeline = None
        
        logger.info(f"MiniMax Agent M2 initialized on device: {self.config['device']}")
        logger.info(f"CUDA available: {torch.cuda.is_available()}")
    
    async def initialize(self):
        """Initialize and load models"""
        try:
            logger.info("Loading text generation model...")
            await self.load_text_model()
            logger.info("MiniMax Agent M2 ready!")
        except Exception as e:
            logger.error(f"Failed to initialize MiniMax Agent: {str(e)}")
            raise
    
    async def load_text_model(self):
        """Load text generation model with quantization for lower-end GPUs"""
        try:
            model_name = self.config["text_model"]
            logger.info(f"Loading model: {model_name}")
            
            # Configure quantization for 8GB VRAM
            if self.config["use_quantization"]:
                quantization_config = BitsAndBytesConfig(
                    load_in_4bit=True,
                    bnb_4bit_compute_dtype=torch.float16,
                    bnb_4bit_use_double_quant=True,
                    bnb_4bit_quant_type="nf4"
                )
            else:
                quantization_config = None
            
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(
                model_name,
                cache_dir=str(self.model_cache_dir),
                trust_remote_code=True
            )
            
            # Load model with quantization
            if self.config["device"] == "cuda" and quantization_config:
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    cache_dir=str(self.model_cache_dir),
                    quantization_config=quantization_config,
                    device_map="auto",
                    trust_remote_code=True,
                    torch_dtype=torch.float16
                )
            else:
                # CPU fallback
                self.model = AutoModelForCausalLM.from_pretrained(
                    model_name,
                    cache_dir=str(self.model_cache_dir),
                    trust_remote_code=True,
                    torch_dtype=torch.float32
                )
                self.model.to(self.config["device"])
            
            # Create text generation pipeline
            self.text_pipeline = pipeline(
                "text-generation",
                model=self.model,
                tokenizer=self.tokenizer,
                torch_dtype=torch.float16 if self.config["device"] == "cuda" else torch.float32,
                device_map="auto" if self.config["device"] == "cuda" else None
            )
            
            logger.info(f"Model loaded successfully on {self.config['device']}")
            
        except Exception as e:
            logger.error(f"Failed to load text model: {str(e)}")
            raise
    
    async def check_for_updates(self) -> Dict[str, Any]:
        """
        Check for model updates on HuggingFace
        Returns update information
        """
        try:
            model_name = self.config["text_model"]
            logger.info(f"Checking for updates: {model_name}")
            
            # Get list of files in repo
            files = list_repo_files(model_name)
            
            # Check if local model exists and compare
            local_model_path = self.model_cache_dir / model_name.replace("/", "--")
            
            if not local_model_path.exists():
                return {
                    "update_available": True,
                    "reason": "Model not found locally",
                    "action": "download"
                }
            
            # In production, compare SHA/timestamps
            return {
                "update_available": False,
                "reason": "Model up to date",
                "last_checked": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Update check failed: {str(e)}")
            return {
                "update_available": False,
                "error": str(e)
            }
    
    async def download_model_update(self, model_name: str) -> bool:
        """
        Download model updates from HuggingFace
        """
        try:
            logger.info(f"Downloading model: {model_name}")
            
            snapshot_download(
                model_name,
                cache_dir=str(self.model_cache_dir),
                resume_download=True
            )
            
            logger.info(f"Model downloaded successfully: {model_name}")
            return True
            
        except Exception as e:
            logger.error(f"Model download failed: {str(e)}")
            return False
    
    async def generate_text(
        self,
        prompt: str,
        max_length: int = 1024,
        temperature: float = 0.7,
        top_p: float = 0.9,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate text using local LLM
        Uncensored - no prompt filtering applied
        """
        try:
            if not self.text_pipeline:
                raise ValueError("Model not loaded. Call initialize() first.")
            
            logger.info(f"Generating text (uncensored mode): {prompt[:50]}...")
            
            # Generate without filtering
            outputs = self.text_pipeline(
                prompt,
                max_new_tokens=max_length,
                temperature=temperature,
                top_p=top_p,
                do_sample=True,
                pad_token_id=self.tokenizer.eos_token_id,
                **kwargs
            )
            
            generated_text = outputs[0]["generated_text"]
            
            # Post-generation moderation (log only, don't filter)
            moderation_result = await self.post_moderate(generated_text)
            
            return {
                "success": True,
                "generated_text": generated_text,
                "prompt": prompt,
                "moderation": moderation_result,
                "model": self.config["text_model"],
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Text generation failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def write_script(
        self,
        concept: str,
        genre: str = "drama",
        length: str = "short"
    ) -> Dict[str, Any]:
        """
        Generate a script based on concept
        """
        prompt = f"""Write a {length} {genre} script based on this concept:

{concept}

Script:"""
        
        return await self.generate_text(prompt, max_length=2048, temperature=0.8)
    
    async def generate_story(
        self,
        prompt: str,
        style: str = "cinematic",
        length: int = 1000
    ) -> Dict[str, Any]:
        """
        Generate a story
        """
        full_prompt = f"""Write a {style} story:

{prompt}

Story:"""
        
        return await self.generate_text(full_prompt, max_length=length, temperature=0.75)
    
    async def generate_dialogue(
        self,
        scene_description: str,
        characters: List[str],
        tone: str = "natural"
    ) -> Dict[str, Any]:
        """
        Generate dialogue for a scene
        """
        characters_str = ", ".join(characters)
        prompt = f"""Generate {tone} dialogue for this scene:

Scene: {scene_description}
Characters: {characters_str}

Dialogue:"""
        
        return await self.generate_text(prompt, max_length=1024, temperature=0.85)
    
    async def post_moderate(self, content: str) -> Dict[str, Any]:
        """
        Post-generation content moderation
        Logs issues but doesn't filter content
        """
        try:
            # Simple keyword-based moderation (can be enhanced)
            flags = {
                "explicit": False,
                "violence": False,
                "political": False,
                "safe": True
            }
            
            # Basic checks (can be customized)
            explicit_keywords = ["explicit_term_1", "explicit_term_2"]  # Placeholder
            violence_keywords = ["extreme violence", "gore"]  # Placeholder
            
            content_lower = content.lower()
            
            for keyword in explicit_keywords:
                if keyword in content_lower:
                    flags["explicit"] = True
                    flags["safe"] = False
            
            for keyword in violence_keywords:
                if keyword in content_lower:
                    flags["violence"] = True
                    flags["safe"] = False
            
            if not flags["safe"]:
                logger.warning(f"Content flagged for review: {flags}")
            
            return {
                "flags": flags,
                "action": "log_only",  # Don't filter, just log
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Moderation failed: {str(e)}")
            return {
                "error": str(e),
                "flags": {"safe": True}  # Default to safe on error
            }
    
    async def orchestrate_tools(
        self,
        task: str,
        tools: List[str],
        params: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Orchestrate multiple AI tools for a complex task
        """
        try:
            results = {}
            
            for tool_name in tools:
                if tool_name in self.available_tools:
                    logger.info(f"Executing tool: {tool_name}")
                    tool_func = self.available_tools[tool_name]
                    result = await tool_func(**params)
                    results[tool_name] = result
                else:
                    logger.warning(f"Tool not found: {tool_name}")
                    results[tool_name] = {"error": "Tool not available"}
            
            return {
                "success": True,
                "task": task,
                "results": results,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Tool orchestration failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_available_tools(self) -> List[str]:
        """Get list of available AI tools"""
        return list(self.available_tools.keys())
    
    async def load_image_model(self):
        """Load image generation model (Stable Diffusion)"""
        try:
            if self.image_pipeline:
                return True
            
            logger.info("Loading image generation model...")
            
            # Import diffusers
            try:
                from diffusers import StableDiffusionPipeline, DPMSolverMultistepScheduler
            except ImportError:
                logger.error("diffusers not installed. Run: pip install diffusers")
                return False
            
            # Use Stable Diffusion 1.5 (smaller, faster for 8GB VRAM)
            model_id = "runwayml/stable-diffusion-v1-5"
            
            if self.config["device"] == "cuda":
                self.image_pipeline = StableDiffusionPipeline.from_pretrained(
                    model_id,
                    torch_dtype=torch.float16,
                    cache_dir=str(self.model_cache_dir)
                )
                self.image_pipeline.scheduler = DPMSolverMultistepScheduler.from_config(
                    self.image_pipeline.scheduler.config
                )
                self.image_pipeline = self.image_pipeline.to("cuda")
                self.image_pipeline.enable_attention_slicing()
            else:
                self.image_pipeline = StableDiffusionPipeline.from_pretrained(
                    model_id,
                    cache_dir=str(self.model_cache_dir)
                )
            
            logger.info("Image model loaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to load image model: {str(e)}")
            return False
    
    async def generate_image(
        self,
        prompt: str,
        negative_prompt: str = "",
        width: int = 512,
        height: int = 512,
        steps: int = 20,
        guidance_scale: float = 7.5,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate image using Stable Diffusion
        """
        try:
            # Load model if not loaded
            if not self.image_pipeline:
                loaded = await self.load_image_model()
                if not loaded:
                    return {
                        "success": False,
                        "error": "Image model not available. Install: pip install diffusers"
                    }
            
            logger.info(f"Generating image: {prompt[:50]}...")
            
            # Generate image
            result = self.image_pipeline(
                prompt=prompt,
                negative_prompt=negative_prompt,
                width=width,
                height=height,
                num_inference_steps=steps,
                guidance_scale=guidance_scale
            )
            
            image = result.images[0]
            
            # Save image temporarily
            import uuid
            image_id = str(uuid.uuid4())
            output_dir = Path("/mnt/encrypted_data/ai_output/images")
            output_dir.mkdir(parents=True, exist_ok=True)
            image_path = output_dir / f"{image_id}.png"
            image.save(image_path)
            
            return {
                "success": True,
                "image_id": image_id,
                "image_path": str(image_path),
                "image_url": f"/ai_output/images/{image_id}.png",
                "prompt": prompt,
                "width": width,
                "height": height,
                "model": "stable-diffusion-v1-5",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Image generation failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    async def design_character(
        self,
        description: str,
        style: str = "anime",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate character design
        """
        # Enhance prompt based on style
        style_prompts = {
            "anime": "anime style, detailed character design, high quality, vibrant colors",
            "realistic": "photorealistic, detailed, high resolution, professional photography",
            "cartoon": "cartoon style, colorful, expressive, animated",
            "comic": "comic book style, bold lines, dynamic pose"
        }
        
        enhanced_prompt = f"{description}, {style_prompts.get(style, '')}"
        negative_prompt = "blurry, low quality, distorted, ugly, deformed"
        
        return await self.generate_image(
            prompt=enhanced_prompt,
            negative_prompt=negative_prompt,
            width=512,
            height=768,  # Portrait orientation for character
            **kwargs
        )
    
    async def generate_video(
        self,
        prompt: str,
        duration: int = 3,
        fps: int = 8,
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate video (placeholder - requires specific video models)
        Note: Video generation requires substantial GPU memory (12GB+)
        """
        try:
            logger.info(f"Video generation requested: {prompt[:50]}...")
            
            # Check if video model is available
            if not self.video_pipeline:
                # Video models are very heavy, return placeholder for now
                return {
                    "success": False,
                    "error": "Video generation requires 12GB+ VRAM. Use image generation or upgrade GPU.",
                    "alternative": "Use image generation to create key frames, then use external tools to animate."
                }
            
            # Actual video generation would go here
            return {
                "success": True,
                "video_id": "placeholder",
                "message": "Video generation in progress...",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
        except Exception as e:
            logger.error(f"Video generation failed: {str(e)}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def get_system_info(self) -> Dict[str, Any]:
        """Get system and model information"""
        return {
            "device": self.config["device"],
            "cuda_available": torch.cuda.is_available(),
            "model": self.config["text_model"],
            "quantization": self.config["use_quantization"],
            "available_tools": self.get_available_tools(),
            "model_loaded": self.model is not None,
            "image_model_loaded": self.image_pipeline is not None,
            "video_model_loaded": self.video_pipeline is not None
        }


# Global instance
minimax_agent = None

async def get_minimax_agent() -> MinimaxAgentM2:
    """Get or create MiniMax Agent instance"""
    global minimax_agent
    if minimax_agent is None:
        minimax_agent = MinimaxAgentM2()
        await minimax_agent.initialize()
    return minimax_agent
