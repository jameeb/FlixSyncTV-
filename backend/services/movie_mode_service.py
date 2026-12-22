"""
Movie Mode Service
Handles long-form video creation with two modes:
1. Video Mode - Long-form video generation using CreatorOne models
2. Audio-Only Mode - Audio stories with synced animations
"""

import os
import uuid
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

# Storage directory for movie projects
MOVIE_PROJECTS_DIR = Path("/mnt/encrypted_data/movie_projects")
MOVIE_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

# Duration presets in minutes: CreatorOne runtime standards (Dec 21 2026), see creatorone_runtime/presets.py.
# These are default lengths; long-form projects in /api/longform take any runtime the standard allows
# (one-hour 45-60, short film 10-60, feature 80-90+ min) and are built from joined segments.
DURATION_PRESETS = {
    "micro_episode": 10,
    "half_hour_episode": 22,
    "one_hour_episode": 45,
    "short_film": 20,
    "feature_film": 90,
    # names used before Dec 21 2026, kept so saved projects still load
    "short": 10,
    "medium": 22,
    "long": 60,
    "full_movie": 120,
}
STANDARD_PRESETS = ["micro_episode", "half_hour_episode", "one_hour_episode", "short_film", "feature_film"]

class MovieProject:
    """Represents a movie project"""
    
    def __init__(
        self,
        project_id: str,
        user_id: str,
        title: str,
        mode: str,  # "video" or "audio_only"
        duration_preset: str,  # one of STANDARD_PRESETS (older names still accepted)
        script: Optional[str] = None,
        scenes: Optional[List[Dict]] = None,
        status: str = "draft",
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None,
        generation_job_id: Optional[str] = None,
        output_url: Optional[str] = None
    ):
        self.project_id = project_id
        self.user_id = user_id
        self.title = title
        self.mode = mode
        self.duration_preset = duration_preset
        self.duration_minutes = DURATION_PRESETS.get(duration_preset, 10)
        self.script = script or ""
        self.scenes = scenes or []
        self.status = status
        self.created_at = created_at or datetime.now(timezone.utc)
        self.updated_at = updated_at or datetime.now(timezone.utc)
        self.generation_job_id = generation_job_id
        self.output_url = output_url
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "project_id": self.project_id,
            "user_id": self.user_id,
            "title": self.title,
            "mode": self.mode,
            "duration_preset": self.duration_preset,
            "duration_minutes": self.duration_minutes,
            "script": self.script,
            "scenes": self.scenes,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "generation_job_id": self.generation_job_id,
            "output_url": self.output_url
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MovieProject':
        """Create from dictionary"""
        data = data.copy()
        
        # Parse datetime fields
        if isinstance(data.get('created_at'), str):
            data['created_at'] = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
        if isinstance(data.get('updated_at'), str):
            data['updated_at'] = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
        
        # Remove duration_minutes as it's calculated automatically from duration_preset
        data.pop('duration_minutes', None)
        
        return cls(**data)
    
    def save(self):
        """Save project to disk"""
        project_file = MOVIE_PROJECTS_DIR / f"{self.project_id}.json"
        self.updated_at = datetime.now(timezone.utc)
        
        with open(project_file, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        
        logger.info(f"Saved movie project: {self.project_id}")


class MovieModeService:
    """Service for managing movie mode projects"""
    
    def __init__(self):
        self.projects_dir = MOVIE_PROJECTS_DIR
    
    def create_project(
        self,
        user_id: str,
        title: str,
        mode: str,
        duration_preset: str,
        script: Optional[str] = None
    ) -> MovieProject:
        """Create a new movie project"""
        
        # Validate mode
        if mode not in ["video", "audio_only"]:
            raise ValueError(f"Invalid mode: {mode}. Must be 'video' or 'audio_only'")
        
        # Validate duration preset
        if duration_preset not in DURATION_PRESETS:
            raise ValueError(f"Invalid duration preset: {duration_preset}")
        
        # Generate project ID
        project_id = str(uuid.uuid4())
        
        # Create project
        project = MovieProject(
            project_id=project_id,
            user_id=user_id,
            title=title,
            mode=mode,
            duration_preset=duration_preset,
            script=script,
            status="draft"
        )
        
        # Auto-generate scenes if script provided
        if script:
            project.scenes = self._generate_scenes_from_script(script, project.duration_minutes, mode)
        
        # Save project
        project.save()
        
        logger.info(f"Created movie project: {project_id} ({mode}, {duration_preset})")
        
        return project
    
    def get_project(self, project_id: str, user_id: str) -> Optional[MovieProject]:
        """Get a specific project"""
        project_file = self.projects_dir / f"{project_id}.json"
        
        if not project_file.exists():
            return None
        
        with open(project_file, 'r') as f:
            data = json.load(f)
        
        project = MovieProject.from_dict(data)
        
        # Verify user ownership
        if project.user_id != user_id:
            return None
        
        return project
    
    def get_user_projects(self, user_id: str) -> List[MovieProject]:
        """Get all projects for a user"""
        projects = []
        
        for project_file in self.projects_dir.glob("*.json"):
            try:
                with open(project_file, 'r') as f:
                    data = json.load(f)
                
                project = MovieProject.from_dict(data)
                
                if project.user_id == user_id:
                    projects.append(project)
            except Exception as e:
                logger.error(f"Failed to load project {project_file}: {str(e)}")
        
        # Sort by creation date (newest first)
        projects.sort(key=lambda p: p.created_at, reverse=True)
        
        return projects
    
    def update_script(self, project_id: str, user_id: str, script: str) -> Optional[MovieProject]:
        """Update project script and regenerate scenes"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return None
        
        project.script = script
        project.scenes = self._generate_scenes_from_script(script, project.duration_minutes, project.mode)
        project.save()
        
        logger.info(f"Updated script for project: {project_id}")
        
        return project
    
    def start_generation(self, project_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Start movie generation process"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return None
        
        if not project.script or not project.scenes:
            raise ValueError("Project must have script and scenes before generation")
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Update project status
        project.status = "generating"
        project.generation_job_id = job_id
        project.save()
        
        logger.info(f"Started generation for project: {project_id}, job: {job_id}")
        
        # Return generation info
        return {
            "job_id": job_id,
            "project_id": project_id,
            "status": "generating",
            "mode": project.mode,
            "duration_minutes": project.duration_minutes,
            "total_scenes": len(project.scenes),
            "estimated_time_minutes": self._estimate_generation_time(project)
        }
    
    def delete_project(self, project_id: str, user_id: str) -> bool:
        """Delete a project"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return False
        
        project_file = self.projects_dir / f"{project_id}.json"
        project_file.unlink()
        
        logger.info(f"Deleted movie project: {project_id}")
        
        return True
    
    def _generate_scenes_from_script(self, script: str, duration_minutes: int, mode: str) -> List[Dict[str, Any]]:
        """
        Generate scene breakdown from script
        This is a simple implementation - can be enhanced with AI for better scene detection
        """
        
        # Split script into paragraphs
        paragraphs = [p.strip() for p in script.split('\n\n') if p.strip()]
        
        if not paragraphs:
            paragraphs = [script]
        
        # Calculate scene duration
        num_scenes = max(1, len(paragraphs))
        scene_duration_seconds = (duration_minutes * 60) / num_scenes
        
        # Generate scenes
        scenes = []
        current_time = 0
        
        for i, paragraph in enumerate(paragraphs, 1):
            scene = {
                "scene_number": i,
                "description": paragraph[:200] + "..." if len(paragraph) > 200 else paragraph,
                "full_text": paragraph,
                "start_time": current_time,
                "duration_seconds": scene_duration_seconds,
                "type": "audio_visual" if mode == "video" else "audio_animation",
                "status": "pending"
            }
            
            scenes.append(scene)
            current_time += scene_duration_seconds
        
        return scenes
    
    def _estimate_generation_time(self, project: MovieProject) -> int:
        """Estimate generation time in minutes"""
        
        # Base time per scene
        if project.mode == "video":
            # Video mode takes longer (using CreatorOne models)
            time_per_scene = 5  # minutes
        else:
            # Audio-only mode is faster (just audio + animation sync)
            time_per_scene = 2  # minutes
        
        total_minutes = len(project.scenes) * time_per_scene
        
        return total_minutes
    
    def get_duration_presets(self) -> Dict[str, int]:
        """Get available duration presets"""
        return DURATION_PRESETS.copy()


# Global service instance
_movie_mode_service = None

def get_movie_mode_service() -> MovieModeService:
    """Get or create MovieModeService instance"""
    global _movie_mode_service
    
    if _movie_mode_service is None:
        _movie_mode_service = MovieModeService()
    
    return _movie_mode_service
