"""Turns a short list of actions into movement for every frame of an Actor.

  {'do': 'look', 'at': 1.0, 'yaw': -12, 'pitch': 8}      turn the head there and stay (degrees; yaw + is picture right, pitch + is down)
  {'do': 'nod', 'at': 4.0, 'times': 2}                   {'do': 'shake', 'at': 4.0}
  {'do': 'tap', 'at': 1.0, 'hand': 'l', 'times': 3}      {'do': 'write', 'at': 0, 'to': 6, 'hand': 'r'}
  {'do': 'reach', 'at': 5, 'to': 7, 'hand': 'l', 'by': (0, -.1, 0)}     hand moves by that much (shoulder widths: right, down, away) and returns
  {'do': 'hold', 'at': 1, 'to': 4, 'hand': 'r', 'turn': (-12, 8, 0)}   turn what the hand holds (degrees), then turn it back
  {'do': 'lean', 'at': 3, 'to': 6, 'deg': 3}             {'do': 'face', 'at': 9, 'to': 12, 'smile': .6, 'brow': .3}
  {'do': 'eyes', 'at': 2.0, 'x': .8, 'y': 0}              look with the eyes only (-1..1); eyes also lead every head turn
  {'do': 'blink', 'at': 2.0}                             ordinary blinks are added by themselves
Speech: `mouth` is the track CreatorOne already makes from a voice recording (creatorone_runtime.performance.mouth)."""
import numpy as np

from .actor import rot
BEAT = .75        # seconds for one nod or one shake


def _ease(x):
    x = np.clip(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10)


def _window(t, a, b, fade=.45):
    fade = min(fade, max((b - a) / 2, 1e-3)); return _ease((t - a) / fade) * _ease((b - t) / fade)


def _spring(target, fps, hz, damp=.82):
    """Follow a target the way a body does: starts late, moves fast, settles."""
    y = np.array(target[0], float); v = np.zeros_like(y); w = 2 * np.pi * hz; out = np.empty_like(target); sub = 8; dt = 1 / fps / sub
    for i, g in enumerate(target):
        for _ in range(sub):
            v = v + dt * (w * w * (g - y) - 2 * damp * w * v); y = y + dt * v
        out[i] = y
    return out


def _page(actor, hand):
    """Directions along the surface the pen is on: across the page and up the page."""
    k = actor.k[(91 if hand == 'l' else 112):][:21, :2]; c = k.mean(0); s = actor.size; d = actor.plate.d; h, w = d.shape
    y0, y1, x0, x1 = [int(v) for v in (max(c[1] - .1 * s, 0), min(c[1] + .5 * s, h - 1), max(c[0] - .4 * s, 0), min(c[0] + .5 * s, w - 1))]
    yy, xx = np.mgrid[y0:y1:4, x0:x1:4]; z = d[yy, xx]; P = np.stack([(xx - w / 2) * z / actor.f, (yy - h / 2) * z / actor.f, z], -1).reshape(-1, 3)
    P = P[np.abs(P[:, 2] - np.median(P[:, 2])) < .25 * np.median(P[:, 2])]
    n = np.linalg.svd(P - P.mean(0), full_matrices=False)[2][2]; u = np.array([1., 0, 0]) - n[0] * n; u /= np.linalg.norm(u); v = np.cross(n, u); v = v if v[1] < 0 else -v
    n = n if n[1] < 0 else -n                                                   # off the page = up
    return u, v, n


def _line(deg):
    """Directions for writing: along the line (deg = its slope in the picture, up is positive), up the letters, off the page."""
    r = np.radians(deg); return np.array([np.cos(r), -np.sin(r), 0]), np.array([-np.sin(r), -np.cos(r), 0]), np.array([0, -1., 0])


def _hand(x, size, span, ink, seed, begin=0.):
    """Handwriting over time x (seconds). -> along the line, (arm's share of the height, wrist angle in degrees), pen lifted 0..1; in shoulder widths.
    Words of three to seven letters; letters differ in height and speed; between words the pen lifts and the hand steps on."""
    r = np.random.default_rng(seed); T = x.max() if len(x) else 0; along, wrist, lift = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x); t, pos = .15, begin; along[:] = begin; step = size * .62
    while t < T:
        for _ in range(r.integers(3, 8)):
            d = r.uniform(.15, .24); m = (x >= t) & (x < t + d); f = (x[m] - t) / d; tall = r.choice([.7, .8, 1., 1.7], p=[.35, .3, .2, .15])
            wrist[m] = np.sin(2 * np.pi * f) * tall; along[m] = pos + step * (f - .18 * np.sin(2 * np.pi * f)); pos += step; t += d
            if t >= T: break
        g = r.uniform(.16, .34) + (r.uniform(.3, .8) if r.random() < .25 else 0); m = (x >= t) & (x < t + g); f = (x[m] - t) / g; lift[m] = np.sin(np.pi * f); hop = step * 1.1
        if ink and pos > span: hop = -pos                                               # next line
        elif not ink and pos > span: hop = -pos * r.uniform(.6, 1.)
        along[m] = pos + hop * _ease(f); pos += hop; t += g
    along[x >= t] = pos; return along, (np.zeros_like(x), wrist * size / .35 * 57.3 * .5), lift


