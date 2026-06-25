"""
Evolution Memory System
=========================
Section 14 of Creator One Cinema Studios. AI improvement loop —
records project outcomes (actor performance, chemistry, camera success,
audience response) and surfaces insights to bias future projects.

Persisted to MongoDB: collection `evolution_records`.
"""

from __future__ import annotations

import uuid
import logging
from datetime import datetime, timezone
from collections import defaultdict
from typing import Dict, List, Optional, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/evolution", tags=["Evolution Memory"])

COLLECTION = "evolution_records"


# ─────────────────────────────────────────────────────────────────────────
# Schemas
# ─────────────────────────────────────────────────────────────────────────

class ActorScore(BaseModel):
    actor_id: str
    name: Optional[str] = None
    score: float = Field(..., ge=0.0, le=1.0)


class ChemistryEntry(BaseModel):
    actor_ids: List[str] = Field(..., min_length=2, max_length=8)
    chemistry: float = Field(..., ge=0.0, le=1.0)


class RecordRequest(BaseModel):
    project_id: str = Field(..., min_length=1)
    project_title: str = "Untitled Project"
    actor_scores: List[ActorScore] = Field(default_factory=list)
    chemistry: List[ChemistryEntry] = Field(default_factory=list)
    camera_success: float = Field(0.0, ge=0.0, le=1.0)
    audience_response: float = Field(0.0, ge=0.0, le=1.0)
    notes: str = ""


class RecordResponse(BaseModel):
    record_id: str
    project_id: str
    recorded_at: str
    total_records: int


class ActorInsight(BaseModel):
    actor_id: str
    name: Optional[str]
    role_count: int
    avg_score: float
    best_score: float
    last_seen: Optional[str]
    evolution_delta: float  # avg of recent vs older — positive = improving


class InsightsResponse(BaseModel):
    record_count: int
    avg_camera_success: float
    avg_audience_response: float
    top_actors: List[ActorInsight]
    top_chemistry_pairs: List[dict]
    recommendation: str


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    count = await db[COLLECTION].count_documents({})
    return {
        "engine": "Evolution Memory",
        "tagline": "Every project teaches the next.",
        "tracks": ["actor_performance", "chemistry", "camera_success", "audience_response"],
        "current_records": count,
    }


@router.post("/record", response_model=RecordResponse)
async def record(req: RecordRequest):
    entry = {
        "record_id": str(uuid.uuid4()),
        "project_id": req.project_id,
        "project_title": req.project_title,
        "actor_scores": [a.model_dump() for a in req.actor_scores],
        "chemistry": [c.model_dump() for c in req.chemistry],
        "camera_success": req.camera_success,
        "audience_response": req.audience_response,
        "notes": req.notes,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
    }
    await db[COLLECTION].insert_one({**entry})
    total = await db[COLLECTION].count_documents({})
    return RecordResponse(
        record_id=entry["record_id"],
        project_id=req.project_id,
        recorded_at=entry["recorded_at"],
        total_records=total,
    )


async def _fetch_all_records() -> List[dict]:
    cursor = db[COLLECTION].find({}, {"_id": 0}).sort("recorded_at", 1)
    return [r async for r in cursor]


def _actor_aggregates(records: List[dict]) -> Dict[str, dict]:
    agg: Dict[str, dict] = defaultdict(lambda: {"scores": [], "name": None, "last_seen": None, "indices": []})
    for idx, rec in enumerate(records):
        for a in rec.get("actor_scores", []):
            aid = a["actor_id"]
            agg[aid]["scores"].append(a["score"])
            agg[aid]["name"] = agg[aid]["name"] or a.get("name")
            agg[aid]["last_seen"] = rec["recorded_at"]
            agg[aid]["indices"].append(idx)
    return agg


def _evolution_delta(scores: List[float], indices: List[int]) -> float:
    if len(scores) < 2:
        return 0.0
    mid = len(scores) // 2
    older = sum(scores[:mid]) / max(1, mid)
    recent = sum(scores[mid:]) / max(1, len(scores) - mid)
    return round(recent - older, 3)


def _chemistry_aggregates(records: List[dict], top_n: int = 5) -> List[dict]:
    pairs: Dict[tuple, List[float]] = defaultdict(list)
    for rec in records:
        for c in rec.get("chemistry", []):
            key = tuple(sorted(c["actor_ids"]))
            pairs[key].append(c["chemistry"])
    rows = []
    for key, vals in pairs.items():
        rows.append({
            "actor_ids": list(key),
            "avg_chemistry": round(sum(vals) / len(vals), 3),
            "samples": len(vals),
        })
    rows.sort(key=lambda r: (-r["avg_chemistry"], -r["samples"]))
    return rows[:top_n]


@router.get("/insights", response_model=InsightsResponse)
async def insights():
    records = await _fetch_all_records()
    if not records:
        return InsightsResponse(
            record_count=0,
            avg_camera_success=0.0,
            avg_audience_response=0.0,
            top_actors=[],
            top_chemistry_pairs=[],
            recommendation="No projects recorded yet. Record your first completion to begin the evolution loop.",
        )

    avg_cam = sum(r["camera_success"] for r in records) / len(records)
    avg_aud = sum(r["audience_response"] for r in records) / len(records)

    actors = _actor_aggregates(records)
    top_actors: List[ActorInsight] = []
    for aid, data in actors.items():
        scores = data["scores"]
        top_actors.append(ActorInsight(
            actor_id=aid,
            name=data["name"],
            role_count=len(scores),
            avg_score=round(sum(scores) / len(scores), 3),
            best_score=round(max(scores), 3),
            last_seen=data["last_seen"],
            evolution_delta=_evolution_delta(scores, data["indices"]),
        ))
    top_actors.sort(key=lambda a: (-a.avg_score, -a.role_count))

    rec = "Steady — keep the current ensemble." if avg_aud > 0.7 else "Mixed signals — experiment with chemistry and camera." if avg_aud > 0.4 else "Re-evaluate casting and pacing."
    return InsightsResponse(
        record_count=len(records),
        avg_camera_success=round(avg_cam, 3),
        avg_audience_response=round(avg_aud, 3),
        top_actors=top_actors[:10],
        top_chemistry_pairs=_chemistry_aggregates(records),
        recommendation=rec,
    )


@router.get("/actor/{actor_id}/history")
async def actor_history(actor_id: str):
    records = await _fetch_all_records()
    rows = []
    for rec in records:
        for a in rec.get("actor_scores", []):
            if a["actor_id"] == actor_id:
                rows.append({
                    "project_id": rec["project_id"],
                    "project_title": rec["project_title"],
                    "score": a["score"],
                    "recorded_at": rec["recorded_at"],
                })
    if not rows:
        raise HTTPException(status_code=404, detail="No history for this actor")
    return {"actor_id": actor_id, "appearances": len(rows), "history": rows}


@router.delete("/reset")
async def reset():
    """Clear all evolution memory (dev/test only)."""
    res = await db[COLLECTION].delete_many({})
    return {"cleared": res.deleted_count}
