"""
Base service for video generation models
Handles GPU detection, model loading, and common operations
"""

import os
import logging
import torch
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
from abc import ABC, abstractmethod
from datetime import datetime
import uuid

logger = logging.getLogger(__name__)

class VideoGenException(Exception):
    """Custom exception for video generation errors"""
    pass

class ModelNotInstalledException(VideoGenException):
    """Raised when model files are not found"""
    pass

class GPUNotAvailableException(VideoGenException):
    """Raised when GPU is not available or ROCm is not installed"""
    pass

class VideoGenBaseService(ABC):
    """
    Base class for all video generation services
    Provides common functionality for GPU management, model loading, and inference
    """
    
    def __init__(
        self,
        model_name: str,
        model_path: Optional[str] = None,
        device: Optional[str] = None
    ):
        self.model_name = model_name
        self.model_path = model_path or os.environ.get('VIDEO_GEN_MODELS_PATH', '/app/models')
        self.device = device or self._detect_device()
        self.model = None
        self.is_loaded = False
        
        logger.info(f"Initializing {model_name} service on device: {self.device}")
    
    def _detect_device(self) -> str:
        """
        Detect available compute device (ROCm/AMD GPU or CPU)
        PyTorch with ROCm uses torch.cuda namespace for AMD GPUs
        """
        try:
            if torch.cuda.is_available():
                device_name = torch.cuda.get_device_name(0)
                device_count = torch.cuda.device_count()
                
                # Detect if using AMD GPU with ROCm
                is_amd_rocm = False
                try:
                    # ROCm-specific detection
                    import subprocess
                    rocm_check = subprocess.run(['rocminfo'], capture_output=True, text=True, timeout=2)
                    if rocm_check.returncode == 0:
                        is_amd_rocm = True
                        logger.info(f"AMD GPU detected with ROCm: {device_name} (count: {device_count})")
                except:
                    logger.info(f"GPU detected: {device_name} (count: {device_count})")
                
                if is_amd_rocm:
                    logger.info("✓ Open-source ROCm stack detected - Full control over drivers and updates")
                
                return "cuda:0"  # torch.cuda works with ROCm
            else:
                logger.warning("No GPU detected, falling back to CPU")
                logger.warning("For optimal performance, install AMD GPU with ROCm stack")
                return "cpu"
        except Exception as e:
            logger.error(f"Error detecting device: {e}")
            return "cpu"
    
    def check_gpu_available(self) -> Tuple[bool, str]:
        """
        Check if AMD GPU with ROCm is available and return status message
        
        Returns:
            Tuple of (is_available, message)
        """
        if not torch.cuda.is_available():
            return False, (
                "No AMD GPU detected. Install ROCm for open-source GPU acceleration. "
                "Supported: Radeon Pro W6800, MI250, RX 7900 XTX, and more."
            )
        
        try:
            device_name = torch.cuda.get_device_name(0)
            total_memory = torch.cuda.get_device_properties(0).total_memory / (1024**3)
            
            # Check if ROCm is being used
            rocm_status = ""
            try:
                import subprocess
                rocm_check = subprocess.run(['rocm-smi', '--showproductname'], 
                                          capture_output=True, text=True, timeout=2)
                if rocm_check.returncode == 0:
                    rocm_status = " (ROCm ✓ Open-Source Stack)"
            except:
                pass
            
            return True, f"AMD GPU available: {device_name} with {total_memory:.2f}GB VRAM{rocm_status}"
        except Exception as e:
            return False, f"Error checking GPU: {str(e)}"
    
    def check_model_installed(self) -> Tuple[bool, str]:
        """
        Check if model files exist
        
        Returns:
            Tuple of (is_installed, path_or_message)
        """
        model_dir = Path(self.model_path) / self.model_name.lower().replace(' ', '-')
        
        if not model_dir.exists():
            return False, f"Model directory not found: {model_dir}"
        
        # Check for common model file patterns
        model_files = list(model_dir.glob("*.safetensors")) + \
                     list(model_dir.glob("*.bin")) + \
                     list(model_dir.glob("*.pth")) + \
                     list(model_dir.glob("*.ckpt"))
        
        if not model_files:
            return False, f"No model files found in {model_dir}"
        
        return True, str(model_dir)
    
    def get_gpu_memory_info(self) -> Dict[str, Any]:
        """
        Get current GPU memory usage
        
        Returns:
            Dictionary with memory info
        """
        if not torch.cuda.is_available():
            return {
                "available": False,
                "message": "No GPU available"
            }
        
        try:
            device_props = torch.cuda.get_device_properties(0)
            total_memory = device_props.total_memory / (1024**3)
            allocated = torch.cuda.memory_allocated(0) / (1024**3)
            reserved = torch.cuda.memory_reserved(0) / (1024**3)
            free = total_memory - reserved
            
            return {
                "available": True,
                "device_name": torch.cuda.get_device_name(0),
                "total_gb": round(total_memory, 2),
                "allocated_gb": round(allocated, 2),
                "reserved_gb": round(reserved, 2),
                "free_gb": round(free, 2),
                "utilization_percent": round((reserved / total_memory) * 100, 2)
            }
        except Exception as e:
            return {
                "available": False,
                "error": str(e)
            }
    
    def clear_gpu_memory(self):
        """Clear GPU memory cache"""
        if torch.cuda.is_available():
            torch.cuda.empty_cache()
            logger.info("GPU memory cache cleared")
    
    @abstractmethod
    def load_model(self) -> bool:
        """
        Load the model into memory
        Must be implemented by subclasses
        
        Returns:
            True if successful, False otherwise
        """
        pass
    
    @abstractmethod
    def generate(self, **kwargs) -> Tuple[str, Dict[str, Any]]:
        """
        Generate video with given parameters
        Must be implemented by subclasses
        
        Returns:
            Tuple of (output_path, metadata)
        """
        pass
    
    def unload_model(self):
        """Unload model from memory"""
        if self.model is not None:
            del self.model
            self.model = None
            self.is_loaded = False
            self.clear_gpu_memory()
            logger.info(f"{self.model_name} model unloaded")
    
    def save_memory(self):
        """Turn on the memory savers this pipeline has; not every pipeline has both."""
        for part, name in ((self.model, "enable_attention_slicing"), (self.model, "enable_vae_tiling"), (getattr(self.model, "vae", None), "enable_tiling")):
            if callable(getattr(part, name, None)):
                getattr(part, name)()
                if name == "enable_vae_tiling":
                    break
    
    def save_video(self, frames, fps: int = 24, prefix: str = "video") -> str:
        """Write frames to a new video file and return its path."""
        path = self.generate_output_filename()
        path = os.path.join(os.path.dirname(path), f"{prefix}_{os.path.basename(path)}")
        if not VideoOutputHandler.save_frames_to_video(frames, path, fps=fps):
            raise VideoGenException("The video could not be saved")
        return path
    
    def generate_output_filename(self, extension: str = "mp4") -> str:
        """
        Generate unique output filename
        
        Args:
            extension: File extension without dot
            
        Returns:
            Full path to output file
        """
        output_dir = Path("/mnt/encrypted_data/video_outputs")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        filename = f"{self.model_name.lower().replace(' ', '_')}_{timestamp}_{unique_id}.{extension}"
        
        return str(output_dir / filename)
    
    def parse_resolution(self, resolution: str) -> Tuple[int, int]:
        """
        Parse resolution string to width and height
        
        Args:
            resolution: Resolution string like "720p", "1080p", etc.
            
        Returns:
            Tuple of (width, height)
        """
        resolution_map = {
            "480p": (854, 480),
            "720p": (1280, 720),
            "1080p": (1920, 1080),
            "4K": (3840, 2160)
        }
        
        if resolution not in resolution_map:
            raise ValueError(f"Unsupported resolution: {resolution}")
        
        return resolution_map[resolution]
    
    def validate_common_params(
        self,
        resolution: str,
        fps: int,
        num_frames: int,
        guidance_scale: float,
        num_steps: int
    ) -> Dict[str, Any]:
        """
        Validate and parse common generation parameters
        
        Returns:
            Dictionary with validated parameters including width and height
        """
        # Parse resolution
        width, height = self.parse_resolution(resolution)
        
        # Validate ranges
        if not 8 <= fps <= 60:
            raise ValueError(f"FPS must be between 8 and 60, got {fps}")
        
        if not 24 <= num_frames <= 600:
            raise ValueError(f"num_frames must be between 24 and 600, got {num_frames}")
        
        if not 1.0 <= guidance_scale <= 20.0:
            raise ValueError(f"guidance_scale must be between 1.0 and 20.0, got {guidance_scale}")
        
        if not 10 <= num_steps <= 100:
            raise ValueError(f"num_steps must be between 10 and 100, got {num_steps}")
        
        return {
            "width": width,
            "height": height,
            "fps": fps,
            "num_frames": num_frames,
            "guidance_scale": guidance_scale,
            "num_inference_steps": num_steps,
            "duration_seconds": round(num_frames / fps, 2)
        }
    
    def get_service_info(self) -> Dict[str, Any]:
        """
        Get service information and status
        
        Returns:
            Dictionary with service info
        """
        gpu_available, gpu_msg = self.check_gpu_available()
        model_installed, model_msg = self.check_model_installed()
        memory_info = self.get_gpu_memory_info()
        
        return {
            "model_name": self.model_name,
            "device": self.device,
            "is_loaded": self.is_loaded,
            "gpu_available": gpu_available,
            "gpu_message": gpu_msg,
            "model_installed": model_installed,
            "model_path": model_msg,
            "memory_info": memory_info
        }


