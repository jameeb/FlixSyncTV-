"""Couple test: VISTA's own watch() judges a finished take, one person at a time (it plans one face per shot).
The tracker readings come from GitHub (track.py); this file only looks them up, so the judge never sees the plan's numbers as readings.
python judge.py take.mp4 -> take.judge.json"""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
import numpy as np
from vista.watch import Intent, watch
V = sys.argv[1]; PL = np.load(V[:-4] + '.plan.npz'); T = np.load(V[:-4] + '.track.npz', allow_pickle=True); P = np.load(os.path.join(H, 'prep.npz')); PIC = P['im']
FPS = 24; N = len(PL['him_lid']); MOVES = json.load(open(V[:-4] + '.moves.json'))
def tracker(who, picture):
    it = iter(range(len(T['frames'])))
    def track(rgb, box):
        if rgb is picture: return PL[who + '_k']                                    # the start picture: the same tracker read it on GitHub
        j = next(it); K = T['kp'][j]; S = T['sc'][j]
        if len(K) == 0: return np.zeros((133, 3))
        x0, y0, x1, y1 = box if box is not None else (0, 0, 1e9, 1e9); c = np.array([k[23:91].mean(0) for k in K])
        inside = [i for i, q in enumerate(c) if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
        i = inside[0] if inside else int(np.argmin(np.linalg.norm(c - [(x0 + x1) / 2, (y0 + y1) / 2], axis=1)))
        s = S[i] / max(float(np.percentile(np.concatenate(list(S)), 95)), 1e-6); return np.c_[K[i], s]
    return track
out = {}
for who in ('him', 'her'):
    k = PL[who + '_k']; rests = [tuple(k[j, :2]) for j in (9, 10) if k[j, 2] > .3]
    sh = Intent(who=who, start=0, end=N, size='wide', face=PL[who + '_face'], lid=PL[who + '_lid'], brow=PL[who + '_brow'], room=PL[who + '_room'],
                picture=PIC, person=PL[who + '_mask'].astype(bool), face0=k[23:91, :2], rests=rests, moves=[tuple(m) for m in MOVES[who]], mouth=PL[who + '_mouth'] if who + '_mouth' in PL.files else None)
    r = watch(V, [sh], tracker(who, PIC))
    out[who] = dict(measures=r['measures'], findings=[f for f in r['findings'] if f['measure'] not in (() if who + '_mouth' in PL.files else ('loudness_ok',))], by_shot={kk: v for kk, v in r['by_shot'][0].items() if not isinstance(v, np.ndarray)})
json.dump(out, open(V[:-4] + '.judge.json', 'w'), indent=1, default=float); print(json.dumps({w: out[w]['measures'] for w in out}))
