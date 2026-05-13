"""
CreatorOne v4.0 API Routes
==========================

CreatorOne = Cinematic Director & Orchestrator

No subsystem thinks. They execute.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
import logging

from services.creatorone_v4 import (
    get_creatorone_orchestrator,
    ENGINES,
    CONFLICT_LAWS,
    Layer
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/creatorone", tags=["CreatorOne v4.0"])


# =============================================================================
# Request Models
# =============================================================================

class GenerateRequest(BaseModel):
    """Request for content generation"""
    prompt: str
    requirements: Dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# ARCHITECTURE ENDPOINTS
# =============================================================================

@router.get("/architecture")
async def get_architecture():
    """Get the full CreatorOne v4.0 architecture"""
    orchestrator = get_creatorone_orchestrator()
    return orchestrator.get_architecture()


@router.get("/layers")
async def get_layers():
    """Get all pipeline layers"""
    return {
        "layers": [
            {"id": "I", "name": "Script Intelligence", "engines": ["awesome_claude_prompts", "numina"]},
            {"id": "II", "name": "Temporal Foundation", "engines": ["framepack", "ffgo", "realismotion"]},
            {"id": "III", "name": "Human & Identity", "engines": ["magahuman", "lynx", "mocha"]},
            {"id": "IV", "name": "Cinematic Planning", "engines": ["multishot"]},
            {"id": "V", "name": "Physical World", "engines": ["blender", "gptblender", "physical_realism"]},
            {"id": "VI", "name": "Motion & Performance", "engines": ["open_sora", "unianimate", "fastvideo"]},
            {"id": "VII", "name": "Facial Intelligence Stack", "engines": ["ovi", "emotionsync", "omnivoice", "syncmaster"]},
            {"id": "VIII", "name": "Audio System", "engines": ["heartlib"]},
            {"id": "IX", "name": "Continuity", "engines": ["skyreel", "longlive"]},
            {"id": "X", "name": "Output", "engines": ["encoder", "openxr"]}
        ]
    }


@router.get("/conflict-laws")
async def get_conflict_laws():
    """
    Get the conflict resolution laws.
    
    Each domain has ONE final authority:
    - Timing → OVI
    - Emotion → EmotionSync
    - Voice Detail → OmniVoice
    - Face Output → SyncMaster
    - Identity → Lynx
    - Geometry → Blender
    - Motion Path → RealisMotion
    - Execution → Open-Sora
    - Direction → CreatorOne
    """
    return {
        "laws": CONFLICT_LAWS,
        "principle": "Each domain has ONE final authority. Nothing overlaps. Nothing improvises."
    }


@router.get("/final-truth")
async def get_final_truth():
    """Get the final system truth"""
    return {
        "truth": [
            "CreatorOne directs",
            "Script Intelligence understands intent",
            "NUMINA reasons through the prompt",
            "FramePack defines beginning and end",
            "MagaHuman creates humans",
            "Lynx locks and preserves identity",
            "FFGO sets the first frame",
            "Multishot plans shots",
            "RealisMotion controls the timeline",
            "Blender builds reality",
            "GPTBlender enhances it",
            "Physical modeling enforces realism",
            "Open-Sora executes motion",
            "UniAnimate performs characters",
            "Mocha refines motion transfer",
            "OVI sets timing",
            "EmotionSync brings emotion",
            "OmniVoice understands the voice",
            "SyncMaster perfects the face",
            "HeartLib composes the score",
            "SkyReel preserves scene continuity",
            "LongLive preserves the entire story",
            "FastVideo accelerates processing",
            "OpenXR displays the world"
        ],
        "law": "Nothing overlaps. Nothing improvises."
    }


# =============================================================================
# ENGINE ENDPOINTS
# =============================================================================

@router.get("/engines")
async def list_engines():
    """List all engines in the pipeline"""
    engines_list = []
    
    for engine_id, engine_data in ENGINES.items():
        engines_list.append({
            "id": engine_id,
            "layer": engine_data["layer"].value if isinstance(engine_data["layer"], Layer) else str(engine_data["layer"]),
            "role": engine_data["role"],
            "authority": engine_data.get("authority").value if engine_data.get("authority") else None
        })
    
    return {"engines": engines_list, "total": len(engines_list)}


@router.get("/engines/{engine_id}")
async def get_engine(engine_id: str):
    """Get details for a specific engine"""
    orchestrator = get_creatorone_orchestrator()
    details = orchestrator.get_engine_details(engine_id)
    
    if not details:
        raise HTTPException(status_code=404, detail=f"Engine {engine_id} not found")
    
    return details


@router.get("/engines/layer/{layer_num}")
async def get_engines_by_layer(layer_num: str):
    """Get all engines in a specific layer (I, II, III, etc.)"""
    layer_mapping = {
        "I": "script_intelligence",
        "II": "temporal_foundation",
        "III": "human_identity",
        "IV": "cinematic_planning",
        "V": "physical_world",
        "VI": "motion_performance",
        "VII": "facial_intelligence",
        "VIII": "audio_system",
        "IX": "continuity",
        "X": "output"
    }
    
    layer_key = layer_mapping.get(layer_num.upper())
    if not layer_key:
        raise HTTPException(status_code=400, detail=f"Invalid layer: {layer_num}")
    
    engines = []
    for engine_id, engine_data in ENGINES.items():
        layer = engine_data["layer"]
        layer_value = layer.value if isinstance(layer, Layer) else str(layer)
        if layer_value == layer_key:
            engines.append({
                "id": engine_id,
                "role": engine_data["role"],
                "authority": engine_data.get("authority").value if engine_data.get("authority") else None
            })
    
    return {"layer": layer_num, "engines": engines}


# =============================================================================
# FACIAL INTELLIGENCE STACK
# =============================================================================

@router.get("/facial-stack")
async def get_facial_stack():
    """
    Get the full Facial Intelligence Stack breakdown.
    
    1. Timing Authority (OVI) - defines when speech happens
    2. Emotion Layer (EmotionSync) - facial expressions, emotional transitions
    3. Voice Intelligence (OmniVoice) - phonemes, tone, vocal emotion
    4. Final Face Fusion (SyncMaster) - adaptive fusion engine
    5. Final Identity Correction (Lynx)
    """
    return {
        "stack": {
            "1_timing_authority": {
                "engine": "OVI Video",
                "defines": ["when speech happens"],
                "authority": "timing"
            },
            "2_emotion_layer": {
                "engine": "EmotionSync Core",
                "pipeline": [
                    "Face Base → SadTalker",
                    "+ Motion → First Order Motion",
                    "+ Emotion → EMOCA",
                    "+ Tracking → MediaPipe + OpenFace",
                    "+ Lips (override) → Wav2Lip (FINAL OVERRIDE)"
                ],
                "owns": ["facial_expressions", "emotional_transitions", "facial_motion_dynamics", "tracking_precision"],
                "does_not_own": ["timing", "phoneme_detail", "final_face_output"],
                "authority": "emotion"
            },
            "3_voice_intelligence": {
                "engine": "OmniVoice",
                "owns": ["phonemes", "tone", "vocal_emotion"],
                "authority": "voice_detail"
            },
            "4_final_face_fusion": {
                "engine": "SyncMaster — Adaptive Fusion Engine",
                "internal_stack": {
                    "base": "MuseTalk (ALWAYS ON)",
                    "mouth_region": "Wav2Lip (conditional)",
                    "motion_refinement": "LatentSync (conditional)",
                    "expression_layer": "SadTalker (conditional)"
                },
                "fusion_logic": [
                    "Base Face (MuseTalk)",
                    "→ Mouth Region → Wav2Lip",
                    "→ Motion Refinement → LatentSync",
                    "→ Expression Layer → SadTalker",
                    "→ Final Adaptive Blend"
                ],
                "owns": ["final_face_output", "lip_accuracy", "micro_detail_refinement", "stability"],
                "hard_rules": [
                    "SyncMaster is final authority on face",
                    "Cannot override timing (OVI)",
                    "Cannot break identity (Lynx)"
                ],
                "authority": "face_output"
            },
            "5_final_identity_correction": {
                "engine": "Lynx",
                "role": "Post-pass identity correction",
                "authority": "identity"
            }
        }
    }


# =============================================================================
# EXECUTION ENDPOINTS
# =============================================================================

@router.post("/generate")
async def generate_content(request: GenerateRequest):
    """
    Execute the full CreatorOne pipeline.
    
    FULL PIPELINE:
    Creator Input
    → Script Intelligence (Prompts + NUMINA)
    → CreatorOne
    → FramePack (Start + End)
    → MagaHuman → Lynx (anchor)
    → FFGO → Multishot → RealisMotion
    → Blender → GPTBlender
    → Open-Sora → FastVideo
    → UniAnimate → FastVideo
    → Mocha
    → OVI → EmotionSync → OmniVoice
    → SyncMaster → FastVideo → Lynx (final)
    → HeartLib
    → SkyReel → LongLive
    → Output → OpenXR / Encoder
    """
    orchestrator = get_creatorone_orchestrator()
    
    execution = orchestrator.execute_pipeline(
        user_prompt=request.prompt,
        requirements=request.requirements
    )
    
    return {
        "execution_id": execution.execution_id,
        "success": execution.success,
        "prompt": execution.user_prompt,
        "requirements": execution.requirements,
        "engines_executed": len(execution.completed_engines),
        "execution_order": execution.execution_order,
        "engine_results": {
            engine_id: {
                "layer": status.layer,
                "status": status.status,
                "authority": status.authority,
                "output_hash": status.output_hash
            }
            for engine_id, status in execution.engine_statuses.items()
        },
        "output": execution.final_output
    }


@router.get("/executions")
async def list_executions(limit: int = 20):
    """Get recent pipeline executions"""
    orchestrator = get_creatorone_orchestrator()
    
    executions = orchestrator.executions[-limit:]
    
    return {
        "executions": [
            {
                "execution_id": e.execution_id,
                "created_at": e.created_at.isoformat(),
                "prompt": e.user_prompt[:100] + "..." if len(e.user_prompt) > 100 else e.user_prompt,
                "success": e.success,
                "engines_executed": len(e.completed_engines)
            }
            for e in reversed(executions)
        ],
        "total": len(orchestrator.executions)
    }


@router.get("/executions/{execution_id}")
async def get_execution(execution_id: str):
    """Get details of a specific execution"""
    orchestrator = get_creatorone_orchestrator()
    
    execution = next(
        (e for e in orchestrator.executions if e.execution_id == execution_id),
        None
    )
    
    if not execution:
        raise HTTPException(status_code=404, detail="Execution not found")
    
    return {
        "execution_id": execution.execution_id,
        "created_at": execution.created_at.isoformat(),
        "prompt": execution.user_prompt,
        "requirements": execution.requirements,
        "success": execution.success,
        "completed": execution.completed,
        "execution_order": execution.execution_order,
        "completed_engines": execution.completed_engines,
        "engine_statuses": {
            engine_id: {
                "layer": status.layer,
                "status": status.status,
                "authority": status.authority,
                "started_at": status.started_at.isoformat() if status.started_at else None,
                "completed_at": status.completed_at.isoformat() if status.completed_at else None,
                "output_hash": status.output_hash,
                "error": status.error
            }
            for engine_id, status in execution.engine_statuses.items()
        },
        "final_output": execution.final_output
    }


# =============================================================================
# PIPELINE DIAGRAM
# =============================================================================

@router.get("/pipeline-diagram")
async def get_pipeline_diagram():
    """Get visual pipeline diagram"""
    return {
        "diagram": """
