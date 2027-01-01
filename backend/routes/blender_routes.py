"""
Blender Integration Routes for CreatorOne
Deterministic 3D Execution & Render Authority
"""

import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from ecosystem.common import current_user
from services.blender_service import (
    get_blender_service,
    BlenderTriggerFlags,
    BlenderCapability,
    SceneGraph
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/blender", tags=["Blender 3D Engine"])


class PipelineRequest(BaseModel):
    """Request to determine pipeline for a scene"""
    # Trigger flags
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
    
    # Additional options
    audio_driven: bool = False
    infinite_length: bool = False


class SceneGraphRequest(BaseModel):
    """Request to create a scene graph"""
    objects: List[Dict[str, Any]] = Field(default_factory=list)
    camera_path: Optional[Dict[str, Any]] = None
    motion_curves: List[Dict[str, Any]] = Field(default_factory=list)
    lighting_intent: Optional[Dict[str, Any]] = None
    physics_settings: Optional[Dict[str, Any]] = None
    render_settings: Optional[Dict[str, Any]] = None


class CreateJobRequest(BaseModel):
    """Request to create a Blender job"""
    scene_graph: SceneGraphRequest
    capabilities: List[str]
    upstream_engine: str = "framepack"
    downstream_engine: Optional[str] = None


@router.get("/info")
async def get_blender_info():
    """
    Get Blender engine information and capabilities
    
    Blender owns:
    - Physics (rigid body, cloth, fluid, particles)
    - Deterministic camera paths
    - True volumetric lighting
    - 3D environment assembly
    - Multi-pass rendering
    - Depth maps, Motion vectors
    - Exportable geometry
    - Simulation caching
    - Batch rendering
    
    Blender does NOT own:
    - Scene timing
    - Narrative pacing
    - Prompt interpretation
    - Identity logic
    - Engine routing
    """
    return {
        "engine": "Blender",
        "type": "Deterministic 3D Execution",
        "role": "World Builder, Physics Engine, Render Pipeline",
        "description": "Blender executes structured scene instructions. It does NOT interpret prompts or generate creatively.",
        "capabilities": [
            {
                "id": cap.value,
                "name": cap.value.replace("_", " ").title(),
                "description": get_capability_description(cap)
            }
            for cap in BlenderCapability
        ],
        "rules": {
            "rule_1": "Blender Never Starts a Scene - FramePack always starts",
            "rule_2": "Blender Cannot Override Visual Engines - matches their tone",
            "rule_3": "Blender Is Deterministic - same input = same output",
            "rule_4": "Blender Does Not Handle Identity - Mocha + Lynx handle that"
        },
        "trigger_flags": [
            "physical_simulation", "complex_camera_path", "3d_asset_required",
            "volumetric_lighting", "destruction", "rigid_body", "cloth", "fluid",
            "requires_spatial_consistency", "multi_angle_shot", "vfx_heavy"
        ]
    }


def get_capability_description(cap: BlenderCapability) -> str:
    """Get description for each capability"""
    descriptions = {
        BlenderCapability.RIGID_BODY: "Physics simulation for solid objects",
        BlenderCapability.CLOTH_SIMULATION: "Realistic cloth and fabric physics",
        BlenderCapability.FLUID_SIMULATION: "Liquid and fluid dynamics",
        BlenderCapability.PARTICLE_SYSTEM: "Particles, debris, and volumetric effects",
        BlenderCapability.VOLUMETRIC_LIGHTING: "True volumetric light rays and fog",
        BlenderCapability.CAMERA_PATH: "Deterministic camera choreography and orbits",
        BlenderCapability.ENVIRONMENT_3D: "3D environment and world building",
        BlenderCapability.MULTI_PASS_RENDER: "Separate render passes for compositing",
        BlenderCapability.DEPTH_MAP: "Depth information for post-processing",
        BlenderCapability.MOTION_VECTORS: "Motion blur and temporal effects",
        BlenderCapability.GEOMETRY_EXPORT: "Exportable 3D geometry",
        BlenderCapability.SIMULATION_CACHE: "Cached simulations for consistency",
        BlenderCapability.BATCH_RENDER: "Batch rendering for sequences"
    }
    return descriptions.get(cap, "")


@router.post("/check-routing")
async def check_blender_routing(request: PipelineRequest):
    """
    Check if Blender should be used for a scene
    
    Blender activates if ANY trigger flag is true
    """
    service = get_blender_service()
    
    flags = BlenderTriggerFlags(
        physical_simulation=request.physical_simulation,
        complex_camera_path=request.complex_camera_path,
        asset_3d_required=request.asset_3d_required,
        volumetric_lighting=request.volumetric_lighting,
        destruction=request.destruction,
        rigid_body=request.rigid_body,
        cloth=request.cloth,
        fluid=request.fluid,
        requires_spatial_consistency=request.requires_spatial_consistency,
        multi_angle_shot=request.multi_angle_shot,
        vfx_heavy=request.vfx_heavy
    )
    
    decision = service.check_blender_triggers(flags)
    
    return {
        "should_use_blender": decision.should_use_blender,
        "reason": decision.reason,
        "capabilities_needed": [c.value for c in decision.capabilities_needed],
        "pipeline_position": decision.pipeline_position
    }


@router.post("/get-pipeline")
async def get_pipeline(request: PipelineRequest):
    """
    Get the full rendering pipeline for a scene
    
    Pipeline Architecture:
    
    Standard Scene (No Physics):
    FramePack → WAN/UniAnimate → LTX (if needed) → HoloCine
    
    Physical Scene (With Blender):
    FramePack → WAN/UniAnimate → Blender → LTX (if needed) → HoloCine
    
    Audio-Driven Camera:
    Audio → WAN S2V → Blender → Visual engines
    """
    service = get_blender_service()
    
    flags = BlenderTriggerFlags(
        physical_simulation=request.physical_simulation,
        complex_camera_path=request.complex_camera_path,
        asset_3d_required=request.asset_3d_required,
        volumetric_lighting=request.volumetric_lighting,
        destruction=request.destruction,
        rigid_body=request.rigid_body,
        cloth=request.cloth,
        fluid=request.fluid,
        requires_spatial_consistency=request.requires_spatial_consistency,
        multi_angle_shot=request.multi_angle_shot,
        vfx_heavy=request.vfx_heavy
    )
    
    pipeline = service.get_pipeline_for_scene(
        flags=flags,
        audio_driven=request.audio_driven,
        infinite_length=request.infinite_length
    )
    
    return pipeline


@router.post("/create-scene-graph")
async def create_scene_graph(request: SceneGraphRequest):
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
    service = get_blender_service()
    
    scene = service.create_scene_graph(
        objects=request.objects,
        camera_path=request.camera_path,
        motion_curves=request.motion_curves,
        lighting_intent=request.lighting_intent,
        physics_settings=request.physics_settings,
        render_settings=request.render_settings
    )
    
    return {
        "scene_id": scene.scene_id,
        "scene_graph": scene.model_dump()
    }


@router.post("/create-job")
async def create_blender_job(request: CreateJobRequest):
    """
    Create a Blender execution job
    
    Jobs are placed in the middle of the pipeline:
    - Receives from upstream engine (FramePack, WAN)
    - Outputs to downstream engine (LTX, HoloCine)
    """
    service = get_blender_service()
    
    # Parse capabilities
    try:
        capabilities = [BlenderCapability(c) for c in request.capabilities]
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid capability: {e}")
    
    # Create scene graph
    scene = service.create_scene_graph(
        objects=request.scene_graph.objects,
        camera_path=request.scene_graph.camera_path,
        motion_curves=request.scene_graph.motion_curves,
        lighting_intent=request.scene_graph.lighting_intent,
        physics_settings=request.scene_graph.physics_settings,
        render_settings=request.scene_graph.render_settings
    )
    
    # Create job
    job = service.create_job(
        scene_graph=scene,
        capabilities=capabilities,
        upstream_engine=request.upstream_engine,
        downstream_engine=request.downstream_engine
    )
    
    return {
        "job_id": job.job_id,
        "status": job.status,
        "capabilities_used": [c.value for c in job.capabilities_used],
        "upstream_engine": job.upstream_engine,
        "downstream_engine": job.downstream_engine,
        "scene_id": scene.scene_id
    }


@router.get("/job/{job_id}")
async def get_job_status(job_id: str):
    """Get status of a Blender job"""
    service = get_blender_service()
    
    job = service.get_job_status(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "job_id": job.job_id,
        "status": job.status,
        "progress": job.progress,
        "capabilities_used": [c.value for c in job.capabilities_used],
        "upstream_engine": job.upstream_engine,
        "downstream_engine": job.downstream_engine,
        "output_path": job.output_path,
        "created_at": job.created_at.isoformat()
    }


@router.post("/resolve-conflict")
async def resolve_conflict(
    conflict_type: str,
    blender_value: str,
    other_engine: str,
    other_value: str
):
    """
    Resolve conflicts between Blender and other engines
    
    Resolution rules:
    - Blender vs WAN lighting: WAN defines tone, Blender executes
    - Blender vs LTX polish: LTX refines output, not geometry
    - Blender vs Infinite: Infinite manages memory, Blender manages space
    - Blender vs Audio: Audio controls timing, Blender controls motion curves
    
    Creator override still wins.
    """
    service = get_blender_service()
    
    resolution = service.resolve_conflict(
        conflict_type=conflict_type,
        blender_value=blender_value,
        other_engine=other_engine,
        other_value=other_value
    )
    
    return resolution


@router.get("/special-cases")
async def get_special_cases():
    """
    Get information about special use cases for Blender
    """
    return {
        "special_cases": [
            {
                "name": "Multi-Angle Hero Shot",
                "triggers": ["dynamic_camera_orbit", "slow_motion_debris", "3d_parallax"],
                "pipeline": "FramePack → WAN (lighting intent) → Blender (camera + physics) → LTX (polish)",
                "blender_role": "Camera choreography and physics simulation"
            },
            {
                "name": "Destruction / Environmental Collapse",
                "triggers": ["destruction", "rigid_body"],
                "pipeline": "AI engines create visual concept → Blender executes simulation",
                "blender_role": "Physics-accurate destruction simulation"
            },
            {
                "name": "Audio-Driven Camera",
                "triggers": ["audio_driven", "complex_camera_path"],
                "pipeline": "Audio → WAN S2V (motion curves) → Blender (camera animation) → Visual engines",
                "blender_role": "Execute motion curves as camera animation"
            },
            {
                "name": "Infinite Length + 3D Environment",
                "triggers": ["infinite_length", "3d_environment_required"],
                "pipeline": "SkyReel (continuity) + Blender (3D world cache) + LongLive (drift prevention)",
                "blender_role": "Spatial memory anchor - maintains persistent 3D world cache"
            }
        ]
    }


# ---- 3D Studio's real renderer (studio3d/studio.py). Off until STUDIO3D_ENABLED=1 is set on the server.
_queue = None


def studio_queue():
    global _queue
    if os.environ.get("STUDIO3D_ENABLED") != "1":
        raise HTTPException(status_code=503, detail="3D Studio rendering is not switched on yet")
    if _queue is None:
        from studio3d.studio import Queue
        _queue = Queue(os.environ.get("STUDIO3D_DIR", "/tmp/studio3d"))
    return _queue


class Render3DRequest(BaseModel):
    """People on the site choose from the ready actors; file paths are never accepted from the web."""
    actor: str = Field(default="tiger", max_length=40)
    act: str = Field(max_length=40)
    frames: int = Field(default=48, ge=1, le=240)
    width: int = Field(default=640, ge=160, le=1280)
    samples: int = Field(default=12, ge=1, le=32)
    preset: Optional[str] = Field(default=None, max_length=40)       # draft / standard / final or one of the person's own
    settings: Optional[Dict] = None                                    # one-off changes on top of the preset


# ---- render presets (studio3d/render_presets.py, after BetterRender): built-in draft/standard/final plus each
# person's own saved presets. Every preset is checked and held to the same caps as before (samples <= 32 from the site).
SITE_MAX_SAMPLES = 32


def _preset_dir():
    return os.environ.get("STUDIO3D_PRESET_DIR", os.path.join(os.environ.get("STUDIO3D_DIR", "/tmp/studio3d"), "render_presets"))


def _resolve_preset(user, name, settings):
    from studio3d import render_presets
    if not name and not settings: return None
    try:
        return render_presets.resolve(name, settings, render_presets.load(_preset_dir(), str(user["id"])), max_samples=SITE_MAX_SAMPLES)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/graphics-core")
def graphics_core_info(user: Dict = Depends(current_user)):
    """which hardware CreatorOne Graphics Core (wgpu) is using on this server: a graphics card, a software adapter or NumPy"""
    import graphics_core
    return graphics_core.info()


@router.get("/render-presets")
def list_render_presets(user: Dict = Depends(current_user)):
    from studio3d import render_presets
    return {"builtin": [{"name": k, "label": render_presets.LABELS[k], "settings": v} for k, v in render_presets.BUILTIN.items()],
            "mine": [{"name": k, "settings": v} for k, v in sorted(render_presets.load(_preset_dir(), str(user["id"])).items())],
            "fields": {k: ("bool" if v is bool else list(v)) for k, v in render_presets.FIELDS.items()}, "site_max_samples": SITE_MAX_SAMPLES}


class SavePresetRequest(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    settings: Dict


@router.post("/render-presets")
def save_render_preset(b: SavePresetRequest, user: Dict = Depends(current_user)):
    from studio3d import render_presets
    try:
        mine = render_presets.save(_preset_dir(), str(user["id"]), b.name, b.settings)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"saved": b.name, "mine": sorted(mine)}


@router.delete("/render-presets/{name}")
def delete_render_preset(name: str, user: Dict = Depends(current_user)):
    from studio3d import render_presets
    if not render_presets.delete(_preset_dir(), str(user["id"]), name):
        raise HTTPException(status_code=404, detail="no saved preset by that name")
    return {"deleted": name}


@router.post("/render")
def render_3d(b: Render3DRequest, user: Dict = Depends(current_user)):
    job = b.model_dump(exclude={"preset", "settings"})
    r = _resolve_preset(user, b.preset, b.settings)
    if r:
        job["render"] = r; job["samples"] = min(r["samples"], SITE_MAX_SAMPLES)
    try:
        return studio_queue().add(str(user["id"]), job)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


class Plan3DRequest(BaseModel):
    """A scene plan made in 3D Studio's scene editor (studio3d/codescene). From the web: no file paths and no code;
    people's own models come in through the asset library, not as paths."""
    plan: Dict = Field(...)
    engine: str = Field(default="threejs", pattern="^(threejs|playcanvas)$")   # preview page: Three.js or PlayCanvas


@router.post("/render-plan")
def render_3d_plan(b: Plan3DRequest, user: Dict = Depends(current_user)):
    plan = dict(b.plan)
    if any(t.get("kind") == "model" or "file" in t for t in plan.get("things", []) if isinstance(t, dict)):
        raise HTTPException(status_code=400, detail="models are added from your asset library, not by file path")
    plan["width"] = min(int(plan.get("width", 640)), 1280); plan["samples"] = min(int(plan.get("samples", 12)), 32)
    plan.pop("render", None)   # presets come only through the checked fields below, never raw from the plan
    r = _resolve_preset(user, plan.pop("preset", None), plan.pop("render_settings", None))
    if r: plan["render"] = r
    if plan.get("seconds", 4) * plan.get("fps", 24) > 240:
        raise HTTPException(status_code=400, detail="a film from the site is 240 frames at most")
    try:
        return studio_queue().add(str(user["id"]), {"plan": plan})
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/plan-preview")
def plan_preview(b: Plan3DRequest, user: Dict = Depends(current_user)):
    """the scene as a Three.js page that plays in the browser at once, plus geometry checks (nothing is drawn on the server)"""
    from studio3d.codescene import threejs, writer
    plan = dict(b.plan); bad = writer.check(plan)
    if bad: raise HTTPException(status_code=400, detail=bad[0])
    if b.engine == "playcanvas":
        from studio3d.codescene import playcanvas
        return {"html": playcanvas.to_html(plan), "problems": threejs.problems(plan), "engine": "playcanvas"}
    return {"html": threejs.to_html(plan), "problems": threejs.problems(plan)}


# ---- CreatorOne Interactive Graphics Engine (studio3d/codescene/playcanvas.py, PlayCanvas, MIT): live pages for a
# model or splat from the asset library and for the CineVerse 3D theater. The page never gets a web address from the
# server: it carries ASSET_TOKEN, and the browser puts in the blob/stream address it already has for the person.
ASSET_TOKEN = "__CREATORONE_ASSET_URL__"


class InteractiveRequest(BaseModel):
    view: str = Field(pattern="^(model|splat|theater)$")
    start: float = Field(default=0.0, ge=0, le=86400)
    title: str = Field(default="CreatorOne 3D", max_length=80)


@router.post("/interactive")
def interactive_page(b: InteractiveRequest, user: Dict = Depends(current_user)):
    from studio3d.codescene import playcanvas
    if b.view == "theater":
        html = playcanvas.theater_html(ASSET_TOKEN, b.start, b.title)
    else:
        html = playcanvas.asset_html(ASSET_TOKEN, b.view, b.title)
    return {"html": html, "token": ASSET_TOKEN, "engine": "playcanvas", "version": playcanvas.VERSION}


@router.get("/render/{job_id}")
def render_3d_status(job_id: str, user: Dict = Depends(current_user)):
    j = studio_queue().seen(str(user["id"]), job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Job not found")
    return j


@router.post("/render/{job_id}/cancel")
def render_3d_cancel(job_id: str, user: Dict = Depends(current_user)):
    j = studio_queue().cancel(str(user["id"]), job_id)
    if not j:
        raise HTTPException(status_code=404, detail="Job not found")
    return j


@router.get("/render/{job_id}/video")
def render_3d_video(job_id: str, user: Dict = Depends(current_user)):
    f = studio_queue().film(str(user["id"]), job_id)
    if not f:
        raise HTTPException(status_code=404, detail="Film not ready")
    return FileResponse(f, media_type="video/mp4")
