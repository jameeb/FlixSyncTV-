"""Measure the CPU annotators against exact reference tracks (synthetic Studio-style scenes)."""
import sys, json, time, numpy as np
sys.path.insert(0, __file__.rsplit('/tests', 1)[0])
from physgeo.scene import make_clip, project
from physgeo import perception as P

def seg_iou(pred, gt):
    ious = []
    for i in range(len(gt)):
        for k in np.unique(gt[i][gt[i] > 0]):
            g = gt[i] == k; best = 0.0
            for j in np.unique(pred[i][pred[i] > 0]):
                p = pred[i] == j; best = max(best, (p & g).sum() / (p | g).sum())
            ious.append(best)
    return float(np.mean(ious)) if ious else float('nan')

def id_consistency(pred, gt):
    """share of GT objects whose matched predicted id stays the same across frames"""
    T = len(gt); ok = tot = 0
    for k in np.unique(gt[gt > 0]):
        ids = []
        for i in range(T):
            g = gt[i] == k
            if g.sum() == 0: continue
            v, c = np.unique(pred[i][g], return_counts=True); v, c = v[v > 0], c[v > 0]
            ids.append(v[np.argmax(c)] if len(v) else -1)
        if ids:
            tot += len(ids); ok += max(ids.count(x) for x in set(ids)) if -1 not in set(ids) or len(set(ids)) > 1 else 0
    return ok / max(tot, 1)

def track_err(c, n=300, seed=0):
    rng = np.random.default_rng(seed); T, H, W = c['rgb'].shape[:3]
    inst0 = np.clip(c['inst'][0], 0, None); p0 = P.sample_in_masks(inst0, n, rng)
    ids = inst0[p0[:, 1].astype(int), p0[:, 0].astype(int)] - 1
    X0 = c['xyz'][0][p0[:, 1].astype(int), p0[:, 0].astype(int)]
    rel = X0 - c['centres'][0, ids]
    tr, vis = P.track_points_lk(c["rgb"], p0)
    errs = []; dvis = []
    for i in range(T):
        Xi = c['centres'][i, ids] + rel * np.stack([np.ones(len(ids)), c['squash'][i, ids] / c['squash'][0, ids], np.ones(len(ids))], 1)
        uv, z = project(c['K'], c['R'][i], c['t'][i], Xi)
        u = np.clip(uv[:, 0].astype(int), 0, W - 1); v = np.clip(uv[:, 1].astype(int), 0, H - 1)
        gvis = z <= c['depth'][i][v, u] + 0.15
        m = vis[i] & gvis
        if m.any(): errs.append(np.linalg.norm(tr[i, m] - uv[m], axis=1).mean() / W * 100)
        dvis.append((vis[i] == gvis).mean())
    return float(np.mean(errs)), float(np.mean(dvis))

if __name__ == '__main__':
    res = 128 if len(sys.argv) < 2 else int(sys.argv[1]); n = 20
    rows = []
    t0 = time.time()
    for s in range(1000, 1000 + n):
        c = make_clip(s, res, res, 12)
        t = time.time(); inst = P.motion_segment(c['rgb']); ts = time.time() - t
        e, vacc = track_err(c)
        rows.append({'seed': s, 'camera': c['camera'], 'seg_iou': seg_iou(inst, np.clip(c['inst'], 0, None)),
                     'id_consistency': id_consistency(inst, np.clip(c['inst'], 0, None)), 'track_err_pct_width': e, 'vis_acc': vacc, 'seg_sec': ts})
    agg = {k: float(np.nanmean([r[k] for r in rows])) for k in rows[0] if k not in ('seed', 'camera')}
    bycam = {}
    for r in rows: bycam.setdefault(r['camera'], []).append(r['seg_iou'])
    agg['seg_iou_by_camera'] = {k: float(np.nanmean(v)) for k, v in bycam.items()}
    out = {'resolution': res, 'clips': n, 'frames': 12, 'aggregate': agg, 'per_clip': rows, 'wall_sec': time.time() - t0}
    print(json.dumps(agg, indent=1))
    json.dump(out, open(sys.argv[2] if len(sys.argv) > 2 else '/tmp/annot.json', 'w'), indent=1)
