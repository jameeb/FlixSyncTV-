"""From tracked cameras to a full set: bundle adjustment, then dense depth between keyframes.

Own code on OpenCV and SciPy (no learned model, CPU only).

bundle_adjust  every camera and every sparse point are moved together so that each point lands where it
               was seen in each keyframe (robust loss, first camera held fixed, scale held by the first step).
dense_points   for pairs of keyframes with enough sideways travel, rectify, match every pixel (semi-global
               matching), turn disparity into 3D, and keep only points that a third keyframe agrees with.
               The points are fused in a voxel grid (mean colour per cell).
"""
from __future__ import annotations

import numpy as np


# ------------------------------------------------------------------ bundle adjustment
def bundle_adjust(K, Rt, X, obs, max_nfev=400, f_scale=1.5):
    """K 3x3; Rt list of 3x4 world->camera (OpenCV); X (n,3); obs list of (cam, point, u, v).
    Returns (Rt, X, report). Camera 0 stays put; camera 1 keeps its distance from camera 0 (the unit)."""
    import cv2
    from scipy.optimize import least_squares
    from scipy.sparse import lil_matrix
    nc, npnt = len(Rt), len(X)
    obs = np.asarray(obs, float)
    ci, pi, uv = obs[:, 0].astype(int), obs[:, 1].astype(int), obs[:, 2:4]
    keep = ci < nc
    ci, pi, uv = ci[keep], pi[keep], uv[keep]
    cams = np.zeros((nc, 6))
    for k, P in enumerate(Rt):
        cams[k, :3] = cv2.Rodrigues(P[:, :3])[0].ravel(); cams[k, 3:] = P[:, 3]
    unit = np.linalg.norm(-cv2.Rodrigues(cams[1, :3])[0].T @ cams[1, 3:]) if nc > 1 else 1.0
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]

    def rot(rv):
        th = np.linalg.norm(rv, axis=1)[:, None]
        k = np.where(th > 1e-12, rv / np.maximum(th, 1e-12), 0)
        ct, st = np.cos(th), np.sin(th)
        return lambda p: p * ct + np.cross(k, p) * st + k * (k * p).sum(1, keepdims=True) * (1 - ct)

    def residual(x):
        c = np.vstack([cams[:1], x[:(nc - 1) * 6].reshape(nc - 1, 6)])
        P = x[(nc - 1) * 6:].reshape(npnt, 3)
        pc = rot(c[ci, :3])(P[pi]) + c[ci, 3:]
        z = np.maximum(pc[:, 2], 1e-6)
        r = np.c_[fx * pc[:, 0] / z + cx - uv[:, 0], fy * pc[:, 1] / z + cy - uv[:, 1]].ravel()
        c1 = -cv2.Rodrigues(c[1, :3])[0].T @ c[1, 3:] if nc > 1 else np.zeros(3)
        return np.r_[r, 10.0 * (np.linalg.norm(c1) - unit)]      # hold the scale

    m = 2 * len(ci) + 1; n = (nc - 1) * 6 + npnt * 3
    A = lil_matrix((m, n), dtype=np.uint8)
    rows = np.arange(len(ci))
    for s in range(6):
        cc = ci >= 1
        A[2 * rows[cc], (ci[cc] - 1) * 6 + s] = 1; A[2 * rows[cc] + 1, (ci[cc] - 1) * 6 + s] = 1
    for s in range(3):
        A[2 * rows, (nc - 1) * 6 + pi * 3 + s] = 1; A[2 * rows + 1, (nc - 1) * 6 + pi * 3 + s] = 1
    if nc > 1:
        A[m - 1, 0:6] = 1
    x0 = np.r_[cams[1:].ravel(), np.asarray(X, float).ravel()]
    before = np.abs(residual(x0)[:-1]).reshape(-1, 2)
    res = least_squares(residual, x0, jac_sparsity=A, loss="huber", f_scale=f_scale, x_scale="jac", method="trf",
                        max_nfev=max_nfev, verbose=0)
    after = np.abs(res.fun[:-1]).reshape(-1, 2)
    c = np.vstack([cams[:1], res.x[:(nc - 1) * 6].reshape(nc - 1, 6)])
    Rt2 = [np.c_[cv2.Rodrigues(c[k, :3])[0], c[k, 3:]] for k in range(nc)]
    X2 = res.x[(nc - 1) * 6:].reshape(npnt, 3)
    rep = {"observations": int(len(ci)), "points": int(npnt), "cameras": int(nc),
           "median_px_before": round(float(np.median(np.hypot(*before.T))), 3),
           "median_px_after": round(float(np.median(np.hypot(*after.T))), 3), "evaluations": int(res.nfev)}
    return Rt2, X2, rep


