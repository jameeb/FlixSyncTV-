"""
Master Cinematography Guide for CreatorOne
Camera Moves x Lenses x Genres x Storyboarding

This module provides the cinematographic intelligence layer for CreatorOne,
helping with shot planning, lens selection, and genre-appropriate camera work.
"""

from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional
from enum import Enum
import logging

logger = logging.getLogger(__name__)


# ============================================================================
# LENS SYSTEM
# ============================================================================

class LensRange(str, Enum):
    """Core lens ranges and their emotional meanings"""
    ULTRA_WIDE = "12-18mm"      # Godlike scale, terror, distortion
    WIDE = "18-24mm"            # Scale, chaos, fear, spectacle
    MEDIUM_WIDE = "24-35mm"     # Movement, immersion, action
    STANDARD = "35-50mm"        # Realism, clarity, dialogue
    PORTRAIT = "50-85mm"        # Emotion, intimacy, tension
    TELEPHOTO = "85-135mm"      # Weight, power, compression
    LONG_TELEPHOTO = "135-200mm" # Isolation, psychological pressure
    EXTREME_TELEPHOTO = "200mm+" # Extreme compression, surveillance feel


LENS_MEANINGS = {
    "12-18mm": {
        "name": "Ultra Wide",
        "feeling": ["godlike scale", "terror", "extreme distortion", "surreal"],
        "use_for": ["kaiju reveals", "cosmic horror", "overwhelming scale"],
        "avoid_for": ["intimate dialogue", "beauty shots"],
        "examples": ["Evangelion Angel reveals", "2001: A Space Odyssey"]
    },
    "18-24mm": {
        "name": "Wide",
        "feeling": ["scale", "chaos", "fear", "spectacle", "energy"],
        "use_for": ["establishing shots", "action chaos", "horror distortion", "epic reveals"],
        "avoid_for": ["close-up portraits", "emotional intimacy"],
        "examples": ["The Shining hallway", "Mad Max: Fury Road"]
    },
    "24-35mm": {
        "name": "Medium Wide",
        "feeling": ["movement", "immersion", "action", "adventure"],
        "use_for": ["tracking shots", "following action", "hero framing", "chase sequences"],
        "avoid_for": ["static emotional scenes"],
        "examples": ["John Wick fights", "Daredevil corridor", "1917"]
    },
    "35-50mm": {
        "name": "Standard",
        "feeling": ["realism", "clarity", "truth", "grounded"],
        "use_for": ["dialogue scenes", "martial arts clarity", "documentary feel", "comedy"],
        "avoid_for": ["stylized horror", "epic scale"],
        "examples": ["The Raid", "The Office", "Marriage Story"]
    },
    "50-85mm": {
        "name": "Portrait",
        "feeling": ["emotion", "intimacy", "tension", "connection"],
        "use_for": ["emotional moments", "character close-ups", "dramatic reveals", "romance"],
        "avoid_for": ["action sequences", "wide establishing"],
        "examples": ["Breaking Bad", "Moonlight", "Her"]
    },
    "85-135mm": {
        "name": "Telephoto",
        "feeling": ["weight", "power", "compression", "claustrophobia"],
        "use_for": ["impact shots", "power dynamics", "thriller tension", "monster weight"],
        "avoid_for": ["wide action", "spatial clarity"],
        "examples": ["The Godfather", "Sicario", "Godzilla impacts"]
    },
    "135-200mm": {
        "name": "Long Telephoto",
        "feeling": ["isolation", "surveillance", "psychological pressure", "detachment"],
        "use_for": ["spy sequences", "psychological horror", "observational moments"],
        "avoid_for": ["intimate connection", "action clarity"],
        "examples": ["Enemy", "Tinker Tailor Soldier Spy", "Zodiac"]
    },
    "200mm+": {
        "name": "Extreme Telephoto",
        "feeling": ["extreme compression", "voyeuristic", "clinical", "godlike observation"],
        "use_for": ["surveillance scenes", "sniper POV", "psychological isolation"],
        "avoid_for": ["most narrative scenes"],
        "examples": ["Prisoners", "No Country for Old Men"]
    }
}


# ============================================================================
# CAMERA MOVEMENTS
# ============================================================================

