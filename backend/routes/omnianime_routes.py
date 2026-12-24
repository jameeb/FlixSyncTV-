"""
OmniAnime Routes
================
UI/spec scaffold for OmniAnime — autonomous anime production OS.

Exposes the canonical architecture surface (11 layers + 9-layer adaptive
renderer + scene modes) and provides a stub Auto-Director planner that
turns free-text scripts into a scene plan using a deterministic
keyword/heuristic classifier (no LLM calls). Render endpoint returns a
placeholder MP4 via demo_output_service.

Strict v4.0 nomenclature: zero third-party model names exposed.
Only canonical layer names: OmniDirector, AutoDirector AI, Shot Director,
FlixSync SyncMaster, OmniAnimerender, Body Rig Engine, Facial Rig Engine,
Nemoclaw + OpenShell, etc.

Mounts under /api/omnianime/*.
"""

from __future__ import annotations

import re
import uuid
import logging
from pathlib import Path
from typing import List, Optional, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from services.demo_output_service import generate_demo_video
from db import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/omnianime", tags=["OmniAnime"])

EPISODES_COLLECTION = "omnianime_episodes"
RENDERS_COLLECTION = "omnianime_renders"


# ─────────────────────────────────────────────────────────────────────────
# Canonical architecture (mirror what the UI displays — keep in sync)
# ─────────────────────────────────────────────────────────────────────────

LAYERS = [
    {
        "key": "director",
        "name": "OmniDirector",
        "role": "Control System",
        "purpose": "Script breakdown · scene classification · task routing",
        "subsystems": ["Scene Planner", "Task Scheduler", "Quality Gate"],
    },
    {
        "key": "intelligence",
        "name": "Intelligence Layer",
        "role": "AI Orchestration",
        "purpose": "Decide what runs, when, and how — saves 40–70% compute",
        "subsystems": ["Scene Classifier", "Engine Loader", "Resource Allocator"],
    },
    {
        "key": "creation",
        "name": "Creation Layer",
        "role": "Scene & Character Synthesis",
        "purpose": "Environments, layouts, characters",
        "subsystems": ["Scene Generator", "Body Rig Engine", "Facial Rig Engine", "PictureMe Stack"],
    },
    {
        "key": "animation",
        "name": "Animation Layer",
        "role": "Motion",
        "purpose": "Pose-driven animation · AI inbetweening",
        "subsystems": ["Pose Library", "Motion Refiner", "Inbetween AI"],
    },
    {
        "key": "syncmaster",
        "name": "FlixSync SyncMaster",
        "role": "Expression & Sync",
        "purpose": "Region-blended lip sync · dynamic per-frame weights",
        "subsystems": ["Pre-Analyzer", "Base Sync", "Motion Stabilizer", "Expression Refiner"],
    },
    {
        "key": "renderer",
        "name": "OmniAnimerender",
        "role": "Rendering",
        "purpose": "Adaptive 9-layer cinematic + anime hybrid rendering",
        "subsystems": ["Layer Stack", "Mode Switcher", "Adaptive Balancer"],
    },
    {
        "key": "post",
        "name": "Post-Processing",
        "role": "Polish",
        "purpose": "Frame interp · face polish · upscale · color grade",
        "subsystems": ["Frame Interp", "Face Polish", "Upscaler", "Color Grade"],
    },
    {
        "key": "infra",
        "name": "Infrastructure",
        "role": "Compute",
        "purpose": "Multi-GPU / multi-node scaling · quantization",
        "subsystems": ["Multi-GPU", "Distributed Train", "Latent Cache", "Quantized Inference"],
    },
    {
        "key": "orchestration",
        "name": "Orchestration",
        "role": "Container & Queue",
        "purpose": "Container isolation · distributed execution",
        "subsystems": ["Container Isolation", "Service Mesh", "Distributed Runner", "Fallback Queue"],
    },
    {
        "key": "security",
        "name": "Nemoclaw + OpenShell",
        "role": "Security",
        "purpose": "Sandbox · output validation · rollback protection",
        "subsystems": ["Sandbox", "Output Validator", "Runtime Monitor", "Rollback"],
    },
    {
        "key": "monitoring",
        "name": "Monitoring",
        "role": "Observability",
        "purpose": "GPU usage · render times · throughput · failures",
        "subsystems": ["Metrics", "Dashboards", "Alerts"],
    },
]

