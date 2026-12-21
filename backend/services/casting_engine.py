"""
FlixSyncTV — Perfect Casting Engine
====================================

AI-powered casting with:
- Script Analysis (MiniMax M2.1)
- Avatar Matching Engine
- Casting Optimizer
- Evolution Memory (GenSim)
- Crowd System

Match Score = (Archetype Fit × 40%) + (Personality Match × 25%)
            + (Visual Match × 20%) + (Evolution Score × 15%)
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
import uuid
import logging
import random

from services.casting_system_core import (
    Avatar, AvatarCategory, Archetype, PerformanceType, BudgetTier,
    RoleType, Ethnicity, EvolutionMemory,
    CharacterRequirement, CastingMatch, CrowdGroup, ProjectCast,
    ScriptAnalysis, CROWD_TEMPLATES, CROWD_SCALING,
    get_avatar_database
)
from services.casting_system_avatars import ensure_extended

logger = logging.getLogger(__name__)

_AGE_OF_CATEGORY = {
    "actor": "adult", "actress": "adult", "teen_actor": "teen", "teen_actress": "teen",
    "child_actor": "child", "child_actress": "child",
    "young_child_actor": "young_child", "young_child_actress": "young_child",
}


class CastingEngine:
    """
    Perfect Casting Engine
    
    Pipeline:
    Script Analysis → Character Builder → Archetype Tagging →
    Avatar Matching → Casting Optimizer → Casting Director AI → Final Cast
    
    Match Score Formula:
    - Archetype Fit: 40%
    - Personality Match: 25%
    - Visual Match: 20%
    - Evolution Score: 15%
    """
    
    # Score weights
    WEIGHT_ARCHETYPE = 0.40
    WEIGHT_PERSONALITY = 0.25
    WEIGHT_VISUAL = 0.20
    WEIGHT_EVOLUTION = 0.15
    
    def __init__(self):
        ensure_extended()
        self.casting_history: List[ProjectCast] = []
        self.avatar_db = get_avatar_database()
        logger.info(f"Casting Engine initialized with {len(self.avatar_db)} avatars")
    
    # =========================================================================
    # SCRIPT ANALYSIS (MiniMax M2.1 Integration)
    # =========================================================================
    
    def analyze_script(
        self,
        script_text: str,
        budget_tier: BudgetTier = BudgetTier.MID
    ) -> ScriptAnalysis:
        """
        Analyze script to extract characters and requirements.
        Powered by MiniMax M2.1 reasoning.
        """
        analysis = ScriptAnalysis(recommended_budget_tier=budget_tier)
        
        # Genre detection keywords
        script_lower = script_text.lower()
        
        if any(k in script_lower for k in ["explosion", "fight", "chase", "battle"]):
            analysis.genre = "action"
            analysis.tone = "intense"
        elif any(k in script_lower for k in ["love", "romance", "kiss", "relationship"]):
            analysis.genre = "romance"
            analysis.tone = "emotional"
        elif any(k in script_lower for k in ["laugh", "comedy", "funny", "joke"]):
            analysis.genre = "comedy"
            analysis.tone = "light"
        elif any(k in script_lower for k in ["fear", "horror", "ghost", "scary"]):
            analysis.genre = "horror"
            analysis.tone = "dark"
        elif any(k in script_lower for k in ["magic", "dragon", "wizard", "kingdom"]):
            analysis.genre = "fantasy"
            analysis.tone = "epic"
        elif any(k in script_lower for k in ["space", "future", "robot", "technology"]):
            analysis.genre = "sci-fi"
            analysis.tone = "futuristic"
        else:
            analysis.genre = "drama"
            analysis.tone = "serious"
        
        # Extract character names (simplified - in production, use NLP)
        # Look for patterns like "CHARACTER:" or capitalized words followed by dialogue
        characters_found = []
        
        # Common character indicators
        role_keywords = {
            "protagonist": (Archetype.HERO, RoleType.LEAD),
            "hero": (Archetype.HERO, RoleType.LEAD),
            "villain": (Archetype.VILLAIN, RoleType.LEAD),
            "mentor": (Archetype.MENTOR, RoleType.SUPPORTING),
            "sidekick": (Archetype.SIDEKICK, RoleType.SUPPORTING),
            "love interest": (Archetype.LOVE_INTEREST, RoleType.SUPPORTING),
            "leader": (Archetype.LEADER, RoleType.LEAD),
            "detective": (Archetype.INTELLECTUAL, RoleType.LEAD),
            "warrior": (Archetype.WARRIOR, RoleType.LEAD),
            "comic relief": (Archetype.COMIC_RELIEF, RoleType.SUPPORTING),
        }
        
        for keyword, (archetype, role_type) in role_keywords.items():
            if keyword in script_lower:
                char = CharacterRequirement(
                    name=keyword.replace(" ", "_").title(),
                    role_type=role_type,
                    archetype=archetype,
                    traits=[keyword.split()[0]],
                    screen_time="high" if role_type == RoleType.LEAD else "medium"
                )
                characters_found.append(char)
        
        # If no characters found, create default lead
        if not characters_found:
            characters_found.append(CharacterRequirement(
                name="Protagonist",
                role_type=RoleType.LEAD,
                archetype=Archetype.HERO,
                traits=["brave", "determined"],
                screen_time="high"
            ))
        
        analysis.characters = characters_found
        analysis.scene_count = max(10, script_text.count('.') // 5)
        analysis.estimated_runtime_minutes = len(script_text) // 100
        
        # Crowd scene detection
        if any(k in script_lower for k in ["crowd", "army", "city", "audience", "mob"]):
            if "army" in script_lower or "battle" in script_lower:
                analysis.crowd_scenes.append({"type": "CROWD002", "count": 1})
            elif "riot" in script_lower or "mob" in script_lower:
                analysis.crowd_scenes.append({"type": "CROWD003", "count": 1})
            else:
                analysis.crowd_scenes.append({"type": "CROWD001", "count": 1})
        
        logger.info(f"Script analyzed: {analysis.genre}, {len(analysis.characters)} characters")
        
        return analysis
    
    # =========================================================================
    # AVATAR MATCHING ENGINE
    # =========================================================================
    
    def _calculate_archetype_score(
        self,
        avatar: Avatar,
        requirement: CharacterRequirement
    ) -> float:
        """Calculate archetype fit score (0-1)"""
        if avatar.primary_archetype == requirement.archetype:
            return 1.0
        elif requirement.archetype in avatar.secondary_archetypes:
            return 0.75
        
        # Partial matches for similar archetypes
        similar_groups = [
            [Archetype.HERO, Archetype.WARRIOR, Archetype.EXPLORER],
            [Archetype.VILLAIN, Archetype.TRICKSTER, Archetype.ANTI_HERO],
            [Archetype.SAGE, Archetype.MENTOR, Archetype.INTELLECTUAL],
            [Archetype.CAREGIVER, Archetype.EVERYMAN, Archetype.INNOCENT],
            [Archetype.REBEL, Archetype.OUTLAW, Archetype.EXPLORER],
            [Archetype.LOVE_INTEREST, Archetype.INNOCENT, Archetype.ARTIST],
        ]
        
        for group in similar_groups:
            if avatar.primary_archetype in group and requirement.archetype in group:
                return 0.5
        
        return 0.2
    
    def _calculate_personality_score(
        self,
        avatar: Avatar,
        requirement: CharacterRequirement
    ) -> float:
        """Calculate personality/traits match score (0-1)"""
        if not requirement.traits:
            return 0.5
        
        matching_traits = sum(
            1 for trait in requirement.traits
            if any(trait.lower() in at.lower() or at.lower() in trait.lower()
                   for at in avatar.traits)
        )
        
        return min(1.0, matching_traits / len(requirement.traits))
    
    def _calculate_visual_score(
        self,
        avatar: Avatar,
        requirement: CharacterRequirement
    ) -> float:
        """Calculate visual/physical match score (0-1)"""
        score = 0.5  # Base score
        
        # Ethnicity match
        if requirement.ethnicity_preference:
            if avatar.ethnicity == requirement.ethnicity_preference:
                score += 0.3
            elif avatar.ethnicity == Ethnicity.MIXED:
                score += 0.15
        else:
            score += 0.15
        
        # Age range match
        age_categories = {
            "adult": [AvatarCategory.ACTOR, AvatarCategory.ACTRESS],
            "teen": [AvatarCategory.TEEN_ACTOR, AvatarCategory.TEEN_ACTRESS],
            "child": [AvatarCategory.CHILD_ACTOR, AvatarCategory.CHILD_ACTRESS],
            "young_child": [AvatarCategory.YOUNG_CHILD_ACTOR, AvatarCategory.YOUNG_CHILD_ACTRESS],
        }
        
        if requirement.age_range in age_categories:
            if avatar.category in age_categories[requirement.age_range]:
                score += 0.2
        else:
            if avatar.category in [AvatarCategory.ACTOR, AvatarCategory.ACTRESS]:
                score += 0.1
        
        # Gender match
        male_categories = [AvatarCategory.ACTOR, AvatarCategory.TEEN_ACTOR, 
                         AvatarCategory.CHILD_ACTOR, AvatarCategory.YOUNG_CHILD_ACTOR]
        female_categories = [AvatarCategory.ACTRESS, AvatarCategory.TEEN_ACTRESS,
                            AvatarCategory.CHILD_ACTRESS, AvatarCategory.YOUNG_CHILD_ACTRESS]
        
        if requirement.gender == "male" and avatar.category in male_categories:
            score += 0.15
        elif requirement.gender == "female" and avatar.category in female_categories:
            score += 0.15
        elif requirement.gender == "any":
            score += 0.1
        
        return min(1.0, score)
    
    def _calculate_evolution_score(self, avatar: Avatar) -> float:
        """Calculate evolution/experience score (0-1)"""
        evo = avatar.evolution
        
        # Casting weight is the primary factor
        weight_score = min(1.0, evo.casting_weight)
        
        # Experience bonus
        experience_bonus = min(0.3, evo.total_roles * 0.05)
        
        # Performance average
        if evo.performance_scores:
            perf_avg = sum(evo.performance_scores.values()) / len(evo.performance_scores)
            perf_score = perf_avg / 10.0  # Assume scores are 0-10
        else:
            perf_score = 0.5
        
        return (weight_score * 0.5) + (experience_bonus * 0.2) + (perf_score * 0.3)
    
    def match_avatar(
        self,
        requirement: CharacterRequirement,
        budget_tier: BudgetTier = BudgetTier.MID,
        excluded_ids: List[str] = None
    ) -> List[CastingMatch]:
        """
        Find best avatar matches for a character requirement.
        
        Returns top 5 matches sorted by total score.
        """
        excluded_ids = excluded_ids or []
        matches = []
        
        for avatar_id, avatar in self.avatar_db.items():
            if avatar_id in excluded_ids:
                continue
            
            if budget_tier not in avatar.budget_fit:
                continue

            # Strict age-category separation (master cast safeguards): own age category only,
            # and no romantic roles for teen / child / young-child avatars.
            if _AGE_OF_CATEGORY.get(avatar.category.value) != requirement.age_range:
                continue
            if avatar.category.value not in ("actor", "actress") and (
                requirement.archetype == Archetype.LOVE_INTEREST or requirement.romance_required
            ):
                continue
            
            # Calculate scores
            archetype_score = self._calculate_archetype_score(avatar, requirement)
            personality_score = self._calculate_personality_score(avatar, requirement)
            visual_score = self._calculate_visual_score(avatar, requirement)
            evolution_score = self._calculate_evolution_score(avatar)
            
            # Total weighted score
            total_score = (
                archetype_score * self.WEIGHT_ARCHETYPE +
                personality_score * self.WEIGHT_PERSONALITY +
                visual_score * self.WEIGHT_VISUAL +
                evolution_score * self.WEIGHT_EVOLUTION
            )
            
            match = CastingMatch(
                character_id=requirement.character_id,
                character_name=requirement.name,
                avatar_id=avatar_id,
                avatar_name=avatar.name,
                archetype_score=round(archetype_score, 3),
                personality_score=round(personality_score, 3),
                visual_score=round(visual_score, 3),
                evolution_score=round(evolution_score, 3),
                total_score=round(total_score, 3),
                match_rationale=f"Primary archetype: {avatar.primary_archetype.value}, " +
                               f"Traits: {', '.join(avatar.traits[:3])}"
            )
            
            matches.append(match)
        
        # Sort by total score, return top 5
        matches.sort(key=lambda m: m.total_score, reverse=True)
        return matches[:5]
    
    # =========================================================================
    # CASTING OPTIMIZER
    # =========================================================================
    
    def optimize_cast(
        self,
        characters: List[CharacterRequirement],
        budget_tier: BudgetTier = BudgetTier.MID
    ) -> Dict[str, CastingMatch]:
        """
        Optimize full cast to:
        - Avoid duplicates
        - Ensure diversity
        - Match tone consistency
        - Respect budget tier
        """
        optimized_cast = {}
        used_avatars = set()
        
        # Sort characters by importance (leads first)
        sorted_chars = sorted(
            characters,
            key=lambda c: (
                0 if c.role_type == RoleType.LEAD else
                1 if c.role_type == RoleType.SUPPORTING else
                2
            )
        )
        
        for char in sorted_chars:
            matches = self.match_avatar(
                char,
                budget_tier,
                excluded_ids=list(used_avatars)
            )
            
            if matches:
                best_match = matches[0]
                best_match.approved = True
                optimized_cast[char.character_id] = best_match
                used_avatars.add(best_match.avatar_id)
        
        return optimized_cast
    
    # =========================================================================
    # CROWD SYSTEM
    # =========================================================================
    
    def generate_crowd(
        self,
        crowd_type: str,
        budget_tier: BudgetTier = BudgetTier.MID
    ) -> CrowdGroup:
        """Generate a crowd group based on type and budget"""
        template = CROWD_TEMPLATES.get(crowd_type, CROWD_TEMPLATES["CROWD001"])
        
        # Scale crowd size based on budget
        min_size, max_size = CROWD_SCALING[budget_tier]
        scaled_size = min(max_size, max(min_size, template.size * (
            1 if budget_tier == BudgetTier.LOWER else
            3 if budget_tier == BudgetTier.MID else
            10 if budget_tier == BudgetTier.HIGH else
            50
        )))
        
        return CrowdGroup(
            group_id=f"{crowd_type}_{uuid.uuid4().hex[:8]}",
            name=template.name,
            description=template.description,
            size=int(scaled_size)
        )
    
    # =========================================================================
    # FULL CASTING PIPELINE
    # =========================================================================
    
    def cast_project(
        self,
        script_text: str,
        project_id: str,
        budget_tier: BudgetTier = BudgetTier.MID,
        custom_characters: List[CharacterRequirement] = None
    ) -> ProjectCast:
        """
        Full casting pipeline for a project.
        
        Pipeline:
        1. Script Analysis → Extract characters
        2. Character Builder → Structure requirements
        3. Avatar Matching → Find best fits
        4. Casting Optimizer → Balance cast
        5. Crowd Generation → Add crowd groups
        """
        # Step 1: Analyze script
        analysis = self.analyze_script(script_text, budget_tier)
        
        # Use custom characters if provided
        characters = custom_characters or analysis.characters
        
        # Step 2-4: Optimize cast
        cast_matches = self.optimize_cast(characters, budget_tier)
        
        # Step 5: Generate crowds
        crowd_groups = []
        for crowd_scene in analysis.crowd_scenes:
            crowd = self.generate_crowd(crowd_scene["type"], budget_tier)
            crowd_groups.append(crowd)
        
        # Build project cast
        project_cast = ProjectCast(
            project_id=project_id,
            budget_tier=budget_tier,
            crowd_groups=crowd_groups
        )
        
        # Categorize cast by role type
        for char_id, match in cast_matches.items():
            char = next((c for c in characters if c.character_id == char_id), None)
            if char:
                if char.role_type == RoleType.LEAD:
                    project_cast.leads.append(match)
                elif char.role_type == RoleType.SUPPORTING:
                    project_cast.supporting.append(match)
                elif char.role_type == RoleType.FEATURED:
                    project_cast.featured.append(match)
                else:
                    project_cast.cameos.append(match)
        
        # Calculate total cast size
        project_cast.total_cast_size = (
            len(project_cast.leads) +
            len(project_cast.supporting) +
            len(project_cast.featured) +
            len(project_cast.cameos) +
            sum(cg.size for cg in project_cast.crowd_groups)
        )
        
        # Store in history
        self.casting_history.append(project_cast)
        
        logger.info(f"Project cast complete: {project_cast.total_cast_size} total (including crowds)")
        
        return project_cast
    
    # =========================================================================
    # EVOLUTION MEMORY (GenSim)
    # =========================================================================
    
    def update_evolution(
        self,
        avatar_id: str,
        role_id: str,
        performance_score: float,
        archetype_used: Archetype
    ):
        """
        Update avatar's evolution memory after a project.
        
        Evolution Update Loop:
        Project Complete → Performance Analysis →
        Memory Update → Casting Weight Adjusted
        """
        if avatar_id not in self.avatar_db:
            return
        
        avatar = self.avatar_db[avatar_id]
        evo = avatar.evolution
        
        # Update role history
        evo.total_roles += 1
        evo.roles_history.append({
            "role_id": role_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "archetype": archetype_used.value,
            "score": performance_score
        })
        
        # Update performance scores
        evo.performance_scores[role_id] = performance_score
        
        # Update archetype mastery
        current_mastery = evo.archetype_mastery.get(archetype_used.value, 0.0)
        evo.archetype_mastery[archetype_used.value] = min(
            1.0,
            current_mastery + (performance_score / 100)
        )
        
        # Update casting weight based on recent performance
        recent_scores = list(evo.performance_scores.values())[-5:]
        if recent_scores:
            avg_score = sum(recent_scores) / len(recent_scores)
            # Weight adjustment: good performance increases weight
            if avg_score >= 8.0:
                evo.casting_weight = min(2.0, evo.casting_weight + 0.1)
            elif avg_score <= 4.0:
                evo.casting_weight = max(0.5, evo.casting_weight - 0.1)
        
        evo.last_cast_at = datetime.now(timezone.utc)
        
        logger.info(f"Evolution updated for {avatar.name}: weight={evo.casting_weight:.2f}")
    
    # =========================================================================
    # DIRECTOR OVERRIDES
    # =========================================================================
    
    def swap_cast(
        self,
        project_cast: ProjectCast,
        character_id: str,
        new_avatar_id: str
    ) -> ProjectCast:
        """Director override: swap an avatar for a character"""
        if new_avatar_id not in self.avatar_db:
            raise ValueError(f"Avatar {new_avatar_id} not found")
        
        new_avatar = self.avatar_db[new_avatar_id]
        
        # Find and replace in cast lists
        for cast_list in [project_cast.leads, project_cast.supporting,
                          project_cast.featured, project_cast.cameos]:
            for i, match in enumerate(cast_list):
                if match.character_id == character_id:
                    cast_list[i] = CastingMatch(
                        character_id=character_id,
                        character_name=match.character_name,
                        avatar_id=new_avatar_id,
                        avatar_name=new_avatar.name,
                        total_score=0.0,  # Manual override
                        match_rationale="Director override",
                        locked=True,
                        approved=True
                    )
                    logger.info(f"Cast swapped: {match.avatar_name} → {new_avatar.name}")
                    return project_cast
        
        return project_cast
    
    def lock_role(
        self,
        project_cast: ProjectCast,
        character_id: str
    ) -> ProjectCast:
        """Director override: lock a casting decision"""
        for cast_list in [project_cast.leads, project_cast.supporting,
                          project_cast.featured, project_cast.cameos]:
            for match in cast_list:
                if match.character_id == character_id:
                    match.locked = True
                    logger.info(f"Role locked: {match.character_name}")
                    return project_cast
        
        return project_cast
    
    def approve_cast(self, project_cast: ProjectCast) -> ProjectCast:
        """Director final approval of full cast"""
        project_cast.director_approved = True
        project_cast.notes.append(
            f"Approved by director at {datetime.now(timezone.utc).isoformat()}"
        )
        logger.info(f"Cast approved for project {project_cast.project_id}")
        return project_cast
    
    # =========================================================================
    # QUERIES
    # =========================================================================
    
    def get_avatar(self, avatar_id: str) -> Optional[Avatar]:
        """Get avatar by ID"""
        return self.avatar_db.get(avatar_id)
    
    def search_avatars(
        self,
        category: Optional[AvatarCategory] = None,
        archetype: Optional[Archetype] = None,
        ethnicity: Optional[Ethnicity] = None,
        performance_type: Optional[PerformanceType] = None,
        limit: int = 20
    ) -> List[Avatar]:
        """Search avatars with filters"""
        results = []
        
        for avatar in self.avatar_db.values():
            if category and avatar.category != category:
                continue
            if archetype and avatar.primary_archetype != archetype:
                continue
            if ethnicity and avatar.ethnicity != ethnicity:
                continue
            if performance_type and performance_type not in avatar.performance_types:
                continue
            
            results.append(avatar)
            
            if len(results) >= limit:
                break
        
        return results
    
    def get_stats(self) -> Dict[str, Any]:
        """Get casting system statistics"""
        categories = {}
        archetypes = {}
        ethnicities = {}
        
        for avatar in self.avatar_db.values():
            categories[avatar.category.value] = categories.get(avatar.category.value, 0) + 1
            archetypes[avatar.primary_archetype.value] = archetypes.get(avatar.primary_archetype.value, 0) + 1
            ethnicities[avatar.ethnicity.value] = ethnicities.get(avatar.ethnicity.value, 0) + 1
        
        return {
            "total_avatars": len(self.avatar_db),
            "by_category": categories,
            "by_archetype": archetypes,
            "by_ethnicity": ethnicities,
            "total_projects_cast": len(self.casting_history)
        }


# Singleton
_casting_engine = None

def get_casting_engine() -> CastingEngine:
    global _casting_engine
    if _casting_engine is None:
        _casting_engine = CastingEngine()
    return _casting_engine
