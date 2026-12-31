"""A 360-degree panorama of a place -> a surround set the camera can turn around in.

The idea follows WorldGen (ZiYang-xie/WorldGen, Apache-2.0): a panorama is the whole view from one spot, so
lifting it to 3D gives a set with no edge to turn past. WorldGen makes its panoramas with FLUX and reads depth with
its own panorama models on a GPU; here the panorama is one you supply (a picture, a 360 photo, a frame from
Blender's panoramic camera) and depth comes from MoGe on the processor, so no WorldGen code is used.

How: the panorama is cut into five ordinary pictures (front, right, back, left at eye level, and the ground), each a
little wider than a quarter so neighbours overlap; MoGe reads each one's depth; the overlaps tell how much to scale
each piece so their distances agree; the pieces, cut back to their own quarter, are joined into one set.
Sky has no depth and stays open (the scene's sky colour shows through).

Needs: CREATORONE_MOGE_SRC and CREATORONE_MOGE_WEIGHTS, like depth_world.
"""
from __future__ import annotations

import os
import time

import numpy as np

from . import Adapter
from .. import geometry

FACES = {"front": (0, 0), "right": (-90, 0), "back": (180, 0), "left": (90, 0), "ground": (0, -90)}   # (turn about z, tilt) in degrees
FOV = 100.0  # each piece sees 100 degrees: 5 degrees of overlap on every side of its own 90


def rot(yaw, pitch):
    a, b = np.radians(yaw), np.radians(pitch)
    Rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    Rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    return Rz @ Rx


def rays(n, fov=FOV):
    """the direction of each pixel of an n x n piece, camera looking along +y, z up, x right"""
    f = n / 2 / np.tan(np.radians(fov) / 2); u, v = np.meshgrid(np.arange(n) + .5, np.arange(n) + .5)
    return np.stack([(u - n / 2) / f, np.ones_like(u), -(v - n / 2) / f], -1), f


def sample(pano, dirs):
    """read the panorama along world directions (equirectangular: the middle of the picture looks along +y)"""
    import cv2
    H, W = pano.shape[:2]; x, y, z = dirs[..., 0], dirs[..., 1], dirs[..., 2]
    lon = np.arctan2(x, y); lat = np.arctan2(z, np.hypot(x, y))
    mx = ((lon / (2 * np.pi) + .5) * W - .5).astype(np.float32); my = ((.5 - lat / np.pi) * H - .5).astype(np.float32)
    return cv2.remap(pano, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)


