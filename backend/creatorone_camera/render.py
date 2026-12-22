"""CPU previz renderer (numpy ray casting of the scene's boxes + textured ground). It exists so camera plans can
be watched, cut in Cinema Studios and measured with the v5b optical-flow motion meter before any generation.
Grey-box only: subjects are boxes at their real size and position."""
from __future__ import annotations

import os
import subprocess
from typing import Dict, List, Optional

import numpy as np

from . import lens as L
from .moves import CameraPath

COLORS = [(0.85, 0.35, 0.25), (0.25, 0.5, 0.85), (0.9, 0.8, 0.3), (0.5, 0.8, 0.4), (0.8, 0.5, 0.85)]


def scene_boxes(scene: Dict, extra_buildings: bool = True) -> List[Dict]:
    boxes = []
    for i, (sid, s) in enumerate(scene["subjects"].items()):
        h = float(s["height"])
        w = s.get("width") or (0.45 if h <= 3 else 0.4 * h)
        p = np.asarray(s["pos"], float)
        boxes.append({"min": p + np.array([-w / 2, 0, -w / 2]), "max": p + np.array([w / 2, h, w / 2]),
                      "col": COLORS[i % len(COLORS)], "stripe": max(0.15, h / 12)})
    for f in scene.get("foreground", []):
        p, h = np.asarray(f["pos"], float), float(f["height"])
        w = 0.5 if h < 2.5 else 0.8 * h
        boxes.append({"min": p + np.array([-w / 2, 0, -w / 2]), "max": p + np.array([w / 2, h, w / 2]),
                      "col": (0.92, 0.9, 0.82), "stripe": max(0.1, h / 8)})
    big = max(float(s["height"]) for s in scene["subjects"].values())
    if extra_buildings and big > 3:
        # background skyline only on the far side of the action line, so it never blocks the planned view
        subs = list(scene["subjects"].values())
        p0 = np.asarray(subs[0]["pos"], float)
        d = (np.asarray(subs[1]["pos"], float) - p0) if len(subs) > 1 else np.array([1.0, 0, 0])
        d = d / (np.linalg.norm(d) + 1e-9)
        n_cam = np.cross([0, 1.0, 0], d) * float(scene.get("camera_side", 1))
        rng = np.random.default_rng(11)
        placed = 0
        while placed < 26:
            r, a = rng.uniform(250, 900), rng.uniform(0, 2 * np.pi)
            c = p0 + np.array([np.cos(a) * r, 0, np.sin(a) * r])
            if np.dot(c - p0, n_cam) > -150:
                continue
            placed += 1
            w, h = rng.uniform(20, 60), rng.uniform(25, 120)
            boxes.append({"min": c + np.array([-w / 2, 0, -w / 2]), "max": c + np.array([w / 2, h, w / 2]),
                          "col": (0.55, 0.58, 0.62), "stripe": 4.0})
    return boxes


