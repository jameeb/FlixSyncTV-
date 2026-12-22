"""Director AI (inside CreatorOne): Script -> Shot List -> Camera Plan.

Pipeline: Story Intelligence scene + shot breakdown -> creatorone_camera storyboard adapter -> camera planner
(lens, rig, move, per-frame path, composition, edit) -> the planner's own 12 measured checks -> lighting and scene
direction notes. Deterministic and CPU only. The shot descriptions are the script's own text.

Lighting rules below are engineering defaults (genre x time of day), not from the cinematography guide; they are
kept in one table so they can be tuned.
"""
from __future__ import annotations

from typing import Dict, List, Optional

from creatorone_camera.adapters import storyboard_to_scene
from creatorone_camera.evaluate import evaluate
from creatorone_camera.planner import plan_scene
from creatorone_camera.profiles import PROFILES, get_profile

from . import story

LIGHTING = {  # profile -> (style, key/fill ratio, colour temperature, notes)
    "horror": ("low-key, hard single source", "8:1", "cool 4300K, sickly green spill", "keep the frame edges dark"),
    "thriller": ("low-key, motivated practicals", "6:1", "mixed 3200K practicals / 5600K window", "pools of light, faces half lit"),
    "drama": ("naturalistic soft key", "3:1", "warm 3800K", "motivated by windows and lamps"),
    "comedy": ("high-key, soft and even", "2:1", "neutral 5000K", "no deep shadows on faces"),
    "action_superhero": ("high-contrast hard key with rim", "4:1", "teal-orange split", "strong rim to separate heroes"),
    "martial_arts": ("hard top light with haze", "4:1", "neutral 5000K", "haze to show movement in the light"),
    "fantasy_epic": ("golden-hour soft key, volumetric shafts", "3:1", "warm 3200K", "god rays where the set allows"),
    "sci_fi": ("cool practical LEDs, hard edges", "5:1", "cool 6500K with neon accents", "screens and panels as sources"),
    "kaiju": ("scale lighting: big soft sky, hard creature rim", "5:1", "overcast 6000K, fire 2000K accents",
              "light the creature from far sources so it reads as huge"),
    "crime_gangster": ("low-key with sodium streetlight", "6:1", "sodium 2200K / cool shadow fill", "smoke and hard shadows"),
    "tokusatsu": ("bright stage key with coloured rims", "3:1", "neutral with saturated rims", "clean, readable suits"),
    "hybrid_kaiju_anime": ("stylised high-contrast, cel-friendly", "4:1", "saturated palette", "flat shadows that read as cels"),
    "pure_anime": ("cel-style two-tone", "n/a", "palette per scene", "flat shading, strong rim light on action beats"),
}
TOD_ADJUST = {"NIGHT": "night: motivated moonlight/practicals, keep blacks clean",
              "DAWN": "dawn: low warm sun, long shadows, light fog if the scene has it",
              "DUSK": "dusk: blue hour, warm practicals against cool ambience",
              "DAY": "day: sun as hard key, bounce for fill", "MORNING": "morning: soft low sun",
              "EVENING": "evening: warm low key, practicals on"}


def profile_for(genre_profile: Optional[str]) -> str:
    return genre_profile if genre_profile in PROFILES else "drama"


def _lighting(profile_key: str, tod: Optional[str], int_ext: Optional[str]) -> Dict:
    style, ratio, temp, note = LIGHTING.get(profile_key, LIGHTING["drama"])
    t = (tod or "").upper().split()[0] if tod else None
    return {"style": style, "key_fill_ratio": ratio, "color": temp, "note": note,
            "time_of_day": TOD_ADJUST.get(t) if t else None,
            "setting": {"INT": "interior", "EXT": "exterior"}.get((int_ext or "")[:3], None)}


