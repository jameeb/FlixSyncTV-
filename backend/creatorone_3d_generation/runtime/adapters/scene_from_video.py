"""Video (or a run of pictures) of a place -> the camera's path and a sparse 3D point cloud.

CreatorOne's own implementation on OpenCV (Apache-2.0): keyframe choice by sharpness and
movement, SIFT features, the essential matrix for the first pair, then each new keyframe placed
against already-known 3D points (PnP), new points triangulated and kept only if they reproject
well. The lens is either given or found by testing a range of fields of view.

Outputs use the scene convention (x right, y forward, z up). Camera matrices are Blender's
camera convention (the camera looks down its own -Z with +Y up), so the path can be loaded
straight onto a Blender camera. Scale is relative: one unit is the distance between the
first two keyframes unless the person gives a real measurement.
"""
from __future__ import annotations

import math
import os
import time

import numpy as np

from . import Adapter
from .. import geometry

# OpenCV camera space (x right, y down, z forward) -> scene space (x right, y forward, z up)
C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
FLIP = np.diag([1.0, -1.0, -1.0])  # OpenCV camera axes -> Blender camera axes


def read_frames(paths: list[str], max_side: int = 960, max_frames: int = 900):
    import cv2
    frames = []
    if len(paths) == 1 and os.path.splitext(paths[0])[1].lower() in (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"):
        cap = cv2.VideoCapture(paths[0])
        fps = cap.get(cv2.CAP_PROP_FPS) or 24
        total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        every = max(1, int(math.ceil(total / max_frames))) if total else 1
        i = 0
        while True:
            ok, im = cap.read()
            if not ok:
                break
            if i % every == 0:
                frames.append((i, im))
            i += 1
        cap.release()
    else:
        fps = 24
        for i, p in enumerate(paths[:max_frames]):
            im = cv2.imread(p, cv2.IMREAD_COLOR)
            if im is not None:
                frames.append((i, im))
    out = []
    for i, im in frames:
        h, w = im.shape[:2]
        if max(h, w) > max_side:
            s = max_side / max(h, w)
            im = cv2.resize(im, (int(w * s), int(h * s)), interpolation=cv2.INTER_AREA)
        out.append((i, im))
    return out, fps


class Features:
    def __init__(self, n=4000):
        import cv2
        self.sift = cv2.SIFT_create(nfeatures=n)
        self.matcher = cv2.BFMatcher(cv2.NORM_L2)

    def detect(self, im):
        import cv2
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        kp, des = self.sift.detectAndCompute(g, None)
        pts = np.float32([k.pt for k in kp]) if kp else np.zeros((0, 2), np.float32)
        return pts, des

    def match(self, d1, d2, ratio=0.75):
        if d1 is None or d2 is None or len(d1) < 2 or len(d2) < 2:
            return np.zeros((0, 2), int)
        m = self.matcher.knnMatch(d1, d2, k=2)
        good = [(a.queryIdx, a.trainIdx) for a, b in (x for x in m if len(x) == 2) if a.distance < ratio * b.distance]
        if not good:
            return np.zeros((0, 2), int)
        g = np.array(good, int)
        # one-to-one
        _, keep = np.unique(g[:, 1], return_index=True)
        return g[np.sort(keep)]


def pick_keyframes(frames, feats: Features, min_move=0.035, max_keys=80):
    import cv2
    sharp = np.array([cv2.Laplacian(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), cv2.CV_32F).var() for _, im in frames])
    ok = sharp >= 0.35 * np.median(sharp)
    keys = []
    last = None
    w = frames[0][1].shape[1]
    for j, (i, im) in enumerate(frames):
        if not ok[j]:
            continue
        pts, des = feats.detect(im)
        if last is None:
            keys.append((i, im, pts, des)); last = keys[-1]; continue
        m = feats.match(last[3], des)
        if len(m) < 30:
            keys.append((i, im, pts, des)); last = keys[-1]; continue
        move = np.median(np.linalg.norm(last[2][m[:, 0]] - pts[m[:, 1]], axis=1)) / w
        if move >= min_move:
            keys.append((i, im, pts, des)); last = keys[-1]
    if keys and keys[-1][0] != frames[-1][0] and ok[-1]:
        i, im = frames[-1]; pts, des = feats.detect(im)
        m = feats.match(keys[-1][3], des)
        if len(m) >= 30 and np.median(np.linalg.norm(keys[-1][2][m[:, 0]] - pts[m[:, 1]], axis=1)) / w > min_move * .4:
            keys.append((i, im, pts, des))
    if len(keys) > max_keys:
        sel = np.linspace(0, len(keys) - 1, max_keys).round().astype(int)
        keys = [keys[k] for k in sel]
    return keys


