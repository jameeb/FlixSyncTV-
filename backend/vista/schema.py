"""
Shared CreatorOne identifiers and records, used by BOTH the video generator
(backend/services/creatorone_video) and VISTA (vista.understanding, formerly videoagent_cpu). The same
project / scene / shot / character / object / environment ids mean the same thing
in generation, analysis and continuity. Large media are referenced by path/URL, never copied.
"""

import re
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")


def _id(v: Optional[str]) -> Optional[str]:
    if v is not None and v != "" and not ID.match(v):
        raise ValueError(f"bad id {v!r}: letters, digits, _ . : - only, up to 128 chars")
    return v


class AssetRef(BaseModel):
    """A pointer to stored media (local path, served URL, Drive id). Never the bytes."""
    kind: Literal["image", "video", "audio", "text"]
    uri: str
    sha1: Optional[str] = None


class CharacterSpec(BaseModel):
    character_id: str
    name: Optional[str] = None
    description: str = ""
    reference: Optional[AssetRef] = None

    @field_validator("character_id")
    @classmethod
    def _check(cls, v):
        return _id(v)


class EnvironmentSpec(BaseModel):
    environment_id: str = ""
    description: str = ""
    lighting: str = ""            # e.g. "night", "day", "golden hour", "neon", "overcast"

    @field_validator("environment_id")
    @classmethod
    def _check(cls, v):
        return _id(v)


class SceneSpec(BaseModel):
    """What a shot is supposed to contain: written by the Scene Planner, checked by VideoAgent QC."""
    project_id: str
    scene_id: str
    shot_id: str
    description: str
    duration_seconds: Optional[float] = Field(None, gt=0, le=3600)
    shot_type: str = ""           # wide / medium / close_up / establishing ...
    camera_movement: str = ""     # static / pan / tilt / dolly / tracking / handheld ...
    genre: str = ""
    characters: List[CharacterSpec] = []
    objects: List[str] = []
    environment: EnvironmentSpec = EnvironmentSpec()
    previous_shot_id: Optional[str] = None

    @field_validator("project_id", "scene_id", "shot_id", "previous_shot_id")
    @classmethod
    def _check(cls, v):
        return _id(v)


class GenerationRecord(BaseModel):
    """What the generator made, and how (so a revision can reproduce it)."""
    project_id: str
    scene_id: str
    shot_id: str
    video_id: str

    @field_validator("project_id", "scene_id", "shot_id", "video_id")
    @classmethod
    def _check(cls, v):
        return _id(v)

    output: AssetRef
    prompt: str = ""
    references: List[AssetRef] = []
    model: str = "CreatorOne Video"
    checkpoint: str = ""
    seed: Optional[int] = None
    params: Dict = {}


class Issue(BaseModel):
    type: str                     # duration | adherence | character_missing | object_missing | lighting | continuity | camera
    severity: Literal["info", "minor", "major"]
    message: str
    time_span: Optional[List[float]] = None
    confidence: Optional[float] = None
    evidence: Dict = {}


class QCReport(BaseModel):
    project_id: str
    scene_id: str
    shot_id: str
    video_id: str
    passed: bool
    issues: List[Issue] = []
    measurements: Dict = {}
    revision_hints: List[str] = []
