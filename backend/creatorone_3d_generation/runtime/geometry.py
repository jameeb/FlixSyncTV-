"""Shared geometry steps every 3D adapter ends with: clean the mesh, check it, export it.

CreatorOne's own code on top of trimesh (MIT), NumPy, OpenCV (Apache-2.0) and scikit-image (BSD).
Nothing here needs a graphics card.
"""
from __future__ import annotations

import json
import os
from typing import Optional

import numpy as np


def _trimesh():
    import trimesh
    return trimesh


# ------------------------------------------------------------------ cleanup and validation

def clean_mesh(mesh, keep_largest: bool = False, min_component_faces: int = 32):
    """Merge duplicate vertices, drop broken and duplicate faces, drop tiny loose pieces,
    fix winding and normals. Returns (mesh, what_was_done)."""
    tm = _trimesh()
    done = {}
    v0, f0 = len(mesh.vertices), len(mesh.faces)
    mesh = mesh.copy()
    mesh.merge_vertices()
    nondeg = mesh.nondegenerate_faces() if hasattr(mesh, "nondegenerate_faces") else np.ones(len(mesh.faces), bool)
    mesh.update_faces(nondeg)
    mesh.update_faces(mesh.unique_faces())
    mesh.remove_unreferenced_vertices()
    parts = mesh.split(only_watertight=False)
    if len(parts) > 1:
        parts = sorted(parts, key=lambda p: len(p.faces), reverse=True)
        keep = parts[:1] if keep_largest else [p for p in parts if len(p.faces) >= min_component_faces] or parts[:1]
        done["dropped_pieces"] = len(parts) - len(keep)
        mesh = tm.util.concatenate(keep) if len(keep) > 1 else keep[0]
    tm.repair.fix_winding(mesh)
    tm.repair.fix_normals(mesh, multibody=True)
    done.update(vertices_before=v0, faces_before=f0, vertices_after=len(mesh.vertices), faces_after=len(mesh.faces))
    return mesh, done


def validate_mesh(mesh) -> dict:
    """Facts about a mesh that decide whether it can go on to Studio / Blender."""
    faces = np.asarray(mesh.faces)
    verts = np.asarray(mesh.vertices)
    report = {
        "vertices": int(len(verts)), "faces": int(len(faces)),
        "finite": bool(np.isfinite(verts).all()) if len(verts) else False,
        "watertight": bool(mesh.is_watertight) if len(faces) else False,
        "winding_consistent": bool(mesh.is_winding_consistent) if len(faces) else False,
        "components": int(len(mesh.split(only_watertight=False))) if len(faces) else 0,
        "bounds": np.asarray(mesh.bounds).round(5).tolist() if len(verts) else None,
        "has_colors": bool(getattr(mesh.visual, "kind", None) in ("vertex", "face", "texture")),
    }
    if len(faces):
        e = np.sort(mesh.edges_sorted, axis=1)
        _, counts = np.unique(e, axis=0, return_counts=True)
        report["non_manifold_edges"] = int((counts > 2).sum())
        report["boundary_edges"] = int((counts == 1).sum())
        report["degenerate_faces"] = int((mesh.area_faces <= 1e-14).sum())
    problems = []
    if report["faces"] == 0:
        problems.append("no surface")
    if not report["finite"]:
        problems.append("non-finite coordinates")
    if report.get("degenerate_faces"):
        problems.append(f"{report['degenerate_faces']} degenerate faces")
    report["usable"] = not problems
    report["problems"] = problems
    return report


def normalize(mesh, size: float = 1.0):
    """Centre on the ground (lowest point at z=0) and scale so the longest side is `size`."""
    mesh = mesh.copy()
    lo, hi = mesh.bounds
    s = size / max(float((hi - lo).max()), 1e-9)
    mesh.apply_translation([-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]])
    mesh.apply_scale(s)
    return mesh


# glTF is y up (https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units):
# scene (x right, y forward, z up) -> glTF (x right, y up, z toward the viewer). Blender's importer
# turns it back, so a .glb opened in Blender or the 3D Studio stands upright.
SCENE_TO_GLTF = np.array([[1, 0, 0, 0], [0, 0, 1, 0], [0, -1, 0, 0], [0, 0, 0, 1]], dtype=float)


def srgb_to_linear(c):
    c = np.asarray(c, dtype=float)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=float), 0, 1)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def export(mesh, path: str) -> str:
    """Writes a mesh given in scene axes. .glb/.gltf files are converted to glTF's y-up axes;
    every other format keeps the scene axes."""
    if os.path.splitext(path)[1].lower() in (".glb", ".gltf"):
        mesh = mesh.copy()
        mesh.apply_transform(SCENE_TO_GLTF)
        if getattr(mesh.visual, "kind", None) == "vertex":   # glTF COLOR_0 is linear light; ours are screen (sRGB) values
            vc = np.asarray(mesh.visual.vertex_colors).copy()
            vc[:, :3] = np.round(255 * srgb_to_linear(vc[:, :3] / 255.0)).astype(np.uint8)
            mesh.visual.vertex_colors = vc
    mesh.export(path)
    return path


