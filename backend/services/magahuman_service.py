"""
deVinic MagaHuman — Human Asset Generator
Human Synthesis Layer for CreatorOne Pipeline

Role: Generates base human identity, mesh, and visual fidelity BEFORE animation.

Pipeline Position:
  FramePack → MagaHuman → Blender → UniAnimate → LTX → Output
  OR (without Blender):
  FramePack → MagaHuman → UniAnimate → LTX → Output

What MagaHuman Owns (Strict):
  - Facial structure
  - Skin detail
  - Base body mesh
  - Identity consistency seed
  - Photoreal human generation

What MagaHuman NEVER Owns:
  - Motion (UniAnimate)
  - Animation (UniAnimate)
  - Acting (UniAnimate)
  - Timing (CreatorOne)
  - Emotion (LTX)
  - Lip sync (OVI)

Hard Rules:
  1. MagaHuman must run BEFORE UniAnimate
  2. MagaHuman never runs after animation
  3. MagaHuman output is authoritative identity base
  4. No other system can overwrite facial structure except Lynx correction
  5. WAN-Animate cannot use MagaHuman outputs (prevents style conflict)
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum
import logging
import uuid
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class HumanGender(str, Enum):
    """Human gender options"""
    MALE = "male"
    FEMALE = "female"
    ANDROGYNOUS = "androgynous"
    NON_BINARY = "non_binary"


class HumanAgeGroup(str, Enum):
    """Age group categories"""
    CHILD = "child"          # 5-12
    TEEN = "teen"            # 13-19
    YOUNG_ADULT = "young_adult"  # 20-35
    ADULT = "adult"          # 36-55
    MATURE = "mature"        # 56-70
    ELDERLY = "elderly"      # 70+


class HumanEthnicity(str, Enum):
    """Ethnicity options for diversity"""
    EAST_ASIAN = "east_asian"
    SOUTH_ASIAN = "south_asian"
    SOUTHEAST_ASIAN = "southeast_asian"
    AFRICAN = "african"
    AFRICAN_AMERICAN = "african_american"
    EUROPEAN = "european"
    LATIN = "latin"
    MIDDLE_EASTERN = "middle_eastern"
    PACIFIC_ISLANDER = "pacific_islander"
    NATIVE_AMERICAN = "native_american"
    MIXED = "mixed"
    FANTASY = "fantasy"  # For non-human humanoids


class HumanBuildType(str, Enum):
    """Body build types"""
    SLIM = "slim"
    ATHLETIC = "athletic"
    AVERAGE = "average"
    MUSCULAR = "muscular"
    HEAVYSET = "heavyset"
    PETITE = "petite"


class RealismLevel(str, Enum):
    """Realism levels for human generation"""
    PHOTOREAL = "photoreal"        # Maximum realism
    CINEMATIC = "cinematic"        # Film-quality
    STYLIZED = "stylized"          # Artistic interpretation
    SEMI_REAL = "semi_real"        # Between real and stylized
    ANIME = "anime"                # Anime-style (2D-ish 3D)


class HumanRequest(BaseModel):
    """Request to generate a human asset"""
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Character identity
    character_name: str
    character_role: str = "protagonist"  # protagonist, antagonist, supporting, background
    
    # Physical attributes
    gender: HumanGender = HumanGender.MALE
    age_group: HumanAgeGroup = HumanAgeGroup.ADULT
    age_specific: Optional[int] = None  # Specific age if needed
    ethnicity: HumanEthnicity = HumanEthnicity.EUROPEAN
    build_type: HumanBuildType = HumanBuildType.AVERAGE
    height_cm: int = Field(default=175, ge=100, le=220)
    
    # Facial features (detailed)
    facial_description: Optional[str] = None  # "Strong jawline, deep-set eyes..."
    hair_color: str = "brown"
    hair_style: str = "short"
    eye_color: str = "brown"
    skin_tone: str = "medium"
    facial_hair: Optional[str] = None  # "full beard", "stubble", None
    
    # Realism settings
    realism_level: RealismLevel = RealismLevel.CINEMATIC
    skin_detail_level: float = Field(default=0.8, ge=0.0, le=1.0)  # Pores, wrinkles, etc.
    
    # Identity locking
    identity_seed: Optional[int] = None  # For consistency across generations
    lock_identity: bool = True  # If True, generates Lynx-compatible anchor
    
    # Reference images
    reference_image_urls: List[str] = Field(default_factory=list)
    
    # Output settings
    output_mesh: bool = True  # Generate 3D mesh for Blender
    output_texture_maps: bool = True  # Diffuse, normal, spec maps
    
    # Project context
    project_id: Optional[str] = None
    scene_context: Optional[str] = None  # "Close-up dialogue", "Action sequence"


class HumanAsset(BaseModel):
    """Generated human asset"""
    asset_id: str
    character_name: str
    
    # Identity
    identity_seed: int
    identity_anchor: Optional[str] = None  # Lynx anchor ID
    
    # Physical data
    gender: str
    age: int
    ethnicity: str
    build_type: str
    height_cm: int
    
    # Generated assets
    mesh_url: Optional[str] = None
    texture_diffuse_url: Optional[str] = None
    texture_normal_url: Optional[str] = None
    texture_specular_url: Optional[str] = None
    preview_image_url: Optional[str] = None
    
    # Metadata
    realism_level: str
    blender_compatible: bool = True
    unianimate_compatible: bool = True
    wan_compatible: bool = False  # WAN cannot use MagaHuman outputs
    
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class HumanGenerationResult(BaseModel):
    """Result from human generation"""
    request_id: str
    status: str = "pending"  # pending, processing, completed, failed
    
    # Generated asset
    asset: Optional[HumanAsset] = None
    
    # Processing info
    generation_time_seconds: Optional[float] = None
    pipeline_next: str = "blender"  # What comes next in pipeline
    
    # Warnings
    warnings: List[str] = Field(default_factory=list)


class MagaHumanService:
    """
    deVinic MagaHuman — Human Synthesis Layer
    
    Generates base human identity, mesh, and visual fidelity BEFORE animation.
    
    Pipeline position: Between FramePack and Blender/UniAnimate
    
    Integration:
    - With UniAnimate: MagaHuman creates, UniAnimate animates (perfect separation)
    - With Lynx: MagaHuman generates identity, Lynx locks across scenes
    - With Mocha: MagaHuman creates mesh, Mocha retargets motion onto it
    - With Blender: MagaHuman outputs rigged model for Blender
    """
    
    def __init__(self):
        self.active_jobs: Dict[str, HumanGenerationResult] = {}
        self.character_cache: Dict[str, HumanAsset] = {}  # Cache by character name
        logger.info("MagaHuman Service initialized - Human Synthesis Layer ready")
    
    def should_trigger(self, requirements: Dict[str, Any]) -> bool:
        """
        Determine if MagaHuman should be triggered.
        
        Triggers if ANY:
        - human_present = true
        - identity_locked = true
        - high facial realism required
        - close-up shots / dialogue scenes
        - creator specifies custom character
        """
        triggers = [
            requirements.get("human_present", False),
            requirements.get("identity_locked", False),
            requirements.get("high_facial_realism", False),
            requirements.get("close_up", False),
            requirements.get("dialogue_scene", False),
            requirements.get("custom_character", False),
            requirements.get("photoreal_human", False)
        ]
        return any(triggers)
    
    def get_pipeline_position(self, has_blender: bool = True) -> List[str]:
        """
        Get the correct pipeline position for MagaHuman.
        
        With Blender: FramePack → MagaHuman → Blender → UniAnimate
        Without Blender: FramePack → MagaHuman → UniAnimate
        """
        if has_blender:
            return ["framepack", "magahuman", "blender", "unianimate", "ltx"]
        return ["framepack", "magahuman", "unianimate", "ltx"]
    
    async def generate_human(self, request: HumanRequest) -> HumanGenerationResult:
        """
        Generate a human asset.
        
        This creates:
        - Facial structure
        - Skin detail
        - Base body mesh
        - Identity consistency seed
        - Texture maps for Blender
        """
        import time
        start_time = time.time()
        
        result = HumanGenerationResult(
            request_id=request.request_id,
            status="processing"
        )
        
        self.active_jobs[request.request_id] = result
        
        try:
            # Generate identity seed if not provided
            identity_seed = request.identity_seed or int(time.time()) % 1000000
            
            # Determine specific age from age group if not specified
            age_specific = request.age_specific
            if not age_specific:
                age_map = {
                    HumanAgeGroup.CHILD: 10,
                    HumanAgeGroup.TEEN: 16,
                    HumanAgeGroup.YOUNG_ADULT: 28,
                    HumanAgeGroup.ADULT: 42,
                    HumanAgeGroup.MATURE: 60,
                    HumanAgeGroup.ELDERLY: 75
                }
                age_specific = age_map.get(request.age_group, 35)
            
            # Generate Lynx anchor if identity lock requested
            identity_anchor = None
            if request.lock_identity:
                identity_anchor = f"lynx_anchor_{identity_seed}_{request.character_name.lower().replace(' ', '_')}"
            
            # Create the human asset
            asset = HumanAsset(
                asset_id=f"mh_{request.request_id[:8]}",
                character_name=request.character_name,
                identity_seed=identity_seed,
                identity_anchor=identity_anchor,
                gender=request.gender.value,
                age=age_specific,
                ethnicity=request.ethnicity.value,
                build_type=request.build_type.value,
                height_cm=request.height_cm,
                realism_level=request.realism_level.value,
                blender_compatible=True,
                unianimate_compatible=True,
                wan_compatible=False  # Hard rule: WAN cannot use MagaHuman outputs
            )
            
            # Generate asset URLs (in production, these would be actual generated files)
            if request.output_mesh:
                asset.mesh_url = f"/api/magahuman/assets/{asset.asset_id}/mesh.fbx"
            
            if request.output_texture_maps:
                asset.texture_diffuse_url = f"/api/magahuman/assets/{asset.asset_id}/diffuse.png"
                asset.texture_normal_url = f"/api/magahuman/assets/{asset.asset_id}/normal.png"
                asset.texture_specular_url = f"/api/magahuman/assets/{asset.asset_id}/specular.png"
            
            asset.preview_image_url = f"/api/magahuman/assets/{asset.asset_id}/preview.png"
            
            # Cache the character for reuse
            self.character_cache[request.character_name] = asset
            
            # Update result
            generation_time = time.time() - start_time
            result.status = "completed"
            result.asset = asset
            result.generation_time_seconds = generation_time
            
            # Determine next pipeline step
            # MagaHuman always goes to Blender if 3D is needed, otherwise UniAnimate
            result.pipeline_next = "blender" if request.output_mesh else "unianimate"
            
            # Add warnings if needed
            if request.realism_level == RealismLevel.ANIME:
                result.warnings.append("Anime style may reduce facial detail fidelity")
            
            logger.info(f"MagaHuman generated human: {request.character_name} in {generation_time:.2f}s")
            
        except Exception as e:
            logger.error(f"MagaHuman generation failed: {e}")
            result.status = "failed"
            result.warnings.append(str(e))
        
        self.active_jobs[request.request_id] = result
        return result
    
    async def get_or_create_character(
        self,
        character_name: str,
        request: Optional[HumanRequest] = None
    ) -> HumanAsset:
        """
        Get existing character or create new one.
        Ensures character consistency across scenes.
        """
        # Check cache first
        if character_name in self.character_cache:
            logger.info(f"Returning cached character: {character_name}")
            return self.character_cache[character_name]
        
        # Create new if request provided
        if request:
            result = await self.generate_human(request)
            if result.status == "completed" and result.asset:
                return result.asset
        
        # Return None if character doesn't exist and no request to create
        return None
    
    def validate_pipeline_order(self, pipeline: List[str]) -> Dict[str, Any]:
        """
        Validate that MagaHuman is correctly positioned in pipeline.
        
        Hard Rules:
        1. MagaHuman must run BEFORE UniAnimate
        2. MagaHuman never runs after animation
        3. WAN-Animate cannot follow MagaHuman
        """
        errors = []
        warnings = []
        
        if "magahuman" not in pipeline:
            return {"valid": True, "errors": [], "warnings": ["MagaHuman not in pipeline"]}
        
        mh_index = pipeline.index("magahuman")
        
        # Rule 1 & 2: MagaHuman before UniAnimate
        if "unianimate" in pipeline:
            ua_index = pipeline.index("unianimate")
            if mh_index > ua_index:
                errors.append("VIOLATION: MagaHuman must run BEFORE UniAnimate")
        
        # Rule 5: WAN cannot follow MagaHuman
        if "wan" in pipeline:
            wan_index = pipeline.index("wan")
            if wan_index > mh_index:
                errors.append("VIOLATION: WAN-Animate cannot use MagaHuman outputs (style conflict)")
        
        # MagaHuman should come after FramePack
        if "framepack" in pipeline:
            fp_index = pipeline.index("framepack")
            if mh_index < fp_index:
                errors.append("VIOLATION: MagaHuman should come after FramePack")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "warnings": warnings
        }
    
    def get_capabilities(self) -> Dict[str, Any]:
        """Get MagaHuman capabilities"""
        return {
            "name": "deVinic MagaHuman",
            "layer": "Human Synthesis Layer",
            "role": "Human Asset Generator",
            "pipeline_position": "After FramePack, Before Blender/UniAnimate",
            "owns": [
                "Facial structure",
                "Skin detail (pores, wrinkles, subsurface)",
                "Base body mesh",
                "Identity consistency seed",
                "Photoreal human generation",
                "Texture maps (diffuse, normal, specular)"
            ],
            "never_owns": [
                "Motion (UniAnimate)",
                "Animation (UniAnimate)",
                "Acting (UniAnimate)",
                "Timing (CreatorOne)",
                "Emotion (LTX)",
                "Lip sync (OVI)"
            ],
            "integrations": {
                "UniAnimate": "MagaHuman creates body+face, UniAnimate handles movement+acting",
                "Lynx": "MagaHuman generates identity, Lynx locks across scenes",
                "Mocha": "MagaHuman creates mesh, Mocha retargets motion onto it",
                "Blender": "MagaHuman outputs rigged model for Blender physics/lighting"
            },
            "hard_rules": [
                "1. Must run BEFORE UniAnimate",
                "2. Never runs after animation",
                "3. Output is authoritative identity base",
                "4. Only Lynx can correct facial structure",
                "5. WAN-Animate cannot use MagaHuman outputs"
            ],
            "supported_realism": [r.value for r in RealismLevel],
            "supported_ethnicities": [e.value for e in HumanEthnicity],
            "supported_builds": [b.value for b in HumanBuildType],
            "output_formats": ["FBX mesh", "PNG textures", "Blender-compatible rig"]
        }
    
    def get_job_status(self, request_id: str) -> Optional[HumanGenerationResult]:
        """Get status of a generation job"""
        return self.active_jobs.get(request_id)
    
    def get_cached_characters(self) -> List[Dict[str, Any]]:
        """Get all cached characters"""
        return [
            {
                "name": asset.character_name,
                "asset_id": asset.asset_id,
                "identity_seed": asset.identity_seed,
                "gender": asset.gender,
                "age": asset.age,
                "realism": asset.realism_level
            }
            for asset in self.character_cache.values()
        ]


# Singleton instance
_magahuman_service = None

def get_magahuman_service() -> MagaHumanService:
    global _magahuman_service
    if _magahuman_service is None:
        _magahuman_service = MagaHumanService()
    return _magahuman_service
