"""Couple test, step 1 on GitHub's CPU machine: depth (MoGe, the rig's own depth.estimate) and 133 whole-body points per person (rtmlib RTMW).
Picture: Jamee's Nano Banana couple, put here with his yes (Dec 23 2026). Writes prep.npz next to this file."""
import os, sys, json, time
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
import cv2, numpy as np
from creatorone_memory import depth as depth_mod
W, Hh = 1280, 720
im = cv2.cvtColor(cv2.imread(os.path.join(H, 'couple.jpg')), cv2.COLOR_BGR2RGB)
s = max(W / im.shape[1], Hh / im.shape[0]); im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
y, x = (im.shape[0] - Hh) // 2, (im.shape[1] - W) // 2; im = np.ascontiguousarray(im[y:y + Hh, x:x + W])
t = time.time(); d, f = depth_mod.estimate(cv2.resize(im, (W * 7 // 10 // 14 * 14, Hh * 7 // 10 // 14 * 14), interpolation=cv2.INTER_AREA)); td = time.time() - t
from rtmlib import Wholebody
m = Wholebody(mode='performance', backend='onnxruntime', device='cpu'); t = time.time()
boxes = m.det_model(im[:, :, ::-1]); kp, sc = m.pose_model(im[:, :, ::-1], bboxes=boxes); tp = time.time() - t
np.savez_compressed(os.path.join(H, 'prep.npz'), im=im, d=d, f=f, kp=kp, sc=sc, boxes=np.asarray(boxes))
print(json.dumps(dict(depth_seconds=round(td, 1), pose_seconds=round(tp, 1), people=len(kp), boxes=np.asarray(boxes).round().tolist(), focal=f, depth_range=[float(d[d > 0].min()), float(d.max())], score_range=[float(sc.min()), float(sc.max())])))
