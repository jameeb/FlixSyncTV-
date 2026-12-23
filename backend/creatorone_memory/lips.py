"""What a mouth does while it says a known line.

  pronounce()  words -> sounds, from the CMU pronouncing dictionary (BSD licence, data/CMUDICT_LICENSE.txt); unknown words by spelling rules
  said()       when each of those sounds happens in the recording (creatorone_runtime.speech.align)
  track()      jaw and lips on every frame: each sound pulls each part of the mouth as hard as that sound needs it, and the neighbours
               share the rest, so "k" borrows the vowel's lips, "oo" rounds before it is heard, and only m, b and p shut the mouth

No model and no download. The timing is measured; the shapes are drawn from phonetics, not from a video of the speaker.
"""
import gzip
import os
import re

import numpy as np

from creatorone_runtime import speech

CHANNELS = ('open_', 'part', 'wide', 'round_', 'tuck', 'press', 'tongue')
#        jaw, lips parted, stretched, rounded, lower lip under the teeth, pressed, tongue tip      how firmly: jaw, parting, width/rounding
SHAPE = {
    '_': ((0, 0, 0, 0, 0, 0, 0), (1.0, 1.0, .5)),
    'M': ((0, 0, 0, 0, 0, 1, 0), (6, 9, .25)), 'B': ((0, 0, 0, 0, 0, 1, 0), (6, 9, .25)), 'P': ((0, 0, 0, 0, 0, 1, 0), (6, 9, .25)),
    'F': ((.08, .25, .1, 0, 1, 0, 0), (3, 5, .4)), 'V': ((.08, .25, .1, 0, 1, 0, 0), (3, 5, .4)),
    'S': ((.05, .66, .45, 0, 0, 0, 0), (2.6, 1.6, .7)), 'Z': ((.05, .60, .45, 0, 0, 0, 0), (2.6, 1.6, .7)),
    'SH': ((.10, .85, 0, .62, 0, 0, 0), (2.4, 1.6, 2.2)), 'ZH': ((.10, .85, 0, .62, 0, 0, 0), (2.4, 1.6, 2.2)),
    'T': ((.10, .34, .2, 0, 0, 0, .5), (1.5, .8, .2)), 'D': ((.12, .32, .2, 0, 0, 0, .5), (1.4, .8, .2)), 'N': ((.14, .24, .15, 0, 0, 0, .5), (1.2, .7, .2)),
    'TH': ((.16, .42, .1, 0, 0, 0, 1), (1.8, 1.2, .3)), 'L': ((.28, .34, .1, 0, 0, 0, .8), (1.0, .8, .25)), 'R': ((.18, .45, 0, .5, 0, 0, 0), (1.2, .9, 1.1)),
    'K': ((.18, .18, 0, 0, 0, 0, 0), (.6, .5, .1)), 'HH': ((.3, .28, 0, 0, 0, 0, 0), (.3, .3, .05)), 'Y': ((.12, .6, .7, 0, 0, 0, 0), (1.1, .9, .9)),
    'W': ((.16, .08, 0, 1, 0, 0, 0), (1.8, 2.2, 3.2)),
    'IY': ((.30, .72, 1.0, 0, 0, 0, 0), (2.4, 1.2, 1.6)), 'IH': ((.46, .48, .5, 0, 0, 0, 0), (2.4, 1, .9)), 'EH': ((.68, .42, .4, 0, 0, 0, 0), (2.8, 1, .9)),
    'AE': ((.88, .42, .45, 0, 0, 0, 0), (3.0, 1, 1)), 'AA': ((1.0, .28, 0, .05, 0, 0, 0), (3.2, 1, .9)), 'AH': ((.70, .30, 0, 0, 0, 0, 0), (2.8, .9, .6)),
    'AX': ((.46, .24, .05, 0, 0, 0, 0), (1.5, .7, .3)), 'AO': ((.72, .15, 0, .62, 0, 0, 0), (2.8, 1, 1.8)), 'OW': ((.48, .1, 0, .80, 0, 0, 0), (2.4, 1, 2.2)),
    'UW': ((.26, .10, 0, 1, 0, 0, 0), (1.4, 1.5, 2.8)), 'UH': ((.30, .2, 0, .60, 0, 0, 0), (2.0, 1, 1.6)), 'ER': ((.36, .3, 0, .45, 0, 0, 0), (2.0, 1, 1.3))}
