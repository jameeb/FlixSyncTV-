"""
Blender Integration Service for CreatorOne
Deterministic 3D Execution & Render Authority

Blender does NOT interpret prompts.
Blender does NOT generate creatively.
Blender executes structured scene instructions.
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from enum import Enum
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class BlenderCapability(str, Enum):
    """Blender's owned capabilities"""
    RIGID_BODY = "rigid_body"
    CLOTH_SIMULATION = "cloth"
    FLUID_SIMULATION = "fluid"
    PARTICLE_SYSTEM = "particles"
    VOLUMETRIC_LIGHTING = "volumetric_lighting"
    CAMERA_PATH = "camera_path"
    ENVIRONMENT_3D = "environment_3d"
    MULTI_PASS_RENDER = "multi_pass_render"
    DEPTH_MAP = "depth_map"
    MOTION_VECTORS = "motion_vectors"
    GEOMETRY_EXPORT = "geometry_export"
    SIMULATION_CACHE = "simulation_cache"
    BATCH_RENDER = "batch_render"


class BlenderTriggerFlags(BaseModel):
    """Flags that trigger Blender activation"""
    physical_simulation: bool = False
    complex_camera_path: bool = False
    asset_3d_required: bool = False
    volumetric_lighting: bool = False
    destruction: bool = False
    rigid_body: bool = False
    cloth: bool = False
    fluid: bool = False
    requires_spatial_consistency: bool = False
    multi_angle_shot: bool = False
    vfx_heavy: bool = False


class SceneGraph(BaseModel):
    """Structured scene graph for Blender execution"""
    scene_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Scene elements
    objects: List[Dict[str, Any]] = Field(default_factory=list)
    cameras: List[Dict[str, Any]] = Field(default_factory=list)
    lights: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Animation data
    motion_curves: List[Dict[str, Any]] = Field(default_factory=list)
    camera_path: Optional[Dict[str, Any]] = None
    
    # Physics settings
    physics_settings: Dict[str, Any] = Field(default_factory=dict)
    
    # Asset references
    asset_references: List[str] = Field(default_factory=list)
    
    # Lighting intent (from WAN/visual engines)
    lighting_intent: Optional[Dict[str, Any]] = None
    
    # Render settings
    render_settings: Dict[str, Any] = Field(default_factory=lambda: {
        "resolution": [1920, 1080],
        "fps": 24,
        "samples": 128,
        "denoising": True
    })


class BlenderJob(BaseModel):
    """Blender execution job"""
    job_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    scene_graph: SceneGraph
    capabilities_used: List[BlenderCapability] = Field(default_factory=list)
    
    # Pipeline context
    upstream_engine: Optional[str] = None  # e.g., "wan", "framepack"
    downstream_engine: Optional[str] = None  # e.g., "ltx", "holocine"
    
    # Status
    status: str = "pending"
    progress: float = 0.0
    
    # Output
    output_path: Optional[str] = None
    depth_map_path: Optional[str] = None
    motion_vector_path: Optional[str] = None
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class BlenderRoutingDecision(BaseModel):
    """Decision on whether to route through Blender"""
    should_use_blender: bool
    reason: str
    capabilities_needed: List[BlenderCapability] = Field(default_factory=list)
    pipeline_position: str = "middle"  # Blender is always in middle, never starts
    