class CameraMove(str, Enum):
    """Camera movement types"""
    # Static
    STATIC = "static"
    LOCKED_FRAME = "locked_frame"
    
    # Horizontal
    PAN = "pan"
    WHIP_PAN = "whip_pan"
    TRACKING = "tracking"
    SIDE_TRACKING = "side_tracking"
    DOLLY = "dolly"
    SLIDER = "slider"
    
    # Vertical
    TILT = "tilt"
    CRANE = "crane"
    JIB = "jib"
    PEDESTAL = "pedestal"
    
    # Depth
    PUSH_IN = "push_in"
    PULL_BACK = "pull_back"
    DOLLY_ZOOM = "dolly_zoom"
    CRASH_ZOOM = "crash_zoom"
    
    # Circular
    ORBIT = "orbit"
    ARC = "arc"
    PARALLAX = "parallax"
    
    # Complex
    DRONE = "drone"
    STEADICAM = "steadicam"
    HANDHELD = "handheld"
    LONG_TAKE = "long_take"
    
    # Special
    VERTIGO = "vertigo"  # Dolly zoom
    WHIP_ZOOM = "whip_zoom"
    SNAP_PAN = "snap_pan"


CAMERA_MOVES = {
    "static": {
        "name": "Static",
        "description": "Locked camera, no movement",
        "feeling": ["stability", "tension", "observation", "comedy timing"],
        "use_for": ["comedy beats", "horror dread", "dialogue", "reaction shots"],
        "technical": "Tripod locked, no operator input"
    },
    "push_in": {
        "name": "Push In / Dolly In",
        "description": "Camera moves toward subject",
        "feeling": ["increasing tension", "emotional focus", "revelation", "intimacy"],
        "use_for": ["dramatic moments", "character reveals", "building suspense"],
        "speed_variations": {
            "slow": "Building dread, emotional weight",
            "medium": "Standard dramatic emphasis",
            "fast": "Urgent realization, horror"
        }
    },
    "pull_back": {
        "name": "Pull Back / Dolly Out",
        "description": "Camera moves away from subject",
        "feeling": ["isolation", "revelation of context", "abandonment", "scale reveal"],
        "use_for": ["ending scenes", "showing isolation", "epic reveals"]
    },
    "tracking": {
        "name": "Tracking Shot",
        "description": "Camera follows subject movement",
        "feeling": ["momentum", "immersion", "action", "journey"],
        "use_for": ["action sequences", "following characters", "chase scenes"],
        "variations": ["side tracking", "front tracking", "rear tracking"]
    },
    "orbit": {
        "name": "Orbit / 360",
        "description": "Camera circles around subject",
        "feeling": ["examination", "power", "transformation", "hero moment"],
        "use_for": ["hero poses", "dramatic reveals", "power-up sequences", "kiss scenes"]
    },
    "crane": {
        "name": "Crane Shot",
        "description": "Vertical movement up or down on crane",
        "feeling": ["epic scale", "divine perspective", "revelation", "majesty"],
        "use_for": ["establishing shots", "epic reveals", "transitions", "endings"]
    },
    "handheld": {
        "name": "Handheld",
        "description": "Operator-held camera with natural shake",
        "feeling": ["urgency", "documentary realism", "chaos", "immediacy"],
        "use_for": ["action chaos", "emotional breakdowns", "horror", "documentary style"]
    },
    "dolly_zoom": {
        "name": "Dolly Zoom / Vertigo Effect",
        "description": "Dolly in while zooming out (or vice versa)",
        "feeling": ["disorientation", "realization", "psychological shift", "vertigo"],
        "use_for": ["character realizations", "horror moments", "psychological breaks"]
    },
    "crash_zoom": {
        "name": "Crash Zoom",
        "description": "Rapid zoom in or out",
        "feeling": ["impact", "emphasis", "comedy", "tokusatsu energy"],
        "use_for": ["impact moments", "hero poses", "comedy reactions", "anime-style"]
    },
    "whip_pan": {
        "name": "Whip Pan",
        "description": "Very fast pan creating motion blur",
        "feeling": ["urgency", "surprise", "transition", "energy"],
        "use_for": ["action transitions", "jump scares", "comedy timing"]
    },
    "parallax": {
        "name": "Parallax Movement",
        "description": "Movement creating depth through layered motion",
        "feeling": ["depth", "immersion", "cinematic richness"],
        "use_for": ["establishing depth", "thriller atmosphere", "visual interest"]
    },
    "long_take": {
        "name": "Long Take / Oner",
        "description": "Extended shot without cuts",
        "feeling": ["immersion", "tension building", "realism", "virtuosity"],
        "use_for": ["action sequences", "building tension", "impressive choreography"],
        "examples": ["1917", "Birdman", "Children of Men"]
    }
}


