"""Genre directing profiles built from the Master Cinematography Guide.

Each beat kind maps to ranked camera options. An option is
    (move, lens_lo_mm, lens_hi_mm, shot_size, angle, rule)
where `rule` quotes the guide line it applies. Numbers that the guide does not give (average shot length,
hold lengths, caps) are engineering defaults, marked `default` in the profile, and are meant to be tuned.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from .guide import GUIDE

BEAT_KINDS = [
    "establish", "geography", "scale_reveal", "hero_pose", "dialogue", "emotional", "tension", "scare",
    "action", "fight", "impact", "destruction", "chase", "power_up", "comedy", "reaction", "psychological",
    "transition",
]
CALM_BEATS = {"dialogue", "emotional", "tension", "reaction"}
ACTION_BEATS = {"action", "fight", "impact", "chase", "destruction"}
SCALE_BEATS = {"scale_reveal", "establish", "hero_pose"}

Option = Tuple[str, float, float, str, str, str]


@dataclass
class Profile:
    key: str
    name: str
    style: str  # live_action | hybrid | anime
    guide_key: str
    beats: Dict[str, List[Option]]
    asl_s: float                      # default: average shot length
    shot_len: Tuple[float, float]     # default: min/max seconds per shot
    rhythm: str                       # measured | rhythmic | frenetic
    hold_before_impact_s: float = 0.5
    reaction_delay_frames: Tuple[int, int] = (2, 8)
    shake_deg: float = 1.2
    aerial_cap: float = 0.25
    aerial_beats_only: Tuple[str, ...] = ()   # if set, aerials allowed only on these beats
    static_min_fraction: float = 0.0
    ground_pov_scale: bool = False            # scale shots must be from a human eye height
    foreground_scale: bool = False            # scale shots need a foreground reference
    dutch_beats: Tuple[str, ...] = ("psychological",)
    composition: str = "thirds"               # thirds | centre | symmetric
    notes: List[str] = field(default_factory=list)

    @property
    def anime(self) -> bool:
        return self.style == "anime"

    @property
    def physical_only(self) -> bool:
        return self.style == "live_action"

    def options(self, beat_kind: str) -> List[Option]:
        return self.beats.get(beat_kind) or BASE[beat_kind]

    def allowed_moves(self, beat_kind: str):
        return {o[0] for o in self.options(beat_kind)}

    def lens_ranges(self, beat_kind: str):
        return [(o[1], o[2]) for o in self.options(beat_kind)]

    def guide_rules(self) -> List[str]:
        g = GUIDE["GENRE_CINEMATOGRAPHY"].get(self.guide_key)
        if g:
            return list(g.get("rules", []))
        st = GUIDE["ANIME_CINEMATOGRAPHY"]["styles"].get(self.guide_key, {})
        return list(st.get("feel", [])) + GUIDE["ANIME_CINEMATOGRAPHY"]["core_philosophy"]["rules"]


# Base options for live action, used where a genre gives no specific rule.
BASE: Dict[str, List[Option]] = {
    "establish":    [("crane_down", 18, 24, "EWS", "high", "Establish scale before intimacy"),
                     ("locked_off", 18, 24, "EWS", "eye", "Wide for geography, tight for impact"),
                     ("drone", 18, 24, "EWS", "aerial", "Crane reveals for epic moments")],
    "geography":    [("drone", 21, 24, "EWS", "aerial", "Aerials for geography ONLY")],
    "scale_reveal": [("vertical_reveal", 18, 24, "FS", "low", "Establish scale before intimacy"),
                     ("crane_up", 18, 24, "WS", "low", "Crane reveals for epic moments")],
    "hero_pose":    [("locked_off", 24, 35, "FS", "low", "Low angle = heroic"),
                     ("push_in", 24, 35, "FS", "low", "Low angle = heroic"),
                     ("orbit", 24, 35, "FS", "low", "Orbit: hero poses")],
    "dialogue":     [("locked_off", 35, 50, "MS", "eye", "35-50mm: realism, clarity, dialogue"),
                     ("push_in", 50, 85, "MCU", "eye", "Subtle push-in for emotional peaks")],
    "emotional":    [("push_in", 85, 85, "CU", "eye", "Drama/Emotion -> 85mm slow push-in"),
                     ("locked_off", 50, 85, "CU", "eye", "50-85mm: emotion, intimacy, tension")],
    "tension":      [("push_in", 50, 85, "MCU", "eye", "Slow push-in = approaching doom"),
                     ("parallax", 50, 85, "MS", "eye", "Parallax: depth, thriller atmosphere")],
    "scare":        [("locked_off", 18, 24, "MS", "eye", "Static builds dread"),
                     ("whip_pan", 18, 24, "MS", "eye", "Whip pan: jump scares")],
    "action":       [("tracking", 24, 35, "FS", "eye", "24-35mm + tracking"),
                     ("handheld", 24, 35, "FS", "eye", "Handheld: action chaos")],
    "fight":        [("side_tracking", 35, 50, "FS", "eye", "Wide enough to see full body"),
                     ("arc", 35, 50, "FS", "eye", "Arc shots, long takes")],
    "impact":       [("locked_off", 85, 135, "MS", "eye", "Use telephoto for weight on hits"),
                     ("impact_zoom", 85, 135, "MS", "eye", "Crash zoom: impact moments")],
    "destruction":  [("handheld", 24, 35, "WS", "eye", "Handheld: action chaos"),
                     ("crane_down", 24, 35, "WS", "eye", "Falling tilt-downs")],
    "chase":        [("tracking", 24, 35, "FS", "eye", "Camera follows action, doesn't lead"),
                     ("handheld", 24, 35, "FS", "eye", "Handheld: urgency")],
    "power_up":     [("orbit", 24, 35, "FS", "low", "Orbit during transformation"),
                     ("crash_zoom", 35, 35, "MS", "low", "Crash zoom on pose")],
    "comedy":       [("locked_off", 35, 50, "MS", "eye", "Static frames for timing"),
                     ("crash_zoom", 35, 50, "MS", "eye", "Crash zoom for emphasis (used sparingly)")],
    "reaction":     [("locked_off", 50, 85, "MCU", "eye", "Cut to reaction shots")],
    "psychological": [("dolly_zoom", 50, 85, "MCU", "eye", "Dolly zoom for psychological breaks"),
                      ("dutch", 50, 85, "MCU", "eye", "Subtle movement creates unease")],
    "transition":   [("whip_pan", 24, 35, "MS", "eye", "Whip pan: action transitions")],
}


def _p(key, name, style, guide_key, beats, **kw) -> Profile:
    merged = copy.deepcopy(BASE)
    merged.update(beats)
    return Profile(key=key, name=name, style=style, guide_key=guide_key, beats=merged, **kw)


ANIME_BASE: Dict[str, List[Option]] = {
    "dialogue":     [("push_in", 50, 85, "MCU", "eye", "Pure anime dialogue: slow push-ins 50-85mm"),
                     ("locked_off", 50, 85, "MS", "eye", "Pure anime dialogue: static frames, profile cuts")],
    "emotional":    [("push_in", 85, 120, "CU", "eye", "Emotion-driven close-ups"),
                     ("locked_off", 85, 120, "ECU", "eye", "Hold poses longer than reality")],
    "action":       [("orbit", 24, 35, "FS", "eye", "Action/combat: orbit shots 24-35mm motion"),
                     ("snap_pan", 24, 35, "FS", "eye", "Action/combat: snap pans"),
                     ("impossible_flip", 24, 35, "FS", "eye", "Action/combat: impossible camera flips")],
    "fight":        [("orbit", 24, 50, "FS", "eye", "Action/combat: orbit shots, 50mm clarity"),
                     ("impossible_flip", 24, 35, "FS", "eye", "Action/combat: impossible camera flips"),
                     ("snap_pan", 24, 35, "FS", "eye", "Action/combat: snap pans")],
    "impact":       [("smash_zoom", 35, 120, "MS", "eye", "Smash zoom to eyes/fist"),
                     ("locked_off", 85, 200, "MS", "eye", "85-200mm: compression = weight")],
    "power_up":     [("spiral_orbit", 18, 24, "FS", "low", "Power-ups: energy spiral orbit 18-24mm"),
                     ("smash_zoom", 24, 120, "MS", "low", "Power-ups: smash zoom to eyes/fist 85-120mm"),
                     ("crane_up", 18, 24, "FS", "low", "Power-ups: vertical rise")],
    "psychological": [("dutch", 24, 24, "MCU", "eye", "Psychological: dutch angles, 24mm unease"),
                      ("push_in", 100, 100, "CU", "eye", "Psychological: slow creeping push-in, 100mm isolation")],
    "comedy":       [("locked_off", 35, 50, "WS", "eye", "Comedy: sudden wide cut"),
                     ("smash_zoom", 35, 50, "MS", "eye", "Comedy: chibi snap zoom"),
                     ("locked_off", 35, 50, "MS", "eye", "Comedy: freeze-frame reaction")],
    "scale_reveal": [("vertical_reveal", 12, 18, "FS", "low", "12-18mm: godlike scale, terror")],
    "hero_pose":    [("locked_off", 35, 35, "FS", "low", "35mm: hero framing"),
                     ("smash_zoom", 35, 120, "FS", "low", "Hero pose: 35mm -> snap zoom to 85-120mm")],
}

PROFILES: Dict[str, Profile] = {}


def _reg(p: Profile):
    PROFILES[p.key] = p


_reg(_p("action_superhero", "Action / Superhero", "live_action", "action_superhero", {
    "action": [("tracking", 24, 35, "FS", "eye", "Action: tracking 24-35mm (movement)"),
               ("orbit", 24, 35, "FS", "low", "Action: orbit"),
               ("handheld", 24, 35, "FS", "eye", "Action: camera follows action, doesn't lead")],
    "impact": [("locked_off", 70, 200, "MS", "eye", "Action: 70-200mm (impact)"),
               ("impact_zoom", 70, 200, "MS", "eye", "Use telephoto for weight on hits")],
    "chase": [("tracking", 24, 35, "FS", "eye", "Action: tracking"), ("drone", 24, 35, "WS", "aerial", "Action: drone")],
}, asl_s=2.6, shot_len=(1.2, 6.0), rhythm="frenetic", hold_before_impact_s=0.3, aerial_cap=0.2))

_reg(_p("martial_arts", "Martial Arts / Combat", "live_action", "martial_arts", {
    "fight": [("side_tracking", 35, 50, "FS", "eye", "Martial arts: side tracking, 35-50mm body truth"),
              ("arc", 35, 50, "FS", "eye", "Martial arts: arc shots, long takes"),
              ("locked_off", 35, 50, "FS", "eye", "Minimal cuts during exchanges")],
    "action": [("side_tracking", 35, 50, "FS", "eye", "Camera at body level"),
               ("arc", 35, 50, "FS", "eye", "Let choreography breathe")],
    "impact": [("locked_off", 35, 85, "FS", "eye", "Wide enough to see full body")],
}, asl_s=4.5, shot_len=(2.0, 12.0), rhythm="measured", hold_before_impact_s=0.4, static_min_fraction=0.15))

_reg(_p("fantasy_epic", "Fantasy / Epic", "live_action", "fantasy_epic", {
    "establish": [("crane_down", 18, 24, "EWS", "high", "Fantasy: crane reveals, 18-24mm world scale"),
                  ("drone", 18, 24, "EWS", "aerial", "Establish scale before intimacy")],
    "scale_reveal": [("crane_up", 18, 24, "WS", "low", "Crane reveals for epic moments"),
                     ("vertical_reveal", 18, 24, "FS", "low", "Use architecture to frame heroes")],
    "hero_pose": [("push_in", 35, 35, "FS", "low", "Fantasy: 35mm hero framing, slow push-in"),
                  ("orbit", 35, 35, "FS", "low", "Fantasy: orbits")],
}, asl_s=5.0, shot_len=(2.5, 12.0), rhythm="measured", aerial_cap=0.2))

_reg(_p("sci_fi", "Science Fiction", "live_action", "sci_fi", {
    "establish": [("push_in", 24, 35, "EWS", "eye", "Sci-fi: floating push-ins, 24-35mm future scale"),
                  ("crane_down", 24, 35, "EWS", "high", "Sci-fi: crane")],
    "tension": [("parallax", 50, 85, "MS", "eye", "Sci-fi: parallax"), ("push_in", 50, 85, "MCU", "eye", "Slow movement suggests futurity")],
    "emotional": [("locked_off", 50, 85, "MCU", "eye", "Sci-fi: 50-85mm human isolation"),
                  ("push_in", 50, 85, "CU", "eye", "Human scale against vast machinery")],
}, asl_s=5.0, shot_len=(2.5, 12.0), rhythm="measured", composition="symmetric"))

_reg(_p("kaiju", "Kaiju", "live_action", "kaiju", {
    "establish": [("push_in", 24, 35, "EWS", "ground", "Kaiju: ground-level dolly-ins, 24-35mm scale from human POV"),
                  ("drone", 24, 24, "EWS", "aerial", "Limited aerials (punctuation only)")],
    "geography": [("drone", 24, 24, "EWS", "aerial", "Aerials: slow pull-back for geography ONLY")],
    "scale_reveal": [("vertical_reveal", 24, 35, "FS", "ground", "Ground-level POV is mandatory; Human foreground = monster scale"),
                     ("crane_up", 24, 35, "FS", "ground", "Kaiju: jib/crane reveals")],
    "hero_pose": [("locked_off", 35, 50, "FS", "ground", "Hold shots longer for size"),
                  ("push_in", 24, 35, "FS", "ground", "Kaiju: ground-level dolly-ins")],
    "fight": [("side_tracking", 35, 50, "WS", "ground", "Kaiju: wide side-tracking, 50mm combat clarity"),
              ("locked_off", 35, 50, "WS", "ground", "Monster vs monster clarity: wide locked frames")],
    "action": [("side_tracking", 35, 50, "WS", "ground", "Kaiju: wide side-tracking"),
               ("push_in", 24, 35, "WS", "ground", "Kaiju: ground-level dolly-ins")],
    "impact": [("locked_off", 85, 135, "FS", "ground", "Telephoto for weight and mass; Camera reacts AFTER impact"),
               ("impact_zoom", 85, 135, "FS", "ground", "85-135mm (weight)")],
    "destruction": [("handheld", 24, 35, "WS", "ground", "Kaiju: handheld destruction")],
    "chase": [("handheld", 24, 35, "WS", "ground", "Kaiju: handheld destruction"),
              ("tracking", 24, 35, "WS", "ground", "Ground-level POV is mandatory")],
}, asl_s=4.5, shot_len=(2.0, 12.0), rhythm="measured", hold_before_impact_s=0.75, reaction_delay_frames=(3, 8),
    shake_deg=1.8, aerial_cap=0.12, aerial_beats_only=("establish", "geography"), static_min_fraction=0.3,
    ground_pov_scale=True, foreground_scale=True))

_reg(_p("horror", "Horror", "live_action", "horror", {
    "tension": [("push_in", 85, 135, "MCU", "eye", "Horror: slow dolly-in; 85-135mm claustrophobia"),
                ("locked_off", 18, 24, "MS", "eye", "Static builds dread; leave negative space for threat")],
    "scare": [("locked_off", 18, 24, "MS", "eye", "Horror: locked frames, 18-24mm distortion"),
              ("whip_pan", 18, 24, "MS", "eye", "Horror: whip scares")],
    "establish": [("push_in", 18, 24, "WS", "eye", "Wide lens distorts reality"),
                  ("locked_off", 18, 24, "WS", "eye", "Static builds dread")],
}, asl_s=5.5, shot_len=(2.0, 14.0), rhythm="measured", static_min_fraction=0.3, dutch_beats=("psychological", "scare")))

_reg(_p("thriller", "Thriller / Psychological", "live_action", "thriller", {
    "tension": [("parallax", 50, 85, "MS", "eye", "Thriller: slider moves, 50-85mm"),
                ("push_in", 50, 85, "MCU", "eye", "Thriller: slow push-ins")],
    "dialogue": [("locked_off", 50, 85, "MS", "eye", "Center framing = stability (then break it)"),
                 ("push_in", 50, 85, "MCU", "eye", "Subtle movement creates unease")],
}, asl_s=5.0, shot_len=(2.0, 12.0), rhythm="measured", composition="centre"))

_reg(_p("drama", "Drama / Character", "live_action", "drama", {
    "dialogue": [("locked_off", 35, 50, "MS", "eye", "Drama: static frames, 35mm realism"),
                 ("push_in", 50, 85, "MCU", "eye", "Drama: subtle push-in for emotional peaks"),
                 ("handheld", 35, 50, "MS", "eye", "Handheld for intimacy")],
    "emotional": [("push_in", 85, 85, "CU", "eye", "Drama/Emotion -> 85mm slow push-in"),
                  ("locked_off", 50, 85, "CU", "eye", "Let actors breathe in frame")],
}, asl_s=6.0, shot_len=(2.5, 15.0), rhythm="measured", static_min_fraction=0.2))

_reg(_p("crime_gangster", "Crime / Gangster", "live_action", "crime_gangster", {
    "dialogue": [("push_in", 35, 50, "MS", "eye", "Crime: slow push-in for intimidation, 35-50mm"),
                 ("locked_off", 85, 135, "MCU", "low", "Crime: 85-135mm power; low angles for power")],
    "tension": [("parallax", 35, 50, "MS", "eye", "Crime: parallax"), ("push_in", 85, 135, "MCU", "low", "Telephoto compresses hierarchy")],
    "hero_pose": [("locked_off", 85, 135, "MS", "low", "Low angles for power"), ("push_in", 35, 50, "MS", "low", "Symmetry for formality")],
}, asl_s=5.0, shot_len=(2.0, 12.0), rhythm="measured", composition="symmetric"))

_reg(_p("comedy", "Comedy", "live_action", "comedy", {
    "dialogue": [("locked_off", 35, 50, "MS", "eye", "Comedy: static, 35-50mm"), ("pan", 35, 50, "MS", "eye", "Comedy: simple pans")],
    "comedy": [("locked_off", 35, 50, "MS", "eye", "Static frames for timing"),
               ("crash_zoom", 35, 50, "MS", "eye", "Comedy: reaction zooms (sparingly)")],
    "reaction": [("locked_off", 35, 50, "MCU", "eye", "Cut to reaction shots")],
}, asl_s=3.5, shot_len=(1.5, 8.0), rhythm="rhythmic", static_min_fraction=0.4, composition="centre"))

_reg(_p("tokusatsu", "Tokusatsu / Anime-style", "hybrid", "tokusatsu", {
    "hero_pose": [("locked_off", 24, 24, "FS", "low", "Tokusatsu: 24mm hero scale; Hold hero poses 2-3 seconds"),
                  ("crash_zoom", 24, 35, "FS", "low", "Crash zoom on pose")],
    "power_up": [("orbit", 24, 24, "FS", "low", "Orbit during transformation"),
                 ("crash_zoom", 24, 35, "MS", "low", "Tokusatsu: crash zooms")],
    "impact": [("impact_zoom", 70, 200, "MS", "low", "Tokusatsu: 70-200mm impact zooms"),
               ("locked_off", 70, 200, "MS", "low", "Explosion framing")],
    "action": [("push_in", 24, 35, "FS", "low", "Tokusatsu: low-angle push-ins"), ("orbit", 24, 35, "FS", "low", "Tokusatsu: orbits")],
    "fight": [("side_tracking", 24, 50, "FS", "eye", "Monster vs monster clarity"), ("orbit", 24, 35, "FS", "low", "Tokusatsu: orbits")],
}, asl_s=3.2, shot_len=(1.5, 8.0), rhythm="rhythmic", hold_before_impact_s=0.5, static_min_fraction=0.2,
    dutch_beats=("psychological",)))

_reg(_p("hybrid_kaiju_anime", "Hybrid Kaiju x Tokusatsu x Anime", "hybrid", "hybrid_kaiju_anime", {
    "establish": [("push_in", 12, 18, "EWS", "ground", "Hybrid scale establishment: extreme low-angle push-ins, virtual 12-18mm"),
                  ("drone", 24, 24, "EWS", "aerial", "Aerials: slow pull-back for geography ONLY")],
    "geography": [("drone", 24, 24, "EWS", "aerial", "Aerials: never fight from sky, always return to ground POV")],
    "scale_reveal": [("vertical_reveal", 12, 18, "FS", "ground", "Hybrid: slow vertical tilt-ups, foreground obstruction reveals"),
                     ("push_in", 12, 18, "FS", "ground", "Hybrid: extreme low-angle push-ins")],
    "hero_pose": [("locked_off", 35, 35, "FS", "ground", "Hero/monster pose: locked low-angle frame"),
                  ("crash_zoom", 35, 35, "FS", "ground", "Hero/monster pose: 35mm -> snap zoom to 85-120mm")],
    "fight": [("side_tracking", 35, 50, "WS", "ground", "Monster vs monster clarity: side-on tracking 35-50mm"),
              ("locked_off", 35, 50, "WS", "ground", "Monster vs monster clarity: wide locked frames"),
              ("parallax", 35, 50, "WS", "ground", "Arc shots with layered parallax")],
    "action": [("side_tracking", 35, 50, "WS", "ground", "Hybrid: side tracking and layered parallax"),
               ("parallax", 35, 50, "WS", "ground", "Hybrid: layered parallax")],
    "impact": [("locked_off", 85, 200, "FS", "ground", "Impact & weight: hold -> strike -> 2-3 frame shake, 85-200mm"),
               ("impact_zoom", 85, 200, "FS", "ground", "Delayed reaction")],
    "destruction": [("handheld", 24, 35, "WS", "ground", "Destruction: handheld-style animated wobble 24-35mm"),
                    ("crane_down", 24, 35, "WS", "ground", "Destruction: falling tilt-downs")],
    "power_up": [("crane_up", 18, 24, "FS", "ground", "Vertical rise"), ("crash_zoom", 35, 35, "MS", "ground", "Crash zoom")],
}, asl_s=4.0, shot_len=(1.5, 10.0), rhythm="rhythmic", hold_before_impact_s=0.7, reaction_delay_frames=(2, 8),
    shake_deg=2.0, aerial_cap=0.12, aerial_beats_only=("establish", "geography"), static_min_fraction=0.3,
    ground_pov_scale=True, foreground_scale=True))

_reg(_p("pure_anime", "Pure Anime", "anime", "pure_anime", ANIME_BASE,
        asl_s=2.8, shot_len=(0.8, 8.0), rhythm="rhythmic", hold_before_impact_s=0.6, reaction_delay_frames=(1, 6),
        shake_deg=2.5, static_min_fraction=0.25, dutch_beats=("psychological", "tension", "scare")))

ALIASES = {"action": "action_superhero", "superhero": "action_superhero", "fantasy": "fantasy_epic", "scifi": "sci_fi",
           "crime": "crime_gangster", "gangster": "crime_gangster", "anime": "pure_anime", "anime_pure": "pure_anime",
           "anime_hybrid": "hybrid_kaiju_anime", "hybrid": "hybrid_kaiju_anime", "toku": "tokusatsu",
           "psychological": "thriller", "martial": "martial_arts"}


def get_profile(name: str) -> Profile:
    k = name.lower().replace(" ", "_").replace("/", "_").replace("-", "_")
    k = ALIASES.get(k, k)
    if k not in PROFILES:
        raise KeyError(f"unknown profile {name!r}; known: {sorted(PROFILES)}")
    return PROFILES[k]