def run(job: dict, work: str, progress, stop) -> dict:
    import cv2
    import trimesh
    from creatorone_memory import depth as moge
    t0 = time.time()
    pano = cv2.imread(job["inputs"][0], cv2.IMREAD_COLOR)
    if pano is None: raise ValueError("the panorama could not be read")
    h, w = pano.shape[:2]
    if abs(w / h - 2) > .15: raise ValueError("a 360 panorama is twice as wide as it is tall (equirectangular); this one is %dx%d" % (w, h))
    rgb = cv2.cvtColor(pano, cv2.COLOR_BGR2RGB)
    n = int(job["options"].get("face", 512)); level = min(max(int(job["options"].get("detail", 6)), 0), 9)
    d0, f = rays(n); pieces = {}
    for k, (name, (yaw, pitch)) in enumerate(FACES.items()):
        if stop(): raise RuntimeError("stopped")
        R = rot(yaw, pitch); dirs = d0 @ R.T; img = sample(rgb, dirs)
        d, _ = moge.estimate(img, level=level)
        if d.shape != (n, n): d = cv2.resize(d, (n, n), interpolation=cv2.INTER_NEAREST)
        dist = d * np.linalg.norm(d0, axis=-1)                 # depth along the view -> distance along each ray
        pieces[name] = {"R": R, "img": img, "dist": np.where(d > 0, dist, 0.0)}
        progress(.1 + .7 * (k + 1) / len(FACES), "depth of the %s piece" % name)
    # scale every piece to the front one through the overlaps (front -> right/left -> back; front -> ground)
    def ratio(a, b):
        A, B = pieces[a], pieces[b]; dirs = d0 @ A["R"].T; loc = dirs @ B["R"]            # A's rays seen from B
        k = loc[..., 1] > 1e-3; u = loc[..., 0] / np.where(k, loc[..., 1], 1) * f + n / 2; v = -loc[..., 2] / np.where(k, loc[..., 1], 1) * f + n / 2
        ok = k & (u >= 0) & (u < n) & (v >= 0) & (v < n) & (A["dist"] > 0)
        if ok.sum() < 50: return None
        db = B["dist"][v[ok].astype(int), u[ok].astype(int)] * np.linalg.norm(loc[ok], axis=-1) / np.linalg.norm(d0[v[ok].astype(int), u[ok].astype(int)], axis=-1)
        g = db > 0
        return float(np.median(A["dist"][ok][g] / db[g])) if g.sum() > 50 else None
    scale = {"front": 1.0}
    for a, b in (("front", "right"), ("front", "left"), ("right", "back"), ("front", "ground")):
        r = ratio(a, b); scale[b] = scale[a] * r if r else scale[a]
    if "back" in scale:
        r2 = ratio("left", "back")
        if r2: scale["back"] = float(np.sqrt(scale["back"] * scale["left"] * r2))      # both neighbours agree on the back
    meshes = []; lo = n / 2 - f * np.tan(np.radians(45)); hi = n / 2 + f * np.tan(np.radians(45))
    for name, p in pieces.items():
        dist = p["dist"] * scale[name]; z = dist / np.linalg.norm(d0, axis=-1)      # back to depth along the view
        keep = np.zeros_like(z, bool); a, b = int(np.floor(lo)), int(np.ceil(hi)); keep[a:b, a:b] = True
        z = np.where(keep, z, 0.0)
        m = geometry.depth_to_mesh(z, p["img"], f, f, n / 2, n / 2, step=int(job["options"].get("step", 2)), max_jump=float(job["options"].get("max_jump", .08)))
        V = np.asarray(m.vertices); V = V @ p["R"].T                                   # depth_to_mesh gives scene axes for a camera looking +y
        meshes.append(trimesh.Trimesh(V, m.faces, vertex_colors=m.visual.vertex_colors, process=False))
    mesh = trimesh.util.concatenate(meshes)
    mesh, cleaned = geometry.clean_mesh(mesh, min_component_faces=64)
    report = geometry.validate_mesh(mesh)
    if not report["usable"]: raise RuntimeError("the set failed its checks: " + "; ".join(report["problems"]))
    glb = geometry.export(mesh, os.path.join(work, "surround.glb"))
    cam = geometry.write_json(os.path.join(work, "camera.json"), {
        "convention": "scene: x right, y forward, z up; the panorama was taken at the origin; surround.glb is stored y up as glTF requires",
        "pieces": {k: {"turn_deg": FACES[k][0], "tilt_deg": FACES[k][1], "scale": round(scale[k], 4)} for k in FACES}, "units": "relative (MoGe scale, the front piece's)"})
    return {"artifacts": [{"type": "glb", "name": "surround.glb", "path": glb, "role": "scene"}, {"type": "json", "name": "camera.json", "path": cam, "role": "camera"}],
            "metadata": {"mesh": report, "cleanup": cleaned, "scales": {k: round(v, 4) for k, v in scale.items()}, "seconds": round(time.time() - t0, 1)}}


ADAPTER = Adapter(
    id="panorama_world", tasks=("panorama_to_world", "scene_generation"),
    summary="A 360 panorama -> a surround set to turn the camera around in (five pieces, scaled to agree, joined).",
    code_license="CreatorOne (idea after WorldGen, Apache-2.0) + MoGe (MIT)", weights_license="MoGe weights (see their model card)",
    hardware="CPU: five MoGe reads per panorama", outputs=("glb", "json"), origin="model",
    modules=("torch", "cv2", "trimesh", "scipy"),
    env={"CREATORONE_MOGE_SRC": "MoGe source folder", "CREATORONE_MOGE_WEIGHTS": "MoGe model.pt"},
    files=lambda: [os.environ.get("CREATORONE_MOGE_WEIGHTS", "")], run=run)
