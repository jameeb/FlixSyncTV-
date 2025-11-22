"""
EasyEdit Service
AI-powered video editing pipeline with three integrated tools:
- KeyOut: Background removal, green screen keying
- Frame: Frame-by-frame editing, transitions
- Natron: Compositing, effects, color grading
"""

import os
import uuid
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Any
import logging

logger = logging.getLogger(__name__)

# Storage directory for editing projects
EDITING_PROJECTS_DIR = Path("/mnt/encrypted_data/editing_projects")
EDITING_PROJECTS_DIR.mkdir(parents=True, exist_ok=True)

# Editing tools
EDITING_TOOLS = {
    "keyout": {
        "name": "KeyOut",
        "description": "Background removal and green screen keying",
        "capabilities": [
            "Background removal",
            "Green screen keying",
            "Chroma keying",
            "Alpha matting",
            "Edge refinement"
        ],
        "typical_time_per_minute": 30  # seconds
    },
    "frame": {
        "name": "Frame",
        "description": "Frame-by-frame editing and transitions",
        "capabilities": [
            "Frame-by-frame editing",
            "Transitions (fade, dissolve, wipe)",
            "Speed adjustment",
            "Reverse playback",
            "Frame interpolation"
        ],
        "typical_time_per_minute": 20  # seconds
    },
    "natron": {
        "name": "Natron",
        "description": "Compositing, effects, and color grading",
        "capabilities": [
            "Compositing",
            "Color grading",
            "Visual effects",
            "Motion tracking",
            "Rotoscoping"
        ],
        "typical_time_per_minute": 45  # seconds
    }
}

# Editing presets
EDITING_PRESETS = {
    "background_removal": {
        "name": "Background Removal",
        "description": "Remove or replace video background",
        "tools": ["keyout"],
        "auto_settings": {
            "keyout": {"mode": "auto", "sensitivity": 0.8}
        }
    },
    "color_grade": {
        "name": "Color Grading",
        "description": "Professional color correction and grading",
        "tools": ["natron"],
        "auto_settings": {
            "natron": {"preset": "cinematic", "intensity": 0.7}
        }
    },
    "smooth_transitions": {
        "name": "Smooth Transitions",
        "description": "Add professional transitions between scenes",
        "tools": ["frame"],
        "auto_settings": {
            "frame": {"transition_type": "fade", "duration": 1.0}
        }
    },
    "full_production": {
        "name": "Full Production",
        "description": "Complete editing pipeline: keying, editing, compositing",
        "tools": ["keyout", "frame", "natron"],
        "auto_settings": {
            "keyout": {"mode": "auto", "sensitivity": 0.8},
            "frame": {"transition_type": "fade", "duration": 1.0},
            "natron": {"preset": "cinematic", "intensity": 0.7}
        }
    }
}