# ------------------------------------------------------------------ dense depth
def _centre(P):
    return -P[:, :3].T @ P[:, 3]


def pair_points(K, Pa, Pb, img_a, img_b, num_disp=160, block=5, zrange=None):
    """3D points (world) and their colours from one pair of keyframes, by rectified semi-global matching."""
    import cv2
    h, w = img_a.shape[:2]
    R = Pb[:, :3] @ Pa[:, :3].T; t = Pb[:, 3] - R @ Pa[:, 3]                  # a -> b
    R1, R2, N1, N2, Q, _, _ = cv2.stereoRectify(K, None, K, None, (w, h), R, t.reshape(3, 1), flags=cv2.CALIB_ZERO_DISPARITY, alpha=1)   # OpenCV 5 needs a column
    if abs(N2[1, 3]) > abs(N2[0, 3]):            # cameras one above the other: this matcher only works side by side
        return np.zeros((0, 3)), np.zeros((0, 3), np.uint8)
    if N2[0, 3] > 0:                              # b is the left camera: match from b's side
        return pair_points(K, Pb, Pa, img_b, img_a, num_disp, block, zrange_for(Pb, Pa, zrange))
    m1 = cv2.initUndistortRectifyMap(K, None, R1, N1, (w, h), cv2.CV_32FC1)
    m2 = cv2.initUndistortRectifyMap(K, None, R2, N2, (w, h), cv2.CV_32FC1)
    ra = cv2.remap(img_a, *m1, cv2.INTER_LINEAR); rb = cv2.remap(img_b, *m2, cv2.INTER_LINEAR)
    ga, gb = cv2.cvtColor(ra, cv2.COLOR_BGR2GRAY), cv2.cvtColor(rb, cv2.COLOR_BGR2GRAY)
    if zrange is not None:                       # widest disparity the nearest surface can have, in rectified pixels
        num_disp = min(320, max(32, 1.2 * abs(N2[0, 3]) / max(zrange[0], 1e-6)))
    nd = int(np.ceil(num_disp / 16) * 16)
    sgbm = cv2.StereoSGBM_create(minDisparity=0, numDisparities=nd, blockSize=block, P1=8 * block * block, P2=32 * block * block,
                                 disp12MaxDiff=1, uniquenessRatio=10, speckleWindowSize=80, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    d = sgbm.compute(ga, gb).astype(np.float32) / 16
    # left-right check: match the other way and keep pixels where both agree
    sgbm_r = cv2.StereoSGBM_create(minDisparity=-nd, numDisparities=nd, blockSize=block, P1=8 * block * block, P2=32 * block * block,
                                   disp12MaxDiff=1, uniquenessRatio=10, speckleWindowSize=80, speckleRange=2, mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY)
    dr = -sgbm_r.compute(gb, ga).astype(np.float32) / 16
    ys, xs = np.mgrid[0:h, 0:w]
    xr = np.clip(np.round(xs - d).astype(int), 0, w - 1)
    ones = np.full((h, w), 255, np.uint8)                                       # pixels that came from inside each picture
    va = cv2.remap(ones, *m1, cv2.INTER_NEAREST, borderValue=0) > 0
    vb = cv2.remap(ones, *m2, cv2.INTER_NEAREST, borderValue=0) > 0
    good = (d > 1) & (np.abs(d - dr[ys, xr]) <= 1.0) & va & vb[ys, xr]
    pts = cv2.reprojectImageTo3D(d, Q)                                           # in rectified camera a
    good &= np.isfinite(pts).all(2)
    p = pts[good]; col = ra[good]
    p = (R1.T @ p.T).T                                                           # rectified a -> camera a
    if zrange is not None:                                                       # depth the tracked points say the scene has
        keep = (p[:, 2] > zrange[0]) & (p[:, 2] < zrange[1]); p, col = p[keep], col[keep]
    p = (Pa[:, :3].T @ (p - Pa[:, 3]).T).T                                       # camera a -> world
    return p, col


def zrange_for(Pnew, Pold, zr):
    """The depth window was set for the old first camera; widen it by how far the cameras are apart."""
    if zr is None:
        return None
    d = float(np.linalg.norm(_centre(Pnew) - _centre(Pold)))
    return (max(1e-6, zr[0] - d), zr[1] + d)


def agree(K, P, img, X, col, tol=0.12):
    """Keep points that a third keyframe sees with a similar colour (simple photo-consistency)."""
    h, w = img.shape[:2]
    pc = (P[:, :3] @ X.T).T + P[:, 3]
    z = pc[:, 2]
    u = K[0, 0] * pc[:, 0] / np.maximum(z, 1e-6) + K[0, 2]; v = K[1, 1] * pc[:, 1] / np.maximum(z, 1e-6) + K[1, 2]
    inside = (z > 0) & (u >= 0) & (u < w - 1) & (v >= 0) & (v < h - 1)
    ok = np.ones(len(X), bool)                     # points the third view cannot see are kept
    seen = img[v[inside].astype(int), u[inside].astype(int)].astype(float)
    ok[np.where(inside)[0]] = np.abs(seen - col[inside].astype(float)).mean(1) < tol * 255
    return ok


def fuse(points, colours, voxel, source=None):
    """Mean point and colour per voxel. Returns also, per cell, how many different sources (pairs) put a point there:
    a wrong match is a one-pair accident, a real surface is seen by several pairs."""
    keys = np.floor(points / voxel).astype(np.int64)
    _, inv, cnt = np.unique(keys, axis=0, return_inverse=True, return_counts=True)
    inv = inv.ravel()
    P = np.zeros((len(cnt), 3)); C = np.zeros((len(cnt), 3))
    np.add.at(P, inv, points); np.add.at(C, inv, colours.astype(float))
    if source is None:
        support = cnt
    else:
        pairs = np.unique(np.c_[inv, source], axis=0)
        support = np.bincount(pairs[:, 0], minlength=len(cnt))
    return P / cnt[:, None], (C / cnt[:, None]).astype(np.uint8), support


def dense_points(K, Rt, images, sparse=None, min_baseline_ratio=0.06, max_pairs=40, partners=2, voxel=None, progress=None):
    """Dense coloured points (world, OpenCV axes) from keyframes with known cameras."""
    n = len(Rt)
    centres = np.array([_centre(P) for P in Rt])
    depth = np.median([np.linalg.norm(centres[i] - centres[0]) for i in range(1, n)]) if n > 1 else 1.0
    pairs = []
    for a in range(n - 1):
        found = 0
        for b in range(a + 1, n):
            base = np.linalg.norm(centres[b] - centres[a])
            if base >= min_baseline_ratio * max(depth, 1e-6):
                pairs.append((a, b)); found += 1
                if found >= partners:
                    break
    step = max(1, int(np.ceil(len(pairs) / max_pairs))); pairs = pairs[::step]
    allp, allc = [], []
    for j, (a, b) in enumerate(pairs):
        zr = None
        if sparse is not None and len(sparse) >= 20:
            z = ((Rt[a][:, :3] @ np.asarray(sparse).T).T + Rt[a][:, 3])[:, 2]; z = z[z > 0]
            if len(z) >= 20:
                zr = (0.5 * np.percentile(z, 1), 1.5 * np.percentile(z, 99))
        p, c = pair_points(K, Rt[a], Rt[b], images[a], images[b], zrange=zr)
        third = b + 1 if b + 1 < n else (a - 1 if a > 0 else None)
        if third is not None and len(p):
            ok = agree(K, Rt[third], images[third], p, c); p, c = p[ok], c[ok]
        allp.append(p); allc.append(c)
        if progress:
            progress(j + 1, len(pairs))
    if not allp:
        return np.zeros((0, 3)), np.zeros((0, 3), np.uint8), {"pairs": 0}
    if not sum(len(p) for p in allp):
        return np.zeros((0, 3)), np.zeros((0, 3), np.uint8), {"pairs": len(pairs), "points": 0,
                                                               "note": "no pair gave dense points (camera moving mostly forward, or too little texture)"}
    src = np.concatenate([np.full(len(p), j) for j, p in enumerate(allp)])
    P = np.concatenate(allp); C = np.concatenate(allc)
    if voxel is None:
        voxel = 0.004 * float(np.linalg.norm(np.percentile(P, 95, 0) - np.percentile(P, 5, 0)))
    P, C, support = fuse(P, C, voxel, src)
    if sum(len(p) > 0 for p in allp) > 1:
        keep = support >= 2; P, C = P[keep], C[keep]
    return P, C, {"pairs": len(pairs), "voxel": round(float(voxel), 5), "points": int(len(P))}
