"""One scene from several shots, cut like a film: who is on screen, how close, and whose voice is running under it.

A Shot is a stretch of the scene's one clock. Every character performs the whole scene once, so action and voice carry straight across a cut.
check() refuses an edit that hides who is talking, cuts inside a word, repeats a framing back to back or drops a line.
"""
from dataclasses import dataclass

import cv2
import numpy as np

SIZES = {'wide': 1.0, 'medium': 1.22, 'close': 1.5}          # how far into the picture a shot may go before the picture gives out


@dataclass
class Shot:
    who: str; start: float; end: float; size: str = 'wide'
    at: tuple = None            # what the frame is centred on, in picture pixels; None = the face
    to: tuple = None            # where the centre has moved by the end
    grow: float = 1.03          # slow push (over 1) or pull (under 1)
    zoom: float = 1.0           # held tighter than the size's own framing, the whole shot long (1 = as the size)
    why: str = ''


def frame(shot, u, centre, w=1280, h=720):
    """2x3 matrix from the drawn picture to the screen at u 0..1. The move is eased and never shows past the picture."""
    e = .35 * u + .65 * u * u * (3 - 2 * u); s0 = SIZES[shot.size] * shot.zoom; z = s0 * (1 + (shot.grow - 1) * e) if shot.grow >= 1 else s0 / shot.grow * (1 + (shot.grow - 1) * e)
    c = np.array(shot.at or centre, float); c = c + (np.array(shot.to, float) - c) * e if shot.to else c
    half = np.array([w, h]) / 2 / z; c = np.clip(c, half, np.array([w, h]) - half); return np.float32([[z, 0, w / 2 - z * c[0]], [0, z, h / 2 - z * c[1]]])


def grade(im, seed, grain=2.2):
    """The same fine grain on every shot, so a close-up does not look like another camera."""
    r = np.random.default_rng(seed); g = cv2.GaussianBlur(r.normal(0, 1, (im.shape[0] // 2, im.shape[1] // 2)).astype(np.float32), (0, 0), .6); g = cv2.resize(g, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR)
    return np.clip(im.astype(np.float32) + (g * grain * 1.8)[..., None], 0, 255).astype(np.uint8)


def check(shots, lines, seconds):
    """lines: [dict(who, start, words=[(start, end, word)])] on the scene's clock. -> list of problems, empty when the edit holds."""
    bad = []
    if abs(shots[0].start) > .02 or abs(shots[-1].end - seconds) > .05: bad.append('the shots do not cover the whole scene')
    for a, b in zip(shots, shots[1:]):
        if abs(a.end - b.start) > .02: bad.append(f'gap or overlap at {a.end:.2f}')
        if a.who == b.who and a.size == b.size and (a.to or a.at) == b.at: bad.append(f'jump cut at {b.start:.2f}: same person, same framing')
    for s in shots:
        if s.end - s.start < .9: bad.append(f'{s.who} at {s.start:.2f} is too short to read')
        if s.end - s.start > 6.5: bad.append(f'{s.who} at {s.start:.2f} holds longer than 6.5 s')
    on = lambda t: next((s.who for s in shots if s.start <= t < s.end), None)
    for L in lines:
        if L['words'][-1][1] > seconds: bad.append(f"{L['who']}'s line runs past the end")
        seen = np.mean([on((a + b) / 2) == L['who'] for a, b, _ in L['words']])
        if seen < .5: bad.append(f"{L['who']} is on screen for only {seen:.0%} of their own line")
        for a, b, w in L['words']:
            for s in shots[1:]:
                if a + .05 < s.start < b - .05: bad.append(f'cut at {s.start:.2f} lands inside "{w}"')
    return bad


def _room(x, rate, size, wet, seed):
    r = np.random.default_rng(seed); n = int(size * rate); ir = r.normal(0, 1, n) * np.exp(-np.arange(n) / rate * 6.9 / size); ir[:int(.006 * rate)] = 0; ir = np.convolve(ir, np.ones(5) / 5, 'same'); ir /= np.sqrt((ir ** 2).sum())
    m = len(x) + n; y = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]; return x + y * wet


def mix(lines, shots, seconds, rate=48000, pens=(), fps=24, tone=.0045):
    """lines: [dict(who, start, pcm)]; pens: [(who, per-frame 0/1 pen on paper)]. The room is one bed under every cut; a voice off screen or in a wide shot sits a little further away."""
    n = int(seconds * rate); out = np.zeros(n); t = np.arange(n) / rate
    for j, L in enumerate(lines):
        x = np.asarray(L['pcm'], float).copy(); x -= x.mean(); act = np.abs(x) > .02 * np.abs(x).max(); x *= .115 / max(np.sqrt((x[act] ** 2).mean()), 1e-9)              # every voice equally loud
        i = int(L['start'] * rate); y = np.zeros(n); m = min(len(x), n - i); y[i:i + m] = x[:m]
        near = np.interp(t, *zip(*[(q, {'wide': .82, 'medium': .92, 'close': 1.}[s.size] if s.who == L['who'] else .78) for s in shots for q in (s.start + .04, s.end - .04)])); out += _room(y, rate, .32, .10, 7 + j) * near
    r = np.random.default_rng(3); b = np.cumsum(r.normal(0, 1, n)); k = int(.05 * rate); b = b - np.convolve(b, np.ones(k) / k, 'same'); b /= np.abs(b).std(); out += b * tone
    for who, pen in pens:                                                             # the pen is heard while it is on the paper and its owner is in the picture
        h = r.normal(0, 1, n); h = h - np.convolve(h, np.ones(9) / 9, 'same'); h = np.convolve(h, np.ones(3) / 3, 'same'); p = np.interp(t, np.arange(len(pen)) / fps, np.asarray(pen, float)); g = np.interp(t, np.arange(0, seconds, .045), r.uniform(.35, 1., len(np.arange(0, seconds, .045))))
        near = np.interp(t, *zip(*[(q, {'wide': .8, 'medium': .9, 'close': 1.}[s.size] if s.who == who else .15) for s in shots for q in (s.start + .02, s.end - .02)])); out += h * p * g * near * .012
    fade = np.minimum(np.clip(t / .25, 0, 1), np.clip((seconds - t) / .6, 0, 1)); return np.tanh(out * fade * 1.15)
