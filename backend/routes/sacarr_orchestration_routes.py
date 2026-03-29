"""
S.A.C.A.R.R. Orchestration API Routes
=====================================

The SUPREME entry point for all CreatorOne generation requests.

Flow:
User Input → MiniMax (Parse) → OpenClaw (Route) → Nemoclaw (Execute) → Output

This is NON-NEGOTIABLE LAW.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Dict, Any, Optional, List
import logging

from services.sacarr_orchestrator import (
    get_orchestration_system,
    IntentCategory,
    ExecutionStatus
)
from services.sacarr_compliance_service import get_sacarr_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sacarr-orchestration", tags=["S.A.C.A.R.R. Orchestration"])


# =============================================================================
# Request/Response Models
# =============================================================================

class GenerationRequest(BaseModel):
    """Request for content generation through S.A.C.A.R.R."""
    user_input: str
    requirements: Dict[str, Any] = Field(default_factory=dict)
    
    # Common requirement shortcuts
    duration_seconds: float = 10.0
    human_present: bool = False
    physics_enabled: bool = False
    music_required: bool = False
    identity_locked: bool = False
    close_up: bool = False
    dialogue_scene: bool = False


class InterpretRequest(BaseModel):
    """Request for MiniMax interpretation only"""
    user_input: str
    requirements: Dict[str, Any] = Field(default_factory=dict)


class RouteRequest(BaseModel):
    """Request for OpenClaw routing (requires scene graph ID)"""
    scene_graph_id: str
    user_input: str
    requirements: Dict[str, Any] = Field(default_factory=dict)


# =============================================================================
# System Status & Info
# =============================================================================

@router.get("/status")
async def get_system_status():
    """Get the S.A.C.A.R.R. orchestration system status"""
    system = get_orchestration_system()
    return system.get_system_status()


@router.get("/architecture")
async def get_architecture():
    """Get the S.A.C.A.R.R. architecture documentation"""
    return {
        "name": "S.A.C.A.R.R. Orchestration System",
        "description": "The SUPREME LAW governing the CreatorOne pipeline",
        "flow": "User Input → MiniMax (Parse) → OpenClaw (Route) → Nemoclaw (Execute) → Output",
        "components": [
            {
                "id": "minimax",
                "name": "MiniMax M2.1",
                "role": "The Interpreter",
                "description": "Parses user intent into structured scene graphs",
                "rules": [
                    "This is the ONLY component that reads raw user input",
                    "Output MUST be a structured SceneGraph",
                    "No freeform execution allowed",
                    "Every request is hashed for reproducibility"
                ],
                "never": ["Routes", "Executes", "Renders"]
            },
            {
                "id": "openclaw",
                "name": "OpenClaw",
                "role": "The Orchestrator",
                "description": "Deterministic routing between engines",
                "rules": [
                    "Only accepts SceneGraphs (from MiniMax)",
                    "Routes are deterministic (same input = same route)",
                    "Engine boundaries are NEVER violated",
                    "Parallel execution is explicitly defined"
                ],
                "never": ["Interprets user input", "Executes engines", "Modifies scene data"]
            },
            {
                "id": "nemoclaw",
                "name": "Nemoclaw",
                "role": "The Security Sandbox",
                "description": "Isolated execution with full auditability",
                "rules": [
                    "Only accepts RoutingPlans (from OpenClaw)",
                    "Each engine runs in isolation",
                    "No cross-engine communication except through defined routes",
                    "Every action is logged"
                ],
                "never": ["Interprets user input", "Creates routes", "Allows unauthorized engine access"]
            }
        ],
        "sacarr_meaning": {
            "S": "Structure Enforcement — All inputs converted to scene graphs",
            "A": "Authority Isolation — Each engine has one job only",
            "C": "Constraint Validation — Every stage must pass validation",
            "A2": "Auditability — Every action logged with full traceability",
            "R": "Reproducibility — Same input = same output",
            "R2": "Resilience — Fail-soft with fallback routes"
        },
        "law": "NOTHING bypasses this system"
    }


@router.get("/engines")
async def get_engine_domains():
    """Get engine domain ownership information"""
    from services.sacarr_orchestrator import OpenClawOrchestrator
    
    return {
        "domains": OpenClawOrchestrator.DOMAIN_OWNERSHIP,
        "incompatibilities": [
            {"engines": list(inc), "reason": "Style conflict prevents combined use"}
            for inc in OpenClawOrchestrator.INCOMPATIBILITIES
        ],
        "fallbacks": OpenClawOrchestrator.FALLBACKS
    }


@router.get("/intent-categories")
async def get_intent_categories():
    """Get all intent categories MiniMax can classify"""
    return {
        "categories": [
            {
                "id": cat.value,
                "name": cat.value.replace("_", " ").title(),
                "description": {
                    "narrative": "Story-driven scene with characters and plot",
                    "action": "Action sequence with dynamic movement",
                    "dialogue": "Character dialogue and conversation",
                    "visual": "Establishing shot or scenic view",
                    "audio": "Music or sound-focused content",
                    "transition": "Scene transition effect",
                    "vfx": "Visual effects heavy content"
                }.get(cat.value, "")
            }
            for cat in IntentCategory
        ]
    }


# =============================================================================
# Full Pipeline Execution
# =============================================================================

@router.post("/generate")
async def generate_content(request: GenerationRequest):
    """
    Generate content through the complete S.A.C.A.R.R. pipeline.
    
    This is the PRIMARY entry point for all generation requests.
    
    Flow:
    1. MiniMax interprets user input → SceneGraph
    2. OpenClaw creates routing plan → RoutingPlan
    3. Nemoclaw executes in sandbox → ExecutionReport
    """
    system = get_orchestration_system()
    
    # Build requirements dict
    requirements = request.requirements.copy()
    requirements.update({
        "duration": request.duration_seconds,
        "human_present": request.human_present,
        "physics": request.physics_enabled,
        "music": request.music_required,
        "identity_locked": request.identity_locked,
        "close_up": request.close_up,
        "dialogue_scene": request.dialogue_scene
    })
    
    try:
        result = system.process(request.user_input, requirements)
        return result
    except Exception as e:
        logger.error(f"Generation failed: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Generation failed: {str(e)}")


# =============================================================================
# Individual Component Endpoints
# =============================================================================

@router.post("/minimax/interpret")
async def interpret_only(request: InterpretRequest):
    """
    Use MiniMax to interpret user input only.
    
    Returns a SceneGraph without routing or execution.
    Useful for previewing how input will be parsed.
    """
    system = get_orchestration_system()
    
    scene_graph = system.minimax.interpret(request.user_input, request.requirements)
    
    return {
        "graph_id": scene_graph.graph_id,
        "created_at": scene_graph.created_at.isoformat(),
        "intent_category": scene_graph.intent_category.value,
        "confidence_score": scene_graph.confidence_score,
        "elements": [e.model_dump() for e in scene_graph.elements],
        "required_engines": scene_graph.required_engines,
        "duration_seconds": scene_graph.duration_seconds,
        "physics_required": scene_graph.physics_required,
        "audio_required": scene_graph.audio_required,
        "human_synthesis_required": scene_graph.human_synthesis_required,
        "input_hash": scene_graph.input_hash
    }


@router.post("/openclaw/route")
async def create_route_only(request: RouteRequest):
    """
    Use OpenClaw to create a routing plan.
    
    First interprets via MiniMax, then creates the routing plan.
    Does not execute - just plans.
    """
    system = get_orchestration_system()
    
    # First interpret
    scene_graph = system.minimax.interpret(request.user_input, request.requirements)
    
    # Then route
    routing_plan = system.openclaw.create_routing_plan(scene_graph)
    
    return {
        "plan_id": routing_plan.plan_id,
        "scene_graph_id": routing_plan.scene_graph_id,
        "created_at": routing_plan.created_at.isoformat(),
        "execution_sequence": routing_plan.execution_sequence,
        "parallel_groups": routing_plan.parallel_groups,
        "routing_decisions": [d.model_dump() for d in routing_plan.routing_decisions],
        "fallback_routes": routing_plan.fallback_routes,
        "is_valid": routing_plan.is_valid,
        "validation_errors": routing_plan.validation_errors
    }


@router.get("/nemoclaw/history")
async def get_execution_history():
    """Get recent Nemoclaw execution history"""
    system = get_orchestration_system()
    
    history = []
    for report in system.nemoclaw.execution_history[-20:]:  # Last 20
        history.append({
            "report_id": report.report_id,
            "scene_graph_id": report.scene_graph_id,
            "created_at": report.created_at.isoformat(),
            "completed_at": report.completed_at.isoformat() if report.completed_at else None,
            "status": report.overall_status.value,
            "compliance_passed": report.compliance_passed,
            "engines_executed": len(report.engine_executions)
        })
    
    return {"history": history, "total": len(system.nemoclaw.execution_history)}


@router.get("/minimax/log")
async def get_interpretation_log():
    """Get recent MiniMax interpretation log"""
    system = get_orchestration_system()
    
    return {
        "log": system.minimax.interpretation_log[-50:],  # Last 50
        "total": len(system.minimax.interpretation_log)
    }


@router.get("/openclaw/log")
async def get_routing_log():
    """Get recent OpenClaw routing log"""
    system = get_orchestration_system()
    
    return {
        "log": system.openclaw.routing_history[-50:],  # Last 50
        "total": len(system.openclaw.routing_history)
    }


# =============================================================================
# Compliance Integration
# =============================================================================

@router.post("/compliance/check")
async def check_compliance(request: GenerationRequest):
    """
    Run S.A.C.A.R.R. compliance check on a request.
    
    Does NOT execute - just validates.
    """
    system = get_orchestration_system()
    sacarr = get_sacarr_service()
    
    # Build requirements
    requirements = request.requirements.copy()
    requirements.update({
        "duration": request.duration_seconds,
        "human_present": request.human_present,
        "physics": request.physics_enabled,
        "music": request.music_required
    })
    
    # Interpret
    scene_graph = system.minimax.interpret(request.user_input, requirements)
    
    # Create routing plan
    routing_plan = system.openclaw.create_routing_plan(scene_graph)
    
    # Run compliance check
    compliance_report = sacarr.run_full_compliance(
        pipeline_id=routing_plan.plan_id,
        input_data={
            "scene_graph": scene_graph.model_dump(),
            "seed": requirements.get("seed")
        },
        pipeline=routing_plan.execution_sequence,
        engine_actions={},
        constraints={
            "geometry": True,
            "identity": True,
            "motion": True
        },
        engine_status={e: "healthy" for e in routing_plan.execution_sequence}
    )
    
    return {
        "pipeline_id": compliance_report.pipeline_id,
        "overall_status": compliance_report.overall_status.value,
        "total_checks": compliance_report.total_checks,
        "passed_checks": compliance_report.passed_checks,
        "failed_checks": compliance_report.failed_checks,
        "warning_checks": compliance_report.warning_checks,
        "routing_valid": routing_plan.is_valid,
        "routing_errors": routing_plan.validation_errors,
        "checks": {
            "structure": [c.model_dump() for c in compliance_report.structure_checks],
            "authority": [c.model_dump() for c in compliance_report.authority_checks],
            "constraint": [c.model_dump() for c in compliance_report.constraint_checks],
            "auditability": [c.model_dump() for c in compliance_report.auditability_checks],
            "reproducibility": [c.model_dump() for c in compliance_report.reproducibility_checks],
            "resilience": [c.model_dump() for c in compliance_report.resilience_checks]
        }
    }


@router.get("/compliance/rules")
async def get_compliance_rules():
    """Get all S.A.C.A.R.R. compliance rules"""
    sacarr = get_sacarr_service()
    return sacarr.get_compliance_rules()


# =============================================================================
# Pipeline Diagram
# =============================================================================

@router.get("/diagram")
async def get_pipeline_diagram():
    """Get the visual pipeline diagram"""
    return {
        "diagram": """
