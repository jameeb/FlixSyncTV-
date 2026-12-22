"""
Character and scene continuity on CPU.

scene_states(mem)          per shot: time span, brightness, warmth (R/B), saturation, captions,
                           objects present, people present
character_records(mem)     per tracked person: when seen, clothing colour (torso pixels),
                           screen side, appearance description (BLIP on the best crop)
continuity_report(mem)     changes between consecutive shots: lighting jumps inside the same
                           setting, a person's clothing colour changing, screen-direction flips,
                           people dropping out of a continuing setting
compare_videos(a, b)       which people in video A are likely the same as in video B (CLIP + DINOv2)

Nothing here claims identity as fact: every match and flag carries a confidence, and
weak evidence is reported as 'uncertain'.
"""

from collections import defaultdict
from typing import Dict, List

import cv2
import numpy as np

from vista.understanding.configuration.config import Config
from vista.understanding.decoding.decode import frames_at
from vista.understanding.embeddings import models
from vista.understanding.memory.store import Memory

COLOURS = {"black": (25, 25, 25), "white": (235, 235, 235), "grey": (128, 128, 128), "red": (190, 40, 40),
           "orange": (230, 130, 40), "yellow": (225, 205, 60), "green": (50, 150, 70), "blue": (45, 80, 180),
           "navy": (25, 35, 80), "purple": (120, 60, 150), "pink": (230, 130, 170), "brown": (120, 80, 45),
           "beige": (205, 185, 150)}


def colour_name(rgb) -> str:
    rgb = np.asarray(rgb, float)
    return min(COLOURS, key=lambda k: float(np.sum((rgb - COLOURS[k]) ** 2)))


def frame_stats(frame: np.ndarray) -> Dict:
    f = frame.astype(np.float32)
    hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV).astype(np.float32)
    return {"brightness": round(float(hsv[..., 2].mean() / 255), 3), "saturation": round(float(hsv[..., 1].mean() / 255), 3),
            "warmth": round(float((f[..., 0].mean() + 1) / (f[..., 2].mean() + 1)), 3),
            "dominant_colour": colour_name(f.reshape(-1, 3).mean(0))}


def _boxes(mem: Memory):
    with mem.conn() as c:
        return c.execute("SELECT object_id, t, x1, y1, x2, y2, score FROM Boxes ORDER BY t").fetchall()


def scene_states(mem: Memory, cfg: Config) -> List[Dict]:
    with mem.conn() as c:
        shots = c.execute("SELECT shot_id, start_sec, end_sec FROM Shots ORDER BY shot_id").fetchall()
    if not shots:
        return []
    video = mem.video()
    frames = frames_at(video["path"], [(a + b) / 2 for _, a, b in shots], cfg.frame_short_side)
    emb = models.clip_images(frames, cfg)
    objs = {o["object_id"]: o for o in mem.objects()}
    present = defaultdict(set)
    for oid, t, *_ in _boxes(mem):
        sid = next((s for s, a, b in shots if a <= t < b), None)
        if sid is not None and oid in objs:
            present[sid].add(oid)
    segs = mem.segments()
    states = []
    for (sid, a, b), fr, e in zip(shots, frames, emb):
        ids = sorted(present[sid])
        states.append({"shot_id": sid, "start_sec": a, "end_sec": b, **frame_stats(fr),
                       "captions": list(dict.fromkeys(s["caption"] for s in segs if s["shot_id"] == sid and s["caption"])),
                       "objects": ids, "people": [i for i in ids if objs[i]["category"] == "person"],
                       "categories": sorted({objs[i]["category"] for i in ids}), "_clip": e})
    return states


def character_records(mem: Memory, cfg: Config, min_appearances: int = 3) -> List[Dict]:
    people = [o for o in mem.objects() if o["category"] == "person" and o["appearances"] >= min_appearances]
    if not people:
        return []
    boxes = defaultdict(list)
    for oid, t, x1, y1, x2, y2, sc in _boxes(mem):
        boxes[oid].append((sc * (x2 - x1) * (y2 - y1), t, x1, y1, x2, y2))
    video = mem.video()
    best = {o["object_id"]: max(boxes[o["object_id"]]) for o in people if boxes[o["object_id"]]}
    frames = frames_at(video["path"], [best[i][1] for i in best], cfg.frame_short_side)
    crops, recs = [], []
    for (oid, (_, t, x1, y1, x2, y2)), fr in zip(best.items(), frames):
        crop = fr[max(0, int(y1)):int(y2), max(0, int(x1)):int(x2)]
        h = crop.shape[0]
        torso = crop[int(h * 0.3):int(h * 0.65)] if h > 10 else crop
        crops.append(crop)
        sides = [((bx1 + bx2) / 2) / max(1, fr.shape[1]) for _, _, bx1, _, bx2, _ in boxes[oid]]
        o = next(p for p in people if p["object_id"] == oid)
        recs.append({"object_id": oid, "first_sec": o["first_sec"], "last_sec": o["last_sec"], "appearances": o["appearances"],
                     "reid_confidence": o["confidence"], "best_frame_sec": round(t, 2),
                     "clothing_colour": colour_name(torso.reshape(-1, 3).mean(0)) if torso.size else None,
                     "screen_side": "left" if np.mean(sides) < 0.4 else "right" if np.mean(sides) > 0.6 else "centre"})
    descs = models.caption(crops, cfg, prompt="a person wearing")
    for r, d in zip(recs, descs):
        r["appearance"] = d
    return recs


