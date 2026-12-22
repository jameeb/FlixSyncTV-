"""One list of engines. Every adapter goes through here; the UI and the job manager only see this."""
from __future__ import annotations

from typing import Dict, List

from . import config
from .adapters.base import EngineAdapter, EngineError
from .adapters.creatorone_engine import SDAPIAdapter
from .adapters.fastsd_cpu import FastSDCPUAdapter

_overrides: Dict[str, EngineAdapter] = {}   # tests and plugins can register more


def register(adapter: EngineAdapter) -> None:
    _overrides[adapter.name] = adapter


def unregister(name: str) -> None:
    _overrides.pop(name, None)


def engines() -> Dict[str, EngineAdapter]:
    out: Dict[str, EngineAdapter] = {
        "fastsd_cpu": FastSDCPUAdapter(),
        "creatorone_image_engine": SDAPIAdapter(),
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


def describe_all(check_health: bool = False) -> List[Dict]:
    out = []
    for e in engines().values():
        d = e.describe()
        if check_health:
            d["health"] = e.health()
        out.append(d)
    return out
