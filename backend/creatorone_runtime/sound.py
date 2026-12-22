"""Dialogue timing, even line levels and continuous ambience for long-form projects. ffmpeg + numpy, CPU only, no downloads.

A shot may carry spoken lines, recorded or made by any voice engine:
    shot["lines"] = [{"character": "A", "text": "...", "audio": "audio/line1.wav", "start": 0.4}]      # start is optional
An environment in the continuity bible may carry a background sound:
    environments["lab"]["ambience"] = "audio/hum.wav"   or   {"src": "audio/hum.wav", "lufs": -38}

Each line is measured (its real first and last sound, not the file length), so CreatorOne can say before any shot is made
which shots are too short for what is said in them, lengthen those shots, time captions to the speech, and put every line at
the same level. Lines and ambience are laid over the joined segment, so a cut never cuts or restarts them.
"""
import hashlib
import json
import math
import os
import subprocess
import tempfile

import numpy as np

from . import media

LEAD, GAP, TAIL = 0.20, 0.25, 0.20      # seconds before the first line, between lines, after the last
LINE_LUFS = -18.0
AMBIENCE_LUFS = -38.0
EFFECT_LUFS = -22.0
EDGE_FADE = 0.4                         # ambience fade where a scene starts or ends
MIN_SHOT = 2.0                          # a shot that gives time away keeps at least this
WORDS_PER_SECOND = 2.5                  # only for lines with no recording yet; always reported as an estimate


class SoundError(RuntimeError):
    pass


def resolve(proj, path):
    """Sound files must live in the project folder (or a folder listed in CREATORONE_AUDIO_DIRS)."""
    p = os.path.realpath(proj.abspath(str(path)))
    roots = [proj.root] + [d for d in os.environ.get('CREATORONE_AUDIO_DIRS', '').split(os.pathsep) if d]
    if not any(p.startswith(os.path.realpath(r) + os.sep) for r in roots):
        raise SoundError('sound file is outside the project')
    if not os.path.isfile(p):
        raise SoundError('sound file is missing')
    return p


