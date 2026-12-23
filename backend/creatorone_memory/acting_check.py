"""Did the person do what the shot asked? Compares tracked points in the finished video with the shot's action list.

Input is a track of 133 whole-body points per frame (N,133,3), from any tracker. Output uses the same issue format as
MAGNUS (type, severity, message, time_span), so MAGNUS's own verdict() can judge it. MAGNUS itself is not changed.
Actions the points cannot show (eyes, lean, face, blink, hold) are reported as "not checked", never as passed.
"""
import numpy as np
from .acting import BEAT

HAND = {'l': slice(91, 112), 'r': slice(112, 133)}
REACH, TURN, WRITE, TAP, SPEECH = .4, .4, .05, .04, .3      # shares of what was asked; write/tap in shoulder widths; speech is a correlation
NOSE = .37      # how far a nose tip moves across the face, in face widths, per sine of the turn; set from renders at known angles (one man, +-8 degrees)


def _signals(k):
    k = np.asarray(k, float); mid = (k[:, 5, :2] + k[:, 6, :2]) / 2; S = np.median(np.linalg.norm(k[:, 5, :2] - k[:, 6, :2], axis=1))
    F = k[:, 23:91, :2]; ends = (F[:, 0] + F[:, 16]) / 2; wide = np.median(np.linalg.norm(F[:, 0] - F[:, 16], axis=1))
    face = (F[:, 30] - ends) / wide                                                            # nose against the jaw ends: turns, not head travel
    gap = np.linalg.norm(F[:, 62] - F[:, 66], axis=1) / np.linalg.norm(F[:, 27] - F[:, 8], axis=1)
    return {q: (k[:, s, :2].mean(1) - mid) / S for q, s in HAND.items()}, face, gap


def _noise(x): return float(np.median(np.linalg.norm(np.diff(x, 2, axis=0), axis=1))) if len(x) > 3 else 0.


def check(points, fps, actions, loud=None):
    """loud: how loud the speech is, one value per tracked frame. -> {'issues', 'actions', 'not_checked'}"""
    hands, face, gap = _signals(points); n = len(face); t = np.arange(n) / fps; out, skipped, issues = [], [], []; pose = (0., 0.)
    nf = _noise(face); at = lambda x, a, b: x[(t >= a) & (t <= b)]
    for a in sorted(actions, key=lambda a: a.get('at', 0)):
        do, t0 = a['do'], float(a.get('at', 0)); t1 = min(float(a.get('to', t0 + 1)), t[-1]); h = hands[a.get('hand', 'r')]
        if do in ('write', 'draw'): got, need = float(np.ptp(at(h, t0 + .3, t1 - .3), 0).max()), WRITE
        elif do == 'tap': got, need = float(np.ptp(at(h, t0 - .2, t0 + a.get('beat', .6) * a.get('times', 3) + .2), 0).max()), TAP
        elif do == 'reach':
            by = np.array(a['by'][:2], float); size = np.linalg.norm(by)
            if size < .05: skipped.append(do); continue                                                     # too small, or straight at the camera
            before = at(h, t0 - .5, t0 + .05); before = before if len(before) else h[:1]; mv = at(h, t0 + .55, t1 - .55) - np.median(before, 0)
            got, need = float((mv @ (by / size)).max() / size) if len(mv) else 0., REACH                    # only movement in the asked direction counts
        elif do == 'look':
            new = (a.get('yaw', 0.), a.get('pitch', 0.)); turn = np.radians(np.hypot(new[0] - pose[0], new[1] - pose[1])); pose = new
            if turn < np.radians(5): skipped.append(do); continue
            a0, a1 = at(face, t0 - .5, t0 + .1), at(face, t0 + .5, t0 + 1.1)
            if not len(a0) or not len(a1): skipped.append(do); continue
            got, need = float(np.linalg.norm(np.median(a1, 0) - np.median(a0, 0)) / (NOSE * np.sin(turn))), TURN  # 
        elif do in ('nod', 'shake'):
            w = at(face, t0, t0 + BEAT * a.get('times', 2) + .1)[:, 1 if do == 'nod' else 0]; got = float(np.ptp(w) / (NOSE * (1 if do == 'nod' else 2) * np.sin(np.radians(a.get('deg', 6))))) if len(w) > 2 else 0.; need = TURN
        else: skipped.append(do); continue
        ok = bool(got >= need and (do not in ('look', 'nod', 'shake') or np.ptp(face, 0).max() > 3 * nf))
        out.append({'action': do, 'from': t0, 'to': t1, 'got': round(got, 3), 'need': need, 'done': ok})
        if not ok: issues.append({'type': 'action_missing', 'severity': 'major', 'time_span': [round(t0, 2), round(t1, 2)], 'message': f"'{do}' was asked for at {t0:.1f}s but is not visible ({got:.2f}, needs {need})."})
    if loud is not None:
        l = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(loud)), loud); c = max((np.corrcoef(gap[max(0, s):n + min(0, s)], l[max(0, -s):n - max(0, s)])[0, 1] if gap.std() > 1e-6 else 0.) for s in (-1, 0, 1))
        out.append({'action': 'speech', 'got': round(float(c), 3), 'need': SPEECH, 'done': bool(c >= SPEECH)})
        if c < SPEECH: issues.append({'type': 'mouth_not_with_voice', 'severity': 'major', 'message': f"The mouth does not follow the voice (match {c:.2f}, needs {SPEECH})."})
    return {'issues': issues, 'actions': out, 'not_checked': sorted(set(skipped))}
