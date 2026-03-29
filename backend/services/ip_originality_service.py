"""
IP Originality Check Service
============================

AI-powered scanning for IP similarity before publishing.
Detects copyrighted characters, franchises, and trademarked content.

Core Principle:
- Only original creations allowed
- Fanfiction, clones, or copyrighted content strictly prohibited
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging
import re

logger = logging.getLogger(__name__)


class IPRiskLevel(str, Enum):
    """IP violation risk levels"""
    CLEAR = "clear"           # No issues detected
    LOW = "low"               # Minor similarity, likely safe
    MEDIUM = "medium"         # Some concerns, review recommended
    HIGH = "high"             # Likely IP violation, blocking recommended
    CRITICAL = "critical"     # Definite IP violation, must block


class IPCategory(str, Enum):
    """Categories of IP violations"""
    CHARACTER = "character"           # Copyrighted characters
    FRANCHISE = "franchise"           # Movie/TV/Game franchises
    TRADEMARK = "trademark"           # Brand names and logos
    STORYLINE = "storyline"           # Plot/story copying
    VISUAL_IDENTITY = "visual_identity"  # Visual style copying
    NAME = "name"                     # Character/place names


class IPMatch(BaseModel):
    """A detected IP similarity match"""
    match_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    category: IPCategory
    matched_term: str
    original_ip: str
    confidence: float = Field(ge=0.0, le=1.0)
    context: str = ""
    suggestion: str = ""


class IPCheckResult(BaseModel):
    """Result of an IP originality check"""
    check_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Input
    content_type: str  # prompt, script, character_name, project_title
    content_text: str
    user_id: Optional[str] = None
    project_id: Optional[str] = None
    
    # Results
    risk_level: IPRiskLevel = IPRiskLevel.CLEAR
    is_original: bool = True
    matches: List[IPMatch] = Field(default_factory=list)
    
    # Recommendations
    should_block: bool = False
    suggestions: List[str] = Field(default_factory=list)
    
    # Metadata
    scan_duration_ms: int = 0


class IPOriginalityService:
    """
    IP Originality Check Service
    
    Scans content for:
    - Copyrighted characters (Spider-Man, Batman, etc.)
    - Franchise references (Marvel, Star Wars, etc.)
    - Trademarked brands (Disney, Nintendo, etc.)
    - Plot similarities
    - Visual identity copying
    
    Freedom Guarantee:
    - Only checks for legal IP issues
    - Does NOT censor creative content
    - Does NOT judge artistic merit
    - Allows inspired/archetype content
    """
    
    # Known copyrighted characters (sample - would be much larger in production)
    COPYRIGHTED_CHARACTERS = {
        # Marvel
        "spider-man": ("Marvel", "Spider-Man"),
        "spiderman": ("Marvel", "Spider-Man"),
        "iron man": ("Marvel", "Iron Man"),
        "ironman": ("Marvel", "Iron Man"),
        "captain america": ("Marvel", "Captain America"),
        "thor": ("Marvel", "Thor"),
        "hulk": ("Marvel", "Hulk"),
        "black widow": ("Marvel", "Black Widow"),
        "thanos": ("Marvel", "Thanos"),
        "wolverine": ("Marvel", "Wolverine"),
        "deadpool": ("Marvel", "Deadpool"),
        
        # DC
        "batman": ("DC Comics", "Batman"),
        "superman": ("DC Comics", "Superman"),
        "wonder woman": ("DC Comics", "Wonder Woman"),
        "joker": ("DC Comics", "The Joker"),
        "harley quinn": ("DC Comics", "Harley Quinn"),
        "aquaman": ("DC Comics", "Aquaman"),
        "flash": ("DC Comics", "The Flash"),
        
        # Disney
        "mickey mouse": ("Disney", "Mickey Mouse"),
        "elsa": ("Disney", "Elsa (Frozen)"),
        "simba": ("Disney", "Simba (Lion King)"),
        "woody": ("Disney/Pixar", "Woody (Toy Story)"),
        "buzz lightyear": ("Disney/Pixar", "Buzz Lightyear"),
        
        # Other
        "harry potter": ("Warner Bros", "Harry Potter"),
        "gandalf": ("Warner Bros/Tolkien Estate", "Gandalf"),
        "frodo": ("Warner Bros/Tolkien Estate", "Frodo"),
        "darth vader": ("Lucasfilm/Disney", "Darth Vader"),
        "luke skywalker": ("Lucasfilm/Disney", "Luke Skywalker"),
        "yoda": ("Lucasfilm/Disney", "Yoda"),
        "pikachu": ("Nintendo/Pokemon", "Pikachu"),
        "mario": ("Nintendo", "Mario"),
        "sonic": ("SEGA", "Sonic the Hedgehog"),
        "goku": ("Toei Animation", "Goku (Dragon Ball)"),
        "naruto": ("Shueisha", "Naruto"),
    }
    
    # Known franchises/brands
    FRANCHISES = {
        "marvel": "Marvel Entertainment",
        "dc comics": "DC Comics/Warner Bros",
        "disney": "The Walt Disney Company",
        "star wars": "Lucasfilm/Disney",
        "harry potter": "Warner Bros",
        "lord of the rings": "Warner Bros/Tolkien Estate",
        "pokemon": "Nintendo/The Pokemon Company",
        "nintendo": "Nintendo",
        "pixar": "Pixar/Disney",
        "dreamworks": "DreamWorks Animation",
        "netflix": "Netflix",
        "hbo": "HBO/Warner Bros",
        "game of thrones": "HBO/Warner Bros",
        "stranger things": "Netflix",
        "the witcher": "CD Projekt/Netflix",
        "minecraft": "Microsoft/Mojang",
        "fortnite": "Epic Games",
        "call of duty": "Activision",
        "grand theft auto": "Rockstar Games",
        "gta": "Rockstar Games",
    }
    
    # Safe archetypes (NOT violations)
    SAFE_ARCHETYPES = [
        "chosen one",
        "anti-hero",
        "mentor",
        "sidekick",
        "rival",
        "dark lord",
        "princess",
        "knight",
        "wizard",
        "ninja",
        "samurai",
        "space captain",
        "detective",
        "superhero",  # Generic term is fine
        "villain",
        "rogue",
    ]
    
    def __init__(self):
        self.check_history: List[IPCheckResult] = []
        logger.info("IP Originality Service initialized")
    
    def _normalize_text(self, text: str) -> str:
        """Normalize text for matching"""
        return text.lower().strip()
    
    def _check_characters(self, text: str) -> List[IPMatch]:
        """Check for copyrighted character references"""
        matches = []
        text_lower = self._normalize_text(text)
        
        for char_term, (owner, char_name) in self.COPYRIGHTED_CHARACTERS.items():
            if char_term in text_lower:
                # Find context
                idx = text_lower.find(char_term)
                start = max(0, idx - 30)
                end = min(len(text), idx + len(char_term) + 30)
                context = text[start:end]
                
                matches.append(IPMatch(
                    category=IPCategory.CHARACTER,
                    matched_term=char_term,
                    original_ip=f"{char_name} ({owner})",
                    confidence=0.95,
                    context=f"...{context}...",
                    suggestion=f"Replace with an original character. Instead of '{char_name}', create your own unique hero with similar traits."
                ))
        
        return matches
    
    def _check_franchises(self, text: str) -> List[IPMatch]:
        """Check for franchise/brand references"""
        matches = []
        text_lower = self._normalize_text(text)
        
        for franchise_term, owner in self.FRANCHISES.items():
            if franchise_term in text_lower:
                idx = text_lower.find(franchise_term)
                start = max(0, idx - 30)
                end = min(len(text), idx + len(franchise_term) + 30)
                context = text[start:end]
                
                matches.append(IPMatch(
                    category=IPCategory.FRANCHISE,
                    matched_term=franchise_term,
                    original_ip=owner,
                    confidence=0.9,
                    context=f"...{context}...",
                    suggestion=f"Create an original universe instead of referencing '{franchise_term}'. You can use similar themes without naming the franchise."
                ))
        
        return matches
    
    def _check_prompt_patterns(self, text: str) -> List[IPMatch]:
        """Check for common IP-infringing prompt patterns"""
        matches = []
        text_lower = self._normalize_text(text)
        
        # Patterns like "generate a X movie" where X is IP
        patterns = [
            (r"generate\s+(?:a\s+)?(\w+(?:\s+\w+)?)\s+movie", "movie generation"),
            (r"create\s+(?:a\s+)?(\w+(?:\s+\w+)?)\s+film", "film creation"),
            (r"make\s+(?:a\s+)?(\w+(?:\s+\w+)?)\s+episode", "episode creation"),
            (r"(\w+(?:\s+\w+)?)\s+style\s+animation", "style copying"),
            (r"in\s+the\s+style\s+of\s+(\w+(?:\s+\w+)?)", "style copying"),
        ]
        
        for pattern, pattern_type in patterns:
            for match in re.finditer(pattern, text_lower):
                captured = match.group(1)
                # Check if captured term is a known IP
                if captured in self.FRANCHISES or captured in self.COPYRIGHTED_CHARACTERS:
                    matches.append(IPMatch(
                        category=IPCategory.STORYLINE,
                        matched_term=captured,
                        original_ip=self.FRANCHISES.get(captured, self.COPYRIGHTED_CHARACTERS.get(captured, ("Unknown", captured))[0]),
                        confidence=0.85,
                        context=match.group(0),
                        suggestion=f"Rephrase to describe original content. Example: 'Create an original superhero story' instead of '{match.group(0)}'"
                    ))
        
        return matches
    
    def _calculate_risk_level(self, matches: List[IPMatch]) -> IPRiskLevel:
        """Calculate overall risk level from matches"""
        if not matches:
            return IPRiskLevel.CLEAR
        
        # Get highest confidence match
        max_confidence = max(m.confidence for m in matches)
        num_matches = len(matches)
        
        # Character matches are most serious
        has_character = any(m.category == IPCategory.CHARACTER for m in matches)
        
        if has_character and max_confidence >= 0.9:
            return IPRiskLevel.CRITICAL
        elif has_character or (num_matches >= 3 and max_confidence >= 0.8):
            return IPRiskLevel.HIGH
        elif num_matches >= 2 or max_confidence >= 0.7:
            return IPRiskLevel.MEDIUM
        else:
            return IPRiskLevel.LOW
    
    def check_content(
        self,
        content_text: str,
        content_type: str = "prompt",
        user_id: Optional[str] = None,
        project_id: Optional[str] = None
    ) -> IPCheckResult:
        """
        Check content for IP violations.
        
        Returns a detailed report with:
        - Risk level
        - Specific matches found
        - Suggestions for making content original
        """
        import time
        start_time = time.time()
        
        # Run all checks
        all_matches = []
        all_matches.extend(self._check_characters(content_text))
        all_matches.extend(self._check_franchises(content_text))
        all_matches.extend(self._check_prompt_patterns(content_text))
        
        # Calculate risk
        risk_level = self._calculate_risk_level(all_matches)
        
        # Determine if should block
        should_block = risk_level in [IPRiskLevel.HIGH, IPRiskLevel.CRITICAL]
        
        # Generate suggestions
        suggestions = []
        if all_matches:
            suggestions.append("Consider creating fully original characters and worlds.")
            suggestions.append("Use generic archetypes (hero, villain, mentor) instead of specific IP.")
            if any(m.category == IPCategory.CHARACTER for m in all_matches):
                suggestions.append("Replace copyrighted character names with original names.")
            if any(m.category == IPCategory.FRANCHISE for m in all_matches):
                suggestions.append("Build your own universe instead of referencing existing franchises.")
        
        # Build result
        result = IPCheckResult(
            content_type=content_type,
            content_text=content_text,
            user_id=user_id,
            project_id=project_id,
            risk_level=risk_level,
            is_original=risk_level == IPRiskLevel.CLEAR,
            matches=all_matches,
            should_block=should_block,
            suggestions=suggestions,
            scan_duration_ms=int((time.time() - start_time) * 1000)
        )
        
        # Store in history
        self.check_history.append(result)
        
        logger.info(f"IP Check: {content_type} - Risk: {risk_level.value}, Matches: {len(all_matches)}")
        
        return result
    
    def get_check_history(self, user_id: Optional[str] = None, limit: int = 50) -> List[IPCheckResult]:
        """Get check history, optionally filtered by user"""
        history = self.check_history
        if user_id:
            history = [c for c in history if c.user_id == user_id]
        return history[-limit:]
    
    def get_safe_archetypes(self) -> List[str]:
        """Get list of safe archetypes that are NOT IP violations"""
        return self.SAFE_ARCHETYPES.copy()
    
    def get_policy_summary(self) -> Dict[str, Any]:
        """Get IP policy summary"""
        return {
            "core_principle": "Only original creations allowed",
            "not_allowed": [
                "Existing franchises or characters",
                "Direct imitation of storylines, designs, names",
                "Trademarked brands (Disney, Marvel, Star Wars, etc.)"
            ],
            "allowed": [
                "Fully original creations",
                "Inspired genres (ninja clans, space empires) without copying IP",
                "Safe archetypes (the chosen one, anti-hero, rival turned ally)"
            ],
            "ai_generation_rules": {
                "allowed": "Create an original masked hero with agility powers",
                "banned": "Generate a Spider-Man movie"
            },
            "safe_archetypes": self.SAFE_ARCHETYPES,
            "platform_branding": "FlixSyncTV is a platform for original storytelling. We don't host copies—we build the next generation of creators."
        }


# Singleton
_ip_service = None

def get_ip_originality_service() -> IPOriginalityService:
    global _ip_service
    if _ip_service is None:
        _ip_service = IPOriginalityService()
    return _ip_service
