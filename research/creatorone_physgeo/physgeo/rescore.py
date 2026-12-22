"""Recompute physics scores for a built dataset (reference and CPU-annotator tracks) without rebuilding encodings."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physgeo.scene import make_clip
from physgeo import perception as P, taxonomy as TX


def scores_for(seed, squash, res=128, T=12):
    c = make_clip(seed, res, res, T, squash=squash)
    inst0 = np.clip(c['inst'][0], 0, None); p0 = P.sample_in_masks(inst0, 300, np.random.default_rng(seed))
    ids = inst0[p0[:, 1].astype(int), p0[:, 0].astype(int)] - 1
    rel = c['xyz'][0][p0[:, 1].astype(int), p0[:, 0].astype(int)] - c['centres'][0, ids]
    X = np.stack([c['centres'][i, ids] + rel * np.stack([np.ones(len(ids)), c['squash'][i, ids] / c['squash'][0, ids], np.ones(len(ids))], 1) for i in range(T)])
    sc, ev = TX.score_signals(X, np.ones(X.shape[:2], bool), 12.0, inst_tracks=ids)
    tr, vis = P.track_points_lk(c['rgb'], p0); Xa = P.lift_tracks(tr, vis, c['depth'], c['K'], c['R'], c['t'])
    sca, eva = TX.score_signals(Xa, vis, 12.0, inst_tracks=ids)
    return sc, ev, sca, eva


def accuracy(M):
    out = {}
    for src in ['scores_ref', 'scores_annot']:
        r = {}
        for lab in ['collision', 'elastic_motion', 'gravity_falling']:
            y = np.array([m['labels'][lab] for m in M]) == 1; p = np.array([m[src][lab] >= 4 for m in M])
            r[lab] = {'accuracy': float((p == y).mean()), 'recall': float((p & y).sum() / max(1, y.sum())), 'precision': float((p & y).sum() / max(1, p.sum()))}
        out[src] = r
    return out


if __name__ == '__main__':
    path = sys.argv[1]; J = json.load(open(path)); n = int(sys.argv[2]) if len(sys.argv) > 2 else len(J['meta'])
    for m in J['meta'][:n]:
        rng = np.random.default_rng(m['seed'] + 7); sq = bool(rng.random() < J['squash_p'])
        m['scores_ref'], m['signals_ref'], m['scores_annot'], m['signals_annot'] = scores_for(m['seed'], sq)
    J['meta'] = J['meta'][:n] if n < len(J['meta']) else J['meta']; J['labeler_accuracy'] = accuracy(J['meta']); J['scorer'] = 'v2'
    print(json.dumps(J['labeler_accuracy'], indent=1))
    if n == len(json.load(open(path))['meta']): json.dump(J, open(path, 'w'))
