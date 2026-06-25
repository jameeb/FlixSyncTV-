"""
Crowd System
============
Section 13 of Creator One Cinema Studios. Group-based generation with
5 crowd types and 4 scale tiers.

Mounts under /api/crowd/*.
"""

from __future__ import annotations

import uuid
import logging
from typing import List, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/crowd", tags=["Crowd System"])


CROWD_TYPES = [
    {"id": "CROWD001", "name": "Civilians",  "tags": ["urban", "everyday", "mixed-age"], "wardrobe": "modern casual",      "default_density": "medium"},
    {"id": "CROWD002", "name": "Military",   "tags": ["uniform", "formation", "tactical"], "wardrobe": "tactical uniform",  "default_density": "high"},
    {"id": "CROWD003", "name": "Riot",       "tags": ["protest", "chaotic", "kinetic"],   "wardrobe": "improvised gear",   "default_density": "high"},
    {"id": "CROWD004", "name": "Fantasy",    "tags": ["medieval", "robed", "weaponed"],   "wardrobe": "fantasy attire",    "default_density": "medium"},
    {"id": "CROWD005", "name": "Sci-Fi",     "tags": ["futurist", "uniform", "synthetic"],"wardrobe": "synthetic suit",    "default_density": "medium"},
]

SCALES = {
    "small":   {"count_range": [10, 50],     "render_cost_minutes": 2,   "vram_gb": 8},
    "medium":  {"count_range": [50, 200],    "render_cost_minutes": 8,   "vram_gb": 16},
    "large":   {"count_range": [200, 1000],  "render_cost_minutes": 24,  "vram_gb": 32},
    "massive": {"count_range": [1000, 10000],"render_cost_minutes": 90,  "vram_gb": 64},
}

CrowdType = Literal["CROWD001", "CROWD002", "CROWD003", "CROWD004", "CROWD005"]
Scale = Literal["small", "medium", "large", "massive"]


class ConfigureRequest(BaseModel):
    crowd_id: CrowdType
    scale: Scale = "medium"
    environment: str = "city street"
    behavior: str = "neutral"
    aspect_ratio: str = "16:9"
    seed: int = Field(default_factory=lambda: int(uuid.uuid4().int % 99999))


class ConfigureResponse(BaseModel):
    config_id: str
    crowd_id: str
    name: str
    scale: str
    estimated_count: int
    environment: str
    behavior: str
    wardrobe: str
    render_cost_minutes: int
    vram_gb: int
    seed: int
    placement_grid: List[List[int]]
    notes: List[str]


def _generate_placement(scale: str, seed: int) -> List[List[int]]:
    """Tiny deterministic placement grid (3 rows × 6 cols) — density per cell."""
    cells = []
    rng = seed
    row_count = 3
    col_count = 6
    density_base = {"small": 3, "medium": 6, "large": 9, "massive": 12}[scale]
    for r in range(row_count):
        row = []
        for c in range(col_count):
            rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
            jitter = (rng % 5) - 2
            row.append(max(1, density_base + jitter))
        cells.append(row)
    return cells


@router.get("/info")
async def info():
    return {
        "engine": "Crowd System",
        "tagline": "Group-based generation — civilians, military, riots, fantasy, sci-fi.",
        "types": CROWD_TYPES,
        "scales": SCALES,
        "preview_mode": True,
        "preview_note": "Configurations are stub-rendered. Real crowd synthesis activates on deploy.",
    }


@router.get("/types")
async def types():
    return {"types": CROWD_TYPES}


@router.post("/configure", response_model=ConfigureResponse)
async def configure(req: ConfigureRequest):
    ctype = next((c for c in CROWD_TYPES if c["id"] == req.crowd_id), None)
    if ctype is None:
        raise HTTPException(status_code=404, detail=f"Unknown crowd_id: {req.crowd_id}")
    scale_cfg = SCALES[req.scale]
    low, high = scale_cfg["count_range"]
    rng = req.seed
    rng = (rng * 1103515245 + 12345) & 0x7FFFFFFF
    estimated_count = low + (rng % (high - low + 1))

    notes = []
    if req.scale == "massive":
        notes.append("Massive scale: distribute across multi-GPU nodes.")
    if ctype["id"] == "CROWD003" and req.behavior == "neutral":
        notes.append("Riot crowd with neutral behavior is unusual — confirm intent.")

    return ConfigureResponse(
        config_id=str(uuid.uuid4()),
        crowd_id=ctype["id"],
        name=ctype["name"],
        scale=req.scale,
        estimated_count=estimated_count,
        environment=req.environment,
        behavior=req.behavior,
        wardrobe=ctype["wardrobe"],
        render_cost_minutes=scale_cfg["render_cost_minutes"],
        vram_gb=scale_cfg["vram_gb"],
        seed=req.seed,
        placement_grid=_generate_placement(req.scale, req.seed),
        notes=notes,
    )
