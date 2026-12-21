"""Connections to the rest of CreatorOne:
- S.A.C.A.R.R.: SceneGraph in -> camera elements + audit out; nothing is emitted unless validation passes.
- ViMax / VideoAgent: storyboard JSON (script beats) -> scene -> shot list with camera instructions.
- CreatorOne Video Model: per-shot camera conditioning + v5b motion value (runtime packet 'camera' block).
- 3D Studio V3 / Previz Recorder: Three.js AnimationClip JSON per shot.
- Cinema Studios: previz clips + CMX3600 EDL (OpenShot EDL importer format) + plan JSON.
- MAGNUS B.O.C.E.: the evaluation's review lines (6/10 and up only).
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from typing import Dict, List, Optional

import numpy as np

from .evaluate import EVAL_VERSION, evaluate
from .export import blender_script, conditioning, edl, path_to_json, threejs_clip
from .planner import VERSION, plan_scene
from .profiles import get_profile

# ----------------------------------------------------------------------------- S.A.C.A.R.R.
INTENT_GENRE = {"action": "action_superhero", "narrative": "drama", "dialogue": "drama", "emotional": "drama",
                "horror": "horror", "comedy": "comedy", "fantasy": "fantasy_epic", "scifi": "sci_fi",
                "anime": "pure_anime"}
INTENT_BEATS = {"action": ["establish", "action", "impact", "reaction"], "dialogue": ["establish", "dialogue", "dialogue", "emotional"],
                "narrative": ["establish", "dialogue", "emotional"], "emotional": ["establish", "emotional", "reaction"],
                "horror": ["establish", "tension", "scare"], "comedy": ["dialogue", "comedy", "reaction"]}


def _graph_dict(graph) -> Dict:
    if hasattr(graph, "model_dump"):
        return graph.model_dump(mode="json")
    return copy.deepcopy(graph)


def scene_from_scene_graph(graph, genre: Optional[str] = None) -> Dict:
    """Build a camera scene from a S.A.C.A.R.R. SceneGraph. Characters may carry position/height/kind in their
    properties; keyframes may carry beats ({"beat": kind, "subject": id, "duration": s}). Missing geometry gets
    neutral defaults (people 1.6 m apart), which the result reports."""
    g = _graph_dict(graph)
    intent = str(g.get("intent_category", "narrative"))
    genre = genre or INTENT_GENRE.get(intent, "drama")
    chars = [e for e in g.get("elements", []) if e.get("element_type") == "character"]
    subjects, defaults = {}, []
    for i, e in enumerate(chars or [{"element_id": "subject", "properties": {}}]):
        pr = e.get("properties", {})
        sid = str(pr.get("id") or e.get("element_id") or f"c{i}")
        kind = pr.get("kind", "human")
        h = float(pr.get("height", 100.0 if kind == "kaiju" else 1.8))
        if "position" not in pr:
            defaults.append(sid)
        subjects[sid] = {"pos": pr.get("position", [i * (150.0 if kind == "kaiju" else 1.6), 0, 0]), "height": h,
                         "kind": kind, "heading_deg": pr.get("heading_deg", 0 if i == 0 else 180)}
    ids = list(subjects)
    fg = [{"id": e.get("element_id"), "pos": e["properties"]["position"], "height": float(e["properties"].get("height", 1.8))}
          for e in g.get("elements", []) if e.get("element_type") == "prop" and "position" in e.get("properties", {})]
    beats = []
    kfs = [k for k in g.get("keyframes", []) if "beat" in k]
    if kfs:
        for j, k in enumerate(kfs):
            b = {"id": k.get("id", f"g{j + 1:02d}"), "kind": k["beat"], "duration": k.get("duration")}
            subj = k.get("subjects") or [k.get("subject", ids[0])]
            b["subjects" if len(subj) > 1 else "subject"] = subj if len(subj) > 1 else subj[0]
            for opt in ("impact_at", "move_to", "intensity", "continuous_with_next"):
                if opt in k:
                    b[opt] = k[opt]
            beats.append({x: y for x, y in b.items() if y is not None})
    else:
        kinds = INTENT_BEATS.get(intent, INTENT_BEATS["narrative"])
        d = float(g.get("duration_seconds", 10.0)) / len(kinds)
        for j, kd in enumerate(kinds):
            b = {"id": f"g{j + 1:02d}", "kind": kd, "duration": round(d, 3)}
            if kd in ("dialogue", "action", "impact", "fight") and len(ids) > 1:
                b["subjects"] = ids[:2]
            else:
                b["subject"] = ids[0]
            beats.append(b)
    return {"title": g.get("graph_id", "scene_graph"), "genre": genre, "fps": 24, "subjects": subjects,
            "foreground": fg, "beats": beats, "_defaults_used_for": defaults}


def sacarr_plan(graph, genre: Optional[str] = None, max_attempts: int = 3) -> Dict:
    """S.A.C.A.R.R. stage. Structure: needs a SceneGraph. Authority: cameras belong to the 'blender' domain
    (OpenClaw DOMAIN_OWNERSHIP); this stage writes only camera elements. Constraint: the evaluation must pass
    before any camera element is released. Audit: hashes + every attempt logged. Reproducibility: deterministic
    plan hash. Resilience: fail-soft re-plans that avoid the failing moves, then blocks with reasons."""
    g = _graph_dict(graph)
    scene = scene_from_scene_graph(g, genre)
    defaults = scene.pop("_defaults_used_for")
    audit = []
    attempt_scene = copy.deepcopy(scene)
    for attempt in range(1, max_attempts + 1):
        plan = plan_scene(attempt_scene)
        rep = evaluate(plan)
        audit.append({"attempt": attempt, "plan_hash": plan.plan_hash, "passed": rep["passed"], "total": rep["total"],
                      "failed": [k for k, v in rep["checks"].items() if not v["pass"]]})
        if rep["all_pass"]:
            break
        # resilience: avoid the moves on shots that failed, then retry
        bad = {f.split(":")[0] for v in rep["checks"].values() for f in v["failures"]}
        for s in plan.shots:
            if s["shot_id"] in bad:
                for b in attempt_scene["beats"]:
                    if b["id"] == s["beat_id"]:
                        b.setdefault("avoid_moves", []).append(s["move"]["name"])
    status = "released" if rep["all_pass"] else "blocked"
    cams = []
    if status == "released":
        char_ids = {e.get("element_id") for e in g.get("elements", []) if e.get("element_type") == "character"}
        for s, p in zip(plan.shots, plan.paths):
            cams.append({"element_id": f"cam_{s['shot_id']}", "element_type": "camera",
                         "properties": {"shot_id": s["shot_id"], "plan_hash": plan.plan_hash, "beat_kind": s["beat_kind"],
                                        "move": s["move"]["name"], "lens_mm": s["lens"]["focal_mm"],
                                        "shot_size": s["shot_size"], "duration_s": s["duration_s"],
                                        "prompt_camera": s["prompt_camera"], "camera_path": path_to_json(p, s["shot_id"])},
                         "dependencies": sorted(char_ids & set(s["subjects"]))})
    return {"status": status, "domain": "blender (cameras)", "camera_elements": cams,
            "audit": {"stage": "creatorone_camera", "version": VERSION, "eval_version": EVAL_VERSION,
                      "graph_input_hash": g.get("input_hash", ""), "scene_input_hash": plan.input_hash,
                      "plan_hash": plan.plan_hash, "attempts": audit, "defaults_used_for": defaults,
                      "magnus_review": rep["magnus_review"]},
            "plan": plan}


# ----------------------------------------------------------------------------- ViMax / VideoAgent storyboard
BEAT_WORDS = [  # first match wins; plain keyword rules, deterministic
    ("geography", ["aerial view", "aerial shot", "map of", "skyline", "overhead view of the city"]),
    ("establish", ["establishing", "exterior", "wide view of", "dawn over", "night over", "we see the"]),
    ("power_up", ["transform", "power up", "powers up", "henshin", "charges up", "aura"]),
    ("impact", ["hits", "lands a", "slams", "smashes into", "strikes", "punch connects", "impact", "crashes into"]),
    ("fight", ["fight", "battle", "grapple", "clash", "duel", "trade blows", "wrestle"]),
    ("destruction", ["collapse", "crumbl", "debris", "explodes", "explosion", "destroy", "topples"]),
    ("chase", ["chase", "flees", "pursu", "runs from", "sprints"]),
    ("scale_reveal", ["towers over", "looms", "rises from", "emerges", "reveal", "dwarfs"]),
    ("hero_pose", ["roars", "stands tall", "pose", "faces the camera", "defiant"]),
    ("scare", ["jump scare", "suddenly appears", "screams", "lunges at the camera"]),
    ("comedy", ["joke", "laughs", "awkward", "pratfall", "deadpan"]),
    ("psychological", ["paranoi", "realizes", "realises", "breakdown", "unravel", "vertigo"]),
    ("emotional", ["tears", "cries", "grief", "whispers", "embrace", "heartbroken"]),
    ("tension", ["creeps", "waits", "silence", "tense", "stalks", "slowly approaches"]),
    ("reaction", ["reacts", "stares", "shocked", "stunned"]),
    ("dialogue", ["says", "asks", "tells", "replies", "argue", '"']),
]


def classify_beat(text: str, n_characters: int = 1) -> str:
    t = text.lower()
    for kind, words in BEAT_WORDS:
        if any(w in t for w in words):
            return kind
    return "dialogue" if n_characters > 1 else "tension"


def storyboard_to_scene(sb: Dict) -> Dict:
    """Storyboard JSON (ViMax / VideoAgent / Creative Team shot list) -> camera scene.
    {"title", "genre", "characters": [{"id", "kind", "height", "position"?}], "foreground": [...],
     "shots": [{"id", "description", "characters": [...], "duration", "beat"?}]}
    Only what the storyboard gives is used: no characters, extras or props are added."""
    chars = sb.get("characters", [])
    subjects = {}
    for i, c in enumerate(chars):
        kind = c.get("kind", "human")
        subjects[c["id"]] = {"pos": c.get("position", [i * (150.0 if kind == "kaiju" else 1.6), 0, 0]),
                             "height": float(c.get("height", 100.0 if kind == "kaiju" else 1.8)), "kind": kind,
                             "heading_deg": c.get("heading_deg", 0 if i == 0 else 180)}
    beats = []
    for j, s in enumerate(sb["shots"]):
        who = [w for w in s.get("characters", []) if w in subjects] or [next(iter(subjects))]
        kind = s.get("beat") or classify_beat(s.get("description", ""), len(who))
        b = {"id": str(s.get("id", f"s{j + 1:02d}")), "kind": kind, "note": s.get("description", "")}
        if s.get("duration"):
            b["duration"] = float(s["duration"])
        for opt in ("impact_at", "move_to", "intensity", "continuous_with_next", "prefer_move"):
            if opt in s:
                b[opt] = s[opt]
        if len(who) > 1:
            b["subjects"] = who[:2]
        else:
            b["subject"] = who[0]
        beats.append(b)
    return {"title": sb.get("title", "storyboard"), "genre": sb.get("genre", "drama"), "fps": sb.get("fps", 24),
            "max_clip_s": sb.get("max_clip_s"), "subjects": subjects, "foreground": sb.get("foreground", []),
            "beats": beats}


def runtime_camera_block(shot: Dict, path, motion: Optional[Dict] = None) -> Dict:
    """Block for the runtime-standards generator packet (packet['camera']). The generator contract stays the same;
    a model that does not read it ignores it."""
    return {"schema": "creatorone.packet_camera/1", "shot_id": shot["shot_id"], "prompt_camera": shot["prompt_camera"],
            "move": shot["move"]["name"], "lens_mm": [shot["lens"]["focal_start_mm"], shot["lens"]["focal_end_mm"]],
            "shot_size": shot["shot_size"], "timing": shot["timing"], "physical": shot["move"]["physical"],
            "conditioning": conditioning(path), "motion": motion or {}}


# ----------------------------------------------------------------------------- package for Studio / Cinema Studios
def write_package(plan, out_dir: str, render: bool = True, width: int = 320, height: int = 180) -> Dict:
    """Write everything the other systems read: plan.json, evaluation.json, per-shot camera path / Three.js clip /
    Blender script / conditioning, previz mp4s and an EDL for Cinema Studios."""
    os.makedirs(out_dir, exist_ok=True)
    rep = evaluate(plan)
    shots_dir = os.path.join(out_dir, "shots")
    os.makedirs(shots_dir, exist_ok=True)
    clips = []
    if render:
        from .render import render_plan
        render_plan(plan, os.path.join(out_dir, "previz"), width, height, npy=False)
    for s, p in zip(plan.shots, plan.paths):
        base = os.path.join(shots_dir, s["shot_id"])
        json.dump(path_to_json(p, s["shot_id"]), open(base + ".camera_path.json", "w"))
        json.dump(threejs_clip(p, s["shot_id"]), open(base + ".threejs_clip.json", "w"))
        json.dump(conditioning(p), open(base + ".conditioning.json", "w"))
        json.dump(runtime_camera_block(s, p), open(base + ".packet_camera.json", "w"))
        open(base + ".blender.py", "w").write(blender_script(p, "Cam_" + s["shot_id"].replace(".", "_")))
        clips.append(f"previz/{s['shot_id']}.mp4")
    open(os.path.join(out_dir, "cinema_studios.edl"), "w").write(
        edl(plan.shots, clips, plan.scene.get("title", "CreatorOne"), int(round(plan.scene.get("fps", 24)))))
    json.dump(plan.to_dict(), open(os.path.join(out_dir, "plan.json"), "w"), indent=1)
    json.dump({k: v for k, v in rep.items()}, open(os.path.join(out_dir, "evaluation.json"), "w"), indent=1,
              default=str)
    return {"out_dir": out_dir, "shots": len(plan.shots), "all_pass": rep["all_pass"], "magnus_review": rep["magnus_review"]}
