"""
CinemaAIcast — Digital Actor Database + Archetype Matching
============================================================
Stateless in-memory roster of digital actors with deterministic archetype
matching. Match formula:

  archetype_fit * 0.40 + personality_match * 0.25 + visual_match * 0.20
  + evolution_score * 0.15

Strict v4.0 nomenclature: no third-party model names.
Mounts under /api/cast/*.
"""

from __future__ import annotations

import re
import logging
from typing import List, Optional, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/cast", tags=["CinemaAIcast"])


# ─────────────────────────────────────────────────────────────────────────
# Digital actor roster (seeded — stable, deterministic IDs)
# ─────────────────────────────────────────────────────────────────────────

ROSTER = [
    {
        "id": "ACTOR001", "name": "Caleb Hart",
        "archetypes": ["leader", "soldier", "mentor"],
        "traits": ["calm", "methodical", "disciplined", "stoic"],
        "performance": {"action": True, "drama": True, "comedy": False, "horror": True, "romance": False},
        "visual": {"age_range": "35-45", "build": "athletic", "tone": "grounded"},
        "evolution_score": 0.78, "roles_completed": 12,
    },
    {
        "id": "ACTOR002", "name": "Mira Solis",
        "archetypes": ["heroine", "rebel", "leader"],
        "traits": ["fierce", "principled", "quick", "loyal"],
        "performance": {"action": True, "drama": True, "comedy": True, "horror": True, "romance": True},
        "visual": {"age_range": "25-35", "build": "lean", "tone": "luminous"},
        "evolution_score": 0.88, "roles_completed": 18,
    },
    {
        "id": "ACTOR003", "name": "Renji Akaboshi",
        "archetypes": ["warrior", "antihero", "ronin"],
        "traits": ["intense", "haunted", "honor-bound", "isolated"],
        "performance": {"action": True, "drama": True, "comedy": False, "horror": True, "romance": False},
        "visual": {"age_range": "30-40", "build": "wiry", "tone": "shadowed"},
        "evolution_score": 0.72, "roles_completed": 9,
    },
    {
        "id": "ACTOR004", "name": "Hana Tsubaki",
        "archetypes": ["heroine", "innocent", "warrior"],
        "traits": ["bright", "resolute", "empathetic", "fearless"],
        "performance": {"action": True, "drama": True, "comedy": True, "horror": False, "romance": True},
        "visual": {"age_range": "18-26", "build": "agile", "tone": "warm"},
        "evolution_score": 0.81, "roles_completed": 14,
    },
    {
        "id": "ACTOR005", "name": "Doctor Veyne",
        "archetypes": ["mentor", "scientist", "sage"],
        "traits": ["analytical", "patient", "wry", "eccentric"],
        "performance": {"action": False, "drama": True, "comedy": True, "horror": True, "romance": False},
        "visual": {"age_range": "55-70", "build": "slight", "tone": "weathered"},
        "evolution_score": 0.83, "roles_completed": 16,
    },
    {
        "id": "ACTOR006", "name": "Ash Korvell",
        "archetypes": ["villain", "schemer", "antihero"],
        "traits": ["calculated", "charming", "ruthless", "patient"],
        "performance": {"action": True, "drama": True, "comedy": False, "horror": True, "romance": False},
        "visual": {"age_range": "40-55", "build": "tall", "tone": "cold"},
        "evolution_score": 0.74, "roles_completed": 10,
    },
    {
        "id": "ACTOR007", "name": "Lior Vega",
        "archetypes": ["lover", "rogue", "outsider"],
        "traits": ["spontaneous", "magnetic", "sharp-tongued", "loyal"],
        "performance": {"action": True, "drama": True, "comedy": True, "horror": False, "romance": True},
        "visual": {"age_range": "28-38", "build": "lean", "tone": "sunlit"},
        "evolution_score": 0.79, "roles_completed": 13,
    },
    {
        "id": "ACTOR008", "name": "Nyx Carter",
        "archetypes": ["detective", "antihero", "schemer"],
        "traits": ["observant", "cynical", "quick", "tenacious"],
        "performance": {"action": True, "drama": True, "comedy": True, "horror": True, "romance": False},
        "visual": {"age_range": "32-44", "build": "average", "tone": "muted"},
        "evolution_score": 0.69, "roles_completed": 7,
    },
    {
        "id": "ACTOR009", "name": "Sora Linh",
        "archetypes": ["sage", "guardian", "mystic"],
        "traits": ["gentle", "ancient-feeling", "patient", "wise"],
        "performance": {"action": False, "drama": True, "comedy": False, "horror": True, "romance": True},
        "visual": {"age_range": "60-80", "build": "small", "tone": "serene"},
        "evolution_score": 0.86, "roles_completed": 17,
    },
    {
        "id": "ACTOR010", "name": "Knox Ferrell",
        "archetypes": ["jester", "everyman", "rogue"],
        "traits": ["irreverent", "warm", "quick", "self-deprecating"],
        "performance": {"action": True, "drama": True, "comedy": True, "horror": False, "romance": True},
        "visual": {"age_range": "26-38", "build": "stocky", "tone": "bright"},
        "evolution_score": 0.77, "roles_completed": 11,
    },
    {
        "id": "ACTOR011", "name": "Iris Halberd",
        "archetypes": ["leader", "warrior", "mentor"],
        "traits": ["commanding", "fair", "decisive", "stoic"],
        "performance": {"action": True, "drama": True, "comedy": False, "horror": True, "romance": False},
        "visual": {"age_range": "40-55", "build": "tall", "tone": "regal"},
        "evolution_score": 0.84, "roles_completed": 15,
    },
    {
        "id": "ACTOR012", "name": "Zephyr",
        "archetypes": ["innocent", "mystic", "outsider"],
        "traits": ["curious", "ethereal", "quiet", "kind"],
        "performance": {"action": False, "drama": True, "comedy": True, "horror": True, "romance": True},
        "visual": {"age_range": "16-22", "build": "slight", "tone": "luminous"},
        "evolution_score": 0.71, "roles_completed": 6,
    },
]

