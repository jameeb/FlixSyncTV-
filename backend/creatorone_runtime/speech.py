"""Mouth shapes for a recorded line whose words are known: the script says which sounds come in which order, the recording says when.

CreatorOne always has both (shot["lines"][n]["text"] and its audio), so the lips can close on the real P, B and M instead of
guessing them from the sound alone. Steps:
  sounds()   spelling -> the sounds that shape the mouth (English rules; P, B and M are read reliably in most Latin-script languages)
  align()    best fit of that sequence to the recording's loudness, hiss and voice resonances, each sound with a plausible length
Returns None when it cannot be trusted (no Latin text, or the recording does not fit the words); the caller then measures by ear only.
Own code, no model, no download.
"""
import re

import numpy as np

# sound: (mouth shape, typical length in ms)
SOUNDS = {'m': ('A', 75), 'p': ('A', 85), 'b': ('A', 70), 'f': ('G', 95), 'v': ('G', 65), 's': ('B', 110), 'z': ('B', 80), 'S': ('B', 110),
          't': ('B', 70), 'd': ('B', 55), 'n': ('B', 65), 'k': ('B', 80), 'g': ('B', 60), 'T': ('B', 70), 'l': ('H', 60), 'r': ('C', 60),
          'h': ('C', 55), 'w': ('F', 65), 'y': ('B', 55), 'i': ('B', 80), 'I': ('B', 120), 'u': ('F', 115), 'e': ('C', 90), 'x': ('C', 60),
          'a': ('D', 115), 'o': ('E', 115), '_': ('X', 120)}
_ONES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()
_TENS = '_ _ twenty thirty forty fifty sixty seventy eighty ninety'.split()
_WORDS = {'the': 'Tx', 'a': 'x', 'of': 'xv', 'to': 'tu', 'two': 'tu', 'was': 'woz', 'who': 'hu', 'you': 'yu', 'your': 'yor', 'are': 'a', 'one': 'wan',
          'my': 'mai', 'by': 'bai', 'why': 'wai', 'i': 'ai', 'eye': 'ai', 'have': 'hav', 'give': 'giv', 'live': 'liv', 'some': 'sam', 'come': 'kam',
          'gone': 'gon', 'done': 'dan', 'love': 'lav', 'above': 'xbav', 'said': 'sed', 'says': 'sez', 'do': 'du', 'know': 'nou', 'no': 'nou', 'so': 'sou',
          'go': 'gou', 'people': 'pIpxl', 'they': 'Tei', 'their': 'Tex', 'there': 'Tex', 'where': 'wex', 'were': 'wx', 'what': 'wot', 'because': 'bikoz',
          'woman': 'wumxn', 'women': 'wimin', 'could': 'kud', 'would': 'wud', 'should': 'Sud', 'been': 'bin', 'once': 'wans', 'again': 'xgen',
          'mother': 'maTx', 'nothing': 'naTin', 'something': 'samTin', 'he': 'hI', 'she': 'SI', 'we': 'wI', 'me': 'mI', 'be': 'bI', 'move': 'muv',
          'child': 'tSaild', 'friend': 'frend', 'every': 'evri', 'only': 'ounli', 'never': 'nevx', 'our': 'aux', 'door': 'dor', 'poor': 'por',
          'climb': 'klaim', 'debt': 'det', 'doubt': 'daut', 'subtle': 'satxl', 'receipt': 'risIt', 'psalm': 'sam', 'coup': 'ku', 'corps': 'kor'}
