"""Measures one adapter against a Blender fixture with known answers. Model folders come from the
same CREATORONE_* settings the runtime uses. Usage: python eval_object.py <fixtures folder>"""
import sys, os, json, tempfile, numpy as np, trimesh
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from creatorone_3d_generation.runtime.adapters import object_from_picture as op
from creatorone_3d_generation.runtime import geometry
fx = sys.argv[1]; work = tempfile.mkdtemp()
r = op.run({'inputs': [fx + '/suzanne_rgba.png'], 'options': {'resolution': int(sys.argv[2]) if len(sys.argv) > 2 else 192}}, work, lambda p, m: print(f'  {p:.2f} {m}', flush=True), lambda: False)
print(json.dumps(r['metadata'], default=str)[:600])
est = trimesh.load(work + '/asset.glb', force='mesh'); tru = trimesh.load(fx + '/suzanne_truth.glb', force='mesh')
tru = geometry.normalize(tru, 1.0); est = geometry.normalize(est, 1.0)
# align: try 24 axis rotations, then ICP; report symmetric chamfer as % of object size
from trimesh.registration import icp
A = est.sample(4000); B = tru.sample(4000); best = None
import itertools
for perm in itertools.permutations(range(3)):
    for sg in itertools.product([1, -1], repeat=3):
        R = np.zeros((3, 3)); [R.__setitem__((i, perm[i]), sg[i]) for i in range(3)]
        if np.linalg.det(R) < 0: continue
        T0 = np.eye(4); T0[:3, :3] = R; T0[:3, 3] = B.mean(0) - R @ A.mean(0)
        M, _, cost = icp(A, B, initial=T0, max_iterations=40, scale=True)
        if best is None or cost < best[1]: best = (M, cost)
Aal = trimesh.transform_points(A, best[0])
# the same score with no turning allowed (only ICP's small refinement): a wrong up axis shows here
Mi, _, _ = icp(A, B, initial=np.r_[np.c_[np.eye(3), B.mean(0) - A.mean(0)], [[0, 0, 0, 1]]], max_iterations=40, scale=True)
Ai = trimesh.transform_points(A, Mi); from scipy.spatial import cKDTree as _K
print('chamfer_pct_as_stored', round(100 * (_K(B).query(Ai)[0].mean() + _K(Ai).query(B)[0].mean()) / 2, 2), '(both files read as glTF, y up)')
from scipy.spatial import cKDTree
d1 = cKDTree(B).query(Aal)[0]; d2 = cKDTree(Aal).query(B)[0]
print('chamfer_pct_of_size', round(100 * (d1.mean() + d2.mean()) / 2, 2), ' p90_pct', round(100 * np.percentile(np.r_[d1, d2], 90), 2), ' fscore@2%', round(float(2 * (d1 < .02).mean() * (d2 < .02).mean() / max((d1 < .02).mean() + (d2 < .02).mean(), 1e-9)), 3))
print('work', work)
