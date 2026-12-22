"""Build the synthetic test-bed dataset: RGB at model resolution plus every perception encoding, from clips rendered
at 4x resolution (annotators run at source resolution, encodings are area-downsampled, as for real footage)."""
import sys, os, json, time, numpy as np, cv2
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physgeo.scene import make_clip
from physgeo import perception as P, taxonomy as TX

MODS = [('seg', 'reference'), ('pointmap', 'reference'), ('tracks', 'annotator'), ('unified', 'reference'), ('unified', 'annotator')]


def down(v, r):
    return np.stack([cv2.resize(f, (r, r), interpolation=cv2.INTER_AREA) for f in v])


def one(args):
    seed, res, up, T, squash_p = args
    rng = np.random.default_rng(seed + 7)
    c = make_clip(seed, res * up, res * up, T, squash=bool(rng.random() < squash_p))
    out = {'rgb': (down(c['rgb'], res) * 255).astype(np.uint8)}
    for mod, src in MODS:
        out[f'{mod}_{src}'] = (np.clip(down(P.annotate(c, mod, src, seed=seed), res), 0, 1) * 255).astype(np.uint8)
    # physics labels from measured signals (exact reference 3D tracks), for labeler accuracy + IRBL
    inst0 = np.clip(c['inst'][0], 0, None); p0 = P.sample_in_masks(inst0, 300, np.random.default_rng(seed))
    ids = inst0[p0[:, 1].astype(int), p0[:, 0].astype(int)] - 1
    rel = c['xyz'][0][p0[:, 1].astype(int), p0[:, 0].astype(int)] - c['centres'][0, ids]
    X = np.stack([c['centres'][i, ids] + rel * np.stack([np.ones(len(ids)), c['squash'][i, ids] / c['squash'][0, ids], np.ones(len(ids))], 1) for i in range(T)])
    sc, ev = TX.score_signals(X, np.ones(X.shape[:2], bool), 12.0, inst_tracks=ids)
    # same scorer on CPU-annotator tracks (what live footage would get)
    tr, vis = P.track_points_lk(c['rgb'], p0); Xa = P.lift_tracks(tr, vis, c['depth'], c['K'], c['R'], c['t'])
    sca, eva = TX.score_signals(Xa, vis, 12.0, inst_tracks=ids)
    meta = {'seed': seed, 'labels': c['labels'], 'camera': c['camera'], 'events': c['events'], 'scores_ref': sc, 'signals_ref': ev,
            'scores_annot': sca, 'signals_annot': eva, 'n_obj': int(len(c['radius']))}
    return out, meta


def build(path, seeds, res=32, up=4, T=12, squash_p=0.1, procs=4):
    t0 = time.time()
    with Pool(procs) as pool:
        rs = pool.map(one, [(s, res, up, T, squash_p) for s in seeds], chunksize=8)
    arrs = {k: np.stack([r[0][k] for r in rs]) for k in rs[0][0]}
    np.savez(path, **arrs)
    json.dump({'meta': [r[1] for r in rs], 'res': res, 'T': T, 'up': up, 'squash_p': squash_p, 'build_sec': time.time() - t0}, open(path.replace('.npz', '.json'), 'w'))
    print(path, {k: v.shape for k, v in arrs.items()}, round(time.time() - t0, 1), 's')


if __name__ == '__main__':
    d = sys.argv[1]; os.makedirs(d, exist_ok=True)
    build(f'{d}/test.npz', list(range(900000, 900096)), squash_p=0.5)
    build(f'{d}/train.npz', list(range(0, 1600)), squash_p=0.1)