# dictionary sound -> [(shape here, sound the aligner listens for)]
_ARPA = {'AA': [('AA', 'a')], 'AE': [('AE', 'a')], 'AH': [('AH', 'a')], 'AO': [('AO', 'o')], 'AW': [('AA', 'a'), ('UH', 'u')], 'AY': [('AA', 'a'), ('IH', 'i')], 'EH': [('EH', 'e')],
         'ER': [('ER', 'x')], 'EY': [('EH', 'e'), ('IY', 'i')], 'IH': [('IH', 'i')], 'IY': [('IY', 'I')], 'OW': [('OW', 'o'), ('UW', 'u')], 'OY': [('AO', 'o'), ('IH', 'i')], 'UH': [('UH', 'u')],
         'UW': [('UW', 'u')], 'B': [('B', 'b')], 'CH': [('T', 't'), ('SH', 'S')], 'D': [('D', 'd')], 'DH': [('TH', 'T')], 'F': [('F', 'f')], 'G': [('K', 'g')], 'HH': [('HH', 'h')],
         'JH': [('D', 'd'), ('SH', 'S')], 'K': [('K', 'k')], 'L': [('L', 'l')], 'M': [('M', 'm')], 'N': [('N', 'n')], 'NG': [('K', 'n')], 'P': [('P', 'p')], 'R': [('R', 'r')], 'S': [('S', 's')],
         'SH': [('SH', 'S')], 'T': [('T', 't')], 'TH': [('TH', 'T')], 'V': [('V', 'v')], 'W': [('W', 'w')], 'Y': [('Y', 'y')], 'Z': [('Z', 'z')], 'ZH': [('SH', 'S')]}
_SPELT = {'m': 'M', 'p': 'P', 'b': 'B', 'f': 'F', 'v': 'V', 's': 'S', 'z': 'Z', 'S': 'SH', 't': 'T', 'd': 'D', 'n': 'N', 'k': 'K', 'g': 'K', 'T': 'TH', 'l': 'L', 'r': 'R', 'h': 'HH', 'w': 'W',
          'y': 'Y', 'i': 'IH', 'I': 'IY', 'u': 'UW', 'e': 'EH', 'x': 'AX', 'a': 'AH', 'o': 'AO'}
_DICT = {}


def _dictionary():
    if not _DICT:
        with gzip.open(os.path.join(os.path.dirname(__file__), 'data', 'cmudict.gz'), 'rt', encoding='utf-8') as f:
            for row in f:
                w, _, p = row.split('#')[0].strip().partition(' ')
                if w and '(' not in w:
                    _DICT[w] = p
    return _DICT


def pronounce(text):
    """[(shape, sound for the aligner, starts a word, stress 0..1)]; [] when the words cannot be read."""
    if not speech.sounds(text):
        return []
    t = re.sub(r'\d+', lambda m: ' ' + speech._number(m) + ' ', text.lower().replace('\u2019', "'")); out = []
    for w in re.findall(r"[a-z']+", t):
        p = _dictionary().get(w) or _dictionary().get(w.strip("'")); first = True
        if p:
            for q in p.split():
                stress = q[-1] if q[-1].isdigit() else ''; q = q.rstrip('012'); parts = _ARPA[q]
                if q == 'AH' and stress == '0': parts = [('AX', 'x')]
                for s, a in parts:
                    out.append((s, a, first, {'1': 1.0, '2': .85, '0': .7}.get(stress, 1.0))); first = False
        else:
            for a, first in speech.sounds(w): out.append((_SPELT[a], a, first, 1.0))
    return out


