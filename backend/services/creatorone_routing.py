"""
🎬 CreatorOne Internal Routing Rules (v2 — Physically Deterministic Edition)

Role: Cinematic Director & Engine Orchestrator

CreatorOne never generates video.
It assigns jurisdiction.

Core Philosophy:
1. Single Cognitive Authority - Only CreatorOne sees raw prompts
2. Domain Isolation - Each subsystem owns exactly one domain
3. Deterministic World Rule - All spatial logic through Blender
4. Override Supremacy - Creator override > Auto-routing
"""

from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Literal, Set
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# II. INPUT CLASSIFICATION LAYER
# ============================================================================

class InputType(str, Enum):
    """Input types that CreatorOne can receive"""
    TEXT_PROMPT = "text_prompt"
    SCRIPT = "script"
    STORYBOARD = "storyboard"
    REFERENCE_IMAGE = "reference_image"
    REFERENCE_VIDEO = "reference_video"
    AUDIO = "audio"
    MUSIC = "music"
    DIALOGUE = "dialogue"


class RoutingFlags(BaseModel):
    """
    Internal flags for routing decisions.
    FLAGS NEVER REACH ENGINES - only CreatorOne sees them.
    """
    cinematic: bool = False
    human_present: bool = False
    stylized: bool = False
    anime: bool = False
    realism: bool = False
    crowd_scene: bool = False
    infinite_length: bool = False
    audio_driven: bool = False
    identity_locked: bool = False
    environment_heavy: bool = False
    physics_required: bool = False
    complex_camera: bool = False
    immersive_output: bool = False
    
    # Creator overrides (highest priority)
    force_physical: bool = False
    force_blender: bool = False
    force_wan: bool = False
    force_unianimate: bool = False


# ============================================================================
# III. SCENE DECOMPOSITION (MANDATORY)
# ============================================================================

class SceneStructure(BaseModel):
    """
    Mandatory scene structure.
    No generation without scene structure.
    """
    scene_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Core properties
    duration: float  # seconds
    camera_type: str  # wide, medium, close, tracking, etc.
    motion_intensity: Literal["static", "low", "medium", "high", "extreme"]
    subject_type: Literal["human", "creature", "object", "environment", "abstract"]
    audio_role: Literal["none", "ambient", "dialogue", "music", "sfx"]
    environment_complexity: Literal["simple", "moderate", "complex", "extreme"]
    physics_flag: bool = False


# ============================================================================
# DOMAIN OWNERSHIP TABLE
# ============================================================================

DOMAIN_OWNERSHIP = {
    "intent": "creatorone",
    "memory": "framepack",
    "physical_reality": "blender",
    "performance": "wan_unianimate",
    "refinement": "ltx",
    "identity": "lynx_mocha",
    "infinite_continuity": "skyreel_longlive",
    "output": "encoder_openxr"
}

# No dual ownership allowed
def validate_domain_ownership(domain: str, claimed_owner: str) -> bool:
    """Validate that only the rightful owner accesses a domain"""
    return DOMAIN_OWNERSHIP.get(domain) == claimed_owner


# ============================================================================
# V. PHYSICAL SCENE AUTHORITY LAYER (Blender Triggers)
# ============================================================================

def should_trigger_blender(flags: RoutingFlags, scene: SceneStructure) -> tuple[bool, str]:
    """
    Blender triggers if ANY of these conditions are met.
    Blender = World Compiler = Physical Reality Authority
    """
    reasons = []
    
    if flags.environment_heavy:
        reasons.append("environment_heavy")
    if flags.complex_camera:
        reasons.append("complex_camera")
    if flags.physics_required or scene.physics_flag:
        reasons.append("physics_required")
    if scene.environment_complexity in ["complex", "extreme"]:
        reasons.append("multi-shot continuity")
    if flags.force_physical or flags.force_blender:
        reasons.append("creator_override:force_physical")
    
    triggered = len(reasons) > 0
    reason = ", ".join(reasons) if reasons else "no_trigger"
    
    return triggered, reason


# ============================================================================
# VI. VISUAL PERFORMANCE ROUTING
# ============================================================================

class VisualEngine(str, Enum):
    """Visual performance engines"""
    WAN = "wan"                    # Cinematic Realism
    UNIANIMATE = "unianimate"      # Human Performance
    WAN_ANIMATE = "wan_animate"    # Stylized / Creature