def perform(actor, actions, n, fps, seed=0, mouth=None, loud=None, speak=1.3):
    """-> list of (bone matrices, face amounts), one per frame. speak: how wide the mouth opens on speech."""
    t = np.arange(n) / fps; r = np.random.default_rng(seed); S = np.linalg.norm(actor.p3(actor.k[5, :2]) - actor.p3(actor.k[6, :2]))
    head, lean, hands = np.zeros((n, 3)), np.zeros((n, 3)), {'l': np.zeros((n, 3)), 'r': np.zeros((n, 3))}
    quick = np.zeros((n, 3))                                                     # nods and shakes: too fast for the slow easing of a look
    written, fine = [], {'l': np.zeros((n, 3)), 'r': np.zeros((n, 3))}
    twist = {'l': np.zeros((n, 3)), 'r': np.zeros((n, 3))}; smile, brow, blinks, used, eyes = np.zeros(n), np.zeros(n), [], set(), np.zeros((n, 2))
    for a in actions:
        t0 = float(a.get('at', 0)); t1 = float(a.get('to', t0 + 1)); do = a['do']; q = a.get('hand', 'r')
        if do == 'look':
            i = t >= t0; big = np.abs([a.get('pitch', 0) - head[min(int(t0 * fps), n - 1), 0], a.get('yaw', 0) - head[min(int(t0 * fps), n - 1), 1]]).max()
            head[i] = [a.get('pitch', 0), a.get('yaw', 0), a.get('tilt', 0)]
            if big > 8: blinks.append(t0 + .08)                                 # people blink through a big head turn
        elif do in ('nod', 'shake'):
            m = a.get('times', 2); x = np.clip((t - t0) / (BEAT * m), 0, 1); d_ = a.get('deg', 6)      # a nod goes down and comes back; a shake goes both ways
            if do == 'nod': quick[:, 0] += d_ * (1 - np.cos(2 * np.pi * m * x)) / 2 * (1 - .35 * x)
            else: quick[:, 1] += d_ * np.sin(2 * np.pi * m * x) * np.sin(np.pi * x) ** .5
        elif do == 'lean':
            lean += np.outer(_window(t, t0, t1, a.get('fade', .8)), [a.get('deg', 3), a.get('turn', 0), a.get('side', 0)])
        elif do == 'reach':
            hands[q] += np.outer(_window(t, t0, t1, a.get('fade', .55)), np.array(a['by']) * S); used.add(q)
        elif do == 'rest':                                                               # this hand stays where it is on the table, whatever the body does
            used.add(q)
        elif do == 'hold':
            twist[q] += np.outer(_window(t, t0, t1, a.get('fade', .6)), a['turn']); used.add(q)
        elif do == 'tap':
            m = a.get('times', 3); u, v, nn = _page(actor, q) if a.get('page') else (np.array([1., 0, 0]), np.array([0, -1., 0]), np.array([0, 0, -1.]))
            per = .38; w = _window(t, t0 - .35, t0 + per * m + .35, .35); ph = np.clip((t - t0) / per, 0, m)
            lift = np.where((ph > 0) & (ph < m), np.sin(np.pi * (ph % 1)) ** 2, 0); step = np.floor(ph) + _ease((ph % 1) * 1.6)
            hands[q] += np.outer(w * lift, .075 * S * v + .05 * S * nn) + np.outer(w * (step - m / 2) / m, -.22 * S * u + .06 * S * v); used.add(q)
        elif do == 'write':
            u, v, nn = _line(a.get('line', 0)); w = _window(t, t0, t1, .35); size = a.get('size', .016); x = np.clip(t - t0, 0, t1 - t0)
            along, up, off = _hand(x, size, a.get('span', .22), a.get('ink', True), seed + int(t0 * 10), a.get('begin', 0.)); written.append((q, t0, t1, off))
            hands[q] += np.outer(w * along * S, u) + np.outer(w * up[0] * S, v) + np.outer(w * off * .012 * S, nn); used.add(q)       # the arm carries the hand from word to word
            fine[q] += np.outer(w, [0, 0, 1.]) * (up[1] * a.get('wrist', 1.))[:, None]                                      # the letters come from fingers and wrist
        elif do == 'face':
            w = _window(t, t0, t1, .5); smile += w * a.get('smile', 0); brow += w * a.get('brow', 0)
        elif do == 'eyes':
            eyes[t >= t0] = [a.get('x', 0), a.get('y', 0)]
        elif do == 'blink':
            blinks.append(t0)
        else:
            raise ValueError('unknown action: %s' % do)
    seated = any(a['do'] == 'rest' for a in actions)                              # arms on a table hold the shoulders: only a small slow lean is left
    if seated: lean[:, 1:] *= .25; lean[:, 0] *= .5
    # life under everything: slow drift of the head and shoulders, breathing, and small stresses on loud words
    nz = lambda hz: sum(np.sin(2 * np.pi * hz * m * t + r.uniform(0, 6.28)) / m for m in (.61, 1., 1.73)) / 2.2
    want = head + quick; head = _spring(head, fps, 1.7) + _spring(quick, fps, 6.0, .9); lead = np.stack([(want[:, 1] - head[:, 1]) / 9, (want[:, 0] - head[:, 0]) / 9], 1)      # eyes get there first
    head = head + np.stack([nz(.21) * .35, nz(.17) * .5, nz(.13) * .3], 1)          # a held head is nearly still; more than this looks like floating
    follow = 0. if seated else 1.; lean[:, 1] += head[:, 1] * .10 * follow; lean[:, 2] += head[:, 2] * .08 * follow; lean[:, 0] += head[:, 0] * .06 * follow          # shoulders go along a little, later (lean is slower)
    if loud is not None:
        e = np.interp(t, np.linspace(0, n / fps, len(loud)), loud); e = _spring(e[:, None], fps, 2.6)[:, 0]; slow = _spring(e[:, None], fps, .45)[:, 0]
        head[:, 0] += (e - slow) * 4.0; head[:, 1] += slow * nz(.55) * 3.2; head[:, 2] += slow * nz(.4) * 2.2; brow = brow + np.clip(e - slow, 0, 1) * .6; lean[:, 0] += slow * 1.0
    lean = _spring(lean, fps, .45 if seated else .7, 1.); lean[:, 0] += (.18 if seated else .3) * np.sin(2 * np.pi * t / 3.9); lean[:, 2] += nz(.12) * (.08 if seated else .3)      # weight moves slowly
    for q in used:
        hands[q] = _spring(hands[q], fps, 6.0, .9); twist[q] = _spring(twist[q], fps, 2.2, .85) + fine[q]
    x = r.uniform(1.0, 2.6)
    while x < n / fps:
        if all(abs(x - b) > 1.1 for b in blinks): blinks.append(x)
        x += r.uniform(2.2, 4.8)
    x, dart = .5, np.zeros((n, 2))
    while x < n / fps:                                                           # eyes are never perfectly still
        dart[t >= x] = r.normal(0, [.10, .05]); x += r.uniform(.5, 1.9)
    look = np.clip(_spring(eyes + dart, fps, 9.0, 1.0) + lead, -1, 1); lid = np.zeros(n)
    for b in blinks:
        lid = np.maximum(lid, np.where(t < b + .07, np.clip((t - b) / .07, 0, 1), np.clip(1 - (t - b - .10) / .15, 0, 1)))
    actor.pen = {q: np.max([(t >= a0 + .3) * (t <= a1 - .3) * (off < .02) for q2, a0, a1, off in written if q2 == q], 0) for q in {w_[0] for w_ in written}}
    out = []
    for i in range(n):
        m = mouth[i] if mouth is not None else (0, .9, 0, 0, 0)
        T = {'torso': rot(*lean[i]), 'head': rot(*(head[i] - lean[i] * .6))}
        T.update({q + '_hand': rot(*twist[q][i]) for q in used if np.abs(twist[q][i]).max() > 1e-3})
        out.append((actor.solve(T, {q: hands[q][i] for q in used}), dict(blink=float(lid[i]), open_=float(min(m[0] * speak, 1.15)), wide=float(np.clip((m[1] - .88) * 5, -.3, .7)), round_=float(m[2]), teeth=float(m[3]), gaze=(float(look[i, 0]), float(look[i, 1])),
                                                                                              brow=float(np.clip(brow[i], -1, 1)), smile=float(np.clip(smile[i], -1, 1)))))
    return out


def ink(actor, frames, actions, fps, hand, nib, colour=(28, 28, 34), width=1):
    """Writing leaves writing. Call after perform(). The background for every frame, with the line the nib has drawn so far while it was on the page.
    nib: the pen's point in the start frame. Yields the same array while nothing new was drawn."""
    import cv2
    page = actor.plate.rgb.copy(); last = None; pen = actor.pen.get(hand, np.zeros(len(frames)))
    for i, (M, _) in enumerate(frames):
        p = actor.tip(M, hand, nib); down = bool(pen[i])
        if down and last is not None and np.linalg.norm(p - last) < .12 * actor.size:
            page = page.copy(); cov = np.zeros(page.shape[:2], np.uint8); cv2.line(cov, tuple(int(v * 16) for v in last), tuple(int(v * 16) for v in p), 255, max(1, int(round(width))), cv2.LINE_AA, 4)
            c = (cov.astype(np.float32) / 255 * .48)[..., None]; page = (page * (1 - c) + np.array(colour) * c).astype(np.uint8)
        last = p if down else None
        yield page