def _pauses(db, hop, least=.11):
    """[(start, end)] in frames where the voice is really gone, between the first and the last sound."""
    q = db < max(-30, np.percentile(db, 95) - 34); on = np.flatnonzero(~q); out = []; i = int(on[0]) if len(on) else 0; last = int(on[-1]) if len(on) else 0
    while i < last:
        if q[i]:
            j = i
            while q[j]: j += 1
            if (j - i) * hop >= least: out.append((i, j))
            i = j
        else: i += 1
    return out, (int(on[0]) if len(on) else 0), last + 1


def _pieces(text, feats, hop):
    """[(text of a phrase, first frame, last frame)]: each full stop or comma goes to the silence that suits the lengths best; a comma may be spoken through."""
    parts = [p for p in re.findall(r"[^.,;:!?\u2014]+[.,;:!?\u2014]*", text) if re.search(r"\w", p)]; holes, a, b = _pauses(feats['db'], hop)
    if len(parts) < 2 or not holes: return [(text, 0, len(feats['db']))]
    size = [sum(speech.SOUNDS[x[1]][1] for x in pronounce(p)) or 60 for p in parts]; quiet = lambda i, j: sum(max(min(y, j) - max(x, i), 0) for x, y in holes)
    total = (b - a) - quiet(a, b); pace = total / sum(size); best = {(0, a): (0., [])}                     # (phrases placed, where the next one starts) -> cost, cuts
    for n in range(len(parts)):
        new = {}
        for (k, at), (c, cuts) in best.items():
            for m in range(n + 1, len(parts) + 1):                                                        # phrases k..m-1 are said without a break
                if k != n: break
                want = sum(size[k:m]) * pace; skipped = sum(1.2 if parts[i].rstrip()[-1:] in '.!?' else .25 for i in range(k, m - 1))
                for x, y in (holes if m < len(parts) else [(b, b)]):
                    if x <= at: continue
                    d = x - at - quiet(at, x); inner = sum(.5 for u, v in holes if at < u and v < x); v = c + (np.log(max(d, 1) / want) * 2.2) ** 2 + skipped + inner - min((y - x) * hop, .4) * 1.5
                    if v < best.get((m, y), new.get((m, y), (1e9,)))[0]: new[(m, y)] = (v, cuts + [(k, m, at, x)])
        for q, v in new.items():
            if v[0] < best.get(q, (1e9,))[0]: best[q] = v
    done = [v for (k, _), v in best.items() if k == len(parts)]
    return [(' '.join(parts[k:m]), x, y) for k, m, x, y in min(done)[1]] if done else [(text, 0, len(feats['db']))]


def said(path, text, words=False, sure=False):
    """[(start s, end s, shape, stress)] for one recorded line, or None when the words and the recording do not belong together. words=True adds [(word number, start s, end s)]; sure=True: a transcript has already confirmed these are the words, so only the timing is measured.
    The full stops and commas are tied to the silences first, so a long pause cannot pull the words around it out of place."""
    from creatorone_runtime import performance as p
    hop = p.HOP / p.RATE; feats = p._features(path); whole = pronounce(text)
    if not whole: return None
    flip = lambda seq: [(a, f) for w in _split(seq)[::-1] for _, a, f, _ in w]; fit = back = n = 0; out, W = [], []; end = 0.
    for t, x, y in _pieces(text, feats, hop):
        x0, y0 = max(x - 3, 0), min(y + 3, len(feats['db'])); f = {k: v[x0:y0] for k, v in feats.items()}; seq = pronounce(t)
        r = speech.align(t, f, hop, seq=[(a, k) for _, a, k, _ in seq])
        if not r: return None
        fit += r[1] * (y0 - x0); n += y0 - x0; q = speech.align(t, f, hop, seq=flip(seq)); back += (q[1] if q else 9.) * (y0 - x0)
        names = iter(seq)
        for a, b, s in r[0]:
            a, b = (a + x0) * hop, (b + x0) * hop
            if s == '_': continue
            q = next(names); a = max(a, end)
            if a - end >= .10 or not out: out.append((end, a, '_', 1.0))
            elif a > end: out[-1] = (out[-1][0], a) + out[-1][2:]
            b = max(b, a + hop)
            if q[2] or not W: W.append([len(W), a, b])
            W[-1][2] = b; out.append((a, b, q[0], q[3])); end = b
    fit, back = fit / n, back / n
    if not sure and (fit > speech.LOOSE or (fit > speech.LIMIT and fit > .9 * back)): return None
    out.append((end, max(end, len(feats['db']) * hop), '_', 1.0)); return (out, [tuple(w) for w in W]) if words else out


