"""The photo rig on a drawn figure (no models, no real person). Run: python tests/test_actor_rig.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2, numpy as np
from creatorone_memory.actor import Actor, rot
from creatorone_memory.acting import perform
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" — {d}"), flush=True)
H, W = 360, 640; rg = np.random.default_rng(0); im = cv2.resize(rg.integers(90, 200, (45, 80, 3), np.uint8), (W, H)); d = np.full((H, W), 4.0, np.float32); m = np.zeros((H, W), np.uint8); hm = m.copy()
J = {5: (370, 130), 6: (270, 130), 7: (400, 200), 8: (240, 200), 9: (350, 250), 10: (225, 265), 11: (355, 300), 12: (285, 300), 0: (320, 70), 1: (332, 60), 2: (308, 60), 3: (345, 65), 4: (295, 65)}
k = np.zeros((133, 3)); 
for i, p in J.items(): k[i] = [*p, 1]
a = np.linspace(np.pi, 0, 17); k[23:40, :2] = np.c_[320 + 28 * np.cos(a), 66 + 38 * np.sin(a)]; k[40:50, :2] = np.c_[np.r_[np.linspace(300, 314, 5), np.linspace(326, 340, 5)], np.full(10, 52)]
k[50:54, :2] = np.c_[np.full(4, 320), np.linspace(58, 74, 4)]; k[54:59, :2] = np.c_[np.linspace(314, 326, 5), np.full(5, 77)]
eye = lambda x: [(x - 6, 60), (x - 2, 57), (x + 2, 57), (x + 6, 60), (x + 2, 62), (x - 2, 62)]
k[59:65, :2], k[65:71, :2] = eye(308), eye(332); t = np.linspace(np.pi, -np.pi, 13)[:12]; k[71:83, :2] = np.c_[320 + 12 * np.cos(t), 88 - 5 * np.sin(t)]
t = np.linspace(np.pi, -np.pi, 9)[:8]; k[83:91, :2] = np.c_[320 + 9 * np.cos(t), 88 - 1 * np.sin(t)]; k[23:91, 2] = 1
for b, (x, y) in ((91, J[9]), (112, J[10])): k[b:b + 21] = [(x - 4 + i % 5 * 3, y + 2 + i // 5 * 4, 1) for i in range(21)]
P = lambda i: tuple(J[i])
cv2.fillConvexPoly(m, np.array([P(5), P(6), P(12), P(11)]), 1); cv2.rectangle(m, (280, 290), (360, 359), 1, -1); cv2.ellipse(m, (320, 62), (30, 44), 0, 0, 360, 1, -1); cv2.line(m, (320, 100), (320, 140), 1, 26)
for x, y in ((5, 7), (7, 9), (6, 8), (8, 10)): cv2.line(m, P(x), P(y), 1, 22)
cv2.circle(hm, (353, 256), 15, 1, -1); m |= hm; d[m > 0] = 2.0; im[m > 0] = im[m > 0] // 3 + np.array([90, 40, 30], np.uint8)
keep = im.copy(), k.copy(), d.copy(); A = Actor(im, d, 1.0, k, mask=m, front=hm)
still, _ = A.draw(A.solve(), A.face()); e = np.abs(still.astype(int) - im).mean(); check("no movement gives back the start frame", e < 1.5, e)
check("the start frame, joints and depth are not altered", (im == keep[0]).all() and (k == keep[1]).all() and (d == keep[2]).all())
off = np.array([.05, -.12, 0]); M = A.solve(hands={'l': off}); w0 = A.p3(A.at['l_hand']); w1 = M['l_hand'][:, :3] @ w0 + M['l_hand'][:, 3]; check("a reaching hand arrives where it was sent", np.linalg.norm(w1 - w0 - off) < .01, w1 - w0)
e0 = A.p3(A.at['l_fore']); s0 = A.p3(A.at['l_upper']); e1 = M['l_upper'][:, :3] @ e0 + M['l_upper'][:, 3]; check("arm bones keep their length", abs(np.linalg.norm(e1 - s0) - np.linalg.norm(e0 - s0)) < 1e-3 and abs(np.linalg.norm(w1 - e1) - np.linalg.norm(w0 - e0)) < 1e-3)
far = A.solve(hands={'l': np.array([5., -5., 0])}); w2 = far['l_hand'][:, :3] @ w0 + far['l_hand'][:, 3]; check("out of reach: the arm goes straight, it does not stretch", np.linalg.norm(w2 - s0) <= np.linalg.norm(e0 - s0) + np.linalg.norm(w0 - e0) + 1e-3)
mv, _ = A.draw(A.solve({'torso': rot(6, 0, 4)}), A.face()); dd = np.abs(mv.astype(int) - still).mean(-1); check("leaning moves the shoulders, legs stay planted", dd[100:160, 260:380].mean() > 4 * dd[335:, 285:355].mean(), (dd[100:160, 260:380].mean(), dd[335:, 285:355].mean()))
hd, _ = A.draw(A.solve({'head': rot(0, 10, 0)}), A.face()); dd = np.abs(hd.astype(int) - still).mean(-1); check("a head turn leaves the room and waist alone", dd[20:110, 280:360].mean() > 8 * max(dd[:, :150].mean(), dd[270:, 280:360].mean(), .02), (dd[20:110, 280:360].mean(), dd[:, :150].mean(), dd[270:, 280:360].mean()))
f1 = np.abs(A.face(open_=.8).astype(int) - A.rgb).sum(-1); check("opening the mouth changes only the face", f1[80:110, 305:335].mean() > 3 and f1[130:].sum() == 0, f1[130:].sum())
from creatorone_memory.scene import SceneMemory; from creatorone_memory.actor import BONES
hole = np.ones((180, 320), np.uint8); hole[5:12, 5:12] = 0; v = SceneMemory._fill(np.full((180, 320), 1.7, np.float32) * (1 - hole) + 0 * hole, hole); check("filling far from anything visible keeps the value, it does not fade to zero", np.abs(v - 1.7).max() < 1e-3, (v.min(), v.max()))
hw = A.layers[0]['wt'][..., BONES.index('head')]; pts = k[23:91, :2].astype(int); check("every face point, chin included, moves with the head", hw[pts[:, 1], pts[:, 0]].min() > .7, hw[pts[:, 1], pts[:, 0]].min())
low = k.copy(); low[[5, 6], 1] = 84; B_ = Actor(im, d, 1.0, low, mask=m, front=hm); hw = B_.layers[0]['wt'][..., BONES.index('head')]; check("also when the shoulder line runs behind a lowered chin", hw[pts[:, 1], pts[:, 0]].min() > .7, hw[pts[:, 1], pts[:, 0]].min())
z0 = A.solve({'head': rot(9, 0, 0)}); hp = lambda i: (lambda v: v[:2] / v[2])(z0['head'][:, :3] @ A.p3(k[23 + i, :2]) + z0['head'][:, 3]); flat = lambda i: (lambda v: v[:2] / v[2])(A.p3(k[23 + i, :2]))
g = np.linalg.norm(hp(36) - hp(45)) / np.linalg.norm(flat(36) - flat(45)); check("a nod does not swell the face", .95 < g < 1.05, g)
R_ = [dict(do='rest', hand='l'), dict(do='lean', at=0, to=3, deg=4, turn=4), dict(do='look', at=.2, yaw=8)]; F_ = perform(A, R_, 72, 24, seed=2); wr = A.p3(A.at['l_hand']); px = lambda M, v: (lambda q: q[:2] / q[2] * A.f)(M[:, :3] @ v + M[:, 3])
hm_ = np.ptp([px(f[0]['l_hand'], wr) for f in F_], 0).max(); sm_ = np.ptp([px(f[0]['torso'], A.p3((k[5, :2] + k[6, :2]) / 2))[0] for f in F_]); check("a hand resting on a table stays put and the shoulders do not slide", hm_ < .5 and sm_ < .04 * A.size, (hm_, sm_ / A.size))
D_ = [dict(do='draw', at=.2, to=3, hand='l', nib=(353, 268), strokes=[[(360, 280), (375, 272)], [(375, 272), (380, 284)]], speed=20)]; F_ = perform(A, D_, 84, 24, seed=2); T_ = np.array([A.tip(f[0], 'l', (353, 268)) for f in F_]); on_ = A.pen['l'][:84].astype(bool)
seg = lambda q, a, b: np.linalg.norm(q - (np.array(a) + np.clip(np.dot(q - np.array(a), np.subtract(b, a)) / np.dot(np.subtract(b, a), np.subtract(b, a)), 0, 1) * np.subtract(b, a))); far_ = [min(seg(q, (360, 280), (375, 272)), seg(q, (375, 272), (380, 284))) for q in T_[on_]]
check("a drawing hand follows the lines it was given, slowly", on_.sum() > 10 and np.median(far_) < 1.5 and np.linalg.norm(np.diff(T_, axis=0), axis=1).max() * 24 < 90, (on_.sum(), np.median(far_), np.linalg.norm(np.diff(T_, axis=0), axis=1).max() * 24))
from creatorone_memory.acting import _speech
raw_ = np.zeros((60, 5)); raw_[10:50, 0] = .9; raw_[28:31, 0] = 0; sm_ = _speech(raw_, None)[:, 0]; check("speech opens over several frames and still shuts for m, b, p", np.abs(np.diff(sm_)).max() < .4 and sm_[29] < .35 * sm_[20], (np.abs(np.diff(sm_)).max(), sm_[29], sm_[20]))
W_ = [dict(do='write', at=0, to=3, hand='l', span=.2)]; F_ = perform(A, W_, 72, 24, seed=2); nib = (353, 268); tips = np.array([A.tip(f[0], 'l', nib) for f in F_]); st_ = np.linalg.norm(np.diff(tips, axis=0), axis=1); tw = [np.degrees(np.arccos(np.clip((np.trace(f[0]['l_hand'][:, :3]) - 1) / 2, -1, 1))) for f in F_]
check("handwriting: the wrist makes the letters, the pen never jumps, and it lifts between words", max(tw) > .5 and st_.max() < .05 * A.size and 0 < A.pen['l'].mean() < 1, (max(tw), st_.max() / A.size, A.pen['l'].mean()))
acts = [dict(do='look', at=.3, yaw=8), dict(do='nod', at=1), dict(do='reach', at=.5, to=1.8, hand='l', by=(0, -.1, 0))]; F = perform(A, acts, 48, 24, seed=1); G = perform(A, acts, 48, 24, seed=1)
check("same seed, same performance", all(np.allclose(a[0]['head'], b[0]['head']) for a, b in zip(F, G))); hx = np.array([f[0]['head'][:, :3] @ [0, 0, 1.] for f in F]); st = np.linalg.norm(np.diff(hx, axis=0), axis=1); check("movement has no jumps", st.max() < .03, st.max())
try: perform(A, [dict(do='fly')], 5, 24); check("an unknown action is refused", False)
except ValueError: check("an unknown action is refused", True)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
