"""Camera movement library: every move produces a sampled camera path (position, look-at target, focal
length, roll and shake per frame). Paths are deterministic for a given seed.

Coordinates: metres, Y up, right-handed (same as Three.js). The camera looks along its local -Z.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import numpy as np

UP = np.array([0.0, 1.0, 0.0])


def _norm(v, axis=-1):
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-9)


def ease(u: np.ndarray, kind: str = "in_out") -> np.ndarray:
    u = np.clip(u, 0.0, 1.0)
    if kind == "linear":
        return u
    if kind == "in":
        return u * u
    if kind == "out":
        return 1 - (1 - u) ** 2
    if kind == "snap":  # very fast in the middle, used for whips and crash zooms
        return 0.5 * (1 + np.tanh((u - 0.5) * 12) / np.tanh(6))
    return u * u * (3 - 2 * u)  # smoothstep


def _noise(n: int, seed: int, freq_hz: float, fps: float, dims: int = 3) -> np.ndarray:
    """Smooth deterministic noise in [-1, 1] (sum of a few sines with seeded phases)."""
    rng = np.random.default_rng(seed)
    t = np.arange(n) / fps
    out = np.zeros((n, dims))
    for d in range(dims):
        for k, w in enumerate((1.0, 0.5, 0.25)):
            f = freq_hz * (1 + k * 1.7) * rng.uniform(0.8, 1.2)
            out[:, d] += w * np.sin(2 * math.pi * f * t + rng.uniform(0, 2 * math.pi))
    return out / 1.75


@dataclass
class CameraPath:
    fps: float
    pos: np.ndarray          # (N,3)
    target: np.ndarray       # (N,3)
    focal_mm: np.ndarray     # (N,)
    roll_deg: np.ndarray     # (N,)
    shake_deg: np.ndarray    # (N,3) yaw, pitch, roll offsets
    sensor: str = "full_frame_16x9"
    moves: List[str] = field(default_factory=list)
    physical: bool = True    # False = stylised virtual camera move a real rig can't do (anime only)
    events: Dict[str, int] = field(default_factory=dict)  # hold_end, strike, impact, reaction_start ...
    cuts_inside: List[int] = field(default_factory=list)  # intentional discontinuities (anime smash cuts)
    subject_base: Optional[np.ndarray] = None  # (N,3) ground point of the framed subject (set by the planner)
    subject_anchor: Optional[np.ndarray] = None
    subject_h: float = 0.0
    subject_w: float = 0.0
    others: List[Dict] = field(default_factory=list)  # other subjects that must stay readable (two-shots)

    @property
    def n(self) -> int:
        return len(self.pos)

    @property
    def duration(self) -> float:
        return self.n / self.fps

    def basis(self) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Per-frame (right, up, forward) unit vectors including roll and shake."""
        fwd = _norm(self.target - self.pos)
        # avoid degeneracy when looking straight up/down
        ref = np.where(np.abs(fwd @ UP)[:, None] > 0.999, np.array([0, 0, 1.0]), UP)
        right = _norm(np.cross(fwd, ref))
        up = np.cross(right, fwd)
        yaw, pitch, roll = [np.radians(self.shake_deg[:, i]) for i in range(3)]
        roll = roll + np.radians(self.roll_deg)
        # yaw about up, pitch about right (small-angle composition is fine for shake), roll about fwd
        def rot(v, axis, ang):
            c, s = np.cos(ang)[:, None], np.sin(ang)[:, None]
            return v * c + np.cross(axis, v) * s + axis * (np.sum(axis * v, -1, keepdims=True)) * (1 - c)
        fwd2 = rot(rot(fwd, up, yaw), right, pitch)
        right2 = _norm(np.cross(fwd2, up))
        up2 = np.cross(right2, fwd2)
        right3 = rot(right2, fwd2, roll)
        up3 = rot(up2, fwd2, roll)
        return right3, up3, fwd2

    def rotation_matrices(self) -> np.ndarray:
        """Camera-to-world 3x3 per frame, columns = right, up, back (-forward), Three.js convention."""
        r, u, f = self.basis()
        return np.stack([r, u, -f], axis=-1)

    def quaternions(self) -> np.ndarray:
        """(N,4) x,y,z,w quaternions, continuous sign."""
        M = self.rotation_matrices()
        q = np.zeros((self.n, 4))
        for i, m in enumerate(M):
            tr = m[0, 0] + m[1, 1] + m[2, 2]
            if tr > 0:
                s = 0.5 / math.sqrt(tr + 1.0)
                q[i] = [(m[2, 1] - m[1, 2]) * s, (m[0, 2] - m[2, 0]) * s, (m[1, 0] - m[0, 1]) * s, 0.25 / s]
            elif m[0, 0] > m[1, 1] and m[0, 0] > m[2, 2]:
                s = 2.0 * math.sqrt(1.0 + m[0, 0] - m[1, 1] - m[2, 2])
                q[i] = [0.25 * s, (m[0, 1] + m[1, 0]) / s, (m[0, 2] + m[2, 0]) / s, (m[2, 1] - m[1, 2]) / s]
            elif m[1, 1] > m[2, 2]:
                s = 2.0 * math.sqrt(1.0 + m[1, 1] - m[0, 0] - m[2, 2])
                q[i] = [(m[0, 1] + m[1, 0]) / s, 0.25 * s, (m[1, 2] + m[2, 1]) / s, (m[0, 2] - m[2, 0]) / s]
            else:
                s = 2.0 * math.sqrt(1.0 + m[2, 2] - m[0, 0] - m[1, 1])
                q[i] = [(m[0, 2] + m[2, 0]) / s, (m[1, 2] + m[2, 1]) / s, 0.25 * s, (m[1, 0] - m[0, 1]) / s]
            if i and np.dot(q[i], q[i - 1]) < 0:
                q[i] = -q[i]
        return q / np.linalg.norm(q, axis=1, keepdims=True)

    def world_to_camera(self) -> np.ndarray:
        """(N,4,4) extrinsics, world -> camera (OpenCV-free: Three.js/OpenGL camera space)."""
        R = self.rotation_matrices()
        out = np.tile(np.eye(4), (self.n, 1, 1))
        Rt = np.transpose(R, (0, 2, 1))
        out[:, :3, :3] = Rt
        out[:, :3, 3] = -np.einsum("nij,nj->ni", Rt, self.pos)
        return out