# ------------------------------------------------------------------ depth -> surface

def backproject(depth: np.ndarray, fx: float, fy: float, cx: float, cy: float) -> np.ndarray:
    """(H,W) depth along the camera axis -> (H,W,3) points in camera space (x right, y down, z forward)."""
    h, w = depth.shape
    u, v = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    z = depth.astype(np.float32)
    return np.dstack([(u - cx) * z / fx, (v - cy) * z / fy, z])


def depth_to_mesh(depth: np.ndarray, rgb: Optional[np.ndarray], fx: float, fy: float, cx: float, cy: float,
                  step: int = 2, max_jump: float = 0.08):
    """A coloured surface from a depth map. Triangles that would bridge a depth jump (an object's
    edge against the background) are left out, so objects do not melt into walls.
    `max_jump` is the largest allowed relative depth change inside one triangle."""
    tm = _trimesh()
    d = depth[::step, ::step].astype(np.float32)
    h, w = d.shape
    P = backproject(d, fx / step, fy / step, cx / step, cy / step).reshape(-1, 3)
    # camera space -> scene space with z up: x right, y forward, z up
    P = np.stack([P[:, 0], P[:, 2], -P[:, 1]], 1)
    idx = np.arange(h * w).reshape(h, w)
    a, b, c, dd = idx[:-1, :-1], idx[:-1, 1:], idx[1:, :-1], idx[1:, 1:]
    flat = d.ravel()
    faces = []
    for tri in ((a, c, b), (b, c, dd)):
        t = np.stack([x.ravel() for x in tri], 1)
        z = flat[t]
        ok = (z > 0).all(1) & np.isfinite(z).all(1)
        zmin = np.where(ok, z.min(1), 1)
        ok &= (z.max(1) - zmin) / np.maximum(zmin, 1e-6) <= max_jump
        faces.append(t[ok])
    F = np.concatenate(faces)
    colors = None
    if rgb is not None:
        col = rgb[::step, ::step].reshape(-1, 3)
        colors = np.c_[col, np.full(len(col), 255)].astype(np.uint8)
    mesh = tm.Trimesh(vertices=P, faces=F, vertex_colors=colors, process=False)
    mesh.remove_unreferenced_vertices()
    return mesh


# ------------------------------------------------------------------ points -> surface

def points_to_mesh(points: np.ndarray, colors: Optional[np.ndarray] = None, voxels: int = 96, blur: float = 1.2):
    """A closed surface around a point cloud: points are splatted into a voxel grid, smoothed,
    and the iso-surface is extracted with marching cubes. Good for dense clouds of one object."""
    tm = _trimesh()
    from scipy.ndimage import gaussian_filter
    from skimage.measure import marching_cubes
    p = np.asarray(points, np.float64)
    lo, hi = p.min(0), p.max(0)
    pad = (hi - lo).max() * 0.08 + 1e-9
    lo, hi = lo - pad, hi + pad
    size = (hi - lo).max() / (voxels - 1)
    dims = np.ceil((hi - lo) / size).astype(int) + 1
    grid = np.zeros(dims, np.float32)
    ijk = np.clip(np.round((p - lo) / size).astype(int), 0, dims - 1)
    np.add.at(grid, tuple(ijk.T), 1.0)
    grid = gaussian_filter(grid, blur)
    level = max(float(grid.max()) * 0.12, 1e-6)
    v, f, _, _ = marching_cubes(grid, level)
    mesh = tm.Trimesh(vertices=v * size + lo, faces=f, process=True)
    if colors is not None and len(colors) == len(p):
        from scipy.spatial import cKDTree
        _, j = cKDTree(p).query(mesh.vertices, k=1)
        c = np.asarray(colors)[j]
        mesh.visual.vertex_colors = np.c_[c[:, :3], np.full(len(c), 255)].astype(np.uint8)
    return mesh


def write_ply_points(path: str, points: np.ndarray, colors: Optional[np.ndarray] = None) -> str:
    tm = _trimesh()
    pc = tm.PointCloud(np.asarray(points, np.float64),
                       colors=None if colors is None else np.c_[np.asarray(colors)[:, :3], np.full(len(colors), 255)].astype(np.uint8))
    pc.export(path)
    return path


def write_json(path: str, data) -> str:
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    return path
