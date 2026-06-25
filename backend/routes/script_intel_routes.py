"""
Script Intelligence + AI Budget Engine
=======================================
Stateless heuristic analyzer that turns a script into structured production
metadata: genre, tone, themes, characters, locations, scenes, budget tier.

The Budget Engine is wired here as a derived output — no extra endpoint
needed for tier classification.

Strict v4.0 nomenclature: no third-party model names.
Mounts under /api/script-intel/*.
"""

from __future__ import annotations

import re
import uuid
import logging
from collections import Counter
from typing import List, Optional, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/script-intel", tags=["Script Intelligence"])

# ─────────────────────────────────────────────────────────────────────────
# Heuristic libraries
# ─────────────────────────────────────────────────────────────────────────

GENRE_SIGNALS = {
    "Action":     ["fight", "explod", "chase", "battle", "punch", "kick", "weapon", "gun", "blade", "blast", "war", "soldier", "assault", "ambush", "raid"],
    "Drama":      ["mother", "father", "loss", "regret", "memory", "betray", "confess", "weep", "argument", "secret", "family", "decision"],
    "Horror":     ["scream", "shadow", "blood", "monster", "haunt", "demon", "corpse", "creep", "nightmare", "darkness", "wraith", "possess"],
    "Sci-Fi":     ["spaceship", "alien", "android", "cybernetic", "neural", "quantum", "AI", "galaxy", "starship", "warp", "robot", "implant"],
    "Fantasy":    ["sword", "magic", "wizard", "dragon", "kingdom", "elf", "dwarf", "spell", "rune", "prophecy", "ancient", "myth"],
    "Romance":    ["kiss", "embrace", "love", "heart", "tender", "longing", "promise", "blush", "engagement", "wedding"],
    "Comedy":     ["laughed", "joke", "absurd", "ridiculous", "slipped", "blunder", "awkward", "sarcas", "punchline"],
    "Thriller":   ["pursue", "stalk", "evidence", "interrogat", "suspect", "manhunt", "trail", "missing", "killer", "case"],
    "Mystery":    ["clue", "vanish", "secret", "unknown", "investigat", "riddle", "decipher", "hidden", "uncover"],
    "Documentary":["interview", "footage", "reported", "according to", "real footage", "archive"],
    "Animation":  ["anime", "stylized", "manga", "cell-shaded", "chibi", "kaiju"],
    "Kaiju":      ["kaiju", "skyscraper", "monstrous", "gigantic", "city-crushing", "titan", "behemoth"],
}

TONE_SIGNALS = {
    "Epic":         ["legendary", "destiny", "kingdom", "ancient", "prophecy", "battle"],
    "Intimate":     ["whispered", "tender", "small room", "close", "quiet", "private"],
    "Dark":         ["shadow", "blood", "death", "grief", "rage", "betray"],
    "Hopeful":      ["dawn", "rise", "light", "promise", "began again", "rebuild"],
    "Comedic":      ["laughed", "joke", "absurd", "ridiculous", "blunder"],
    "Tense":        ["tense", "held breath", "stalk", "suspect", "edge", "wary"],
    "Reflective":   ["remembered", "thought", "reflected", "stared into", "memory", "regret"],
}

LOCATION_HINTS = re.compile(
    r"\b(?:in|at|inside|outside|on|near|by|across|through|atop|beneath)\s+the\s+([a-z][a-z\s\-]{2,28}?)\b(?=[\.\,\;]|\s+(?:and|but|where|while))",
    re.I,
)

INTERIOR_EXTERIOR = re.compile(r"\b(int\.|ext\.)\s+([A-Z][A-Z\s\-/]{2,40})", re.I)
SCENE_MARKER = re.compile(r"(?im)^\s*scene\s*\d*\s*[:.]")
CHAR_MENTION = re.compile(r"\b([A-Z][a-z]{2,})\b")
DIALOGUE_RE = re.compile(r'"[^"]+"|\u201c[^\u201d]+\u201d')

PRONOUNS = {"The", "A", "An", "And", "But", "He", "She", "It", "They", "Then", "His", "Her", "Its", "Their",
            "Suddenly", "Meanwhile", "Now", "Tomorrow", "Yesterday", "Today", "However", "Finally", "But",
            "There", "Where", "When", "While", "Before", "After", "Outside", "Inside", "City", "Hospital",
            "Forest", "Castle", "Office", "House", "Street", "Bridge", "Mountain", "Beach", "Sky", "Sun",
            "Moon", "Rain", "Wind", "Door", "Room", "Light", "Dark", "Night", "Day", "Morning", "Evening",
            "Scene", "Int", "Ext", "Fade", "Cut", "Camera", "Voice", "Sound", "Music", "Action", "Close",
            "Wide", "Long", "Medium", "End", "Title", "Chapter", "Act"}

