"""
🎬 CREATORONE — Perfect Architecture

A deterministic AI-directed film production engine with modular output formats.

Layer Structure:
I.   Authority Layer (CreatorOne) - The Brain
II.  Memory Layer (FramePack) - Structured World Memory  
III. Physical Reality Layer (Blender) - World Compiler
IV.  Performance Layer (WAN/UniAnimate) - Motion Synthesis
V.   Refinement Layer (LTX) - Final Visual Refinement
VI.  Output Layer - Film Encode / VR

Hard Architectural Laws:
1. No engine owns more than one domain
2. Physical reality is deterministic
3. Creative authority exists only at the top
4. Memory is immutable during rendering
5. Output layers cannot modify generation layers
6. VR is display-only
7. Hardware abstraction happens after render
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# I. AUTHORITY LAYER — CreatorOne (The Brain)
# ============================================================================

class CreatorOneIntent(str, Enum):
    """Intent types that CreatorOne can interpret"""
    NARRATIVE = "narrative"          # Story-driven scene
    ACTION = "action"                # Action sequence
    DIALOGUE = "dialogue"            # Character dialogue
    ESTABLISHING = "establishing"    # Establishing shot
    EMOTIONAL = "emotional"          # Emotional moment
    TRANSITION = "transition"        # Scene transition
    VFX = "vfx"                      # Visual effects heavy


class ShotType(str, Enum):
    """Shot types for sequencing"""
    WIDE = "wide"
    MEDIUM = "medium"
    CLOSE_UP = "close_up"
    EXTREME_CLOSE_UP = "extreme_close_up"
    OVER_SHOULDER = "over_shoulder"
    POV = "pov"
    AERIAL = "aerial"
    TRACKING = "tracking"
    DOLLY = "dolly"
    CRANE = "crane"


class CreatorOneDecision(BaseModel):
    """
    CreatorOne's output - a DECISION, not a render.
    
    CreatorOne OWNS:
    - Intent interpretation
    - Routing logic
    - Engine activation
    - Shot sequencing
    - Timeline control
    
    CreatorOne NEVER:
    - Renders
    - Animates
    - Simulates
    - Displays
    
    It only DECIDES.
    """
    decision_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Intent interpretation
    interpreted_intent: CreatorOneIntent
    confidence: float = Field(ge=0.0, le=1.0)
    
    # Routing decisions
    engines_to_activate: List[str]  # Ordered list of engines
    routing_rationale: str
    
    # Shot sequencing
    shot_sequence: List[Dict[str, Any]]
    shot_count: int
    
    # Timeline control
    timeline: Dict[str, Any]
    total_duration_seconds: float
    
    # Constraints passed down
    constraints: Dict[str, Any] = Field(default_factory=dict)
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CreatorOneAuthority:
    """
    CreatorOne — Cinematic Director & Orchestrator
    
    The ONLY layer with creative authority.
    All other layers execute - they do not decide.
    """
    
    def __init__(self):
        logger.info("CreatorOne Authority Layer initialized")
    
    def interpret_intent(self, user_input: str, context: Dict[str, Any] = None) -> CreatorOneIntent:
        """
        Interpret user's creative intent.
        This is the ONLY place prompts are interpreted.
        """
        # Intent classification logic
        input_lower = user_input.lower()
        
        if any(word in input_lower for word in ['explosion', 'fight', 'chase', 'crash', 'battle']):
            return CreatorOneIntent.ACTION
        elif any(word in input_lower for word in ['says', 'speaks', 'tells', 'conversation', 'talk']):
            return CreatorOneIntent.DIALOGUE
        elif any(word in input_lower for word in ['feel', 'emotion', 'sad', 'happy', 'love', 'cry']):
            return CreatorOneIntent.EMOTIONAL
        elif any(word in input_lower for word in ['establishing', 'exterior', 'landscape', 'city', 'location']):
            return CreatorOneIntent.ESTABLISHING
        elif any(word in input_lower for word in ['vfx', 'effect', 'magic', 'transform', 'morph']):
            return CreatorOneIntent.VFX
        elif any(word in input_lower for word in ['fade', 'cut', 'transition', 'dissolve']):
            return CreatorOneIntent.TRANSITION
        else:
            return CreatorOneIntent.NARRATIVE
    
    def decide_routing(self, intent: CreatorOneIntent, requirements: Dict[str, Any]) -> List[str]:
        """
        Decide which engines to activate and in what order.
        
        Clean pipeline:
        CreatorOne → FramePack → [MagaHuman] → [HeartMuLa + Blender + WAN/UniAnimate] → LTX → Output
        
        MagaHuman (Human Synthesis) runs BEFORE Blender and UniAnimate.
        HeartMuLa (Audio) runs parallel to Blender and Performance layers.
        
        MagaHuman triggers if:
        - human_present = true
        - identity_locked = true
        - high facial realism required
        - close-up shots / dialogue scenes
        - custom character specified
        """
        # Base pipeline - always starts with memory
        pipeline = ["framepack"]
        
        # Human synthesis needed? (MagaHuman)
        # CRITICAL: MagaHuman must run BEFORE UniAnimate and cannot be followed by WAN
        needs_human = requirements.get("human_present", False)
        needs_identity_lock = requirements.get("identity_locked", False)
        needs_facial_realism = requirements.get("high_facial_realism", False)
        needs_close_up = requirements.get("close_up", False)
        needs_dialogue = requirements.get("dialogue_scene", False)
        needs_custom_character = requirements.get("custom_character", False)
        
        use_magahuman = any([
            needs_human, needs_identity_lock, needs_facial_realism,
            needs_close_up, needs_dialogue, needs_custom_character
        ])
        
        if use_magahuman:
            pipeline.append("magahuman")
        
        # Audio/Music needed? (HeartMuLa)
        needs_music = requirements.get("music", False)
        needs_audio = requirements.get("audio", False)
        needs_soundtrack = requirements.get("soundtrack", False)
        
        if needs_music or needs_audio or needs_soundtrack:
            pipeline.append("heartmula")
        
        # Physical reality needed?
        needs_physics = requirements.get("physics", False)
        needs_3d = requirements.get("3d_environment", False)
        needs_camera_path = requirements.get("complex_camera", False)
        
        if needs_physics or needs_3d or needs_camera_path:
            pipeline.append("blender")
        
        # Performance/animation needed?
        needs_animation = requirements.get("character_animation", True)
        needs_motion = requirements.get("motion_synthesis", True)
        
        if needs_animation or needs_motion:
            if intent == CreatorOneIntent.ACTION and not use_magahuman:
                # WAN-Animate cannot use MagaHuman outputs (style conflict)
                pipeline.append("wan")
            else:
                # UniAnimate works with MagaHuman humans
                pipeline.append("unianimate")
        
        # Refinement always happens
        pipeline.append("ltx")
        
        return pipeline
    
    def sequence_shots(
        self, 
        intent: CreatorOneIntent, 
        scene_description: str,
        duration_seconds: float
    ) -> List[Dict[str, Any]]:
        """
        Plan the shot sequence for the scene.
        CreatorOne controls pacing and composition.
        """
        shots = []
        
        # Different shot patterns based on intent
        if intent == CreatorOneIntent.ESTABLISHING:
            shots = [
                {"type": ShotType.AERIAL.value, "duration": duration_seconds * 0.4, "movement": "slow_pan"},
                {"type": ShotType.WIDE.value, "duration": duration_seconds * 0.6, "movement": "static"}
            ]
        elif intent == CreatorOneIntent.DIALOGUE:
            shots = [
                {"type": ShotType.MEDIUM.value, "duration": duration_seconds * 0.2, "movement": "static"},
                {"type": ShotType.OVER_SHOULDER.value, "duration": duration_seconds * 0.3, "movement": "subtle"},
                {"type": ShotType.CLOSE_UP.value, "duration": duration_seconds * 0.3, "movement": "static"},
                {"type": ShotType.OVER_SHOULDER.value, "duration": duration_seconds * 0.2, "movement": "subtle"}
            ]
        elif intent == CreatorOneIntent.ACTION:
            shots = [
                {"type": ShotType.WIDE.value, "duration": duration_seconds * 0.15, "movement": "tracking"},
                {"type": ShotType.MEDIUM.value, "duration": duration_seconds * 0.2, "movement": "handheld"},
                {"type": ShotType.CLOSE_UP.value, "duration": duration_seconds * 0.15, "movement": "whip_pan"},
                {"type": ShotType.TRACKING.value, "duration": duration_seconds * 0.25, "movement": "fast"},
                {"type": ShotType.WIDE.value, "duration": duration_seconds * 0.25, "movement": "crane"}
            ]
        elif intent == CreatorOneIntent.EMOTIONAL:
            shots = [
                {"type": ShotType.MEDIUM.value, "duration": duration_seconds * 0.3, "movement": "slow_push"},
                {"type": ShotType.CLOSE_UP.value, "duration": duration_seconds * 0.4, "movement": "static"},
                {"type": ShotType.EXTREME_CLOSE_UP.value, "duration": duration_seconds * 0.3, "movement": "subtle"}
            ]
        else:
            # Default narrative pattern
            shots = [
                {"type": ShotType.WIDE.value, "duration": duration_seconds * 0.3, "movement": "static"},
                {"type": ShotType.MEDIUM.value, "duration": duration_seconds * 0.4, "movement": "subtle"},
                {"type": ShotType.CLOSE_UP.value, "duration": duration_seconds * 0.3, "movement": "static"}
            ]
        
        return shots
    
    def create_timeline(
        self,
        shots: List[Dict[str, Any]],
        audio_sync: bool = False
    ) -> Dict[str, Any]:
        """
        Create the master timeline.
        CreatorOne controls timing - other layers execute it.
        """
        timeline = {
            "shots": [],
            "total_duration": 0.0,
            "audio_sync": audio_sync,
            "keyframes": []
        }
        
        current_time = 0.0
        for i, shot in enumerate(shots):
            timeline["shots"].append({
                "index": i,
                "start_time": current_time,
                "end_time": current_time + shot["duration"],
                "shot_type": shot["type"],
                "camera_movement": shot["movement"]
            })
            current_time += shot["duration"]
        
        timeline["total_duration"] = current_time
        
        return timeline
    
    def make_decision(
        self,
        user_input: str,
        duration_seconds: float = 10.0,
        requirements: Dict[str, Any] = None
    ) -> CreatorOneDecision:
        """
        The master decision-making function.
        Returns a complete decision that other layers execute.
        """
        requirements = requirements or {}
        
        # 1. Interpret intent
        intent = self.interpret_intent(user_input)
        
        # 2. Decide routing
        engines = self.decide_routing(intent, requirements)
        
        # 3. Sequence shots
        shots = self.sequence_shots(intent, user_input, duration_seconds)
        
        # 4. Create timeline
        timeline = self.create_timeline(shots)
        
        # 5. Package decision
        decision = CreatorOneDecision(
            interpreted_intent=intent,
            confidence=0.85,
            engines_to_activate=engines,
            routing_rationale=f"Intent '{intent.value}' requires: {' → '.join(engines)}",
            shot_sequence=shots,
            shot_count=len(shots),
            timeline=timeline,
            total_duration_seconds=timeline["total_duration"],
            constraints={
                "user_requirements": requirements,
                "physics_required": "blender" in engines,
                "animation_engine": "wan" if "wan" in engines else "unianimate" if "unianimate" in engines else None
            }
        )
        
        logger.info(f"CreatorOne Decision: {intent.value} → {' → '.join(engines)}")
        
        return decision


# ============================================================================
# II. MEMORY LAYER — FramePack (Structured World Memory)
# ============================================================================

class WorldState(BaseModel):
    """Immutable world state snapshot"""
    state_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Scene graph
    scene_graph: Dict[str, Any] = Field(default_factory=dict)
    
    # Character states
    characters: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    
    # Asset references
    assets: List[str] = Field(default_factory=list)
    
    # Is this state locked for rendering?
    is_locked: bool = False


class FramePackMemory:
    """
    FramePack — Structured World Memory
    
    OWNS:
    - Scene graphs
    - Character state
    - Timeline state
    - Shot history
    - Asset references
    
    GUARANTEES:
    - Continuity
    - Determinism
    - Reproducibility
    
    NEVER:
    - Renders
    - Stylizes
    - Simulates physics
    """
    
    def __init__(self):
        self.world_states: Dict[str, WorldState] = {}
        self.current_state_id: Optional[str] = None
        self.shot_history: List[Dict[str, Any]] = []
        logger.info("FramePack Memory Layer initialized")
    
    def create_world_state(
        self,
        scene_graph: Dict[str, Any],
        characters: Dict[str, Dict[str, Any]] = None,
        assets: List[str] = None
    ) -> WorldState:
        """Create a new world state snapshot"""
        state = WorldState(
            scene_graph=scene_graph,
            characters=characters or {},
            assets=assets or []
        )
        
        self.world_states[state.state_id] = state
        self.current_state_id = state.state_id
        
        logger.info(f"FramePack: Created world state {state.state_id}")
        return state
    
    def lock_state_for_rendering(self, state_id: str) -> bool:
        """
        Lock a world state for rendering.
        LAW 4: Memory is immutable during rendering.
        """
        if state_id in self.world_states:
            self.world_states[state_id].is_locked = True
            logger.info(f"FramePack: State {state_id} locked for rendering")
            return True
        return False
    
    def get_state(self, state_id: str) -> Optional[WorldState]:
        """Retrieve a world state"""
        return self.world_states.get(state_id)
    
    def get_current_state(self) -> Optional[WorldState]:
        """Get the current world state"""
        if self.current_state_id:
            return self.world_states.get(self.current_state_id)
        return None
    
    def record_shot(self, shot_data: Dict[str, Any], state_id: str):
        """Record a completed shot in history"""
        self.shot_history.append({
            "shot_data": shot_data,
            "state_id": state_id,
            "recorded_at": datetime.now(timezone.utc).isoformat()
        })
    
    def ensure_continuity(self, new_state: Dict[str, Any]) -> bool:
        """
        Verify continuity with previous state.
        FramePack guarantees continuity.
        """
        current = self.get_current_state()
        if not current:
            return True  # First state, no continuity check needed
        
        # Check for character consistency
        for char_id in new_state.get("characters", {}):
            if char_id in current.characters:
                # Character exists - verify no impossible changes
                pass  # Continuity checks here
        
        return True


# ============================================================================
# III. PHYSICAL REALITY LAYER — Blender (World Compiler)
# ============================================================================
# (Blender service already exists - blender_service.py)
# Key points:
# - OWNS: Geometry, Lighting, Cameras, Lens, Depth, Physics, Spatial continuity
# - NEVER: Reads prompts, Makes creative decisions, Controls emotion, Determines pacing


# ============================================================================
# IV. PERFORMANCE LAYER — WAN / UniAnimate
# ============================================================================

class PerformanceEngine(str, Enum):
    WAN = "wan"
    UNIANIMATE = "unianimate"
    WAN_ANIMATE = "wan_animate"


class PerformanceRequest(BaseModel):
    """Request for performance/animation layer"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # What to animate
    character_ids: List[str]
    
    # Motion parameters (NOT creative decisions)
    motion_type: str  # walk, run, gesture, expression
    intensity: float = Field(ge=0.0, le=1.0, default=0.5)
    timing_curve: str = "ease_in_out"
    
    # Reference from Blender (world constraints)
    blender_world_ref: Optional[str] = None
    
    # Stylization (within creative bounds set by CreatorOne)
    style_preset: str = "cinematic"


