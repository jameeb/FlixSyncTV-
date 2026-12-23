"""How VISTA judges running animals, on runs whose right answer is known."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from vista import creatures as C, watch
res = []
def check(n, ok, x=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n, '' if ok else x)
n = 12; g = np.full(n, 50.); dn = np.ones(n, bool); still = np.stack([900 - 50. * np.arange(n), np.full(n, 870.)], 1)
a, r = C.feet(still, dn, g, 870.); check('a foot that travels with the ground does not slide', 1 - np.median(a) > .99 and np.mean(r) == 1)
a, r = C.feet(still * [.6, 1], dn, g, 870.); check('a foot slower than the ground does', 1 - np.median(a) < .65, a)
a, r = C.feet(still - [0, 25], dn, g, 870.); check('a foot held above the ground does not reach it', np.mean(r) == 0)
Y, X = np.mgrid[0:50:10, 0:50:10]; p = np.stack([X.ravel(), Y.ravel()], 1).astype(float); t = np.array([(j * 5 + i, j * 5 + i + 1, j * 5 + i + 5) for j in range(4) for i in range(4)]); w = np.ones(len(t)); q = np.deg2rad(40); R = np.array([[np.cos(q), -np.sin(q)], [np.sin(q), np.cos(q)]])
check('turning skin is not stretching it', C.skin(p, p @ R.T, t, w) == 1); check('pulling it to double length is', C.skin(p, p * [2, 1], t, w) == 0); check('so is folding it flat', C.skin(p, p * [1, .4], t, w) == 0)
s = np.sin(np.arange(60) / 6)[:, None]; k = s.copy(); k[30] += 1.5; check('an even swing has no jerks, a kick is seen', C.smooth(s) == 1 and C.smooth(k) < 1)
check('the same stride again and again is not variety', C.vary([30] * 8) == 0 and C.vary([25, 33, 29, 36, 27]) > .5)
f = np.full((200, 200, 3), 90, np.uint8); check('a foot the colour of the ground is not seen', C.stands_out(f, 100, 100, 17) == 0); f[90:111, 90:111] = 20; check('a dark one is', C.stands_out(f, 100, 100, 17) > .6); check('a foot off the edge is not judged', C.stands_out(f, 5, 100, 17) is None)
sr = 16000; T = np.arange(.4, 5, .43); x = np.random.RandomState(0).randn(sr * 6) * .002
for u in T: i = int(u * sr); d = np.arange(int(.15 * sr)) / sr; x[i:i + len(d)] += np.sin(2 * np.pi * 70 * d) * np.exp(-d * 28)
a, b = C.steps_heard(x, sr, T), C.steps_heard(x, sr, T + .2); check('steps on the beat of the feet score, steps off it do not', a > .8 and b < .3, (a, b))
check('old marks are untouched', watch.MARK['identity'] == .90 and watch.MARK['lips'] == .80 and watch.MARK['hands_planted'] == .90)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