╔═══════════════════════════════════════════════════════════════════════════════╗
║              CREATORONE INTERNAL ROUTING ARCHITECTURE v4.0                    ║
║                     Cinematic Director & Orchestrator                          ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║   Creator Input                                                               ║
║        │                                                                      ║
║        ▼                                                                      ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  I. SCRIPT INTELLIGENCE                                              │     ║
║   │     awesome-claude-prompts → NUMINA → Scene Graph                   │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  II. TEMPORAL FOUNDATION                                             │     ║
║   │     FramePack (start/end) → FFGO (first frame) → RealisMotion       │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                   ┌─────────────┴─────────────┐                               ║
║                   │                           │                               ║
║                   ▼                           ▼                               ║
║   ┌─────────────────────────┐   ┌─────────────────────────┐                   ║
║   │  III. HUMAN & IDENTITY  │   │  IV. CINEMATIC PLANNING │                   ║
║   │     MagaHuman           │   │     Multishot           │                   ║
║   │     Lynx (anchor)       │   └───────────┬─────────────┘                   ║
║   │     Mocha               │               │                                 ║
║   └───────────┬─────────────┘               │                                 ║
║               │                             │                                 ║
║               └─────────────┬───────────────┘                                 ║
║                             │                                                 ║
║                             ▼                                                 ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  V. PHYSICAL WORLD                                                   │     ║
║   │     Blender → GPTBlender → Physical Realism                         │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  VI. MOTION & PERFORMANCE                                            │     ║
║   │     Open-Sora → UniAnimate → FastVideo                              │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  VII. FACIAL INTELLIGENCE STACK                                      │     ║
║   │     OVI (timing) → EmotionSync → OmniVoice → SyncMaster             │     ║
║   │                                                                      │     ║
║   │     SyncMaster Internal:                                             │     ║
║   │     MuseTalk → Wav2Lip → LatentSync → SadTalker → Blend            │     ║
║   │                                                                      │     ║
║   │     → Lynx (final identity correction)                              │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  VIII. AUDIO SYSTEM                                                  │     ║
║   │     HeartLib (music, score, emotional audio)                        │     ║
║   │     Mix Priority: Dialogue > Music > Ambient                        │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  IX. CONTINUITY                                                      │     ║
║   │     SkyReel (scene) → LongLive (story)                              │     ║
║   └─────────────────────────────┬───────────────────────────────────────┘     ║
║                                 │                                             ║
║                                 ▼                                             ║
║   ┌─────────────────────────────────────────────────────────────────────┐     ║
║   │  X. OUTPUT                                                           │     ║
║   │     Encoder (standard) │ OpenXR (VR/immersive)                      │     ║
║   └─────────────────────────────────────────────────────────────────────┘     ║
║                                                                               ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║  CONFLICT LAWS:                                                               ║
║  Timing→OVI | Emotion→EmotionSync | Voice→OmniVoice | Face→SyncMaster        ║
║  Identity→Lynx | Geometry→Blender | Motion→RealisMotion | Execution→Open-Sora║
║  Direction→CreatorOne                                                         ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║  Nothing overlaps. Nothing improvises.                                        ║
╚═══════════════════════════════════════════════════════════════════════════════╝
        """,
        "version": "v4.0 — Final System"
    }


# =============================================================================
# STATS
# =============================================================================

@router.get("/stats")
async def get_stats():
    """Get CreatorOne statistics"""
    orchestrator = get_creatorone_orchestrator()
    return orchestrator.get_stats()
