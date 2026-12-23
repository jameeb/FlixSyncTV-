"""Couple test: VISTA's own watch() judges a finished take. The tracker readings come from GitHub (track.py); this file only looks them up,
so the judge never sees the plan's numbers as readings. A take cut into shots is judged shot by shot, each shot on the person it is about;
a single wide take is judged once per person. python judge.py take.mp4 -> take.judge.json"""
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
import numpy as np
from vista.watch import Intent, watch
V = sys.argv[1]; PL = np.load(V[:-4] + '.plan.npz'); T = np.load(V[:-4] + '.track.npz', allow_pickle=True); P = np.load(os.path.join(H, 'prep.npz')); PIC = P['im']
FPS = 24; N = len(PL['him_lid']); MOVES = json.load(open(V[:-4] + '.moves.json')); KS = {w: PL[w + '_k'] for w in ('him', 'her')}
ALLS = np.concatenate([s for s in T['sc'] if len(s)]); NORM = max(float(np.percentile(ALLS, 95)), 1e-6)
def tracker():
    it = iter(range(len(T['frames'])))
    def track(rgb, box):
        x0, y0, x1, y1 = box if box is not None else (0, 0, 1e9, 1e9)
        if rgb is PIC:                                                               # the start picture: the same tracker read it on GitHub
            return min(KS.values(), key=lambda k: np.linalg.norm(k[23:91, :2].mean(0) - [(x0 + x1) / 2, (y0 + y1) / 2]))
        j = next(it); K = T['kp'][j]; S = T['sc'][j]
        if len(K) == 0: return np.zeros((133, 3))
        c = np.array([k[23:91].mean(0) for k in K]); inside = [i for i, q in enumerate(c) if x0 <= q[0] <= x1 and y0 <= q[1] <= y1]
        i = inside[0] if inside else int(np.argmin(np.linalg.norm(c - [(x0 + x1) / 2, (y0 + y1) / 2], axis=1))); return np.c_[K[i], S[i] / NORM]
    return track
def intent(who, a, b, size):
    k = KS[who]; mv = [('head', m[1] - a, m[2] - a) for m in MOVES[who] if a <= m[1] and m[2] < b]
    return Intent(who=who, start=a, end=b, size=size, face=PL[who + '_face'][a:b], lid=PL[who + '_lid'][a:b], brow=PL[who + '_brow'][a:b], room=PL[who + '_room'][a:b],
                  picture=PIC, person=PL[who + '_mask'].astype(bool), face0=k[23:91, :2], rests=[tuple(k[j, :2]) for j in (9, 10) if k[j, 2] > .3], moves=mv,
                  mouth=PL[who + '_mouth'][a:b] if who + '_mouth' in PL.files else None)
talk = 'him_mouth' in PL.files; out = {}
if 'shots' in PL.files and len(PL['shots']) > 1:
    plan = [intent(str(w), int(round(s0 * FPS)), min(int(round(s1 * FPS)), N), str(z)) for (s0, s1), w, z in zip(PL['shots'], PL['shot_who'], PL['shot_size'])]
    r = watch(V, plan, tracker()); out['film'] = dict(measures=r['measures'], findings=[f for f in r['findings'] if talk or f['measure'] != 'loudness_ok'], by_shot=[{k: v for k, v in q.items() if not isinstance(v, np.ndarray)} for q in r['by_shot']])
else:
    for who in ('him', 'her'):
        r = watch(V, [intent(who, 0, N, 'wide')], tracker()); out[who] = dict(measures=r['measures'], findings=[f for f in r['findings'] if talk or f['measure'] != 'loudness_ok'], by_shot={k: v for k, v in r['by_shot'][0].items() if not isinstance(v, np.ndarray)})
json.dump(out, open(V[:-4] + '.judge.json', 'w'), indent=1, default=float); print(json.dumps({w: out[w]['measures'] for w in out}))