# ----------------------------------------------------------------------------- context
@dataclass
class MoveContext:
    fps: float
    n: int
    cam0: np.ndarray            # starting camera position chosen by the planner
    subject: np.ndarray         # (N,3) subject anchor (centre of interest) per frame
    subject_h: float
    focal0: float
    seed: int = 0
    anime: bool = False
    subject_base: Optional[np.ndarray] = None  # (N,3) ground point under subject
    params: Dict = field(default_factory=dict)

    def u(self) -> np.ndarray:
        return np.linspace(0.0, 1.0, self.n)


Move = Callable[[MoveContext], Dict]


def _flat(ctx, pos=None, target=None, focal=None, roll=None):
    n = ctx.n
    return {
        "pos": np.repeat(ctx.cam0[None], n, 0) if pos is None else pos,
        "target": ctx.subject.copy() if target is None else target,
        "focal": np.full(n, ctx.focal0) if focal is None else focal,
        "roll": np.zeros(n) if roll is None else roll,
    }


def m_locked_off(ctx):
    # Locked frame: aim fixed at the first frame's point of interest; the subject moves inside the frame.
    return _flat(ctx, target=np.repeat(ctx.subject[:1], ctx.n, 0))


def m_pan(ctx):
    return _flat(ctx)  # fixed position, aim follows the subject


def m_tilt_reveal(ctx):
    """Vertical reveal: low fixed camera tilts from the subject's base up to its head."""
    u = ease(ctx.u(), ctx.params.get("ease", "in_out"))
    base = ctx.subject_base if ctx.subject_base is not None else ctx.subject - np.array([0, ctx.subject_h / 2, 0])
    top = base + np.array([0, ctx.subject_h * 0.92, 0])
    start = base + np.array([0, ctx.subject_h * ctx.params.get("from_frac", 0.08), 0])
    return _flat(ctx, target=start + (top - start) * u[:, None])