# ============================================================================
# GENRE CINEMATOGRAPHY
# ============================================================================

GENRE_CINEMATOGRAPHY = {
    "action_superhero": {
        "name": "Action / Superhero",
        "moves": ["tracking", "crane", "orbit", "whip_pan", "drone"],
        "lenses": {
            "primary": "24-35mm",
            "impact": "70-200mm"
        },
        "rules": [
            "Wide for geography, tight for impact",
            "Camera follows action, doesn't lead",
            "Cut on action peaks",
            "Use telephoto for weight on hits"
        ],
        "examples": ["John Wick", "The Dark Knight", "Daredevil", "Power Rangers (2017)"]
    },
    "martial_arts": {
        "name": "Martial Arts / Combat",
        "moves": ["side_tracking", "arc", "long_take"],
        "lenses": {
            "primary": "35-50mm",
            "reason": "Body truth - see the hits"
        },
        "rules": [
            "Wide enough to see full body",
            "Minimal cuts during exchanges",
            "Camera at body level",
            "Let choreography breathe"
        ],
        "examples": ["The Raid", "Ip Man", "Creed", "Oldboy"]
    },
    "fantasy_epic": {
        "name": "Fantasy / Epic",
        "moves": ["crane", "slow_push_in", "orbit"],
        "lenses": {
            "world": "18-24mm",
            "hero": "35mm"
        },
        "rules": [
            "Establish scale before intimacy",
            "Use architecture to frame heroes",
            "Slow movements for majesty",
            "Crane reveals for epic moments"
        ],
        "examples": ["Lord of the Rings", "Game of Thrones", "Avatar", "The Witcher"]
    },
    "sci_fi": {
        "name": "Science Fiction",
        "moves": ["push_in", "parallax", "crane", "floating"],
        "lenses": {
            "scale": "24-35mm",
            "isolation": "50-85mm"
        },
        "rules": [
            "Geometric framing for technology",
            "Human scale against vast machinery",
            "Cold color + warm lens = contrast",
            "Slow movement suggests futurity"
        ],
        "examples": ["Blade Runner 2049", "Dune", "Interstellar", "The Expanse"]
    },
    "kaiju": {
        "name": "Kaiju / Giant Monster",
        "moves": ["dolly_in", "crane", "side_tracking", "handheld", "jib"],
        "lenses": {
            "scale": "24-35mm",
            "combat": "50mm",
            "weight": "85-135mm"
        },
        "rules": [
            "Ground-level POV is mandatory",
            "Human foreground = monster scale",
            "Limited aerials (punctuation only)",
            "Telephoto for weight and mass",
            "Hold shots longer for size",
            "Camera reacts AFTER impact"
        ],
        "examples": ["Godzilla (2014)", "Godzilla Minus One", "Pacific Rim", "Cloverfield", "Shin Godzilla"]
    },
    "horror": {
        "name": "Horror",
        "moves": ["slow_push_in", "static", "whip_pan"],
        "lenses": {
            "distortion": "18-24mm",
            "claustrophobia": "85-135mm"
        },
        "rules": [
            "Static builds dread",
            "Wide lens distorts reality",
            "Telephoto creates claustrophobia",
            "Leave negative space for threat",
            "Slow push-in = approaching doom"
        ],
        "examples": ["Hereditary", "The Shining", "It Follows", "The Conjuring"]
    },
    "thriller": {
        "name": "Thriller / Psychological",
        "moves": ["slider", "slow_push_in", "dolly_zoom"],
        "lenses": {
            "primary": "50-85mm"
        },
        "rules": [
            "Subtle movement creates unease",
            "Dolly zoom for psychological breaks",
            "Center framing = stability (then break it)",
            "Shadows and negative space"
        ],
        "examples": ["Se7en", "Prisoners", "Black Swan", "Mindhunter"]
    },
    "drama": {
        "name": "Drama / Character",
        "moves": ["static", "slow_push_in", "handheld"],
        "lenses": {
            "emotion": "50-85mm",
            "realism": "35mm"
        },
        "rules": [
            "Let actors breathe in frame",
            "Subtle push-in for emotional peaks",
            "Handheld for intimacy",
            "Static for confrontation"
        ],
        "examples": ["Marriage Story", "Moonlight", "Breaking Bad", "Euphoria"]
    },
    "crime_gangster": {
        "name": "Crime / Gangster",
        "moves": ["slow_push_in", "parallax", "tracking"],
        "lenses": {
            "clarity": "35-50mm",
            "power": "85-135mm"
        },
        "rules": [
            "Low angles for power",
            "Slow push-in for intimidation",
            "Telephoto compresses hierarchy",
            "Symmetry for formality"
        ],
        "examples": ["The Godfather", "Scarface", "Narcos", "Peaky Blinders"]
    },
    "comedy": {
        "name": "Comedy",
        "moves": ["static", "pan", "crash_zoom"],
        "lenses": {
            "primary": "35-50mm"
        },
        "rules": [
            "Static frames for timing",
            "Cut to reaction shots",
            "Crash zoom for emphasis (used sparingly)",
            "Don't over-stylize the jokes"
        ],
        "examples": ["The Office", "Brooklyn Nine-Nine", "Superbad", "Ted Lasso"]
    },
    "tokusatsu": {
        "name": "Tokusatsu / Sentai",
        "moves": ["crash_zoom", "push_in", "orbit", "low_angle"],
        "lenses": {
            "hero_scale": "24mm",
            "impact": "70-200mm"
        },
        "rules": [
            "Low angle = heroic",
            "Crash zoom on pose",
            "Hold hero poses 2-3 seconds",
            "Orbit during transformation",
            "Explosion framing"
        ],
        "examples": ["Super Sentai", "Kamen Rider", "Ultraman", "Power Rangers"]
    }
}