class BlenderService:
    """
    Blender Integration Service
    
    Rules:
    1. Blender Never Starts a Scene - FramePack always starts
    2. Blender Cannot Override Visual Engines - matches their tone
    3. Blender Is Deterministic - same input = same output
    4. Blender Does Not Handle Identity - Mocha + Lynx handle that
    """
    
    def __init__(self):
        self.active_jobs: Dict[str, BlenderJob] = {}
        logger.info("Blender Service initialized")
    
    def check_blender_triggers(self, flags: BlenderTriggerFlags) -> BlenderRoutingDecision:
        """
        Check if any Blender triggers are active
        
        Blender activates if ANY of the following are true:
        - physical_simulation, complex_camera_path, 3d_asset_required
        - volumetric_lighting, destruction, rigid_body, cloth, fluid
        - requires_spatial_consistency, multi_angle_shot, vfx_heavy
        """
        capabilities_needed = []
        reasons = []
        
        if flags.physical_simulation or flags.rigid_body:
            capabilities_needed.append(BlenderCapability.RIGID_BODY)
            reasons.append("rigid body physics")
            
        if flags.cloth:
            capabilities_needed.append(BlenderCapability.CLOTH_SIMULATION)
            reasons.append("cloth simulation")
            
        if flags.fluid:
            capabilities_needed.append(BlenderCapability.FLUID_SIMULATION)
            reasons.append("fluid simulation")
            
        if flags.complex_camera_path or flags.multi_angle_shot:
            capabilities_needed.append(BlenderCapability.CAMERA_PATH)
            reasons.append("complex camera choreography")
            
        if flags.asset_3d_required or flags.requires_spatial_consistency:
            capabilities_needed.append(BlenderCapability.ENVIRONMENT_3D)
            reasons.append("3D environment assembly")
            
        if flags.volumetric_lighting:
            capabilities_needed.append(BlenderCapability.VOLUMETRIC_LIGHTING)
            reasons.append("volumetric lighting")
            
        if flags.destruction:
            capabilities_needed.extend([
                BlenderCapability.RIGID_BODY,
                BlenderCapability.PARTICLE_SYSTEM
            ])
            reasons.append("destruction simulation")
            
        if flags.vfx_heavy:
            capabilities_needed.extend([
                BlenderCapability.MULTI_PASS_RENDER,
                BlenderCapability.DEPTH_MAP,
                BlenderCapability.MOTION_VECTORS
            ])
            reasons.append("VFX-heavy rendering")
        
        should_use = len(capabilities_needed) > 0
        
        return BlenderRoutingDecision(
            should_use_blender=should_use,
            reason=f"Blender needed for: {', '.join(reasons)}" if should_use else "No Blender triggers active",
            capabilities_needed=list(set(capabilities_needed)),
            pipeline_position="middle"
        )
    
    def create_scene_graph(
        self,
        objects: List[Dict[str, Any]] = None,
        camera_path: Dict[str, Any] = None,
        motion_curves: List[Dict[str, Any]] = None,
        lighting_intent: Dict[str, Any] = None,
        physics_settings: Dict[str, Any] = None,
        render_settings: Dict[str, Any] = None
    ) -> SceneGraph:
        """
        Create a structured scene graph for Blender
        
        Blender receives:
        - Structured scene graph
        - Motion curves
        - Camera path
        - Asset references
        - Lighting intent
        
        Never raw prompts!
        """
        scene = SceneGraph(
            objects=objects or [],
            motion_curves=motion_curves or [],
            camera_path=camera_path,
            lighting_intent=lighting_intent,
            physics_settings=physics_settings or {}
        )
        
        if render_settings:
            scene.render_settings.update(render_settings)
        
        return scene
    
    def create_job(
        self,
        scene_graph: SceneGraph,
        capabilities: List[BlenderCapability],
        upstream_engine: str = "framepack",
        downstream_engine: str = None
    ) -> BlenderJob:
        """
        Create a Blender execution job
        
        Pipeline rules:
        - Blender always receives from an upstream engine (usually FramePack or WAN)
        - Blender may pass to downstream engine (usually LTX or HoloCine)
        """
        job = BlenderJob(
            scene_graph=scene_graph,
            capabilities_used=capabilities,
            upstream_engine=upstream_engine,
            downstream_engine=downstream_engine
        )
        
        self.active_jobs[job.job_id] = job
        logger.info(f"Created Blender job {job.job_id} with capabilities: {[c.value for c in capabilities]}")
        
        return job
    
    def get_pipeline_for_scene(
        self,
        flags: BlenderTriggerFlags,
        audio_driven: bool = False,
        infinite_length: bool = False
    ) -> Dict[str, Any]:
        """
        Determine the full pipeline based on scene requirements
        
        Standard Scene (No Physics):
        FramePack → WAN/UniAnimate → LTX (if needed) → HoloCine
        
        Physical Scene (With Blender):
        FramePack → WAN/UniAnimate → Blender → LTX (if needed) → HoloCine
        
        Audio-Driven Camera:
        Audio → WAN S2V → Blender → Visual engines
        
        Infinite + 3D:
        SkyReel manages continuity, Blender maintains 3D world cache
        """
        routing = self.check_blender_triggers(flags)
        
        pipeline = {
            "stages": [],
            "uses_blender": routing.should_use_blender,
            "blender_capabilities": [c.value for c in routing.capabilities_needed],
            "routing_reason": routing.reason
        }
        
        # Stage 1: Always start with FramePack
        pipeline["stages"].append({
            "engine": "framepack",
            "role": "scene_initialization",
            "description": "Initial frame generation and scene setup"
        })
        
        # Stage 2: Visual intent pass
        if audio_driven:
            pipeline["stages"].append({
                "engine": "wan_s2v",
                "role": "motion_curves",
                "description": "Audio-driven motion curve generation"
            })
        else:
            pipeline["stages"].append({
                "engine": "wan",
                "role": "visual_intent",
                "description": "Cinematic lighting and visual tone"
            })
        
        # Stage 3: Blender (if needed)
        if routing.should_use_blender:
            pipeline["stages"].append({
                "engine": "blender",
                "role": "3d_execution",
                "capabilities": [c.value for c in routing.capabilities_needed],
                "description": "3D world build, camera choreography, physics simulation"
            })
        
        # Stage 4: Refinement (optional)
        if routing.should_use_blender or flags.vfx_heavy:
            pipeline["stages"].append({
                "engine": "ltx",
                "role": "refinement",
                "description": "Micro-polish and hybrid refinement"
            })
        
        # Stage 5: Final output
        pipeline["stages"].append({
            "engine": "holocine",
            "role": "final_output",
            "description": "Final cinematic output"
        })
        
        # Special handling for infinite length
        if infinite_length and flags.asset_3d_required:
            pipeline["infinite_mode"] = {
                "memory_manager": "skyreel",
                "spatial_anchor": "blender",
                "drift_prevention": "longlive",
                "description": "Blender maintains persistent 3D world cache"
            }
        
        return pipeline
    
    def resolve_conflict(
        self,
        conflict_type: str,
        blender_value: Any,
        other_engine: str,
        other_value: Any
    ) -> Dict[str, Any]:
        """
        Resolve conflicts between Blender and other engines
        
        Resolution rules:
        - Blender vs WAN lighting: WAN defines tone, Blender executes
        - Blender vs LTX polish: LTX refines output, not geometry
        - Blender vs Infinite: Infinite manages memory, Blender manages space
        - Blender vs Audio: Audio controls timing, Blender controls motion curves
        """
        resolutions = {
            "lighting": {
                "winner": other_engine if other_engine == "wan" else "blender",
                "reason": "WAN defines tone, Blender executes lighting setup",
                "blender_action": "match_tone"
            },
            "polish": {
                "winner": "ltx",
                "reason": "LTX refines visual output, not geometry",
                "blender_action": "provide_geometry"
            },
            "memory": {
                "winner": "infinite",
                "reason": "Infinite manages memory, Blender manages spatial consistency",
                "blender_action": "maintain_world_cache"
            },
            "timing": {
                "winner": "audio",
                "reason": "Audio controls timing, Blender executes motion curves",
                "blender_action": "execute_curves"
            }
        }
        
        resolution = resolutions.get(conflict_type, {
            "winner": "creator_override",
            "reason": "Creator override always wins",
            "blender_action": "follow_override"
        })
        
        return {
            "conflict_type": conflict_type,
            "resolution": resolution,
            "blender_value": blender_value,
            "other_engine": other_engine,
            "other_value": other_value
        }
    
    def get_job_status(self, job_id: str) -> Optional[BlenderJob]:
        """Get status of a Blender job"""
        return self.active_jobs.get(job_id)
    
    def update_job_progress(self, job_id: str, progress: float, status: str = None):
        """Update job progress"""
        if job_id in self.active_jobs:
            self.active_jobs[job_id].progress = progress
            if status:
                self.active_jobs[job_id].status = status


# Singleton instance
_blender_service = None

def get_blender_service() -> BlenderService:
    global _blender_service
    if _blender_service is None:
        _blender_service = BlenderService()
    return _blender_service