def _K(f, w, h):
    return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1]], float)


def _two_view(p1, p2, K):
    import cv2
    E, inl = cv2.findEssentialMat(p1, p2, K, cv2.RANSAC, 0.999, 1.0)
    if E is None or E.shape != (3, 3):
        return None
    n, R, t, inl2 = cv2.recoverPose(E, p1, p2, K, mask=inl.copy())
    return R, t.ravel(), inl2.ravel() > 0, n


def _triangulate(K, P1, P2, x1, x2):
    import cv2
    X = cv2.triangulatePoints(K @ P1, K @ P2, x1.T.astype(np.float64), x2.T.astype(np.float64))
    return (X[:3] / X[3]).T


def _reproj(K, Rt, X, x):
    Xc = (Rt[:, :3] @ X.T + Rt[:, 3:4]).T
    z = Xc[:, 2]
    uv = (K @ Xc.T).T
    uv = uv[:, :2] / np.where(np.abs(uv[:, 2:3]) < 1e-9, 1e-9, uv[:, 2:3])
    return np.linalg.norm(uv - x, axis=1), z


def choose_focal(keys, feats, w, h, fov_range=(35, 95), steps=13):
    """Pick the field of view whose two-view geometry explains the first keyframe pairs best."""
    pairs = []
    for a, b in zip(keys[:6], keys[1:7]):
        m = feats.match(a[3], b[3])
        if len(m) >= 40:
            pairs.append((a[2][m[:, 0]], b[2][m[:, 1]]))
    if not pairs:
        return w / 2 / math.tan(math.radians(60) / 2), {}
    scores = {}
    for fov in np.linspace(fov_range[0], fov_range[1], steps):
        f = w / 2 / math.tan(math.radians(fov) / 2); K = _K(f, w, h); errs = []
        for p1, p2 in pairs:
            r = _two_view(p1, p2, K)
            if r is None or r[2].sum() < 20:
                errs.append(5.0); continue
            R, t, inl, _ = r
            X = _triangulate(K, np.eye(3, 4), np.c_[R, t], p1[inl], p2[inl])
            e1, z1 = _reproj(K, np.eye(3, 4), X, p1[inl]); e2, z2 = _reproj(K, np.c_[R, t], X, p2[inl])
            good = (z1 > 0) & (z2 > 0)
            errs.append(float(np.median(np.r_[e1[good], e2[good]])) + 3.0 * (1 - good.mean()) if good.any() else 5.0)
        scores[round(float(fov), 1)] = float(np.mean(errs))
    best = min(scores, key=scores.get)
    return w / 2 / math.tan(math.radians(best) / 2), scores


