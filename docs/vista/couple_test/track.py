"""Couple test, step 2: VISTA's independent tracker reads every 2nd frame of the finished video (it knows nothing of the plan). Writes <video>.track.npz."""
import os, sys, glob, json
import cv2, numpy as np
from rtmlib import Wholebody
H = os.path.dirname(os.path.abspath(__file__)); m = Wholebody(mode='performance', backend='onnxruntime', device='cpu')
for v in sorted(glob.glob(os.path.join(H, '*.mp4'))):
    out = v[:-4] + '.track.npz'
    if os.path.exists(out): continue
    c = cv2.VideoCapture(v); F, K, S, B = [], [], [], []; i = 0
    while True:
        ok, f = c.read()
        if not ok: break
        if i % 2 == 0:
            b = m.det_model(f); k, s = m.pose_model(f, bboxes=b) if len(b) else (np.zeros((0, 133, 2)), np.zeros((0, 133)))
            F.append(i); K.append(np.asarray(k)); S.append(np.asarray(s)); B.append(np.asarray(b))
        i += 1
    np.savez_compressed(out, frames=np.array(F), kp=np.array(K, dtype=object), sc=np.array(S, dtype=object), boxes=np.array(B, dtype=object), allow_pickle=True)
    print(json.dumps(dict(video=os.path.basename(v), frames=i, read=len(F), people_per_frame=sorted(set(len(k) for k in K)))))