RENDER_LAYERS = [
    {"key": "base", "name": "Base Layer", "tag": "Hand-painted grounding"},
    {"key": "lighting", "name": "Lighting Layer", "tag": "Emotional + cinematic light"},
    {"key": "detail", "name": "Detail Layer", "tag": "Skin · cloth · shadows"},
    {"key": "fx", "name": "FX Layer", "tag": "Fire · energy · particles"},
    {"key": "motion", "name": "Motion Layer", "tag": "Smears · impact frames"},
    {"key": "stylization", "name": "Stylization Override", "tag": "Climax-only chaos"},
    {"key": "depth", "name": "Depth & Atmosphere", "tag": "Fog · scale · composition"},
    {"key": "realtime", "name": "Real-Time Layer", "tag": "Camera tracking · HDR"},
    {"key": "adaptive", "name": "Adaptive Balancing", "tag": "Per-scene rebalance"},
]

SceneType = Literal["calm", "dialogue", "action", "climax", "live_action"]
Emotion = Literal["neutral", "joy", "sadness", "rage", "fear", "tension", "awe"]

SCENE_MODES = {
    "calm":        {"layers": ["base", "lighting", "adaptive"],                                  "fx": False, "stylization": False},
    "dialogue":    {"layers": ["base", "detail", "lighting", "adaptive"],                        "fx": False, "stylization": False},
    "action":      {"layers": ["detail", "motion", "fx", "lighting", "adaptive"],                "fx": True,  "stylization": False},
    "climax":      {"layers": ["stylization", "fx", "detail", "motion", "lighting", "adaptive"], "fx": True,  "stylization": True},
    "live_action": {"layers": ["base", "lighting", "depth", "realtime", "adaptive"],             "fx": False, "stylization": False},
}


# ─────────────────────────────────────────────────────────────────────────
# Heuristic scene classifier (deterministic — no LLM)
# ─────────────────────────────────────────────────────────────────────────

ACTION_KW = re.compile(r"\b(punch|kick|fight|run|sprint|explod|attack|slash|dash|jump|leap|lung|charg|smash|crash|chase|strik|clash|combat|battle|fir|shoot|swing|hurl|slam)\w*", re.I)
CLIMAX_KW = re.compile(r"\b(scream|roar|awak|transform|ultimate|final|unleash|rage|fury|annihilat|berserk|legendary|apocalypse|nova|infinite|devastat)\w*", re.I)
CALM_KW = re.compile(r"\b(peaceful|gentle|smil|slept|breeze|dawn|quiet|silen|stillness|meadow|sunrise|drift|breath|tranquil)\w*", re.I)
LIVE_KW = re.compile(r"\b(documentary|real footage|live[- ]action|news|broadcast)\b", re.I)

RAGE_KW = re.compile(r"\b(rage|fury|anger|wrath|seeth|snarl|growl|furious)\w*", re.I)
JOY_KW = re.compile(r"\b(laugh|smil|grin|joy|cheer|delight|happy)\w*", re.I)
SAD_KW = re.compile(r"\b(cried|wept|sob|tear|grief|mourn|sorrow)\w*", re.I)
FEAR_KW = re.compile(r"\b(trembl|fear|terrif|panic|dread|shiver)\w*", re.I)
TENSION_KW = re.compile(r"\b(tense|tension|held breath|silent stare|edge|wary|brac)\w*", re.I)
AWE_KW = re.compile(r"\b(awe|wonder|breathtak|majest|magnific|stunning|gaz)\w*", re.I)

QUOTE_RE = re.compile(r'"[^"]+"|\u201c[^\u201d]+\u201d|\u2018[^\u2019]+\u2019')

CHAR_RE = re.compile(r"\b([A-Z][a-z]{2,})\b")
COMMON_WORDS = {"The", "A", "An", "And", "But", "He", "She", "It", "They", "Then", "His", "Her", "Its", "Their", "His", "Suddenly", "Meanwhile", "Now", "Tomorrow", "Yesterday"}


def _split_scenes(script: str) -> List[str]:
    # Prefer explicit "Scene:" markers; else split by blank lines; else by sentence chunks.
    txt = (script or "").strip()
    if not txt:
        return []
    if re.search(r"(?i)\bscene\s*\d*[:.]", txt):
        parts = re.split(r"(?i)\bscene\s*\d*[:.]", txt)
        return [p.strip() for p in parts if p.strip()]
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", txt) if p.strip()]
    if len(paragraphs) >= 2:
        return paragraphs[:12]
    # Sentence chunks of ~2 sentences each, cap at 10.
    sentences = re.split(r"(?<=[.!?])\s+", txt)
    chunks = []
    buf = []
    for s in sentences:
        buf.append(s)
        if len(buf) >= 2:
            chunks.append(" ".join(buf))
            buf = []
    if buf:
        chunks.append(" ".join(buf))
    return chunks[:10] or [txt]


