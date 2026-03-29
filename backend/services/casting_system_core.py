"""
FlixSyncTV — Perfect Casting System Architecture
=================================================

AI-powered casting system with 220 avatars, archetypes, auto-casting,
evolution memory, and crowd management.

Pipeline:
INPUT → Script Analyzer → Character Builder → Archetype Tag Engine →
Avatar Matching → Casting Optimizer → Casting Director AI → Final Cast

Integrates with: MiniMax M2.1 + OpenClaw + Nemoclaw
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional, Literal
from enum import Enum
from datetime import datetime, timezone
import uuid
import logging
import random

logger = logging.getLogger(__name__)


# =============================================================================
# ENUMS & TYPES
# =============================================================================

class AvatarCategory(str, Enum):
    """Avatar categories"""
    ACTOR = "actor"              # 1-50
    ACTRESS = "actress"          # 51-100
    TEEN_ACTOR = "teen_actor"    # 101-125
    TEEN_ACTRESS = "teen_actress" # 126-150
    CHILD_ACTOR = "child_actor"   # 151-170
    CHILD_ACTRESS = "child_actress" # 171-190
    YOUNG_CHILD_ACTOR = "young_child_actor" # 191-205
    YOUNG_CHILD_ACTRESS = "young_child_actress" # 206-220


class Archetype(str, Enum):
    """Character archetypes"""
    HERO = "hero"
    ANTI_HERO = "anti_hero"
    VILLAIN = "villain"
    MENTOR = "mentor"
    SIDEKICK = "sidekick"
    LOVE_INTEREST = "love_interest"
    COMIC_RELIEF = "comic_relief"
    LEADER = "leader"
    REBEL = "rebel"
    INTELLECTUAL = "intellectual"
    WARRIOR = "warrior"
    CAREGIVER = "caregiver"
    TRICKSTER = "trickster"
    INNOCENT = "innocent"
    EXPLORER = "explorer"
    EVERYMAN = "everyman"
    RULER = "ruler"
    SAGE = "sage"
    ARTIST = "artist"
    OUTLAW = "outlaw"


class PerformanceType(str, Enum):
    """Performance specializations"""
    DRAMATIC = "dramatic"
    COMEDIC = "comedic"
    ACTION = "action"
    ROMANTIC = "romantic"
    THRILLER = "thriller"
    HORROR = "horror"
    PERIOD = "period"
    FANTASY = "fantasy"
    SCI_FI = "sci_fi"
    ENSEMBLE = "ensemble"


class BudgetTier(str, Enum):
    """Production budget tiers"""
    LOWER = "lower"      # $5M - $30M
    MID = "mid"          # $30M - $100M
    HIGH = "high"        # $100M - $250M
    ULTRA = "ultra"      # $250M - $650M


class RoleType(str, Enum):
    """Role types in production"""
    LEAD = "lead"
    SUPPORTING = "supporting"
    FEATURED = "featured"
    CAMEO = "cameo"
    CROWD = "crowd"


class Ethnicity(str, Enum):
    """Ethnicity categories"""
    WHITE = "white"
    BLACK = "black"
    LATINO = "latino"
    EAST_ASIAN = "east_asian"
    SOUTH_ASIAN = "south_asian"
    MIDDLE_EASTERN = "middle_eastern"
    MIXED = "mixed"
    POLYNESIAN = "polynesian"


# =============================================================================
# AVATAR MODELS
# =============================================================================

class EvolutionMemory(BaseModel):
    """GenSim evolution memory for an avatar"""
    total_roles: int = 0
    roles_history: List[Dict[str, Any]] = Field(default_factory=list)
    performance_scores: Dict[str, float] = Field(default_factory=dict)
    archetype_mastery: Dict[str, float] = Field(default_factory=dict)
    chemistry_relationships: Dict[str, float] = Field(default_factory=dict)
    casting_weight: float = 1.0
    last_cast_at: Optional[datetime] = None
    total_screen_time_hours: float = 0.0


class Avatar(BaseModel):
    """AI Avatar profile"""
    id: str
    name: str
    category: AvatarCategory
    
    # Physical
    ethnicity: Ethnicity
    height: str
    
    # Personality & Background
    backstory: str
    traits: List[str] = Field(default_factory=list)
    
    # Performance
    primary_archetype: Archetype
    secondary_archetypes: List[Archetype] = Field(default_factory=list)
    performance_types: List[PerformanceType] = Field(default_factory=list)
    
    # Compatibility
    budget_fit: List[BudgetTier] = Field(default_factory=list)
    
    # Evolution (GenSim)
    evolution: EvolutionMemory = Field(default_factory=EvolutionMemory)
    
    # Metadata
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


# =============================================================================
# CASTING MODELS
# =============================================================================

class CharacterRequirement(BaseModel):
    """Character requirement from script analysis"""
    character_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    name: str
    role_type: RoleType
    
    # Requirements
    archetype: Archetype
    traits: List[str] = Field(default_factory=list)
    age_range: str = "adult"  # adult, teen, child, young_child
    gender: str = "any"
    ethnicity_preference: Optional[Ethnicity] = None
    
    # Physical
    height_preference: Optional[str] = None
    physical_needs: List[str] = Field(default_factory=list)
    
    # Screen presence
    screen_time: str = "medium"  # low, medium, high
    importance: int = 5  # 1-10
    
    # Scene requirements
    action_required: bool = False
    comedy_required: bool = False
    romance_required: bool = False


class CastingMatch(BaseModel):
    """A casting match between character and avatar"""
    character_id: str
    character_name: str
    avatar_id: str
    avatar_name: str
    
    # Match scores
    archetype_score: float = 0.0
    personality_score: float = 0.0
    visual_score: float = 0.0
    evolution_score: float = 0.0
    total_score: float = 0.0
    
    # Rationale
    match_rationale: str = ""
    
    # Status
    locked: bool = False
    approved: bool = False


class CrowdGroup(BaseModel):
    """Crowd group definition"""
    group_id: str
    name: str
    description: str
    size: int
    avatar_template: Optional[str] = None  # Base avatar for variations


class ProjectCast(BaseModel):
    """Complete cast for a project"""
    cast_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    project_id: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    
    # Budget
    budget_tier: BudgetTier = BudgetTier.MID
    
    # Cast lists
    leads: List[CastingMatch] = Field(default_factory=list)
    supporting: List[CastingMatch] = Field(default_factory=list)
    featured: List[CastingMatch] = Field(default_factory=list)
    cameos: List[CastingMatch] = Field(default_factory=list)
    
    # Crowds
    crowd_groups: List[CrowdGroup] = Field(default_factory=list)
    
    # Metadata
    total_cast_size: int = 0
    director_approved: bool = False
    notes: List[str] = Field(default_factory=list)


class ScriptAnalysis(BaseModel):
    """Result of script analysis"""
    analysis_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    
    # Extracted info
    characters: List[CharacterRequirement] = Field(default_factory=list)
    genre: str = "drama"
    tone: str = "serious"
    setting: str = "contemporary"
    
    # Scale
    scene_count: int = 0
    estimated_runtime_minutes: int = 90
    
    # Budget recommendation
    recommended_budget_tier: BudgetTier = BudgetTier.MID
    
    # Crowd needs
    crowd_scenes: List[Dict[str, Any]] = Field(default_factory=list)


# =============================================================================
# CROWD SYSTEM
# =============================================================================

CROWD_TEMPLATES = {
    "CROWD001": CrowdGroup(
        group_id="CROWD001",
        name="Civilians",
        description="General urban civilians, pedestrians, bystanders",
        size=100
    ),
    "CROWD002": CrowdGroup(
        group_id="CROWD002",
        name="Army",
        description="Military personnel, soldiers, troops",
        size=200
    ),
    "CROWD003": CrowdGroup(
        group_id="CROWD003",
        name="Riot",
        description="Protesters, rioters, angry mob",
        size=150
    ),
    "CROWD004": CrowdGroup(
        group_id="CROWD004",
        name="Fantasy Kingdom",
        description="Medieval villagers, castle inhabitants, fantasy NPCs",
        size=100
    ),
    "CROWD005": CrowdGroup(
        group_id="CROWD005",
        name="Sci-Fi Colony",
        description="Space station crew, colony inhabitants, futuristic citizens",
        size=100
    ),
    "CROWD006": CrowdGroup(
        group_id="CROWD006",
        name="Audience/Event",
        description="Concert goers, sports fans, event attendees",
        size=500
    ),
}

CROWD_SCALING = {
    BudgetTier.LOWER: (50, 200),
    BudgetTier.MID: (200, 1000),
    BudgetTier.HIGH: (1000, 10000),
    BudgetTier.ULTRA: (10000, 100000),
}


# =============================================================================
# AVATAR DATABASE (220 AVATARS)
# =============================================================================

def _create_avatar_database() -> Dict[str, Avatar]:
    """Create the complete 220 avatar database"""
    avatars = {}
    
    # =========================================================================
    # ACTORS (1-50)
    # =========================================================================
    
    actors_data = [
        ("ACTOR001", "Caleb Hart", Ethnicity.WHITE, "5'11\"", 
         "A former collegiate swimmer with a calm, methodical personality. Loves classical literature and has a dry sense of humor.",
         ["calm", "methodical", "intellectual"], Archetype.INTELLECTUAL, [Archetype.HERO, Archetype.SAGE],
         [PerformanceType.DRAMATIC, PerformanceType.THRILLER]),
        
        ("ACTOR002", "Victor Leone", Ethnicity.WHITE, "6'0\"",
         "A charismatic thrill-seeker with a passion for motorcycles and extreme sports. Outgoing and daring.",
         ["charismatic", "daring", "outgoing"], Archetype.REBEL, [Archetype.HERO, Archetype.EXPLORER],
         [PerformanceType.ACTION, PerformanceType.THRILLER]),
        
        ("ACTOR003", "Evan Cross", Ethnicity.WHITE, "5'7\"",
         "Quiet and introspective, he spends his time painting and composing music. Brings emotional depth.",
         ["introspective", "artistic", "sensitive"], Archetype.ARTIST, [Archetype.INNOCENT, Archetype.SAGE],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTOR004", "Marcus Cole", Ethnicity.BLACK, "6'1\"",
         "Raised in a fast-paced urban environment, Marcus is street-smart and confident with natural improvisation skills.",
         ["street-smart", "confident", "improvisational"], Archetype.EVERYMAN, [Archetype.TRICKSTER, Archetype.HERO],
         [PerformanceType.COMEDIC, PerformanceType.ACTION]),
        
        ("ACTOR005", "Julian Vex", Ethnicity.WHITE, "5'10\"",
         "A smooth-talker with a mysterious aura. Obsessed with puzzles and strategy.",
         ["mysterious", "strategic", "cunning"], Archetype.TRICKSTER, [Archetype.VILLAIN, Archetype.INTELLECTUAL],
         [PerformanceType.THRILLER, PerformanceType.DRAMATIC]),
        
        ("ACTOR006", "Anthony Russo", Ethnicity.WHITE, "5'9\"",
         "Family-oriented and reliable, with a love for cooking and community theater.",
         ["reliable", "warm", "sincere"], Archetype.CAREGIVER, [Archetype.EVERYMAN, Archetype.MENTOR],
         [PerformanceType.DRAMATIC, PerformanceType.COMEDIC]),
        
        ("ACTOR007", "Dominic Falco", Ethnicity.WHITE, "5'7\"",
         "Inspired by classic cinema, enjoys fencing and historical reenactments.",
         ["classical", "refined", "theatrical"], Archetype.SAGE, [Archetype.MENTOR, Archetype.RULER],
         [PerformanceType.PERIOD, PerformanceType.DRAMATIC]),
        
        ("ACTOR008", "Elliot Grant", Ethnicity.WHITE, "6'2\"",
         "Analytical and curious with a background in science.",
         ["analytical", "curious", "logical"], Archetype.INTELLECTUAL, [Archetype.SAGE, Archetype.EXPLORER],
         [PerformanceType.SCI_FI, PerformanceType.THRILLER]),
        
        ("ACTOR009", "Noah Blackwell", Ethnicity.WHITE, "6'0\"",
         "Adventurous and athletic, with skills in climbing and martial arts.",
         ["adventurous", "athletic", "brave"], Archetype.HERO, [Archetype.WARRIOR, Archetype.EXPLORER],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR010", "Landon Pierce", Ethnicity.WHITE, "6'3\"",
         "Laid-back and humorous, thrives as comic relief with strong improvisation.",
         ["humorous", "relaxed", "improvisational"], Archetype.COMIC_RELIEF, [Archetype.SIDEKICK, Archetype.EVERYMAN],
         [PerformanceType.COMEDIC, PerformanceType.ROMANTIC]),
        
        ("ACTOR011", "Asher Vale", Ethnicity.WHITE, "6'1\"",
         "A natural leader with a thoughtful and empathetic nature. Passionate about outdoor survival.",
         ["leader", "empathetic", "rugged"], Archetype.LEADER, [Archetype.HERO, Archetype.MENTOR],
         [PerformanceType.ACTION, PerformanceType.DRAMATIC]),
        
        ("ACTOR012", "Darius King", Ethnicity.BLACK, "6'2\"",
         "Confident and magnetic with a commanding presence. Known for powerful monologues.",
         ["commanding", "magnetic", "powerful"], Archetype.RULER, [Archetype.LEADER, Archetype.VILLAIN],
         [PerformanceType.DRAMATIC, PerformanceType.THRILLER]),
        
        ("ACTOR013", "Malik Stone", Ethnicity.BLACK, "6'2\"",
         "Calm under pressure with a tactical mind. Enjoys strategy and thrives in morally complex roles.",
         ["tactical", "calm", "complex"], Archetype.WARRIOR, [Archetype.ANTI_HERO, Archetype.INTELLECTUAL],
         [PerformanceType.ACTION, PerformanceType.THRILLER]),
        
        ("ACTOR014", "Theo Brighton", Ethnicity.WHITE, "5'8\"",
         "Introverted and sensitive, with a deep love for poetry and music.",
         ["sensitive", "poetic", "introspective"], Archetype.ARTIST, [Archetype.INNOCENT, Archetype.LOVE_INTEREST],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTOR015", "Rowan Steele", Ethnicity.WHITE, "6'3\"",
         "Energetic and extroverted, with a background in dance and parkour.",
         ["energetic", "athletic", "dynamic"], Archetype.HERO, [Archetype.REBEL, Archetype.WARRIOR],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR016", "Grant Holloway", Ethnicity.WHITE, "6'0\"",
         "Stoic and dependable, with a passion for woodworking and craftsmanship.",
         ["stoic", "dependable", "authoritative"], Archetype.MENTOR, [Archetype.RULER, Archetype.SAGE],
         [PerformanceType.DRAMATIC, PerformanceType.PERIOD]),
        
        ("ACTOR017", "Owen Reed", Ethnicity.WHITE, "6'0\"",
         "Warm and approachable, actively involved in community work.",
         ["warm", "approachable", "kind"], Archetype.CAREGIVER, [Archetype.EVERYMAN, Archetype.SIDEKICK],
         [PerformanceType.DRAMATIC, PerformanceType.COMEDIC]),
        
        ("ACTOR018", "Miles Carter", Ethnicity.WHITE, "6'2\"",
         "Sharp-witted with a sarcastic edge. Loves chess and riddles.",
         ["witty", "sarcastic", "clever"], Archetype.TRICKSTER, [Archetype.INTELLECTUAL, Archetype.ANTI_HERO],
         [PerformanceType.COMEDIC, PerformanceType.THRILLER]),
        
        ("ACTOR019", "Atlas Kade", Ethnicity.POLYNESIAN, "6'4\"",
         "A world traveler fluent in multiple languages, bringing authenticity to global roles.",
         ["worldly", "multilingual", "adventurous"], Archetype.EXPLORER, [Archetype.HERO, Archetype.WARRIOR],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR020", "Jordan Knox", Ethnicity.BLACK, "6'0\"",
         "Charismatic and competitive, with a love for sports and leadership.",
         ["charismatic", "competitive", "leader"], Archetype.LEADER, [Archetype.HERO, Archetype.REBEL],
         [PerformanceType.ACTION, PerformanceType.DRAMATIC]),
        
        # Continue with remaining actors 21-50...
        ("ACTOR021", "Sebastian Cole", Ethnicity.WHITE, "5'11\"",
         "Elegant and refined, with classical theater training and a love for Shakespearean works.",
         ["elegant", "theatrical", "refined"], Archetype.SAGE, [Archetype.RULER, Archetype.MENTOR],
         [PerformanceType.PERIOD, PerformanceType.DRAMATIC]),
        
        ("ACTOR022", "Xavier Thorne", Ethnicity.BLACK, "6'1\"",
         "Mysterious and brooding, with a background in method acting.",
         ["mysterious", "intense", "brooding"], Archetype.ANTI_HERO, [Archetype.VILLAIN, Archetype.REBEL],
         [PerformanceType.THRILLER, PerformanceType.HORROR]),
        
        ("ACTOR023", "Finn O'Brien", Ethnicity.WHITE, "5'10\"",
         "Charming Irish descent with natural wit and storytelling ability.",
         ["charming", "witty", "storyteller"], Archetype.TRICKSTER, [Archetype.COMIC_RELIEF, Archetype.EVERYMAN],
         [PerformanceType.COMEDIC, PerformanceType.ROMANTIC]),
        
        ("ACTOR024", "Kai Nakamura", Ethnicity.EAST_ASIAN, "5'9\"",
         "Disciplined martial artist with a zen-like calm and precise movements.",
         ["disciplined", "calm", "precise"], Archetype.WARRIOR, [Archetype.SAGE, Archetype.MENTOR],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR025", "Remy Laurent", Ethnicity.WHITE, "6'0\"",
         "French descent with romantic sensibilities and artistic flair.",
         ["romantic", "artistic", "passionate"], Archetype.LOVE_INTEREST, [Archetype.ARTIST, Archetype.REBEL],
         [PerformanceType.ROMANTIC, PerformanceType.DRAMATIC]),
        
        ("ACTOR026", "Isaiah Brooks", Ethnicity.BLACK, "6'3\"",
         "Powerful presence with natural athleticism and commanding voice.",
         ["powerful", "athletic", "commanding"], Archetype.HERO, [Archetype.WARRIOR, Archetype.LEADER],
         [PerformanceType.ACTION, PerformanceType.SCI_FI]),
        
        ("ACTOR027", "Derek Stone", Ethnicity.WHITE, "6'1\"",
         "Former military background brings authenticity to tactical roles.",
         ["tactical", "disciplined", "tough"], Archetype.WARRIOR, [Archetype.ANTI_HERO, Archetype.LEADER],
         [PerformanceType.ACTION, PerformanceType.THRILLER]),
        
        ("ACTOR028", "Marco Santini", Ethnicity.WHITE, "5'10\"",
         "Italian charm with family values and natural warmth.",
         ["charming", "warm", "family-oriented"], Archetype.EVERYMAN, [Archetype.CAREGIVER, Archetype.LOVE_INTEREST],
         [PerformanceType.DRAMATIC, PerformanceType.COMEDIC]),
        
        ("ACTOR029", "Jasper Flynn", Ethnicity.WHITE, "5'8\"",
         "Quick-witted inventor type with eccentric personality.",
         ["inventive", "eccentric", "clever"], Archetype.INTELLECTUAL, [Archetype.TRICKSTER, Archetype.SIDEKICK],
         [PerformanceType.SCI_FI, PerformanceType.COMEDIC]),
        
        ("ACTOR030", "Dante Morales", Ethnicity.LATINO, "6'0\"",
         "Passionate and fiery with dance background and romantic intensity.",
         ["passionate", "intense", "romantic"], Archetype.LOVE_INTEREST, [Archetype.REBEL, Archetype.HERO],
         [PerformanceType.ROMANTIC, PerformanceType.ACTION]),
        
        ("ACTOR031", "Blake Harrison", Ethnicity.WHITE, "6'2\"",
         "All-American looks with sports background and team player mentality.",
         ["athletic", "team-player", "reliable"], Archetype.HERO, [Archetype.EVERYMAN, Archetype.LEADER],
         [PerformanceType.ACTION, PerformanceType.DRAMATIC]),
        
        ("ACTOR032", "Zane Cooper", Ethnicity.WHITE, "5'11\"",
         "Edgy rebel type with motorcycle culture and anti-establishment views.",
         ["edgy", "rebellious", "independent"], Archetype.REBEL, [Archetype.OUTLAW, Archetype.ANTI_HERO],
         [PerformanceType.ACTION, PerformanceType.THRILLER]),
        
        ("ACTOR033", "Andre Williams", Ethnicity.BLACK, "6'0\"",
         "Smooth operator with business acumen and sophisticated presence.",
         ["sophisticated", "smooth", "intelligent"], Archetype.RULER, [Archetype.TRICKSTER, Archetype.VILLAIN],
         [PerformanceType.THRILLER, PerformanceType.DRAMATIC]),
        
        ("ACTOR034", "Vincent Crow", Ethnicity.WHITE, "6'1\"",
         "Gothic aesthetic with dark charisma and theatrical presence.",
         ["gothic", "mysterious", "theatrical"], Archetype.VILLAIN, [Archetype.TRICKSTER, Archetype.ANTI_HERO],
         [PerformanceType.HORROR, PerformanceType.FANTASY]),
        
        ("ACTOR035", "Nathan Wells", Ethnicity.WHITE, "5'9\"",
         "Boy-next-door charm with genuine sincerity and relatability.",
         ["sincere", "relatable", "genuine"], Archetype.EVERYMAN, [Archetype.INNOCENT, Archetype.LOVE_INTEREST],
         [PerformanceType.ROMANTIC, PerformanceType.COMEDIC]),
        
        ("ACTOR036", "Troy Jackson", Ethnicity.BLACK, "6'2\"",
         "Natural comedian with impeccable timing and physical comedy skills.",
         ["comedic", "energetic", "physical"], Archetype.COMIC_RELIEF, [Archetype.SIDEKICK, Archetype.TRICKSTER],
         [PerformanceType.COMEDIC, PerformanceType.ACTION]),
        
        ("ACTOR037", "Cameron Price", Ethnicity.WHITE, "5'10\"",
         "Tech-savvy personality with modern sensibilities and quick thinking.",
         ["tech-savvy", "modern", "quick-thinking"], Archetype.INTELLECTUAL, [Archetype.SIDEKICK, Archetype.EXPLORER],
         [PerformanceType.SCI_FI, PerformanceType.THRILLER]),
        
        ("ACTOR038", "Maxwell Grey", Ethnicity.WHITE, "6'3\"",
         "Old money aristocratic bearing with cultured refinement.",
         ["aristocratic", "cultured", "refined"], Archetype.RULER, [Archetype.VILLAIN, Archetype.SAGE],
         [PerformanceType.PERIOD, PerformanceType.THRILLER]),
        
        ("ACTOR039", "Leo Chen", Ethnicity.EAST_ASIAN, "5'8\"",
         "Tech entrepreneur personality with ambitious drive and innovation.",
         ["ambitious", "innovative", "driven"], Archetype.LEADER, [Archetype.INTELLECTUAL, Archetype.REBEL],
         [PerformanceType.SCI_FI, PerformanceType.DRAMATIC]),
        
        ("ACTOR040", "Rafael Santos", Ethnicity.LATINO, "6'1\"",
         "Suave and sophisticated with Latin charm and romantic flair.",
         ["suave", "sophisticated", "romantic"], Archetype.LOVE_INTEREST, [Archetype.TRICKSTER, Archetype.HERO],
         [PerformanceType.ROMANTIC, PerformanceType.THRILLER]),
        
        ("ACTOR041", "Connor Walsh", Ethnicity.WHITE, "6'0\"",
         "Irish-American with fighting spirit and loyal heart.",
         ["loyal", "fighting-spirit", "passionate"], Archetype.WARRIOR, [Archetype.HERO, Archetype.EVERYMAN],
         [PerformanceType.ACTION, PerformanceType.DRAMATIC]),
        
        ("ACTOR042", "Tyrell James", Ethnicity.BLACK, "6'1\"",
         "Street poet with lyrical gift and deep emotional intelligence.",
         ["poetic", "emotional", "intelligent"], Archetype.ARTIST, [Archetype.SAGE, Archetype.REBEL],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTOR043", "Oliver Hale", Ethnicity.WHITE, "5'11\"",
         "British sophistication with dry wit and understated charm.",
         ["sophisticated", "witty", "understated"], Archetype.INTELLECTUAL, [Archetype.SAGE, Archetype.TRICKSTER],
         [PerformanceType.COMEDIC, PerformanceType.PERIOD]),
        
        ("ACTOR044", "Phoenix Wright", Ethnicity.MIXED, "6'0\"",
         "Rising star energy with versatile range and natural charisma.",
         ["versatile", "charismatic", "dynamic"], Archetype.HERO, [Archetype.REBEL, Archetype.EXPLORER],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR045", "Adrian Frost", Ethnicity.WHITE, "6'2\"",
         "Cold precision with calculating intelligence and intimidating presence.",
         ["calculating", "cold", "intimidating"], Archetype.VILLAIN, [Archetype.RULER, Archetype.INTELLECTUAL],
         [PerformanceType.THRILLER, PerformanceType.SCI_FI]),
        
        ("ACTOR046", "Samuel Drake", Ethnicity.WHITE, "5'10\"",
         "Adventurer spirit with treasure-hunter charm and roguish appeal.",
         ["adventurous", "roguish", "charming"], Archetype.EXPLORER, [Archetype.TRICKSTER, Archetype.HERO],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTOR047", "Marcus Wright", Ethnicity.BLACK, "6'3\"",
         "Gentle giant with protective instincts and warm heart.",
         ["protective", "gentle", "warm"], Archetype.CAREGIVER, [Archetype.HERO, Archetype.MENTOR],
         [PerformanceType.DRAMATIC, PerformanceType.ACTION]),
        
        ("ACTOR048", "Jace Sterling", Ethnicity.WHITE, "6'1\"",
         "Pretty boy looks with surprising depth and emotional range.",
         ["handsome", "emotional", "complex"], Archetype.LOVE_INTEREST, [Archetype.ANTI_HERO, Archetype.INNOCENT],
         [PerformanceType.ROMANTIC, PerformanceType.DRAMATIC]),
        
        ("ACTOR049", "Amir Hassan", Ethnicity.MIDDLE_EASTERN, "5'11\"",
         "Worldly wisdom with cultural depth and philosophical nature.",
         ["wise", "cultured", "philosophical"], Archetype.SAGE, [Archetype.MENTOR, Archetype.INTELLECTUAL],
         [PerformanceType.DRAMATIC, PerformanceType.PERIOD]),
        
        ("ACTOR050", "Chase Morgan", Ethnicity.WHITE, "6'0\"",
         "California cool with laid-back charm and natural athleticism.",
         ["laid-back", "athletic", "charming"], Archetype.EVERYMAN, [Archetype.HERO, Archetype.LOVE_INTEREST],
         [PerformanceType.COMEDIC, PerformanceType.ACTION]),
    ]
    
    for data in actors_data:
        avatar = Avatar(
            id=data[0],
            name=data[1],
            category=AvatarCategory.ACTOR,
            ethnicity=data[2],
            height=data[3],
            backstory=data[4],
            traits=data[5],
            primary_archetype=data[6],
            secondary_archetypes=data[7],
            performance_types=data[8],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        avatars[avatar.id] = avatar
    
    # =========================================================================
    # ACTRESSES (51-100) - Abbreviated for file size, full data in separate call
    # =========================================================================
    
    actresses_data = [
        ("ACTRESS051", "Margaret Hale", Ethnicity.WHITE, "5'6\"",
         "Confident and poised, with a background in ballet and theater. Excels in dramatic and period roles.",
         ["confident", "poised", "graceful"], Archetype.LEADER, [Archetype.SAGE, Archetype.RULER],
         [PerformanceType.PERIOD, PerformanceType.DRAMATIC]),
        
        ("ACTRESS052", "Rhea Lawson", Ethnicity.WHITE, "5'3\"",
         "Quirky and witty, with a passion for writing and improv comedy.",
         ["quirky", "witty", "creative"], Archetype.COMIC_RELIEF, [Archetype.TRICKSTER, Archetype.ARTIST],
         [PerformanceType.COMEDIC, PerformanceType.ROMANTIC]),
        
        ("ACTRESS053", "Elena Voss", Ethnicity.WHITE, "5'7\"",
         "Elegant and disciplined, deeply passionate about historical literature.",
         ["elegant", "disciplined", "cultured"], Archetype.RULER, [Archetype.SAGE, Archetype.INTELLECTUAL],
         [PerformanceType.PERIOD, PerformanceType.DRAMATIC]),
        
        ("ACTRESS054", "Harper Cole", Ethnicity.WHITE, "5'9\"",
         "Adventurous and outdoorsy, with a love for hiking and climbing.",
         ["adventurous", "athletic", "bold"], Archetype.EXPLORER, [Archetype.HERO, Archetype.WARRIOR],
         [PerformanceType.ACTION, PerformanceType.FANTASY]),
        
        ("ACTRESS055", "Sloane Mercer", Ethnicity.WHITE, "5'6\"",
         "Charismatic and energetic, with a background in dance and performance.",
         ["charismatic", "energetic", "confident"], Archetype.LEADER, [Archetype.REBEL, Archetype.LOVE_INTEREST],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTRESS056", "Nina Calder", Ethnicity.WHITE, "5'3\"",
         "Quiet, introspective, and artistic. A poet and painter with emotional depth.",
         ["introspective", "artistic", "sensitive"], Archetype.ARTIST, [Archetype.INNOCENT, Archetype.SAGE],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTRESS057", "Ruby Fallon", Ethnicity.WHITE, "5'6\"",
         "Outgoing and charming, with a passion for music and fashion.",
         ["outgoing", "charming", "stylish"], Archetype.LOVE_INTEREST, [Archetype.TRICKSTER, Archetype.REBEL],
         [PerformanceType.ROMANTIC, PerformanceType.COMEDIC]),
        
        ("ACTRESS058", "Valerie Knox", Ethnicity.WHITE, "5'10\"",
         "Sharp and strategic, with a love for puzzles and mind games.",
         ["strategic", "sharp", "cunning"], Archetype.INTELLECTUAL, [Archetype.VILLAIN, Archetype.TRICKSTER],
         [PerformanceType.THRILLER, PerformanceType.DRAMATIC]),
        
        ("ACTRESS059", "Clara Wynn", Ethnicity.WHITE, "5'8\"",
         "Warm and empathetic, deeply involved in volunteer work.",
         ["warm", "empathetic", "nurturing"], Archetype.CAREGIVER, [Archetype.MENTOR, Archetype.EVERYMAN],
         [PerformanceType.DRAMATIC, PerformanceType.ROMANTIC]),
        
        ("ACTRESS060", "Ariel Stone", Ethnicity.MIXED, "5'10\"",
         "Mysterious and enchanting, fascinated by mythology and folklore.",
         ["mysterious", "enchanting", "mystical"], Archetype.SAGE, [Archetype.TRICKSTER, Archetype.ARTIST],
         [PerformanceType.FANTASY, PerformanceType.HORROR]),
    ]
    
    # Add remaining actresses 61-100
    more_actresses = [
        ("ACTRESS061", "June Holloway", Ethnicity.WHITE, "5'9\"", "Laid-back with sharp wit, enjoys stand-up comedy.", ["witty", "relaxed", "humorous"], Archetype.COMIC_RELIEF),
        ("ACTRESS062", "Elspeth Crowe", Ethnicity.WHITE, "5'8\"", "Refined and intellectual, loves chess and classical music.", ["refined", "intellectual", "cultured"], Archetype.INTELLECTUAL),
        ("ACTRESS063", "Isla North", Ethnicity.WHITE, "5'11\"", "Adventurous and fearless, passion for travel and photography.", ["fearless", "adventurous", "bold"], Archetype.EXPLORER),
        ("ACTRESS064", "Maya Brooks", Ethnicity.BLACK, "5'7\"", "Strong-willed and confident, with competitive spirit.", ["strong-willed", "confident", "competitive"], Archetype.LEADER),
        ("ACTRESS065", "Denise Carter", Ethnicity.BLACK, "5'5\"", "Gentle and empathetic, loves mentoring and storytelling.", ["gentle", "empathetic", "nurturing"], Archetype.CAREGIVER),
        ("ACTRESS066", "Talia Rivers", Ethnicity.MIXED, "5'5\"", "Creative and imaginative, passion for art and storytelling.", ["creative", "imaginative", "whimsical"], Archetype.ARTIST),
        ("ACTRESS067", "Lena Park", Ethnicity.EAST_ASIAN, "5'7\"", "Highly disciplined and intelligent, excelling in academic pursuits.", ["disciplined", "intelligent", "focused"], Archetype.INTELLECTUAL),
        ("ACTRESS068", "Fiona Blake", Ethnicity.WHITE, "5'4\"", "Bubbly and outgoing, loves performance and social energy.", ["bubbly", "outgoing", "energetic"], Archetype.COMIC_RELIEF),
        ("ACTRESS069", "Zara Monroe", Ethnicity.MIXED, "5'10\"", "Confident and independent, strong presence in fashion.", ["confident", "independent", "stylish"], Archetype.REBEL),
        ("ACTRESS070", "Piper Sloan", Ethnicity.WHITE, "5'4\"", "Shy but determined, loves reading and crafting.", ["shy", "determined", "creative"], Archetype.INNOCENT),
        ("ACTRESS071", "Iris Caldwell", Ethnicity.WHITE, "5'7\"", "Athletic and strong-willed, passion for competition.", ["athletic", "strong-willed", "competitive"], Archetype.WARRIOR),
        ("ACTRESS072", "Maeve Rowan", Ethnicity.WHITE, "5'6\"", "Elegant and artistic, deeply connected to music and painting.", ["elegant", "artistic", "graceful"], Archetype.ARTIST),
        ("ACTRESS073", "Lily Cross", Ethnicity.WHITE, "5'4\"", "Friendly and empathetic, passion for helping others.", ["friendly", "empathetic", "kind"], Archetype.CAREGIVER),
        ("ACTRESS074", "Camila Reyes", Ethnicity.LATINO, "5'6\"", "Energetic and passionate, love for dance and performance.", ["energetic", "passionate", "vibrant"], Archetype.LOVE_INTEREST),
        ("ACTRESS075", "Rosa Valdez", Ethnicity.LATINO, "5'2\"", "Warm and determined, driven by storytelling and emotion.", ["warm", "determined", "emotional"], Archetype.EVERYMAN),
        ("ACTRESS076", "Lucia Moreno", Ethnicity.LATINO, "5'6\"", "Confident and outgoing, love for sports and social life.", ["confident", "outgoing", "athletic"], Archetype.LEADER),
        ("ACTRESS077", "Scarlett Bloom", Ethnicity.WHITE, "5'4\"", "Intelligent and refined, passion for literature.", ["intelligent", "refined", "sophisticated"], Archetype.SAGE),
        ("ACTRESS078", "Hannah Moore", Ethnicity.WHITE, "5'4\"", "Friendly and grounded, involved in community life.", ["friendly", "grounded", "relatable"], Archetype.EVERYMAN),
        ("ACTRESS079", "Violet Crane", Ethnicity.WHITE, "5'3\"", "Quiet and creative, with strong inner world.", ["quiet", "creative", "introspective"], Archetype.ARTIST),
        ("ACTRESS080", "Alexis Knight", Ethnicity.WHITE, "5'11\"", "Charismatic and daring, with strong presence.", ["charismatic", "daring", "bold"], Archetype.HERO),
        ("ACTRESS081", "Evelyn Hart", Ethnicity.WHITE, "5'7\"", "Calm and intellectual, deep love for history.", ["calm", "intellectual", "historical"], Archetype.SAGE),
        ("ACTRESS082", "Monroe Lane", Ethnicity.WHITE, "5'5\"", "Playful and energetic, love for music and acting.", ["playful", "energetic", "musical"], Archetype.COMIC_RELIEF),
        ("ACTRESS083", "Vivian Royce", Ethnicity.WHITE, "5'3\"", "Elegant and refined, with classical training.", ["elegant", "refined", "classical"], Archetype.RULER),
        ("ACTRESS084", "Claire Whitmore", Ethnicity.WHITE, "5'7\"", "Empathetic and kind, passion for mentoring.", ["empathetic", "kind", "supportive"], Archetype.MENTOR),
        ("ACTRESS085", "Astrid Vale", Ethnicity.WHITE, "5'9\"", "Strong and adventurous, with fearless mindset.", ["strong", "adventurous", "fearless"], Archetype.WARRIOR),
        ("ACTRESS086", "Roxanne Steele", Ethnicity.WHITE, "5'8\"", "Charismatic and witty, strong stage presence.", ["charismatic", "witty", "theatrical"], Archetype.TRICKSTER),
        ("ACTRESS087", "Diana Cross", Ethnicity.WHITE, "5'3\"", "Intelligent and poised, love for debate.", ["intelligent", "poised", "articulate"], Archetype.INTELLECTUAL),
        ("ACTRESS088", "Helena Frost", Ethnicity.WHITE, "5'6\"", "Adventurous and daring, thrives in physical roles.", ["adventurous", "daring", "physical"], Archetype.EXPLORER),
        ("ACTRESS089", "Bianca Romano", Ethnicity.WHITE, "5'9\"", "Warm and nurturing, strong emotional depth.", ["warm", "nurturing", "emotional"], Archetype.CAREGIVER),
        ("ACTRESS090", "Eliza Grant", Ethnicity.WHITE, "5'5\"", "Creative and thoughtful, love for painting and music.", ["creative", "thoughtful", "artistic"], Archetype.ARTIST),
        ("ACTRESS091", "Nora Fields", Ethnicity.WHITE, "5'7\"", "Outgoing and social, thrives in lively roles.", ["outgoing", "social", "lively"], Archetype.LOVE_INTEREST),
        ("ACTRESS092", "Ophelia Knox", Ethnicity.WHITE, "5'2\"", "Mysterious and intellectual, drawn to complex roles.", ["mysterious", "intellectual", "complex"], Archetype.SAGE),
        ("ACTRESS093", "Rowan Ash", Ethnicity.WHITE, "5'11\"", "Confident and adventurous, strong physical presence.", ["confident", "adventurous", "strong"], Archetype.HERO),
        ("ACTRESS094", "Amara Cole", Ethnicity.BLACK, "5'5\"", "Determined and strong, with leadership qualities.", ["determined", "strong", "leader"], Archetype.LEADER),
        ("ACTRESS095", "Kendra Lewis", Ethnicity.BLACK, "5'3\"", "Quiet and intelligent, with creative side.", ["quiet", "intelligent", "creative"], Archetype.INTELLECTUAL),
        ("ACTRESS096", "Mei Lin Zhou", Ethnicity.EAST_ASIAN, "5'4\"", "Refined and artistic, love for classical arts.", ["refined", "artistic", "classical"], Archetype.ARTIST),
        ("ACTRESS097", "Lan Wei", Ethnicity.EAST_ASIAN, "5'6\"", "Adventurous and skilled in martial arts.", ["adventurous", "skilled", "disciplined"], Archetype.WARRIOR),
        ("ACTRESS098", "Yara Sun", Ethnicity.EAST_ASIAN, "5'6\"", "Playful and charismatic, strong performance energy.", ["playful", "charismatic", "energetic"], Archetype.LOVE_INTEREST),
        ("ACTRESS099", "Anaya Kapoor", Ethnicity.SOUTH_ASIAN, "5'9\"", "Elegant and intellectual, passion for literature.", ["elegant", "intellectual", "refined"], Archetype.SAGE),
        ("ACTRESS100", "Rhea Malhotra", Ethnicity.SOUTH_ASIAN, "5'5\"", "Friendly, witty, and creative.", ["friendly", "witty", "creative"], Archetype.EVERYMAN),
    ]
    
    for data in actresses_data:
        avatar = Avatar(
            id=data[0],
            name=data[1],
            category=AvatarCategory.ACTRESS,
            ethnicity=data[2],
            height=data[3],
            backstory=data[4],
            traits=data[5],
            primary_archetype=data[6],
            secondary_archetypes=data[7] if len(data) > 7 else [],
            performance_types=data[8] if len(data) > 8 else [PerformanceType.DRAMATIC],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        avatars[avatar.id] = avatar
    
    for data in more_actresses:
        avatar = Avatar(
            id=data[0],
            name=data[1],
            category=AvatarCategory.ACTRESS,
            ethnicity=data[2],
            height=data[3],
            backstory=data[4],
            traits=data[5],
            primary_archetype=data[6],
            secondary_archetypes=[],
            performance_types=[PerformanceType.DRAMATIC],
            budget_fit=[BudgetTier.LOWER, BudgetTier.MID, BudgetTier.HIGH, BudgetTier.ULTRA]
        )
        avatars[avatar.id] = avatar
    
    # Continue in next file for teens, children...
    
    return avatars


# Create singleton database
_avatar_database: Dict[str, Avatar] = {}

def get_avatar_database() -> Dict[str, Avatar]:
    global _avatar_database
    if not _avatar_database:
        _avatar_database = _create_avatar_database()
    return _avatar_database


logger.info("Casting System Core initialized")