class VideoOutputHandler:
    """
    Handles video output operations like saving, encoding, and format conversion
    """
    
    @staticmethod
    def save_frames_to_video(
        frames: list,
        output_path: str,
        fps: int = 24,
        codec: str = 'mp4v'
    ) -> bool:
        """
        Save list of frames to video file
        
        Args:
            frames: List of numpy arrays or PIL Images
            output_path: Path to save video
            fps: Frames per second
            codec: Video codec fourcc code
            
        Returns:
            True if successful
        """
        import cv2
        import numpy as np
        from PIL import Image
        
        try:
            if len(frames) == 0:
                raise ValueError("No frames to save")
            
            # Convert first frame to get dimensions
            first_frame = frames[0]
            if isinstance(first_frame, Image.Image):
                first_frame = np.array(first_frame)
            
            height, width = first_frame.shape[:2]
            
            # Initialize video writer
            fourcc = cv2.VideoWriter_fourcc(*codec)
            out = cv2.VideoWriter(output_path, fourcc, fps, (width, height))
            
            if not out.isOpened():
                raise RuntimeError(f"Failed to open video writer for {output_path}")
            
            # Write frames
            for frame in frames:
                if isinstance(frame, Image.Image):
                    frame = np.array(frame)
                
                # Ensure frame is uint8
                if frame.dtype != np.uint8:
                    frame = (frame * 255).astype(np.uint8)
                
                # Convert RGB to BGR for OpenCV
                if len(frame.shape) == 3 and frame.shape[2] == 3:
                    frame = cv2.cvtColor(frame, cv2.COLOR_RGB2BGR)
                
                out.write(frame)
            
            out.release()
            logger.info(f"Video saved: {output_path} ({len(frames)} frames @ {fps} fps)")
            return True
            
        except Exception as e:
            logger.error(f"Error saving video: {e}")
            return False
    
    @staticmethod
    def get_video_info(video_path: str) -> Dict[str, Any]:
        """
        Get information about a video file
        
        Args:
            video_path: Path to video file
            
        Returns:
            Dictionary with video info
        """
        import cv2
        
        try:
            cap = cv2.VideoCapture(video_path)
            
            if not cap.isOpened():
                return {"error": "Failed to open video file"}
            
            info = {
                "path": video_path,
                "frame_count": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
                "fps": cap.get(cv2.CAP_PROP_FPS),
                "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)),
                "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)),
                "duration_seconds": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) / cap.get(cv2.CAP_PROP_FPS)
            }
            
            cap.release()
            return info
            
        except Exception as e:
            return {"error": str(e)}