KNOWN_ARCHETYPES = sorted({a for r in ROSTER for a in r["archetypes"]})
KNOWN_TONES = sorted({r["visual"]["tone"] for r in ROSTER})


# ─────────────────────────────────────────────────────────────────────────
# Archetype detection from a free-text role brief
# ─────────────────────────────────────────────────────────────────────────

ARCHETYPE_HINTS = {
    "leader":     ["leader", "captain", "commander", "general", "chief", "boss", "queen", "king", "president"],
    "warrior":    ["warrior", "fighter", "knight", "soldier", "samurai", "champion"],
    "soldier":    ["soldier", "marine", "trooper", "guard", "officer"],
    "mentor":     ["mentor", "teacher", "guide", "sensei", "master"],
    "sage":       ["sage", "elder", "wise", "shaman", "priest"],
    "heroine":    ["heroine", "hero girl", "young woman who"],
    "antihero":   ["antihero", "morally grey", "outlaw", "loner"],
    "ronin":      ["ronin", "wanderer", "drifter", "exile"],
    "villain":    ["villain", "antagonist", "tyrant", "warlord", "evil"],
    "schemer":    ["schemer", "manipulator", "spy", "informant"],
    "rebel":      ["rebel", "insurgent", "freedom fighter", "resistance"],
    "rogue":      ["rogue", "thief", "smuggler", "scoundrel"],
    "lover":      ["lover", "partner", "fiancee", "fiancé", "romantic"],
    "outsider":   ["outsider", "stranger", "foreigner", "newcomer"],
    "detective":  ["detective", "investigator", "private eye", "inspector"],
    "scientist":  ["scientist", "engineer", "doctor", "researcher", "phd"],
    "mystic":     ["mystic", "oracle", "seer", "witch", "warlock"],
    "guardian":   ["guardian", "protector", "shield", "watchman"],
    "jester":     ["jester", "comedian", "clown", "goof", "joker"],
    "everyman":   ["everyman", "average", "regular", "ordinary"],
    "innocent":   ["innocent", "child", "naive", "ingenue"],
}

PERFORMANCE_HINTS = {
    "action":  ["fight", "chase", "battle", "explosion", "stunt"],
    "drama":   ["cry", "grief", "argument", "emotional", "betray"],
    "comedy":  ["laugh", "joke", "absurd", "comic"],
    "horror":  ["scream", "scared", "blood", "ghost", "haunt"],
    "romance": ["kiss", "love", "embrace", "tender"],
}