# ============================================================================
# ANIME CINEMATOGRAPHY
# ============================================================================

ANIME_CINEMATOGRAPHY = {
    "core_philosophy": {
        "principle": "Virtual camera + Virtual lens = Emotional storytelling",
        "key_difference": "Anime lenses control emotion and timing, not realism",
        "rules": [
            "Hold poses longer than reality",
            "Use silence before impact",
            "Foreground objects = scale reference",
            "Camera reacts AFTER hits, not during"
        ]
    },
    "virtual_lens_map": {
        "12-18mm": {"feeling": "Godlike scale, terror", "use": "Angel reveals, cosmic horror"},
        "24mm": {"feeling": "Energy, chaos", "use": "Power releases, destruction"},
        "35mm": {"feeling": "Hero framing", "use": "Character establishing, poses"},
        "50mm": {"feeling": "Reality, clarity", "use": "Dialogue, exposition"},
        "85-120mm": {"feeling": "Weight, power", "use": "Impacts, dramatic moments"},
        "200mm+": {"feeling": "Psychological pressure", "use": "Isolation, tension"}
    },
    "styles": {
        "hybrid_kaiju_anime": {
            "name": "Hybrid Style (Kaiju × Tokusatsu × Anime)",
            "feel": ["Heroic poses", "Enormous scale", "Deliberate timing", "Impact > Realism"],
            "references": ["Godzilla Singular Point", "Gurren Lagann", "Ultraman", "Evangelion"],
            "techniques": {
                "scale_establishment": {
                    "moves": ["extreme_low_angle_push_in", "vertical_tilt_up", "foreground_reveal"],
                    "lens": "12-18mm",
                    "examples": ["Evangelion Angel reveals", "Attack on Titan"]
                },
                "hero_pose": {
                    "moves": ["locked_low_angle", "crash_zoom", "smash_cut"],
                    "lens_shift": "35mm → snap to 85-120mm",
                    "examples": ["Ultraman", "SSSS.Gridman", "Dragon Ball Z"]
                },
                "impact_weight": {
                    "moves": ["hold → strike → 2-3 frame shake", "delayed_reaction_pan"],
                    "lens": "85-200mm",
                    "examples": ["One Punch Man S1", "Jujutsu Kaisen"]
                },
                "monster_clarity": {
                    "moves": ["side_tracking", "wide_locked", "arc_parallax"],
                    "lens": "35-50mm",
                    "examples": ["Attack on Titan", "Gurren Lagann"]
                },
                "destruction": {
                    "moves": ["animated_wobble", "long_take_debris", "falling_tilt"],
                    "lens": "24-35mm",
                    "examples": ["Akira", "Devilman Crybaby"]
                }
            }
        },
        "pure_anime": {
            "name": "Pure Anime Style",
            "feel": ["Emotion first", "Stylized motion", "Rule-breaking camera", "Rhythm > Physics"],
            "references": ["Jujutsu Kaisen", "Naruto", "Chainsaw Man", "Demon Slayer"],
            "techniques": {
                "dialogue_character": {
                    "moves": ["slow_push_in", "static", "profile_cuts"],
                    "lens": "50-85mm",
                    "examples": ["Death Note", "Monster", "Attack on Titan"]
                },
                "action_combat": {
                    "moves": ["orbit", "snap_pan", "speed_ramp", "impossible_flip"],
                    "lens": "24-35mm motion, 50mm clarity",
                    "examples": ["Naruto", "Jujutsu Kaisen", "Bleach TYBW"]
                },
                "power_up": {
                    "moves": ["vertical_rise", "energy_spiral_orbit", "smash_zoom_eyes"],
                    "lens_shift": "18-24mm (energy) → 85-120mm (intensity)",
                    "examples": ["Dragon Ball", "My Hero Academia", "Kill la Kill"]
                },
                "psychological": {
                    "moves": ["dutch_angle", "slow_creep", "background_distortion"],
                    "lens": "24mm (unease), 100mm (isolation)",
                    "examples": ["Evangelion", "Serial Experiments Lain", "Paranoia Agent"]
                },
                "comedy_break": {
                    "moves": ["sudden_wide_cut", "chibi_snap_zoom", "freeze_frame"],
                    "lens": "35-50mm",
                    "examples": ["One Punch Man", "Gintama", "FLCL"]
                }
            }
        }
    }
}


