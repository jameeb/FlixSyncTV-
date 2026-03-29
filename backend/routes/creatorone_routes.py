"""
🎬 CreatorOne Perfect Architecture API Routes

A deterministic AI-directed film production engine with modular output formats.

Endpoints expose the clean layered architecture:
- Authority Layer (CreatorOne)
- Memory Layer (FramePack)
- Physical Reality Layer (Blender)
- Performance Layer (WAN/UniAnimate)
- Refinement Layer (LTX)
- Output Layer (Film/VR)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.creatorone_architecture import (
    get_creatorone_pipeline,
    CreatorOneAuthority,
    FramePackMemory,
    PerformanceLayer,
    RefinementLayer,
    OutputLayer,
    CreatorOneIntent,
    OutputFormat,
    PerformanceRequest,
    RefinementRequest,
    OutputRequest
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/creatorone", tags=["CreatorOne Architecture"])


# ============================================================================
# Request/Response Models
# ============================================================================

class DecisionRequest(BaseModel):
    """Request for CreatorOne to make a creative decision"""
    user_input: str
    duration_seconds: float = 10.0
    requirements: Dict[str, Any] = Field(default_factory=dict)


class PipelineExecuteRequest(BaseModel):
    """Request to execute the full production pipeline"""
    user_input: str
    duration_seconds: float = 10.0
    requirements: Dict[str, Any] = Field(default_factory=dict)
    output_format: str = "film_encode"  # "film_encode" or "vr_openxr"


class WorldStateRequest(BaseModel):
    """Request to create a world state in FramePack"""
    scene_graph: Dict[str, Any]
    characters: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    assets: List[str] = Field(default_factory=list)


class PerformanceSynthesizeRequest(BaseModel):
    """Request for motion synthesis"""
    character_ids: List[str]
    motion_type: str = "walk"
    intensity: float = Field(default=0.5, ge=0.0, le=1.0)
    style_preset: str = "cinematic"
    blender_world_ref: Optional[str] = None


class RefinementPolishRequest(BaseModel):
    """Request for LTX refinement"""
    frame_refs: List[str]
    texture_enhancement: float = Field(default=0.5, ge=0.0, le=1.0)
    micro_expression_polish: bool = True
    lighting_refinement: float = Field(default=0.3, ge=0.0, le=1.0)
    temporal_smoothing: float = Field(default=0.5, ge=0.0, le=1.0)
    emotion_amplification: float = Field(default=0.2, ge=0.0, le=1.0)


class OutputEncodeRequest(BaseModel):
    """Request for output encoding"""
    refined_frames: List[str]
    format: str = "film_encode"
    resolution: List[int] = Field(default=[1920, 1080])
    fps: int = 24
    codec: str = "h264"
    vr_runtime: Optional[str] = None


# ============================================================================
# Architecture Info Endpoint
# ============================================================================

@router.get("/architecture")
async def get_architecture():
    """
    Get the complete CreatorOne architecture documentation.
    
    This is a PRODUCTION SYSTEM, not a toy.
    """
    return {
        "name": "CreatorOne — Perfect Architecture",
        "type": "Deterministic AI-Directed Film Production Engine",
        "layers": [
            {
                "layer": "I. Authority Layer",
                "name": "CreatorOne",
                "role": "Cinematic Director & Orchestrator (The Brain)",
                "owns": [
                    "Intent interpretation",
                    "Routing logic", 
                    "Engine activation",
                    "Shot sequencing",
                    "Timeline control"
                ],
                "never": ["Renders", "Animates", "Simulates", "Displays"],
                "summary": "It only DECIDES."
            },
            {
                "layer": "II. Memory Layer",
                "name": "FramePack",
                "role": "Structured World Memory",
                "owns": [
                    "Scene graphs",
                    "Character state",
                    "Timeline state",
                    "Shot history",
                    "Asset references"
                ],
                "guarantees": ["Continuity", "Determinism", "Reproducibility"],
                "never": ["Renders", "Stylizes", "Simulates physics"]
            },
            {
                "layer": "III. Physical Reality Layer",
                "name": "Blender",
                "role": "World Compiler",
                "owns": [
                    "Geometry",
                    "Lighting",
                    "Cameras",
                    "Lens properties",
                    "Depth maps",
                    "Physics simulation",
                    "Spatial continuity"
                ],
                "never": [
                    "Reads prompts",
                    "Makes creative decisions",
                    "Controls emotion",
                    "Determines pacing"
                ],
                "summary": "Blender executes physical law ONLY."
            },
            {
                "layer": "III-A. Audio Layer (Parallel)",
                "name": "HeartMuLa",
                "role": "AI Music & Sound Generation",
                "owns": [
                    "Background music generation",
                    "Song creation with lyrics",
                    "Sound design",
                    "Audio-video synchronization",
                    "Mood-based scoring",
                    "Multilingual lyrics support"
                ],
                "never": [
                    "Video rendering",
                    "Visual effects",
                    "Camera control",
                    "Scene composition"
                ],
                "summary": "HeartMuLa generates audio PARALLEL to visual layers.",
                "features": {
                    "genres": ["pop", "rock", "electronic", "cinematic", "orchestral", "ambient"],
                    "max_duration": "6 minutes",
                    "languages": ["English", "Chinese", "Japanese", "Korean", "Spanish"],
                    "output_format": "WAV 44.1kHz"
                }
            },
            {
                "layer": "III-B. Human Synthesis Layer",
                "name": "deVinic MagaHuman",
                "role": "Human Asset Generator",
                "owns": [
                    "Facial structure",
                    "Skin detail (pores, wrinkles, subsurface)",
                    "Base body mesh",
                    "Identity consistency seed",
                    "Photoreal human generation",
                    "Texture maps (diffuse, normal, specular)"
                ],
                "never": [
                    "Motion",
                    "Animation",
                    "Acting",
                    "Timing",
                    "Emotion",
                    "Lip sync"
                ],
                "summary": "MagaHuman creates humans BEFORE animation. UniAnimate performs.",
                "triggers": [
                    "human_present = true",
                    "identity_locked = true",
                    "high facial realism required",
                    "close-up shots / dialogue scenes",
                    "custom character specified"
                ],
                "hard_rules": [
                    "Must run BEFORE UniAnimate",
                    "Never runs after animation",
                    "Output is authoritative identity base",
                    "Only Lynx can correct facial structure",
                    "WAN-Animate cannot use MagaHuman outputs (style conflict)"
                ],
                "integrations": {
                    "UniAnimate": "MagaHuman creates, UniAnimate animates",
                    "Lynx": "MagaHuman generates identity, Lynx locks across scenes",
                    "Blender": "MagaHuman outputs rigged model for Blender"
                }
            },
            {
                "layer": "IV. Performance Layer",
                "name": "WAN / UniAnimate / WAN-Animate",
                "role": "Motion & Animation",
                "owns": [
                    "Motion synthesis",
                    "Character animation",
                    "Performance timing",
                    "Stylization pass"
                ],
                "never": [
                    "Modify world layout",
                    "Change cameras",
                    "Alter physics"
                ],
                "summary": "They animate INSIDE Blender's world."
            },
            {
                "layer": "V. Refinement Layer",
                "name": "LTX",
                "role": "Final Visual Refinement",
                "owns": [
                    "Texture enhancement",
                    "Facial micro-expression polish",
                    "Lighting refinement",
                    "Temporal smoothing",
                    "Emotion amplification"
                ],
                "never": [
                    "Change blocking",
                    "Alter composition",
                    "Modify geometry"
                ],
                "summary": "It polishes — it does NOT rewrite."
            },
            {
                "layer": "VI. Output Layer",
                "name": "Film Encode / VR",
                "role": "Final Output (Strictly Isolated)",
                "outputs": {
                    "film": "Blender → LTX → Encode → Screen",
                    "vr": "Blender → LTX → OpenXR → Monado → Headset"
                },
                "vr_rules": [
                    "VR never modifies scenes",
                    "VR never changes cameras",
                    "VR never touches memory",
                    "VR is projection ONLY"
                ]
            }
        ],
        "pipeline_flow": "CreatorOne → FramePack → [MagaHuman] → [HeartMuLa + Blender + UniAnimate] → LTX → Output",
        "hard_laws": [
            "1. No engine owns more than one domain",
            "2. Physical reality is deterministic",
            "3. Creative authority exists only at the top",
            "4. Memory is immutable during rendering",
            "5. Output layers cannot modify generation layers",
            "6. VR is display-only",
            "7. Hardware abstraction happens after render"
        ],
        "guarantees": [
            "Clear authority boundaries",
            "No overlapping responsibilities",
            "No circular dependencies",
            "No prompt leakage",
            "No engine confusion",
            "Hardware independence",
            "Scalability"
        ]
    }


# ============================================================================
# Authority Layer Endpoints (CreatorOne)
# ============================================================================

@router.post("/authority/decide")
async def make_decision(request: DecisionRequest):
    """
    CreatorOne makes a creative decision.
    
    This is the ONLY place where user intent is interpreted.
    CreatorOne decides - other layers execute.
    """
    pipeline = get_creatorone_pipeline()
    
    decision = pipeline.authority.make_decision(
        user_input=request.user_input,
        duration_seconds=request.duration_seconds,
        requirements=request.requirements
    )
    
    return {
        "decision_id": decision.decision_id,
        "interpreted_intent": decision.interpreted_intent.value,
        "confidence": decision.confidence,
        "engines_to_activate": decision.engines_to_activate,
        "routing_rationale": decision.routing_rationale,
        "shot_sequence": decision.shot_sequence,
        "shot_count": decision.shot_count,
        "timeline": decision.timeline,
        "total_duration": decision.total_duration_seconds,
        "constraints": decision.constraints
    }


@router.get("/authority/intents")
async def get_intent_types():
    """Get all intent types CreatorOne can interpret"""
    return {
        "intents": [
            {"id": intent.value, "name": intent.value.replace("_", " ").title()}
            for intent in CreatorOneIntent
        ]
    }


# ============================================================================
# Memory Layer Endpoints (FramePack)
# ============================================================================

@router.post("/memory/create-state")
async def create_world_state(request: WorldStateRequest):
    """
    Create a new world state in FramePack.
    
    FramePack guarantees continuity, determinism, and reproducibility.
    """
    pipeline = get_creatorone_pipeline()
    
    state = pipeline.memory.create_world_state(
        scene_graph=request.scene_graph,
        characters=request.characters,
        assets=request.assets
    )
    
    return {
        "state_id": state.state_id,
        "timestamp": state.timestamp.isoformat(),
        "is_locked": state.is_locked
    }


@router.post("/memory/lock/{state_id}")
async def lock_state(state_id: str):
    """
    Lock a world state for rendering.
    
    LAW 4: Memory is immutable during rendering.
    """
    pipeline = get_creatorone_pipeline()
    
    success = pipeline.memory.lock_state_for_rendering(state_id)
    
    if not success:
        raise HTTPException(status_code=404, detail="State not found")
    
    return {"state_id": state_id, "locked": True}


@router.get("/memory/state/{state_id}")
async def get_world_state(state_id: str):
    """Get a world state from FramePack"""
    pipeline = get_creatorone_pipeline()
    
    state = pipeline.memory.get_state(state_id)
    
    if not state:
        raise HTTPException(status_code=404, detail="State not found")
    
    return {
        "state_id": state.state_id,
        "timestamp": state.timestamp.isoformat(),
        "scene_graph": state.scene_graph,
        "characters": state.characters,
        "assets": state.assets,
        "is_locked": state.is_locked
    }


# ============================================================================
# Performance Layer Endpoints (WAN/UniAnimate)
# ============================================================================

@router.post("/performance/synthesize")
async def synthesize_motion(request: PerformanceSynthesizeRequest):
    """
    Synthesize motion for characters.
    
    Performance layer animates INSIDE Blender's world.
    It NEVER modifies world layout, cameras, or physics.
    """
    pipeline = get_creatorone_pipeline()
    
    perf_request = PerformanceRequest(
        character_ids=request.character_ids,
        motion_type=request.motion_type,
        intensity=request.intensity,
        style_preset=request.style_preset,
        blender_world_ref=request.blender_world_ref
    )
    
    result = pipeline.performance.synthesize_motion(
        request=perf_request,
        world_constraints={}
    )
    
    return result


@router.get("/performance/engines")
async def get_performance_engines():
    """Get available performance/animation engines"""
    return {
        "engines": [
            {
                "id": "wan",
                "name": "WAN",
                "best_for": ["Action sequences", "Dynamic motion", "Fast movement"]
            },
            {
                "id": "unianimate",
                "name": "UniAnimate",
                "best_for": ["Dialogue scenes", "Subtle performance", "Emotional moments"]
            },
            {
                "id": "wan_animate",
                "name": "WAN-Animate",
                "best_for": ["Audio-driven animation", "Lip sync", "Musical sequences"]
            }
        ]
    }


# ============================================================================
# Refinement Layer Endpoints (LTX)
# ============================================================================

@router.post("/refinement/polish")
async def polish_frames(request: RefinementPolishRequest):
    """
    Apply final visual polish with LTX.
    
    LTX polishes - it does NOT rewrite.
    It NEVER changes blocking, composition, or geometry.
    """
    pipeline = get_creatorone_pipeline()
    
    refine_request = RefinementRequest(
        input_frames=request.frame_refs,
        texture_enhancement=request.texture_enhancement,
        micro_expression_polish=request.micro_expression_polish,
        lighting_refinement=request.lighting_refinement,
        temporal_smoothing=request.temporal_smoothing,
        emotion_amplification=request.emotion_amplification
    )
    
    result = pipeline.refinement.refine(refine_request)
    
    return result


# ============================================================================
# Output Layer Endpoints (Film/VR)
# ============================================================================

@router.post("/output/encode")
async def encode_output(request: OutputEncodeRequest):
    """
    Encode/project the final output.
    
    LAW 5: Output layers cannot modify generation layers.
    LAW 6: VR is display-only.
    LAW 7: Hardware abstraction happens after render.
    """
    pipeline = get_creatorone_pipeline()
    
    output_format = OutputFormat.VR_OPENXR if request.format == "vr_openxr" else OutputFormat.FILM_ENCODE
    
    out_request = OutputRequest(
        refined_frames=request.refined_frames,
        format=output_format,
        resolution=tuple(request.resolution),
        fps=request.fps,
        codec=request.codec,
        vr_runtime=request.vr_runtime
    )
    
    result = pipeline.output.output(out_request)
    
    return result


@router.get("/output/formats")
async def get_output_formats():
    """Get available output formats"""
    return {
        "formats": [
            {
                "id": "film_encode",
                "name": "Standard Film Output",
                "pipeline": "Blender → LTX → Encode → Screen",
                "description": "Deterministic cinematic film"
            },
            {
                "id": "vr_openxr",
                "name": "Immersive VR Output",
                "pipeline": "Blender → LTX → OpenXR → Monado → Headset",
                "description": "Optional hardware extension (display-only)",
                "vr_rules": [
                    "VR never modifies scenes",
                    "VR never changes cameras",
                    "VR never touches memory",
                    "VR is projection ONLY"
                ]
            }
        ]
    }


# ============================================================================
# Full Pipeline Execution
# ============================================================================

@router.post("/pipeline/execute")
async def execute_pipeline(request: PipelineExecuteRequest):
    """
    Execute the complete CreatorOne production pipeline.
    
    Flow:
    CreatorOne → FramePack → Blender → WAN/UniAnimate → LTX → Output Layer
    
    Nothing loops backward.
    No runtime mutation.
    No viewer interference.
    """
    pipeline = get_creatorone_pipeline()
    
    output_format = OutputFormat.VR_OPENXR if request.output_format == "vr_openxr" else OutputFormat.FILM_ENCODE
    
    result = pipeline.execute(
        user_input=request.user_input,
        duration=request.duration_seconds,
        requirements=request.requirements,
        output_format=output_format
    )
    
    return result


@router.get("/pipeline/diagram")
async def get_pipeline_diagram():
    """Get the clean system diagram"""
    return {
        "diagram": """