def _toward(ctx, amount):
    u = ease(ctx.u(), ctx.params.get("ease", "in_out"))
    d = ctx.subject[0] - ctx.cam0
    return ctx.cam0[None] + d[None] * (amount * u)[:, None]


def m_push_in(ctx):
    return _flat(ctx, pos=_toward(ctx, ctx.params.get("amount", 0.3)))


def m_pull_back(ctx):
    return _flat(ctx, pos=_toward(ctx, -ctx.params.get("amount", 0.45)))


def m_tracking(ctx):
    off = ctx.cam0 - ctx.subject[0]
    return _flat(ctx, pos=ctx.subject + off[None])


def m_side_tracking(ctx):
    # same rig as tracking; the planner places cam0 perpendicular to the subject's travel
    return m_tracking(ctx)


def m_crane(ctx, up=True):
    u = ease(ctx.u(), ctx.params.get("ease", "in_out"))
    dist = np.linalg.norm(ctx.cam0 - ctx.subject[0])
    secs = ctx.n / ctx.fps
    # crane reach (~12 m), speed and acceleration (smoothstep peak accel = 6*rise/T^2)
    rise = ctx.params.get("rise_m", float(np.clip(0.35 * dist, 1.0, min(12.0, 2.0 * secs, 0.55 * secs * secs))))
    if not up:
        rise = min(rise, max(0.5, ctx.cam0[1] - 1.0))
    dy = (u if up else 1 - u) * rise - (0 if up else rise)
    pos = np.repeat(ctx.cam0[None], ctx.n, 0)
    pos[:, 1] = np.maximum(0.2, pos[:, 1] + dy)
    return _flat(ctx, pos=pos)


def m_crane_up(ctx):
    return m_crane(ctx, True)


def m_crane_down(ctx):
    return m_crane(ctx, False)


def _orbit_pos(ctx, angle_deg, rise=0.0, pitch_over=False):
    u = ease(ctx.u(), ctx.params.get("ease", "in_out"))
    c = ctx.subject[0]
    off = ctx.cam0 - c
    r = math.hypot(off[0], off[2])
    a0 = math.atan2(off[2], off[0])
    a = a0 + np.radians(angle_deg) * u * ctx.params.get("direction", 1)
    y = off[1] + rise * u
    pos = np.stack([c[0] + r * np.cos(a), np.full_like(a, c[1]) + y, c[2] + r * np.sin(a)], -1)
    if pitch_over:  # camera goes over the top of the subject (impossible flip)
        el = np.pi * u
        pos = np.stack([c[0] + r * np.cos(a) * np.cos(el), c[1] + off[1] + r * np.sin(el), c[2] + r * np.sin(a) * np.cos(el)], -1)
    return pos


def m_orbit(ctx):
    return _flat(ctx, pos=_orbit_pos(ctx, ctx.params.get("angle_deg", 90.0)))


def m_arc(ctx):
    return _flat(ctx, pos=_orbit_pos(ctx, ctx.params.get("angle_deg", 35.0)))


def m_jib(ctx):
    d = m_crane(ctx, ctx.params.get("up", True))
    d["pos"] = d["pos"] + (_orbit_pos(ctx, ctx.params.get("angle_deg", 20.0)) - ctx.cam0[None]) * np.array([1, 0, 1])
    return d


def _whip(ctx, seconds):
    """Hold on A, whip to B. B = params['to'] (world point) or 90 degrees off the first aim."""
    n = ctx.n
    t = np.arange(n) / ctx.fps
    mid = ctx.params.get("at_s", min(ctx.n / ctx.fps * 0.5, ctx.n / ctx.fps - seconds))
    w = np.clip((t - mid) / seconds, 0, 1)
    w = ease(w, "snap")
    a = ctx.subject[0]
    if "to" in ctx.params:
        b = np.asarray(ctx.params["to"], float)
    else:
        v = a - ctx.cam0
        ang = np.radians(ctx.params.get("angle_deg", 90.0))
        b = ctx.cam0 + np.array([v[0] * math.cos(ang) - v[2] * math.sin(ang), v[1], v[0] * math.sin(ang) + v[2] * math.cos(ang)])
    va, vb = a - ctx.cam0, b - ctx.cam0
    # interpolate the aim direction on the horizontal circle so the whip is a pure yaw
    ya, yb = math.atan2(va[2], va[0]), math.atan2(vb[2], vb[0])
    dy = (yb - ya + math.pi) % (2 * math.pi) - math.pi
    yaw = ya + dy * w
    r = np.linalg.norm(va[[0, 2]])
    y = va[1] + (vb[1] - va[1]) * w
    tgt = ctx.cam0[None] + np.stack([r * np.cos(yaw), y, r * np.sin(yaw)], -1)
    return _flat(ctx, target=tgt), int(mid * ctx.fps)


