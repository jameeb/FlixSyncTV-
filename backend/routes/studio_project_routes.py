"""
Studio Project Persistence
==========================
CRUD for Creator One Cinema Studios projects (scenes, shots, cast, audio,
fx, packshot zones). Replaces the previous localStorage-only save path
in the frontend Studio Workspace.

Mounts under /api/studio/*.
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from db import db

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/studio", tags=["Studio Projects"])

PROJECTS_COLLECTION = "studio_projects"


# ─────────────────────────────────────────────────────────────────────────
# Schemas — kept loose to mirror the front-end state
# ─────────────────────────────────────────────────────────────────────────

class StudioProjectIn(BaseModel):
    owner_id: str = Field(..., min_length=1, description="User id / email")
    project_name: str = Field(..., min_length=1, max_length=200)
    scene_title: str = ""
    scene_text: str = ""
    cast: List[dict] = Field(default_factory=list)
    shots: List[dict] = Field(default_factory=list)
    audio: dict = Field(default_factory=dict)
    active_fx: List[str] = Field(default_factory=list)
    packshot_zones: List[str] = Field(default_factory=list)


class StudioProject(StudioProjectIn):
    project_id: str
    created_at: str
    updated_at: str


# ─────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────

@router.get("/info")
async def info():
    return {
        "engine": "Studio Projects",
        "tagline": "Persistent project storage for the Studio Workspace.",
        "schema": ["project_id", "owner_id", "project_name", "scene_title", "scene_text",
                   "cast", "shots", "audio", "active_fx", "packshot_zones",
                   "created_at", "updated_at"],
    }


@router.post("/projects", response_model=StudioProject)
async def create_project(req: StudioProjectIn):
    now = datetime.now(timezone.utc).isoformat()
    project = StudioProject(
        project_id=str(uuid.uuid4()),
        created_at=now,
        updated_at=now,
        **req.model_dump(),
    )
    try:
        await db[PROJECTS_COLLECTION].insert_one(project.model_dump())
    except Exception as e:
        logger.exception("Studio project create failed")
        raise HTTPException(status_code=500, detail=f"Create failed: {e}")
    return project


@router.get("/projects")
async def list_projects(owner_id: str, limit: int = 50):
    limit = max(1, min(200, limit))
    cursor = db[PROJECTS_COLLECTION].find({"owner_id": owner_id}, {"_id": 0}).sort("updated_at", -1).limit(limit)
    items = [p async for p in cursor]
    return {"count": len(items), "projects": items}


@router.get("/projects/{project_id}", response_model=StudioProject)
async def get_project(project_id: str):
    doc = await db[PROJECTS_COLLECTION].find_one({"project_id": project_id}, {"_id": 0})
    if not doc:
        raise HTTPException(status_code=404, detail="Project not found")
    return doc


@router.put("/projects/{project_id}", response_model=StudioProject)
async def update_project(project_id: str, req: StudioProjectIn):
    existing = await db[PROJECTS_COLLECTION].find_one({"project_id": project_id}, {"_id": 0})
    if not existing:
        raise HTTPException(status_code=404, detail="Project not found")
    now = datetime.now(timezone.utc).isoformat()
    update = {**req.model_dump(), "updated_at": now}
    await db[PROJECTS_COLLECTION].update_one({"project_id": project_id}, {"$set": update})
    merged = {**existing, **update}
    return StudioProject(**merged)


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str):
    res = await db[PROJECTS_COLLECTION].delete_one({"project_id": project_id})
    if not res.deleted_count:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True, "project_id": project_id}
