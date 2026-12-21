"""Tests for the CreatorOne camera system. Run: python3 tests/test_camera.py [results.json]
Positive: every test scene plans and passes all 12 checks. Negative controls: deliberately broken plans must
fail the check meant to catch them. Plus determinism, lens maths and export round trips."""
import copy
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                       # project-files layout
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))  # FlixSyncTV backend/tests/creatorone_camera
sys.path.insert(0, HERE)

from creatorone_camera import lens as L  # noqa: E402
from creatorone_camera.evaluate import evaluate, project  # noqa: E402
from creatorone_camera.export import conditioning, path_to_json, threejs_clip  # noqa: E402
from creatorone_camera.moves import MOVES, MoveContext, build_move  # noqa: E402
from creatorone_camera.planner import plan_scene  # noqa: E402
from creatorone_camera.profiles import PROFILES  # noqa: E402
from scenarios import SCENES  # noqa: E402

RESULTS = []


def case(fn):
    def run():
        t = time.time()
        try:
            detail = fn()
            RESULTS.append({"test": fn.__name__, "pass": True, "detail": detail, "s": round(time.time() - t, 3)})
        except AssertionError as e:
            RESULTS.append({"test": fn.__name__, "pass": False, "detail": str(e), "s": round(time.time() - t, 3)})
    run.__name__ = fn.__name__
    return run


def _plan(name):
    return plan_scene(copy.deepcopy(SCENES[name]))


def _fails(rep, check):
    return not rep["checks"][check]["pass"]


# ----------------------------------------------------------------------------------------- positive
@case
def test_all_scenes_pass():
    out = {}
    for k in SCENES:
        r = evaluate(_plan(k))
        out[k] = f"{r['passed']}/{r['total']}"
        assert r["all_pass"], f"{k}: " + json.dumps({c: v["failures"] for c, v in r["checks"].items() if not v["pass"]})
    return out


@case
def test_every_profile_covered():
    used = {SCENES[k]["genre"] for k in SCENES}
    missing = set(PROFILES) - used
    assert not missing, missing
    return sorted(used)


@case
def test_deterministic():
    a, b = _plan("kaiju"), _plan("kaiju")
    assert a.plan_hash == b.plan_hash and a.input_hash == b.input_hash
    c = copy.deepcopy(SCENES["kaiju"])
    c["beats"][1]["duration"] = 7
    assert plan_scene(c).plan_hash != a.plan_hash
    return a.plan_hash[:16]


@case
def test_lens_maths():
    s = L.SENSORS["full_frame_16x9"]
    h, v = L.fov_deg(35, s)
    # Previz Recorder convention: vfov = 2*atan(10.125/f)
    assert abs(v - 2 * math.degrees(math.atan(10.125 / 35))) < 1e-9
    d = L.distance_for_frame_height(2.25, 50, s)
    assert abs(L.projected_fraction(2.25, d, 50, s) - 1.0) < 1e-9
    dof = L.depth_of_field(50, 2.8, 3.0, s)
    assert dof["near_m"] < 3.0 < dof["far_m"]
    # same framing, longer lens -> camera further away -> more compression (position, not focal, drives perspective)
    a = L.choose_lens(24, "MS", 1.8, background_gap_m=10)
    b = L.choose_lens(135, "MS", 1.8, background_gap_m=10)
    assert b.distance_m > 5 * a.distance_m and b.compression > a.compression
    return {"35mm_vfov": round(v, 3), "24mm_MS_m": round(a.distance_m, 2), "135mm_MS_m": round(b.distance_m, 2),
            "compression_24": round(a.compression, 3), "compression_135": round(b.compression, 3)}


@case
def test_dolly_zoom_keeps_subject_size():
    n = 72
    subj = np.tile([0, 1.2, 0], (n, 1)).astype(float)
    p = build_move("dolly_zoom", MoveContext(24, n, np.array([0, 1.2, -6.0]), subj, 1.8, 85, params={"amount": 0.4}))
    s = L.SENSORS[p.sensor]
    d = np.linalg.norm(p.pos - subj, axis=1)
    frac = 1.8 / (d * s.height_mm / p.focal_mm)
    assert frac.max() / frac.min() - 1 < 1e-6, frac
    return {"focal_mm": [round(p.focal_mm[0], 1), round(p.focal_mm[-1], 1)], "size_change": float(frac.max() / frac.min() - 1)}


@case
def test_all_moves_build():
    n = 48
    subj = np.tile([0, 0.9, 0], (n, 1)).astype(float)
    for name in MOVES:
        p = build_move(name, MoveContext(24, n, np.array([0, 1.6, -5.0]), subj, 1.8, 35, seed=3))
        assert np.isfinite(p.quaternions()).all() and np.isfinite(p.world_to_camera()).all(), name
    return len(MOVES)