def _pcm(path, rate, channels):
    p = subprocess.run([media.FFMPEG, '-v', 'error', '-i', path, '-map', '0:a:0', '-ar', str(rate), '-ac', str(channels), '-f', 'f32le', '-'],
                       capture_output=True)
    if p.returncode != 0 or not p.stdout:
        raise SoundError('sound file cannot be read')
    x = np.frombuffer(p.stdout, np.float32)
    return x[:len(x) // channels * channels].reshape(-1, channels)


_MEASURED = {}


def _key(path):
    st = os.stat(path)
    return path, st.st_size, st.st_mtime_ns


def measure(path):
    """Where the speech really starts and ends in the file, and how loud it is."""
    k = _key(path)
    if k not in _MEASURED:
        x = _pcm(path, 16000, 1)[:, 0]
        n = max(1, math.ceil(len(x) / 160))
        rms = np.sqrt((np.pad(x, (0, n * 160 - len(x))).reshape(n, 160) ** 2).mean(1))
        loud = float(np.percentile(rms, 95))
        on = np.flatnonzero(rms > max(loud * 10 ** (-32 / 20), 10 ** (-60 / 20)))
        if not len(on):
            raise SoundError('sound file is silent')
        a, b = max(0.0, on[0] * .01 - .02), min(len(x) / 16000, (on[-1] + 1) * .01 + .06)
        lufs = media.loudness(path)
        if lufs is None or lufs < -60:      # too short for the broadcast meter
            lufs = 20 * math.log10(float(np.sqrt((rms[on] ** 2).mean()))) - 0.7
        _MEASURED[k] = {'in': round(a, 3), 'out': round(b, 3), 'seconds': round(b - a, 3), 'lufs': round(lufs, 2)}
    return _MEASURED[k]


def place(proj, shot):
    """Lines of a shot with their times, relative to the shot. Lines without a set start follow each other."""
    out, t = [], LEAD
    for ln in shot.get('lines') or []:
        text = ' '.join(str(ln.get('text', '')).split())
        e = {'character': ln.get('character'), 'text': text}
        if ln.get('audio'):
            try:
                e['path'] = resolve(proj, ln['audio'])
                e.update(measure(e['path']))
            except SoundError as err:
                e.update(error=str(err), seconds=0.0)
        else:
            e.update(estimated=True, seconds=round(len(text.split()) / WORDS_PER_SECOND, 3))
        e['start'] = float(ln['start']) if ln.get('start') is not None else t
        e['end'] = round(e['start'] + e['seconds'], 3)
        t = e['end'] + GAP
        out.append(e)
    return out


def _needed(lines):
    return max(e['end'] for e in lines) + TAIL


def _is_long(e_end, secs, fps):
    return e_end - secs > 0.5 / fps


def check(proj):
    """Before generating: which shots are too short for their dialogue, and what is wrong with any sound file."""
    from . import performance       # performance builds on this module
    fps, issues, counted, estimated = proj.spec['fps'], [], 0, 0
    for seg in proj.segments:
        t, prev = 0.0, None                         # prev: (film-time end of the last line, its shot)
        for sh in seg['shots']:
            lines = place(proj, sh)
            for e in lines:
                counted += 1
                estimated += bool(e.get('estimated'))
                if e.get('error'):
                    issues.append({'shot': sh['id'], 'problem': 'file', 'detail': e['error'], 'line': e['text'][:80]})
            issues += [{'shot': sh['id'], 'problem': 'file', 'detail': e['error']} for e in effects(proj, sh) if e.get('error')]
            issues += [{'shot': sh['id'], 'problem': 'acting', 'detail': d} for d in performance.acting_problems(sh)]
            good = [e for e in lines if not e.get('error')]
            if good:
                need = _needed(good)
                if _is_long(need - TAIL, sh['seconds'], fps):
                    issues.append({'shot': sh['id'], 'problem': 'too_short', 'has_seconds': sh['seconds'], 'needs_seconds': round(need, 3),
                                   'estimated': any(e.get('estimated') for e in good)})
                if prev and t + good[0]['start'] < prev[0] - 0.01:
                    issues.append({'shot': sh['id'], 'problem': 'overlaps_previous', 'by_seconds': round(prev[0] - t - good[0]['start'], 3), 'previous_shot': prev[1]})
                prev = (t + max(e['end'] for e in good), sh['id'])
            t += sh['seconds']
        if prev and prev[0] > t + 0.02:
            issues.append({'shot': prev[1], 'problem': 'cut_off_at_segment_end', 'by_seconds': round(prev[0] - t, 3)})
    env = proj.data['bible']['environments']
    for eid in sorted({sh.get('environment') for _, sh in proj.all_shots() if sh.get('environment')}):
        a = ambience(env.get(eid))
        if a:
            try:
                resolve(proj, a['src'])
            except SoundError as err:
                issues.append({'environment': eid, 'problem': 'file', 'detail': str(err)})
    return {'status': 'PASS' if not issues else 'FLAG', 'lines': counted, 'lines_estimated': estimated, 'issues': issues}


def fit(proj):
    """Lengthen shots that are too short for their lines, taking the time from the longest shots without dialogue in the same
    segment, frame for frame, so every segment and the film keep their planned length. Shots already made are never changed."""
    fps = proj.spec['fps']
    cap = float(proj.data.get('generator', {}).get('shot_max_seconds') or 10.0)
    frames = lambda sh: int(round(sh['seconds'] * fps))
    changed, unresolved = [], []
    for seg in proj.segments:
        free = [sh for sh in seg['shots'] if not sh.get('lines') and not proj.current_take(sh)]
        floor = int(math.ceil(MIN_SHOT * fps))
        for sh in seg['shots']:
            good = [e for e in place(proj, sh) if not e.get('error')]
            if not good or not _is_long(_needed(good) - TAIL, sh['seconds'], fps):
                continue
            want = int(math.ceil(_needed(good) * fps - 1e-6))
            extra = want - frames(sh)
            why = None
            if proj.current_take(sh):
                why = 'the shot is already made'
            elif want > round(cap * fps):
                why = 'needs %.1f s, the generator makes at most %.1f s in one shot; split the dialogue over two shots' % (want / fps, cap)
            elif sum(max(0, frames(d) - floor) for d in free) < extra:
                why = 'no other shot in this segment has enough time to give'
            if why:
                unresolved.append({'shot': sh['id'], 'reason': why})
                continue
            old = sh['seconds']
            left, spare = extra, {id(d): frames(d) for d in free}
            while left:                              # one frame at a time from whichever is longest
                d = max(free, key=lambda d: spare[id(d)])
                spare[id(d)] -= 1
                left -= 1
            for d in free:
                d['seconds'] = round(spare[id(d)] / fps, 6)
            sh['seconds'] = round(want / fps, 6)
            changed.append({'shot': sh['id'], 'from_seconds': old, 'to_seconds': sh['seconds']})
    return {'changed': changed, 'unresolved': unresolved}


def cues(proj, shot):
    """Caption cues from the measured speech, for shots without hand-made cues."""
    return [{'start': e['start'], 'end': e['end'], 'text': e['text']} for e in place(proj, shot)
            if e['text'] and not e.get('error') and not e.get('estimated')]


# ---------------- the sound laid over a segment ----------------
def ambience(env):
    a = (env or {}).get('ambience')
    if not a:
        return None
    a = {'src': a} if isinstance(a, str) else a
    return {'src': a['src'], 'lufs': float(a.get('lufs', AMBIENCE_LUFS))}


def _beds(proj, seg):
    """Ambience runs that touch this segment: (start, end, spec), in film time. A run continues over cuts and segment joins."""
    env, runs, t, span = proj.data['bible']['environments'], [], 0.0, None
    for sg in proj.segments:
        s0 = t
        for sh in sg['shots']:
            a = ambience(env.get(sh.get('environment')))
            if a and runs and runs[-1][2] == a and abs(runs[-1][1] - t) < 1e-6:
                runs[-1][1] = t + sh['seconds']
            elif a:
                runs.append([t, t + sh['seconds'], a])
            t += sh['seconds']
        if sg is seg:
            span = (s0, t)
    return span, [r for r in runs if r[0] < span[1] and r[1] > span[0]]


def fingerprint(proj, seg):
    """Changes when a line, its time, or the ambience under this segment changes. None when the segment has neither."""
    lines, t = [], 0.0
    for sh in seg['shots']:
        for e in place(proj, sh):
            if e.get('path'):
                lines.append([_key(e['path'])[1:], round(t + e['start'], 4)])
        for e in effects(proj, sh):
            lines.append(['fx', _key(e['path'])[1:] if e.get('path') else e['error'], round(t + e['at'], 4), e['lufs']])
        t += sh['seconds']
    span, beds = _beds(proj, seg)
    b = []
    for a, z, spec in beds:
        try:
            b.append([round(a - span[0], 4), round(z - span[0], 4), _key(resolve(proj, spec['src']))[1:], spec['lufs']])
        except SoundError as err:
            b.append([spec['src'], str(err)])
    return hashlib.sha256(json.dumps([lines, b]).encode()).hexdigest()[:16] if lines or b else None


def _write(path, blocks, rate):
    """Stereo 16-bit sound file from blocks. FLAC for working files: silence costs nothing and the rest about half of WAV."""
    p = subprocess.Popen([media.FFMPEG, '-v', 'error', '-y', '-f', 's16le', '-ar', str(rate), '-ac', '2', '-i', '-', '-compression_level', '1', path],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    try:
        for x in blocks:
            p.stdin.write((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())
    except BrokenPipeError:
        pass
    err = p.communicate()[1]
    if p.returncode != 0:
        raise RuntimeError('could not write sound: %s' % err[-300:].decode(errors='replace'))
    return path


def shot_track(proj, takes, out):
    """The shots' own sound as one unbroken track: each shot starts on its exact sample. Joining compressed sound file by
    file instead leaves a gap after a cut, because compressed sound only comes in fixed-size blocks. takes: [(path, seconds)]"""
    rate, t, done = proj.spec['sample_rate'], 0.0, [0]

    def blocks():
        nonlocal t
        for path, secs in takes:
            t += secs
            n = int(round(t * rate)) - done[0]
            x = _pcm(path, rate, 2)[:n]
            done[0] += n
            yield x if len(x) == n else np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])
    return _write(out, blocks(), rate)


def pipe_track(files, spec, cmd):
    """Feed the sound of several files to one ffmpeg command as a single track, each part cut to its exact length. Low memory."""
    rate, t, done = spec['sample_rate'], 0.0, 0
    err = tempfile.TemporaryFile()
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=err)
    try:
        for path, secs in files:
            t += secs
            want = (int(round(t * rate)) - done) * 4
            done = int(round(t * rate))
            d = subprocess.Popen([media.FFMPEG, '-v', 'error', '-i', path, '-map', '0:a:0', '-ar', str(rate), '-ac', '2', '-f', 's16le', '-'], stdout=subprocess.PIPE)
            while want and (b := d.stdout.read(min(want, 1 << 20))):
                p.stdin.write(b)
                want -= len(b)
            d.stdout.close()
            d.wait()
            p.stdin.write(bytes(want))
        p.stdin.close()
    except BrokenPipeError:
        pass
    if p.wait() != 0:
        err.seek(0)
        raise RuntimeError('ffmpeg failed: %s' % err.read()[-1500:].decode(errors='replace'))


