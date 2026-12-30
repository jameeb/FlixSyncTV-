"""Picture of one object -> a coloured 3D mesh (GLB), on the processor.

The reconstruction network is TripoSR (code MIT, weights MIT; Tripo AI & Stability AI). Everything
around it is CreatorOne's own: cutting the object out, framing it, cleaning and checking the mesh.

Needs:
  CREATORONE_TRIPOSR_CODE     folder of the TripoSR source (contains tsr/)
  CREATORONE_TRIPOSR_WEIGHTS  folder with config.yaml and model.ckpt
"""
from __future__ import annotations

import os
import sys
import time
import types

import numpy as np

from . import Adapter
from .. import geometry


def _weights():
    w = os.environ.get("CREATORONE_TRIPOSR_WEIGHTS", "")
    return [os.path.join(w, "config.yaml"), os.path.join(w, "model.ckpt")] if w else []


# ------------------------------------------------------------------ cut-out

def cutout(rgba_or_rgb: np.ndarray) -> np.ndarray:
    """-> mask (H,W) float 0..1 of the main object.

    Uses the picture's own transparency when it has some; otherwise separates the object from
    the background colour seen along the picture's border (plain studio backdrops), refined with
    OpenCV GrabCut. Pictures of busy scenes need a mask from the person instead."""
    import cv2
    im = rgba_or_rgb
    if im.ndim == 3 and im.shape[2] == 4:
        a = im[..., 3].astype(np.float32) / 255
        if 0.02 < (a > .5).mean() < 0.98:
            return a
        im = im[..., :3]
    h, w = im.shape[:2]
    border = np.concatenate([im[:4].reshape(-1, 3), im[-4:].reshape(-1, 3), im[:, :4].reshape(-1, 3), im[:, -4:].reshape(-1, 3)]).astype(np.float32)
    bg = np.median(border, 0)
    spread = np.percentile(np.abs(border - bg).max(1), 90)
    dist = np.abs(im.astype(np.float32) - bg).max(2)
    fg = (dist > max(18.0, spread * 2.5)).astype(np.uint8)
    gc = np.where(fg > 0, cv2.GC_PR_FGD, cv2.GC_PR_BGD).astype(np.uint8)
    gc[:3], gc[-3:], gc[:, :3], gc[:, -3:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD
    try:
        bgm, fgm = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
        cv2.grabCut(np.ascontiguousarray(im[..., :3]).astype(np.uint8), gc, None, bgm, fgm, 4, cv2.GC_INIT_WITH_MASK)
        fg = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    except cv2.error:
        pass
    n, lab, st, _ = cv2.connectedComponentsWithStats(fg)
    if n > 1:
        fg = (lab == 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))).astype(np.uint8)
    fg = cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(fg.astype(np.float32), (0, 0), 1.0)


def frame_object(rgb: np.ndarray, mask: np.ndarray, size: int = 512, fill: float = 0.85) -> np.ndarray:
    """Centre the object on a grey card the way the reconstruction network was trained."""
    import cv2
    ys, xs = np.where(mask > .5)
    if len(xs) < 50:
        raise ValueError("could not find an object in the picture (use a plain background or a transparent PNG)")
    cx, cy = (xs.min() + xs.max()) / 2, (ys.min() + ys.max()) / 2
    r = max(np.ptp(xs), np.ptp(ys)) / 2 / fill
    s = (size / 2) / r
    M = np.float32([[s, 0, size / 2 - cx * s], [0, s, size / 2 - cy * s]])
    im = cv2.warpAffine(rgb.astype(np.float32) / 255, M, (size, size), flags=cv2.INTER_AREA, borderValue=(1, 1, 1))
    a = cv2.warpAffine(mask.astype(np.float32), M, (size, size))[..., None]
    return ((im * a + .5 * (1 - a)) * 255).clip(0, 255).astype(np.uint8)