def m_whip_pan(ctx):
    d, k = _whip(ctx, ctx.params.get("seconds", 0.25))
    d["events"] = {"whip_start": k}
    return d


def m_snap_pan(ctx):
    d, k = _whip(ctx, ctx.params.get("seconds", 0.12))
    d["events"] = {"whip_start": k}
    return d


def m_handheld(ctx):
    dist = np.linalg.norm(ctx.cam0 - ctx.subject[0])
    amp = ctx.params.get("amp", 0.012) * max(1.0, dist)
    amp = min(amp, ctx.params.get("max_amp_m", 0.06))
    pos = ctx.cam0[None] + _noise(ctx.n, ctx.seed, 0.6, ctx.fps) * amp
    d = _flat(ctx, pos=pos)
    d["shake"] = _noise(ctx.n, ctx.seed + 1, 1.3, ctx.fps) * ctx.params.get("rot_deg", 0.6)
    return d


def m_drone(ctx):
    """Aerial establishing: high, slow forward glide with a gentle descent, aiming at the location."""
    u = ease(ctx.u(), "in_out")
    fwd = ctx.subject[0] - ctx.cam0
    fwd[1] = 0
    secs = ctx.n / ctx.fps
    span = min(ctx.params.get("glide", 0.18) * np.linalg.norm(fwd), 6.0 * secs, 0.8 * secs * secs)  # slow glide
    pos = ctx.cam0[None] + _norm(fwd)[None] * (span * u)[:, None]
    drop = min(ctx.params.get("descend", 0.15) * ctx.cam0[1], 0.4 * secs * secs)
    pos[:, 1] = ctx.cam0[1] - drop * u
    return _flat(ctx, pos=pos, target=np.repeat(ctx.subject[:1], ctx.n, 0))


def m_parallax(ctx):
    """Truck sideways while holding the subject: foreground and background slide at different rates."""
    u = ease(ctx.u(), "in_out") - 0.5
    look = ctx.subject[0] - ctx.cam0
    side = _norm(np.cross(look, UP))
    dist = np.linalg.norm(look)
    span = ctx.params.get("span_m", 0.25 * dist)
    return _flat(ctx, pos=ctx.cam0[None] + side[None] * (span * u)[:, None])


def m_dutch(ctx):
    d = m_push_in(ctx) if ctx.params.get("creep", True) else _flat(ctx)
    if ctx.params.get("creep", True):
        d["pos"] = _toward(ctx, ctx.params.get("amount", 0.12))
    d["roll"] = np.full(ctx.n, ctx.params.get("roll_deg", 18.0))
    return d


def m_dolly_zoom(ctx):
    """Vertigo: dolly in while zooming out (or reverse); the subject's size stays constant."""
    amount = ctx.params.get("amount", 0.45)
    pos = _toward(ctx, amount if ctx.params.get("dolly_in", True) else -amount)
    d0 = np.linalg.norm(ctx.cam0 - ctx.subject[0])
    dt = np.linalg.norm(pos - ctx.subject[0], axis=1)
    return _flat(ctx, pos=pos, focal=ctx.focal0 * dt / d0)


def _zoom(ctx, ratio, seconds, at_s):
    t = np.arange(ctx.n) / ctx.fps
    w = np.clip((t - at_s) / max(seconds, 1e-3), 0, 1)
    w = ease(w, "in_out") if seconds > 1.5 / ctx.fps else (w > 0).astype(float)
    return ctx.focal0 * np.exp(math.log(ratio) * w)


