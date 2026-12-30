"""
Pipeline Orchestrator Service
Manages chained execution of multiple video generation models
"""

import asyncio
import logging
import uuid
from typing import List, Dict, Any, Optional
from datetime import datetime
from pathlib import Path

from services.video_gen_queue import get_video_gen_queue, JobStatus
from services.video_gen_base import VideoGenException

logger = logging.getLogger(__name__)

class PipelineStep:
    """Represents a single step in the pipeline"""
    
    def __init__(
        self,
        model_name: str,
        parameters: Dict[str, Any],
        step_id: Optional[str] = None
    ):
        self.step_id = step_id or str(uuid.uuid4())
        self.model_name = model_name
        self.parameters = parameters
        self.status = "pending"  # pending, processing, completed, failed
        self.job_id: Optional[str] = None
        self.output_path: Optional[str] = None
        self.error_message: Optional[str] = None
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "step_id": self.step_id,
            "model_name": self.model_name,
            "parameters": self.parameters,
            "status": self.status,
            "job_id": self.job_id,
            "output_path": self.output_path,
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None
        }


class Pipeline:
    """Represents a complete pipeline of video generation steps"""
    
    def __init__(
        self,
        pipeline_id: str,
        name: str,
        steps: List[PipelineStep],
        created_by: Optional[str] = None
    ):
        self.pipeline_id = pipeline_id
        self.name = name
        self.steps = steps
        self.created_by = created_by
        self.status = "pending"  # pending, processing, completed, failed, paused
        self.current_step_index = 0
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.final_output_path: Optional[str] = None
        self.error_message: Optional[str] = None
    
    def get_current_step(self) -> Optional[PipelineStep]:
        """Get the current step being processed"""
        if 0 <= self.current_step_index < len(self.steps):
            return self.steps[self.current_step_index]
        return None
    
    def advance_to_next_step(self) -> bool:
        """Move to the next step, returns True if there are more steps"""
        self.current_step_index += 1
        return self.current_step_index < len(self.steps)
    
    def get_progress_percentage(self) -> float:
        """Calculate overall pipeline progress"""
        if len(self.steps) == 0:
            return 0.0
        return (self.current_step_index / len(self.steps)) * 100.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization"""
        return {
            "pipeline_id": self.pipeline_id,
            "name": self.name,
            "steps": [step.to_dict() for step in self.steps],
            "created_by": self.created_by,
            "status": self.status,
            "current_step_index": self.current_step_index,
            "progress_percentage": self.get_progress_percentage(),
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "final_output_path": self.final_output_path,
            "error_message": self.error_message,
            "total_steps": len(self.steps),
            "completed_steps": sum(1 for step in self.steps if step.status == "completed")
        }


class PipelineOrchestrator:
    """
    Orchestrates execution of video generation pipelines
    Manages chaining of multiple models and intermediate outputs
    """
    
    def __init__(self):
        self.pipelines: Dict[str, Pipeline] = {}
        self.storage_path = Path("/mnt/encrypted_data/pipelines")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.queue = get_video_gen_queue()
        logger.info("Pipeline Orchestrator initialized")
    
    async def create_pipeline(
        self,
        name: str,
        steps: List[Dict[str, Any]],
        created_by: Optional[str] = None
    ) -> str:
        """
        Create a new pipeline
        
        Args:
            name: Pipeline name
            steps: List of step definitions with model_name and parameters
            created_by: User ID who created the pipeline
        
        Returns:
            Pipeline ID
        """
        pipeline_id = str(uuid.uuid4())
        
        # Create PipelineStep objects
        pipeline_steps = [
            PipelineStep(
                model_name=step["model_name"],
                parameters=step["parameters"]
            )
            for step in steps
        ]
        
        # Create Pipeline
        pipeline = Pipeline(
            pipeline_id=pipeline_id,
            name=name,
            steps=pipeline_steps,
            created_by=created_by
        )
        
        # Store pipeline
        self.pipelines[pipeline_id] = pipeline
        self._save_pipeline(pipeline)
        
        logger.info(f"Pipeline created: {pipeline_id} with {len(pipeline_steps)} steps")
        return pipeline_id
    
    async def start_pipeline(self, pipeline_id: str) -> bool:
        """
        Start executing a pipeline
        
        Args:
            pipeline_id: Pipeline ID
        
        Returns:
            True if started successfully
        """
        pipeline = self.pipelines.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")
        
        if pipeline.status != "pending":
            raise ValueError(f"Pipeline already {pipeline.status}")
        
        pipeline.status = "processing"
        pipeline.started_at = datetime.utcnow()
        self._save_pipeline(pipeline)
        
        # Start first step
        await self._execute_next_step(pipeline)
        
        logger.info(f"Pipeline started: {pipeline_id}")
        return True
    
    async def _execute_next_step(self, pipeline: Pipeline) -> bool:
        """
        Execute the next step in the pipeline
        
        Args:
            pipeline: Pipeline object
        
        Returns:
            True if step was started successfully
        """
        current_step = pipeline.get_current_step()
        if not current_step:
            # No more steps, pipeline complete
            await self._complete_pipeline(pipeline)
            return False
        
        try:
            current_step.status = "processing"
            current_step.started_at = datetime.utcnow()
            
            # Prepare parameters for this step
            params = current_step.parameters.copy()
            
            # If not the first step, use previous step's output as input
            if pipeline.current_step_index > 0:
                previous_step = pipeline.steps[pipeline.current_step_index - 1]
                if previous_step.output_path:
                    # Update params to use previous output
                    params = self._chain_parameters(
                        current_step.model_name,
                        params,
                        previous_step.output_path
                    )
            
            # Billing: only the LAST step of a pipeline can be the final export.
            # Earlier steps are generations and stay free even if flagged.
            is_last = pipeline.current_step_index == len(pipeline.steps) - 1
            if not is_last:
                params.pop("final_export", None)
            elif params.get("final_export") and not params.get("creator_id") and pipeline.created_by:
                params["creator_id"] = pipeline.created_by

            # Create job in queue for this step
            job_id = await self.queue.create_job(
                current_step.model_name,
                params
            )
            
            current_step.job_id = job_id
            self._save_pipeline(pipeline)
            
            logger.info(f"Pipeline {pipeline.pipeline_id} - Step {pipeline.current_step_index + 1}/{len(pipeline.steps)}: "
                       f"{current_step.model_name} started (job: {job_id})")
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to execute step: {str(e)}")
            current_step.status = "failed"
            current_step.error_message = str(e)
            pipeline.status = "failed"
            pipeline.error_message = f"Step {pipeline.current_step_index + 1} failed: {str(e)}"
            self._save_pipeline(pipeline)
            return False
    
    def _chain_parameters(
        self,
        model_name: str,
        params: Dict[str, Any],
        previous_output: str
    ) -> Dict[str, Any]:
        """
        Update parameters to chain with previous step's output
        
        Args:
            model_name: Current model name
            params: Current parameters
            previous_output: Path to previous step's output
        
        Returns:
            Updated parameters
        """
        # Map of models and their input parameter names
        input_param_map = {
            "LTX Studio": "image_url",
            "WAN 2.2": "image_url",
            "FramePack": "input_image_url",
            "Lucy Edit": "source_video_url",
            "MoCha": "source_video_url",
            "SkyReels": "reference_image_url",
            "UniAnimate-DiT": "reference_image_url",
            "Lynx": "reference_image_url",
            "OVI Video": "reference_image_url",
            "HoloCine": None,  # Text-only input
            "Stable Video Infinite": "initial_image_url"
        }
        
        input_param = input_param_map.get(model_name)
        if input_param:
            # Convert file path to URL (in production, upload to storage and get URL)
            params[input_param] = f"file://{previous_output}"
        
        return params
    
    async def check_pipeline_progress(self, pipeline_id: str) -> Dict[str, Any]:
        """
        Check progress of a pipeline and update status
        
        Args:
            pipeline_id: Pipeline ID
        
        Returns:
            Pipeline status dictionary
        """
        pipeline = self.pipelines.get(pipeline_id)
        if not pipeline:
            raise ValueError(f"Pipeline not found: {pipeline_id}")
        
        # Check current step's job status
        current_step = pipeline.get_current_step()
        if current_step and current_step.job_id:
            job = self.queue.get_job(current_step.job_id)
            
            if job:
                if job.status.value == "completed":
                    # Step completed, save output and move to next
                    current_step.status = "completed"
                    current_step.completed_at = datetime.utcnow()
                    current_step.output_path = job.output_path
                    
                    # Advance to next step
                    if pipeline.advance_to_next_step():
                        await self._execute_next_step(pipeline)
                    else:
                        # All steps complete
                        await self._complete_pipeline(pipeline)
                    
                    self._save_pipeline(pipeline)
                
                elif job.status.value == "failed":
                    # Step failed
                    current_step.status = "failed"
                    current_step.error_message = job.error_message
                    pipeline.status = "failed"
                    pipeline.error_message = f"Step {pipeline.current_step_index + 1} failed"
                    self._save_pipeline(pipeline)
        
        return pipeline.to_dict()
    
    async def _complete_pipeline(self, pipeline: Pipeline):
        """Mark pipeline as completed"""
        pipeline.status = "completed"
        pipeline.completed_at = datetime.utcnow()
        
        # Final output is the last step's output
        if pipeline.steps:
            last_step = pipeline.steps[-1]
            pipeline.final_output_path = last_step.output_path
        
        self._save_pipeline(pipeline)
        logger.info(f"Pipeline completed: {pipeline.pipeline_id}")
        # Each step is a generation (free). The last step's file is billed only if the
        # pipeline is marked as the final export; the step job carries the flag, so the
        # video_gen_queue report covers it. Nothing is charged here a second time.
    
    def get_pipeline(self, pipeline_id: str) -> Optional[Dict[str, Any]]:
        """Get pipeline by ID"""
        pipeline = self.pipelines.get(pipeline_id)
        return pipeline.to_dict() if pipeline else None
    
    def list_pipelines(self, created_by: Optional[str] = None) -> List[Dict[str, Any]]:
        """List all pipelines, optionally filtered by creator"""
        pipelines = self.pipelines.values()
        
        if created_by:
            pipelines = [p for p in pipelines if p.created_by == created_by]
        
        return [p.to_dict() for p in pipelines]
    
    def delete_pipeline(self, pipeline_id: str) -> bool:
        """Forgets a finished pipeline and removes its saved state. The videos it made stay where they are."""
        pipeline = self.pipelines.pop(pipeline_id, None)
        if pipeline is None:
            return False
        try:
            (self.storage_path / f"{pipeline_id}.json").unlink()
        except FileNotFoundError:
            pass
        return True

    def _save_pipeline(self, pipeline: Pipeline):
        """Save pipeline state to disk"""
        import json
        pipeline_file = self.storage_path / f"{pipeline.pipeline_id}.json"
        with open(pipeline_file, 'w') as f:
            json.dump(pipeline.to_dict(), f, indent=2)
    
    def estimate_pipeline_time(self, steps: List[Dict[str, Any]]) -> int:
        """
        Estimate total time for pipeline execution
        
        Args:
            steps: List of step definitions
        
        Returns:
            Estimated time in seconds
        """
        # Simple estimation: sum of individual model times
        # In reality, this should use actual model estimation methods
        total_time = 0
        for step in steps:
            # Default estimation: 3 minutes per step
            total_time += 180
        
        return total_time


# Global orchestrator instance
_orchestrator = None

def get_pipeline_orchestrator() -> PipelineOrchestrator:
    """Get or create global pipeline orchestrator"""
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = PipelineOrchestrator()
    return _orchestrator