def reconstruct(keys, feats, K, min_parallax_deg=1.0, max_err=2.0):
    """Returns world-from-camera poses (OpenCV convention) per keyframe and a sparse cloud."""
    import cv2
    n = len(keys)
    Rt = [None] * n
    Rt[0] = np.eye(3, 4)
    pt3d = [dict() for _ in range(n)]  # keypoint index -> point id, per keyframe
    X, colors = [], []

    def add_points(a, b, m):
        Pa, Pb = Rt[a], Rt[b]
        xa, xb = keys[a][2][m[:, 0]], keys[b][2][m[:, 1]]
        Xn = _triangulate(K, Pa, Pb, xa, xb)
        ea, za = _reproj(K, Pa, Xn, xa); eb, zb = _reproj(K, Pb, Xn, xb)
        ca = -Pa[:, :3].T @ Pa[:, 3]; cb = -Pb[:, :3].T @ Pb[:, 3]
        va, vb = Xn - ca, Xn - cb
        cosang = (va * vb).sum(1) / (np.linalg.norm(va, axis=1) * np.linalg.norm(vb, axis=1) + 1e-12)
        par = np.degrees(np.arccos(np.clip(cosang, -1, 1)))
        good = (za > 0) & (zb > 0) & (ea < max_err) & (eb < max_err) & (par > min_parallax_deg)
        for k in np.where(good)[0]:
            ia, ib = int(m[k, 0]), int(m[k, 1])
            if ia in pt3d[a]:
                pt3d[b][ib] = pt3d[a][ia]; continue
            pid = len(X); X.append(Xn[k])
            u, v = keys[b][2][ib].round().astype(int)
            colors.append(keys[b][1][min(max(v, 0), keys[b][1].shape[0] - 1), min(max(u, 0), keys[b][1].shape[1] - 1)][::-1])
            pt3d[a][ia] = pid; pt3d[b][ib] = pid
        return int(good.sum())

    m01 = feats.match(keys[0][3], keys[1][3])
    r = _two_view(keys[0][2][m01[:, 0]], keys[1][2][m01[:, 1]], K)
    if r is None:
        raise RuntimeError("the first two keyframes do not share enough of the scene")
    R, t, inl, _ = r
    Rt[1] = np.c_[R, t / max(np.linalg.norm(t), 1e-12)]
    add_points(0, 1, m01[inl])
    stats = [{"keyframe": 1, "method": "essential", "inliers": int(inl.sum())}]
    for k in range(2, n):
        m = feats.match(keys[k - 1][3], keys[k][3])
        obj, img = [], []
        for ia, ib in m:
            pid = pt3d[k - 1].get(int(ia))
            if pid is not None:
                obj.append(X[pid]); img.append(keys[k][2][ib])
        placed = False
        if len(obj) >= 12:
            ok, rv, tv, inl_p = cv2.solvePnPRansac(np.array(obj, np.float64), np.array(img, np.float64), K, None,
                                                    iterationsCount=300, reprojectionError=2.0, confidence=0.999,
                                                    flags=cv2.SOLVEPNP_EPNP)
            if ok and inl_p is not None and len(inl_p) >= 10:
                o, im_ = np.array(obj)[inl_p.ravel()], np.array(img)[inl_p.ravel()]
                rv, tv = cv2.solvePnPRefineLM(o, im_, K, None, rv, tv)
                Rt[k] = np.c_[cv2.Rodrigues(rv)[0], tv.ravel()]
                stats.append({"keyframe": k, "method": "pnp", "inliers": int(len(inl_p)), "known_points": len(obj)}); placed = True
        if not placed:
            r = _two_view(keys[k - 1][2][m[:, 0]], keys[k][2][m[:, 1]], K) if len(m) >= 20 else None
            if r is None:
                stats.append({"keyframe": k, "method": "lost"}); Rt = Rt[:k]; keys = keys[:k]; break
            R, t, inl, _ = r
            prev = Rt[k - 1]
            step = np.linalg.norm((-Rt[k - 1][:, :3].T @ Rt[k - 1][:, 3]) - (-Rt[k - 2][:, :3].T @ Rt[k - 2][:, 3]))
            Rnew = R @ prev[:, :3]; tnew = R @ prev[:, 3] + t / max(np.linalg.norm(t), 1e-12) * step
            Rt[k] = np.c_[Rnew, tnew]
            stats.append({"keyframe": k, "method": "essential_scaled", "inliers": int(inl.sum())})
        add_points(k - 1, k, m)
    obs = [(k, pid, float(keys[k][2][kp][0]), float(keys[k][2][kp][1])) for k in range(len(Rt)) for kp, pid in pt3d[k].items()]
    return Rt, (np.array(X) if X else np.zeros((0, 3))), (np.array(colors) if colors else np.zeros((0, 3))), stats, keys, obs


def to_scene(Rt_cv):
    """OpenCV world-from-camera [R|t] (world = first camera) -> Blender camera_to_world 4x4 in scene axes."""
    out = []
    for Rt in Rt_cv:
        R, t = Rt[:, :3], Rt[:, 3]
        c2w_R = R.T; c2w_c = -R.T @ t
        M = np.eye(4)
        M[:3, :3] = C @ c2w_R @ FLIP
        M[:3, 3] = C @ c2w_c
        out.append(M)
    return out


