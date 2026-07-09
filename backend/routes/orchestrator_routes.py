"""
Auto-Pilot Orchestrator
=======================
One-click cinematic demo reel orchestration.

Walks the 10 master-pipeline stages of Creator One Cinema Studios from a
single idea/script input and returns a structured reel record:

  1. Idea/Script Upload
  2. Script Intelligence Engine
  3. Story Structure Engine
  4. Character & Casting System (CinemaAIcast)
  5. Scene Planning System
  6. Cinematic Director System
  7. PictureBoardus Storyboard Engine
  8. CreatorOne Production Engine (Director)
  9. EasyEdit Post Production
 10. Final Output → FlixSyncTV

Heavy stages (storyboard, director render) use the existing engine logic /
demo services. Lighter stages produce structured summaries derived from the
script. The final stage exposes a playable MP4 URL.

Mounts under /api/orchestrator/*.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import db
from services.demo_output_service import generate_demo_video
from services import motion_engine
from routes.director_routes import _ensure_overrides_loaded

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/orchestrator", tags=["Auto-Pilot Orchestrator"])

RUNS_COLLECTION = "orchestrator_runs"


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

class AutoPilotRequest(BaseModel):
    title: str = Field("Untitled Reel", min_length=1, max_length=200)
    script: str = Field(..., min_length=10, description="Idea / scene / script text")
    target_runtime_seconds: int = Field(15, ge=5, le=60)


class StageRecord(BaseModel):
    index: int
    name: str
    engine: str
    status: str  # ok | mocked | failed
    summary: str
    data: dict = Field(default_factory=dict)


class AutoPilotResponse(BaseModel):
    run_id: str
    title: str
    created_at: str
    stage_count: int
    stages: List[StageRecord]
    final_video_url: Optional[str] = None
    composed_prompt: str
    render_pending: bool = False


# ─────────────────────────────────────────────────────────────────────────
# Stage helpers — lightweight derivations from the script text
# ─────────────────────────────────────────────────────────────────────────

GENRE_HINTS = {
    "action": ["fight", "chase", "battle", "shoot", "explosion", "war"],
    "drama": ["love", "tears", "regret", "loss", "father", "mother"],
    "thriller": ["mystery", "shadow", "stalker", "kill", "secret"],
    "horror": ["scream", "blood", "ghost", "haunt", "demon"],
    "sci-fi": ["robot", "alien", "space", "spaceship", "future", "neon"],
    "fantasy": ["dragon", "wizard", "magic", "kingdom", "sword"],
    "noir": ["rain", "alley", "neon", "detective", "shadow"],
}

CHARACTER_RE = re.compile(r"\b([A-Z][a-z]{2,15})\b")


def _detect_genre(text: str) -> str:
    t = text.lower()
    scored = {g: sum(t.count(k) for k in kws) for g, kws in GENRE_HINTS.items()}
    best = max(scored.items(), key=lambda kv: kv[1])
    return best[0] if best[1] > 0 else "drama"


def _extract_characters(text: str) -> List[str]:
    stop = {"The", "And", "Her", "His", "She", "They", "Then", "When", "After", "Before", "Tomorrow", "Yesterday"}
    found = [c for c in CHARACTER_RE.findall(text) if c not in stop]
    # de-dup preserving order
    seen, out = set(), []
    for c in found:
        if c not in seen:
            seen.add(c)
            out.append(c)
        if len(out) >= 4:
            break
    return out or ["Protagonist", "Antagonist"]


def _scene_split(text: str, target: int = 3) -> List[str]:
    blocks = [b.strip() for b in re.split(r"\n\s*\n|\.\s+", text) if b.strip()]
    if not blocks:
        return [text.strip()]
    chunk = max(1, len(blocks) // target)
    scenes = []
    for i in range(0, len(blocks), chunk):
        scenes.append(" ".join(blocks[i:i + chunk]))
        if len(scenes) >= target:
            break
    return scenes


def _camera_plan_for_genre(genre: str) -> dict:
    rules = {
        "action": {"movement": "tracking", "lens_mm": 24, "style": "ARRI cinematic"},
        "drama": {"movement": "slow push-in", "lens_mm": 85, "style": "Panavision"},
        "thriller": {"movement": "slow dolly", "lens_mm": 50, "style": "ARRI cinematic"},
        "horror": {"movement": "static + dolly creep", "lens_mm": 35, "style": "Documentary"},
        "sci-fi": {"movement": "drone", "lens_mm": 24, "style": "Epic fantasy"},
        "fantasy": {"movement": "crane", "lens_mm": 24, "style": "Epic fantasy"},
        "noir": {"movement": "handheld", "lens_mm": 50, "style": "Panavision"},
    }
    return rules.get(genre, rules["drama"])


def _placeholder_thumb(seed_text: str, idx: int) -> str:
    seed = abs(hash(f"{seed_text}-{idx}")) % 100000
    return f"https://picsum.photos/seed/{seed}/640/360"


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    await _ensure_overrides_loaded()
    attached = motion_engine.gpu_attached()
    return {
        "engine": "Auto-Pilot Orchestrator",
        "tagline": "One click → idea becomes a cinematic demo reel.",
        "stage_count": 10,
        "stages": [
            "Idea/Script Upload", "Script Intelligence", "Story Structure",
            "Character & Casting", "Scene Planning", "Cinematic Director",
            "PictureBoardus Storyboard", "CreatorOne Production",
            "EasyEdit Post", "Final Output → FlixSyncTV",
        ],
        "preview_mode": not attached,
        "motion_engine_attached": attached,
        "preview_note": (
            "Final render routes to the attached Motion Engine node."
            if attached
            else "Final render uses simulation output — attach a Motion Engine node in Studio → Nodes to upgrade."
        ),
    }


@router.post("/auto-pilot", response_model=AutoPilotResponse)
async def auto_pilot(req: AutoPilotRequest):
    run_id = str(uuid.uuid4())
    created_at = datetime.now(timezone.utc).isoformat()
    script = req.script.strip()
    if not script:
        raise HTTPException(status_code=422, detail="Script is empty")

    stages: List[StageRecord] = []

    # 1 — Idea / Script Upload
    stages.append(StageRecord(
        index=1, name="Idea / Script Upload", engine="Intake",
        status="ok",
        summary=f"Ingested {len(script.split())} words.",
        data={"word_count": len(script.split()), "title": req.title},
    ))

    # 2 — Script Intelligence
    genre = _detect_genre(script)
    characters = _extract_characters(script)
    stages.append(StageRecord(
        index=2, name="Script Intelligence", engine="Script Intelligence",
        status="ok",
        summary=f"Detected genre: {genre}; {len(characters)} principal characters.",
        data={"genre": genre, "characters": characters, "tone": ["cinematic"]},
    ))

    # 3 — Story Structure
    acts = ["Setup", "Confrontation", "Resolution"]
    stages.append(StageRecord(
        index=3, name="Story Structure", engine="Story Structure",
        status="ok",
        summary="Mapped to 3-act structure.",
        data={"acts": acts, "beats": ["inciting incident", "midpoint", "climax"]},
    ))

    # 4 — Character & Casting (CinemaAIcast) — pull live roster
    try:
        roster = await db["actors"].find({}, {"_id": 0}).to_list(length=20)
    except Exception:
        roster = []
    cast = []
    if roster:
        cast = [{"role": c, "actor": (roster[i % len(roster)] if roster else None)}
                for i, c in enumerate(characters[:3])]
    else:
        cast = [{"role": c, "actor": {"id": f"ACTOR{i:03d}", "name": c}} for i, c in enumerate(characters[:3])]
    stages.append(StageRecord(
        index=4, name="Character & Casting", engine="CinemaAIcast",
        status="ok",
        summary=f"Cast {len(cast)} roles.",
        data={"cast": cast},
    ))

    # 5 — Scene Planning
    scene_texts = _scene_split(script, target=3)
    scenes = [{"index": i + 1, "title": f"Scene {i + 1}", "text": st[:280]} for i, st in enumerate(scene_texts)]
    stages.append(StageRecord(
        index=5, name="Scene Planning", engine="Scene Planning",
        status="ok",
        summary=f"Split into {len(scenes)} scenes.",
        data={"scenes": scenes},
    ))

    # 6 — Cinematic Director
    camera_plan = _camera_plan_for_genre(genre)
    stages.append(StageRecord(
        index=6, name="Cinematic Director", engine="Cinematic Brain",
        status="ok",
        summary=f"Camera plan: {camera_plan['movement']} · {camera_plan['lens_mm']}mm · {camera_plan['style']}.",
        data={"camera_plan": camera_plan, "genre": genre},
    ))

    # 7 — PictureBoardus Storyboard (synthesize 4 frames per scene)
    storyboard_frames = []
    for scene in scenes:
        for i, label in enumerate(["Establishing", "Subject", "Close", "Beat"]):
            storyboard_frames.append({
                "scene_index": scene["index"],
                "shot_label": f"S{scene['index']} · {label}",
                "lens_mm": camera_plan["lens_mm"],
                "movement": camera_plan["movement"],
                "image_url": _placeholder_thumb(scene["title"] + label, i),
            })
    stages.append(StageRecord(
        index=7, name="PictureBoardus Storyboard", engine="PictureBoardus",
        status="mocked",
        summary=f"Generated {len(storyboard_frames)} storyboard frames.",
        data={"frames": storyboard_frames},
    ))

    # 8 — CreatorOne Production (routes to Motion Engine node when attached)
    composed_prompt = (
        f"{req.title}: {script[:240]} | genre {genre} · "
        f"{camera_plan['movement']} · {camera_plan['lens_mm']}mm · {camera_plan['style']} · "
        f"cast: {', '.join(c['role'] for c in cast)}"
    )
    await _ensure_overrides_loaded()
    final_video_url = None
    render_status = "mocked"
    engine_mode = "simulated"
    render_pending = False
    if motion_engine.gpu_attached():
        render_status = "rendering"
        engine_mode = "gpu"
        render_pending = True
        summary8 = "Routing to the Motion Engine node — final video lands here automatically."
    else:
        try:
            video_path = generate_demo_video(
                prompt=composed_prompt,
                fusion_id=run_id,
                duration_seconds=req.target_runtime_seconds,
            )
            final_video_url = f"/api/director/output/{Path(video_path).name}"
            render_status = "ok"
            summary8 = "Simulation MP4 generated."
        except Exception:
            logger.exception("Auto-pilot render failed")
            render_status = "failed"
            summary8 = "Render skipped."
    stages.append(StageRecord(
        index=8, name="CreatorOne Production", engine="CreatorOne",
        status=render_status,
        summary=summary8,
        data={"video_url": final_video_url, "prompt": composed_prompt, "engine_mode": engine_mode},
    ))

    # 9 — EasyEdit Post
    stages.append(StageRecord(
        index=9, name="EasyEdit Post", engine="EasyEdit",
        status="mocked",
        summary="Auto-cut · color grade · titles · audio bed applied.",
        data={
            "edit_decisions": ["select best takes", "match-cut on motion", "add titles"],
            "color_grade": "teal-orange",
            "audio_bed": "orchestral-cinematic",
        },
    ))

    # 10 — Final Output → FlixSyncTV
    stages.append(StageRecord(
        index=10, name="Final Output → FlixSyncTV", engine="FlixSyncTV",
        status="ok" if final_video_url else ("rendering" if render_pending else "mocked"),
        summary=(
            "Reel packaged and ready for FlixSyncTV delivery." if final_video_url
            else "Awaiting Motion Engine render…" if render_pending
            else "Reel manifest produced (no MP4)."
        ),
        data={
            "deliverable": {
                "format": "MP4",
                "resolution": "1080p",
                "channel": "FlixSyncTV",
                "manifest_id": run_id,
                "video_url": final_video_url,
            },
        },
    ))

    response = AutoPilotResponse(
        run_id=run_id,
        title=req.title,
        created_at=created_at,
        stage_count=len(stages),
        stages=stages,
        final_video_url=final_video_url,
        composed_prompt=composed_prompt,
        render_pending=render_pending,
    )

    # Persist run
    try:
        await db[RUNS_COLLECTION].insert_one({
            **response.model_dump(),
            "created_at": created_at,
        })
    except Exception:
        logger.warning("Orchestrator run persistence failed", exc_info=True)

    if render_pending:
        asyncio.create_task(_run_gpu_reel(run_id, composed_prompt, req.target_runtime_seconds))

    return response


async def _run_gpu_reel(run_id: str, prompt: str, duration: int) -> None:
    """Background task: render the reel on the Motion Engine node, update the run doc."""
    mode = "gpu"
    try:
        _, url, _ = await motion_engine.generate_via_gpu(prompt, job_id=run_id, duration_seconds=duration)
        status, summary = "ok", "Rendered on the Motion Engine node."
    except Exception as e:  # noqa: BLE001
        logger.warning("Auto-pilot GPU reel %s failed: %s — simulation fallback", run_id, e)
        mode = "simulated"
        try:
            video_path = generate_demo_video(prompt=prompt, fusion_id=run_id, duration_seconds=duration)
            url = f"/api/director/output/{Path(video_path).name}"
            status, summary = "ok", "Motion Engine node unavailable — simulation MP4 generated."
        except Exception:
            logger.exception("Auto-pilot fallback render failed for %s", run_id)
            url, status, summary = None, "failed", "Render failed."

    await db[RUNS_COLLECTION].update_one(
        {"run_id": run_id, "stages.index": 8},
        {"$set": {
            "final_video_url": url,
            "render_pending": False,
            "stages.$.status": status,
            "stages.$.summary": summary,
            "stages.$.data.video_url": url,
            "stages.$.data.engine_mode": mode,
        }},
    )
    await db[RUNS_COLLECTION].update_one(
        {"run_id": run_id, "stages.index": 10},
        {"$set": {
            "stages.$.status": "ok" if url else "failed",
            "stages.$.summary": (
                "Reel packaged and ready for FlixSyncTV delivery." if url else "Reel manifest produced (no MP4)."
            ),
            "stages.$.data.deliverable.video_url": url,
        }},
    )


@router.get("/runs")
async def list_runs(limit: int = 20):
    limit = max(1, min(100, limit))
    cursor = db[RUNS_COLLECTION].find({}, {"_id": 0}).sort("created_at", -1).limit(limit)
    items = [r async for r in cursor]
    return {"count": len(items), "runs": items}


@router.get("/runs/{run_id}", response_model=AutoPilotResponse)
async def get_run(run_id: str):
    doc = await db[RUNS_COLLECTION].find_one({"run_id": run_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Run not found")
    return doc


@router.delete("/runs")
async def clear_runs():
    res = await db[RUNS_COLLECTION].delete_many({})
    return {"cleared": res.deleted_count}
