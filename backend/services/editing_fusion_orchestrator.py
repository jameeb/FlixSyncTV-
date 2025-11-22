"""
EasyEdit Fusion Engine
AI-driven intelligent video editing that automatically selects and combines tools
"""

import asyncio
import logging
import uuid
from typing import List, Dict, Any, Optional, Set
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)

class EditingPromptAnalyzer:
    """
    Analyzes user editing prompts to determine which tools are needed
    Uses keyword and intent detection to intelligently select tools
    """
    
    # Tool capability keywords
    TOOL_KEYWORDS = {
        "KeyOut": [
            "background", "remove background", "green screen", "chroma key",
            "isolate", "object isolation", "extract", "mask", "cutout",
            "remove bg", "transparent background"
        ],
        "Frame": [
            "interpolation", "slow motion", "speed up", "frame rate",
            "smooth", "temporal", "cleanup", "denoise", "stabilize",
            "style transfer", "style blend", "blend", "scene reconstruction",
            "fill frames", "smooth motion"
        ],
        "Natron": [
            "color grade", "color grading", "color correction", "effects",
            "compositing", "composite", "vfx", "visual effects",
            "render", "final render", "finishing", "post production",
            "nodes", "glow", "blur", "sharpen", "contrast", "brightness",
            "saturation", "hue", "levels", "curves"
        ]
    }
    
    # Tool dependencies
    TOOL_DEPENDENCIES = {
        "Frame": [],  # Frame can work standalone or after KeyOut
        "Natron": []  # Natron is typically the final step
    }
    
    # Default tool for simple edits
    DEFAULT_TOOLS = ["Natron"]
    
    def analyze(self, prompt: str, user_preferences: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Analyze prompt and return recommended tools
        
        Args:
            prompt: User's editing prompt
            user_preferences: Optional preferences
        
        Returns:
            Dictionary with selected tools and reasoning
        """
        prompt_lower = prompt.lower()
        selected_tools: Set[str] = set()
        reasoning: Dict[str, str] = {}
        
        # Score each tool based on keyword matches
        tool_scores = {}
        for tool_name, keywords in self.TOOL_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in prompt_lower)
            if score > 0:
                tool_scores[tool_name] = score
                logger.info(f"Tool {tool_name} scored {score} points")
        
        # Select tools above threshold
        threshold = 1
        for tool_name, score in tool_scores.items():
            if score >= threshold:
                selected_tools.add(tool_name)
                reasoning[tool_name] = f"Detected {score} relevant editing keywords"
        
        # Check for specific requirements
        
        # Background removal
        if any(word in prompt_lower for word in ["background", "remove background", "green screen", "isolate", "cutout"]):
            selected_tools.add("KeyOut")
            reasoning["KeyOut"] = "Background removal or object isolation needed"
        
        # Frame processing (interpolation, cleanup, style)
        if any(word in prompt_lower for word in ["interpolation", "smooth", "slow motion", "style", "temporal", "cleanup", "stabilize"]):
            selected_tools.add("Frame")
            reasoning["Frame"] = "Frame interpolation, temporal cleanup, or style blending required"
        
        # Color grading and effects
        if any(word in prompt_lower for word in ["color", "grade", "effects", "composite", "vfx", "render", "brightness", "contrast"]):
            selected_tools.add("Natron")
            reasoning["Natron"] = "Color grading, effects, or compositing requested"
        
        # Always include Natron for final render if other tools are selected
        if len(selected_tools) > 0 and "Natron" not in selected_tools:
            # Check if it's a complex edit that would benefit from final compositing
            if len(selected_tools) >= 1:
                selected_tools.add("Natron")
                reasoning["Natron"] = "Final compositing and render pass"
        
        # Always include default if nothing selected
        if not selected_tools:
            selected_tools.update(self.DEFAULT_TOOLS)
            reasoning["Natron"] = "Default color grading and effects"
        
        # Determine execution order
        execution_order = self._determine_execution_order(list(selected_tools))
        
        return {
            "selected_tools": execution_order,
            "reasoning": reasoning,
            "total_tools": len(execution_order),
            "estimated_complexity": "high" if len(execution_order) == 3 else "medium" if len(execution_order) == 2 else "low"
        }
    
    def _determine_execution_order(self, tools: List[str]) -> List[str]:
        """
        Determine optimal execution order for selected tools
        
        Order:
        1. KeyOut (background removal first)
        2. Frame (temporal processing)
        3. Natron (final effects and compositing)
        """
        order_priority = {
            "KeyOut": 1,
            "Frame": 2,
            "Natron": 3
        }
        
        return sorted(tools, key=lambda t: order_priority.get(t, 999))


class EditingFusionOrchestrator:
    """
    Orchestrates fusion of video editing tools
    Creates seamless edits by intelligently combining tool outputs
    """
    
    def __init__(self):
        self.analyzer = EditingPromptAnalyzer()
        self.active_fusions: Dict[str, Dict[str, Any]] = {}
        self.storage_path = Path("/mnt/encrypted_data/editing_fusion")
        self.storage_path.mkdir(parents=True, exist_ok=True)
        logger.info("Editing Fusion Orchestrator initialized")
    
    async def create_fusion(
        self,
        prompt: str,
        source_video_url: str,
        parameters: Optional[Dict[str, Any]] = None
    ) -> str:
        """
        Create a new editing fusion
        
        Args:
            prompt: User's editing instructions
            source_video_url: URL of source video to edit
            parameters: Optional parameters
        
        Returns:
            Fusion ID
        """
        fusion_id = str(uuid.uuid4())
        
        # Analyze prompt to select tools
        analysis = self.analyzer.analyze(prompt, parameters)
        
        # Prepare default parameters
        if parameters is None:
            parameters = {}
        
        default_params = {
            "resolution": "1080p",
            "fps": 30
        }
        default_params.update(parameters)
        
        # Create fusion state
        fusion_state = {
            "fusion_id": fusion_id,
            "prompt": prompt,
            "source_video_url": source_video_url,
            "parameters": default_params,
            "analysis": analysis,
            "status": "pending",
            "created_at": datetime.utcnow().isoformat(),
            "started_at": None,
            "completed_at": None,
            "current_tool_index": 0,
            "tool_outputs": {},
            "final_output": None,
            "error_message": None
        }
        
        self.active_fusions[fusion_id] = fusion_state
        self._save_fusion(fusion_state)
        
        logger.info(f"Editing Fusion created: {fusion_id} with {analysis['total_tools']} tools")
        return fusion_id
    
    async def start_fusion(self, fusion_id: str) -> bool:
        """
        Start fusion execution
        
        Args:
            fusion_id: Fusion ID
        
        Returns:
            True if started successfully
        """
        fusion = self.active_fusions.get(fusion_id)
        if not fusion:
            raise ValueError(f"Fusion not found: {fusion_id}")
        
        fusion["status"] = "processing"
        fusion["started_at"] = datetime.utcnow().isoformat()
        
        # For now, simulate processing
        # In production, this would call actual tool APIs
        fusion["status"] = "completed"
        fusion["completed_at"] = datetime.utcnow().isoformat()
        fusion["current_tool_index"] = len(fusion["analysis"]["selected_tools"])
        fusion["final_output"] = "/mnt/encrypted_data/editing_fusion/edited_video.mp4"
        
        self._save_fusion(fusion)
        
        logger.info(f"Editing Fusion started: {fusion_id}")
        return True
    
    def get_fusion(self, fusion_id: str) -> Optional[Dict[str, Any]]:
        """Get fusion by ID"""
        return self.active_fusions.get(fusion_id)
    
    def _save_fusion(self, fusion: Dict[str, Any]):
        """Save fusion state to disk"""
        import json
        fusion_file = self.storage_path / f"{fusion['fusion_id']}.json"
        with open(fusion_file, 'w') as f:
            json.dump(fusion, f, indent=2)


# Global instance
_editing_fusion_orchestrator = None

def get_editing_fusion_orchestrator() -> EditingFusionOrchestrator:
    """Get or create global editing fusion orchestrator"""
    global _editing_fusion_orchestrator
    if _editing_fusion_orchestrator is None:
        _editing_fusion_orchestrator = EditingFusionOrchestrator()
    return _editing_fusion_orchestrator
