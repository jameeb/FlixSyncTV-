"""Measures one adapter against a Blender fixture with known answers. Model folders come from the
same CREATORONE_* settings the runtime uses. Usage: python eval_path.py <fixtures folder>"""
import sys, os, json, glob, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from creatorone_3d_generation.runtime.adapters import scene_from_video as sv
def umeyama(src, dst):
    mu_s, mu_d = src.mean(0), dst.mean(0); S, D = src - mu_s, dst - mu_d
    U, s, Vt = np.linalg.svd(D.T @ S / len(src)); d = np.sign(np.linalg.det(U @ Vt)); E = np.diag([1, 1, d])
    R = U @ E @ Vt; sc = (s * np.diag(E)).sum() / ((S ** 2).sum() / len(src)); return sc, R, mu_d - sc * R @ mu_s
def score(job_out, truth):
    est = json.load(open(job_out)); T = {p['frame']: np.array(p['cam_to_world']) for p in truth['poses']}
    ks = [k for k in est['keyframes'] if k['frame'] in T]
    E = np.array([k['camera_to_world'] for k in ks]); G = np.array([T[k['frame']] for k in ks])
    sc, R, t = umeyama(E[:, :3, 3], G[:, :3, 3]); al = (sc * (R @ E[:, :3, 3].T)).T + t
    path = np.linalg.norm(np.diff(G[:, :3, 3], axis=0), axis=1).sum(); ate = np.sqrt(((al - G[:, :3, 3]) ** 2).sum(1).mean())
    rot = []
    for i in range(1, len(ks)):
        Re = E[0, :3, :3].T @ E[i, :3, :3]; Rg = G[0, :3, :3].T @ G[i, :3, :3]
        rot.append(np.degrees(np.arccos(np.clip((np.trace(Re.T @ Rg) - 1) / 2, -1, 1))))
    return {'keyframes': len(ks), 'ate_pct_of_path': round(100 * ate / path, 2), 'rot_err_deg_median': round(float(np.median(rot)), 3), 'rot_err_deg_max': round(float(np.max(rot)), 3), 'focal_est': round(est['focal_px'], 1), 'focal_true': truth['focal_px']}
if __name__ == '__main__':
    import os, tempfile
    fx = sys.argv[1]; truth = json.load(open(fx + '/room_truth.json'))
    for opts in ({}, {'focal_px': truth['focal_px']}):
        work = tempfile.mkdtemp()
        job = {'inputs': sorted(glob.glob(fx + '/room_*.png')), 'options': opts}
        r = sv.run(job, work, lambda p, m: None, lambda: False)
        print(opts or 'lens found automatically', r['metadata']['keyframes'], 'kf', r['metadata']['points'], 'pts', r['metadata']['seconds'], 's')
        print('  ', score(work + '/camera_path.json', truth))