┌─────────────────────────────────────────────────────────────────┐
│                    CREATORONE PIPELINE                          │
├─────────────────────────────────────────────────────────────────┤
│                                                                 │
│   ┌──────────────┐                                              │
│   │  CreatorOne  │  ← Authority Layer (DECIDES)                 │
│   │   (Brain)    │                                              │
│   └──────┬───────┘                                              │
│          │                                                      │
│          ▼                                                      │
│   ┌──────────────┐                                              │
│   │  FramePack   │  ← Memory Layer (STORES)                     │
│   │   (Memory)   │                                              │
│   └──────┬───────┘                                              │
│          │                                                      │
│          ▼                                                      │
│   ┌──────────────┐                                              │
│   │   Blender    │  ← Physical Reality Layer (COMPILES)         │
│   │   (World)    │                                              │
│   └──────┬───────┘                                              │
│          │                                                      │
│          ▼                                                      │
│   ┌──────────────┐                                              │
│   │ WAN/UniAnim  │  ← Performance Layer (ANIMATES)              │
│   │ (Animation)  │                                              │
│   └──────┬───────┘                                              │
│          │                                                      │
│          ▼                                                      │
│   ┌──────────────┐                                              │
│   │     LTX      │  ← Refinement Layer (POLISHES)               │
│   │   (Polish)   │                                              │
│   └──────┬───────┘                                              │
│          │                                                      │
│          ▼                                                      │
│   ┌──────────────┐                                              │
│   │   Output     │  ← Output Layer (ENCODES/PROJECTS)           │
│   │  Film / VR   │                                              │
│   └──────────────┘                                              │
│                                                                 │
│   Nothing loops backward. No runtime mutation.                  │
│   No viewer interference.                                       │
│                                                                 │
└─────────────────────────────────────────────────────────────────┘
        """,
        "flow": [
            "CreatorOne (Authority)",
            "FramePack (Memory)",
            "Blender (Physical Reality)",
            "WAN/UniAnimate (Performance)",
            "LTX (Refinement)",
            "Output (Film/VR)"
        ]
    }