def effects(proj, shot):
    """One-shot sounds of a shot: shot["effects"] = [{"src": "audio/door.wav", "at": 1.2, "lufs": -20}]. Loudness is the sound's own."""
    out = []
    for e in shot.get('effects') or []:
        r = {'at': float(e.get('at') or 0.0), 'lufs': float(e.get('lufs', EFFECT_LUFS))}
        try:
            r['path'] = resolve(proj, e['src'])
            r['own'] = measure(r['path'])['lufs']
        except SoundError as err:
            r['error'] = str(err)
        out.append(r)
    return out


def effects_track(proj, seg, out):
    """Effects ring on over cuts, like dialogue. None when the segment has none."""
    rate, t, items = proj.spec['sample_rate'], 0.0, []
    for sh in seg['shots']:
        for e in effects(proj, sh):
            if e.get('error'):
                raise SoundError('%s: %s' % (sh['id'], e['error']))
            items.append((int(round((t + e['at']) * rate)), e))
        t += sh['seconds']
    if not items:
        return None
    total, step = int(round(t * rate)), rate * 10
    loaded = [(i, _pcm(e['path'], rate, 2) * 10 ** (np.clip(e['lufs'] - e['own'], -50, 24) / 20)) for i, e in items]

    def blocks():
        for i in range(0, total, step):
            y = np.zeros((min(step, total - i), 2), np.float32)
            for a, x in loaded:
                lo, hi = max(a, i), min(a + len(x), i + len(y))
                if lo < hi:
                    y[lo - i:hi - i] += x[lo - a:hi - a]
            yield y
    return _write(out, blocks(), rate)


