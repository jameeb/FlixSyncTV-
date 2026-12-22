"""The action check on made-up point tracks: it must pass real movement and fail stillness. Run: python tests/test_acting_check.py"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from creatorone_memory.acting_check import check, NOSE
res = []
def ok(n, v, d=""): res.append(bool(v)); print(("[PASS] " if v else "[FAIL] ") + n + ("" if v else f" — {d}"))
n, fps = 80, 8; t = np.arange(n) / fps; r = np.random.default_rng(0); base = np.zeros((133, 3)); base[5, :2], base[6, :2] = (420, 300), (220, 300)
a = np.linspace(np.pi, 0, 17); base[23:40, :2] = np.c_[320 + 50 * np.cos(a), 120 + 70 * np.sin(a)]; base[50:54, :2] = np.c_[np.full(4, 320), np.linspace(110, 140, 4)]; base[23 + 62, :2] = (320, 160); base[23 + 66, :2] = (320, 162); base[91:112, :2] = (420, 480); base[112:133, :2] = (220, 480)
def track(): return np.repeat(base[None], n, 0) + np.dstack([r.normal(0, .3, (n, 133, 2)), np.zeros((n, 133, 1))])
win = lambda a, b: ((t >= a + .3) & (t <= b - .3)).astype(float)
acts = [dict(do='reach', at=1, to=4, hand='l', by=(0, -.2, 0)), dict(do='look', at=5, yaw=8), dict(do='nod', at=7, times=2, deg=9), dict(do='eyes', at=1, x=1)]; loud = np.clip(np.sin(2 * np.pi * .9 * t), 0, 1)
good = track(); good[:, 91:112, 1] -= (win(1, 4) * 40)[:, None]; good[:, 23 + 30, 0] += (t > 5.3) * 100 * NOSE * np.sin(np.radians(8)); x = np.clip((t - 7) / 1.2, 0, 1); good[:, 23 + 30, 1] += (1 - np.cos(4 * np.pi * x)) / 2 * 100 * NOSE * np.sin(np.radians(9)); good[:, 23 + 66, 1] += loud * 8
c = check(good, fps, acts, loud); ok("movement that was asked for passes", not c['issues'], c['issues']); ok("what points cannot show is listed as not checked", c['not_checked'] == ['eyes'], c['not_checked'])
c = check(track(), fps, acts, loud); ok("a still person fails every action", not any(a['done'] for a in c['actions']), c['actions']); ok("failures are major, so MAGNUS rejects the shot", c['issues'] and all(i['severity'] == 'major' for i in c['issues']))
bad = good.copy(); bad[:, 91:112, 1] = 2 * 480 - bad[:, 91:112, 1]; c = check(bad, fps, acts, loud); ok("a hand going the wrong way fails", [a['done'] for a in c['actions'] if a['action'] == 'reach'] == [False], c['actions'])
c = check(good, fps, acts, np.roll(loud, 5)); ok("a mouth out of step with the voice fails", any(i['type'] == 'mouth_not_with_voice' for i in c['issues']), c['actions'])
pan = good.copy(); pan[..., 0] += (t * 30)[:, None]; c = check(pan, fps, acts, loud); ok("a camera move alone changes nothing", not c['issues'], c['issues'])
still = track(); still[..., 0] += (t * 30)[:, None]; c = check(still, fps, acts, loud); ok("a camera move does not count as acting", not any(a['done'] for a in c['actions']), c['actions'])
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