# ============================================================================
# STORYBOARD RULES
# ============================================================================

STORYBOARD_RULES = {
    "general": [
        "Keep movement motivated by story",
        "Match lens to emotion, not trend",
        "Fewer cuts = more weight",
        "Every camera move should have purpose"
    ],
    "avoid": [
        "Constant motion destroys weight",
        "Overusing wide lenses kills emotion",
        "Overusing aerials kills scale",
        "Wide CGI shots without ground POV feel fake",
        "Cutting too fast during impacts"
    ],
    "kaiju_specific": [
        "Ground-level POV mandatory",
        "Human foreground for scale",
        "Telephoto for weight",
        "Hold shots longer than normal",
        "Camera shake AFTER impact, not during",
        "Limited aerials (punctuation only)"
    ],
    "anime_specific": [
        "Hold poses longer than reality",
        "Silence before impact",
        "Let buildings frame characters",
        "Camera reacts after hits",
        "Scale comes from foreground objects"
    ],
    "quick_guide": {
        "action_kaiju": "24-35mm + tracking",
        "drama_emotion": "85mm + slow push-in",
        "horror": "18mm wide OR long telephoto",
        "martial_arts": "35-50mm for clarity",
        "epic_fantasy": "crane + wides"
    }
}


# ============================================================================
# SERVICE CLASS
# ============================================================================

class ShotSuggestion(BaseModel):
    """A single shot suggestion"""
    shot_number: int
    camera_move: str
    lens: str
    description: str
    emotional_intent: str
    duration_seconds: float = 3.0
    notes: List[str] = Field(default_factory=list)