def dialogue_track(proj, seg, out):
    """Every line at the same level, on time, with 8 ms fades so nothing clicks. None when there are no recorded lines."""
    rate, t, items = proj.spec['sample_rate'], 0.0, []
    for sh in seg['shots']:
        for e in place(proj, sh):
            if e.get('error'):
                raise SoundError('%s: %s' % (sh['id'], e['error']))
            if e.get('path'):
                items.append((t + e['start'], e))
        t += sh['seconds']
    if not items:
        return None
    track = np.zeros(int(round(t * rate)), np.float32)
    for at, e in items:
        x = _pcm(e['path'], rate, 1)[int(e['in'] * rate):int(e['out'] * rate), 0] * 10 ** (np.clip(LINE_LUFS - e['lufs'], -24, 24) / 20)
        f = min(int(.008 * rate), len(x) // 2)
        ramp = np.linspace(0, 1, f, dtype=np.float32)
        x[:f] *= ramp
        x[len(x) - f:] *= ramp[::-1]
        i = int(round(at * rate))
        x = x[:max(0, len(track) - i)]
        track[i:i + len(x)] += x
    step = rate * 10
    return _write(out, (np.repeat(track[i:i + step, None], 2, 1) for i in range(0, len(track), step)), rate)


def _loop(x, rate):
    """Blend the end into the start so the sound repeats without a click or a dip. The end is first lined up with the start
    (a hum would otherwise cancel itself out), and the blend keeps the same power whether or not the two parts match."""
    f, search = min(rate, len(x) // 4), min(int(.05 * rate), len(x) // 8)
    if f < 64:
        return x
    head = x[:f].mean(1)
    tail = x[-f - search:].mean(1)
    corr = np.fft.irfft(np.fft.rfft(tail, 2 * len(tail)) * np.conj(np.fft.rfft(head, 2 * len(tail))))[:search + 1]
    energy = np.cumsum(np.r_[0, tail.astype(np.float64) ** 2])
    norm = np.sqrt((energy[f:f + search + 1] - energy[:search + 1]) * float((head.astype(np.float64) ** 2).sum())) + 1e-12
    k = int(np.argmax(corr / norm))
    rho = float(np.clip(corr[k] / norm[k], 0, 1))
    i = len(x) - f - search + k
    r = np.linspace(0, np.pi / 2, f, dtype=np.float32)[:, None]
    y = x[:i].copy()
    y[:f] = (x[:f] * np.sin(r) + x[i:i + f] * np.cos(r)) / np.sqrt(1 + 2 * rho * np.sin(r) * np.cos(r))
    return y


def ambience_track(proj, seg, out):
    """The background sound under a segment. It loops without a click and keeps its place across cuts and segment joins."""
    rate = proj.spec['sample_rate']
    (s0, s1), runs = _beds(proj, seg)
    if not runs:
        return None
    beds = []
    for a, z, spec in runs:
        p = resolve(proj, spec['src'])
        x = _pcm(p, rate, 2).copy()
        x *= 10 ** (np.clip(spec['lufs'] - measure(p)['lufs'], -50, 24) / 20)
        beds.append((int(round(a * rate)), int(round(z * rate)), _loop(x, rate)))
    i0, i1, fade = int(round(s0 * rate)), int(round(s1 * rate)), int(EDGE_FADE * rate)

    def blocks():
        for i in range(i0, i1, rate * 10):
            n = np.arange(i, min(i1, i + rate * 10))
            y = np.zeros((len(n), 2), np.float32)
            for a, z, x in beds:
                m = (n >= a) & (n < z)
                if m.any():
                    k = n[m]
                    y[m] += x[(k - a) % len(x)] * np.clip(np.minimum(k - a, z - 1 - k) / fade, 0, 1).astype(np.float32)[:, None]
            yield y
    return _write(out, blocks(), rate)