PERSONALITY_HINTS = {
    "calm": ["calm", "composed", "steady"],
    "fierce": ["fierce", "fiery", "intense"],
    "warm": ["warm", "kind", "empathetic"],
    "cold": ["cold", "distant", "aloof"],
    "witty": ["witty", "sarcastic", "irreverent"],
    "stoic": ["stoic", "reserved", "quiet"],
    "patient": ["patient", "methodical"],
    "ruthless": ["ruthless", "cruel", "merciless"],
    "loyal": ["loyal", "honor-bound", "devoted"],
    "curious": ["curious", "inquisitive"],
}


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

class MatchRequest(BaseModel):
    role_brief: str = Field(..., min_length=1, description="Free-text description of the character role")
    archetype_hint: Optional[str] = Field(None, description="Optional explicit archetype override")
    required_performance: List[str] = Field(default_factory=list, description="e.g. ['action','drama']")
    top_n: int = Field(5, ge=1, le=12)


class ChemistryRequest(BaseModel):
    actor_ids: List[str] = Field(..., min_length=2, max_length=6)


class MatchResult(BaseModel):
    actor_id: str
    name: str
    score: float
    breakdown: dict
    archetypes: List[str]
    traits: List[str]
    visual: dict
    evolution_score: float
    rationale: str


class MatchResponse(BaseModel):
    role_brief: str
    detected_archetype: str
    detected_traits: List[str]
    required_performance: List[str]
    results: List[MatchResult]


# ─────────────────────────────────────────────────────────────────────────
# Detection
# ─────────────────────────────────────────────────────────────────────────

def _detect_archetype(text: str) -> str:
    tl = text.lower()
    counts = {}
    for arch, words in ARCHETYPE_HINTS.items():
        c = sum(1 for w in words if w in tl)
        if c > 0:
            counts[arch] = c
    if not counts:
        return "everyman"
    return max(counts.items(), key=lambda kv: kv[1])[0]


def _detect_required_performance(text: str) -> List[str]:
    tl = text.lower()
    return [k for k, words in PERFORMANCE_HINTS.items() if any(w in tl for w in words)]


def _detect_traits(text: str) -> List[str]:
    tl = text.lower()
    return [k for k, words in PERSONALITY_HINTS.items() if any(w in tl for w in words)]


# ─────────────────────────────────────────────────────────────────────────
# Scoring
# ─────────────────────────────────────────────────────────────────────────

def _score(actor: dict, archetype: str, traits: List[str], required_perf: List[str]) -> dict:
    archetype_fit = 1.0 if archetype in actor["archetypes"] else (0.5 if any(a in actor["archetypes"] for a in [archetype]) else 0.2)
    if archetype in actor["archetypes"]:
        archetype_fit = 1.0
    elif any(a == archetype for a in actor["archetypes"]):
        archetype_fit = 0.8
    else:
        # partial credit for adjacent archetypes
        adjacent = {
            "leader": {"mentor", "warrior"}, "mentor": {"leader", "sage"},
            "warrior": {"soldier", "leader"}, "soldier": {"warrior", "guardian"},
            "antihero": {"rogue", "schemer"}, "rogue": {"antihero", "jester"},
            "sage": {"mentor", "mystic"}, "mystic": {"sage", "innocent"},
            "villain": {"schemer", "antihero"}, "schemer": {"villain", "detective"},
            "heroine": {"warrior", "rebel"}, "innocent": {"mystic", "everyman"},
        }
        archetype_fit = 0.55 if archetype in adjacent and adjacent[archetype] & set(actor["archetypes"]) else 0.2

    actor_traits = set(actor["traits"])
    if traits:
        overlap = sum(1 for t in traits if any(t in at for at in actor_traits) or t in actor_traits)
        personality_match = min(1.0, overlap / max(1, len(traits)))
    else:
        personality_match = 0.6

    # Visual is a lightweight contextual signal — actors get partial credit by tone.
    visual_match = 0.7

    perf = actor["performance"]
    if required_perf:
        hits = sum(1 for p in required_perf if perf.get(p))
        perf_factor = hits / max(1, len(required_perf))
    else:
        perf_factor = 0.7
    visual_match = round(visual_match * 0.5 + perf_factor * 0.5, 3)

    evolution_score = actor["evolution_score"]

    total = (
        archetype_fit * 0.40
        + personality_match * 0.25
        + visual_match * 0.20
        + evolution_score * 0.15
    )
    return {
        "total": round(min(1.0, total), 3),
        "archetype_fit": round(archetype_fit, 3),
        "personality_match": round(personality_match, 3),
        "visual_match": round(visual_match, 3),
        "evolution_score": round(evolution_score, 3),
    }


