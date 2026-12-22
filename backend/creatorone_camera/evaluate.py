"""Cinematic evaluation suite. Every check is measured from the camera paths and the scene geometry
(projection of the real subject boxes), not from the plan's own labels, so a broken plan fails even when
its text says the right thing. Thresholds are fixed here and versioned with the package."""
from __future__ import annotations

import math
from typing import Dict, List, Optional

import numpy as np

from . import lens as L
from .moves import MOVES, CameraPath, UP
from .profiles import Profile, ACTION_BEATS, CALM_BEATS, SCALE_BEATS

EVAL_VERSION = "creatorone.camera_eval/1.0"

# Live-action rig limits: max speed m/s, max acceleration m/s^2 (sustained, 5-frame smoothed).
RIG_LIMITS = {"tripod": (0.05, 1.0), "slider": (1.5, 3.0), "dolly": (3.0, 4.0), "crane": (4.0, 4.0),
              "handheld": (3.0, 25.0), "drone": (20.0, 6.0), "virtual": (math.inf, math.inf)}
TRACK_LIMITS = (40.0, 8.0)  # tracking rigs = camera car / track vehicle
MAX_ANG_SPEED = 150.0       # deg/s outside whip windows
MAX_WHIP_SPEED = 1200.0
MAX_ROLL_RATE = 45.0
MAX_ZOOM_LOGRATE = math.log(4) / 0.2   # 4x in 0.2 s
MAX_FOCAL_STEP = 0.20       # single-frame focal change ratio a real zoom can make
CALM_ENERGY_MAX = 8.0       # deg/s-equivalent
STATIC_ENERGY_MAX = 1.0
READABLE_FRAC = 0.95
SEVERITY = {"lens_fit": 6, "move_intent": 6, "continuity_180": 7, "screen_direction": 7, "readability": 7,
            "scale": 7, "impact_timing": 6, "segment_continuity": 8, "style_separation": 8, "aerials": 6,
            "weight": 6, "composition": 4}


# --------------------------------------------------------------------------- geometry helpers
def project(p: CameraPath, pts: np.ndarray):
    """pts (N,3) one point per frame -> (nx, ny, depth). nx, ny in [-1, 1] when inside the frame."""
    r, u, f = p.basis()
    d = pts - p.pos
    x, y, z = np.sum(d * r, -1), np.sum(d * u, -1), np.sum(d * f, -1)
    s = L.SENSORS[p.sensor]
    th = s.width_mm / (2 * p.focal_mm)
    tv = s.height_mm / (2 * p.focal_mm)
    zz = np.maximum(z, 1e-6)
    return x / zz / th, y / zz / tv, z


def energy_track(p: CameraPath) -> np.ndarray:
    """Per-frame camera motion energy in deg/s-equivalent (rotation + translation relative to the subject
    distance + zoom + shake)."""
    _, _, f = p.basis()
    if p.n < 2:
        return np.zeros(p.n)
    ang = np.degrees(np.arccos(np.clip(np.sum(f[1:] * f[:-1], -1), -1, 1))) * p.fps
    dist = np.linalg.norm(p.target - p.pos, axis=-1)[1:]
    trans = np.degrees(np.linalg.norm(np.diff(p.pos, axis=0), axis=-1) * p.fps / np.maximum(dist, 1e-3))
    zoom = np.degrees(np.abs(np.diff(np.log(p.focal_mm))) * p.fps)
    roll = np.abs(np.diff(p.roll_deg)) * p.fps
    e = ang + trans + zoom + roll
    return np.concatenate([[e[0]], e])


def _win(events, key, fps, after=0.35):
    if key not in events:
        return None
    return events[key], events[key] + int(after * fps)


