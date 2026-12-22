"""Subtitle files for a finished episode or film, timed from the shot plan.

Each shot may carry cues: [{"start": 0.5, "end": 2.0, "text": "..."}], seconds from the start of that shot (times are
optional: without them the line covers the shot). Shots without cues use their recorded lines, timed to the real speech. The film time of a cue is the planned start of its shot plus the cue
time, so regenerating or re-cutting a shot never moves anyone else's lines. Per-scene offsets and the two-line limit are
ideas adapted from Agnes Video Generator (MIT); this is CreatorOne's own code.
"""
import textwrap

from . import sound

LINE = 42
LINES = 2
MIN_SECONDS = 0.2


def film_cues(proj):
    out, dropped, t0, total_film = [], 0, 0.0, proj.planned_seconds()
    for _, sh in proj.all_shots():
        secs = sh['seconds']
        made = sh.get('cues')
        for c in made or sound.cues(proj, sh):
            text = ' '.join(str(c.get('text', '')).split())
            a = max(0.0, float(c.get('start') or 0.0))
            b = float(c['end']) if c.get('end') is not None else secs
            b = min(secs if made else total_film - t0, b)       # a spoken line may run on over the next picture
            if not text or b - a < MIN_SECONDS:
                dropped += 1
                continue
            rows = textwrap.wrap(text, LINE)
            blocks = ['\n'.join(rows[i:i + LINES]) for i in range(0, len(rows), LINES)]
            total, x = sum(len(k) for k in blocks), a
            for k in blocks:                       # long lines are split, each part on screen in proportion to its length
                y = x + (b - a) * len(k) / total
                out.append((t0 + x, t0 + y, k))
                x = y
        t0 += secs
    out.sort(key=lambda c: c[0])
    return out, dropped


def _time(t, sep):
    ms = int(round(t * 1000))
    return '%02d:%02d:%02d%s%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, sep, ms % 1000)


def write(proj, base):
    """Write base.srt and base.vtt. Returns None when the project has no cues."""
    cues, dropped = film_cues(proj)
    if not cues:
        return None
    with open(base + '.srt', 'w', encoding='utf-8') as f:
        for i, (a, b, x) in enumerate(cues, 1):
            f.write('%d\n%s --> %s\n%s\n\n' % (i, _time(a, ','), _time(b, ','), x))
    with open(base + '.vtt', 'w', encoding='utf-8') as f:
        f.write('WEBVTT\n\n')
        for a, b, x in cues:
            x = x.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
            f.write('%s --> %s\n%s\n\n' % (_time(a, '.'), _time(b, '.'), x))
    return {'srt': proj.rel(base + '.srt'), 'vtt': proj.rel(base + '.vtt'), 'cues': len(cues), 'cues_dropped': dropped}