@case
def test_kaiju_rules_in_plan():
    p = _plan("kaiju")
    by = {s["shot_id"]: s for s in p.shots}
    aer = [s for s in p.shots if s["move"]["name"] == "drone"]
    assert all(s["beat_kind"] in ("geography", "establish") for s in aer)
    for s in p.shots:
        if s["beat_kind"] in ("scale_reveal", "hero_pose"):
            assert s["camera"]["start_height_m"] <= 2.0 and s["camera"]["foreground_ref"], s["shot_id"]
        if s["beat_kind"] == "impact":
            t = s["timing"]
            assert t["hold_start"] < t["strike"] < t["impact"] < t["reaction_start"], t
            assert s["audio"]["silence_to"] == t["impact"]
    return {k: (by[k]["move"]["name"], by[k]["lens"]["focal_mm"]) for k in by}


@case
def test_anime_breaks_rules_live_action_does_not():
    an = _plan("pure_anime")
    la = [_plan(k) for k in SCENES if PROFILES[SCENES[k]["genre"]].physical_only]
    assert any(not s["move"]["physical"] or s["move"]["modifiers"] for s in an.shots)
    assert all(s["move"]["physical"] for p in la for s in p.shots)
    return {"anime_moves": [s["move"]["name"] + ("+" + ",".join(s["move"]["modifiers"]) if s["move"]["modifiers"] else "")
                            for s in an.shots]}


# ----------------------------------------------------------------------------------------- negative controls
NEG = []


def neg(check):
    def deco(fn):
        def wrapped():
            rep = fn()
            assert _fails(rep, check), f"{check} did not catch the planted fault"
            return rep["checks"][check]["failures"][:1]
        wrapped.__name__ = "neg_" + fn.__name__
        w = case(wrapped)
        NEG.append(w)
        return w
    return deco


@neg("lens_fit")
def wrong_lens_on_scale_reveal():
    p = _plan("kaiju")
    p.paths[1].focal_mm[:] = 200.0
    return evaluate(p)


@neg("continuity_180")
def crossed_line_in_dialogue():
    p = _plan("drama")
    q = p.paths[1]
    q.pos[:, 2] *= -1  # mirror the camera across the action line (line along x, normal along z)
    q.target[:, 2] *= -1
    return evaluate(p)


@neg("aerials")
def aerial_during_fight():
    p = _plan("kaiju")
    q = p.paths[3]
    q.pos[:, 1] += 150
    p.shots[3]["move"]["name"] = "drone"
    return evaluate(p)


@neg("impact_timing")
def shake_before_impact():
    p = _plan("kaiju")
    q = p.paths[4]
    q.shake_deg = np.roll(q.shake_deg, -25, axis=0)
    return evaluate(p)


@neg("style_separation")
def anime_flip_in_live_action_drama():
    p = _plan("drama")
    s = p.shots[0]
    n = p.paths[0].n
    ctx = MoveContext(24, n, p.paths[0].pos[0], p.paths[0].target, 1.8, s["lens"]["focal_mm"])
    flip = build_move("impossible_flip", ctx)
    for k in ("subject_base", "subject_anchor", "subject_h", "subject_w"):
        setattr(flip, k, getattr(p.paths[0], k))
    p.paths[0] = flip
    return evaluate(p)


@neg("segment_continuity")
def jump_at_segment_boundary():
    p = _plan("continuity_long_take")
    i = next(i for i, s in enumerate(p.shots) if s["edit"]["continuous_with_previous"])
    p.paths[i].pos += np.array([1.5, 0, 0])
    return evaluate(p)


@neg("scale")
def no_foreground_reference():
    p = _plan("kaiju")
    sc = copy.deepcopy(p.scene)
    sc["foreground"] = []
    return evaluate(p, sc)


@neg("weight")
def constant_motion():
    p = _plan("kaiju")
    for q, s in zip(p.paths, p.shots):
        if s["move"]["name"] == "locked_off":
            q.pos = q.pos + np.linspace(0, 6, q.n)[:, None] * np.array([1, 0, 0])
    return evaluate(p)


@neg("readability")
def subject_out_of_frame_in_action():
    p = _plan("action_superhero")
    i = next(i for i, s in enumerate(p.shots) if s["beat_kind"] == "action")
    q = p.paths[i]
    q.target = q.pos + (q.target - q.pos) @ np.array([[0, 0, -1], [0, 1, 0], [1, 0, 0]], float)
    return evaluate(p)


@neg("move_intent")
def busy_camera_on_emotional_beat():
    p = _plan("drama")
    i = next(i for i, s in enumerate(p.shots) if s["beat_kind"] == "emotional")
    q = p.paths[i]
    q.pos = q.pos + np.sin(np.linspace(0, 40, q.n))[:, None] * np.array([0.4, 0.2, 0])
    return evaluate(p)