def select_visual_engine(flags: RoutingFlags, scene: SceneStructure) -> tuple[VisualEngine, str]:
    """
    Select the appropriate visual engine based on flags and scene.
    
    Hard Rule: WAN-Animate cannot control humans if UniAnimate active.
    """
    # Creator overrides first
    if flags.force_wan:
        return VisualEngine.WAN, "creator_override:force_wan"
    if flags.force_unianimate:
        return VisualEngine.UNIANIMATE, "creator_override:force_unianimate"
    
    # Human performance routing
    if flags.human_present and flags.realism:
        return VisualEngine.UNIANIMATE, "human_present + realism → UniAnimate"
    
    if flags.human_present and not flags.stylized:
        return VisualEngine.UNIANIMATE, "human_present (default realism) → UniAnimate"
    
    # Stylized / Anime / Creature routing
    if flags.stylized or flags.anime:
        return VisualEngine.WAN_ANIMATE, "stylized/anime → WAN-Animate"
    
    if scene.subject_type == "creature":
        return VisualEngine.WAN_ANIMATE, "creature_motion → WAN-Animate"
    
    # Cinematic realism (default for environments)
    if flags.cinematic or flags.realism or flags.environment_heavy:
        return VisualEngine.WAN, "cinematic/realism/environment → WAN 2.2"
    
    # Default
    return VisualEngine.WAN, "default → WAN 2.2"


# ============================================================================
# VII. REFINEMENT LAYER ROUTING
# ============================================================================

def should_trigger_ltx(flags: RoutingFlags, scene: SceneStructure) -> tuple[bool, str]:
    """
    LTX Studio + LTX-2 routing.
    
    NEVER first. NEVER solo.
    Refinement only - no raw prompts, no geometry edits, no timing control.
    """
    reasons = []
    
    # Emotional emphasis
    if scene.subject_type == "human" and scene.motion_intensity in ["low", "static"]:
        reasons.append("emotional_emphasis")
    
    # Anime + realism hybrid
    if flags.anime and flags.realism:
        reasons.append("anime_realism_hybrid")
    
    # Micro-expression polish
    if flags.human_present and scene.camera_type in ["close", "extreme_close"]:
        reasons.append("micro_expression_polish")
    
    # Audio-video sync refinement
    if flags.audio_driven:
        reasons.append("audio_video_sync")
    
    triggered = len(reasons) > 0
    reason = ", ".join(reasons) if reasons else "no_refinement_needed"
    
    return triggered, reason


# ============================================================================
# VIII. AUDIO ROUTING
# ============================================================================

class AudioEngine(str, Enum):
    """Audio processing engines"""
    WAN_S2V = "wan_s2v"  # Sound-to-Video motion
    OVI = "ovi"          # Dialogue/lip sync


def route_audio(flags: RoutingFlags, scene: SceneStructure) -> tuple[Optional[AudioEngine], str]:
    """
    Audio routing rules.
    
    WAN S2V: Audio → Motion Instructions (no visuals)
    OVI: Audio → Timing Map → Lip sync authority
    """
    if flags.audio_driven:
        return AudioEngine.WAN_S2V, "audio_driven → WAN S2V (motion only)"
    
    if scene.audio_role == "dialogue":
        return AudioEngine.OVI, "dialogue_heavy → OVI (lip sync)"
    
    return None, "no_audio_engine_needed"


# ============================================================================
# IX. IDENTITY ENFORCEMENT
# ============================================================================

class IdentityEngine(str, Enum):
    """Identity enforcement engines"""
    MOCHA = "mocha"  # Post-motion retargeting
    LYNX = "lynx"    # Pre + Post generation subject locking


def get_identity_enforcement(flags: RoutingFlags) -> List[IdentityEngine]:
    """
    Get required identity enforcement engines.
    
    Blender enforces: body proportions, facial mesh integrity
    """
    engines = []
    
    if flags.identity_locked:
        engines.append(IdentityEngine.LYNX)  # Pre + Post
        engines.append(IdentityEngine.MOCHA)  # Post-motion
    elif flags.human_present:
        engines.append(IdentityEngine.MOCHA)  # Post-motion retargeting
    
    return engines


# ============================================================================
# X. INFINITE & LONGFORM
# ============================================================================

class ContinuityEngine(str, Enum):
    """Infinite/longform continuity engines"""
    SKYREEL = "skyreel"    # World state handoff
    LONGLIVE = "longlive"  # Drift prevention


