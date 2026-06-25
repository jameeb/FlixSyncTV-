"""
Cinematic Brain
===============
AI Director System for camera, lens, movement, composition, and emotion.
Section 7 of the Creator One Cinema Studios spec.

Stateless heuristic. Takes a scene (with genre + emotion + scale + dialogue)
and returns a recommended lens, camera movement, composition rule, and
shot list.

Mounts under /api/cinematic-brain/*.
"""

from __future__ import annotations

import re
import uuid
import logging
from typing import List, Optional, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/cinematic-brain", tags=["Cinematic Brain"])


# ─────────────────────────────────────────────────────────────────────────
# Lens system & camera intelligence (spec-driven)
# ─────────────────────────────────────────────────────────────────────────

LENS_SYSTEM = [
    {"range": "18-24mm",  "tags": ["scale", "fear", "epic"],         "use_for": ["kaiju", "establishing", "vastness", "horror_reveal"]},
    {"range": "24-35mm",  "tags": ["action", "movement"],            "use_for": ["chase", "fight", "tracking", "ensemble"]},
    {"range": "35-50mm",  "tags": ["reality", "dialogue"],           "use_for": ["dialogue", "naturalistic", "interview"]},
    {"range": "50-85mm",  "tags": ["emotion", "character"],          "use_for": ["close_up", "emotional", "portrait"]},
    {"range": "85-200mm", "tags": ["power", "weight", "compression"],"use_for": ["villain_reveal", "showdown", "telephoto_isolation"]},
]

GENRE_CAMERA_RULES = {
    "Action":   {"movement": ["tracking", "crane", "orbit", "whip pan"], "framing": ["dynamic medium", "low angle hero"], "cuts": "fast"},
    "Drama":    {"movement": ["slow push-in", "static", "subtle dolly"], "framing": ["intimate close-up", "rule of thirds"], "cuts": "patient"},
    "Horror":   {"movement": ["slow creep", "dutch tilt", "distortion zoom"], "framing": ["off-center", "negative space"], "cuts": "delayed"},
    "Kaiju":    {"movement": ["ground POV", "low angle pan", "scale establishing"], "framing": ["low horizon", "human-for-scale"], "cuts": "weighted"},
    "Sci-Fi":   {"movement": ["clean dolly", "orbit", "vertical reveal"], "framing": ["symmetric", "deep focus"], "cuts": "designed"},
    "Romance":  {"movement": ["soft push", "circular slow"], "framing": ["close two-shot", "shallow DOF"], "cuts": "lingering"},
    "Thriller": {"movement": ["handheld tension", "rack focus"], "framing": ["tight medium", "obscured frame"], "cuts": "rhythmic"},
    "Comedy":   {"movement": ["static wide", "quick tilt"], "framing": ["symmetrical", "two-shot wide"], "cuts": "punchy"},
    "Mystery":  {"movement": ["slow rotation", "dolly zoom"], "framing": ["centered eyes", "high angle reveal"], "cuts": "withheld"},
    "Fantasy":  {"movement": ["sweeping crane", "drone reveal"], "framing": ["heroic low angle", "wide vista"], "cuts": "epic"},
}

EMOTION_LENS_BIAS = {
    "fear": "18-24mm", "awe": "18-24mm", "tension": "24-35mm",
    "rage": "24-35mm", "neutral": "35-50mm", "joy": "35-50mm",
    "sadness": "50-85mm", "love": "50-85mm",
    "power": "85-200mm", "menace": "85-200mm",
}


def _pick_lens(genre: str, emotion: str, scale: str, has_dialogue: bool) -> dict:
    if genre == "Kaiju" or scale in ("epic", "vast"):
        target = "18-24mm"
    elif emotion in EMOTION_LENS_BIAS:
        target = EMOTION_LENS_BIAS[emotion]
    elif has_dialogue:
        target = "35-50mm"
    else:
        target = "24-35mm"
    lens = next((x for x in LENS_SYSTEM if x["range"] == target), LENS_SYSTEM[2])
    return lens


def _pick_camera(genre: str) -> dict:
    return GENRE_CAMERA_RULES.get(genre, GENRE_CAMERA_RULES["Drama"])


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

Genre = Literal["Action", "Drama", "Horror", "Kaiju", "Sci-Fi", "Romance", "Thriller", "Comedy", "Mystery", "Fantasy"]
Emotion = Literal["fear", "awe", "tension", "rage", "neutral", "joy", "sadness", "love", "power", "menace"]
Scale = Literal["intimate", "personal", "wide", "epic", "vast"]


class SceneBrief(BaseModel):
    scene_text: str = Field(..., min_length=1)
    genre: Genre = "Drama"
    emotion: Emotion = "neutral"
    scale: Scale = "personal"
    has_dialogue: Optional[bool] = None  # auto-detect if None