def render_path(p: CameraPath, boxes: List[Dict], width: int = 192, height: int = 108, ground_tile: float = 1.0,
                subject_track: Optional[np.ndarray] = None, subject_box_index: int = 0) -> np.ndarray:
    """Return uint8 frames (T, H, W, 3). If subject_track (N,3 ground points) is given, box `subject_box_index`
    moves along it."""
    s = L.SENSORS[p.sensor]
    r, u, f = p.basis()
    xs = (np.arange(width) + 0.5) / width * 2 - 1
    ys = 1 - (np.arange(height) + 0.5) / height * 2
    gx, gy = np.meshgrid(xs, ys)
    frames = np.zeros((p.n, height, width, 3), np.uint8)
    light = np.array([0.4, 0.8, -0.45])
    light /= np.linalg.norm(light)
    bmin0 = np.stack([b["min"] for b in boxes])
    bmax0 = np.stack([b["max"] for b in boxes])
    cols = np.array([b["col"] for b in boxes])
    stripes = np.array([b["stripe"] for b in boxes])
    for i in range(p.n):
        th = s.width_mm / (2 * p.focal_mm[i])
        tv = s.height_mm / (2 * p.focal_mm[i])
        d = f[i][None, None] + gx[..., None] * th * r[i][None, None] + gy[..., None] * tv * u[i][None, None]
        d = d.reshape(-1, 3)
        d /= np.linalg.norm(d, axis=1, keepdims=True)
        o = p.pos[i]
        bmin, bmax = bmin0.copy(), bmax0.copy()
        if subject_track is not None:
            off = subject_track[i] - subject_track[0]
            bmin[subject_box_index] += off
            bmax[subject_box_index] += off
        inv = 1.0 / np.where(np.abs(d) < 1e-9, 1e-9, d)
        t1 = (bmin[None] - o) * inv[:, None]
        t2 = (bmax[None] - o) * inv[:, None]
        tmin = np.minimum(t1, t2).max(-1)
        tmax = np.maximum(t1, t2).min(-1)
        hit = (tmax >= np.maximum(tmin, 0)) & (tmin > 0)
        tb = np.where(hit, tmin, np.inf)
        bi = tb.argmin(1)
        tbest = tb[np.arange(len(d)), bi]
        # ground
        tg = np.where(d[:, 1] < -1e-6, -o[1] / np.where(d[:, 1] < -1e-6, d[:, 1], -1), np.inf)
        img = np.zeros((len(d), 3))
        sky = d[:, 1] >= 0
        img[:] = np.array([0.62, 0.7, 0.8])[None] * (0.8 + 0.2 * np.clip(d[:, 1:2], 0, 1))
        use_g = (tg < tbest) & np.isfinite(tg)
        if use_g.any():
            P = o + d[use_g] * tg[use_g, None]
            chk = ((np.floor(P[:, 0] / ground_tile) + np.floor(P[:, 2] / ground_tile)) % 2)
            fog = np.exp(-tg[use_g] / (400 * ground_tile))
            g = (0.32 + 0.16 * chk)[:, None] * np.array([0.9, 1.0, 0.85])[None]
            img[use_g] = g * fog[:, None] + img[use_g] * (1 - fog[:, None])
        use_b = np.isfinite(tbest) & ~use_g
        if use_b.any():
            k = bi[use_b]
            P = o + d[use_b] * tbest[use_b, None]
            c = (bmin[k] + bmax[k]) / 2
            hs = (bmax[k] - bmin[k]) / 2
            q = (P - c) / hs
            ax = np.abs(q).argmax(1)
            nrm = np.zeros_like(P)
            nrm[np.arange(len(P)), ax] = np.sign(q[np.arange(len(P)), ax])
            shade = 0.45 + 0.55 * np.clip(nrm @ light, 0, 1)
            band = (np.floor(P[:, 1] / stripes[k]) % 2) * 0.18 + 0.82
            img[use_b] = cols[k] * (shade * band)[:, None]
        frames[i] = (np.clip(img, 0, 1) * 255).reshape(height, width, 3).astype(np.uint8)
    return frames


def write_mp4(frames: np.ndarray, path: str, fps: float) -> str:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    t, h, w, _ = frames.shape
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", f"{fps}", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "veryfast",
           path]
    subprocess.run(cmd, input=frames.tobytes(), check=True)
    return path


def render_plan(plan, out_dir: str, width: int = 192, height: int = 108, npy: bool = True) -> List[Dict]:
    boxes = scene_boxes(plan.scene)
    ids = list(plan.scene["subjects"])
    big = max(float(s["height"]) for s in plan.scene["subjects"].values())
    tile = 1.0 if big <= 3 else 8.0
    out = []
    for shot, p in zip(plan.shots, plan.paths):
        idx = ids.index(shot["subject"])
        moving = plan.scene["beats"] and any(b["id"] == shot["beat_id"] and b.get("move_to") is not None
                                             for b in plan.scene["beats"])
        fr = render_path(p, boxes, width, height, tile, p.subject_base if moving else None, idx)
        base = os.path.join(out_dir, shot["shot_id"])
        write_mp4(fr, base + ".mp4", p.fps)
        if npy:
            np.save(base + ".npy", fr)
        out.append({"shot_id": shot["shot_id"], "mp4": base + ".mp4", "frames": int(fr.shape[0])})
    return out
