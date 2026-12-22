"""
Quality control: compare a (generated) video against its SceneSpec and return a QCReport
with issues, measurements and revision hints the generator can act on.

Checks (all CPU):
  duration          actual vs planned
  adherence         CLIP similarity of every 2 s segment to the shot description; weak
                    segments are reported with their timestamps
  characters        reference image (CLIP + DINOv2) or description vs tracked people
  objects           each expected object via open-vocabulary object retrieval
  lighting          planned lighting words vs measured brightness / warmth
  camera            planned movement vs global motion estimated by phase correlation
  continuity        within-shot continuity flags (continuity.continuity_report)
Thresholds are config values with measured defaults; see tests and docs/AUDIT.md.
"""

import os
import sys
from typing import Dict, List, Optional

import cv2
import numpy as np

from vista.schema import Issue, QCReport, SceneSpec  # noqa: E402

from vista.understanding.configuration.config import Config
from vista.understanding.continuity.continuity import continuity_report, frame_stats, person_embeddings
from vista.understanding.decoding.decode import iter_frames
from vista.understanding.embeddings import models
from vista.understanding.memory.store import Memory
from vista.understanding.retrieval.tools import ToolKit

ADHERENCE_LOW = 0.20      # CLIP ViT-B/32 cosine; matched captions usually score ~0.25-0.33
CHARACTER_MATCH = 0.55
DARK_WORDS = ("night", "dark", "dim", "moonlit", "shadow", "noir")
BRIGHT_WORDS = ("day", "daylight", "sunny", "bright", "noon", "midday")


def estimate_camera(path: str, fps: float = 4.0, short_side: int = 256) -> Dict:
    """Global motion from phase correlation between consecutive frames (pixels/sec, normalised)."""
    prev, shifts = None, []
    for _, f in iter_frames(path, fps, short_side):
        g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY).astype(np.float32)
        if prev is not None:
            (dx, dy), resp = cv2.phaseCorrelate(prev, g)
            shifts.append((dx / g.shape[1], dy / g.shape[0], resp))
        prev = g
    if not shifts:
        return {"movement": "unknown"}
    a = np.array(shifts)
    good = a[a[:, 2] > 0.1] if (a[:, 2] > 0.1).sum() >= 2 else a
    mx, my = float(np.median(np.abs(good[:, 0]))) * fps, float(np.median(np.abs(good[:, 1]))) * fps
    move = "static" if max(mx, my) < 0.02 else ("pan" if mx >= my else "tilt")
    return {"movement": move, "horizontal_per_sec": round(mx, 4), "vertical_per_sec": round(my, 4),
            "frames": len(shifts) + 1, "mean_response": round(float(a[:, 2].mean()), 3)}


def _lighting_issue(spec_light: str, measured: Dict) -> Optional[Issue]:
    l = spec_light.lower()
    b = measured["brightness"]
    if any(w in l for w in DARK_WORDS) and b > 0.55:
        return Issue(type="lighting", severity="major", message=f"Planned '{spec_light}' but the shot is bright (mean brightness {b}).", confidence=0.7, evidence=measured)
    if any(w in l for w in BRIGHT_WORDS) and b < 0.25:
        return Issue(type="lighting", severity="major", message=f"Planned '{spec_light}' but the shot is dark (mean brightness {b}).", confidence=0.7, evidence=measured)
    return None