def front_silhouette_iou(mesh, mask: np.ndarray, size: int = 256) -> float:
    """How well the mesh, seen from the front, covers the object in the picture (0..1).
    Position and scale are taken out, so this checks shape and orientation only."""
    import cv2
    P = np.asarray(mesh.vertices)
    F = np.asarray(mesh.faces)
    u, v = P[:, 0], -P[:, 2]

    def box(img_pts):
        lo, hi = img_pts.min(0), img_pts.max(0)
        return lo, max(float((hi - lo).max()), 1e-9)
    lo, s = box(np.c_[u, v])
    sil = np.zeros((size, size), np.uint8)
    q = ((np.c_[u, v] - lo) / s * (size * .9) + size * .05).astype(np.int32)
    cv2.fillPoly(sil, list(q[F]), 1)
    ys, xs = np.where(mask > .5)
    if len(xs) == 0:
        return 0.0
    lo2, s2 = box(np.c_[xs, ys].astype(float))
    ref = np.zeros((size, size), np.uint8)
    q2 = ((np.c_[xs, ys] - lo2) / s2 * (size * .9) + size * .05).astype(np.int32).clip(0, size - 1)
    ref[q2[:, 1], q2[:, 0]] = 1
    ref = cv2.morphologyEx(ref, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    inter, union = np.logical_and(sil, ref).sum(), np.logical_or(sil, ref).sum()
    return round(float(inter / max(union, 1)), 3)


# ------------------------------------------------------------------ the network

_MODEL = None


def _load():
    global _MODEL
    if _MODEL is not None:
        return _MODEL
    import torch
    torch.set_num_threads(max(1, int(os.environ.get("CREATORONE_3D_THREADS", os.cpu_count() or 2))))
    # TripoSR imports two optional packages it does not need when called this way:
    # background removal (done above) and a CUDA marching-cubes (replaced by scikit-image).
    sys.modules.setdefault("rembg", types.ModuleType("rembg"))
    if "torchmcubes" not in sys.modules:
        m = types.ModuleType("torchmcubes")

        def marching_cubes(vol, thr):
            from skimage.measure import marching_cubes as mc
            v, f, _, _ = mc(vol.detach().cpu().numpy(), float(thr))
            return torch.from_numpy(v[:, ::-1].copy()).float(), torch.from_numpy(f.astype(np.int64).copy())
        m.marching_cubes = marching_cubes
        sys.modules["torchmcubes"] = m
    code = os.environ["CREATORONE_TRIPOSR_CODE"]
    if code not in sys.path:
        sys.path.insert(0, code)
    from tsr.system import TSR
    w = os.environ["CREATORONE_TRIPOSR_WEIGHTS"]
    model = TSR.from_pretrained(w, "config.yaml", "model.ckpt").eval()
    model.renderer.set_chunk_size(8192)
    _MODEL = model
    return model


def run(job: dict, work: str, progress, stop) -> dict:
    import cv2
    import torch
    from PIL import Image
    t0 = time.time()
    src = job["inputs"][0]
    im = cv2.imread(src, cv2.IMREAD_UNCHANGED)
    if im is None:
        raise ValueError("the reference picture could not be read")
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGR)
    rgb = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2RGB)
    rgba = np.dstack([rgb, im[..., 3]]) if im.shape[2] == 4 else rgb
    mask = cutout(rgba)
    card = frame_object(rgb, mask)
    cv2.imwrite(os.path.join(work, "input_card.png"), cv2.cvtColor(card, cv2.COLOR_RGB2BGR))
    progress(.10, "object cut out")
    if stop():
        raise RuntimeError("stopped")
    model = _load()
    progress(.25, "model loaded")
    res = int(job["options"].get("resolution", 192))
    res = min(max(res, 64), 320)
    with torch.inference_mode():
        codes = model([Image.fromarray(card)], device="cpu")
        progress(.60, "shape found")
        if stop():
            raise RuntimeError("stopped")
        raw = model.extract_mesh(codes, True, resolution=res, threshold=float(job["options"].get("threshold", 25.0)))[0]
    progress(.85, "surface extracted")
    mesh, cleaned = geometry.clean_mesh(raw, keep_largest=True)
    # TripoSR's world is z up with the input camera on +x looking at the origin. The scene
    # convention here is z up with the front facing -y (Blender's front view), so turn -90 deg about z.
    mesh.apply_transform(np.array([[0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], float))
    mesh = geometry.normalize(mesh, float(job["options"].get("size", 1.0)))
    report = geometry.validate_mesh(mesh)
    report["front_silhouette_iou"] = front_silhouette_iou(mesh, mask)
    if not report["usable"]:
        raise RuntimeError("the mesh failed its checks: " + "; ".join(report["problems"]))
    out = geometry.export(mesh, os.path.join(work, "asset.glb"))
    arts = [{"type": "glb", "name": "asset.glb", "path": out, "role": "asset"},
            {"type": "png", "name": "input_card.png", "path": os.path.join(work, "input_card.png"), "role": "input_preview"}]
    meta = {"mesh": report, "cleanup": cleaned, "resolution": res}
    # A lighter copy with a real texture image, for game engines and web viewers (needs Blender; skipped without it).
    faces = int(job["options"].get("light_faces", 20000))
    if faces > 0:
        from .. import texture
        progress(.92, "baking a textured light copy")
        try:
            meta["textured"] = texture.bake(out, os.path.join(work, "asset_textured.glb"), faces=faces,
                                            size=int(job["options"].get("texture_size", 1024)))
            arts.append({"type": "glb", "name": "asset_textured.glb", "path": os.path.join(work, "asset_textured.glb"), "role": "asset_light"})
            arts.append({"type": "png", "name": "asset_textured_colour.png", "path": meta["textured"].pop("texture"), "role": "texture"})
        except Exception as e:      # the dense model is still a full result
            meta["textured"] = {"skipped": str(e)[:300]}
    meta["seconds"] = round(time.time() - t0, 1)
    return {"artifacts": arts, "metadata": meta}


ADAPTER = Adapter(
    id="object_from_picture", tasks=("image_to_asset", "prop", "single_view_reconstruction"),
    summary="One picture of an object -> coloured mesh (GLB). Plain background or transparent PNG.",
    code_license="CreatorOne + TripoSR (MIT)", weights_license="TripoSR weights (MIT)",
    hardware="CPU: about 1 minute at resolution 192 on 2 cores (measured)", outputs=("glb",), origin="model",
    modules=("torch", "transformers", "einops", "omegaconf", "skimage", "trimesh", "cv2", "PIL"),
    env={"CREATORONE_TRIPOSR_CODE": "TripoSR source folder", "CREATORONE_TRIPOSR_WEIGHTS": "folder with config.yaml and model.ckpt"},
    files=_weights, run=run)
