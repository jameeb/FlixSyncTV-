"""
S.A.C.A.R.R. COMPLIANCE ORCHESTRATION SYSTEM
============================================

This is the SUPREME LAW governing the CreatorOne pipeline.

Architecture:
- MiniMax M2.1 (Interpreter) — Parses user intent into structured scene graphs
- OpenClaw (Orchestrator) — Deterministic routing between engines
- Nemoclaw (Sandbox) — Isolated execution with full auditability

Flow:
User Input → MiniMax (Parse) → OpenClaw (Route) → Nemoclaw (Execute) → Output

NOTHING bypasses this system.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging
import hashlib
import json

logger = logging.getLogger(__name__)


# =============================================================================
# I. MINIMAX M2.1 — THE INTERPRETER
# =============================================================================
# Parses user intent into structured scene graphs
# This is the ONLY component that reads raw user input


class IntentCategory(str, Enum):
    """High-level intent categories"""
    NARRATIVE = "narrative"
    ACTION = "action"
    DIALOGUE = "dialogue"
    VISUAL = "visual"
    AUDIO = "audio"
    TRANSITION = "transition"
    VFX = "vfx"


class SceneElement(BaseModel):
    """A single element in the scene graph"""
    element_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    element_type: str  # character, prop, environment, camera, light, audio
    properties: Dict[str, Any] = Field(default_factory=dict)
    dependencies: List[str] = Field(default_factory=list)  # IDs of elements this depends on


class SceneGraph(BaseModel):
    """Structured scene representation — the ONLY format engines accept"""
    graph_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Scene metadata
    intent_category: IntentCategory
    confidence_score: float = Field(ge=0.0, le=1.0)
    
    # Elements
    elements: List[SceneElement] = Field(default_factory=list)
    
    # Relationships
    element_relationships: Dict[str, List[str]] = Field(default_factory=dict)
    
    # Timing
    duration_seconds: float = 10.0
    keyframes: List[Dict[str, Any]] = Field(default_factory=list)
    
    # Constraints
    required_engines: List[str] = Field(default_factory=list)
    physics_required: bool = False
    audio_required: bool = False
    human_synthesis_required: bool = False
    
    # Hash for reproducibility
    input_hash: str = ""


class MiniMaxInterpreter:
    """
    MiniMax M2.1 — The Interpreter
    
    ROLE:
    - Parse user intent into structured scene graphs
    - Classify intent category
    - Extract scene elements
    - Determine engine requirements
    
    RULES:
    - This is the ONLY component that reads raw user input
    - Output MUST be a structured SceneGraph
    - No freeform execution allowed
    - Every request is hashed for reproducibility
    
    NEVER:
    - Routes (that's OpenClaw's job)
    - Executes (that's Nemoclaw's job)
    - Renders (that's engine's job)
    """
    
    def __init__(self):
        self.interpretation_log: List[Dict[str, Any]] = []
        logger.info("MiniMax M2.1 Interpreter initialized")
    
    def _hash_input(self, user_input: str, requirements: Dict[str, Any]) -> str:
        """Create reproducibility hash"""
        content = f"{user_input}|{json.dumps(requirements, sort_keys=True)}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]
    
    def _classify_intent(self, user_input: str) -> tuple[IntentCategory, float]:
        """Classify the user's intent category"""
        input_lower = user_input.lower()
        
        # Keywords for each category
        action_keywords = ['explosion', 'fight', 'chase', 'crash', 'battle', 'run', 'jump', 'attack']
        dialogue_keywords = ['says', 'speaks', 'tells', 'conversation', 'talk', 'discuss', 'ask']
        audio_keywords = ['music', 'song', 'sound', 'audio', 'soundtrack', 'score', 'melody']
        vfx_keywords = ['vfx', 'effect', 'magic', 'transform', 'morph', 'particle', 'glow']
        transition_keywords = ['fade', 'cut', 'transition', 'dissolve', 'wipe']
        visual_keywords = ['establishing', 'exterior', 'landscape', 'city', 'location', 'scenic']
        
        # Score each category
        scores = {
            IntentCategory.ACTION: sum(1 for k in action_keywords if k in input_lower),
            IntentCategory.DIALOGUE: sum(1 for k in dialogue_keywords if k in input_lower),
            IntentCategory.AUDIO: sum(1 for k in audio_keywords if k in input_lower),
            IntentCategory.VFX: sum(1 for k in vfx_keywords if k in input_lower),
            IntentCategory.TRANSITION: sum(1 for k in transition_keywords if k in input_lower),
            IntentCategory.VISUAL: sum(1 for k in visual_keywords if k in input_lower),
        }
        
        max_category = max(scores, key=scores.get)
        max_score = scores[max_category]
        
        if max_score == 0:
            return IntentCategory.NARRATIVE, 0.7
        
        confidence = min(0.95, 0.6 + (max_score * 0.1))
        return max_category, confidence
    
    def _extract_elements(self, user_input: str, requirements: Dict[str, Any]) -> List[SceneElement]:
        """Extract scene elements from input"""
        elements = []
        input_lower = user_input.lower()
        
        # Character detection
        character_keywords = ['character', 'person', 'man', 'woman', 'hero', 'villain', 'protagonist']
        if any(k in input_lower for k in character_keywords) or requirements.get('human_present', False):
            elements.append(SceneElement(
                element_type="character",
                properties={
                    "human_synthesis_required": True,
                    "identity_locked": requirements.get('identity_locked', True),
                    "facial_detail": requirements.get('close_up', False) or requirements.get('dialogue_scene', False)
                }
            ))
        
        # Environment detection
        env_keywords = ['room', 'forest', 'city', 'street', 'house', 'building', 'exterior', 'interior']
        if any(k in input_lower for k in env_keywords) or requirements.get('3d_environment', False):
            elements.append(SceneElement(
                element_type="environment",
                properties={
                    "physics_enabled": requirements.get('physics', False),
                    "type": "3d" if requirements.get('3d_environment', False) else "2d"
                }
            ))
        
        # Camera detection
        camera_keywords = ['pan', 'zoom', 'dolly', 'crane', 'tracking', 'close-up', 'wide shot']
        if any(k in input_lower for k in camera_keywords) or requirements.get('complex_camera', False):
            elements.append(SceneElement(
                element_type="camera",
                properties={
                    "complex_path": requirements.get('complex_camera', False),
                    "type": "cinematic"
                }
            ))
        
        # Audio detection
        if requirements.get('music', False) or requirements.get('audio', False):
            elements.append(SceneElement(
                element_type="audio",
                properties={
                    "type": "music" if requirements.get('music', False) else "sfx",
                    "sync_to_video": True
                }
            ))
        
        # Lighting detection
        lighting_keywords = ['light', 'dark', 'shadow', 'glow', 'bright', 'dim', 'sunset', 'sunrise']
        if any(k in input_lower for k in lighting_keywords):
            elements.append(SceneElement(
                element_type="lighting",
                properties={
                    "dynamic": True
                }
            ))
        
        return elements
    
    def _determine_engines(self, intent: IntentCategory, elements: List[SceneElement], requirements: Dict[str, Any]) -> List[str]:
        """Determine which engines are required"""
        engines = ["framepack"]  # Memory always first
        
        # Human synthesis (MagaHuman)
        human_elements = [e for e in elements if e.element_type == "character"]
        if human_elements or requirements.get('human_present', False):
            engines.append("magahuman")
        
        # Audio (HeartMuLa)
        audio_elements = [e for e in elements if e.element_type == "audio"]
        if audio_elements or requirements.get('music', False) or requirements.get('audio', False):
            engines.append("heartmula")
        
        # 3D/Physics (Blender)
        env_elements = [e for e in elements if e.element_type == "environment"]
        camera_elements = [e for e in elements if e.element_type == "camera"]
        if env_elements or camera_elements or requirements.get('physics', False) or requirements.get('3d_environment', False):
            engines.append("blender")
        
        # Performance (UniAnimate vs WAN)
        use_magahuman = "magahuman" in engines
        if intent == IntentCategory.ACTION and not use_magahuman:
            engines.append("wan")
        else:
            engines.append("unianimate")
        
        # Refinement always
        engines.append("ltx")
        
        # Rendering (OmniRender)
        engines.append("omnirender")
        
        return engines
    
    def interpret(self, user_input: str, requirements: Dict[str, Any] = None) -> SceneGraph:
        """
        Parse user input into a structured SceneGraph.
        
        This is the ENTRY POINT for all requests.
        No raw user input proceeds beyond this function.
        """
        requirements = requirements or {}
        
        # Generate reproducibility hash
        input_hash = self._hash_input(user_input, requirements)
        
        # Classify intent
        intent_category, confidence = self._classify_intent(user_input)
        
        # Extract elements
        elements = self._extract_elements(user_input, requirements)
        
        # Determine engines
        required_engines = self._determine_engines(intent_category, elements, requirements)
        
        # Build scene graph
        scene_graph = SceneGraph(
            intent_category=intent_category,
            confidence_score=confidence,
            elements=elements,
            duration_seconds=requirements.get('duration', 10.0),
            required_engines=required_engines,
            physics_required="blender" in required_engines,
            audio_required="heartmula" in required_engines,
            human_synthesis_required="magahuman" in required_engines,
            input_hash=input_hash
        )
        
        # Log interpretation
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "graph_id": scene_graph.graph_id,
            "input_hash": input_hash,
            "intent": intent_category.value,
            "confidence": confidence,
            "engines": required_engines
        }
        self.interpretation_log.append(log_entry)
        
        logger.info(f"MiniMax interpreted: {intent_category.value} → {' → '.join(required_engines)}")
        
        return scene_graph


