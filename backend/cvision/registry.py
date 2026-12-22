"""One list of engines. Every adapter goes through here; the UI and the job manager only see this."""
from __future__ import annotations

from typing import Dict, List

from . import config
from .adapters.base import EngineAdapter, EngineError
from .adapters.c1 import C1Adapter
from .adapters.creatorone_engine import SDAPIAdapter
from .adapters.fastsd_cpu import FastSDCPUAdapter

_overrides: Dict[str, EngineAdapter] = {}   # tests and plugins can register more


def register(adapter: EngineAdapter) -> None:
    _overrides[adapter.name] = adapter


def unregister(name: str) -> None:
    _overrides.pop(name, None)


def engines() -> Dict[str, EngineAdapter]:
    # CreatorOne C1 is the production generator. The other two run other people's model weights, so they are
    # development and test fallbacks only (Jamee, Dec 22 2026).
    out: Dict[str, EngineAdapter] = {
        "creatorone_c1": C1Adapter(),
        "fastsd_cpu": FastSDCPUAdapter(label="FastSD CPU (dev/test only, third-party weights)"),
        "creatorone_image_engine": SDAPIAdapter(label="External SD server (dev/test only)"),
    }
    for e in config.extra_engines():
        cls = SDAPIAdapter if e["kind"] == "a1111" else FastSDCPUAdapter
        out[e["name"]] = cls(name=e["name"], url=e["url"], label=e["label"])
    out.update(_overrides)
    return out


def get(name: str) -> EngineAdapter:
    eng = engines().get(name or config.default_engine())
    if eng is None:
        raise EngineError(f"Unknown engine '{name}'", "unknown_engine", 404)
    return eng


PRODUCTION = {"creatorone_c1"}


def describe_all(check_health: bool = False) -> List[Dict]:
    out = []
    for e in engines().values():
        d = e.describe()
        d["production"] = e.name in PRODUCTION
        if check_health:
            d["health"] = e.health()
        out.append(d)
    return out
