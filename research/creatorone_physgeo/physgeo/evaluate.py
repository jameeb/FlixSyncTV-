"""Physics / geometry / identity / motion / temporal / visual metrics for generated continuations.

Objects in the test bed have fixed identity colours, so each subject is found by the same chroma test in generated and
ground-truth frames (measure against measure, no projection mismatch). Only generated frames (after the conditioning
frames) are scored."""
import numpy as np
from physgeo.scene import PALETTE

PAL_C = PALETTE / PALETTE.sum(1, keepdims=True)


def object_masks(v):                     # v: (T,H,W,3) float in [0,1]
    s = v.sum(-1, keepdims=True) + 1e-6; c = v / s
    sat = v.max(-1) - v.min(-1)
    return np.stack([(sat > 0.22) & (np.linalg.norm(c - PAL_C[k], axis=-1) < 0.13) for k in range(len(PALETTE))], 1)  # (T,K,H,W)


def centroids(m):
    T, K, H, W = m.shape; ys, xs = np.mgrid[0:H, 0:W]
    area = m.sum((2, 3)).astype(float)
    cx = (m * xs).sum((2, 3)) / np.maximum(area, 1); cy = (m * ys).sum((2, 3)) / np.maximum(area, 1)
    return np.stack([cx, cy], -1), area


def psnr(a, b):
    mse = ((a - b) ** 2).mean(); return float(10 * np.log10(1.0 / max(mse, 1e-10)))


def clip_metrics(gen, gt, n_cond=2):
    """gen, gt: (T,H,W,3) in [0,1]."""
    mg, mt = object_masks(gen), object_masks(gt)
    cg, ag = centroids(mg); ct, at = centroids(mt)
    F = slice(n_cond, None)
    present = at[F] >= 2
    out = {}
    d = np.linalg.norm(cg[F] - ct[F], axis=-1)
    found = ag[F] >= 0.3 * at[F]
    out['traj_err_px'] = float(d[present & found].mean()) if (present & found).any() else float('nan')   # over found objects; vanished ones are counted in vanish_rate
    out['vanish_rate'] = float((~found)[present].mean()) if present.any() else 0.0
    out['area_err'] = float((np.abs(ag[F] - at[F]) / np.maximum(at[F], 1))[present].mean()) if present.any() else 0.0
    # physics: second difference (acceleration) of centroid tracks over frames where the object is present & found in
    # three consecutive frames
    full_c = np.concatenate([ct[n_cond - 2:n_cond], ct[F]]) if n_cond >= 2 else ct
    full_g = np.concatenate([ct[n_cond - 2:n_cond], cg[F]]) if n_cond >= 2 else cg
    okp = np.concatenate([at[n_cond - 2:n_cond] >= 2, present & found])
    acc_g = full_g[2:] - 2 * full_g[1:-1] + full_g[:-2]; acc_t = full_c[2:] - 2 * full_c[1:-1] + full_c[:-2]
    ok3 = okp[2:] & okp[1:-1] & okp[:-2]
    out['accel_err_px'] = float(np.linalg.norm(acc_g - acc_t, axis=-1)[ok3].mean()) if ok3.any() else float('nan')
    out['psnr'] = psnr(gen[F], gt[F])
    bg = ~(mt.any(1) | mg.any(1))
    dgen = np.abs(np.diff(gen[n_cond - 1:], axis=0)).mean(-1); dgt = np.abs(np.diff(gt[n_cond - 1:], axis=0)).mean(-1)
    bgp = bg[n_cond:] & bg[n_cond - 1:-1]
    out['flicker'] = float(dgen[bgp].mean() - dgt[bgp].mean()) if bgp.any() else 0.0
    out['motion_ratio'] = float(dgen.mean() / max(dgt.mean(), 1e-6))
    return out


def aggregate(rows):
    keys = rows[0].keys()
    return {k: float(np.nanmean([r[k] for r in rows])) for k in keys}


def paired_bootstrap(a, b, n=2000, seed=0):
    """mean(b - a) and 95% CI over clips (paired)."""
    a, b = np.asarray(a, float), np.asarray(b, float); ok = np.isfinite(a) & np.isfinite(b); d = (b - a)[ok]
    rng = np.random.default_rng(seed); bs = [rng.choice(d, len(d)).mean() for _ in range(n)]
    return float(d.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