def _rationale(actor: dict, breakdown: dict, archetype: str) -> str:
    parts = []
    if breakdown["archetype_fit"] >= 0.8:
        parts.append(f"strong {archetype} fit")
    elif breakdown["archetype_fit"] >= 0.5:
        parts.append("adjacent archetype match")
    else:
        parts.append("archetype reach")
    if breakdown["personality_match"] >= 0.6:
        parts.append("personality aligned")
    if breakdown["evolution_score"] >= 0.8:
        parts.append("seasoned roster")
    return f"{actor['name']}: " + " · ".join(parts)


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    return {
        "engine": "CinemaAIcast",
        "tagline": "Digital actor casting — archetype, personality, visual, evolution.",
        "roster_size": len(ROSTER),
        "archetypes": KNOWN_ARCHETYPES,
        "scoring_formula": {
            "archetype_fit": 0.40,
            "personality_match": 0.25,
            "visual_match": 0.20,
            "evolution_score": 0.15,
        },
        "performance_dimensions": ["action", "drama", "comedy", "horror", "romance"],
    }


@router.get("/actors")
async def list_actors():
    return {"count": len(ROSTER), "actors": ROSTER}


@router.get("/actors/{actor_id}")
async def get_actor(actor_id: str):
    for a in ROSTER:
        if a["id"] == actor_id:
            return a
    raise HTTPException(status_code=404, detail="Actor not found")


@router.post("/match", response_model=MatchResponse)
async def match(req: MatchRequest):
    archetype = (req.archetype_hint or _detect_archetype(req.role_brief)).lower()
    required_perf = req.required_performance or _detect_required_performance(req.role_brief)
    traits = _detect_traits(req.role_brief)

    scored = []
    for a in ROSTER:
        breakdown = _score(a, archetype, traits, required_perf)
        scored.append((a, breakdown))
    scored.sort(key=lambda kv: -kv[1]["total"])

    results = []
    for a, b in scored[: req.top_n]:
        results.append(MatchResult(
            actor_id=a["id"],
            name=a["name"],
            score=b["total"],
            breakdown=b,
            archetypes=a["archetypes"],
            traits=a["traits"],
            visual=a["visual"],
            evolution_score=a["evolution_score"],
            rationale=_rationale(a, b, archetype),
        ))

    return MatchResponse(
        role_brief=req.role_brief,
        detected_archetype=archetype,
        detected_traits=traits,
        required_performance=required_perf,
        results=results,
    )


@router.post("/chemistry")
async def chemistry(req: ChemistryRequest):
    actors = []
    for aid in req.actor_ids:
        found = next((a for a in ROSTER if a["id"] == aid), None)
        if not found:
            raise HTTPException(status_code=404, detail=f"Actor not found: {aid}")
        actors.append(found)

    # Chemistry heuristic: trait diversity + performance complementarity + evolution avg.
    all_traits = [t for a in actors for t in a["traits"]]
    trait_diversity = len(set(all_traits)) / max(1, len(all_traits))
    perf_keys = ["action", "drama", "comedy", "horror", "romance"]
    perf_coverage = sum(1 for k in perf_keys if any(a["performance"].get(k) for a in actors)) / len(perf_keys)
    avg_evolution = sum(a["evolution_score"] for a in actors) / len(actors)
    chem = round(0.4 * trait_diversity + 0.4 * perf_coverage + 0.2 * avg_evolution, 3)

    return {
        "actor_ids": req.actor_ids,
        "actor_names": [a["name"] for a in actors],
        "chemistry_score": chem,
        "trait_diversity": round(trait_diversity, 3),
        "performance_coverage": round(perf_coverage, 3),
        "average_evolution": round(avg_evolution, 3),
        "recommendation": "strong ensemble" if chem >= 0.7 else "viable ensemble" if chem >= 0.5 else "consider reshuffle",
    }