def _rig_violations(p: CameraPath, rig: str, whip: Optional[tuple]) -> List[str]:
    v = []
    if not p.physical:
        return ["non-physical virtual move"]
    lim = TRACK_LIMITS if rig in ("track_vehicle",) else RIG_LIMITS.get(rig, RIG_LIMITS["dolly"])
    if p.n > 6:
        k = 5
        sm = np.stack([np.convolve(p.pos[:, i], np.ones(k) / k, mode="valid") for i in range(3)], -1)
        vel = np.diff(sm, axis=0) * p.fps
        spd = np.linalg.norm(vel, axis=-1)
        acc = np.linalg.norm(np.diff(vel, axis=0), axis=-1) * p.fps if len(vel) > 1 else np.zeros(1)
        if spd.max() > lim[0] + 1e-6:
            v.append(f"speed {spd.max():.1f} m/s > {lim[0]:g} m/s for {rig}")
        if acc.size and acc.max() > lim[1] + 1e-6:
            v.append(f"acceleration {acc.max():.1f} m/s2 > {lim[1]:g} for {rig}")
    _, _, f = p.basis()
    ang = np.degrees(np.arccos(np.clip(np.sum(f[1:] * f[:-1], -1), -1, 1))) * p.fps
    mask = np.ones_like(ang, bool)
    if whip:
        mask[max(0, whip[0] - 2):whip[1]] = False
    if (ang[mask] > MAX_ANG_SPEED).any():
        v.append(f"turn rate {ang[mask].max():.0f} deg/s > {MAX_ANG_SPEED:g}")
    if (ang > MAX_WHIP_SPEED).any():
        v.append(f"whip rate {ang.max():.0f} deg/s > {MAX_WHIP_SPEED:g}")
    if (np.abs(np.diff(p.roll_deg)) * p.fps > MAX_ROLL_RATE).any():
        v.append("roll rate above a real head's limit")
    lr = np.abs(np.diff(np.log(p.focal_mm)))
    if (lr * p.fps > MAX_ZOOM_LOGRATE).any() or (lr > math.log(1 + MAX_FOCAL_STEP)).any():
        v.append("zoom faster than a real lens")
    return v


def _line(scene, beat):
    from .planner import _subjects, _line_and_normal
    subs = _subjects(scene)
    d, n = _line_and_normal(beat, subs, 1.0)
    ids = beat.get("subjects") or [beat["subject"]]
    return subs[ids[0]].pos, d, n, tuple(sorted(ids))