def run(job: dict, work: str, progress, stop) -> dict:
    t0 = time.time()
    frames, fps = read_frames(job["inputs"], int(job["options"].get("max_side", 960)))
    if len(frames) < 3:
        raise ValueError("need a video or at least 3 pictures")
    h, w = frames[0][1].shape[:2]
    feats = Features(int(job["options"].get("features", 4000)))
    progress(.05, f"{len(frames)} frames read")
    keys = pick_keyframes(frames, feats, float(job["options"].get("min_move", 0.035)))
    if len(keys) < 3:
        raise RuntimeError("the camera hardly moves; 3D needs the camera to travel, not only turn")
    progress(.25, f"{len(keys)} keyframes")
    if stop():
        raise RuntimeError("stopped")
    if job["options"].get("focal_px"):
        f, fov_scores = float(job["options"]["focal_px"]), {}
    elif job["options"].get("fov_deg"):
        f, fov_scores = w / 2 / math.tan(math.radians(float(job["options"]["fov_deg"])) / 2), {}
    else:
        f, fov_scores = choose_focal(keys, feats, w, h)
    K = _K(f, w, h)
    progress(.40, "lens found")
    Rt, X, col, stats, keys, obs = reconstruct(keys, feats, K)
    if stop():
        raise RuntimeError("stopped")
    from .. import dense
    ba = None
    if job["options"].get("bundle_adjust", True) and len(Rt) >= 3 and len(X) >= 20:
        progress(.55, "tightening cameras and points together")
        Rt, X, ba = dense.bundle_adjust(K, Rt, X, obs)
    if stop():
        raise RuntimeError("stopped")
    progress(.65, f"{len(Rt)} cameras placed, {len(X)} points")
    mats = to_scene(Rt)
    P = (C @ X.T).T if len(X) else X
    if len(P) > 50:  # drop far outliers
        med = np.median(P, 0); d = np.linalg.norm(P - med, axis=1); keep = d < np.percentile(d, 98) * 1.5
        P, col = P[keep], col[keep]
    cams = {"convention": "scene axes x right, y forward, z up; matrices are Blender camera_to_world",
            "units": "relative: 1 = distance between the first two keyframes",
            "width": w, "height": h, "focal_px": f, "horizontal_fov_deg": math.degrees(2 * math.atan(w / 2 / f)),
            "fps": fps, "keyframes": [{"frame": int(keys[i][0]), "camera_to_world": mats[i].round(6).tolist()} for i in range(len(mats))]}
    geometry.write_json(os.path.join(work, "camera_path.json"), cams)
    arts = [{"type": "json", "name": "camera_path.json", "path": os.path.join(work, "camera_path.json"), "role": "camera_path"}]
    if len(P):
        arts.append({"type": "ply", "name": "points.ply", "path": geometry.write_ply_points(os.path.join(work, "points.ply"), P, col), "role": "point_cloud"})
    dense_rep = None
    if job["options"].get("dense", True) and len(Rt) >= 3:
        progress(.70, "dense depth between keyframes")
        D, Dc, dense_rep = dense.dense_points(K, Rt, [keys[i][1] for i in range(len(Rt))], sparse=X,
                                              progress=lambda a, b: progress(.70 + .25 * a / b, f"dense pair {a} of {b}"))
        if len(D):
            D = (C @ D.T).T
            arts.append({"type": "ply", "name": "set_points.ply", "role": "dense_point_cloud",
                         "path": geometry.write_ply_points(os.path.join(work, "set_points.ply"), D, Dc[:, ::-1])})
    return {"artifacts": arts, "metadata": {"frames": len(frames), "keyframes": len(mats), "points": int(len(P)),
                                            "focal_px": round(f, 2), "fov_search": fov_scores, "steps": stats,
                                            "bundle_adjustment": ba, "dense": dense_rep,
                                            "seconds": round(time.time() - t0, 1)}}


ADAPTER = Adapter(
    id="scene_from_video", tasks=("video_to_scene", "camera_tracking", "few_view_to_scene"),
    summary="Video or pictures of a place -> camera path (Blender-ready), sparse points and a dense set of coloured points.",
    code_license="CreatorOne (own code on OpenCV, Apache-2.0)", weights_license="none (no learned model)",
    hardware="CPU (seconds to a few minutes)", outputs=("json", "ply"), origin="creatorone",
    modules=("cv2", "trimesh"), run=run)