class ShotPlan(BaseModel):
    shot_id: str
    shot_label: str
    lens_mm: str
    lens_tags: List[str]
    framing: str
    movement: str
    composition: str
    emotion_target: str
    notes: str


class PlanResponse(BaseModel):
    scene_id: str
    genre: str
    emotion: str
    scale: str
    recommended_lens: dict
    camera_rules: dict
    composition_principle: str
    shots: List[ShotPlan]
    director_notes: str


# ─────────────────────────────────────────────────────────────────────────
# Shot list generation
# ─────────────────────────────────────────────────────────────────────────

def _build_shots(scene_text: str, genre: str, emotion: str, scale: str, lens: dict, camera: dict) -> List[ShotPlan]:
    """Generate a 3–6 shot coverage for the scene."""
    has_action = bool(re.search(r"\b(fight|fights|fought|charge|charged|attack|attacked|run|ran|chase|chased|punch|punched|kick|kicked|lunge|lunged|strike|struck|slash|slashed|explod|smash|smashed)\w*\b", scene_text, re.I))
    has_quiet = bool(re.search(r"\b(quiet|whisper|whispered|gentle|breath|paused|silent)\w*\b", scene_text, re.I))
    movements = camera["movement"]

    blueprint: List[dict] = []
    # Establishing
    blueprint.append({"label": "Establishing", "framing": "extreme wide" if scale in ("epic", "vast") else "wide", "movement": movements[-1] if scale in ("epic", "vast") else movements[0], "emotion": emotion, "notes": "Set the world before the subject."})
    # Subject reveal
    blueprint.append({"label": "Subject Reveal", "framing": "medium", "movement": movements[0], "emotion": emotion, "notes": "Find the protagonist within the world."})
    # Beat-driven shot
    if has_action:
        blueprint.append({"label": "Action Beat", "framing": "tight medium", "movement": "tracking" if "tracking" in movements else movements[0], "emotion": emotion, "notes": "Stay with the body — let geography read."})
        blueprint.append({"label": "Impact Insert", "framing": "extreme close", "movement": "static", "emotion": "power" if emotion in ("rage", "neutral") else emotion, "notes": "One frame that scores the hit."})
    elif has_quiet or genre == "Drama":
        blueprint.append({"label": "Emotional Close", "framing": "close-up", "movement": "slow push-in", "emotion": emotion, "notes": "Hold the eyes; resist cutting."})
    else:
        blueprint.append({"label": "Reaction", "framing": "medium close", "movement": "static", "emotion": emotion, "notes": "Earn the silence."})
    # Closing beat
    blueprint.append({"label": "Closing Beat", "framing": "wide" if scale in ("epic", "vast") else "medium wide", "movement": movements[1] if len(movements) > 1 else movements[0], "emotion": emotion, "notes": "Land the scene on a frame that lingers."})

    out: List[ShotPlan] = []
    for b in blueprint:
        out.append(ShotPlan(
            shot_id=str(uuid.uuid4()),
            shot_label=b["label"],
            lens_mm=lens["range"],
            lens_tags=lens["tags"],
            framing=b["framing"],
            movement=b["movement"],
            composition=camera["framing"][0],
            emotion_target=b["emotion"],
            notes=b["notes"],
        ))
    return out


def _director_notes(genre: str, emotion: str, scale: str, lens: dict) -> str:
    return (
        f"{genre} scene · target emotion {emotion} · scale {scale}. "
        f"Anchor coverage at {lens['range']} ({', '.join(lens['tags'])}). "
        f"Keep cuts {GENRE_CAMERA_RULES.get(genre, {}).get('cuts','natural')} and protect the beat — do not cut to information you already have."
    )


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    return {
        "engine": "Cinematic Brain",
        "tagline": "Camera, lens, movement, composition — directed by intent.",
        "lens_system": LENS_SYSTEM,
        "genre_camera_rules": GENRE_CAMERA_RULES,
        "supported_emotions": list(EMOTION_LENS_BIAS.keys()),
        "supported_scales": ["intimate", "personal", "wide", "epic", "vast"],
    }


@router.post("/plan", response_model=PlanResponse)
async def plan(brief: SceneBrief):
    text = brief.scene_text
    has_dialogue = brief.has_dialogue if brief.has_dialogue is not None else bool(re.search(r'"[^"]+"|\bsaid\b|\basked\b|\breplied\b', text))
    lens = _pick_lens(brief.genre, brief.emotion, brief.scale, has_dialogue)
    camera = _pick_camera(brief.genre)
    shots = _build_shots(text, brief.genre, brief.emotion, brief.scale, lens, camera)
    return PlanResponse(
        scene_id=str(uuid.uuid4()),
        genre=brief.genre,
        emotion=brief.emotion,
        scale=brief.scale,
        recommended_lens=lens,
        camera_rules=camera,
        composition_principle=camera["framing"][0],
        shots=shots,
        director_notes=_director_notes(brief.genre, brief.emotion, brief.scale, lens),
    )
