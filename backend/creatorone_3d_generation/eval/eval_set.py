"""Video -> set, measured against the Blender room with its true surfaces (room_truth.glb).
Usage: python eval_set.py <fixtures folder>

Accuracy: how far the dense points lie from the true surfaces (median and 90th percentile, % of room size).
Completeness: how much of the true surface (that the camera saw) has a dense point within 2% of room size.
Cameras are aligned to the true ones first (scale, turn, shift), since a video alone cannot know metres."""
import sys, os, json, glob, tempfile, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from creatorone_3d_generation.runtime.adapters import scene_from_video as sv
from eval_path import umeyama, score


def read_ply(p):
    import trimesh
    return np.asarray(trimesh.load(p).vertices, float)


def align_poses(Em, Gm):
    """Scale, turn and shift taking estimated cameras onto true ones. The turn comes from the cameras' facing
    (a nearly straight camera path cannot fix the roll around itself from positions alone)."""
    M = sum(G[:3, :3] @ E[:3, :3].T for E, G in zip(Em, Gm))
    U, _, Vt = np.linalg.svd(M); R = U @ np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]) @ Vt
    e = (R @ Em[:, :3, 3].T).T; g = Gm[:, :3, 3]; ec, gc = e - e.mean(0), g - g.mean(0)
    sc = float((ec * gc).sum() / (ec * ec).sum()); return sc, R, g.mean(0) - sc * e.mean(0)


def truth_points(fx, n=400000):
    import trimesh
    m = trimesh.load(fx + '/room_truth.glb', force='mesh')
    p, _ = trimesh.sample.sample_surface(m, n, seed=0)
    return np.c_[p[:, 0], -p[:, 2], p[:, 1]]          # glTF y up -> Blender z up


def measure(work, truth, T):
    from scipy.spatial import cKDTree
    est = json.load(open(work + '/camera_path.json')); G = {p['frame']: np.array(p['cam_to_world']) for p in truth['poses']}
    ks = [k for k in est['keyframes'] if k['frame'] in G]
    Em = np.array([k['camera_to_world'] for k in ks]); Gm = np.array([G[k['frame']] for k in ks])
    sc, R, t = align_poses(Em, Gm)
    D = read_ply(work + '/set_points.ply'); D = (sc * (R @ D.T)).T + t
    size = float(np.linalg.norm(T.max(0) - T.min(0)))
    d, _ = cKDTree(T).query(D)
    # completeness only over surface the camera could see: truth points within 2% of some dense point's neighbourhood,
    # over truth points that are in front of at least one true camera and within the room's lit walls
    seen = _visible(T, truth)
    c, _ = cKDTree(D).query(T[seen])
    return {'dense_points': int(len(D)), 'room_size': round(size, 2),
            'accuracy_median_pct': round(100 * float(np.median(d)) / size, 3), 'accuracy_p90_pct': round(100 * float(np.percentile(d, 90)) / size, 3),
            'completeness_pct': round(100 * float((c < 0.02 * size).mean()), 1)}


def _visible(T, truth, step=4):
    """Truth points inside at least one true camera's picture (ignores walls in the way: an upper bound)."""
    w, h, f = truth['width'], truth['height'], truth['focal_px']; vis = np.zeros(len(T), bool)
    for p in truth['poses'][::step]:
        M = np.array(p['cam_to_world']); Rw, c = M[:3, :3], M[:3, 3]
        q = (Rw.T @ (T - c).T).T; z = -q[:, 2]
        u = f * q[:, 0] / np.maximum(z, 1e-6) + w / 2; v = -f * q[:, 1] / np.maximum(z, 1e-6) + h / 2
        vis |= (z > .05) & (u >= 0) & (u < w) & (v >= 0) & (v < h)
    return vis


if __name__ == '__main__':
    import time
    fx = sys.argv[1]; truth = json.load(open(fx + '/room_truth.json')); T = truth_points(fx)
    for label, opts in (('without bundle adjustment', {'bundle_adjust': False}), ('with bundle adjustment', {})):
        work = tempfile.mkdtemp()
        t0 = time.time(); r = sv.run({'inputs': sorted(glob.glob(fx + '/room_*.png')), 'options': opts}, work, lambda p, m: None, lambda: False)
        out = dict(score(work + '/camera_path.json', truth), **measure(work, truth, T), seconds=round(time.time() - t0, 1),
                   bundle=r['metadata']['bundle_adjustment'], dense=r['metadata']['dense'])
        print(label, json.dumps(out))
