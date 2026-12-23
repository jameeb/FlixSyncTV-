"""How VISTA judges running animals. Adds measures of its own to watch.MARK; no existing mark is touched.

Two kinds, always told apart:
  BODY  read from the animal's own skeleton and skin while it runs (exact, but it cannot see a rendering fault)
  FILM  read from the finished pictures and sound, by a reader that is told only where the animal is
The marks are first guesses of what a viewer notices. The director's word outranks them.
"""
import numpy as np

from . import dashboard, watch

MARKS = dict(feet_grip=.88, feet_reach=.85, skin_holds=.90, moves_smoothly=.95, strides_vary=.50, feet_seen=.60, same_animal=.85, steady_light=.90, danger=.70, steps_heard=.80)
KIND = dict(feet_grip='BODY', feet_reach='BODY', skin_holds='BODY', moves_smoothly='BODY', strides_vary='BODY', danger='BODY', feet_seen='FILM', same_animal='FILM', steady_light='FILM', steps_heard='FILM')
AREA = dict(interaction=('feet_grip', 'feet_reach'), motion=('skin_holds', 'moves_smoothly', 'strides_vary'), consistency=('same_animal', 'steady_light'), camera=('feet_seen',), sound=('steps_heard',), story=('danger',))
SAY = dict(feet_grip='Planted feet do not slide', feet_reach='Feet reach the ground', skin_holds='Bodies do not stretch or melt', moves_smoothly='No jerks in the run', strides_vary='No two strides are the same', feet_seen='Feet stand out from the ground', same_animal='Same animal as the picture', steady_light='No flicker', danger='The hunter really gets close', steps_heard='Footfalls land with the feet')
WHY = dict(feet_grip=('action instructions', 'the step length does not match the speed of the ground'), feet_reach=('rig', 'the body rides too high for the legs'), skin_holds=('rig', 'the skin is shared between bones that move apart'), moves_smoothly=('action instructions', 'a foot is thrown or pulled too fast'),
           strides_vary=('action instructions', 'one stride is repeated like a machine'), feet_seen=('rendering', 'the feet are the same colour as the dirt, or dust hides them'), same_animal=('rig', 'the animal is bent beyond what one picture can show'), steady_light=('rendering', 'the light on the animal jumps'), danger=('scene plan', 'the hunter never comes close enough to matter'), steps_heard=('sound mix', 'the steps are not on the beat of the feet'))
watch.MARK.update({k: v for k, v in MARKS.items() if k not in watch.MARK}); watch.CAUSE.update({k: v for k, v in WHY.items() if k not in watch.CAUSE}); dashboard.NAMES.update({k: v for k, v in SAY.items() if k not in dashboard.NAMES})
for _a, _k in AREA.items(): watch.AREAS[_a] = tuple(dict.fromkeys(watch.AREAS[_a] + _k))


def feet(foot, down, ground, rest):
    """foot (n, 2) one foot joint per frame in world px; down (n,) planted; ground (n,) ground speed in px a frame; rest: its height when it stands. -> (grip, reach) lists"""
    grip, reach = [], []
    for i in range(1, len(foot)):
        if down[i] and down[i - 1]: grip.append(abs(foot[i, 0] - foot[i - 1, 0] + ground[i]) / ground[i])
        if down[i]: reach.append(abs(foot[i, 1] - rest) < 9)
    return grip, reach


def skin(rest, now, tri, seen):
    """How many of the visible skin triangles keep their size within .62 to 1.6 in every direction."""
    a, b = [np.stack([p[tri[:, 1]] - p[tri[:, 0]], p[tri[:, 2]] - p[tri[:, 0]]], 2) for p in (rest, now)]; s = np.linalg.svd(b @ np.linalg.inv(a), compute_uv=False); return float(np.average((s[:, 1] > .62) & (s[:, 0] < 1.6), weights=seen))


def smooth(angles):
    """angles (n, bones): share of moments without a kick."""
    d = np.unwrap(angles, axis=0); a = np.abs(np.diff(d, 2, axis=0)); return float((a < .5).mean())


def vary(lifts): return float(min(1, np.std(lifts) / max(np.mean(lifts), 1e-6) / .10))


def stands_out(frame, x, y, r):
    """Contrast of a foot against the ground right around it, 0..1."""
    h, w = frame.shape[:2]; R = int(r * 2.2)
    if x - R < 0 or y - R < 0 or x + R >= w or y + R >= h: return None
    p = frame[int(y) - R:int(y) + R, int(x) - R:int(x) + R].astype(np.float32); Y, X = np.mgrid[:p.shape[0], :p.shape[1]]; d = np.hypot(X - R, Y - R); a, b = p[d < r * .8].mean(0), p[d > r * 1.5].mean(0); return float(min(1, np.linalg.norm(a - b) / 60))


def steps_heard(sound, rate, times):
    """Do the low thumps in the sound sit on the footfalls? Compared with the same footfalls moved by half a step."""
    from scipy.signal import butter, sosfilt
    e = np.abs(sosfilt(butter(2, [40, 160], 'band', fs=rate, output='sos'), sound)); k = int(rate * .012); e = np.convolve(e, np.ones(k) / k, 'same'); rise = np.maximum(np.diff(e, prepend=0), 0); at = lambda t: float(np.mean([rise[max(0, int((x - .03) * rate)):int((x + .03) * rate)].sum() for x in t if 0 < x < len(sound) / rate - .1])); a, b = at(times), at([t + .055 for t in times]); return float(np.clip((a - b) / max(a, 1e-12) * 1.3, 0, 1))
