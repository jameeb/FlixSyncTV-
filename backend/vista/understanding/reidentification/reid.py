"""
Object re-identification: a port of the original reid.py algorithm.

Two tracks can be the same object only if they never appear in the same frame (hard
constraint). Otherwise score = w_clip * sigmoid(slope*(cos_clip - x0)) + w_dino * cos_dino,
and a track joins a group only if it scores >= join_min with every member and >=
join_strong with at least one (original: 0.5 and 0.62, weights 0.15 / 0.85).

Change from the original: DINOv2 ViT-g/14 (1.1B params) -> DINOv2-small (22M) on CPU.
Small-model cosine values sit lower, so the thresholds are config values and every
merge keeps its score as a confidence, so uncertain matches are visible, not hidden.
"""

from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Set

import numpy as np


@dataclass
class ReIDParams:
    w_clip: float = 0.15
    w_dino: float = 0.85
    clip_x0: float = 0.925
    clip_slope: float = 20.0
    join_min: float = 0.45
    join_strong: float = 0.58


def reidentify(track_frames: Dict[int, Set[int]], clip_emb: Dict[int, np.ndarray], dino_emb: Dict[int, np.ndarray],
               first_seen: Dict[int, int], p: ReIDParams = ReIDParams()):
    """Returns (tid2uid, uid2tids, merge_confidence[tid]); confidence is None for a track that started its own object."""
    def score(a, b):
        if track_frames[a] & track_frames[b]:
            return 0.0
        if a not in clip_emb or b not in clip_emb or a not in dino_emb or b not in dino_emb:
            return 0.0
        cc = float(np.dot(clip_emb[a], clip_emb[b]))
        dc = float(np.dot(dino_emb[a], dino_emb[b]))
        return p.w_clip / (1 + np.exp(-p.clip_slope * (cc - p.clip_x0))) + p.w_dino * dc

    uid2tids: Dict[int, List[int]] = defaultdict(list)
    tid2uid: Dict[int, int] = {}
    conf: Dict[int, float] = {}
    for tid in sorted(track_frames, key=lambda t: first_seen.get(t, 0)):
        best_uid, best = None, 0.0
        for uid, members in uid2tids.items():
            s = [score(tid, m) for m in members]
            if min(s) >= p.join_min and max(s) >= p.join_strong and max(s) > best:
                best_uid, best = uid, max(s)
        if best_uid is None:
            best_uid = len(uid2tids)
            conf[tid] = None  # started its own object: no merge, so no merge confidence
        else:
            conf[tid] = round(best, 3)
        uid2tids[best_uid].append(tid)
        tid2uid[tid] = best_uid
    return tid2uid, dict(uid2tids), conf