╔═══════════════════════════════════════════════════════════════════════════════╗
║                    S.A.C.A.R.R. ORCHESTRATION SYSTEM                          ║
║                          SUPREME LAW OF CREATORONE                             ║
╠═══════════════════════════════════════════════════════════════════════════════╣
║                                                                               ║
║   ┌───────────────────────────────────────────────────────────────────────┐   ║
║   │                         USER INPUT                                     │   ║
║   │                   (Natural language prompt)                           │   ║
║   └───────────────────────────────┬───────────────────────────────────────┘   ║
║                                   │                                           ║
║                                   ▼                                           ║
║   ╔═══════════════════════════════════════════════════════════════════════╗   ║
║   ║  ┌─────────────────────────────────────────────────────────────────┐  ║   ║
║   ║  │               MINIMAX M2.1 — THE INTERPRETER                    │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  • Parses user intent into structured SceneGraph               │  ║   ║
║   ║  │  • Classifies intent category (narrative, action, etc.)        │  ║   ║
║   ║  │  • Extracts scene elements (characters, environment, etc.)     │  ║   ║
║   ║  │  • Determines required engines                                  │  ║   ║
║   ║  │  • Creates reproducibility hash                                 │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  NEVER: Routes, Executes, Renders                              │  ║   ║
║   ║  └─────────────────────────────┬───────────────────────────────────┘  ║   ║
║   ║                                │                                       ║   ║
║   ║                                ▼ SceneGraph                            ║   ║
║   ║  ┌─────────────────────────────────────────────────────────────────┐  ║   ║
║   ║  │               OPENCLAW — THE ORCHESTRATOR                       │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  • Creates deterministic routing plan                           │  ║   ║
║   ║  │  • Enforces engine domain boundaries                            │  ║   ║
║   ║  │  • Validates engine compatibility                               │  ║   ║
║   ║  │  • Identifies parallel execution groups                         │  ║   ║
║   ║  │  • Provides fallback routes                                     │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  NEVER: Interprets input, Executes, Modifies data              │  ║   ║
║   ║  └─────────────────────────────┬───────────────────────────────────┘  ║   ║
║   ║                                │                                       ║   ║
║   ║                                ▼ RoutingPlan                           ║   ║
║   ║  ┌─────────────────────────────────────────────────────────────────┐  ║   ║
║   ║  │               NEMOCLAW — THE SECURITY SANDBOX                   │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  • Executes engines in isolated sandbox                         │  ║   ║
║   ║  │  • Prevents cross-engine contamination                          │  ║   ║
║   ║  │  • Maintains full audit trail                                   │  ║   ║
║   ║  │  • Verifies S.A.C.A.R.R. compliance                            │  ║   ║
║   ║  │  • Handles fallbacks on engine failure                          │  ║   ║
║   ║  │                                                                 │  ║   ║
║   ║  │  NEVER: Interprets, Routes, Allows unauthorized access         │  ║   ║
║   ║  └─────────────────────────────┬───────────────────────────────────┘  ║   ║
║   ╚═══════════════════════════════════════════════════════════════════════╝   ║
║                                   │                                           ║
║                                   ▼                                           ║
║   ┌───────────────────────────────────────────────────────────────────────┐   ║
║   │                         EXECUTION PIPELINE                             │   ║
║   │                                                                        │   ║
║   │   FramePack → [MagaHuman] → [HeartMuLa ║ Blender] → UniAnimate →     │   ║
║   │                                    ↓                                   │   ║
║   │                              LTX → OmniRender → Output                 │   ║
║   └───────────────────────────────────────────────────────────────────────┘   ║
║                                                                               ║
║   ═══════════════════════════════════════════════════════════════════════     ║
║   NOTHING bypasses this system. NOTHING loops backward.                       ║
║   ═══════════════════════════════════════════════════════════════════════     ║
║                                                                               ║
╚═══════════════════════════════════════════════════════════════════════════════╝
        """,
        "flow": [
            "User Input (natural language)",
            "MiniMax M2.1 (parse → SceneGraph)",
            "OpenClaw (route → RoutingPlan)",
            "Nemoclaw (execute → Output)",
            "Engine Pipeline (FramePack → ... → OmniRender)"
        ],
        "law": "SUPREME LAW — NOTHING BYPASSES THIS SYSTEM"
    }