class CinematographyService:
    """
    Cinematography Intelligence for CreatorOne
    
    Provides shot planning, lens selection, and genre-appropriate
    camera work suggestions for storyboarding.
    """
    
    def __init__(self):
        logger.info("Cinematography Service initialized")
    
    def get_lens_meaning(self, lens_range: str) -> Dict[str, Any]:
        """Get the emotional meaning of a lens range"""
        return LENS_MEANINGS.get(lens_range, {
            "name": "Unknown",
            "feeling": ["varies"],
            "use_for": ["general purpose"]
        })
    
    def get_camera_move_info(self, move: str) -> Dict[str, Any]:
        """Get information about a camera move"""
        return CAMERA_MOVES.get(move, {
            "name": move.replace("_", " ").title(),
            "description": "Camera movement",
            "feeling": ["varies"]
        })
    
    def get_genre_cinematography(self, genre: str) -> Dict[str, Any]:
        """Get cinematography guide for a specific genre"""
        # Normalize genre key
        genre_key = genre.lower().replace(" ", "_").replace("/", "_")
        
        # Try direct match first
        if genre_key in GENRE_CINEMATOGRAPHY:
            return GENRE_CINEMATOGRAPHY[genre_key]
        
        # Try partial matches
        for key, value in GENRE_CINEMATOGRAPHY.items():
            if genre_key in key or key in genre_key:
                return value
        
        return {"name": genre, "moves": [], "lenses": {}, "rules": [], "examples": []}
    
    def get_anime_style(self, style: str = "pure_anime") -> Dict[str, Any]:
        """Get anime cinematography style guide"""
        return ANIME_CINEMATOGRAPHY.get("styles", {}).get(style, {})
    
    def suggest_shot_for_scene(
        self,
        scene_type: str,
        genre: str,
        emotion: str,
        is_anime: bool = False
    ) -> ShotSuggestion:
        """Suggest camera work for a specific scene"""
        genre_guide = self.get_genre_cinematography(genre)
        
        # Determine lens based on emotion
        if emotion in ["epic", "scale", "fear"]:
            lens = "18-24mm"
        elif emotion in ["action", "movement", "energy"]:
            lens = "24-35mm"
        elif emotion in ["dialogue", "clarity", "comedy"]:
            lens = "35-50mm"
        elif emotion in ["emotion", "intimacy", "drama"]:
            lens = "50-85mm"
        elif emotion in ["power", "weight", "impact"]:
            lens = "85-135mm"
        else:
            lens = "35-50mm"  # Default
        
        # Determine move based on scene type
        if scene_type in ["reveal", "establishing"]:
            move = "crane"
        elif scene_type in ["action", "chase"]:
            move = "tracking"
        elif scene_type in ["dialogue", "conversation"]:
            move = "static" if not is_anime else "slow_push_in"
        elif scene_type in ["impact", "hit"]:
            move = "crash_zoom" if is_anime else "push_in"
        elif scene_type in ["hero_moment", "pose"]:
            move = "orbit"
        elif scene_type in ["horror", "dread"]:
            move = "slow_push_in"
        else:
            move = genre_guide.get("moves", ["static"])[0] if genre_guide.get("moves") else "static"
        
        return ShotSuggestion(
            shot_number=1,
            camera_move=move,
            lens=lens,
            description=f"{move.replace('_', ' ').title()} shot for {scene_type}",
            emotional_intent=emotion,
            notes=genre_guide.get("rules", [])[:2]
        )
    
    def generate_shot_sequence(
        self,
        scene_description: str,
        genre: str,
        duration_seconds: float = 30.0,
        is_anime: bool = False
    ) -> List[ShotSuggestion]:
        """Generate a sequence of shots for a scene"""
        shots = []
        genre_guide = self.get_genre_cinematography(genre)
        
        # Estimate number of shots (average 3-5 seconds per shot)
        avg_shot_duration = 4.0 if not is_anime else 3.0
        num_shots = max(3, int(duration_seconds / avg_shot_duration))
        
        # Generate shot sequence
        scene_phases = ["establishing", "development", "development", "climax", "resolution"]
        emotions = ["scale", "movement", "dialogue", "impact", "emotion"]
        
        for i in range(min(num_shots, 5)):
            phase = scene_phases[i % len(scene_phases)]
            emotion = emotions[i % len(emotions)]
            
            shot = self.suggest_shot_for_scene(
                scene_type=phase,
                genre=genre,
                emotion=emotion,
                is_anime=is_anime
            )
            shot.shot_number = i + 1
            shot.duration_seconds = duration_seconds / num_shots
            shots.append(shot)
        
        return shots
    
    def get_all_lenses(self) -> Dict[str, Any]:
        """Get all lens information"""
        return LENS_MEANINGS
    
    def get_all_moves(self) -> Dict[str, Any]:
        """Get all camera moves"""
        return CAMERA_MOVES
    
    def get_all_genres(self) -> Dict[str, Any]:
        """Get all genre cinematography guides"""
        return GENRE_CINEMATOGRAPHY
    
    def get_anime_cinematography(self) -> Dict[str, Any]:
        """Get complete anime cinematography guide"""
        return ANIME_CINEMATOGRAPHY
    
    def get_storyboard_rules(self) -> Dict[str, Any]:
        """Get all storyboard rules"""
        return STORYBOARD_RULES
    
    def get_quick_pick_guide(self) -> Dict[str, str]:
        """Get quick genre → lens+move recommendations"""
        return STORYBOARD_RULES.get("quick_guide", {})


# Singleton instance
_cinematography_service = None

def get_cinematography_service() -> CinematographyService:
    global _cinematography_service
    if _cinematography_service is None:
        _cinematography_service = CinematographyService()
    return _cinematography_service