_RULES = [(r'tch', 'tS'), (r'sch', 'sk'), (r'igh', 'ai'), (r'eigh', 'ei'), (r'ough', 'o'), (r'augh', 'o'), (r'ph', 'f'), (r'sh', 'S'), (r'ch', 'tS'),
          (r'th', 'T'), (r'wh', 'w'), (r'qu', 'kw'), (r'ck', 'k'), (r'dge', 'dS'), (r'^kn', 'n'), (r'^wr', 'r'), (r'^ps', 's'), (r'^pn', 'n'), (r'gh', 'g'),
          (r'mb$', 'm'), (r'mbs$', 'mz'), (r'mbed$', 'md'), (r'mn$', 'm'), (r'ng$', 'n'), (r'tion', 'Sxn'), (r'sion', 'Sxn'), (r'ture$', 'tSx'),
          (r'ay|ai|ey$', 'ei'), (r'ee|ea|ie(?=[a-z])', 'I'), (r'oo', 'u'), (r'ou|ow(?=[a-z])', 'au'), (r'ow$', 'ou'), (r'oa', 'ou'), (r'oi|oy', 'oi'),
          (r'au|aw|or|ore$|al(?=[lk])', 'o'), (r'ar', 'a'), (r'er|ir|ur', 'x'), (r'ew|ue$', 'u'),
          (r'a(?=[^aeiouy]e(s|d)?$)', 'ei'), (r'i(?=[^aeiouy]e(s|d)?$)', 'ai'), (r'o(?=[^aeiouy]e(s|d)?$)', 'ou'), (r'u(?=[^aeiouy]e(s|d)?$)', 'u'),
          (r'(?<=[bcdfgklpstz])le$', 'xl'), (r'(?<=[^aeiouy])es$', 'z'), (r'(?<=[^aeioutdy])ed$', 'd'), (r'(?<=[a-z][a-z])e$', ''), (r'y$', 'i'), (r'^y', 'y'),
          (r'([bcdfgklmnprstvz])\1', None), (r'c(?=[eiy])', 's'), (r'c', 'k'), (r'g(?=e)', 'dS'), (r'j', 'dS'), (r'x', 'ks'), (r'q', 'k'),
          (r'a', 'a'), (r'e', 'e'), (r'i', 'i'), (r'o', 'o'), (r'u', 'a'), (r'y', 'i'), (r'[bdfghklmnprstvwz]', None)]
_RULES = [(re.compile(p), v) for p, v in _RULES]