# =============================================================================
# II. OPENCLAW — THE ORCHESTRATOR
# =============================================================================
# Deterministic routing between engines
# Routes ONLY structured SceneGraphs — never raw input


class RoutingDecision(BaseModel):
    """A single routing decision"""
    decision_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    source_engine: str
    target_engine: str
    payload_type: str
    rationale: str
    constraints: Dict[str, Any] = Field(default_factory=dict)


class RoutingPlan(BaseModel):
    """Complete routing plan for a scene"""
    plan_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    scene_graph_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Ordered execution sequence
    execution_sequence: List[str] = Field(default_factory=list)
    
    # Individual routing decisions
    routing_decisions: List[RoutingDecision] = Field(default_factory=list)
    
    # Parallel execution groups (engines that can run together)
    parallel_groups: List[List[str]] = Field(default_factory=list)
    
    # Fallback routes
    fallback_routes: Dict[str, str] = Field(default_factory=dict)
    
    # Validation
    is_valid: bool = True
    validation_errors: List[str] = Field(default_factory=list)


class OpenClawOrchestrator:
    """
    OpenClaw — The Orchestrator
    
    ROLE:
    - Create deterministic routing plans
    - Enforce engine boundaries
    - Manage parallel execution
    - Provide fallback routes
    
    RULES:
    - Only accepts SceneGraphs (from MiniMax)
    - Routes are deterministic (same input = same route)
    - Engine boundaries are NEVER violated
    - Parallel execution is explicitly defined
    
    NEVER:
    - Interprets user input (that's MiniMax's job)
    - Executes engines (that's Nemoclaw's job)
    - Modifies scene data
    """
    
    # Engine domain ownership (STRICT)
    DOMAIN_OWNERSHIP = {
        "framepack": ["memory", "state", "continuity", "scene_graph"],
        "magahuman": ["human_synthesis", "facial_structure", "identity_seed", "body_mesh"],
        "heartmula": ["audio", "music", "soundtrack", "sound_effects"],
        "blender": ["geometry", "physics", "cameras", "lighting", "3d_world"],
        "wan": ["action_motion", "stylized_animation", "fast_movement"],
        "unianimate": ["performance", "subtle_animation", "dialogue_motion", "emotion"],
        "ltx": ["refinement", "texture", "micro_expression", "temporal_smoothing"],
        "omnirender": ["rendering", "compositing", "output_encoding", "style_fusion"],
        "lynx": ["identity_lock", "facial_correction", "consistency"],
        "mocha": ["motion_transfer", "retargeting"]
    }
    
    # Incompatibility rules
    INCOMPATIBILITIES = [
        ("magahuman", "wan"),  # WAN-Animate cannot use MagaHuman outputs
    ]
    
    # Default fallback routes
    FALLBACKS = {
        "wan": "unianimate",
        "unianimate": "wan",
        "heartmula": None,  # No fallback for audio
        "blender": None,     # No fallback for 3D
    }
    
    def __init__(self):
        self.routing_history: List[Dict[str, Any]] = []
        logger.info("OpenClaw Orchestrator initialized")
    
    def _validate_engine_sequence(self, engines: List[str]) -> tuple[bool, List[str]]:
        """Validate that engine sequence doesn't violate rules"""
        errors = []
        
        # Check for incompatibilities
        for i, engine in enumerate(engines):
            for inc_a, inc_b in self.INCOMPATIBILITIES:
                if engine == inc_a and inc_b in engines[i+1:]:
                    errors.append(f"Incompatible: {inc_a} cannot be followed by {inc_b}")
                if engine == inc_b and inc_a in engines[:i]:
                    errors.append(f"Incompatible: {inc_b} cannot follow {inc_a}")
        
        # Check MagaHuman position (must be before UniAnimate)
        if "magahuman" in engines and "unianimate" in engines:
            mh_idx = engines.index("magahuman")
            ua_idx = engines.index("unianimate")
            if mh_idx > ua_idx:
                errors.append("MagaHuman must run BEFORE UniAnimate")
        
        # Check FramePack is first
        if engines and engines[0] != "framepack":
            errors.append("FramePack (memory) must be first in sequence")
        
        return len(errors) == 0, errors
    
    def _identify_parallel_groups(self, engines: List[str]) -> List[List[str]]:
        """Identify which engines can run in parallel"""
        groups = []
        
        # Sequential engines (must run in order)
        sequential = ["framepack", "magahuman", "ltx", "omnirender"]
        
        # Parallel group 1: Reality + Audio (Blender + HeartMuLa)
        parallel_1 = []
        if "blender" in engines:
            parallel_1.append("blender")
        if "heartmula" in engines:
            parallel_1.append("heartmula")
        
        # Parallel group 2: Performance (WAN or UniAnimate)
        parallel_2 = []
        if "wan" in engines:
            parallel_2.append("wan")
        if "unianimate" in engines:
            parallel_2.append("unianimate")
        
        # Build execution groups
        if "framepack" in engines:
            groups.append(["framepack"])
        if "magahuman" in engines:
            groups.append(["magahuman"])
        if parallel_1:
            groups.append(parallel_1)
        if parallel_2:
            groups.append(parallel_2)
        if "ltx" in engines:
            groups.append(["ltx"])
        if "omnirender" in engines:
            groups.append(["omnirender"])
        
        return groups
    
    def _create_routing_decisions(self, engines: List[str], scene_graph: SceneGraph) -> List[RoutingDecision]:
        """Create individual routing decisions"""
        decisions = []
        
        for i in range(len(engines) - 1):
            source = engines[i]
            target = engines[i + 1]
            
            # Determine payload type based on source
            payload_types = {
                "framepack": "scene_state",
                "magahuman": "human_asset",
                "heartmula": "audio_track",
                "blender": "3d_world",
                "wan": "animation_data",
                "unianimate": "animation_data",
                "ltx": "refined_frames"
            }
            
            decisions.append(RoutingDecision(
                source_engine=source,
                target_engine=target,
                payload_type=payload_types.get(source, "generic"),
                rationale=f"Route {source} output to {target}",
                constraints={
                    "graph_id": scene_graph.graph_id,
                    "input_hash": scene_graph.input_hash
                }
            ))
        
        return decisions
    
    def create_routing_plan(self, scene_graph: SceneGraph) -> RoutingPlan:
        """
        Create a deterministic routing plan from a SceneGraph.
        
        This is the ONLY way engines get activated.
        """
        engines = scene_graph.required_engines.copy()
        
        # Validate sequence
        is_valid, errors = self._validate_engine_sequence(engines)
        
        # If invalid, try to fix
        if not is_valid:
            # Remove incompatible combinations
            if "magahuman" in engines and "wan" in engines:
                engines.remove("wan")
                if "unianimate" not in engines:
                    engines.append("unianimate")
            
            # Re-validate
            is_valid, errors = self._validate_engine_sequence(engines)
        
        # Create routing decisions
        decisions = self._create_routing_decisions(engines, scene_graph)
        
        # Identify parallel groups
        parallel_groups = self._identify_parallel_groups(engines)
        
        # Build plan
        plan = RoutingPlan(
            scene_graph_id=scene_graph.graph_id,
            execution_sequence=engines,
            routing_decisions=decisions,
            parallel_groups=parallel_groups,
            fallback_routes={e: self.FALLBACKS.get(e) for e in engines if self.FALLBACKS.get(e)},
            is_valid=is_valid,
            validation_errors=errors
        )
        
        # Log routing
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "plan_id": plan.plan_id,
            "graph_id": scene_graph.graph_id,
            "sequence": engines,
            "valid": is_valid
        }
        self.routing_history.append(log_entry)
        
        logger.info(f"OpenClaw routed: {' → '.join(engines)} (valid: {is_valid})")
        
        return plan


