"""
FlixSyncTV — Casting System API Routes
=======================================

AI-powered casting with 220 avatars, auto-casting, and evolution memory.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
import logging

from services.casting_engine import get_casting_engine
from services.casting_system_core import (
    BudgetTier, RoleType, Archetype, AvatarCategory, Ethnicity,
    PerformanceType, CharacterRequirement
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/casting", tags=["Casting System"])

from ecosystem.common import current_user  # noqa: E402

# Who made each cast (casts live in the engine's memory, so the owner is kept beside them).
_CAST_OWNER: Dict[str, str] = {}


def _owned_cast(engine, cast_id: str, user: Dict):
    """The cast if the signed-in person made it (or is an admin). Others get the same 404 as a missing cast."""
    cast = next((c for c in engine.casting_history if c.cast_id == cast_id), None)
    if not cast or (_CAST_OWNER.get(cast_id) != str(user["id"]) and user.get("role") != "admin"):
        raise HTTPException(status_code=404, detail="Cast not found")
    return cast


# =============================================================================
# Request Models
# =============================================================================

class CastProjectRequest(BaseModel):
    """Request to cast a project"""
    script_text: str
    project_id: str
    budget_tier: str = "mid"  # lower, mid, high, ultra
    custom_characters: List[Dict[str, Any]] = Field(default_factory=list)


class CharacterRequirementRequest(BaseModel):
    """Character requirement for matching"""
    name: str
    role_type: str = "supporting"
    archetype: str
    traits: List[str] = Field(default_factory=list)
    age_range: str = "adult"
    gender: str = "any"
    ethnicity_preference: Optional[str] = None


class SwapCastRequest(BaseModel):
    """Request to swap an avatar"""
    cast_id: str
    character_id: str
    new_avatar_id: str


class EvolutionUpdateRequest(BaseModel):
    """Request to update avatar evolution"""
    avatar_id: str
    role_id: str
    performance_score: float
    archetype_used: str


class CrowdGenerateRequest(BaseModel):
    """Request to generate a crowd"""
    crowd_type: str  # CROWD001-006
    budget_tier: str = "mid"


# =============================================================================
# SYSTEM INFO
# =============================================================================

@router.get("/info")
async def get_casting_info():
    """Get casting system information"""
    engine = get_casting_engine()
    stats = engine.get_stats()
    
    return {
        "name": "FlixSyncTV Perfect Casting System",
        "version": "1.0.0",
        "total_avatars": stats["total_avatars"],
        "features": [
            "AI-powered script analysis",
            "220 AI avatar database",
            "Archetype-based matching",
            "Evolution memory (GenSim)",
            "Crowd system with 6 templates",
            "Budget-aware casting",
            "Director override controls"
        ],
        "layers": {
            "Neighborly": "Identity (personality, traits, backstory)",
            "AgentSociety": "World role (status, profession, hierarchy)",
            "OASIS": "Interaction (dialogue, emotion, behavior)",
            "GenSim": "Evolution (memory, growth, adaptation)"
        },
        "match_formula": {
            "archetype_fit": "40%",
            "personality_match": "25%",
            "visual_match": "20%",
            "evolution_score": "15%"
        }
    }


@router.get("/stats")
async def get_casting_stats():
    """Get casting system statistics"""
    engine = get_casting_engine()
    return engine.get_stats()


# =============================================================================
# AVATAR DATABASE
# =============================================================================

@router.get("/avatars")
async def list_avatars(
    category: Optional[str] = None,
    archetype: Optional[str] = None,
    ethnicity: Optional[str] = None,
    limit: int = Query(default=50, le=220)
):
    """List avatars with optional filters"""
    engine = get_casting_engine()
    
    # Convert string params to enums
    cat_enum = None
    if category:
        try:
            cat_enum = AvatarCategory(category)
        except ValueError:
            pass
    
    arch_enum = None
    if archetype:
        try:
            arch_enum = Archetype(archetype)
        except ValueError:
            pass
    
    eth_enum = None
    if ethnicity:
        try:
            eth_enum = Ethnicity(ethnicity)
        except ValueError:
            pass
    
    avatars = engine.search_avatars(
        category=cat_enum,
        archetype=arch_enum,
        ethnicity=eth_enum,
        limit=limit
    )
    
    return {
        "avatars": [
            {
                "id": a.id,
                "name": a.name,
                "category": a.category.value,
                "ethnicity": a.ethnicity.value,
                "height": a.height,
                "primary_archetype": a.primary_archetype.value,
                "traits": a.traits,
                "backstory": a.backstory[:100] + "..." if len(a.backstory) > 100 else a.backstory
            }
            for a in avatars
        ],
        "total": len(avatars)
    }


@router.get("/avatars/{avatar_id}")
async def get_avatar(avatar_id: str):
    """Get full avatar profile"""
    engine = get_casting_engine()
    avatar = engine.get_avatar(avatar_id)
    
    if not avatar:
        raise HTTPException(status_code=404, detail="Avatar not found")
    
    return {
        "id": avatar.id,
        "name": avatar.name,
        "category": avatar.category.value,
        "ethnicity": avatar.ethnicity.value,
        "height": avatar.height,
        "backstory": avatar.backstory,
        "traits": avatar.traits,
        "primary_archetype": avatar.primary_archetype.value,
        "secondary_archetypes": [a.value for a in avatar.secondary_archetypes],
        "performance_types": [p.value for p in avatar.performance_types],
        "budget_fit": [b.value for b in avatar.budget_fit],
        "evolution": {
            "total_roles": avatar.evolution.total_roles,
            "casting_weight": avatar.evolution.casting_weight,
            "archetype_mastery": avatar.evolution.archetype_mastery,
            "last_cast": avatar.evolution.last_cast_at.isoformat() if avatar.evolution.last_cast_at else None
        }
    }


@router.get("/avatars/category/{category}")
async def get_avatars_by_category(category: str):
    """Get all avatars in a category"""
    engine = get_casting_engine()
    
    try:
        cat_enum = AvatarCategory(category)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid category: {category}")
    
    avatars = engine.search_avatars(category=cat_enum, limit=100)
    
    return {
        "category": category,
        "avatars": [
            {
                "id": a.id,
                "name": a.name,
                "primary_archetype": a.primary_archetype.value,
                "traits": a.traits
            }
            for a in avatars
        ],
        "count": len(avatars)
    }


# =============================================================================
# CASTING OPERATIONS
# =============================================================================

@router.post("/cast-project")
async def cast_project(request: CastProjectRequest, user: Dict = Depends(current_user)):
    """
    Full casting pipeline for a project.
    
    Pipeline:
    1. Script Analysis
    2. Character Building
    3. Avatar Matching
    4. Cast Optimization
    5. Crowd Generation
    """
    engine = get_casting_engine()
    
    # Convert budget tier
    try:
        budget = BudgetTier(request.budget_tier)
    except ValueError:
        budget = BudgetTier.MID
    
    # Convert custom characters
    custom_chars = None
    if request.custom_characters:
        custom_chars = []
        for char_data in request.custom_characters:
            try:
                arch = Archetype(char_data.get("archetype", "hero"))
                role = RoleType(char_data.get("role_type", "supporting"))
            except ValueError:
                arch = Archetype.HERO
                role = RoleType.SUPPORTING
            
            custom_chars.append(CharacterRequirement(
                name=char_data.get("name", "Character"),
                role_type=role,
                archetype=arch,
                traits=char_data.get("traits", []),
                age_range=char_data.get("age_range", "adult"),
                gender=char_data.get("gender", "any")
            ))
    
    # Cast project
    project_cast = engine.cast_project(
        script_text=request.script_text,
        project_id=request.project_id,
        budget_tier=budget,
        custom_characters=custom_chars
    )
    _CAST_OWNER[project_cast.cast_id] = str(user["id"])

    return {
        "cast_id": project_cast.cast_id,
        "project_id": project_cast.project_id,
        "budget_tier": project_cast.budget_tier.value,
        "leads": [
            {
                "character": m.character_name,
                "avatar_id": m.avatar_id,
                "avatar_name": m.avatar_name,
                "score": m.total_score,
                "locked": m.locked
            }
            for m in project_cast.leads
        ],
        "supporting": [
            {
                "character": m.character_name,
                "avatar_id": m.avatar_id,
                "avatar_name": m.avatar_name,
                "score": m.total_score
            }
            for m in project_cast.supporting
        ],
        "crowd_groups": [
            {
                "id": cg.group_id,
                "name": cg.name,
                "size": cg.size
            }
            for cg in project_cast.crowd_groups
        ],
        "total_cast_size": project_cast.total_cast_size,
        "director_approved": project_cast.director_approved
    }


@router.post("/match-character")
async def match_character(request: CharacterRequirementRequest):
    """
    Find best avatar matches for a character requirement.
    Returns top 5 matches.
    """
    engine = get_casting_engine()
    
    try:
        arch = Archetype(request.archetype)
        role = RoleType(request.role_type)
    except ValueError:
        arch = Archetype.HERO
        role = RoleType.SUPPORTING
    
    eth = None
    if request.ethnicity_preference:
        try:
            eth = Ethnicity(request.ethnicity_preference)
        except ValueError:
            pass
    
    requirement = CharacterRequirement(
        name=request.name,
        role_type=role,
        archetype=arch,
        traits=request.traits,
        age_range=request.age_range,
        gender=request.gender,
        ethnicity_preference=eth
    )
    
    matches = engine.match_avatar(requirement)
    
    return {
        "character": request.name,
        "matches": [
            {
                "rank": i + 1,
                "avatar_id": m.avatar_id,
                "avatar_name": m.avatar_name,
                "total_score": m.total_score,
                "scores": {
                    "archetype": m.archetype_score,
                    "personality": m.personality_score,
                    "visual": m.visual_score,
                    "evolution": m.evolution_score
                },
                "rationale": m.match_rationale
            }
            for i, m in enumerate(matches)
        ]
    }


@router.post("/analyze-script")
async def analyze_script(script_text: str, budget_tier: str = "mid"):
    """Analyze a script to extract characters and requirements"""
    engine = get_casting_engine()
    
    try:
        budget = BudgetTier(budget_tier)
    except ValueError:
        budget = BudgetTier.MID
    
    analysis = engine.analyze_script(script_text, budget)
    
    return {
        "analysis_id": analysis.analysis_id,
        "genre": analysis.genre,
        "tone": analysis.tone,
        "characters": [
            {
                "id": c.character_id,
                "name": c.name,
                "role_type": c.role_type.value,
                "archetype": c.archetype.value,
                "traits": c.traits
            }
            for c in analysis.characters
        ],
        "scene_count": analysis.scene_count,
        "estimated_runtime": analysis.estimated_runtime_minutes,
        "recommended_budget": analysis.recommended_budget_tier.value,
        "crowd_scenes": analysis.crowd_scenes
    }


# =============================================================================
# CROWD SYSTEM
# =============================================================================

@router.get("/crowds/templates")
async def get_crowd_templates():
    """Get all crowd templates"""
    from services.casting_system_core import CROWD_TEMPLATES, CROWD_SCALING
    
    return {
        "templates": {
            k: {
                "name": v.name,
                "description": v.description,
                "base_size": v.size
            }
            for k, v in CROWD_TEMPLATES.items()
        },
        "scaling": {
            k.value: {"min": v[0], "max": v[1]}
            for k, v in CROWD_SCALING.items()
        }
    }


@router.post("/crowds/generate")
async def generate_crowd(request: CrowdGenerateRequest):
    """Generate a crowd group"""
    engine = get_casting_engine()
    
    try:
        budget = BudgetTier(request.budget_tier)
    except ValueError:
        budget = BudgetTier.MID
    
    crowd = engine.generate_crowd(request.crowd_type, budget)
    
    return {
        "group_id": crowd.group_id,
        "name": crowd.name,
        "description": crowd.description,
        "size": crowd.size
    }


# =============================================================================
# DIRECTOR CONTROLS
# =============================================================================

@router.post("/director/swap")
async def director_swap_cast(request: SwapCastRequest, user: Dict = Depends(current_user)):
    """Director override: swap an avatar for a character"""
    engine = get_casting_engine()
    
    project_cast = _owned_cast(engine, request.cast_id, user)
    
    try:
        updated = engine.swap_cast(
            project_cast,
            request.character_id,
            request.new_avatar_id
        )
        return {"success": True, "message": "Cast swapped successfully"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/director/lock/{cast_id}/{character_id}")
async def director_lock_role(cast_id: str, character_id: str, user: Dict = Depends(current_user)):
    """Director override: lock a casting decision"""
    engine = get_casting_engine()
    
    project_cast = _owned_cast(engine, cast_id, user)
    
    engine.lock_role(project_cast, character_id)
    return {"success": True, "message": "Role locked"}


@router.post("/director/approve/{cast_id}")
async def director_approve_cast(cast_id: str, user: Dict = Depends(current_user)):
    """Director final approval of full cast"""
    engine = get_casting_engine()
    
    project_cast = _owned_cast(engine, cast_id, user)
    
    engine.approve_cast(project_cast)
    return {"success": True, "message": "Cast approved"}


# =============================================================================
# EVOLUTION MEMORY
# =============================================================================

@router.post("/evolution/update")
async def update_evolution(request: EvolutionUpdateRequest):
    """Update avatar evolution after a project"""
    engine = get_casting_engine()
    
    try:
        arch = Archetype(request.archetype_used)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid archetype: {request.archetype_used}")
    
    engine.update_evolution(
        avatar_id=request.avatar_id,
        role_id=request.role_id,
        performance_score=request.performance_score,
        archetype_used=arch
    )
    
    return {"success": True, "message": "Evolution updated"}


@router.get("/evolution/{avatar_id}")
async def get_evolution(avatar_id: str):
    """Get avatar's evolution history"""
    engine = get_casting_engine()
    avatar = engine.get_avatar(avatar_id)
    
    if not avatar:
        raise HTTPException(status_code=404, detail="Avatar not found")
    
    evo = avatar.evolution
    
    return {
        "avatar_id": avatar_id,
        "avatar_name": avatar.name,
        "evolution": {
            "total_roles": evo.total_roles,
            "casting_weight": evo.casting_weight,
            "total_screen_time_hours": evo.total_screen_time_hours,
            "archetype_mastery": evo.archetype_mastery,
            "performance_scores": evo.performance_scores,
            "chemistry_relationships": evo.chemistry_relationships,
            "roles_history": evo.roles_history[-10:],  # Last 10 roles
            "last_cast": evo.last_cast_at.isoformat() if evo.last_cast_at else None
        }
    }


# =============================================================================
# ARCHETYPES & ENUMS
# =============================================================================

@router.get("/archetypes")
async def get_archetypes():
    """Get all available archetypes"""
    return {
        "archetypes": [
            {"id": a.value, "name": a.value.replace("_", " ").title()}
            for a in Archetype
        ]
    }


@router.get("/categories")
async def get_categories():
    """Get all avatar categories"""
    return {
        "categories": [
            {"id": c.value, "name": c.value.replace("_", " ").title()}
            for c in AvatarCategory
        ]
    }


@router.get("/budget-tiers")
async def get_budget_tiers():
    """Get budget tier information"""
    return {
        "tiers": {
            "lower": {"range": "$5M - $30M", "crowd_scale": "50-200"},
            "mid": {"range": "$30M - $100M", "crowd_scale": "200-1,000"},
            "high": {"range": "$100M - $250M", "crowd_scale": "1,000-10,000"},
            "ultra": {"range": "$250M - $650M", "crowd_scale": "10,000-100,000+"}
        }
    }
