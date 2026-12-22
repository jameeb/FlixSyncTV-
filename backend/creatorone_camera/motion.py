"""Bridge from a planned camera path to the v5b motion-strength value: render the grey-box previz on CPU and
measure it with v5b's own Farneback meter (imported read-only, same settings), so camera paths, training clips
and generated clips are on one scale. The normalised value needs the training set's motion_stats.json."""
from __future__ import annotations

import importlib.util
import os
from typing import Dict, Optional

from .render import render_path, scene_boxes

DEFAULT_V5B = "/mnt/project-files/creatorone-video-model/v5b/motion_strength.py"


def load_v5b(path: Optional[str] = None):
    path = path or os.environ.get("CREATORONE_V5B_MOTION", DEFAULT_V5B)
    spec = importlib.util.spec_from_file_location("v5b_motion_strength", path)
    mod = importlib.util.module_from_spec(spec)
    import sys
    sys.modules[spec.name] = mod  # dataclasses in the module need it registered
    spec.loader.exec_module(mod)
    return mod


def previz_motion(path, scene: Dict, subject_index: int = 0, moving: bool = False, stats_json: Optional[str] = None,
                  v5b=None, boxes=None) -> Dict:
    v5b = v5b or load_v5b()
    big = max(float(s["height"]) for s in scene["subjects"].values())
    frames = render_path(path, boxes or scene_boxes(scene), 256, 144, 1.0 if big <= 3 else 8.0,
                         path.subject_base if moving else None, subject_index)
    px = v5b.flow_px_per_frame(frames, stride=1, analysis_width=v5b.DEFAULT_ANALYSIS_WIDTH)
    out = {"px_per_frame": px, "analysis_width": v5b.DEFAULT_ANALYSIS_WIDTH, "farneback": v5b.FARNEBACK,
           "motion_strength": None, "note": "normalise with the TRAINING set's motion_stats.json"}
    if stats_json:
        st = v5b.MotionStats.load(stats_json)
        out["motion_strength"] = v5b.normalize(px, st.ref_px, st.max_strength)
        out["note"] = f"normalised with {os.path.basename(stats_json)} (ref_px={st.ref_px:.4f})"
    return out