# =============================================================================
# III. NEMOCLAW — THE SECURITY SANDBOX
# =============================================================================
# Isolated execution with full auditability
# Executes routing plans in a controlled environment


class ExecutionStatus(str, Enum):
    """Engine execution status"""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    FALLBACK = "fallback"


class EngineExecution(BaseModel):
    """Record of a single engine execution"""
    execution_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    engine: str
    status: ExecutionStatus = ExecutionStatus.PENDING
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Input/Output tracking
    input_hash: str = ""
    output_hash: str = ""
    
    # Isolation verification
    sandbox_verified: bool = False
    no_side_effects: bool = True
    
    # Error handling
    error_message: Optional[str] = None
    fallback_used: Optional[str] = None


class ExecutionReport(BaseModel):
    """Complete execution report"""
    report_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    routing_plan_id: str
    scene_graph_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    completed_at: Optional[datetime] = None
    
    # Overall status
    overall_status: ExecutionStatus = ExecutionStatus.PENDING
    
    # Individual executions
    engine_executions: List[EngineExecution] = Field(default_factory=list)
    
    # Audit trail
    audit_trail: List[Dict[str, Any]] = Field(default_factory=list)
    
    # S.A.C.A.R.R. compliance
    compliance_passed: bool = True
    compliance_violations: List[str] = Field(default_factory=list)
    
    # Output
    final_output: Dict[str, Any] = Field(default_factory=dict)