def m_crash_zoom(ctx):
    at = ctx.params.get("at_s", 0.2 * ctx.n / ctx.fps)
    d = _flat(ctx, focal=_zoom(ctx, ctx.params.get("ratio", 2.5), ctx.params.get("seconds", 0.45), at))
    d["events"] = {"zoom_start": int(at * ctx.fps)}
    return d


def m_impact_zoom(ctx):
    at = ctx.params.get("at_s", 0.5 * ctx.n / ctx.fps)
    d = _flat(ctx, target=np.repeat(ctx.subject[:1], ctx.n, 0),
              focal=_zoom(ctx, ctx.params.get("ratio", 1.6), ctx.params.get("seconds", 0.12), at))
    d["events"] = {"zoom_start": int(at * ctx.fps)}
    return d


# ---- anime-only virtual camera moves (break physical camera rules on purpose) --------------
def m_impossible_flip(ctx):
    pos = _orbit_pos(ctx, ctx.params.get("angle_deg", 180.0), pitch_over=True)
    roll = np.degrees(np.pi * 2 * ease(ctx.u(), "in_out")) * ctx.params.get("roll_turns", 1.0)
    return _flat(ctx, pos=pos, roll=roll)


def m_spiral_orbit(ctx):
    """Power-up: energy spiral orbit rising around the subject."""
    rise = ctx.params.get("rise_m", ctx.subject_h * 0.8)
    return _flat(ctx, pos=_orbit_pos(ctx, ctx.params.get("angle_deg", 540.0), rise=rise))


def m_smash_zoom(ctx):
    """1-frame focal jump (e.g. 35 -> 120 mm onto eyes or fist). No real zoom lens can do this."""
    at = ctx.params.get("at_s", 0.4 * ctx.n / ctx.fps)
    ratio = ctx.params.get("ratio", 120.0 / 35.0)
    d = _flat(ctx, focal=_zoom(ctx, ratio, 0.0, at))
    d["events"] = {"zoom_start": int(at * ctx.fps)}
    d["cuts_inside"] = [int(at * ctx.fps)]
    return d


MOVES: Dict[str, Dict] = {
    # name: generator, physical (a real rig can do it), rig, description
    "locked_off":     {"fn": m_locked_off, "physical": True, "rig": "tripod", "desc": "Locked-off composition"},
    "pan":            {"fn": m_pan, "physical": True, "rig": "tripod", "desc": "Pan following the subject"},
    "vertical_reveal": {"fn": m_tilt_reveal, "physical": True, "rig": "tripod", "desc": "Low-angle tilt-up reveal"},
    "push_in":        {"fn": m_push_in, "physical": True, "rig": "dolly", "desc": "Dolly-in / push-in"},
    "pull_back":      {"fn": m_pull_back, "physical": True, "rig": "dolly", "desc": "Pull-back / dolly-out"},
    "tracking":       {"fn": m_tracking, "physical": True, "rig": "dolly", "desc": "Tracking shot"},
    "side_tracking":  {"fn": m_side_tracking, "physical": True, "rig": "dolly", "desc": "Side tracking"},
    "crane_up":       {"fn": m_crane_up, "physical": True, "rig": "crane", "desc": "Crane up"},
    "crane_down":     {"fn": m_crane_down, "physical": True, "rig": "crane", "desc": "Crane down"},
    "jib":            {"fn": m_jib, "physical": True, "rig": "crane", "desc": "Jib arc"},
    "orbit":          {"fn": m_orbit, "physical": True, "rig": "dolly", "desc": "Orbit"},
    "arc":            {"fn": m_arc, "physical": True, "rig": "dolly", "desc": "Arc shot"},
    "whip_pan":       {"fn": m_whip_pan, "physical": True, "rig": "tripod", "desc": "Whip pan"},
    "snap_pan":       {"fn": m_snap_pan, "physical": True, "rig": "tripod", "desc": "Snap pan"},
    "handheld":       {"fn": m_handheld, "physical": True, "rig": "handheld", "desc": "Handheld"},
    "drone":          {"fn": m_drone, "physical": True, "rig": "drone", "desc": "Drone / aerial establishing"},
    "parallax":       {"fn": m_parallax, "physical": True, "rig": "slider", "desc": "Parallax truck"},
    "dutch":          {"fn": m_dutch, "physical": True, "rig": "tripod", "desc": "Dutch angle"},
    "dolly_zoom":     {"fn": m_dolly_zoom, "physical": True, "rig": "dolly", "desc": "Dolly zoom (vertigo)"},
    "crash_zoom":     {"fn": m_crash_zoom, "physical": True, "rig": "tripod", "desc": "Crash zoom"},
    "impact_zoom":    {"fn": m_impact_zoom, "physical": True, "rig": "tripod", "desc": "Impact zoom"},
    "impossible_flip": {"fn": m_impossible_flip, "physical": False, "rig": "virtual", "desc": "Anime camera flip"},
    "spiral_orbit":   {"fn": m_spiral_orbit, "physical": False, "rig": "virtual", "desc": "Energy spiral orbit"},
    "smash_zoom":     {"fn": m_smash_zoom, "physical": False, "rig": "virtual", "desc": "1-frame smash zoom"},
}