@neg("style_separation")
def anime_without_stylised_camera():
    p = _plan("pure_anime")
    for q, s in zip(p.paths, p.shots):
        if s["beat_kind"] in ("action", "fight", "power_up"):
            q.physical = True
            q.moves = ["tracking"]
    return evaluate(p)


@neg("aerials")
def no_return_to_ground_after_aerial():
    p = _plan("kaiju")
    p.paths[1].pos[:, 1] += 40
    return evaluate(p)


@neg("composition")
def dutch_in_drama_dialogue():
    p = _plan("drama")
    p.paths[0].roll_deg[:] = 15
    return evaluate(p)


@neg("screen_direction")
def screen_direction_flip():
    sc = copy.deepcopy(SCENES["action_superhero"])
    sc["beats"].insert(2, {"id": "a2b", "kind": "chase", "subject": "hero", "move_to": [12, 0, 0], "duration": 3,
                           "intensity": 0.9})
    p = plan_scene(sc)
    i = [k for k, s in enumerate(p.shots) if s["beat_kind"] == "chase"][1]
    q = p.paths[i]
    c = q.subject_anchor
    q.pos = 2 * c - q.pos  # put the camera on the far side of the runner
    q.pos[:, 1] = 1.65
    return evaluate(p)


@neg("scale")
def foreground_hides_subject():
    p = _plan("kaiju")
    q = p.paths[1]  # scale reveal shot from behind a soldier
    f = next(f for f in p.scene["foreground"] if f["id"] == p.shots[1]["camera"]["foreground_ref"])
    fp = np.asarray(f["pos"], float)
    away = (fp - q.subject_base[0]) * np.array([1, 0, 1])
    away /= np.linalg.norm(away)
    q.pos[:] = fp + away * 2.0 + np.array([0, 0.6, 0])  # put the soldier straight in front of the lens
    return evaluate(p)


@neg("readability")
def second_fighter_out_of_frame():
    p = _plan("kaiju")
    i = next(i for i, s in enumerate(p.shots) if s["beat_kind"] == "fight")
    q = p.paths[i]
    titan = np.asarray(p.scene["subjects"]["titan"]["pos"], float) + np.array([0, 55, 0])
    q.target[:] = titan
    q.focal_mm[:] = 85.0
    return evaluate(p)


@case
def test_reverse_subject_order_same_side():
    sc = copy.deepcopy(SCENES["kaiju"])
    a = plan_scene(sc)
    sides = set()
    for s, q in zip(a.shots, a.paths):
        if s["subjects"] and set(s["subjects"]) == {"titan", "rival"}:
            sides.add(int(np.sign(q.pos[0][2])))  # foreground side of this scene is z < 0
    assert sides == {-1}, sides
    return {"two_subject_shots_side": sorted(sides)}


# ----------------------------------------------------------------------------------------- exports
@case
def test_conditioning_reprojects():
    p = _plan("kaiju")
    q = p.paths[3]
    c = conditioning(q, 256, 144)
    W0 = q.world_to_camera()[0]
    errs = []
    for i in (0, q.n // 2, q.n - 1):
        X = np.append(q.subject_anchor[i], 1.0)
        cam = np.array(c["extrinsics_rel"][i]) @ W0 @ X
        fx, fy, cx, cy = c["intrinsics"][i]
        u = cx + fx * cam[0] / -cam[2]
        v = cy - fy * cam[1] / -cam[2]
        nx, ny, _ = project(q, q.subject_anchor)
        errs.append(abs(u - (cx + nx[i] * cx)) + abs(v - (cy - ny[i] * cy)))
    assert max(errs) < 1e-6, errs
    return {"max_px_error": max(errs)}


@case
def test_json_round_trip():
    p = _plan("pure_anime")
    d = p.to_dict(include_paths=True)
    s = json.dumps(d)
    back = json.loads(s)
    assert back["plan_hash"] == p.plan_hash and len(back["camera_paths"]) == len(p.shots)
    tj = threejs_clip(p.paths[0])
    assert len(tj["tracks"][0]["values"]) == 3 * p.paths[0].n
    return {"bytes": len(s)}


if __name__ == "__main__":
    tests = [v for k, v in list(globals().items()) if k.startswith("test_")] + NEG
    for t in tests:
        t()
    ok = sum(r["pass"] for r in RESULTS)
    for r in RESULTS:
        print(("PASS " if r["pass"] else "FAIL ") + r["test"], "" if r["pass"] else r["detail"])
    neg_ok = sum(r["pass"] for r in RESULTS if r["test"].startswith("neg_"))
    print(f"{ok}/{len(RESULTS)} passed; negative controls caught {neg_ok}/{len(NEG)}")
    if len(sys.argv) > 1:
        json.dump({"passed": ok, "total": len(RESULTS), "negative_caught": neg_ok, "negative_total": len(NEG),
                   "results": RESULTS}, open(sys.argv[1], "w"), indent=1, default=str)
    sys.exit(0 if ok == len(RESULTS) else 1)