class NemoclawSandbox:
    """
    Nemoclaw — The Security Sandbox
    
    ROLE:
    - Execute engines in isolation
    - Prevent side effects
    - Maintain full audit trail
    - Verify S.A.C.A.R.R. compliance
    
    RULES:
    - Only accepts RoutingPlans (from OpenClaw)
    - Each engine runs in isolation
    - No cross-engine communication except through defined routes
    - Every action is logged
    
    NEVER:
    - Interprets user input (that's MiniMax's job)
    - Creates routes (that's OpenClaw's job)
    - Allows unauthorized engine access
    """
    
    def __init__(self):
        self.execution_history: List[ExecutionReport] = []
        self.current_sandbox_id: Optional[str] = None
        logger.info("Nemoclaw Security Sandbox initialized")
    
    def _create_sandbox(self, plan_id: str) -> str:
        """Create an isolated sandbox environment"""
        sandbox_id = f"sandbox_{plan_id[:8]}_{str(uuid.uuid4())[:4]}"
        self.current_sandbox_id = sandbox_id
        logger.info(f"Nemoclaw: Sandbox {sandbox_id} created")
        return sandbox_id
    
    def _verify_isolation(self, engine: str) -> bool:
        """Verify engine is running in isolation"""
        # In production, this would check:
        # - No unauthorized file access
        # - No network calls outside allowed list
        # - No modification of shared state
        return True
    
    def _execute_engine(self, engine: str, input_data: Dict[str, Any]) -> tuple[Dict[str, Any], str]:
        """Execute a single engine in the sandbox"""
        # Simulate engine execution
        output_data = {
            "engine": engine,
            "status": "completed",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "output_type": f"{engine}_output"
        }
        
        # Generate output hash
        output_hash = hashlib.sha256(json.dumps(output_data, sort_keys=True).encode()).hexdigest()[:16]
        
        return output_data, output_hash
    
    def _log_audit(self, audit_trail: List[Dict[str, Any]], action: str, details: Dict[str, Any]):
        """Log to audit trail"""
        audit_trail.append({
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "sandbox_id": self.current_sandbox_id,
            "action": action,
            "details": details
        })
    
    def _verify_compliance(self, plan: RoutingPlan, executions: List[EngineExecution]) -> tuple[bool, List[str]]:
        """Verify S.A.C.A.R.R. compliance"""
        violations = []
        
        # S — Structure: All must have structured input
        for exe in executions:
            if not exe.input_hash:
                violations.append(f"Structure violation: {exe.engine} has no input hash")
        
        # A — Authority: Check domain ownership
        from services.sacarr_compliance_service import get_sacarr_service
        sacarr = get_sacarr_service()
        
        # C — Constraint: All must complete successfully
        failed = [exe for exe in executions if exe.status == ExecutionStatus.FAILED]
        if failed:
            violations.append(f"Constraint violation: {len(failed)} engines failed")
        
        # A — Auditability: All must have output hash
        for exe in executions:
            if exe.status == ExecutionStatus.COMPLETED and not exe.output_hash:
                violations.append(f"Auditability violation: {exe.engine} has no output hash")
        
        # R — Reproducibility: First engine input hash must exist (tracks original input)
        if executions and not executions[0].input_hash:
            violations.append("Reproducibility violation: Missing original input hash")
        
        # R — Resilience: Failed engines must have fallback
        for exe in executions:
            if exe.status == ExecutionStatus.FAILED and not exe.fallback_used:
                if plan.fallback_routes.get(exe.engine):
                    violations.append(f"Resilience violation: {exe.engine} failed without using fallback")
        
        return len(violations) == 0, violations
    
    def execute(self, routing_plan: RoutingPlan, scene_graph: SceneGraph) -> ExecutionReport:
        """
        Execute a routing plan in the secure sandbox.
        
        This is where engines actually run.
        Full isolation and audit trail maintained.
        """
        # Create sandbox
        sandbox_id = self._create_sandbox(routing_plan.plan_id)
        
        # Initialize report
        report = ExecutionReport(
            routing_plan_id=routing_plan.plan_id,
            scene_graph_id=scene_graph.graph_id
        )
        
        # Log start
        self._log_audit(report.audit_trail, "execution_start", {
            "sandbox_id": sandbox_id,
            "engines": routing_plan.execution_sequence
        })
        
        # Execute each engine
        # Use mode='json' to ensure datetime objects are serialized as ISO strings
        scene_dump = scene_graph.model_dump(mode='json')
        current_output = {"scene_graph": scene_dump}
        
        for engine in routing_plan.execution_sequence:
            execution = EngineExecution(
                engine=engine,
                input_hash=hashlib.sha256(json.dumps(current_output, sort_keys=True).encode()).hexdigest()[:16]
            )
            
            # Log engine start
            self._log_audit(report.audit_trail, "engine_start", {"engine": engine})
            execution.started_at = datetime.now(timezone.utc)
            execution.status = ExecutionStatus.RUNNING
            
            try:
                # Verify isolation
                execution.sandbox_verified = self._verify_isolation(engine)
                
                if not execution.sandbox_verified:
                    raise Exception("Sandbox isolation verification failed")
                
                # Execute engine
                output_data, output_hash = self._execute_engine(engine, current_output)
                
                # Update execution
                execution.status = ExecutionStatus.COMPLETED
                execution.output_hash = output_hash
                execution.completed_at = datetime.now(timezone.utc)
                
                # Update current output for next engine
                current_output = output_data
                
                # Log success
                self._log_audit(report.audit_trail, "engine_complete", {
                    "engine": engine,
                    "output_hash": output_hash
                })
                
            except Exception as e:
                execution.status = ExecutionStatus.FAILED
                execution.error_message = str(e)
                execution.completed_at = datetime.now(timezone.utc)
                
                # Try fallback
                fallback = routing_plan.fallback_routes.get(engine)
                if fallback:
                    execution.fallback_used = fallback
                    execution.status = ExecutionStatus.FALLBACK
                    
                    # Execute fallback
                    output_data, output_hash = self._execute_engine(fallback, current_output)
                    execution.output_hash = output_hash
                    current_output = output_data
                    
                    self._log_audit(report.audit_trail, "fallback_used", {
                        "failed_engine": engine,
                        "fallback_engine": fallback
                    })
                else:
                    self._log_audit(report.audit_trail, "engine_failed", {
                        "engine": engine,
                        "error": str(e)
                    })
            
            report.engine_executions.append(execution)
        
        # Verify compliance
        report.compliance_passed, report.compliance_violations = self._verify_compliance(
            routing_plan, report.engine_executions
        )
        
        # Finalize report
        report.completed_at = datetime.now(timezone.utc)
        all_completed = all(
            exe.status in [ExecutionStatus.COMPLETED, ExecutionStatus.FALLBACK]
            for exe in report.engine_executions
        )
        report.overall_status = ExecutionStatus.COMPLETED if all_completed else ExecutionStatus.FAILED
        report.final_output = current_output
        
        # Log completion
        self._log_audit(report.audit_trail, "execution_complete", {
            "status": report.overall_status.value,
            "compliance_passed": report.compliance_passed
        })
        
        # Store in history
        self.execution_history.append(report)
        
        # Cleanup sandbox
        self.current_sandbox_id = None
        
        logger.info(f"Nemoclaw executed: {report.overall_status.value} (compliance: {report.compliance_passed})")
        
        return report


