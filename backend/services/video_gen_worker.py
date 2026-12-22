"""
Video generation worker
Processes jobs from the queue using appropriate model services
"""

import asyncio
import inspect
import logging
from typing import Dict, Any, Optional
from datetime import datetime

from services.video_gen_queue import get_video_gen_queue, JobStatus
from services.video_gen_base import VideoGenException, ModelNotInstalledException, GPUNotAvailableException
from services.ltx_studio_service import LTXStudioService
from services.wan_service import WANService
from services.skyreels_service import SkyReelsService
from services.framepack_service import FramePackService
from services.lucy_edit_service import LucyEditService
from services.unianimate_service import UniAnimateService
from services.holocine_service import HoloCineService
from services.ovi_video_service import OVIVideoService
from services.stable_video_infinite_service import StableVideoInfiniteService
from services.mocha_service import MoChaService
from services.lynx_service import LynxService

logger = logging.getLogger(__name__)

def _run_service(service, params):
    """Services answer in two ways: (path, metadata), or an async call that gives a dict with video_path. Always returns the first."""
    out = service.generate(**params)
    if inspect.iscoroutine(out):
        out = asyncio.run(out)
    if isinstance(out, dict):
        out = (out["video_path"], {k: v for k, v in out.items() if k != "video_path"})
    return out


class VideoGenWorker:
    """
    Worker that processes video generation jobs from the queue
    """
    
    def __init__(self):
        self.queue = get_video_gen_queue()
        self.is_running = False
        self.model_services: Dict[str, Any] = {}
        
        # Initialize model services
        self._init_services()
    
    def _init_services(self):
        """Initialize all 11 model services"""
        self.model_services = {
            "LTX Studio": LTXStudioService(),
            "WAN 2.2": WANService(),
            "SkyReels": SkyReelsService(),
            "FramePack": FramePackService(),
            "Lucy Edit": LucyEditService(),
            "UniAnimate-DiT": UniAnimateService(),
            "HoloCine": HoloCineService(),
            "OVI Video": OVIVideoService(),
            "Stable Video Infinite": StableVideoInfiniteService(),
            "MoCha": MoChaService(),
            "Lynx": LynxService(),
        }
        
        logger.info(f"Initialized {len(self.model_services)} model services")
    
    def get_service(self, model_name: str) -> Optional[Any]:
        """Get service for model"""
        return self.model_services.get(model_name)
    
    async def process_job(self, job_id: str) -> bool:
        """
        Process a single video generation job
        
        Args:
            job_id: Job ID to process
            
        Returns:
            True if successful, False otherwise
        """
        job = self.queue.get_job(job_id)
        if not job:
            logger.error(f"Job {job_id} not found")
            return False
        
        try:
            logger.info(f"Processing job {job_id} for model {job.model_name}")
            
            # Update status to processing
            await self.queue.update_job_status(job_id, JobStatus.PROCESSING, progress=0.0)
            
            # Get service for model
            service = self.get_service(job.model_name)
            if not service:
                raise NotImplementedError(
                    f"Model {job.model_name} not yet implemented. "
                    "Currently only LTX Studio is available."
                )
            
            # Check service status
            service_info = service.get_service_info()
            if not service_info['gpu_available']:
                raise GPUNotAvailableException(service_info['gpu_message'])
            
            if not service_info['model_installed']:
                raise ModelNotInstalledException(service_info['model_path'])
            
            # Load model if not already loaded
            if not service.is_loaded:
                logger.info(f"Loading model {job.model_name}...")
                await self.queue.update_job_status(job_id, JobStatus.PROCESSING, progress=0.1)
                
                success = await asyncio.to_thread(service.load_model)
                if not success:
                    raise RuntimeError(f"Failed to load model {job.model_name}")
            
            # Update progress
            await self.queue.update_job_status(job_id, JobStatus.PROCESSING, progress=0.2)
            
            # Generate video
            logger.info(f"Generating video for job {job_id}...")
            # in a thread: the site must keep answering while a video is made
            output_path, metadata = await asyncio.to_thread(_run_service, service, job.parameters)
            if job.status == JobStatus.CANCELLED:
                return False
            
            # Update progress
            await self.queue.update_job_status(job_id, JobStatus.PROCESSING, progress=0.9)
            
            # TODO: Generate thumbnail
            thumbnail_path = None
            
            # Mark as completed
            await self.queue.update_job_status(
                job_id,
                JobStatus.COMPLETED,
                progress=1.0,
                output_path=output_path,
                thumbnail_path=thumbnail_path,
                metadata=metadata
            )
            
            logger.info(f"Job {job_id} completed successfully: {output_path}")
            return True
            
        except ModelNotInstalledException as e:
            error_msg = f"Model not installed: {str(e)}"
            logger.error(error_msg)
            await self.queue.update_job_status(
                job_id,
                JobStatus.FAILED,
                error_message=error_msg
            )
            return False
            
        except GPUNotAvailableException as e:
            error_msg = f"GPU not available: {str(e)}"
            logger.error(error_msg)
            await self.queue.update_job_status(
                job_id,
                JobStatus.FAILED,
                error_message=error_msg
            )
            return False
            
        except NotImplementedError as e:
            error_msg = str(e)
            logger.error(error_msg)
            await self.queue.update_job_status(
                job_id,
                JobStatus.FAILED,
                error_message=error_msg
            )
            return False
            
        except Exception as e:
            error_msg = f"Generation failed: {str(e)}"
            logger.error(f"Job {job_id} failed: {e}", exc_info=True)
            await self.queue.update_job_status(
                job_id,
                JobStatus.FAILED,
                error_message=error_msg
            )
            return False
    
    async def run(self):
        """
        Run worker loop
        Continuously processes jobs from the queue
        """
        self.is_running = True
        logger.info("Video generation worker started")
        
        while self.is_running:
            try:
                # Get next job from queue (with timeout)
                job_id = await self.queue.get_next_job()
                
                if job_id:
                    # Process job
                    await self.process_job(job_id)
                else:
                    # No job available, wait a bit
                    await asyncio.sleep(1)
                    
            except Exception as e:
                logger.error(f"Worker error: {e}", exc_info=True)
                await asyncio.sleep(5)  # Wait before retrying
        
        logger.info("Video generation worker stopped")
    
    async def stop(self):
        """Stop worker"""
        logger.info("Stopping video generation worker...")
        self.is_running = False
        
        # Unload all models to free memory
        for service in self.model_services.values():
            try:
                service.unload_model()
            except Exception as e:
                logger.error(f"Error unloading model: {e}")


# Global worker instance
_worker_instance: Optional[VideoGenWorker] = None
_worker_task: Optional[asyncio.Task] = None

async def start_worker():
    """Start the global video generation worker"""
    global _worker_instance, _worker_task
    
    if _worker_instance is None:
        _worker_instance = VideoGenWorker()
    
    if _worker_task is None or _worker_task.done():
        _worker_task = asyncio.create_task(_worker_instance.run())
        logger.info("Video generation worker task created")

async def stop_worker():
    """Stop the global video generation worker"""
    global _worker_instance, _worker_task
    
    if _worker_instance:
        await _worker_instance.stop()
    
    if _worker_task:
        await _worker_task
        _worker_task = None

def get_worker() -> Optional[VideoGenWorker]:
    """Get global worker instance"""
    return _worker_instance