def _classify_type(text: str) -> SceneType:
    if LIVE_KW.search(text):
        return "live_action"
    if CLIMAX_KW.search(text):
        return "climax"
    if ACTION_KW.search(text):
        return "action"
    if QUOTE_RE.search(text) or re.search(r"\b(said|asked|replied|whispered|told|murmured|answered)\b", text, re.I):
        return "dialogue"
    if CALM_KW.search(text):
        return "calm"
    return "dialogue"


def _classify_emotion(text: str) -> Emotion:
    if RAGE_KW.search(text):
        return "rage"
    if SAD_KW.search(text):
        return "sadness"
    if FEAR_KW.search(text):
        return "fear"
    if AWE_KW.search(text):
        return "awe"
    if TENSION_KW.search(text):
        return "tension"
    if JOY_KW.search(text):
        return "joy"
    return "neutral"


def _intensity(text: str, stype: SceneType) -> float:
    base = {"calm": 0.2, "dialogue": 0.35, "live_action": 0.45, "action": 0.7, "climax": 0.9}[stype]
    bangs = text.count("!")
    upper = sum(1 for c in text if c.isupper())
    upper_ratio = upper / max(1, len(text))
    bonus = min(0.25, bangs * 0.05 + upper_ratio * 0.6)
    return round(min(0.98, base + bonus), 2)


def _focus_character(text: str) -> Optional[str]:
    found = [w for w in CHAR_RE.findall(text) if w not in COMMON_WORDS]
    if not found:
        return None
    counts: dict = {}
    for w in found:
        counts[w] = counts.get(w, 0) + 1
    return max(counts.items(), key=lambda kv: (kv[1], -found.index(kv[0])))[0]


