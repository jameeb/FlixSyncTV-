"""Virtual lens system: sensor formats, field of view, depth of field, framing and perspective.

Focal length is never used alone. Framing comes from focal length + sensor + camera distance;
perspective (how big the background looks next to the subject) comes from camera distance only.
Thin-lens optics; distances in metres, focal lengths and sensor sizes in millimetres.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class Sensor:
    name: str
    width_mm: float
    height_mm: float
    coc_mm: float  # circle of confusion used for depth of field

    @property
    def aspect(self) -> float:
        return self.width_mm / self.height_mm


SENSORS: Dict[str, Sensor] = {
    # 36 x 20.25 mm is what the CreatorOne Previz Recorder (Three.js) uses: vfov = 2*atan(10.125/f).
    "full_frame_16x9": Sensor("full_frame_16x9", 36.0, 20.25, 0.030),
    "full_frame_3x2": Sensor("full_frame_3x2", 36.0, 24.0, 0.030),
    "super35_16x9": Sensor("super35_16x9", 24.89, 14.0, 0.025),
    "mft_16x9": Sensor("mft_16x9", 17.3, 9.73, 0.015),
    "imax_digital": Sensor("imax_digital", 70.4, 39.6, 0.050),
    # Anime virtual camera: same geometry as full frame, but depth of field is a stylistic choice, not optics.
    "anime_virtual": Sensor("anime_virtual", 36.0, 20.25, 0.030),
}

# Real prime set used to snap choices (anime is allowed to use any value).
PRIMES_MM: List[int] = [12, 14, 16, 18, 21, 24, 28, 32, 35, 40, 50, 65, 75, 85, 100, 120, 135, 150, 200, 300]

# Lens bands from the Master Cinematography Guide (live action and the anime virtual lens map).
LENS_BANDS: Dict[str, Dict] = {
    "ultra_wide":   {"mm": (12, 18),  "meaning": ["enormous scale", "distortion", "terror"]},
    "wide":         {"mm": (18, 24),  "meaning": ["scale", "chaos", "fear", "spectacle"]},
    "wide_action":  {"mm": (24, 24),  "meaning": ["energy", "chaos", "immersion"]},
    "hero":         {"mm": (35, 35),  "meaning": ["movement", "hero framing", "realism"]},
    "medium_wide":  {"mm": (24, 35),  "meaning": ["movement", "immersion", "action"]},
    "normal":       {"mm": (35, 50),  "meaning": ["realism", "clarity", "dialogue"]},
    "balanced":     {"mm": (50, 50),  "meaning": ["balanced perspective", "dialogue"]},
    "portrait":     {"mm": (50, 85),  "meaning": ["emotion", "intimacy", "tension"]},
    "emotion":      {"mm": (85, 85),  "meaning": ["emotion", "intimacy", "isolation"]},
    "tele":         {"mm": (100, 135), "meaning": ["compression", "tension", "perceived weight"]},
    "weight":       {"mm": (85, 135), "meaning": ["weight", "power", "compression"]},
    "long_tele":    {"mm": (135, 200), "meaning": ["isolation", "pressure"]},
    "pressure":     {"mm": (200, 300), "meaning": ["strong compression", "psychological pressure"]},
}


def band_for_mm(mm: float) -> str:
    """Name of the user's focal-length profile that a focal length falls in (Dec 21 spec)."""
    if mm < 19:
        return "12-18mm"
    if mm < 30:
        return "24mm"
    if mm < 43:
        return "35mm"
    if mm < 68:
        return "50mm"
    if mm < 93:
        return "85mm"
    if mm < 170:
        return "100-135mm"
    return "200mm+"


def snap_prime(mm: float) -> int:
    return min(PRIMES_MM, key=lambda p: abs(math.log(p / mm)))