def get_continuity_engines(flags: RoutingFlags) -> List[ContinuityEngine]:
    """
    SkyReel + LongLive manage:
    - World state handoff
    - Memory continuity
    - Drift prevention
    
    If Blender active: SkyReel passes world state to Blender for next scene.
    """
    if flags.infinite_length:
        return [ContinuityEngine.SKYREEL, ContinuityEngine.LONGLIVE]
    return []


# ============================================================================
# XI. OUTPUT LAYER
# ============================================================================

class OutputMode(str, Enum):
    """Output modes - strictly isolated from generation"""
    FILM = "film"          # Blender → LTX → Encode → Screen
    IMMERSIVE = "immersive" # Blender → LTX → OpenXR → Monado → Headset


def get_output_mode(flags: RoutingFlags) -> OutputMode:
    """
    Generation must complete before output begins.
    VR Rules:
    - Cannot alter scene
    - Cannot modify cameras
    - Cannot access FramePack
    - Is projection ONLY
    """
    if flags.immersive_output:
        return OutputMode.IMMERSIVE
    return OutputMode.FILM


# ============================================================================
# XII. CONFLICT RESOLUTION MATRIX
# ============================================================================

CONFLICT_RESOLUTIONS = {
    ("unianimate", "wan_animate"): ("unianimate", "UniAnimate wins (humans)"),
    ("wan", "ltx"): ("wan", "WAN leads, LTX refines"),
    ("audio", "visual"): ("audio", "Audio leads only if audio_driven"),
    ("blender", "visual_engines"): ("blender", "Blender owns geometry"),
    ("infinite", "short"): ("infinite", "Infinite only if flagged"),
    ("vr", "film"): ("film", "Film logic untouched"),
    ("creator_override", "auto"): ("creator_override", "Creator wins"),
}


def resolve_conflict(engine_a: str, engine_b: str) -> tuple[str, str]:
    """Resolve conflicts between engines"""
    key = (engine_a.lower(), engine_b.lower())
    if key in CONFLICT_RESOLUTIONS:
        return CONFLICT_RESOLUTIONS[key]
    
    key_reverse = (engine_b.lower(), engine_a.lower())
    if key_reverse in CONFLICT_RESOLUTIONS:
        winner, reason = CONFLICT_RESOLUTIONS[key_reverse]
        return winner, reason
    
    return engine_a, "no_conflict_resolution_needed"


# ============================================================================
# MASTER ROUTING ENGINE
# ============================================================================