class EditingProject:
    """Represents an editing project"""
    
    def __init__(
        self,
        project_id: str,
        user_id: str,
        title: str,
        mode: str,  # "auto" or "manual"
        video_url: Optional[str] = None,
        video_duration_seconds: Optional[float] = None,
        selected_tools: Optional[List[str]] = None,
        preset: Optional[str] = None,
        editing_steps: Optional[List[Dict]] = None,
        status: str = "draft",
        created_at: Optional[datetime] = None,
        updated_at: Optional[datetime] = None,
        editing_job_id: Optional[str] = None,
        output_url: Optional[str] = None
    ):
        self.project_id = project_id
        self.user_id = user_id
        self.title = title
        self.mode = mode
        self.video_url = video_url
        self.video_duration_seconds = video_duration_seconds
        self.selected_tools = selected_tools or []
        self.preset = preset
        self.editing_steps = editing_steps or []
        self.status = status
        self.created_at = created_at or datetime.now(timezone.utc)
        self.updated_at = updated_at or datetime.now(timezone.utc)
        self.editing_job_id = editing_job_id
        self.output_url = output_url
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization"""
        return {
            "project_id": self.project_id,
            "user_id": self.user_id,
            "title": self.title,
            "mode": self.mode,
            "video_url": self.video_url,
            "video_duration_seconds": self.video_duration_seconds,
            "selected_tools": self.selected_tools,
            "preset": self.preset,
            "editing_steps": self.editing_steps,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "editing_job_id": self.editing_job_id,
            "output_url": self.output_url
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'EditingProject':
        """Create from dictionary"""
        data = data.copy()
        
        # Parse datetime fields
        if isinstance(data.get('created_at'), str):
            data['created_at'] = datetime.fromisoformat(data['created_at'].replace('Z', '+00:00'))
        if isinstance(data.get('updated_at'), str):
            data['updated_at'] = datetime.fromisoformat(data['updated_at'].replace('Z', '+00:00'))
        
        return cls(**data)
    
    def save(self):
        """Save project to disk"""
        project_file = EDITING_PROJECTS_DIR / f"{self.project_id}.json"
        self.updated_at = datetime.now(timezone.utc)
        
        with open(project_file, 'w') as f:
            json.dump(self.to_dict(), f, indent=2)
        
        logger.info(f"Saved editing project: {self.project_id}")


class EasyEditService:
    """Service for managing video editing projects"""
    
    def __init__(self):
        self.projects_dir = EDITING_PROJECTS_DIR
    
    def create_project(
        self,
        user_id: str,
        title: str,
        mode: str,
        preset: Optional[str] = None,
        selected_tools: Optional[List[str]] = None
    ) -> EditingProject:
        """Create a new editing project"""
        
        # Validate mode
        if mode not in ["auto", "manual"]:
            raise ValueError(f"Invalid mode: {mode}. Must be 'auto' or 'manual'")
        
        # Validate preset if provided
        if preset and preset not in EDITING_PRESETS:
            raise ValueError(f"Invalid preset: {preset}")
        
        # Validate tools if provided
        if selected_tools:
            for tool in selected_tools:
                if tool not in EDITING_TOOLS:
                    raise ValueError(f"Invalid tool: {tool}")
        
        # If auto mode with preset, use preset's tools
        if mode == "auto" and preset:
            selected_tools = EDITING_PRESETS[preset]["tools"]
        
        # Generate project ID
        project_id = str(uuid.uuid4())
        
        # Create project
        project = EditingProject(
            project_id=project_id,
            user_id=user_id,
            title=title,
            mode=mode,
            preset=preset,
            selected_tools=selected_tools or [],
            status="draft"
        )
        
        # Save project
        project.save()
        
        logger.info(f"Created editing project: {project_id} ({mode} mode)")
        
        return project
    
    def get_project(self, project_id: str, user_id: str) -> Optional[EditingProject]:
        """Get a specific project"""
        project_file = self.projects_dir / f"{project_id}.json"
        
        if not project_file.exists():
            return None
        
        with open(project_file, 'r') as f:
            data = json.load(f)
        
        project = EditingProject.from_dict(data)
        
        # Verify user ownership
        if project.user_id != user_id:
            return None
        
        return project
    
    def get_user_projects(self, user_id: str) -> List[EditingProject]:
        """Get all projects for a user"""
        projects = []
        
        for project_file in self.projects_dir.glob("*.json"):
            try:
                with open(project_file, 'r') as f:
                    data = json.load(f)
                
                project = EditingProject.from_dict(data)
                
                if project.user_id == user_id:
                    projects.append(project)
            except Exception as e:
                logger.error(f"Failed to load project {project_file}: {str(e)}")
        
        # Sort by creation date (newest first)
        projects.sort(key=lambda p: p.created_at, reverse=True)
        
        return projects
    
    def upload_video(
        self,
        project_id: str,
        user_id: str,
        video_url: str,
        duration_seconds: float
    ) -> Optional[EditingProject]:
        """Upload video to project"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return None
        
        project.video_url = video_url
        project.video_duration_seconds = duration_seconds
        
        # Generate editing steps based on selected tools
        project.editing_steps = self._generate_editing_steps(project)
        
        project.save()
        
        logger.info(f"Uploaded video to project: {project_id}")
        
        return project
    
    def start_editing(self, project_id: str, user_id: str) -> Optional[Dict[str, Any]]:
        """Start editing process"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return None
        
        if not project.video_url:
            raise ValueError("Project must have a video before editing")
        
        if not project.selected_tools:
            raise ValueError("Project must have selected tools")
        
        # Generate job ID
        job_id = str(uuid.uuid4())
        
        # Update project status
        project.status = "editing"
        project.editing_job_id = job_id
        project.save()
        
        logger.info(f"Started editing for project: {project_id}, job: {job_id}")
        
        # Calculate estimated time
        estimated_time = self._estimate_editing_time(project)
        
        # Return editing info
        return {
            "job_id": job_id,
            "project_id": project_id,
            "status": "editing",
            "mode": project.mode,
            "tools": project.selected_tools,
            "total_steps": len(project.editing_steps),
            "estimated_time_seconds": int(estimated_time)
        }
    
    def delete_project(self, project_id: str, user_id: str) -> bool:
        """Delete a project"""
        project = self.get_project(project_id, user_id)
        
        if not project:
            return False
        
        project_file = self.projects_dir / f"{project_id}.json"
        project_file.unlink()
        
        logger.info(f"Deleted editing project: {project_id}")
        
        return True
    
    def _generate_editing_steps(self, project: EditingProject) -> List[Dict[str, Any]]:
        """Generate editing steps based on selected tools and mode"""
        steps = []
        
        if project.mode == "auto" and project.preset:
            # Use preset settings
            preset = EDITING_PRESETS[project.preset]
            auto_settings = preset["auto_settings"]
            
            for i, tool in enumerate(project.selected_tools, 1):
                step = {
                    "step_number": i,
                    "tool": tool,
                    "tool_name": EDITING_TOOLS[tool]["name"],
                    "settings": auto_settings.get(tool, {}),
                    "status": "pending"
                }
                steps.append(step)
        else:
            # Manual mode - generate basic steps
            for i, tool in enumerate(project.selected_tools, 1):
                step = {
                    "step_number": i,
                    "tool": tool,
                    "tool_name": EDITING_TOOLS[tool]["name"],
                    "settings": {},
                    "status": "pending"
                }
                steps.append(step)
        
        return steps
    
    def _estimate_editing_time(self, project: EditingProject) -> float:
        """Estimate editing time in seconds"""
        if not project.video_duration_seconds:
            return 0
        
        total_time = 0
        video_minutes = project.video_duration_seconds / 60
        
        for tool in project.selected_tools:
            tool_info = EDITING_TOOLS.get(tool, {})
            time_per_minute = tool_info.get("typical_time_per_minute", 30)
            total_time += video_minutes * time_per_minute
        
        return total_time
    
    def get_editing_tools(self) -> Dict[str, Any]:
        """Get available editing tools"""
        return EDITING_TOOLS.copy()
    
    def get_editing_presets(self) -> Dict[str, Any]:
        """Get available editing presets"""
        return EDITING_PRESETS.copy()


# Global service instance
_easyedit_service = None

def get_easyedit_service() -> EasyEditService:
    """Get or create EasyEditService instance"""
    global _easyedit_service
    
    if _easyedit_service is None:
        _easyedit_service = EasyEditService()
    
    return _easyedit_service
