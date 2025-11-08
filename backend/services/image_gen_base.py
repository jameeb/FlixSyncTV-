"""
Base service for image generation models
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
from PIL import Image

logger = logging.getLogger(__name__)

class ImageGenException(Exception):
    """Custom exception for image generation errors"""
    pass

class ModelNotInstalledException(ImageGenException):
    """Raised when model files are not found"""
    pass

class GPUNotAvailableException(ImageGenException):
    """Raised when GPU is not available or ROCm is not installed"""
    pass

class ImageGenBaseService(ABC):
    """
    Base class for all image generation services
    Provides common functionality for GPU management, model loading, and inference
    """
    
    def __init__(
        self,
        model_name: str,
        model_path: Optional[str] = None,
        device: Optional[str] = None
    ):
        self.model_name = model_name
        self.model_path = model_path or os.environ.get('IMAGE_GEN_MODELS_PATH', '/app/models/images')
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
                    import subprocess
                    rocm_check = subprocess.run(['rocminfo'], capture_output=True, text=True, timeout=2)
                    if rocm_check.returncode == 0:
                        is_amd_rocm = True
                        logger.info(f"AMD GPU detected with ROCm: {device_name} (count: {device_count})")
                except:
                    logger.info(f"GPU detected: {device_name} (count: {device_count})")
                
                if is_amd_rocm:
                    logger.info("✓ Open-source ROCm stack detected for PictureMe")
                
                return "cuda:0"
            else:
                logger.warning("No AMD GPU detected, falling back to CPU")
                return "cpu"
        except Exception as e:
            logger.error(f"Error detecting device: {e}")
            return "cpu"
    
    def check_gpu_available(self) -> Tuple[bool, str]:
        """
        Check if AMD GPU with ROCm is available
        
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
                    rocm_status = " (ROCm ✓)"
            except:
                pass
            
            return True, f"AMD GPU: {device_name} with {total_memory:.2f}GB VRAM{rocm_status}"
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
        """Get current GPU memory usage"""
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
        Generate image with given parameters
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
    
    def generate_output_filename(self, extension: str = "png") -> str:
        """
        Generate unique output filename
        
        Args:
            extension: File extension without dot
            
        Returns:
            Full path to output file
        """
        output_dir = Path("/mnt/encrypted_data/image_outputs")
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        filename = f"{self.model_name.lower().replace(' ', '_')}_{timestamp}_{unique_id}.{extension}"
        
        return str(output_dir / filename)
    
    def save_image(self, image: Image.Image, output_path: str) -> bool:
        """
        Save PIL Image to file
        
        Args:
            image: PIL Image object
            output_path: Path to save image
            
        Returns:
            True if successful
        """
        try:
            image.save(output_path, quality=95, optimize=True)
            logger.info(f"Image saved: {output_path}")
            return True
        except Exception as e:
            logger.error(f"Error saving image: {e}")
            return False
    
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