EFFECT_SIGNALS = re.compile(r"\b(explod|fire|smoke|magic|spell|portal|hologram|laser|burst|shockwave|rift)\w*", re.I)
CROWD_SIGNALS = re.compile(r"\b(crowd|riot|army|legion|battalion|civilians|protesters|spectators|stadium|march|horde|swarm)\w*", re.I)


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

BudgetTier = Literal["Low", "Medium", "High", "Ultra"]
Format = Literal["Short", "Episode", "Film", "Series", "Anthology"]


class AnalyzeRequest(BaseModel):
    script: str = Field(..., min_length=1)
    title: Optional[str] = "Untitled Script"


class CharacterMention(BaseModel):
    name: str
    mentions: int


class BudgetBreakdown(BaseModel):
    tier: BudgetTier
    score: float
    factors: List[str]
    cast_size_estimate: int
    vfx_intensity: Literal["low", "moderate", "heavy", "ultra"]
    crowd_required: bool
    estimated_shoot_days: int


class AnalyzeResponse(BaseModel):
    analysis_id: str
    title: str
    word_count: int
    scene_count: int
    character_count: int
    location_count: int
    dialogue_lines: int

    primary_genre: str
    genre_scores: dict
    tone: List[str]
    themes: List[str]

    characters: List[CharacterMention]
    locations: List[str]
    format: Format

    budget: BudgetBreakdown

    summary: str
    flags: List[str]


# ─────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────

def _count_signals(text_lower: str, signals: dict) -> dict:
    out = {}
    for k, words in signals.items():
        total = 0
        for w in words:
            wl = w.lower()
            # Word-boundary match for short tokens (≤ 4 chars), substring for longer stems.
            if len(wl) <= 4:
                total += len(re.findall(rf"\b{re.escape(wl)}\b", text_lower))
            else:
                total += text_lower.count(wl)
        out[k] = total
    return out


def _top_themes(text_lower: str, top_n: int = 4) -> List[str]:
    candidates = {
        "Identity":     ["self", "identity", "mirror", "name", "remember who"],
        "Survival":     ["survive", "escape", "alive", "danger", "hide"],
        "Power":        ["power", "throne", "control", "rule", "dominat"],
        "Sacrifice":    ["sacrifice", "give up", "for the others", "took the blame"],
        "Revenge":      ["revenge", "vengeance", "make them pay", "blood for blood"],
        "Coming of Age":["young", "first time", "grew", "learned", "graduated"],
        "Loss":         ["lost", "buried", "funeral", "gone forever", "grief"],
        "Belonging":    ["family", "home", "found my", "together", "outsider"],
        "Hope":         ["hope", "dawn", "promise", "future", "rise again"],
        "Betrayal":     ["betray", "lied", "double-cross", "turned on"],
    }
    counts = []
    for theme, words in candidates.items():
        c = sum(text_lower.count(w) for w in words)
        if c > 0:
            counts.append((theme, c))
    counts.sort(key=lambda kv: -kv[1])
    return [t for t, _ in counts[:top_n]] or ["General"]


def _characters(text: str, top_n: int = 12) -> List[CharacterMention]:
    found = [w for w in CHAR_MENTION.findall(text) if w not in PRONOUNS and len(w) > 2]
    counts = Counter(found)
    return [CharacterMention(name=n, mentions=c) for n, c in counts.most_common(top_n) if c >= 2]


def _locations(text: str) -> List[str]:
    locs = set()
    for m in INTERIOR_EXTERIOR.findall(text):
        place = m[1].strip().lower().title()
        if 3 <= len(place) <= 50:
            locs.add(place)
    for m in LOCATION_HINTS.findall(text):
        place = m.strip().lower()
        if 3 <= len(place) <= 30:
            locs.add(place.title())
    return sorted(locs)[:20]


def _scene_count(text: str) -> int:
    explicit = len(SCENE_MARKER.findall(text))
    if explicit > 0:
        return explicit
    int_ext = len(INTERIOR_EXTERIOR.findall(text))
    if int_ext > 0:
        return int_ext
    paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
    return max(1, len(paragraphs))


def _format(scene_count: int, word_count: int) -> Format:
    if word_count < 600:
        return "Short"
    if scene_count <= 8 and word_count < 4000:
        return "Episode"
    if scene_count <= 60 and word_count < 25000:
        return "Film"
    if scene_count > 60:
        return "Series"
    return "Anthology"