def _duration(stype: SceneType, text_len: int) -> int:
    base = {"calm": 6, "dialogue": 8, "live_action": 7, "action": 5, "climax": 9}[stype]
    extra = min(6, text_len // 120)
    return base + extra


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

class PlanRequest(BaseModel):
    script: str = Field(..., min_length=1, description="Free-text script")
    title: Optional[str] = "Untitled Episode"


class ScenePlan(BaseModel):
    id: str
    index: int
    title: str
    snippet: str
    type: SceneType
    emotion: Emotion
    intensity: float
    duration_seconds: int
    focus_character: Optional[str]
    active_render_layers: List[str]
    fx_enabled: bool
    stylization_override: bool
    pipeline_intensity: str  # "light" | "balanced" | "full"


class PlanResponse(BaseModel):
    episode_id: str
    title: str
    scene_count: int
    total_duration_seconds: int
    auto_director_mode: bool
    scenes: List[ScenePlan]


class RenderRequest(BaseModel):
    episode_id: Optional[str] = None
    title: Optional[str] = "Untitled Episode"
    scenes: Optional[List[ScenePlan]] = None
    aspect_ratio: str = "16:9"
    duration_seconds: int = Field(8, ge=4, le=30)


class RenderResponse(BaseModel):
    job_id: str
    status: str
    video_url: str
    title: str
    scene_count: int
    composed_summary: str
    note: str


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    """Architecture surface — keep canonical-only names."""
    return {
        "engine": "OmniAnime",
        "identity": "Autonomous anime production OS — scene-aware, modular, parallel, adaptive, creator-controlled.",
        "core_principles": [
            "Every scene decides what systems activate",
            "Every module runs independently",
            "Everything scales horizontally",
            "AI assists; the creator directs",
        ],
        "layers": LAYERS,
        "render_layers": RENDER_LAYERS,
        "scene_modes": SCENE_MODES,
        "auto_director": {
            "name": "AutoDirector AI",
            "responsibilities": [
                "Break script into scenes",
                "Detect emotion · scene type · character focus",
                "Assign pacing + duration",
                "Plan camera + lighting per scene",
            ],
        },
        "production_speeds": {
            "base": "1 episode / 5–7 days",
            "optimized": "1 episode / 2–4 days",
            "full_scale": "1 episode / day",
        },
        "preview_mode": True,
        "preview_note": "Outputs are placeholder demo MP4s. Real generation activates on deploy.",
    }


@router.post("/plan", response_model=PlanResponse)
async def plan(req: PlanRequest):
    """Run AutoDirector AI on a script — returns a scene plan."""
    raw_scenes = _split_scenes(req.script)
    if not raw_scenes:
        raise HTTPException(status_code=422, detail="Script is empty")

    episode_id = str(uuid.uuid4())
    out: List[ScenePlan] = []
    for i, raw in enumerate(raw_scenes):
        stype = _classify_type(raw)
        emo = _classify_emotion(raw)
        intensity = _intensity(raw, stype)
        mode_cfg = SCENE_MODES[stype]
        focus = _focus_character(raw)
        snippet = (raw[:140] + "…") if len(raw) > 140 else raw
        title_guess = snippet.split(".")[0][:60] or f"Scene {i + 1}"
        if intensity < 0.35:
            pip = "light"
        elif intensity > 0.7:
            pip = "full"
        else:
            pip = "balanced"
        out.append(ScenePlan(
            id=str(uuid.uuid4()),
            index=i + 1,
            title=title_guess,
            snippet=snippet,
            type=stype,
            emotion=emo,
            intensity=intensity,
            duration_seconds=_duration(stype, len(raw)),
            focus_character=focus,
            active_render_layers=list(mode_cfg["layers"]),
            fx_enabled=bool(mode_cfg["fx"]),
            stylization_override=bool(mode_cfg["stylization"]),
            pipeline_intensity=pip,
        ))

    total = sum(s.duration_seconds for s in out)
    response = PlanResponse(
        episode_id=episode_id,
        title=req.title or "Untitled Episode",
        scene_count=len(out),
        total_duration_seconds=total,
        auto_director_mode=True,
        scenes=out,
    )
    # Persist
    try:
        from datetime import datetime, timezone
        await db[EPISODES_COLLECTION].insert_one({
            **response.model_dump(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        logger.warning("OmniAnime episode persistence failed", exc_info=True)
    return response


@router.post("/render", response_model=RenderResponse)
async def render(req: RenderRequest, request: Request):
    """Stub render — composes a summary prompt and returns a demo MP4.
    Takes the render's length from the creator's weekly OmniAnime/PanelVerse minutes (Pro: 60 a week);
    a failed render gives them back."""
    from plan_gates import refund_weekly_seconds, use_weekly_minutes
    user = getattr(request.state, "plan_user", None)
    weekly = await use_weekly_minutes(db, user, "omnianime", req.duration_seconds) if user else None
    title = req.title or "Untitled Episode"
    scenes = req.scenes or []
    pieces = []
    for s in scenes[:6]:
        pieces.append(f"[{s.index}] {s.type}/{s.emotion} · {s.title}")
    summary = f"{title} — {len(scenes)} scene(s). " + " | ".join(pieces) if pieces else title

    job_id = str(uuid.uuid4())
    try:
        path = generate_demo_video(prompt=summary, fusion_id=job_id, duration_seconds=req.duration_seconds)
    except Exception as e:
        logger.exception("OmniAnime render failed")
        if weekly:
            await refund_weekly_seconds(db, user, weekly)
        raise HTTPException(status_code=500, detail=f"Render failed: {e}")

    response = RenderResponse(
        job_id=job_id,
        status="completed",
        video_url=f"/api/omnianime/output/{Path(path).name}",
        title=title,
        scene_count=len(scenes),
        composed_summary=summary,
        note="Preview render — placeholder MP4 generated for UX validation.",
    )
    try:
        from datetime import datetime, timezone
        await db[RENDERS_COLLECTION].insert_one({
            **response.model_dump(),
            "created_at": datetime.now(timezone.utc).isoformat(),
        })
    except Exception:
        logger.warning("OmniAnime render persistence failed", exc_info=True)
    return response


@router.get("/episodes")
async def list_episodes(limit: int = 20):
    limit = max(1, min(100, limit))
    cursor = db[EPISODES_COLLECTION].find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = [j async for j in cursor]
    return {"count": len(items), "episodes": items}


@router.get("/episodes/{episode_id}")
async def get_episode(episode_id: str):
    doc = await db[EPISODES_COLLECTION].find_one({"episode_id": episode_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Episode not found")
    return doc


@router.get("/renders")
async def list_renders(limit: int = 20):
    limit = max(1, min(100, limit))
    cursor = db[RENDERS_COLLECTION].find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = [j async for j in cursor]
    return {"count": len(items), "renders": items}


@router.get("/output/{filename}")
async def fetch_output(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    if not filename.endswith(".mp4"):
        raise HTTPException(status_code=400, detail="Unsupported extension")
    import os as _os
    demo_dir = Path(_os.environ.get("DEMO_OUTPUT_DIR", "/app/backend/static/demo_videos"))
    full = demo_dir / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Output not found")
    return FileResponse(full, media_type="video/mp4", filename=filename)