# Modifiers applied on top of any move -------------------------------------------------------


def speed_ramp(path: CameraPath, slow_from: float = 0.35, slow_to: float = 0.65, factor: float = 0.25) -> CameraPath:
    """Time remap: normal speed, slow-motion window, normal speed (resampled so frame count is unchanged)."""
    n = path.n
    rate = np.ones(n)
    a, b = int(slow_from * n), int(slow_to * n)
    rate[a:b] = factor
    src = np.concatenate([[0], np.cumsum(rate)[:-1]])
    src = src / src[-1] * (n - 1)

    def rs(x):
        idx = np.arange(n)
        if x.ndim == 1:
            return np.interp(src, idx, x)
        return np.stack([np.interp(src, idx, x[:, i]) for i in range(x.shape[1])], -1)

    path.pos, path.target, path.focal_mm = rs(path.pos), rs(path.target), rs(path.focal_mm)
    path.roll_deg, path.shake_deg = rs(path.roll_deg), rs(path.shake_deg)
    if path.subject_base is not None:  # time remap applies to the whole scene, subject included
        path.subject_base, path.subject_anchor = rs(path.subject_base), rs(path.subject_anchor)
    path.moves.append("speed_ramp")
    path.events["ramp_slow"] = a
    return path


def impact_shake(path: CameraPath, impact_frame: int, delay_frames: int = 3, seconds: float = 0.6,
                 peak_deg: float = 1.6, seed: int = 0) -> CameraPath:
    """Controlled shake that starts AFTER the impact (camera reacts after the hit) and decays."""
    n = path.n
    start = min(n - 1, impact_frame + delay_frames)
    k = np.arange(n) - start
    env = np.where(k >= 0, np.exp(-np.maximum(k, 0) / max(1.0, seconds * path.fps / 3)), 0.0)
    # shake is sized to the frame: peak_deg is for a ~30 deg vertical field of view
    from .lens import SENSORS
    vfov = np.degrees(2 * np.arctan(SENSORS[path.sensor].height_mm / (2 * path.focal_mm)))
    scale = (vfov / 30.0)[:, None]
    path.shake_deg = path.shake_deg + _noise(n, seed + 7, 9.0, path.fps) * peak_deg * env[:, None] * scale
    path.events["reaction_start"] = int(start)
    path.moves.append("controlled_shake")
    return path


def build_move(name: str, ctx: MoveContext, sensor: str = "full_frame_16x9") -> CameraPath:
    spec = MOVES[name]
    d = spec["fn"](ctx)
    n = ctx.n
    return CameraPath(
        fps=ctx.fps, pos=np.asarray(d["pos"], float), target=np.asarray(d["target"], float),
        focal_mm=np.asarray(d["focal"], float), roll_deg=np.asarray(d["roll"], float),
        shake_deg=np.asarray(d.get("shake", np.zeros((n, 3))), float), sensor=sensor,
        moves=[name], physical=spec["physical"], events=dict(d.get("events", {})),
        cuts_inside=list(d.get("cuts_inside", [])),
    )
