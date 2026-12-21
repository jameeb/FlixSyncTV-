"""Shot planner: scene (subjects, foreground references, beats) + directing profile -> shot plan with
structured camera paths. Deterministic: the same scene and version give the same plan hash."""
from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from . import lens as L
from .moves import MOVES, MoveContext, CameraPath, build_move, impact_shake, speed_ramp, UP, _norm
from .profiles import Profile, get_profile, ACTION_BEATS, CALM_BEATS, SCALE_BEATS

VERSION = "creatorone.camera/1.0"

AIM_FRAC = {"ECU": 0.93, "CU": 0.9, "MCU": 0.82, "MS": 0.72, "MLS": 0.6, "FS": 0.55, "WS": 0.5, "EWS": 0.45}
KIND_LEN = {"establish": 1.3, "geography": 1.3, "scale_reveal": 1.4, "hero_pose": 1.2, "dialogue": 1.1,
            "emotional": 1.2, "tension": 1.2, "scare": 0.9, "action": 0.8, "fight": 0.9, "impact": 1.0,
            "destruction": 0.9, "chase": 0.8, "power_up": 1.2, "comedy": 0.8, "reaction": 0.6,
            "psychological": 1.2, "transition": 0.4}
# default azimuth (degrees from the side normal, towards the second subject) per beat kind
KIND_AZ = {"dialogue": 32.0, "emotional": 25.0, "reaction": 30.0, "tension": 20.0, "fight": 0.0, "action": 10.0,
           "chase": 0.0, "impact": 15.0, "hero_pose": 20.0, "scale_reveal": 12.0, "establish": 25.0}


@dataclass
class Subject:
    id: str
    pos: np.ndarray
    height: float
    kind: str = "human"
    heading_deg: float = 0.0
    width: Optional[float] = None

    @property
    def w(self):
        return self.width or (0.45 if self.kind == "human" else 0.4 * self.height)


@dataclass
class Plan:
    scene: Dict
    profile: Profile
    shots: List[Dict]
    paths: List[CameraPath]
    plan_hash: str
    input_hash: str
    notes: List[str] = field(default_factory=list)

    def to_dict(self, include_paths: bool = False) -> Dict:
        from .export import path_to_json
        d = {"schema": "creatorone.shot_plan/1", "version": VERSION, "title": self.scene.get("title"),
             "profile": self.profile.key, "style": self.profile.style, "fps": self.scene.get("fps", 24),
             "input_hash": self.input_hash, "plan_hash": self.plan_hash, "notes": self.notes, "shots": self.shots}
        if include_paths:
            d["camera_paths"] = [path_to_json(p, s["shot_id"]) for p, s in zip(self.paths, self.shots)]
        return d


def _canon(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), default=float)


def _subjects(scene) -> Dict[str, Subject]:
    out = {}
    for sid, s in scene["subjects"].items():
        out[sid] = Subject(sid, np.asarray(s["pos"], float), float(s["height"]), s.get("kind", "human"),
                           float(s.get("heading_deg", 0.0)), s.get("width"))
    return out


def _line_and_normal(beat, subs, side):
    """Action line direction and the normal pointing to the camera's side of the line (XZ plane)."""
    ids = beat.get("subjects") or [beat["subject"]]
    a = subs[ids[0]]
    if len(ids) > 1:
        order = list(subs)  # canonical direction = scene's subject order, whichever subject the beat names first
        s0, s1 = sorted(ids[:2], key=order.index)
        d = subs[s1].pos - subs[s0].pos
    elif beat.get("move_to") is not None:
        d = np.asarray(beat["move_to"], float) - a.pos
    else:
        h = math.radians(a.heading_deg)
        d = np.array([math.cos(h), 0.0, math.sin(h)])
    d = d * np.array([1, 0, 1])
    if np.linalg.norm(d) < 1e-6:
        d = np.array([1.0, 0, 0])
    d = d / np.linalg.norm(d)
    n = np.cross(UP, d)  # left of travel
    return d, n * side


