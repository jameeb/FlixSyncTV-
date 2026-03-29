"""
deVinic MagaHuman API Routes
Human Synthesis Layer for CreatorOne Pipeline
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
import logging

from services.magahuman_service import (
    get_magahuman_service,
    HumanRequest,
    HumanGender,
    HumanAgeGroup,
    HumanEthnicity,
    HumanBuildType,
    RealismLevel
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/magahuman", tags=["MagaHuman - Human Synthesis"])


# ============================================================================
# Request Models
# ============================================================================

class GenerateHumanRequest(BaseModel):
    """Request to generate a human asset"""
    character_name: str
    character_role: str = "protagonist"
    
    # Physical attributes
    gender: str = "male"
    age_group: str = "adult"
    age_specific: Optional[int] = None
    ethnicity: str = "european"
    build_type: str = "average"
    height_cm: int = Field(default=175, ge=100, le=220)
    
    # Facial features
    facial_description: Optional[str] = None
    hair_color: str = "brown"
    hair_style: str = "short"
    eye_color: str = "brown"
    skin_tone: str = "medium"
    facial_hair: Optional[str] = None
    
    # Realism
    realism_level: str = "cinematic"
    skin_detail_level: float = Field(default=0.8, ge=0.0, le=1.0)
    
    # Identity
    identity_seed: Optional[int] = None
    lock_identity: bool = True
    
    # References
    reference_image_urls: List[str] = Field(default_factory=list)
    
    # Output
    output_mesh: bool = True
    output_texture_maps: bool = True
    
    # Context
    project_id: Optional[str] = None
    scene_context: Optional[str] = None


class ValidatePipelineRequest(BaseModel):
    """Request to validate pipeline order"""
    pipeline: List[str]


# ============================================================================
# Info Endpoints
# ============================================================================

@router.get("/capabilities")
async def get_capabilities():
    """
    Get MagaHuman capabilities and integration info.
    
    MagaHuman is the Human Synthesis Layer that generates:
    - Facial structure
    - Skin detail
    - Base body mesh
    - Identity consistency seed
    - Photoreal human generation
    
    Pipeline: FramePack → MagaHuman → Blender → UniAnimate
    """
    service = get_magahuman_service()
    return service.get_capabilities()


@router.get("/pipeline-info")
async def get_pipeline_info():
    """
    Get MagaHuman's position and rules in the CreatorOne pipeline.
    """
    return {
        "layer": "V-B. Human Synthesis Layer",
        "name": "deVinic MagaHuman",
        "role": "Human Asset Generator",
        "pipeline_flows": {
            "with_blender": "FramePack → MagaHuman → Blender → UniAnimate → LTX",
            "without_blender": "FramePack → MagaHuman → UniAnimate → LTX"
        },
        "triggers": [
            "human_present = true",
            "identity_locked = true",
            "high facial realism required",
            "close-up shots / dialogue scenes",
            "creator specifies custom character"
        ],
        "hard_rules": [
            "1. MagaHuman must run BEFORE UniAnimate",
            "2. MagaHuman never runs after animation",
            "3. MagaHuman output is authoritative identity base",
            "4. No system can overwrite facial structure except Lynx correction",
            "5. WAN-Animate cannot use MagaHuman outputs (style conflict)"
        ],
        "domain_ownership": {
            "owns": ["Facial structure", "Skin detail", "Base body mesh", "Identity seed"],
            "never_owns": ["Motion", "Animation", "Acting", "Timing", "Emotion", "Lip sync"]
        },
        "integrations": {
            "UniAnimate": "MagaHuman creates, UniAnimate animates (perfect separation)",
            "Lynx": "MagaHuman generates identity, Lynx locks across scenes",
            "Mocha": "MagaHuman creates mesh, Mocha retargets motion",
            "Blender": "MagaHuman outputs → Blender rigged model"
        }
    }


@router.get("/options/genders")
async def get_gender_options():
    """Get available gender options"""
    return {"genders": [g.value for g in HumanGender]}


@router.get("/options/age-groups")
async def get_age_group_options():
    """Get available age group options"""
    return {"age_groups": [a.value for a in HumanAgeGroup]}


@router.get("/options/ethnicities")
async def get_ethnicity_options():
    """Get available ethnicity options"""
    return {"ethnicities": [e.value for e in HumanEthnicity]}


@router.get("/options/build-types")
async def get_build_type_options():
    """Get available body build types"""
    return {"build_types": [b.value for b in HumanBuildType]}


@router.get("/options/realism-levels")
async def get_realism_options():
    """Get available realism levels"""
    return {"realism_levels": [r.value for r in RealismLevel]}


# ============================================================================
# Generation Endpoints
# ============================================================================

@router.post("/generate")
async def generate_human(request: GenerateHumanRequest):
    """
    Generate a human asset using MagaHuman.
    
    Creates:
    - Facial structure with specified features
    - Skin detail (pores, wrinkles, subsurface)
    - Base body mesh (Blender-compatible)
    - Texture maps (diffuse, normal, specular)
    - Identity anchor for Lynx consistency
    
    Example request:
    {
        "character_name": "Elena Rodriguez",
        "gender": "female",
        "age_group": "young_adult",
        "ethnicity": "latin",
        "build_type": "athletic",
        "realism_level": "photoreal",
        "lock_identity": true
    }
    """
    service = get_magahuman_service()
    
    try:
        # Convert string values to enums
        gender = HumanGender(request.gender)
        age_group = HumanAgeGroup(request.age_group)
        ethnicity = HumanEthnicity(request.ethnicity)
        build_type = HumanBuildType(request.build_type)
        realism = RealismLevel(request.realism_level)
        
        human_request = HumanRequest(
            character_name=request.character_name,
            character_role=request.character_role,
            gender=gender,
            age_group=age_group,
            age_specific=request.age_specific,
            ethnicity=ethnicity,
            build_type=build_type,
            height_cm=request.height_cm,
            facial_description=request.facial_description,
            hair_color=request.hair_color,
            hair_style=request.hair_style,
            eye_color=request.eye_color,
            skin_tone=request.skin_tone,
            facial_hair=request.facial_hair,
            realism_level=realism,
            skin_detail_level=request.skin_detail_level,
            identity_seed=request.identity_seed,
            lock_identity=request.lock_identity,
            reference_image_urls=request.reference_image_urls,
            output_mesh=request.output_mesh,
            output_texture_maps=request.output_texture_maps,
            project_id=request.project_id,
            scene_context=request.scene_context
        )
        
        result = await service.generate_human(human_request)
        
        return {
            "success": result.status == "completed",
            "request_id": result.request_id,
            "status": result.status,
            "asset": result.asset.model_dump() if result.asset else None,
            "generation_time_seconds": result.generation_time_seconds,
            "pipeline_next": result.pipeline_next,
            "warnings": result.warnings
        }
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid parameter: {str(e)}")
    except Exception as e:
        logger.error(f"Human generation failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/characters")
async def get_cached_characters():
    """
    Get all cached character assets.
    
    Characters are cached for reuse across scenes to maintain consistency.
    """
    service = get_magahuman_service()
    return {
        "characters": service.get_cached_characters(),
        "count": len(service.character_cache)
    }


@router.get("/characters/{character_name}")
async def get_character(character_name: str):
    """
    Get a specific cached character by name.
    """
    service = get_magahuman_service()
    
    if character_name not in service.character_cache:
        raise HTTPException(status_code=404, detail=f"Character '{character_name}' not found")
    
    asset = service.character_cache[character_name]
    return asset.model_dump()


# ============================================================================
# Validation Endpoints
# ============================================================================

@router.post("/validate-pipeline")
async def validate_pipeline(request: ValidatePipelineRequest):
    """
    Validate that MagaHuman is correctly positioned in a pipeline.
    
    Checks:
    - MagaHuman runs BEFORE UniAnimate
    - MagaHuman never runs after animation
    - WAN-Animate doesn't follow MagaHuman
    
    Example request:
    {
        "pipeline": ["framepack", "magahuman", "blender", "unianimate", "ltx"]
    }
    """
    service = get_magahuman_service()
    
    validation = service.validate_pipeline_order(request.pipeline)
    
    return {
        "valid": validation["valid"],
        "pipeline": request.pipeline,
        "errors": validation["errors"],
        "warnings": validation["warnings"],
        "recommended_order": service.get_pipeline_position(has_blender="blender" in request.pipeline)
    }


@router.post("/should-trigger")
async def check_should_trigger(requirements: Dict[str, Any]):
    """
    Check if MagaHuman should be triggered for given requirements.
    
    Triggers if ANY:
    - human_present = true
    - identity_locked = true
    - high_facial_realism = true
    - close_up = true
    - dialogue_scene = true
    - custom_character = true
    
    Example request:
    {
        "human_present": true,
        "close_up": true,
        "dialogue_scene": true
    }
    """
    service = get_magahuman_service()
    
    should_trigger = service.should_trigger(requirements)
    
    triggered_by = [
        key for key, value in requirements.items()
        if value and key in [
            "human_present", "identity_locked", "high_facial_realism",
            "close_up", "dialogue_scene", "custom_character", "photoreal_human"
        ]
    ]
    
    return {
        "should_trigger": should_trigger,
        "triggered_by": triggered_by,
        "pipeline_position": service.get_pipeline_position() if should_trigger else None
    }


# ============================================================================
# Status Endpoints
# ============================================================================

@router.get("/status/{request_id}")
async def get_generation_status(request_id: str):
    """Get status of a human generation job"""
    service = get_magahuman_service()
    
    result = service.get_job_status(request_id)
    
    if not result:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return {
        "request_id": result.request_id,
        "status": result.status,
        "asset": result.asset.model_dump() if result.asset else None,
        "pipeline_next": result.pipeline_next,
        "warnings": result.warnings
    }
