"""
CPU multi-object tracker in the ByteTrack style (Zhang et al. 2022), the tracker the
original used through ultralytics (tracker="bytetrack.yaml"). Pure numpy + scipy:

  1. match high-score detections to live tracks by IoU (Hungarian), with a constant-
     velocity prediction of each track's box
  2. match the leftover low-score detections to the still-unmatched tracks
  3. start new tracks from unmatched high-score detections; drop tracks lost too long
Tracks only match detections of the same category.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Tuple

import numpy as np
from scipy.optimize import linear_sum_assignment


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if len(a) == 0 or len(b) == 0:
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda r: (r[:, 2] - r[:, 0]) * (r[:, 3] - r[:, 1])
    return inter / np.clip(area(a)[:, None] + area(b)[None, :] - inter, 1e-9, None)


@dataclass
class Track:
    track_id: int
    box: np.ndarray
    category: str
    score: float
    velocity: np.ndarray = field(default_factory=lambda: np.zeros(4))
    lost: int = 0
    hits: int = 1

    def predict(self) -> np.ndarray:
        return self.box + self.velocity

    def update(self, box: np.ndarray, score: float):
        self.velocity = 0.5 * self.velocity + 0.5 * (box - self.box)
        self.box, self.score, self.lost = box, score, 0
        self.hits += 1


class ByteTracker:
    def __init__(self, high: float = 0.6, low: float = 0.3, match_iou: float = 0.3, max_lost: int = 10):
        self.high, self.low, self.match_iou, self.max_lost = high, low, match_iou, max_lost
        self.tracks: List[Track] = []
        self.next_id = 0

    def _match(self, tracks: List[Track], boxes, cats) -> Tuple[List[Tuple[int, int]], List[int], List[int]]:
        if not tracks or not len(boxes):
            return [], list(range(len(tracks))), list(range(len(boxes)))
        cost = 1 - iou(np.stack([t.predict() for t in tracks]), boxes)
        for i, t in enumerate(tracks):
            for j, c in enumerate(cats):
                if t.category != c:
                    cost[i, j] = 1.0
        r, c = linear_sum_assignment(cost)
        pairs = [(i, j) for i, j in zip(r, c) if cost[i, j] <= 1 - self.match_iou]
        mi, mj = {i for i, _ in pairs}, {j for _, j in pairs}
        return pairs, [i for i in range(len(tracks)) if i not in mi], [j for j in range(len(boxes)) if j not in mj]

    def update(self, boxes: np.ndarray, scores: np.ndarray, cats: List[str]) -> Dict[int, Tuple[str, np.ndarray, float]]:
        boxes = np.asarray(boxes, np.float32).reshape(-1, 4)
        hi = [k for k in range(len(boxes)) if scores[k] >= self.high]
        lo = [k for k in range(len(boxes)) if self.low <= scores[k] < self.high]
        pairs, un_t, un_hi = self._match(self.tracks, boxes[hi], [cats[k] for k in hi])
        for i, j in pairs:
            k = hi[j]; self.tracks[i].update(boxes[k], float(scores[k]))
        rest = [self.tracks[i] for i in un_t]
        pairs2, un_t2, _ = self._match(rest, boxes[lo], [cats[k] for k in lo])
        for i, j in pairs2:
            k = lo[j]; rest[i].update(boxes[k], float(scores[k]))
        for i in un_t2:
            rest[i].lost += 1
        for j in un_hi:
            k = hi[j]
            self.tracks.append(Track(self.next_id, boxes[k], cats[k], float(scores[k]))); self.next_id += 1
        self.tracks = [t for t in self.tracks if t.lost <= self.max_lost]
        return {t.track_id: (t.category, t.box.copy(), t.score) for t in self.tracks if t.lost == 0}
