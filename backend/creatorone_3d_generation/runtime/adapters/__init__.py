"""Adapters inside the one CreatorOne 3D Runtime.

Each adapter states what it does, what it needs, its licences, and checks for itself whether
it can run on this machine. Nothing is reported ready because a repository is known.
"""
from __future__ import annotations

import importlib.util
import os
from dataclasses import dataclass, field
from typing import Callable, Optional


@dataclass
class Adapter:
    id: str
    tasks: tuple
    summary: str
    code_license: str
    weights_license: str
    hardware: str
    outputs: tuple
    origin: str  # "creatorone" (own code), "model" (own code around a licensed model)
    modules: tuple = ()
    env: dict = field(default_factory=dict)  # name -> what it must point to
    files: Callable[[], list] = lambda: []
    run: Optional[Callable] = None  # (job, workdir, progress, stop) -> dict

    def missing(self) -> list:
        need = []
        for m in self.modules:
            if importlib.util.find_spec(m) is None:
                need.append(f"Python package '{m}'")
        for name, what in self.env.items():
            if not os.environ.get(name):
                need.append(f"{name} ({what})")
        for f in self.files():
            if f and not os.path.exists(f):
                need.append(f"file {f}")
        return need

    def describe(self) -> dict:
        miss = self.missing()
        return {"id": self.id, "tasks": list(self.tasks), "summary": self.summary, "origin": self.origin,
                "code_license": self.code_license, "weights_license": self.weights_license,
                "hardware": self.hardware, "outputs": list(self.outputs),
                "ready": not miss, "missing": miss, "where": "local"}


def local_adapters() -> list[Adapter]:
    from . import depth_world, object_from_picture, panorama_world, scene_from_video
    return [object_from_picture.ADAPTER, depth_world.ADAPTER, scene_from_video.ADAPTER, panorama_world.ADAPTER]
