"""One place that holds the learning store, the inspector per C1 version, the reward model and the loop.

Folders (env):
  C1_SELF_DIR        learning store (learning.db + images/), reward.json, bench/ results
  C1_INSPECTOR_DIR   inspector files; looked up per model: <dir>/<version>/, then <dir>/res<resolution>/, then <dir>/
                     each holds calibration.json (real-picture statistics) and critic.pt (C1-Critic).
A new C1 version at a new size (v0.3 = 256 px) needs its own calibration + critic (python -m cvision.selfeval.setup).
"""
from __future__ import annotations

import hashlib
import os
import threading
from typing import Dict, Optional

from .inspector import Inspector
from .store import Store

_lock = threading.Lock()
_store: Optional[Store] = None
_inspectors: Dict[str, Inspector] = {}
_reward = {"mtime": None, "model": None}


def self_dir() -> str:
    return os.environ.get("C1_SELF_DIR") or os.environ.get("CVISION_SELF_DIR") or "/tmp/c1_self"


def inspector_root() -> str:
    return os.environ.get("C1_INSPECTOR_DIR") or os.path.join(self_dir(), "inspector")


def store() -> Store:
    global _store
    with _lock:
        if _store is None:
            _store = Store(self_dir())
        return _store


def inspector_dir_for(model) -> str:
    root = inspector_root()
    v = (model.card or {}).get("version") or ""
    for d in (os.path.join(root, v), os.path.join(root, f"res{model.res}"), root):
        if os.path.exists(os.path.join(d, "calibration.json")):
            return d
    return root


def inspector(model, owner: str = "") -> Inspector:
    d = inspector_dir_for(model)
    key = f"{d}|{(model.card or {}).get('version')}"
    with _lock:
        if key not in _inspectors:
            _inspectors[key] = Inspector.from_dir(d, model=model)
        base = _inspectors[key]
    if owner:
        w = store().weights(owner)
        if w:
            ins = Inspector(base.cal, base.critic, base.eye, base.detectors, w)
            return ins
    return base


def reward_model():
    p = os.path.join(self_dir(), "reward.json")
    if not os.path.exists(p):
        return None
    mt = os.path.getmtime(p)
    if _reward["mtime"] != mt:
        from .reward import RewardModel
        _reward["model"], _reward["mtime"] = RewardModel.load(p), mt
    return _reward["model"]


def checkpoint_sha(model) -> str:
    files = (model.card or {}).get("files") or {}
    s = files.get("denoiser.pt") or ""
    return s[:16] if s else hashlib.sha256(str(model.card).encode()).hexdigest()[:16]