def _number(m):
    n = int(m.group())
    if n > 9999:
        return ' '.join(_ONES[int(c)] for c in m.group())
    out = []
    for size, name in ((1000, 'thousand'), (100, 'hundred')):
        if n >= size:
            out += [_ONES[n // size], name]
            n %= size
    if n >= 20:
        out.append(_TENS[n // 10])
        n %= 10
        if n:
            out.append(_ONES[n])
    elif n or not out:
        out.append(_ONES[n])
    return ' '.join(out)


def _word(w):
    if w in _WORDS:
        return _WORDS[w]
    out, i = '', 0
    while i < len(w):
        for rx, v in _RULES:
            m = rx.match(w, i)
            if m and m.end() > i:
                out += m.group()[0] if v is None else v
                i = m.end()
                break
        else:
            i += 1
    return out


def sounds(text):
    """[(sound, starts a word)] in speaking order, or [] when the words cannot be read."""
    t = re.sub(r'\d+', lambda m: ' ' + _number(m) + ' ', text.lower().replace('\u2019', "'"))
    letters = [c for c in t if c.isalpha()]
    if not letters or sum('a' <= c <= 'z' for c in letters) < 0.9 * len(letters):
        return []
    out = []
    for w in re.findall(r"[a-z']+", t):
        w = re.sub(r"'(s|d|m|t)$", r'\1', w).replace("'", '')
        out += [(s, k == 0) for k, s in enumerate(_word(w))]
    return out


def _costs(f):
    """How badly each frame fits each sound. f holds db (from the loudest parts), high and body (share of the energy), f1, f2."""
    db, high, body, f1, f2 = (f[k] for k in ('db', 'high', 'body', 'f1', 'f2'))
    n = len(db)
    over = lambda x, lim, w: np.clip((x - lim) / w, 0, 2) ** 2
    loud = lambda lim: over(-db, -lim, 8)                      # should be at least this loud
    soft = lambda lim: over(db, lim, 8)                        # should be no louder
    vowel = lambda a, b: loud(-14) + 1.5 * over(high, 0.25, .2) + np.clip(np.abs(np.log2(np.maximum(f1, 150) / a)) / .45, 0, 2) ** 2 * .8 + \
        np.clip(np.abs(np.log2(np.maximum(f2, 300) / b)) / .5, 0, 2) ** 2 * .8
    hum = loud(-26) + soft(-3) + over(high, .12, .15) + over(f1, 420, 200)
    c = {'_': soft(-36) * 1.5, 'm': hum + over(body, .10, .12), 'n': hum + over(-body, -.02, .05) * .5, 'p': soft(-24), 'b': soft(-15) + over(high, .2, .2),
         't': soft(-15) + .2, 'k': soft(-15) + .2, 'd': soft(-10) + .3, 'g': soft(-10) + .3, 's': over(-high, -.45, .2) + loud(-32), 'S': over(-high, -.30, .2) + loud(-32),
         'z': over(-high, -.25, .2) + loud(-32), 'f': over(-high, -.15, .15) + soft(-8), 'v': soft(-5) + .3, 'T': soft(-8) + .4, 'h': soft(-5) + .4,
         'l': vowel(400, 1200) * .5 + .3, 'r': vowel(420, 1300) * .5 + .3, 'w': vowel(350, 750) * .6 + .2, 'y': vowel(320, 2200) * .6 + .2,
         'i': vowel(400, 2000), 'I': vowel(320, 2300), 'u': vowel(380, 1000), 'e': vowel(560, 1800), 'x': vowel(500, 1400) * .8, 'a': vowel(720, 1300), 'o': vowel(560, 950)}
    return {k: np.concatenate([[0.0], np.cumsum(np.broadcast_to(v, (n,)))]) for k, v in c.items()}


LENGTH = 1.6        # weight of the length prior against the fit to the sound
LIMIT, LOOSE = 0.54, 0.80   # mean misfit per frame: at or below LIMIT the words match; up to LOOSE only if they fit clearly better than the same words backwards


def align(text, feats, hop, seq=None):
    """[(start, end, sound)] in frames, and the mean misfit; None when there is nothing to align. `seq` replaces the spelling rules."""
    seq = seq or sounds(text)
    n = len(feats['db'])
    if not seq or n < 3:
        return None
    units = [('_', 1)]                                        # pauses may appear before any word and at the end, and may be skipped
    for s, first in seq:
        if first and len(units) > 1:
            units.append(('_', 1))
        units.append((s, 0))
    units.append(('_', 1))
    cost = _costs(feats)
    speech = max(1, int((feats['db'] > -30).sum()))
    pace = np.clip(speech * hop * 1000 / sum(SOUNDS[s][1] for s, _ in seq), 0.4, 2.5)
    inf, best = 1e18, np.full(n + 1, 1e18)
    best[0] = 0.0
    back = []
    for s, optional in units:
        mean = max(2.0, SOUNDS[s][1] * pace / 1000 / hop)
        longest = n if s == '_' else max(6, int(mean * 4))
        new, frm = (best.copy(), np.arange(n + 1)) if optional else (np.full(n + 1, inf), np.zeros(n + 1, int))
        cs = cost[s]
        for d in range(3 if s == '_' else 2, min(longest, n) + 1):
            pen = 0.02 * d if s == '_' else LENGTH * np.log(d / mean) ** 2 * 2
            t = best[:n + 1 - d] + cs[d:] - cs[:n + 1 - d] + pen
            hit = t < new[d:]
            new[d:][hit] = t[hit]
            frm[d:][hit] = np.nonzero(hit)[0]
        best = new
        back.append(frm)
    if best[n] >= inf / 2:
        return None
    out, e = [], n
    for (s, _), frm in zip(units[::-1], back[::-1]):
        a = int(frm[e])
        if a < e:
            out.append((a, e, s))
        e = a
    fit = sum(cost[s][b] - cost[s][a] for a, b, s in out) / n
    return out[::-1], float(fit)


def shapes(text, feats, hop):
    """Mouth cues in seconds, or None when the words and the recording do not belong together."""
    r = align(text, feats, hop)
    if not r or r[1] > LOOSE:
        return None
    if r[1] > LIMIT:                # a natural voice in a real room fits less tightly than a clean one: compare instead of judging alone
        back = align(' '.join(text.split()[::-1]), feats, hop)
        if not back or r[1] > 0.9 * back[1]:
            return None
    out = []
    for a, b, s in r[0]:
        v = SOUNDS[s][0]
        if s == '_' and (b - a) * hop < 0.15 and a and b < len(feats['db']):
            v = 'B'                                           # too short to be a pause: the mouth passes through nearly shut
        if out and out[-1]['value'] == v and v != 'A':
            out[-1]['end'] = round(b * hop, 3)
        else:
            out.append({'start': round(a * hop, 3), 'end': round(b * hop, 3), 'value': v})
    return out
