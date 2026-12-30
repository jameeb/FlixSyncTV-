"""Measures one adapter against a Blender fixture with known answers. Model folders come from the
same CREATORONE_* settings the runtime uses. Usage: python eval_depth.py <fixtures folder>"""
import sys, os, json, tempfile, numpy as np, cv2
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from creatorone_3d_generation.runtime.adapters import depth_world as dw
fx = sys.argv[1]; work = tempfile.mkdtemp()
r = dw.run({'inputs': [fx + '/room_000.png'], 'options': {}}, work, lambda p, m: print(f'  {p:.2f} {m}', flush=True), lambda: False)
md = {k: v for k, v in r['metadata'].items()}; print(json.dumps(md, default=str)[:500])
est = np.load(work + '/depth.npy'); gt = np.load(fx + '/room0_depth_truth.npy'); est = cv2.resize(est, gt.shape[::-1], interpolation=cv2.INTER_NEAREST)
ok = (gt > 0) & (est > 0); s = np.median(gt[ok] / est[ok]); e = est[ok] * s
absrel = np.mean(np.abs(e - gt[ok]) / gt[ok]); d1 = np.mean(np.maximum(e / gt[ok], gt[ok] / e) < 1.25)
cam = json.load(open(work + '/camera.json')); print('absrel', round(float(absrel), 4), 'delta1.25', round(float(d1), 4), 'fov_est', round(cam['horizontal_fov_deg'], 1), 'fov_true', round(2 * np.degrees(np.arctan(640 / 2 / json.load(open(fx + '/room_truth.json'))['focal_px'])), 1))
print('work', work)