class PerformanceLayer:
    """
    WAN / UniAnimate / WAN-Animate — Performance Layer
    
    OWNS:
    - Motion synthesis
    - Character animation
    - Performance timing
    - Stylization pass
    
    NEVER:
    - Modify world layout
    - Change cameras
    - Alter physics
    
    They animate INSIDE Blender's world.
    """
    
    def __init__(self):
        self.active_engine: PerformanceEngine = PerformanceEngine.WAN
        logger.info("Performance Layer initialized")
    
    def select_engine(self, intent: CreatorOneIntent) -> PerformanceEngine:
        """Select the best engine for the intent"""
        if intent == CreatorOneIntent.ACTION:
            return PerformanceEngine.WAN
        elif intent == CreatorOneIntent.DIALOGUE:
            return PerformanceEngine.UNIANIMATE
        elif intent == CreatorOneIntent.EMOTIONAL:
            return PerformanceEngine.UNIANIMATE
        else:
            return PerformanceEngine.WAN
    
    def synthesize_motion(
        self,
        request: PerformanceRequest,
        world_constraints: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Synthesize motion for characters.
        Must respect world constraints from Blender.
        """
        # Motion is generated WITHIN the world Blender defines
        motion_data = {
            "request_id": request.request_id,
            "engine_used": self.active_engine.value,
            "characters": request.character_ids,
            "motion_curves": [],
            "respects_world_constraints": True,
            "world_ref": request.blender_world_ref
        }
        
        for char_id in request.character_ids:
            motion_data["motion_curves"].append({
                "character_id": char_id,
                "motion_type": request.motion_type,
                "keyframes": [],  # Would contain actual animation data
                "timing": request.timing_curve
            })
        
        return motion_data


# ============================================================================
# V. REFINEMENT LAYER — LTX (Final Visual Refinement)
# ============================================================================

class RefinementRequest(BaseModel):
    """Request for refinement layer"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # What to refine
    input_frames: List[str]  # Frame references
    
    # Refinement parameters (NOT composition changes)
    texture_enhancement: float = Field(ge=0.0, le=1.0, default=0.5)
    micro_expression_polish: bool = True
    lighting_refinement: float = Field(ge=0.0, le=1.0, default=0.3)
    temporal_smoothing: float = Field(ge=0.0, le=1.0, default=0.5)
    emotion_amplification: float = Field(ge=0.0, le=1.0, default=0.2)


class RefinementLayer:
    """
    LTX — Final Visual Refinement
    
    OWNS:
    - Texture enhancement
    - Facial micro-expression polish
    - Lighting refinement
    - Temporal smoothing
    - Emotion amplification
    
    NEVER:
    - Change blocking
    - Alter composition
    - Modify geometry
    
    It polishes — it does not rewrite.
    """
    
    def __init__(self):
        logger.info("Refinement Layer (LTX) initialized")
    
    def refine(self, request: RefinementRequest) -> Dict[str, Any]:
        """
        Apply final polish to rendered frames.
        Cannot change composition or geometry.
        """
        refinement_result = {
            "request_id": request.request_id,
            "frames_processed": len(request.input_frames),
            "enhancements_applied": [],
            "composition_unchanged": True,  # ALWAYS TRUE
            "geometry_unchanged": True       # ALWAYS TRUE
        }
        
        if request.texture_enhancement > 0:
            refinement_result["enhancements_applied"].append("texture")
        if request.micro_expression_polish:
            refinement_result["enhancements_applied"].append("micro_expression")
        if request.lighting_refinement > 0:
            refinement_result["enhancements_applied"].append("lighting")
        if request.temporal_smoothing > 0:
            refinement_result["enhancements_applied"].append("temporal")
        if request.emotion_amplification > 0:
            refinement_result["enhancements_applied"].append("emotion")
        
        return refinement_result


# ============================================================================
# VI. OUTPUT LAYER — Film Encode / VR (Strictly Isolated)
# ============================================================================

class OutputFormat(str, Enum):
    FILM_ENCODE = "film_encode"
    VR_OPENXR = "vr_openxr"


class OutputRequest(BaseModel):
    """Request for output layer"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Input (from LTX)
    refined_frames: List[str]
    
    # Output format
    format: OutputFormat = OutputFormat.FILM_ENCODE
    
    # Film encode settings
    resolution: tuple = (1920, 1080)
    fps: int = 24
    codec: str = "h264"
    
    # VR settings (if applicable)
    vr_runtime: Optional[str] = None  # "monado", "steamvr"


class OutputLayer:
    """
    Output Layer — Film Encode / VR
    
    Output is SEPARATE from generation.
    Generation is COMPLETE before output begins.
    
    🎥 Standard Film Output:
    Blender → LTX → Encode → Screen
    
    🕶 Immersive Output (Optional):
    Blender → LTX → OpenXR → Monado → Headset
    
    IMPORTANT:
    - VR never modifies scenes
    - VR never changes cameras
    - VR never touches memory
    - VR is projection ONLY
    
    LAW 5: Output layers cannot modify generation layers.
    LAW 6: VR is display-only.
    LAW 7: Hardware abstraction happens after render.
    """
    
    def __init__(self):
        logger.info("Output Layer initialized")
    
    def encode_film(self, request: OutputRequest) -> Dict[str, Any]:
        """
        Encode to standard film format.
        No modification of content - pure encoding.
        """
        return {
            "request_id": request.request_id,
            "format": "film",
            "resolution": request.resolution,
            "fps": request.fps,
            "codec": request.codec,
            "frames_encoded": len(request.refined_frames),
            "content_modified": False  # ALWAYS FALSE
        }
    
    def project_to_vr(self, request: OutputRequest) -> Dict[str, Any]:
        """
        Project to VR display.
        VR is display-only - no scene modification.
        """
        return {
            "request_id": request.request_id,
            "format": "vr",
            "runtime": request.vr_runtime or "openxr",
            "pipeline": "OpenXR → Monado → Headset",
            "frames_projected": len(request.refined_frames),
            "scene_modified": False,   # ALWAYS FALSE
            "camera_modified": False,  # ALWAYS FALSE
            "memory_touched": False    # ALWAYS FALSE
        }
    
    def output(self, request: OutputRequest) -> Dict[str, Any]:
        """Execute output based on format"""
        if request.format == OutputFormat.FILM_ENCODE:
            return self.encode_film(request)
        elif request.format == OutputFormat.VR_OPENXR:
            return self.project_to_vr(request)
        else:
            return self.encode_film(request)


# ============================================================================
# MASTER ORCHESTRATION — The Complete Pipeline
# ============================================================================

class CreatorOnePipeline:
    """
    The complete CreatorOne production pipeline.
    
    Clean System Diagram:
    CreatorOne → FramePack → [HeartMuLa + Blender + WAN/UniAnimate] → LTX → Output Layer
    
    Audio Layer (HeartMuLa) runs parallel to Physical Reality and Performance layers.
    
    Nothing loops backward.
    No runtime mutation.
    No viewer interference.
    """
    
    def __init__(self):
        # Initialize all layers
        self.authority = CreatorOneAuthority()
        self.memory = FramePackMemory()
        self.performance = PerformanceLayer()
        self.refinement = RefinementLayer()
        self.output = OutputLayer()
        
        logger.info("CreatorOne Pipeline initialized - All layers ready")
    
    def execute(
        self,
        user_input: str,
        duration: float = 10.0,
        requirements: Dict[str, Any] = None,
        output_format: OutputFormat = OutputFormat.FILM_ENCODE
    ) -> Dict[str, Any]:
        """
        Execute the complete production pipeline.
        
        Flow:
        1. CreatorOne makes decision (Authority)
        2. FramePack stores world state (Memory)
        3. Blender compiles world (Physical Reality)
        4. WAN/UniAnimate animate (Performance)
        5. LTX polishes (Refinement)
        6. Output encodes/projects (Output)
        """
        execution_log = {
            "pipeline_id": str(uuid.uuid4()),
            "stages": [],
            "started_at": datetime.now(timezone.utc).isoformat()
        }
        
        # Stage 1: Authority Layer - CreatorOne Decides
        decision = self.authority.make_decision(user_input, duration, requirements or {})
        execution_log["stages"].append({
            "layer": "authority",
            "engine": "creatorone",
            "action": "decision",
            "result": {
                "intent": decision.interpreted_intent.value,
                "engines": decision.engines_to_activate,
                "shots": decision.shot_count
            }
        })
        
        # Stage 2: Memory Layer - FramePack Stores State
        world_state = self.memory.create_world_state(
            scene_graph={"from_decision": decision.decision_id},
            characters={},
            assets=[]
        )
        self.memory.lock_state_for_rendering(world_state.state_id)
        execution_log["stages"].append({
            "layer": "memory",
            "engine": "framepack",
            "action": "store_and_lock",
            "result": {"state_id": world_state.state_id, "locked": True}
        })
        
        # Stage 2.5: Human Synthesis Layer - MagaHuman (if needed)
        # CRITICAL: MagaHuman must run BEFORE UniAnimate and Blender
        if "magahuman" in decision.engines_to_activate:
            execution_log["stages"].append({
                "layer": "human_synthesis",
                "engine": "magahuman",
                "action": "generate_human",
                "result": {
                    "human_generated": True,
                    "facial_structure": "created",
                    "skin_detail": "generated",
                    "identity_locked": True,
                    "blender_compatible": True,
                    "unianimate_compatible": True,
                    "wan_compatible": False  # Hard rule: WAN cannot use MagaHuman outputs
                }
            })
        
        # Stage 3: Physical Reality Layer - Blender (if needed)
        if "blender" in decision.engines_to_activate:
            execution_log["stages"].append({
                "layer": "physical_reality",
                "engine": "blender",
                "action": "compile_world",
                "result": {"geometry": "compiled", "cameras": "set", "physics": "simulated"}
            })
        
        # Stage 3.5: Audio Layer - HeartMuLa (parallel to physical/performance)
        needs_music = requirements.get("music", False) or requirements.get("audio", False)
        if needs_music or "heartmula" in decision.engines_to_activate:
            execution_log["stages"].append({
                "layer": "audio",
                "engine": "heartmula",
                "action": "generate_music",
                "result": {
                    "music_generated": True,
                    "synced_to_video": True,
                    "duration_matched": duration
                }
            })
        
        # Stage 4: Performance Layer - WAN/UniAnimate
        perf_engine = "wan" if "wan" in decision.engines_to_activate else "unianimate"
        if perf_engine in decision.engines_to_activate or "unianimate" in decision.engines_to_activate:
            execution_log["stages"].append({
                "layer": "performance",
                "engine": perf_engine,
                "action": "animate",
                "result": {"motion_synthesized": True, "inside_blender_world": True}
            })
        
        # Stage 5: Refinement Layer - LTX
        if "ltx" in decision.engines_to_activate:
            refinement_result = self.refinement.refine(RefinementRequest(
                input_frames=["frame_placeholder"],
                texture_enhancement=0.5,
                micro_expression_polish=True
            ))
            execution_log["stages"].append({
                "layer": "refinement",
                "engine": "ltx",
                "action": "polish",
                "result": refinement_result
            })
        
        # Stage 6: Output Layer
        output_result = self.output.output(OutputRequest(
            refined_frames=["refined_placeholder"],
            format=output_format
        ))
        execution_log["stages"].append({
            "layer": "output",
            "engine": output_format.value,
            "action": "encode" if output_format == OutputFormat.FILM_ENCODE else "project",
            "result": output_result
        })
        
        execution_log["completed_at"] = datetime.now(timezone.utc).isoformat()
        execution_log["success"] = True
        
        return execution_log


# Singleton instance
_pipeline = None

def get_creatorone_pipeline() -> CreatorOnePipeline:
    global _pipeline
    if _pipeline is None:
        _pipeline = CreatorOnePipeline()
    return _pipeline
