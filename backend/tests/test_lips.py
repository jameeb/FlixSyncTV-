"""Mouth shapes from the words themselves. Run: python tests/test_lips.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from creatorone_memory import lips
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
C = {c: i for i, c in enumerate(lips.CHANNELS)}
seq = lambda t: [s for s, *_ in lips.pronounce(t)]
check("words are read by sound, not by letter", seq("schedule") == ['S', 'K', 'EH', 'D', 'SH', 'UH', 'L'] and seq("we") == ['W', 'IY'] and seq("requires")[:3] == ['R', 'IY', 'K'], (seq("schedule"), seq("requires")))
check("a made-up name still gets sounds", len(seq("Drlagonzilla")) > 6 and all(s in lips.SHAPE for s in seq("Drlagonzilla")), seq("Drlagonzilla"))
check("numbers are spoken", seq("3") == seq("three")); check("text it cannot read is refused", lips.pronounce("\u6771\u4eac") == [])
v = lambda s: np.array(lips.SHAPE[s][0]); names = ['IY', 'AA', 'UW', 'F', 'S', 'SH', 'M']
check("ee, ah, oo, f, s, sh and m are different mouths", min(np.abs(v(a) - v(b)).max() for i, a in enumerate(names) for b in names[:i]) > .3)
say, t = [], .3
for s in ['M', 'AA', 'P', 'UW', 'F', 'IY', 'S', 'AE', 'B', 'AH']: say.append((t, t + .12, s, 1.0)); t += .12
T = lips.track(say, 60, 24, lead=0); at = lambda i: int(round((.3 + .12 * i + .06) * 24))
check("m, p and b really shut the mouth", max(T[at(i) - 1:at(i) + 2, 0].min() for i in (0, 2, 8)) < .02 and min(T[at(i) - 1:at(i) + 2, C['press']].max() for i in (0, 2, 8)) > .8)
check("ah drops the jaw, ee does not", T[at(1), 0] > .5 > T[at(5), 0] + .1, (T[at(1), 0], T[at(5), 0]))
check("oo rounds, and starts to before it is heard", T[at(3), C['round_']] > .7 and T[at(2), C['round_']] > .15, (T[at(3), C['round_']], T[at(2), C['round_']]))
check("f lifts the lower lip to the teeth", T[at(4), C['tuck']] > .7); check("silence closes the mouth", T[:4, 0].max() < .05 and T[-6:, 0].max() < .05, (T[:4, 0], T[-6:, 0]))
check("no part of the mouth jumps", np.abs(np.diff(T[:, :4], axis=0)).max() < .7, np.abs(np.diff(T[:, :4], axis=0)).max())
q = lips.track(say, 60, 24, lead=0, loud=np.zeros(60)); check("quiet speech is smaller, not a different shape", q[at(1), 0] < T[at(1), 0] and np.allclose(q[:, 1:], T[:, 1:]))
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