def _budget(text_lower: str, char_count: int, loc_count: int, scene_count: int) -> BudgetBreakdown:
    vfx_hits = len(EFFECT_SIGNALS.findall(text_lower))
    crowd_hits = len(CROWD_SIGNALS.findall(text_lower))
    score = 0.0
    factors: List[str] = []

    if char_count > 12:
        score += 0.18
        factors.append(f"{char_count} principal characters")
    if loc_count > 8:
        score += 0.14
        factors.append(f"{loc_count} distinct locations")
    if scene_count > 40:
        score += 0.18
        factors.append(f"{scene_count} scenes")
    if vfx_hits > 10:
        score += 0.25
        factors.append("heavy VFX cues")
    elif vfx_hits > 4:
        score += 0.12
        factors.append("moderate VFX cues")
    if crowd_hits > 3:
        score += 0.15
        factors.append("crowd scenes required")
    if crowd_hits > 8:
        score += 0.10
        factors.append("large-scale crowds")
    if score > 1.0:
        score = 1.0

    if score >= 0.75:
        tier: BudgetTier = "Ultra"
        vfx = "ultra"
    elif score >= 0.5:
        tier = "High"
        vfx = "heavy"
    elif score >= 0.25:
        tier = "Medium"
        vfx = "moderate"
    else:
        tier = "Low"
        vfx = "low"

    if vfx_hits > 10:
        vfx = "ultra" if tier == "Ultra" else "heavy"

    if not factors:
        factors.append("compact scope")

    cast_estimate = max(char_count, 3)
    days = max(3, scene_count // 4 + (10 if tier == "Ultra" else 5 if tier == "High" else 2))

    return BudgetBreakdown(
        tier=tier,
        score=round(score, 2),
        factors=factors,
        cast_size_estimate=cast_estimate,
        vfx_intensity=vfx,
        crowd_required=crowd_hits > 0,
        estimated_shoot_days=days,
    )


def _summary(title: str, primary_genre: str, tone: List[str], char_count: int, scene_count: int, tier: BudgetTier) -> str:
    tone_str = ", ".join(tone[:2]) if tone else "neutral"
    return (
        f"{title} — a {tone_str.lower()} {primary_genre.lower()} project with {char_count} principal "
        f"characters across {scene_count} scene(s). Production tier: {tier}."
    )


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    return {
        "engine": "Script Intelligence",
        "tagline": "Genre, tone, themes, scale, and budget — derived from your script.",
        "capabilities": [
            "Genre + tone detection",
            "Theme extraction",
            "Character & location enumeration",
            "Scene + format classification",
            "Budget tier (Low → Ultra) + AI Budget Engine derivation",
        ],
        "budget_tiers": ["Low", "Medium", "High", "Ultra"],
        "formats": ["Short", "Episode", "Film", "Series", "Anthology"],
        "preview_mode": True,
        "preview_note": "Deterministic heuristic. Smart LLM mode activates on deploy.",
    }


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze(req: AnalyzeRequest):
    text = req.script
    if not text.strip():
        raise HTTPException(status_code=422, detail="Script is empty")

    text_lower = text.lower()
    words = re.findall(r"\b\w+\b", text)
    word_count = len(words)

    scene_count = _scene_count(text)
    chars = _characters(text)
    locs = _locations(text)
    char_count = len(chars)
    loc_count = len(locs)
    dialogue = len(DIALOGUE_RE.findall(text))

    genre_scores = _count_signals(text_lower, GENRE_SIGNALS)
    tone_scores = _count_signals(text_lower, TONE_SIGNALS)

    primary_genre = max(genre_scores.items(), key=lambda kv: kv[1])[0] if any(genre_scores.values()) else "Drama"
    tone = [k for k, v in sorted(tone_scores.items(), key=lambda kv: -kv[1]) if v > 0][:3] or ["Neutral"]
    themes = _top_themes(text_lower)

    fmt = _format(scene_count, word_count)
    budget = _budget(text_lower, char_count, loc_count, scene_count)

    flags: List[str] = []
    if word_count < 50:
        flags.append("very_short_script")
    if char_count == 0:
        flags.append("no_named_characters_found")
    if budget.tier in ("High", "Ultra"):
        flags.append("requires_production_approval")

    return AnalyzeResponse(
        analysis_id=str(uuid.uuid4()),
        title=req.title or "Untitled Script",
        word_count=word_count,
        scene_count=scene_count,
        character_count=char_count,
        location_count=loc_count,
        dialogue_lines=dialogue,
        primary_genre=primary_genre,
        genre_scores=genre_scores,
        tone=tone,
        themes=themes,
        characters=chars,
        locations=locs,
        format=fmt,
        budget=budget,
        summary=_summary(req.title or "Untitled", primary_genre, tone, char_count, scene_count, budget.tier),
        flags=flags,
    )