def check(mem: Memory, spec: SceneSpec, cfg: Config, reference_loader=None) -> QCReport:
    kit = ToolKit(mem, cfg)
    video = mem.video()
    issues: List[Issue] = []
    hints: List[str] = []
    meas: Dict = {"duration": video.get("duration")}

    if spec.duration_seconds:
        d = video.get("duration") or 0
        if abs(d - spec.duration_seconds) > 0.5 + 0.1 * spec.duration_seconds:
            issues.append(Issue(type="duration", severity="minor", message=f"Runs {d:.1f}s; planned {spec.duration_seconds:.1f}s."))

    seg_clip = mem.load_array("segment_clip")
    if seg_clip is not None and len(seg_clip):
        s = seg_clip @ models.clip_texts([spec.description], cfg)[0]
        meas["adherence"] = {"mean": round(float(s.mean()), 3), "min": round(float(s.min()), 3), "per_segment": [round(float(x), 3) for x in s]}
        weak = [i for i, x in enumerate(s) if x < ADHERENCE_LOW]
        if weak:
            runs = []  # contiguous stretches of weak segments
            for i in weak:
                if runs and i == runs[-1][-1] + 1:
                    runs[-1].append(i)
                else:
                    runs.append([i])
            spans = [[kit.segs[r[0]]["start_sec"], kit.segs[r[-1]]["end_sec"]] for r in runs]
            sev = "major" if len(weak) > len(s) / 2 else "minor"
            issues.append(Issue(type="adherence", severity=sev, time_span=[spans[0][0], spans[-1][1]],
                                confidence=round(1 - float(s[weak].mean()) / ADHERENCE_LOW, 2),
                                message=f"{len(weak)} of {len(s)} segments match the shot description weakly (CLIP < {ADHERENCE_LOW}): "
                                        + ", ".join(f"{a:.0f}-{b:.0f}s" for a, b in spans) + ".",
                                evidence={"segments": weak, "spans": spans, "captions": [kit.segs[i]["caption"] for i in weak]}))
            for a, b in spans:
                hints.append(f"Regenerate {a:.0f}-{b:.0f}s: footage drifts from '{spec.description[:80]}'.")

    people = person_embeddings(mem)
    for ch in spec.characters:
        if ch.reference is not None and reference_loader is not None:
            img = reference_loader(ch.reference)
            rc, rd = models.clip_images([img], cfg)[0], models.dino_images([img], cfg)[0]
            scored = sorted(((0.15 * float(rc @ v["clip"]) + 0.85 * float(rd @ v["dino"]), oid) for oid, v in people.items()), reverse=True)
            best = scored[0] if scored else (0.0, None)
            meas.setdefault("characters", {})[ch.character_id] = {"best_object": best[1], "score": round(best[0], 3)}
            if best[0] < CHARACTER_MATCH:
                issues.append(Issue(type="character_missing", severity="major", confidence=round(1 - best[0], 2),
                                    message=f"{ch.name or ch.character_id} (reference image) not found among tracked people (best {best[0]:.2f}).",
                                    evidence={"character_id": ch.character_id}))
                hints.append(f"Attach {ch.name or ch.character_id}'s reference image to the generation.")
        elif ch.description:
            hits = kit.open_vocabulary_object_retrieval(ch.description)
            meas.setdefault("characters", {})[ch.character_id] = {"matches": [h["object_id"] for h in hits[:5]]}
            if not hits:
                issues.append(Issue(type="character_missing", severity="minor", confidence=0.5,
                                    message=f"No tracked object matches '{ch.description}'.", evidence={"character_id": ch.character_id}))

    for obj in spec.objects:
        hits = kit.open_vocabulary_object_retrieval(obj)
        seg_hits = kit.segment_localization(obj, k=1)
        meas.setdefault("objects", {})[obj] = {"tracked": [h["object_id"] for h in hits[:5]], "best_segment": seg_hits[0] if seg_hits else None}
        if not hits and (not seg_hits or obj.lower() not in (seg_hits[0]["caption"] or "").lower()):
            issues.append(Issue(type="object_missing", severity="minor", confidence=0.5,
                                message=f"'{obj}' was not found by the detector, object retrieval or captions.", evidence={"object": obj}))

    rep = continuity_report(mem, cfg)
    if rep["shots"]:
        lit = {k: round(float(np.mean([s[k] for s in rep["shots"]])), 3) for k in ("brightness", "warmth", "saturation")}
        meas["lighting"] = lit
        if spec.environment.lighting:
            li = _lighting_issue(spec.environment.lighting, lit)
            if li:
                issues.append(li); hints.append(f"Prompt the lighting explicitly: '{spec.environment.lighting}'.")
    for i in rep["issues"]:
        issues.append(Issue(**i))
    meas["continuity"] = {"shots": len(rep["shots"]), "characters": rep["characters"]}

    if spec.camera_movement:
        cam = estimate_camera(video["path"])
        meas["camera"] = cam
        want = spec.camera_movement.lower()
        moving = cam["movement"] in ("pan", "tilt")
        if (want == "static" and moving) or (want in ("pan", "tilt", "tracking", "dolly", "truck") and cam["movement"] == "static"):
            issues.append(Issue(type="camera", severity="minor", confidence=0.6, evidence=cam,
                                message=f"Planned camera '{spec.camera_movement}', measured '{cam['movement']}'."))

    passed = not any(i.severity == "major" for i in issues)
    return QCReport(project_id=spec.project_id, scene_id=spec.scene_id, shot_id=spec.shot_id, video_id=mem.video_id,
                    passed=passed, issues=issues, measurements=meas, revision_hints=hints)