class RoutingDecision(BaseModel):
    """Complete routing decision from CreatorOne"""
    decision_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Input classification
    input_type: InputType
    flags: RoutingFlags
    
    # Scene structure
    scene: SceneStructure
    
    # Backbone (always)
    backbone: str = "framepack"
    
    # Physical layer
    blender_active: bool
    blender_reason: str
    
    # Visual engine
    visual_engine: VisualEngine
    visual_reason: str
    
    # Refinement
    ltx_active: bool
    ltx_reason: str
    
    # Audio
    audio_engine: Optional[AudioEngine]
    audio_reason: str
    
    # Identity
    identity_engines: List[IdentityEngine]
    
    # Continuity
    continuity_engines: List[ContinuityEngine]
    
    # Output
    output_mode: OutputMode
    
    # Final pipeline
    pipeline: List[str]
    
    # Timestamp
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class CreatorOneRouter:
    """
    CreatorOne Internal Routing Engine (v2)
    
    CreatorOne never generates video.
    It assigns jurisdiction.
    
    One-Sentence Summary:
    CreatorOne directs.
    FramePack remembers.
    Blender builds reality.
    WAN and UniAnimate perform.
    LTX refines emotion.
    SkyReel preserves time.
    OpenXR displays the world.
    Nothing overlaps. Nothing improvises.
    """
    
    def __init__(self):
        logger.info("CreatorOne Router v2 (Physically Deterministic Edition) initialized")
    
    def classify_input(self, raw_input: str, input_type: InputType = InputType.TEXT_PROMPT) -> RoutingFlags:
        """
        Classify input and determine routing flags.
        Only CreatorOne sees raw prompts - engines receive structured data.
        """
        flags = RoutingFlags()
        input_lower = raw_input.lower()
        
        # Cinematic detection
        if any(word in input_lower for word in ['cinematic', 'film', 'movie', 'epic', 'dramatic']):
            flags.cinematic = True
        
        # Human detection
        if any(word in input_lower for word in ['person', 'human', 'man', 'woman', 'people', 'face', 'character']):
            flags.human_present = True
        
        # Style detection
        if any(word in input_lower for word in ['anime', 'cartoon', 'animated', '2d']):
            flags.anime = True
            flags.stylized = True
        elif any(word in input_lower for word in ['stylized', 'artistic', 'painterly']):
            flags.stylized = True
        else:
            flags.realism = True
        
        # Environment detection
        if any(word in input_lower for word in ['landscape', 'city', 'building', 'room', 'forest', 'ocean', 'space']):
            flags.environment_heavy = True
        
        # Physics detection
        if any(word in input_lower for word in ['explosion', 'crash', 'fall', 'physics', 'simulation', 'destroy', 'collapse']):
            flags.physics_required = True
        
        # Camera detection
        if any(word in input_lower for word in ['orbit', 'tracking', 'dolly', 'crane', 'steadicam', '360']):
            flags.complex_camera = True
        
        # Audio detection
        if any(word in input_lower for word in ['music', 'song', 'beat', 'rhythm', 'audio', 'sound']):
            flags.audio_driven = True
        
        # Infinite detection
        if any(word in input_lower for word in ['infinite', 'endless', 'continuous', 'longform', 'series']):
            flags.infinite_length = True
        
        # Crowd detection
        if any(word in input_lower for word in ['crowd', 'army', 'many people', 'group']):
            flags.crowd_scene = True
        
        # VR detection
        if any(word in input_lower for word in ['vr', 'immersive', '360', 'headset']):
            flags.immersive_output = True
        
        return flags
    
    def decompose_scene(self, raw_input: str, flags: RoutingFlags, duration: float = 10.0) -> SceneStructure:
        """
        Decompose input into mandatory scene structure.
        No generation without scene structure.
        """
        input_lower = raw_input.lower()
        
        # Determine camera type
        camera_type = "medium"
        if any(word in input_lower for word in ['wide', 'establishing', 'landscape']):
            camera_type = "wide"
        elif any(word in input_lower for word in ['close', 'face', 'detail']):
            camera_type = "close"
        elif any(word in input_lower for word in ['tracking', 'follow']):
            camera_type = "tracking"
        
        # Determine motion intensity
        motion_intensity = "medium"
        if any(word in input_lower for word in ['static', 'still', 'calm']):
            motion_intensity = "static"
        elif any(word in input_lower for word in ['slow', 'gentle']):
            motion_intensity = "low"
        elif any(word in input_lower for word in ['fast', 'action', 'intense']):
            motion_intensity = "high"
        elif any(word in input_lower for word in ['extreme', 'chaos', 'explosion']):
            motion_intensity = "extreme"
        
        # Determine subject type
        subject_type = "environment"
        if flags.human_present:
            subject_type = "human"
        elif any(word in input_lower for word in ['creature', 'monster', 'animal']):
            subject_type = "creature"
        elif any(word in input_lower for word in ['object', 'thing', 'item']):
            subject_type = "object"
        elif flags.stylized and not flags.environment_heavy:
            subject_type = "abstract"
        
        # Determine audio role
        audio_role = "none"
        if any(word in input_lower for word in ['dialogue', 'speak', 'talk', 'conversation']):
            audio_role = "dialogue"
        elif any(word in input_lower for word in ['music', 'song', 'soundtrack']):
            audio_role = "music"
        elif flags.environment_heavy:
            audio_role = "ambient"
        
        # Determine environment complexity
        env_complexity = "moderate"
        if flags.environment_heavy and flags.physics_required:
            env_complexity = "extreme"
        elif flags.environment_heavy:
            env_complexity = "complex"
        elif not flags.environment_heavy:
            env_complexity = "simple"
        
        return SceneStructure(
            duration=duration,
            camera_type=camera_type,
            motion_intensity=motion_intensity,
            subject_type=subject_type,
            audio_role=audio_role,
            environment_complexity=env_complexity,
            physics_flag=flags.physics_required
        )
    
    def route(
        self,
        raw_input: str,
        input_type: InputType = InputType.TEXT_PROMPT,
        duration: float = 10.0,
        creator_overrides: Dict[str, bool] = None
    ) -> RoutingDecision:
        """
        Master routing function.
        
        Pipeline:
        Input → Classification → Scene Decomposition → FramePack (always) 
        → [Blender if triggered] → Visual Engine → [LTX if triggered] → Output
        """
        # Apply creator overrides
        creator_overrides = creator_overrides or {}
        
        # 1. Classify input (only CreatorOne sees raw input)
        flags = self.classify_input(raw_input, input_type)
        
        # Apply creator overrides
        if creator_overrides.get("force_blender"):
            flags.force_blender = True
        if creator_overrides.get("force_wan"):
            flags.force_wan = True
        if creator_overrides.get("force_unianimate"):
            flags.force_unianimate = True
        if creator_overrides.get("immersive"):
            flags.immersive_output = True
        
        # 2. Decompose scene (mandatory)
        scene = self.decompose_scene(raw_input, flags, duration)
        
        # 3. Determine Blender activation
        blender_active, blender_reason = should_trigger_blender(flags, scene)
        
        # 4. Select visual engine
        visual_engine, visual_reason = select_visual_engine(flags, scene)
        
        # 5. Determine LTX activation
        ltx_active, ltx_reason = should_trigger_ltx(flags, scene)
        
        # 6. Route audio
        audio_engine, audio_reason = route_audio(flags, scene)
        
        # 7. Get identity enforcement
        identity_engines = get_identity_enforcement(flags)
        
        # 8. Get continuity engines
        continuity_engines = get_continuity_engines(flags)
        
        # 9. Determine output mode
        output_mode = get_output_mode(flags)
        
        # 10. Build final pipeline
        pipeline = self._build_pipeline(
            blender_active=blender_active,
            visual_engine=visual_engine,
            ltx_active=ltx_active,
            audio_engine=audio_engine,
            identity_engines=identity_engines,
            continuity_engines=continuity_engines,
            output_mode=output_mode
        )
        
        return RoutingDecision(
            input_type=input_type,
            flags=flags,
            scene=scene,
            backbone="framepack",
            blender_active=blender_active,
            blender_reason=blender_reason,
            visual_engine=visual_engine,
            visual_reason=visual_reason,
            ltx_active=ltx_active,
            ltx_reason=ltx_reason,
            audio_engine=audio_engine,
            audio_reason=audio_reason,
            identity_engines=identity_engines,
            continuity_engines=continuity_engines,
            output_mode=output_mode,
            pipeline=pipeline
        )
    
    def _build_pipeline(
        self,
        blender_active: bool,
        visual_engine: VisualEngine,
        ltx_active: bool,
        audio_engine: Optional[AudioEngine],
        identity_engines: List[IdentityEngine],
        continuity_engines: List[ContinuityEngine],
        output_mode: OutputMode
    ) -> List[str]:
        """Build the final pipeline as an ordered list"""
        pipeline = []
        
        # Backbone always first
        pipeline.append("framepack")
        
        # Audio processing (if needed, happens early)
        if audio_engine:
            pipeline.append(audio_engine.value)
        
        # Continuity (for infinite content)
        for engine in continuity_engines:
            if engine == ContinuityEngine.SKYREEL:
                pipeline.append("skyreel")
        
        # Physical layer (if triggered)
        if blender_active:
            pipeline.append("blender")
        
        # Identity pre-pass
        if IdentityEngine.LYNX in identity_engines:
            pipeline.append("lynx_pre")
        
        # Visual performance
        pipeline.append(visual_engine.value)
        
        # Identity post-pass
        if IdentityEngine.MOCHA in identity_engines:
            pipeline.append("mocha")
        if IdentityEngine.LYNX in identity_engines:
            pipeline.append("lynx_post")
        
        # Refinement (if triggered)
        if ltx_active:
            pipeline.append("ltx_studio")
            pipeline.append("ltx_2")
        
        # Continuity drift prevention
        for engine in continuity_engines:
            if engine == ContinuityEngine.LONGLIVE:
                pipeline.append("longlive")
        
        # Output (strictly isolated)
        if output_mode == OutputMode.IMMERSIVE:
            pipeline.append("openxr")
            pipeline.append("monado")
        else:
            pipeline.append("encoder")
        
        return pipeline


# Singleton instance
_router = None

def get_creatorone_router() -> CreatorOneRouter:
    global _router
    if _router is None:
        _router = CreatorOneRouter()
    return _router