def _object_side_by_shot(mem: Memory, shots: List[Dict], width: int) -> Dict:
    out = defaultdict(dict)
    for oid, t, x1, y1, x2, y2, sc in _boxes(mem):
        s = next((x["shot_id"] for x in shots if x["start_sec"] <= t < x["end_sec"]), None)
        if s is not None:
            out[oid].setdefault(s, []).append(((x1 + x2) / 2) / max(1, width))
    return {o: {s: float(np.mean(v)) for s, v in d.items()} for o, d in out.items()}


def continuity_report(mem: Memory, cfg: Config, same_setting: float = 0.88) -> Dict:
    states = scene_states(mem, cfg)
    chars = character_records(mem, cfg)
    width = mem.video().get("width") or 1
    scale = cfg.frame_short_side / min(width, mem.video().get("height") or width)
    side = _object_side_by_shot(mem, states, int(width * min(1.0, scale)))
    issues = []
    for prev, cur in zip(states, states[1:]):
        sim = float(np.dot(prev["_clip"], cur["_clip"]))
        span = [prev["start_sec"], cur["end_sec"]]
        if sim >= same_setting:
            db = abs(cur["brightness"] - prev["brightness"]); dw = abs(cur["warmth"] - prev["warmth"])
            if db > 0.2 or dw > 0.35:
                issues.append({"type": "lighting", "severity": "minor", "time_span": span, "confidence": round(sim, 3),
                               "message": f"Lighting shifts between shots {prev['shot_id']} and {cur['shot_id']} in what looks like the same setting (brightness {prev['brightness']}->{cur['brightness']}, warmth {prev['warmth']}->{cur['warmth']}).",
                               "evidence": {"setting_similarity": round(sim, 3)}})
            gone = set(prev["people"]) - set(cur["people"])
            if gone and cur["people"]:
                issues.append({"type": "continuity", "severity": "info", "time_span": span, "confidence": round(sim, 3),
                               "message": f"Tracked people {sorted(gone)} are not detected after the cut into what looks like the same setting (they may be off-frame or re-ID may have split them).",
                               "evidence": {"setting_similarity": round(sim, 3)}})
        for oid in set(prev["objects"]) & set(cur["objects"]):
            a, b = side.get(oid, {}).get(prev["shot_id"]), side.get(oid, {}).get(cur["shot_id"])
            if a is not None and b is not None and (a - 0.5) * (b - 0.5) < 0 and abs(a - b) > 0.4:
                issues.append({"type": "continuity", "severity": "minor", "time_span": span, "confidence": 0.5,
                               "message": f"Object {oid} switches screen side across the cut ({a:.2f}->{b:.2f} of frame width): check screen direction / the 180-degree line.",
                               "evidence": {"object_id": oid}})
    for s in states:
        s.pop("_clip", None)
    return {"video_id": mem.video_id, "shots": states, "characters": chars, "issues": issues}


def person_embeddings(mem: Memory) -> Dict[int, Dict[str, np.ndarray]]:
    raw = mem.load_json("tracks_raw", {})
    with mem.conn() as c:
        t2o = dict(c.execute("SELECT track_id, object_id FROM Tracks WHERE category='person'").fetchall())
    acc = defaultdict(lambda: {"clip": [], "dino": []})
    for tid, oid in t2o.items():
        for k in ("clip", "dino"):
            v = raw.get(k, {}).get(str(tid))
            if v is not None:
                acc[oid][k].append(np.array(v, np.float32))
    out = {}
    for oid, d in acc.items():
        if d["clip"] and d["dino"]:
            out[oid] = {k: (lambda m: m / max(1e-9, float(np.linalg.norm(m))))(np.mean(d[k], 0)) for k in ("clip", "dino")}
    return out


def compare_videos(a: Memory, b: Memory, threshold: float = 0.55) -> Dict:
    ea, eb = person_embeddings(a), person_embeddings(b)
    matches = []
    for ia, va in ea.items():
        scored = [(0.15 * float(va["clip"] @ vb["clip"]) + 0.85 * float(va["dino"] @ vb["dino"]), ib) for ib, vb in eb.items()]
        if scored:
            s, ib = max(scored)
            matches.append({"a_object": ia, "b_object": ib, "score": round(s, 3),
                            "verdict": "likely same" if s >= threshold + 0.1 else "uncertain" if s >= threshold else "no match"})
    return {"a": a.video_id, "b": b.video_id, "people_a": len(ea), "people_b": len(eb), "matches": sorted(matches, key=lambda m: -m["score"])}
