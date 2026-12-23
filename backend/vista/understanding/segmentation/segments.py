"""
Segmentation: the original's fixed 2-second segments (each gets a caption and an ID,
which the reasoning prompts depend on) plus real shot boundaries (cuts) detected on
CPU from HSV-histogram change, so scenes and continuity can follow actual edits.
"""

from dataclasses import dataclass
from typing import List, Sequence, Tuple

import cv2
import numpy as np


@dataclass
class Segment:
    segment_id: int
    start: float
    end: float
    shot_id: int = 0


def fixed_segments(duration: float, seconds: float = 2.0) -> List[Segment]:
    n = max(1, int(duration // seconds))
    segs = [Segment(i, i * seconds, (i + 1) * seconds) for i in range(n)]
    if duration - n * seconds > 0.5:  # keep a meaningful tail (the original dropped it)
        segs.append(Segment(n, n * seconds, duration))
    return segs


def split_at(segs: List[Segment], cuts: Sequence[float]) -> List[Segment]:
    """No segment crosses a hard cut: a description that mixes two shots is wrong about both."""
    out = []
    for s in segs:
        e = [s.start] + [c for c in cuts if s.start < c < s.end] + [s.end]
        out += [Segment(0, a, b) for a, b in zip(e, e[1:])]
    for i, s in enumerate(out): s.segment_id = i
    return out


def hsv_hist(frame: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
    h = cv2.calcHist([hsv], [0, 1, 2], None, [16, 8, 8], [0, 180, 0, 256, 0, 256]).flatten()
    return h / max(1e-9, h.sum())


def detect_shots(times: Sequence[float], hists: Sequence[np.ndarray], threshold: float = 0.45,
                 min_shot: float = 0.5) -> List[Tuple[float, float]]:
    """Cuts where the Bhattacharyya distance between consecutive frames' histograms jumps.
    Returns [(start, end)] shots. Thresholds are tunable; measured in tests on synthetic cuts."""
    if not times:
        return []
    cuts = [times[0]]
    for i in range(1, len(hists)):
        d = cv2.compareHist(hists[i - 1].astype(np.float32), hists[i].astype(np.float32), cv2.HISTCMP_BHATTACHARYYA)
        if d > threshold and times[i] - cuts[-1] >= min_shot:
            cuts.append(times[i])
    step = (times[1] - times[0]) if len(times) > 1 else 0.0
    end = times[-1] + step
    return [(a, b) for a, b in zip(cuts, cuts[1:] + [end])]


def assign_shots(segments: List[Segment], shots: List[Tuple[float, float]]) -> List[Segment]:
    for s in segments:
        mid = (s.start + s.end) / 2
        s.shot_id = next((i for i, (a, b) in enumerate(shots) if a <= mid < b), max(0, len(shots) - 1))
    return segments


def exact_cuts(path: str, info=None) -> List[float]:
    """Times of hard cuts, from every frame at thumbnail size. Colour alone misses a cut between two rooms with the same palette."""
    from vista.understanding.decoding.decode import iter_frames, probe
    info = info or probe(path); prev, d, ts = None, [], []
    for t, f in iter_frames(path, info.fps or 24, 48, info=info):
        g = cv2.GaussianBlur(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (0, 0), 1).astype(np.float32) / 255
        if prev is not None: d.append(float(np.abs(g - prev).mean())); ts.append(t)
        prev = g
    d = np.array(d); out = []
    for i, x in enumerate(d):
        near = np.r_[d[max(0, i - 12):i], d[i + 1:i + 13]]
        if x > .05 and len(near) and x > 4 * np.median(near) + .02 and x >= near.max() and (not out or ts[i] - out[-1] > .25): out.append(ts[i])
    return out