# --------------------------------------------------------------------------- main
def evaluate(plan, scene: Optional[Dict] = None, profile: Optional[Profile] = None) -> Dict:
    scene = scene or plan.scene
    profile = profile or plan.profile
    beats = {b["id"]: b for b in scene["beats"]}
    fg = [dict(f, pos=np.asarray(f["pos"], float)) for f in scene.get("foreground", [])]
    shots, paths = plan.shots, plan.paths
    checks = {k: {"pass": True, "failures": [], "measured": []} for k in SEVERITY}

    def fail(check, sid, msg):
        checks[check]["pass"] = False
        checks[check]["failures"].append(f"{sid}: {msg}")

    energies = []
    sides = []
    static_count = 0
    statics = []
    aerial_idx = []
    for i, (s, p) in enumerate(zip(shots, paths)):
        sid, kind = s["shot_id"], s["beat_kind"]
        beat = beats[s["beat_id"]]
        mv = s["move"]["name"]
        e = energy_track(p)
        ev = p.events
        pre = slice(0, ev.get("reaction_start", p.n))
        e_body = float(np.mean(e[pre])) if p.n else 0.0
        energies.append(e_body)
        moved = float(np.linalg.norm(p.pos[-1] - p.pos[0]))
        is_static = e_body <= STATIC_ENERGY_MAX and moved < 1e-3
        static_count += int(is_static)
        statics.append(bool(is_static))
        # 1. lens fit: focal (start and end) inside a band the profile allows for this beat
        ranges = profile.lens_ranges(kind)
        for fmm in (p.focal_mm[0], p.focal_mm[-1]):
            if mv in ("impact_zoom", "smash_zoom", "crash_zoom", "dolly_zoom") and fmm == p.focal_mm[-1]:
                continue  # a zoom's destination is the effect; its starting lens must fit the band
            if not any(lo * 0.93 <= fmm <= hi * 1.07 for lo, hi in ranges):
                fail("lens_fit", sid, f"{fmm:.0f}mm outside {ranges} for {kind}")
                break
        # 2. movement matches the dramatic intention
        if mv not in profile.allowed_moves(kind):
            fail("move_intent", sid, f"{mv} is not a {profile.name} move for {kind}")
        if kind in CALM_BEATS and e_body > CALM_ENERGY_MAX:
            fail("move_intent", sid, f"motion {e_body:.1f} deg/s too busy for a {kind} beat")
        checks["move_intent"]["measured"].append(round(e_body, 2))
        # 4. readability during action
        if p.subject_anchor is not None:
            nx, ny, z = project(p, p.subject_anchor)
            _, nyt, _ = project(p, p.subject_base + np.array([0, p.subject_h, 0]))
            _, nyb, _ = project(p, p.subject_base)
            hfrac = np.abs(nyt - nyb) / 2
            if kind in ACTION_BEATS:
                ok = (np.abs(nx) <= 0.95) & (np.abs(ny) <= 0.95) & (z > 0) & (hfrac >= 0.10)
                spd = np.abs(np.diff(nx)) * p.fps / 2
                fast = np.concatenate([[False], spd > 2.0])
                w = _win(ev, "whip_start", p.fps)
                if w:
                    fast[w[0]:w[1]] = False
                ok &= ~fast
                for oid in ((beat.get("subjects") or [])[:2] if kind in ("fight", "action") else []):
                    # both fighters readable in fight/action beats (taken from the scene, not the plan)
                    if oid == s["subject"]:
                        continue
                    so = scene["subjects"][oid]
                    ob = np.repeat(np.asarray(so["pos"], float)[None], p.n, 0)
                    ox, oy, oz = project(p, ob + np.array([0, float(so["height"]) * 0.6, 0]))
                    ok &= (np.abs(ox) <= 0.97) & (np.abs(oy) <= 0.97) & (oz > 0)
                frac = float(ok.mean())
                checks["readability"]["measured"].append(round(frac, 3))
                if frac < READABLE_FRAC:
                    fail("readability", sid, f"subject readable in {frac:.0%} of frames")
            # 11. composition: dutch only where the profile allows it; full figure keeps its head in frame
            if float(np.max(np.abs(p.roll_deg))) > 3 and kind not in profile.dutch_beats and p.physical:
                fail("composition", sid, f"dutch {np.max(np.abs(p.roll_deg)):.0f} deg on a {kind} beat")
            if s["shot_size"] in ("FS", "WS", "EWS") and kind not in ("scale_reveal",) and nyt[-1] > 1.02:
                fail("composition", sid, "top of the subject is cut off in a full/wide shot")
            # 5. scale
            giant = p.subject_h > 3.0
            setup_shot = not s["edit"].get("continuous_with_previous")
        if (kind in SCALE_BEATS or (kind == "fight" and profile.foreground_scale and setup_shot)) and mv != "drone":
                if giant and profile.ground_pov_scale and p.pos[0][1] > 2.0:
                    fail("scale", sid, f"camera at {p.pos[0][1]:.1f} m, not human eye height")
                if giant and kind in ("scale_reveal", "hero_pose"):
                    _, _, fwd = p.basis()
                    if float(fwd[:, 1].max()) < math.sin(math.radians(4)):
                        fail("scale", sid, "camera never looks up at the giant subject")
                if giant and profile.foreground_scale and kind != "establish":
                    seen = False
                    for f in fg:
                        pts = np.repeat((f["pos"] + np.array([0, f["height"] * 0.5, 0]))[None], p.n, 0)
                        fx, fy, fz = project(p, pts)
                        fh = f["height"] / np.maximum(fz, 1e-3) / (L.SENSORS[p.sensor].height_mm / p.focal_mm) / 1.0
                        vis = (np.abs(fx) <= 1.0) & (np.abs(fy) <= 1.0) & (fz > 0) & (fz < z) & (fh >= 0.05)
                        if vis.mean() > 0.5:
                            seen = True
                            # the reference must not hide the subject: its half-width in frame vs the subject centre
                            fw = (0.5 if f["height"] < 2.5 else 0.8 * f["height"]) / 2
                            fwx = fw / np.maximum(fz, 1e-3) / (L.SENSORS[p.sensor].width_mm / (2 * p.focal_mm))
                            topy = project(p, np.repeat((f["pos"] + np.array([0, f["height"], 0]))[None], p.n, 0))[1]
                            cover = vis & (np.abs(fx - nx) < fwx) & (ny < topy)
                            for o in getattr(p, "others", []):
                                ox, oy, _ = project(p, o["base"] + np.array([0, o["h"] * 0.6, 0]))
                                cover |= vis & (np.abs(fx - ox) < fwx) & (oy < topy)
                            if cover.mean() > 0.2:
                                fail("scale", sid, f"foreground {f['id']} hides a subject in {cover.mean():.0%} of frames")
                    if not seen:
                        fail("scale", sid, "no human-scale foreground reference in frame")
                if kind == "establish" and float(hfrac.mean()) > 0.6:
                    fail("scale", sid, "establishing shot too tight to show the environment")
        # 6. impact timing: hold -> strike -> impact -> delayed reaction
        if kind == "impact":
            need = ("hold_start", "strike", "impact", "reaction_start")
            if not all(k in ev for k in need):
                fail("impact_timing", sid, "missing hold/strike/impact/reaction timing")
            else:
                hs, st, im, rs = (ev[k] for k in need)
                hold_need = int(round(profile.hold_before_impact_s * p.fps)) - 1
                still = e[max(0, hs):im + 1]
                shake_pre = float(np.abs(p.shake_deg[:im + 1]).max()) if im >= 0 else 0.0
                lo, hi = profile.reaction_delay_frames
                if st - hs < hold_need:
                    fail("impact_timing", sid, f"hold {st - hs} frames < {hold_need + 1}")
                if still.size and float(still.max()) > STATIC_ENERGY_MAX:
                    fail("impact_timing", sid, "camera moves before the hit lands")
                if shake_pre > 0.05:
                    fail("impact_timing", sid, "camera shakes before the impact")
                if not (lo <= rs - im <= hi):
                    fail("impact_timing", sid, f"reaction {rs - im} frames after impact, want {lo}-{hi}")
                if not s.get("audio", {}).get("silence_from") is not None:
                    fail("impact_timing", sid, "no silence before impact")
        # 8. live action vs anime rules
        if profile.physical_only:
            w = _win(ev, "whip_start", p.fps)
            for msg in _rig_violations(p, "track_vehicle" if mv in ("tracking", "side_tracking") else MOVES[mv]["rig"], w):
                fail("style_separation", sid, msg)
        # 9. aerials
        if mv == "drone" or p.pos[0][1] > 30:
            aerial_idx.append(i)
            if profile.aerial_beats_only and kind not in profile.aerial_beats_only:
                fail("aerials", sid, f"aerial on a {kind} beat (aerials for geography only)")
        # 3. 180-degree line (side of the action line)
        a0, d, n, key = _line(scene, beat)
        rel = (p.pos[0] - a0) * np.array([1, 0, 1])
        dist = np.linalg.norm(rel) + 1e-9
        sv = float(np.dot(rel, n) / dist)
        sides.append((key, 0 if abs(sv) < 0.15 else int(np.sign(sv)), beat.get("cross_line", False)))
        # screen direction for moving subjects
        if beat.get("move_to") is not None:
            r, _, _ = p.basis()
            vel = np.asarray(beat["move_to"], float) - np.asarray(scene["subjects"][s["subject"]]["pos"], float)
            sd = float(np.dot(vel, r[len(r) // 2]))
            checks["screen_direction"]["measured"].append((sid, int(np.sign(sd))))
    # continuity across consecutive shots
    for i in range(1, len(sides)):
        (k0, s0, _), (k1, s1, c1) = sides[i - 1], sides[i]
        if k0 == k1 and s0 and s1 and s0 != s1 and not c1:
            fail("continuity_180", shots[i]["shot_id"], "camera crossed the action line")
    sd = checks["screen_direction"]["measured"]
    for (a, x), (b, y) in zip(sd, sd[1:]):
        if x and y and x != y:
            fail("screen_direction", b, "subject's screen direction flips")
    # 7. continuity at segment boundaries of one continuous move
    for i in range(1, len(shots)):
        if not shots[i]["edit"].get("continuous_with_previous"):
            continue
        a, b = paths[i - 1], paths[i]
        step = np.linalg.norm(np.diff(a.pos, axis=0), axis=-1)
        med = float(np.median(step[-6:])) if step.size else 0.0
        jump = float(np.linalg.norm(b.pos[0] - a.pos[-1]))
        _, _, fa = a.basis()
        _, _, fb = b.basis()
        astep = np.degrees(np.arccos(np.clip(np.sum(fa[1:] * fa[:-1], -1), -1, 1)))
        ajump = math.degrees(math.acos(float(np.clip(np.dot(fa[-1], fb[0]), -1, 1))))
        fjump = abs(math.log(b.focal_mm[0] / a.focal_mm[-1]))
        va = (a.pos[-1] - a.pos[-2]) if a.n > 1 else np.zeros(3)
        vb = (b.pos[1] - b.pos[0]) if b.n > 1 else np.zeros(3)
        checks["segment_continuity"]["measured"].append(round(jump, 4))
        if jump > 3 * med + 1e-3 or ajump > 3 * float(np.median(astep[-6:]) if astep.size else 0) + 0.05 \
                or fjump > 0.01 or np.linalg.norm(vb - va) > 0.5 * np.linalg.norm(va) + 0.02:
            fail("segment_continuity", shots[i]["shot_id"],
                 f"jump {jump:.3f} m / {ajump:.2f} deg / focal {math.exp(fjump) - 1:.1%} at the segment boundary")
    # 8b. anime must actually use its stylised camera on action / power-up beats
    if profile.anime:
        styl = [i for i, s in enumerate(shots) if s["beat_kind"] in ("action", "fight", "power_up")]
        if styl and not any((not paths[i].physical) or "speed_ramp" in paths[i].moves for i in styl):
            fail("style_separation", shots[styl[0]]["shot_id"], "anime action uses only live-action camera moves")
    # 9b. aerial cap and return to ground POV
    beats_n = len({s["beat_id"] for s in shots})
    cap = max(1, int(math.floor(profile.aerial_cap * beats_n + 1e-9)))
    n_aer = len({shots[i]["beat_id"] for i in aerial_idx})
    if n_aer > cap:
        fail("aerials", shots[aerial_idx[-1]]["shot_id"], f"{n_aer} aerials > cap {cap}")
    if profile.ground_pov_scale:
        for i in aerial_idx:
            j = i + 1
            while j < len(shots) and shots[j]["edit"].get("continuous_with_previous"):
                j += 1
            if j < len(shots) and j not in aerial_idx and paths[j].pos[0][1] > 2.0 and paths[j].subject_h > 3:
                fail("aerials", shots[j]["shot_id"], "does not return to ground POV after the aerial")
    # 10. weight: enough locked frames
    setup_ids = [i for i, s in enumerate(shots) if not s["edit"].get("continuous_with_previous")]
    frac_static = sum(statics[i] for i in setup_ids) / max(1, len(setup_ids))
    checks["weight"]["measured"] = round(frac_static, 3)
    if len(setup_ids) >= 3 and frac_static + 1e-9 < profile.static_min_fraction:
        fail("weight", "plan", f"{frac_static:.0%} locked frames < {profile.static_min_fraction:.0%} (constant motion = no weight)")
    passed = sum(c["pass"] for c in checks.values())
    magnus = [f"{SEVERITY[k]}/10 {k}: {c['failures'][0]}" + (f" (+{len(c['failures']) - 1} more)" if len(c['failures']) > 1 else "")
              for k, c in checks.items() if not c["pass"] and SEVERITY[k] >= 6]
    return {"eval_version": EVAL_VERSION, "profile": profile.key, "shots": len(shots), "checks": checks,
            "passed": passed, "total": len(checks), "all_pass": passed == len(checks),
            "magnus_review": magnus or ["No issues at 6/10 or higher."], "energies": [round(x, 2) for x in energies]}
