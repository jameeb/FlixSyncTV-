"""Versioned, provider-neutral contract shared by CreatorOne Studio, VISTA, CineVerse and the runtime."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import uuid

SCHEMA = "creatorone.3d-generation"
SCHEMA_VERSION = "1.0"

TASKS = {
    # done on this machine by CreatorOne's own runtime
    "image_to_asset", "prop", "single_view_reconstruction",
    "image_to_world", "rgbd_sequence", "scene_generation",
    "video_to_scene", "camera_tracking", "few_view_to_scene",
    # only through an optional remote engine (see catalog.EXTERNAL)
    "text_to_asset", "text_to_world", "character", "rig", "animation", "pbr_texturing",
    "procedural_geometry", "camera_exploration", "few_view_to_asset",
}
NEEDS_INPUT = TASKS - {"text_to_asset", "text_to_world", "scene_generation"}
MAX_REFERENCES = 16


@dataclass
class GenerationRequest:
    """What a signed-in person asks for. Files are named by reference id only; the server looks
    them up in that person's own project. Paths from the browser are never accepted."""
    project_id: str
    task: str
    prompt: str = ""
    reference_ids: list[str] = field(default_factory=list)
    provider: str | None = None
    options: dict[str, Any] = field(default_factory=dict)
    job_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    schema: str = SCHEMA
    schema_version: str = SCHEMA_VERSION

    def validate(self) -> None:
        if self.schema != SCHEMA or self.schema_version != SCHEMA_VERSION:
            raise ValueError("Unsupported CreatorOne 3D generation schema")
        if not str(self.project_id).strip():
            raise ValueError("project_id is required")
        if self.task not in TASKS:
            raise ValueError(f"Unsupported generation task: {self.task}")
        if len(self.reference_ids) > MAX_REFERENCES:
            raise ValueError(f"at most {MAX_REFERENCES} references per job")
        if self.task in NEEDS_INPUT and not self.reference_ids:
            raise ValueError("this task needs at least one reference picture or video")
        if not self.reference_ids and not self.prompt.strip():
            raise ValueError("Provide a prompt or at least one reference")
        bad = [k for k in self.options if not isinstance(k, str) or k.startswith("_") or "path" in k.lower()]
        if bad:
            raise ValueError("options may not name files or private settings")


@dataclass
class GenerationResult:
    job_id: str
    provider: str
    status: str
    artifacts: list[dict[str, Any]] = field(default_factory=list)
    provider_job_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {"schema": SCHEMA, "schema_version": SCHEMA_VERSION, **self.__dict__}