def _split(seq):
    out = []
    for x in seq:
        if x[2] or not out: out.append([])
        out[-1].append(x)
    return out


def track(spoken, frames, fps, start=0.0, loud=None, lead=.045):
    """(frames, 7) in the order of CHANNELS. `loud` 0..1 per frame changes how big the mouth gets, never which shape it makes."""
    t = np.arange(frames) / fps - start + lead; tail = [(-9, 0, '_', 1.0)] + list(spoken) + [(spoken[-1][1], 1e4, '_', 1.0)]
    num = np.zeros((frames, 7)); den = np.full((frames, 7), 1e-6); shut = np.zeros(frames); tuck = np.zeros(frames)
    reach = np.array([.038, .038, .060, .080, .035, .032, .035])        # seconds: how far a sound spreads into its neighbours; rounding spreads furthest
    for a, b, s, k in tail:
        v, (dj, dp, dw) = SHAPE[s]; v = np.array(v, float)
        if s in ('_',): out_ = np.maximum(np.maximum(a - t, t - b), 0)
        else:
            c, h = (a + b) / 2, max((b - a) / 2 * .55, .008); out_ = np.maximum(np.abs(t - c) - h, 0)
        v[:4] *= k if v[0] > .15 else 1
        far = np.exp(-(out_[:, None] / reach[None]) ** 1.5) * np.array([dj, dp, dw, dw, 1, 1, 1])[None]
        num[:, :4] += far[:, :4] * v[None, :4]; den[:, :4] += far[:, :4]
        num[:, 6] += far[:, 6] * v[6]; den[:, 6] += far[:, 6]
        w = np.exp(-(np.maximum(np.maximum(a - t, t - b), 0) / .022) ** 2)
        if s in 'MBP' and len(s) == 1: shut = np.maximum(shut, w)
        if s in 'FV' and len(s) == 1: tuck = np.maximum(tuck, w)
    m = num / den
    big = np.ones(frames)
    if loud is not None:
        q = np.convolve(np.pad(np.asarray(loud, float), 2, mode='edge'), [.1, .2, .4, .2, .1], 'valid'); big = .80 + .38 * q; m[:, 0] *= big
    m[:, 0] *= 1 - shut; m[:, 1] *= 1 - shut; m[:, 5] = shut; m[:, 4] = tuck; m[:, 6] *= 1 - shut
    g = np.array([.06, .88, .06]); body = np.stack([np.convolve(np.pad(m[:, i], 1, mode='edge'), g / g.sum(), 'valid') for i in range(7)], 1)
    body[shut > .75, :2] = 0                                              # a closed mouth gets a frame that is really closed
    for r in (range(1, frames), range(frames - 2, -1, -1)):               # a jaw has weight: from shut to wide takes at least two frames; closures are kept
        for i in r: body[i, :2] = np.minimum(body[i, :2], body[i - 1 if r.step > 0 else i + 1, :2] + 14.4 / fps * np.array([big[i], 1]))
    return body
