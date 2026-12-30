"""One picture of a place -> a 3D set: coloured surface (GLB), point cloud (PLY) and the camera.

Depth comes from MoGe (code MIT, Microsoft; weights per their model card), run on the processor
through CreatorOne's existing wrapper (creatorone_memory/depth.py). Turning depth into a set,
cutting it at object edges, and checking it is CreatorOne's own code.

What it is: the part of the world the picture shows, in true proportions, ready for a camera
move in Blender. What it is not: the back of things or the rooms behind the walls.

Needs: CREATORONE_MOGE_SRC (MoGe source folder) and CREATORONE_MOGE_WEIGHTS (model.pt)
"""
from __future__ import annotations

import os
import time

import numpy as np

from . import Adapter
from .. import geometry


def run(job: dict, work: str, progress, stop) -> dict:
    import cv2
    from creatorone_memory import depth as moge
    t0 = time.time()
    im = cv2.imread(job["inputs"][0], cv2.IMREAD_COLOR)
    if im is None:
        raise ValueError("the reference picture could not be read")
    rgb = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    longest = int(job["options"].get("max_side", 960))
    if max(h, w) > longest:
        s = longest / max(h, w)
        rgb = cv2.resize(rgb, (int(w * s) // 2 * 2, int(h * s) // 2 * 2), interpolation=cv2.INTER_AREA)
        h, w = rgb.shape[:2]
    progress(.05, "reading depth")
    level = min(max(int(job["options"].get("detail", 9)), 0), 9)  # MoGe resolution level: 9 best, lower is faster
    d, f_norm = moge.estimate(rgb, level=level)
    if stop():
        raise RuntimeError("stopped")
    progress(.70, "depth found")
    fx = fy = float(f_norm) * w
    cx, cy = w / 2, h / 2
    valid = d > 0
    if valid.mean() < .05:
        raise RuntimeError("almost nothing in the picture has a readable depth")
    np.save(os.path.join(work, "depth.npy"), d.astype(np.float32))
    mesh = geometry.depth_to_mesh(d, rgb, fx, fy, cx, cy, step=int(job["options"].get("step", 2)),
                                  max_jump=float(job["options"].get("max_jump", 0.06)))
    mesh, cleaned = geometry.clean_mesh(mesh, min_component_faces=64)
    report = geometry.validate_mesh(mesh)
    if not report["usable"]:
        raise RuntimeError("the set failed its checks: " + "; ".join(report["problems"]))
    glb = geometry.export(mesh, os.path.join(work, "world.glb"))
    P = geometry.backproject(d, fx, fy, cx, cy)[valid]
    P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)
    ply = geometry.write_ply_points(os.path.join(work, "world_points.ply"), P[::3], rgb[valid][::3])
    cam = geometry.write_json(os.path.join(work, "camera.json"), {
        "convention": "scene: x right, y forward, z up; camera at origin looking along +y. world.glb is stored y up as glTF requires (Blender import restores these axes); world_points.ply keeps them",
        "width": w, "height": h, "fx": fx, "fy": fy, "cx": cx, "cy": cy,
        "horizontal_fov_deg": float(np.degrees(2 * np.arctan(w / 2 / fx))),
        "depth_range": [float(np.percentile(d[valid], 2)), float(np.percentile(d[valid], 98))],
        "units": "relative (MoGe scale)"})
    return {"artifacts": [{"type": "glb", "name": "world.glb", "path": glb, "role": "scene"},
                          {"type": "ply", "name": "world_points.ply", "path": ply, "role": "point_cloud"},
                          {"type": "json", "name": "camera.json", "path": cam, "role": "camera"},
                          {"type": "npy", "name": "depth.npy", "path": os.path.join(work, "depth.npy"), "role": "depth"}],
            "metadata": {"mesh": report, "cleanup": cleaned, "valid_depth_share": float(valid.mean()), "detail": level,
                         "seconds": round(time.time() - t0, 1)}}


ADAPTER = Adapter(
    id="depth_world", tasks=("image_to_world", "rgbd_sequence", "scene_generation"),
    summary="One picture of a place -> the visible part of it as a 3D set with its camera.",
    code_license="CreatorOne + MoGe (MIT)", weights_license="MoGe weights (see their model card; MIT at time of checking)",
    hardware="CPU: about 10 minutes per 640x360 picture on 2 cores (measured at full detail)", outputs=("glb", "ply", "json", "npy"), origin="model",
    modules=("torch", "cv2", "trimesh", "scipy"),
    env={"CREATORONE_MOGE_SRC": "MoGe source folder", "CREATORONE_MOGE_WEIGHTS": "MoGe model.pt"},
    files=lambda: [os.environ.get("CREATORONE_MOGE_WEIGHTS", "")], run=run)
