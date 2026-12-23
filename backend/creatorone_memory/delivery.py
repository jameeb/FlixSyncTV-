"""How a line is said -> how it is acted.

listen()  words with their times, and for each one how hard it is stressed: louder, higher and longer than its neighbours, measured in the recording
act()     what a person does with that: a breath before a phrase, the brow and a small nod on the word that carries it, a blink in the pause,
          eyes that find the listener when the point lands. `weight` is the character: .5 dry and still, 1 plain, 1.4 animated
Everything here comes from the recording; nothing is acted at random and a flat reading gives a flat performance.
"""
import re

import numpy as np

from creatorone_runtime import sound

from . import lips

SMALL = set("a an the of to in on at it is it's its isn't and but or we i you he she they him her them that this let then what's be was are for with as by our".split())
GAP = .11


def pitch(x, rate=16000, hop=160):
    """Hz per 10 ms, 0 where there is no voice. Two passes: find the speaker's own middle first, then stay near it; of several repeats that fit, the shortest is the note, the longer ones are octaves below it."""
    k = np.fft.rfftfreq(len(x), 1 / rate); y = np.fft.irfft(np.fft.rfft(x) * np.exp(-(np.maximum(k - 700, 0) / 200) ** 2) * (k > 60), len(x)); n = 800; win = np.hanning(n); norm = np.fft.irfft(np.abs(np.fft.rfft(win, 2048)) ** 2)
    R = np.array([np.fft.irfft(np.abs(np.fft.rfft(y[i:i + n] * win, 2048)) ** 2) / norm.clip(1e-3) for i in range(0, max(len(y) - n, 1), hop)]); loud = R[:, 0] > .003 * np.percentile(R[:, 0], 95)
    def go(lo, hi):
        a, b = int(rate / hi), int(rate / lo); Q = R[:, a:b]; top = Q.max(1, keepdims=True); peak = np.zeros(Q.shape, bool); peak[:, 1:-1] = (Q[:, 1:-1] >= Q[:, :-2]) & (Q[:, 1:-1] >= Q[:, 2:]) & (Q[:, 1:-1] > .85 * top); j = a + np.where(peak.any(1), peak.argmax(1), Q.argmax(1)); return np.where(loud & (R[np.arange(len(R)), j] > .5 * R[:, 0]), rate / j, 0.)
    f = go(65, 260); m = np.median(f[f > 0]) if (f > 0).any() else 120.; return go(m / 1.6, m * 1.6)


def listen(path, text, sure=False):
    """[dict(word, start, end, stress 0..1, rise in semitones, phrase, last)] or None when the words do not fit the recording."""
    r = lips.said(path, text, words=True, sure=sure)
    if not r: return None
    said, W = r; names = re.findall(r"[a-z0-9']+", text.lower().replace('\u2019', "'")); x = np.asarray(sound._pcm(path, 16000, 1), float).reshape(-1); x = x / max(np.abs(x).max(), 1e-9)
    if len(names) != len(W): names = names + [''] * (len(W) - len(names))
    f = pitch(x); mid = np.median(f[f > 0]) if (f > 0).any() else 100.; out = []; ph = 0
    for (i, a, b), nm in zip(W, names):
        if out and a - out[-1]['end'] >= GAP: ph += 1; out[-1]['last'] = True
        s = x[int(a * 16000):int(b * 16000)]; q = f[int(a * 100):int(b * 100) + 1]; q = q[q > 0]; cut = [v for v in s[:len(s) // 320 * 320].reshape(-1, 320)] or [s]
        out.append(dict(word=nm, start=a, end=b, loud=20 * np.log10(max(max(np.sqrt((c ** 2).mean()) if len(c) else 0 for c in cut), 1e-4)), rise=12 * np.log2(np.percentile(q, 85) / mid) if len(q) > 2 else 0., phrase=ph, last=False,
                        length=(b - a) / max(sum(1 for s0, _, sh, _ in said if a <= s0 < b and sh != '_'), 1)))
    out[-1]['last'] = True; z = lambda k: (lambda v: (v - v.mean()) / max(v.std(), 1e-6))(np.array([w[k] for w in out], float)); e = .45 * z('loud') + .40 * z('rise') + .35 * z('length') - np.array([.9 if w['word'] in SMALL else 0 for w in out])
    e = 1 / (1 + np.exp(-1.6 * (e - .3)))
    for w, v in zip(out, e): w['stress'] = float(v)
    return out


def act(words, start=0., weight=1.0, to=(0., 0.), away=None, hand=None, still=False):
    """Actions for acting.perform. to: where the listener is (eyes x, y); away: where the eyes go while thinking, before a phrase; hand: also stress words with it."""
    out, phrases = [], {}
    for w in words: phrases.setdefault(w['phrase'], []).append(w)
    end = -9.
    for n, (k, ws) in enumerate(sorted(phrases.items())):
        a, b = start + ws[0]['start'], start + ws[-1]['end']; key = max(ws, key=lambda w: w['stress']); at = start + (key['start'] + key['end']) / 2
        if not still: out.append(dict(do='lean', at=a - .42, to=a + .10, deg=-.9 * weight, fade=.3))                       # breath in
        if away and n: out.append(dict(do='eyes', at=max(end + .05, a - .45), x=away[0], y=away[1]))
        out.append(dict(do='eyes', at=(at - .30 if away and n and at - .3 > a else a - .05), x=to[0], y=to[1]))
        s = key['stress']
        if s > .35:
            out.append(dict(do='nod', at=at - .30, times=1, deg=round((2.0 + 4.5 * s) * weight, 2)))
            out.append(dict(do='face', at=at - .35, to=at + .45, brow=round(min(.25 + .10 * max(key['rise'], 0), .8) * weight, 2)))
        if hand: out.append(dict(do='beat', hand=hand, times=[start + (w['start'] + w['end']) / 2 for w in ws if w['stress'] > .55]))
        if n and a - end > .2: out.append(dict(do='blink', at=(a + end) / 2 - .1))
        end = b
    return out