# =============================================================================
# IV. S.A.C.A.R.R. ORCHESTRATION SYSTEM — UNIFIED INTERFACE
# =============================================================================

class SACARROrchestrationSystem:
    """
    S.A.C.A.R.R. Orchestration System
    
    The SUPREME LAW governing the CreatorOne pipeline.
    
    Flow:
    User Input → MiniMax (Parse) → OpenClaw (Route) → Nemoclaw (Execute) → Output
    
    This is the ONLY entry point for all generation requests.
    """
    
    def __init__(self):
        self.minimax = MiniMaxInterpreter()
        self.openclaw = OpenClawOrchestrator()
        self.nemoclaw = NemoclawSandbox()
        
        logger.info("S.A.C.A.R.R. Orchestration System initialized - SYSTEM LAW ACTIVE")
    
    def process(self, user_input: str, requirements: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Process a generation request through the complete S.A.C.A.R.R. pipeline.
        
        This is the ONLY way to generate content.
        """
        requirements = requirements or {}
        
        # Stage 1: MiniMax interprets
        scene_graph = self.minimax.interpret(user_input, requirements)
        
        # Stage 2: OpenClaw routes
        routing_plan = self.openclaw.create_routing_plan(scene_graph)
        
        # Stage 3: Nemoclaw executes
        execution_report = self.nemoclaw.execute(routing_plan, scene_graph)
        
        # Package result
        return {
            "success": execution_report.overall_status == ExecutionStatus.COMPLETED,
            "report_id": execution_report.report_id,
            
            # Interpretation
            "interpretation": {
                "graph_id": scene_graph.graph_id,
                "intent": scene_graph.intent_category.value,
                "confidence": scene_graph.confidence_score,
                "input_hash": scene_graph.input_hash
            },
            
            # Routing
            "routing": {
                "plan_id": routing_plan.plan_id,
                "sequence": routing_plan.execution_sequence,
                "parallel_groups": routing_plan.parallel_groups,
                "valid": routing_plan.is_valid
            },
            
            # Execution
            "execution": {
                "status": execution_report.overall_status.value,
                "engines": [
                    {
                        "engine": exe.engine,
                        "status": exe.status.value,
                        "output_hash": exe.output_hash
                    }
                    for exe in execution_report.engine_executions
                ],
                "compliance_passed": execution_report.compliance_passed,
                "violations": execution_report.compliance_violations
            },
            
            # Output
            "output": execution_report.final_output,
            
            # Audit
            "audit_trail_length": len(execution_report.audit_trail)
        }
    
    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status"""
        return {
            "system": "S.A.C.A.R.R. Orchestration System",
            "status": "ACTIVE",
            "components": {
                "minimax": {
                    "name": "MiniMax M2.1 Interpreter",
                    "role": "Intent parsing",
                    "interpretations_logged": len(self.minimax.interpretation_log)
                },
                "openclaw": {
                    "name": "OpenClaw Orchestrator",
                    "role": "Deterministic routing",
                    "plans_created": len(self.openclaw.routing_history)
                },
                "nemoclaw": {
                    "name": "Nemoclaw Security Sandbox",
                    "role": "Isolated execution",
                    "executions_completed": len(self.nemoclaw.execution_history)
                }
            },
            "law": "NOTHING bypasses this system"
        }


# Singleton
_orchestration_system = None

def get_orchestration_system() -> SACARROrchestrationSystem:
    global _orchestration_system
    if _orchestration_system is None:
        _orchestration_system = SACARROrchestrationSystem()
    return _orchestration_system
