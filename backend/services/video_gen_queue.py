"""
Job queue management for video generation
Handles job queuing, status tracking, and progress updates
"""

import asyncio
import json
import logging
import os
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from enum import Enum
from dataclasses import dataclass, asdict
from pathlib import Path
import uuid

logger = logging.getLogger(__name__)

class JobStatus(str, Enum):
    """Job status enum"""
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

@dataclass
class VideoGenerationJob:
    """Video generation job data"""
    job_id: str
    model_name: str
    status: JobStatus
    parameters: Dict[str, Any]
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    progress: float = 0.0
    output_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    error_message: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        data = asdict(self)
        # Convert datetime objects to ISO strings
        for key in ['created_at', 'started_at', 'completed_at']:
            if data[key]:
                data[key] = data[key].isoformat()
        data['status'] = self.status.value
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'VideoGenerationJob':
        """Create from dictionary"""
        # Convert ISO strings back to datetime
        for key in ['created_at', 'started_at', 'completed_at']:
            if data.get(key):
                data[key] = datetime.fromisoformat(data[key])
        data['status'] = JobStatus(data['status'])
        return cls(**data)


class VideoGenQueue:
    """
    In-memory job queue with file-based persistence
    In production, this would use Redis or similar
    """
    
    def __init__(self, storage_path: str = "/mnt/encrypted_data/video_gen_jobs"):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        # In-memory storage
        self.jobs: Dict[str, VideoGenerationJob] = {}
        self.queue: asyncio.Queue = asyncio.Queue()
        
        # Load existing jobs from disk
        self._load_jobs()
        
        logger.info(f"VideoGenQueue initialized with {len(self.jobs)} jobs")
    
    def _get_job_file_path(self, job_id: str) -> Path:
        """Get file path for job data"""
        return self.storage_path / f"{job_id}.json"
    
    def _save_job(self, job: VideoGenerationJob):
        """Save job to disk"""
        try:
            file_path = self._get_job_file_path(job.job_id)
            tmp = file_path.with_suffix('.json.tmp')  # a crash mid-write must not leave a broken job file
            with open(tmp, 'w') as f:
                json.dump(job.to_dict(), f, indent=2)
            os.replace(tmp, file_path)
        except Exception as e:
            logger.error(f"Error saving job {job.job_id}: {e}")
    
    def _load_jobs(self):
        """Load jobs from disk"""
        try:
            for job_file in self.storage_path.glob("*.json"):
                try:
                    with open(job_file, 'r') as f:
                        data = json.load(f)
                        job = VideoGenerationJob.from_dict(data)
                        self.jobs[job.job_id] = job
                except Exception as e:
                    logger.error(f"Error loading job from {job_file}: {e}")
        except Exception as e:
            logger.error(f"Error loading jobs: {e}")
        self._recover()

    def _recover(self):
        """After a restart: waiting jobs go back in line in order; a job that was mid-render is failed, not left 'processing'."""
        for job in sorted(self.jobs.values(), key=lambda j: j.created_at):
            if job.status == JobStatus.QUEUED:
                self.queue.put_nowait(job.job_id)
            elif job.status == JobStatus.PROCESSING:
                job.status = JobStatus.FAILED
                job.error_message = "The server restarted while this video was being made. Nothing was charged; start it again."
                job.completed_at = datetime.now(timezone.utc)
                self._save_job(job)
    
    async def create_job(
        self,
        model_name: str,
        parameters: Dict[str, Any]
    ) -> str:
        """
        Create a new video generation job
        
        Args:
            model_name: Name of the model to use
            parameters: Generation parameters
            
        Returns:
            Job ID
        """
        job_id = str(uuid.uuid4())
        
        job = VideoGenerationJob(
            job_id=job_id,
            model_name=model_name,
            status=JobStatus.QUEUED,
            parameters=parameters,
            created_at=datetime.now(timezone.utc)
        )
        
        self.jobs[job_id] = job
        self._save_job(job)
        
        # Add to queue for processing
        await self.queue.put(job_id)
        
        logger.info(f"Created job {job_id} for model {model_name}")
        return job_id
    
    def get_job(self, job_id: str) -> Optional[VideoGenerationJob]:
        """Get job by ID"""
        return self.jobs.get(job_id)
    
    async def update_job_status(
        self,
        job_id: str,
        status: JobStatus,
        progress: Optional[float] = None,
        error_message: Optional[str] = None,
        output_path: Optional[str] = None,
        thumbnail_path: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Update job status
        
        Args:
            job_id: Job ID
            status: New status
            progress: Progress percentage (0.0 to 1.0)
            error_message: Error message if failed
            output_path: Path to output video
            thumbnail_path: Path to thumbnail
            metadata: Additional metadata
        """
        job = self.jobs.get(job_id)
        if not job:
            logger.warning(f"Job {job_id} not found")
            return
        
        if job.status == JobStatus.CANCELLED:  # a late result or error must not bring a cancelled job back
            return

        job.status = status
        
        if progress is not None:
            job.progress = progress
        
        if error_message:
            job.error_message = error_message
        
        if output_path:
            job.output_path = output_path
        
        if thumbnail_path:
            job.thumbnail_path = thumbnail_path
        
        if metadata:
            job.metadata = metadata
        
        # Update timestamps
        if status == JobStatus.PROCESSING and not job.started_at:
            job.started_at = datetime.now(timezone.utc)
        
        if status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
            job.completed_at = datetime.now(timezone.utc)
        
        self._save_job(job)
        logger.info(f"Job {job_id} status updated to {status.value}")

        if status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
            await self._report_final_export(job)

    async def _report_final_export(self, job: VideoGenerationJob):
        """
        Generations are free. Only a job its creator marked as the FINAL export
        (parameters.final_export = True, parameters.creator_id set) is billed:
        measured runtime / 60 credits on success, nothing on failure or cancel.
        """
        params = job.parameters or {}
        if not params.get("final_export") or not params.get("creator_id"):
            return
        try:
            from db import db
            from services.export_service import ExportService
            ok = job.status == JobStatus.COMPLETED and bool(job.output_path)
            result = await ExportService(db).record_finished_export(
                creator_id=params["creator_id"],
                external_id=f"videogen:{job.job_id}",
                succeeded=ok,
                engine=job.model_name,
                export_kind=params.get("export_kind", "final"),
                resolution=params.get("export_resolution", "1080p"),
                output_path=job.output_path if ok else None,
                project_id=params.get("project_id"),
                title=params.get("title"),
                error=job.error_message or (None if ok else job.status.value),
                source="video_gen_queue",
            )
            job.metadata = {**(job.metadata or {}), "billing_status": result.get("billing_status"),
                            "credits_charged": result.get("credits_charged", 0.0),
                            "export_id": result.get("id")}
            self._save_job(job)
        except Exception as e:  # billing must never break the render queue
            logger.error(f"Billing report for job {job.job_id} failed: {e}")
    
    async def get_next_job(self) -> Optional[str]:
        """
        Get next job from queue (blocking)
        
        Returns:
            Job ID or None if queue is empty
        """
        try:
            job_id = await asyncio.wait_for(self.queue.get(), timeout=1.0)
            job = self.jobs.get(job_id)
            return job_id if job and job.status == JobStatus.QUEUED else None  # cancelled while waiting
        except asyncio.TimeoutError:
            return None
    
    def get_queue_size(self) -> int:
        """Get number of jobs in queue"""
        return self.queue.qsize()
    
    def get_active_jobs(self) -> List[VideoGenerationJob]:
        """Get all jobs that are queued or processing"""
        return [
            job for job in self.jobs.values()
            if job.status in [JobStatus.QUEUED, JobStatus.PROCESSING]
        ]
    
    def get_completed_jobs(self, limit: int = 50) -> List[VideoGenerationJob]:
        """Get completed jobs"""
        completed = [
            job for job in self.jobs.values()
            if job.status == JobStatus.COMPLETED
        ]
        # Sort by completion time, most recent first
        completed.sort(key=lambda x: x.completed_at or datetime.min, reverse=True)
        return completed[:limit]
    
    def get_failed_jobs(self, limit: int = 50) -> List[VideoGenerationJob]:
        """Get failed jobs"""
        failed = [
            job for job in self.jobs.values()
            if job.status == JobStatus.FAILED
        ]
        failed.sort(key=lambda x: x.completed_at or datetime.min, reverse=True)
        return failed[:limit]
    
    async def cancel_job(self, job_id: str) -> bool:
        """
        Cancel a job
        
        Args:
            job_id: Job ID
            
        Returns:
            True if cancelled, False if job not found or already completed
        """
        job = self.jobs.get(job_id)
        if not job:
            return False
        
        if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
            return False
        
        await self.update_job_status(job_id, JobStatus.CANCELLED)
        return True
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get queue statistics"""
        total = len(self.jobs)
        queued = sum(1 for j in self.jobs.values() if j.status == JobStatus.QUEUED)
        processing = sum(1 for j in self.jobs.values() if j.status == JobStatus.PROCESSING)
        completed = sum(1 for j in self.jobs.values() if j.status == JobStatus.COMPLETED)
        failed = sum(1 for j in self.jobs.values() if j.status == JobStatus.FAILED)
        
        return {
            "total_jobs": total,
            "queued": queued,
            "processing": processing,
            "completed": completed,
            "failed": failed,
            "queue_size": self.get_queue_size(),
            "success_rate": (completed / max(completed + failed, 1)) * 100 if (completed + failed) > 0 else 0
        }
    
    def cleanup_old_jobs(self, days: int = 7) -> int:
        """
        Clean up old completed/failed jobs
        
        Args:
            days: Delete jobs older than this many days
            
        Returns:
            Number of jobs deleted
        """
        from datetime import timedelta
        
        cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)
        deleted_count = 0
        
        jobs_to_delete = []
        for job_id, job in self.jobs.items():
            if job.status in [JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED]:
                if job.completed_at and job.completed_at < cutoff_date:
                    jobs_to_delete.append(job_id)
        
        for job_id in jobs_to_delete:
            # Delete job file
            try:
                job_file = self._get_job_file_path(job_id)
                if job_file.exists():
                    job_file.unlink()
                
                # Remove from memory
                del self.jobs[job_id]
                deleted_count += 1
            except Exception as e:
                logger.error(f"Error deleting job {job_id}: {e}")
        
        logger.info(f"Cleaned up {deleted_count} old jobs")
        return deleted_count


# Global queue instance
_queue_instance: Optional[VideoGenQueue] = None

def get_video_gen_queue() -> VideoGenQueue:
    """Get global video generation queue instance"""
    global _queue_instance
    if _queue_instance is None:
        _queue_instance = VideoGenQueue()
    return _queue_instance