def fov_deg(focal_mm: float, sensor: Sensor) -> Tuple[float, float]:
    """(horizontal, vertical) field of view in degrees."""
    h = 2 * math.degrees(math.atan(sensor.width_mm / (2 * focal_mm)))
    v = 2 * math.degrees(math.atan(sensor.height_mm / (2 * focal_mm)))
    return h, v


def frame_height_at(distance_m: float, focal_mm: float, sensor: Sensor) -> float:
    """World height (m) covered by the frame at a given distance."""
    return distance_m * sensor.height_mm / focal_mm


def distance_for_frame_height(frame_h_m: float, focal_mm: float, sensor: Sensor) -> float:
    """Camera distance that makes the frame cover frame_h_m metres at the subject."""
    return frame_h_m * focal_mm / sensor.height_mm


def projected_fraction(object_h_m: float, distance_m: float, focal_mm: float, sensor: Sensor) -> float:
    """Fraction of frame height an object fills at a distance."""
    return object_h_m / max(1e-6, frame_height_at(distance_m, focal_mm, sensor))


def depth_of_field(focal_mm: float, f_stop: float, focus_m: float, sensor: Sensor) -> Dict[str, float]:
    f = focal_mm / 1000.0
    c = sensor.coc_mm / 1000.0
    H = f * f / (f_stop * c) + f
    s = max(focus_m, f * 1.01)
    near = s * (H - f) / (H + s - 2 * f)
    far = s * (H - f) / (H - s) if s < H else float("inf")
    return {"hyperfocal_m": H, "near_m": near, "far_m": far,
            "total_m": (far - near) if far != float("inf") else float("inf")}


def compression_index(subject_distance_m: float, background_gap_m: float) -> float:
    """How 'stacked' the background looks: 0 = far apart (wide/close), 1 = flat (long lens from far away).
    Background-to-subject apparent size ratio = (Hb/Hs) * d/(d+gap). Depends on distance, not focal length."""
    d = max(subject_distance_m, 1e-6)
    return d / (d + max(background_gap_m, 0.0))


# Shot sizes as frame height in multiples of the subject's full height.
SHOT_SIZES: Dict[str, float] = {
    "ECU": 0.10,  # eyes / detail
    "CU": 0.22,   # face
    "MCU": 0.38,  # chest up
    "MS": 0.62,   # waist up
    "MLS": 0.95,  # knees up
    "FS": 1.25,   # full figure
    "WS": 3.0,    # figure in environment
    "EWS": 9.0,   # establishing
}


@dataclass
class LensChoice:
    focal_mm: float
    sensor: str
    f_stop: float
    focus_m: float
    distance_m: float
    shot_size: str
    fov_h_deg: float
    fov_v_deg: float
    dof_near_m: float
    dof_far_m: float
    band: str
    compression: float

    def to_dict(self) -> Dict:
        d = asdict(self)
        if d["dof_far_m"] == float("inf"):
            d["dof_far_m"] = None  # JSON-safe: infinite
        return d


def choose_lens(focal_mm: float, shot_size: str, subject_h_m: float, sensor_name: str = "full_frame_16x9",
                f_stop: float = 2.8, background_gap_m: float = 10.0, anime: bool = False,
                min_distance_m: float = 0.3) -> LensChoice:
    """Place the camera for a shot size with a given focal length (position follows lens, not the other way)."""
    sensor = SENSORS["anime_virtual" if anime and sensor_name == "full_frame_16x9" else sensor_name]
    fm = focal_mm if anime else float(snap_prime(focal_mm))
    frame_h = SHOT_SIZES[shot_size] * subject_h_m
    dist = max(min_distance_m, distance_for_frame_height(frame_h, fm, sensor))
    fh, fv = fov_deg(fm, sensor)
    dof = depth_of_field(fm, f_stop, dist, sensor)
    return LensChoice(fm, sensor.name, f_stop, dist, dist, shot_size, fh, fv, dof["near_m"], dof["far_m"],
                      band_for_mm(fm), compression_index(dist, background_gap_m))