def direct_scene(scene: Dict, profile_key: str, kinds: Optional[Dict[str, str]] = None,
                 heights: Optional[Dict[str, float]] = None) -> Dict:
    kinds = kinds or {}
    heights = heights or {}
    shots = [dict(s) for s in (scene.get("shots") or story.shot_breakdown(scene))]
    for s in shots:  # known non-speaking characters (e.g. a kaiju) named in the action line join that shot
        extra = [n for n in kinds if n.lower() in s["description"].lower() and n not in s.get("characters", [])]
        if extra:
            s["characters"] = list(s.get("characters", [])) + extra
    names = []
    for s in shots:
        for c in s.get("characters", []):
            if c not in names:
                names.append(c)
    if not names:  # an establishing / action scene with no named speaker: use a neutral stand-in subject
        names = ["SUBJECT"]
    chars = [{"id": n, "kind": kinds.get(n, "human"), **({"height": heights[n]} if n in heights else {})} for n in names]
    board = {"title": scene.get("heading"), "genre": profile_key, "characters": chars,
             "shots": [{"id": s["id"], "description": s["description"], "characters": s.get("characters") or [names[0]],
                        **({"duration": s["duration"]} if s.get("duration") else {}),
                        **({"beat": s["beat"]} if s.get("beat") else {})} for s in shots]}
    cam_scene = storyboard_to_scene(board)
    profile = get_profile(profile_key)
    plan = plan_scene(cam_scene, profile)
    ev = evaluate(plan)
    light = _lighting(profile_key, scene.get("time_of_day"), scene.get("int_ext"))
    desc = {s["id"]: s["description"] for s in shots}
    shot_list = []
    for sh in plan.to_dict()["shots"]:
        shot_list.append({
            "shot_id": sh["shot_id"], "source_shot": sh["beat_id"], "description": desc.get(sh["beat_id"], ""),
            "beat": sh["beat_kind"], "subjects": sh.get("subjects"), "duration_s": sh["duration_s"],
            "shot_size": sh["shot_size"], "angle": sh["angle"],
            "lens": {"focal_mm": sh["lens"]["focal_mm"], "f_stop": sh["lens"]["f_stop"], "band": sh["lens"]["band"],
                     "focal_end_mm": sh["lens"]["focal_end_mm"]},
            "camera": {"rig": sh["camera"]["rig"], "move": sh["move"]["name"], "modifiers": sh["move"]["modifiers"],
                       "height_m": sh["camera"]["start_height_m"], "side_of_line": sh["camera"]["side_of_line"]},
            "composition": sh["composition"], "edit": sh["edit"], "lighting": light["style"],
            "why": sh["rationale"], "prompt_camera": sh["prompt_camera"], "segment": sh["segment"],
        })
    return {"scene_id": scene["id"], "heading": scene.get("heading"), "profile": profile_key,
            "lighting": light,
            "direction": {"tone": scene.get("metrics", {}).get("tone"), "act": scene.get("act"),
                          "est_seconds": scene.get("metrics", {}).get("est_seconds"),
                          "coverage": f"{len(shot_list)} shots, {len({s['shot_size'] for s in shot_list})} shot sizes"},
            "shots": shot_list, "plan_hash": plan.plan_hash,
            "checks": {"passed": ev["passed"], "total": ev["total"], "all_pass": ev["all_pass"],
                       "review": ev["magnus_review"]}}


def direct_script(text: str, title: str = "Untitled", profile: Optional[str] = None,
                  kinds: Optional[Dict[str, str]] = None, heights: Optional[Dict[str, float]] = None,
                  scene_ids: Optional[List[str]] = None) -> Dict:
    analysis = story.analyze(text, title)
    key = profile_for(profile or analysis["camera_profile"])
    scenes = [s for s in analysis["scenes"] if not scene_ids or s["id"] in scene_ids]
    directed = [direct_scene(s, key, kinds, heights) for s in scenes]
    return {"schema": "creatorone.director_plan/1", "title": title, "profile": key,
            "genre": analysis["genre"], "scene_count": len(directed),
            "shot_count": sum(len(d["shots"]) for d in directed),
            "checks_passed": sum(d["checks"]["passed"] for d in directed),
            "checks_total": sum(d["checks"]["total"] for d in directed),
            "scenes": directed}