def _rot_y(v, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([v[0] * c - v[2] * s, v[1], v[0] * s + v[2] * c])


def _focus_subject(beat, subs, k):
    ids = beat.get("subjects") or [beat["subject"]]
    if beat.get("kind") in ("dialogue", "reaction", "emotional") and len(ids) > 1:
        return subs[ids[k % len(ids)]], ids
    return subs[ids[0]], ids


def _anchor_track(subj: Subject, beat, n, aim_frac, t0=0.0, total=None):
    base = np.repeat(subj.pos[None], n, 0)
    if beat.get("move_to") is not None:
        u = np.linspace(t0, t0 + (1 if total is None else n / total), n)
        base = subj.pos[None] + (np.asarray(beat["move_to"], float) - subj.pos)[None] * np.clip(u, 0, 1)[:, None]
    anchor = base + np.array([0, subj.height * aim_frac, 0])
    return anchor, base


def _camera_height(angle, subj, dist):
    if angle == "aerial":
        return float(min(120.0, max(40.0, 0.35 * dist)))
    if angle == "ground":
        return 1.6 if subj.height > 3 else 0.6
    if angle == "low":
        return 1.6 if subj.height > 3 else max(0.3, 0.35 * subj.height)
    if angle == "high":  # crane height: a real crane reaches ~12-15 m
        return float(min(12.0, subj.height * 1.05 + 0.25 * dist if subj.height <= 3 else 1.6 + 0.3 * dist))
    return subj.height * 0.92 if subj.height <= 3 else 1.7


STATIC_PREF = ["impact", "reaction", "hero_pose", "scare", "comedy", "establish", "dialogue", "fight", "tension",
               "emotional", "scale_reveal"]


def _setups(beats):
    out, i = [], 0
    while i < len(beats):
        j = i
        while beats[j].get("continuous_with_next") and j + 1 < len(beats):
            j += 1
        out.append(beats[i])
        i = j + 1
    return out


def _static_assignments(profile: Profile, beats) -> set:
    """Pick which camera setups are locked frames so the plan keeps weight (Fewer cuts = more weight)."""
    setups = _setups(beats)
    need = math.ceil(profile.static_min_fraction * len(setups) - 1e-9) if len(setups) >= 3 else 0
    already = [b for b in setups if profile.options(b["kind"])[0][0] == "locked_off" and not b.get("prefer_move")]
    need -= len(already)
    pool = [b for b in setups if b not in already and not b.get("prefer_move")
            and any(o[0] == "locked_off" for o in profile.options(b["kind"]))
            and not (b["kind"] in ACTION_BEATS and b.get("intensity", 0.5) >= 0.8)]
    pool.sort(key=lambda b: STATIC_PREF.index(b["kind"]) if b["kind"] in STATIC_PREF else 99)
    return {b["id"] for b in pool[:max(0, need)]}


def _choose(profile: Profile, beat, state, n_beats) -> Tuple[Tuple, List[str]]:
    opts = profile.options(beat["kind"])
    why = []
    chosen = None
    # rule: aerials limited and only on allowed beats
    allowed_aerials = max(1, int(math.floor(profile.aerial_cap * n_beats + 1e-9)))

    def ok(o):
        mv, lo, hi, size, angle, rule = o
        if not MOVES[mv]["physical"] and profile.physical_only:
            return False
        if mv == "drone":
            if profile.aerial_beats_only and beat["kind"] not in profile.aerial_beats_only:
                return False
            if state["aerials"] + 1 > allowed_aerials:
                return False
            if state["last_aerial"]:
                return False
        if beat.get("prefer_move") and mv != beat["prefer_move"]:
            return False
        if mv in beat.get("avoid_moves", ()):
            return False
        return True

    cands = [o for o in opts if ok(o)]
    if beat.get("prefer_move") and not cands:
        why.append(f"requested move {beat['prefer_move']} not allowed by {profile.name}; using profile choice")
        cands = [o for o in opts if ok(o) or o[0] != "drone"]
        cands = [o for o in cands if (MOVES[o[0]]["physical"] or not profile.physical_only)]
    if not cands:
        cands = [o for o in opts if o[0] != "drone"] or opts
    # weight / static rule: keep enough locked frames ("Constant motion = no weight")
    if beat["id"] in state.get("force_static", ()):
        st = [o for o in cands if o[0] == "locked_off"]
        if st:
            cands = st
            why.append("kept a locked frame for weight (Fewer cuts = more weight; constant motion = no weight)")
    # avoid the same move three times in a row
    recent = state["moves"][-2:]
    if len(recent) == 2 and recent[0] == recent[1] and beat["id"] not in state.get("force_static", ()):
        alt = [o for o in cands if o[0] != recent[0]]
        if alt:
            cands = alt
    # intensity: calmer beats take the first (calmer) option, intense beats the most energetic allowed
    if beat.get("intensity", 0.5) >= 0.8 and beat["kind"] in ACTION_BEATS and len(cands) > 1:
        moving = [o for o in cands if o[0] != "locked_off"]
        chosen = (moving or cands)[0]
    else:
        chosen = cands[0]
    why.append(chosen[5])
    return chosen, why


def plan_scene(scene: Dict, profile: Optional[Profile] = None, chooser=None) -> Plan:
    profile = profile or get_profile(scene["genre"])
    fps = float(scene.get("fps", 24))
    sensor = scene.get("sensor", "full_frame_16x9")
    subs = _subjects(scene)
    fg = [dict(f, pos=np.asarray(f["pos"], float)) for f in scene.get("foreground", [])]
    side = float(scene.get("camera_side", 1))
    seed0 = int(hashlib.sha256(_canon(scene).encode()).hexdigest()[:8], 16)
    input_hash = hashlib.sha256((_canon(scene) + profile.key + VERSION).encode()).hexdigest()
    beats = scene["beats"]
    max_clip = scene.get("max_clip_s")
    state = {"aerials": 0, "static": 0, "moves": [], "i": 0, "last_aerial": False, "dialogue_k": {},
             "force_static": _static_assignments(profile, beats)}
    shots, paths, notes = [], [], []
    bi = 0
    while bi < len(beats):
        # group continuous beats into one camera move
        group = [beats[bi]]
        while group[-1].get("continuous_with_next") and bi + len(group) < len(beats):
            group.append(beats[bi + len(group)])
        beat = group[0]
        kind = beat["kind"]
        state["i"] = bi
        if chooser is not None:
            opt, why = chooser(profile, beat, state, len(beats))
        else:
            opt, why = _choose(profile, beat, state, len(beats))
        mv, lo, hi, size, angle, rule = opt
        if state["last_aerial"] and profile.ground_pov_scale and angle in ("aerial", "high"):
            angle = "ground"
            why.append("Always return to ground POV after an aerial")
        durs = []
        for b in group:
            d = b.get("duration") or profile.asl_s * KIND_LEN.get(b["kind"], 1.0)
            durs.append(float(np.clip(d, *profile.shot_len)) if not b.get("duration") else float(d))
        total_s = sum(durs)
        n = max(2, int(round(total_s * fps)))
        k = state["dialogue_k"].get(beat.get("pair_id", "default"), 0) if kind in ("dialogue", "reaction", "emotional") else 0
        subj, ids = _focus_subject(beat, subs, k)
        if kind in ("dialogue", "reaction", "emotional"):
            state["dialogue_k"][beat.get("pair_id", "default")] = k + 1
        line, normal = _line_and_normal(beat, subs, side)
        focal = math.sqrt(lo * hi) if lo != hi else float(lo)
        focal = float(beat.get("focal_mm", focal))
        if beat.get("intensity") is not None and lo != hi and kind in ACTION_BEATS | {"impact"}:
            focal = lo * (hi / lo) ** float(np.clip(beat["intensity"], 0, 1))
        if mv == "dolly_zoom":
            focal = float(hi)
        size = beat.get("shot_size", size)
        lc = L.choose_lens(focal, size, subj.height, sensor, anime=profile.anime,
                           background_gap_m=scene.get("background_gap_m", 3 * subj.height))
        aim_frac = AIM_FRAC[size]
        anchor, base = _anchor_track(subj, beat, n, aim_frac)
        others = []
        union = list(dict.fromkeys(i for b in group for i in (b.get("subjects") or [b["subject"]])))
        if any(b["kind"] in ("fight", "action") for b in group) and len(union) > 1:
            # two-shot: frame both combatants ("Preserve monster-versus-monster fight clarity")
            o = subs[[i for i in union if i != subj.id][0]]
            ob = np.repeat(o.pos[None], n, 0)
            others.append({"id": o.id, "base": ob, "h": o.height})
            mid = (base + ob) / 2
            hmax = max(subj.height, o.height)
            anchor = mid + np.array([0, hmax * aim_frac, 0])
            base = mid
            gap = float(np.linalg.norm((o.pos - subj.pos)[[0, 2]])) + max(subj.w, o.w)
            sen = L.SENSORS[lc.sensor]
            need_h = max(L.SHOT_SIZES[size] * hmax, 1.25 * gap / sen.aspect)
            lc = L.choose_lens(lc.focal_mm, size, need_h / L.SHOT_SIZES[size], sensor, anime=profile.anime,
                               background_gap_m=scene.get("background_gap_m", 3 * hmax))
            why.append("two-shot framing keeps both subjects readable")
        dist = lc.distance_m
        # camera direction: side normal rotated towards the other subject (keeps the 180-degree line)
        az = float(beat.get("azimuth_deg", KIND_AZ.get(kind, 15.0)))
        if len(ids) > 1 and subj.id == ids[1]:
            az = -az  # reverse shot: mirror the angle, same side of the line
        dirv = _rot_y(normal, -az * side)
        ch = _camera_height(angle, subj, dist)
        dy = anchor[0][1] - ch
        hd = math.sqrt(max(dist * dist - dy * dy, (0.35 * dist) ** 2))
        cam0 = base[0] + dirv * hd
        cam0[1] = ch
        fg_used = None
        if profile.foreground_scale and kind in SCALE_BEATS | {"fight", "action"} and fg and angle != "aerial" and subj.height > 3:
            on_side = [f for f in fg if np.dot((f["pos"] - base[0]) * np.array([1, 0, 1]), normal) > 0
                       and f["height"] < 0.15 * subj.height]
            if on_side:
                # prefer a person (reads as human scale), then the one nearest the wanted distance
                f = min(on_side, key=lambda f: (f["height"] > 2.2, abs(np.linalg.norm((f["pos"] - base[0])[[0, 2]]) - hd)))
                away = _norm((f["pos"] - base[0]) * np.array([1, 0, 1]))
                back = max(2.5, 2.2 * f["height"])
                sen = L.SENSORS[lc.sensor]
                shift = 0.7 if others else 0.55

                def place(back, focal):
                    c = f["pos"] + away * back
                    c[1] = 0.6  # extreme low angle at a standing person's knee height
                    look = _norm(anchor[0] - c)
                    right = _norm(np.cross(look, UP))
                    return c + right * shift * back * sen.width_mm / focal / 2, look, right

                def need_focal(c):
                    d_act = float(np.linalg.norm(anchor[0] - c))
                    fn = sen.height_mm * d_act / (L.SHOT_SIZES[size] * subj.height)
                    if others:
                        fn = min(fn, sen.width_mm * d_act / (1.25 * gap))
                    return fn, d_act

                for _ in range(8):  # move back until the reference sits inside the lower frame
                    cam0, look, right = place(back, lo)
                    f_need, d_act = need_focal(cam0)
                    new_f = float(np.clip(f_need, lo, hi))
                    if not profile.anime:
                        new_f = float(np.clip(L.snap_prime(new_f), lo, hi))
                    cam0, look, right = place(back, new_f)
                    upv = np.cross(right, look)
                    rel = f["pos"] + np.array([0, f["height"] * 0.5, 0]) - cam0
                    zc = float(np.dot(rel, look))
                    yc = float(np.dot(rel, upv)) / max(zc, 1e-6) / (sen.height_mm / (2 * new_f))
                    if zc > 0 and abs(yc) < 0.8:
                        break
                    back *= 1.5
                d_act = float(np.linalg.norm(anchor[0] - cam0))
                lc = L.choose_lens(new_f, size, subj.height, sensor, anime=profile.anime,
                                   background_gap_m=scene.get("background_gap_m", 3 * subj.height))
                lc.distance_m = lc.focus_m = d_act
                fg_used = f["id"]
                why.append("Human foreground = monster scale (camera placed behind %s)" % f["id"])
                if abs(f_need - new_f) / f_need > 0.25:
                    why.append(f"framing differs from {size}: lens kept in {lo:g}-{hi:g}mm band (needed {f_need:.0f}mm)")
        ctx = MoveContext(fps=fps, n=n, cam0=cam0, subject=anchor, subject_h=subj.height, focal0=lc.focal_mm,
                          seed=seed0 + bi, anime=profile.anime, subject_base=base,
                          params=dict(beat.get("move_params", {})))
        if mv == "dolly_zoom":
            ctx.params.setdefault("amount", float(np.clip(1 - lo / hi, 0.2, 0.45)))
        impact_frame = None
        if mv in ("impact_zoom",) or kind == "impact":
            hold_f = int(round(profile.hold_before_impact_s * fps))
            strike_f = max(2, int(round(0.2 * fps)))
            impact_s = float(beat.get("impact_at", 0.6 * total_s))
            impact_frame = int(round(impact_s * fps))
            impact_frame = int(np.clip(impact_frame, hold_f + strike_f, n - 4))
            delay = profile.reaction_delay_frames[0] + 1
            if mv in ("impact_zoom", "smash_zoom", "crash_zoom"):
                ctx.params.setdefault("at_s", (impact_frame + delay) / fps)
        path = build_move(mv, ctx, sensor=lc.sensor)
        path.subject_base, path.subject_anchor, path.subject_h, path.subject_w = base, anchor, subj.height, subj.w
        path.others = others
        if impact_frame is not None:
            hold_f = int(round(profile.hold_before_impact_s * fps))
            strike_f = max(2, int(round(0.2 * fps)))
            path = impact_shake(path, impact_frame, delay_frames=profile.reaction_delay_frames[0] + 1,
                                peak_deg=profile.shake_deg, seed=seed0 + bi)
            path.events.update({"hold_start": impact_frame - strike_f - hold_f, "strike": impact_frame - strike_f,
                                "impact": impact_frame})
            why.append("hold -> strike -> impact -> delayed camera reaction")
        if profile.anime and kind in ("action", "fight") and mv in ("orbit", "impossible_flip", "spiral_orbit"):
            path = speed_ramp(path)
            why.append("Speed ramps (pure anime action)")
        if kind == "comedy" and "freeze" in rule.lower():
            path.events.update({"freeze_from": int(n * 0.7), "freeze_to": n - 1})
        # split into shots/segments (continuous beats and generator clip limits)
        bounds = [0]
        for d in durs[:-1]:
            bounds.append(bounds[-1] + int(round(d * fps)))
        bounds.append(n)
        pieces = []
        for gi in range(len(group)):
            a, b = bounds[gi], bounds[gi + 1]
            if max_clip and (b - a) / fps > max_clip:
                m = math.ceil((b - a) / fps / max_clip)
                cuts = np.linspace(a, b, m + 1).round().astype(int)
                pieces += [(gi, int(cuts[j]), int(cuts[j + 1])) for j in range(m)]
            else:
                pieces.append((gi, a, b))
        for pi, (gi, a, b) in enumerate(pieces):
            gb = group[gi]
            sub = _slice_path(path, a, b)
            sid = f"{gb['id']}" + (f".{pi + 1}" if len(pieces) > 1 else "")
            prev_cont = pi > 0
            shot = {
                "shot_id": sid, "beat_id": gb["id"], "beat_kind": gb["kind"], "subject": subj.id,
                "subjects": ids, "frames": b - a, "duration_s": round((b - a) / fps, 4), "fps": fps,
                "shot_size": size, "angle": angle,
                "lens": lc.to_dict() | {"focal_start_mm": float(sub.focal_mm[0]), "focal_end_mm": float(sub.focal_mm[-1])},
                "camera": {"rig": MOVES[mv]["rig"], "start_pos": sub.pos[0].round(4).tolist(),
                           "start_height_m": round(float(sub.pos[0][1]), 3), "side_of_line": int(side),
                           "foreground_ref": fg_used},
                "move": {"name": mv, "modifiers": [m for m in path.moves if m != mv],
                         "physical": bool(path.physical), "params": ctx.params},
                "timing": {k2: v - a for k2, v in path.events.items() if a <= v < b},
                "audio": ({"silence_from": path.events["hold_start"] - a, "silence_to": path.events["impact"] - a}
                          if "hold_start" in path.events and a <= path.events["impact"] < b else {}),
                "edit": {"cut_in": "continuous" if prev_cont or (gi > 0) else _cut_in(profile, gb, state),
                         "continuous_with_previous": bool(prev_cont or gi > 0)},
                "composition": {"rule": profile.composition, "dutch_deg": float(np.max(np.abs(sub.roll_deg)))},
                "rationale": why if pi == 0 else ["continues the same camera move"] + why[:1],
                "guide_rule": rule,
                "prompt_camera": _prompt_line(mv, lc, size, angle, (b - a) / fps, path, fg_used, profile),
                "segment": {"index": pi, "of": len(pieces), "source_frames": [a, b]},
            }
            shots.append(shot)
            paths.append(sub)
        state["moves"].append(mv)
        state["aerials"] += int(mv == "drone")
        state["static"] += int(mv in ("locked_off",))
        state["last_aerial"] = mv == "drone"
        bi += len(group)
    body = _canon({"shots": shots, "pos": [p.pos.round(5).tolist() for p in paths]})
    plan_hash = hashlib.sha256((body + VERSION).encode()).hexdigest()
    return Plan(scene, profile, shots, paths, plan_hash, input_hash, notes)


def _cut_in(profile, beat, state):
    if state["moves"] and state["moves"][-1] in ("whip_pan", "snap_pan"):
        return "whip"
    if profile.style != "live_action" and beat["kind"] in ("impact", "comedy", "hero_pose"):
        return "smash"
    return "hard"


def _slice_path(p: CameraPath, a: int, b: int) -> CameraPath:
    ev = dict(p.events)
    return CameraPath(p.fps, p.pos[a:b].copy(), p.target[a:b].copy(), p.focal_mm[a:b].copy(), p.roll_deg[a:b].copy(),
                      p.shake_deg[a:b].copy(), p.sensor, list(p.moves), p.physical,
                      {k: v - a for k, v in ev.items() if a <= v < b}, [c - a for c in p.cuts_inside if a <= c < b],
                      None if p.subject_base is None else p.subject_base[a:b].copy(),
                      None if p.subject_anchor is None else p.subject_anchor[a:b].copy(), p.subject_h, p.subject_w,
                      [dict(o, base=o["base"][a:b].copy()) for o in p.others])


def _prompt_line(mv, lc, size, angle, seconds, path, fg, profile):
    names = {"ECU": "extreme close-up", "CU": "close-up", "MCU": "medium close-up", "MS": "medium shot",
             "MLS": "medium long shot", "FS": "full shot", "WS": "wide shot", "EWS": "extreme wide establishing shot"}
    ang = {"ground": "ground-level human eye height", "low": "low angle", "eye": "eye level", "high": "high angle",
           "aerial": "aerial"}[angle]
    parts = [f"{names[size]}, {ang}, {lc.focal_mm:g}mm lens", MOVES[mv]["desc"].lower() + f" over {seconds:.1f} s"]
    if path.focal_mm[-1] / path.focal_mm[0] > 1.05:
        parts.append(f"zoom to {path.focal_mm[-1]:.0f}mm")
    if fg:
        parts.append("human figure in the foreground for scale")
    if "reaction_start" in path.events:
        parts.append("camera holds still, then shakes only after the impact")
    if "speed_ramp" in path.moves:
        parts.append("speed ramp: slow motion in the middle")
    if mv == "locked_off":
        parts.append("camera does not move")
    if profile.style == "live_action":
        parts.append("one continuous shot, no cuts")
    return "Camera: " + "; ".join(parts) + "."
