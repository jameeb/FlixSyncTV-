"""Mouth shapes and acting notes for characters, timed to their recorded lines. For Blender, 2D and 3D characters.

It does NOT touch a finished picture and is no lip-sync for photoreal faces. It writes data an animated character can follow:
  mouth     which shape the mouth has, and when, in the common A-H + X alphabet
              A closed (p b m)   B teeth nearly shut (s t k ee)   C open   D wide open (ah)   E rounded (oh)   F pursed (oo w)   X at rest
  acting    shot["acting"] = {"A": {"emotion": "worried", "intensity": 0.7, "gaze": "left", "gesture": "point"}}, checked against the
            lists below and held from just before the character's first word to just after the last
Two ways to get mouth shapes:
  rhubarb   the free Rhubarb Lip Sync program (MIT), used when CREATORONE_RHUBARB points to it. Not bundled, not required.
  built-in  measured from the sound itself (loudness and the first two resonances of the voice). Works in any language, needs
            nothing installed, and is an approximation: see tests/test_longform_performance.py for how close it gets.
"""
import json
import os
import subprocess
import tempfile

import numpy as np

from . import sound, speech

SHAPES = 'ABCDEFGHX'
EMOTIONS = ('neutral', 'calm', 'happy', 'worried', 'scared', 'shock', 'angry', 'sad', 'sly')
GAZES = ('camera', 'left', 'right', 'up', 'down', 'partner')
GESTURES = ('none', 'explain', 'point', 'reach', 'recoil', 'clutch')
RATE, HOP, WIN = 16000, 160, 400
SETTLE = 0.3                 # an expression arrives this long before the first word and leaves this long after the last


def _formants(frames, rate):
    """First two voice resonances of each frame (linear prediction, autocorrelation method)."""
    order = 10
    w = frames * np.hamming(frames.shape[1])
    n = w.shape[1]
    spec = np.fft.rfft(w, 2 * n)
    ac = np.fft.irfft(np.abs(spec) ** 2)[:, :order + 1]
    out = np.zeros((len(w), 2))
    idx = np.abs(np.arange(order)[:, None] - np.arange(order))
    for i, r in enumerate(ac):
        if r[0] <= 1e-9:
            continue
        m = r[idx] + np.eye(order) * r[0] * 1e-4
        roots = np.roots(np.r_[1, -np.linalg.solve(m, r[1:])])
        roots = roots[np.imag(roots) > 0]
        f = np.angle(roots) * rate / (2 * np.pi)
        bw = -np.log(np.abs(roots) + 1e-9) * rate / np.pi
        f = np.sort(f[(f > 180) & (f < 3400) & (bw < 700)])
        out[i, :len(f[:2])] = f[:2]
    return out


def _median(x, k):
    p = np.pad(x, (k // 2, k // 2), mode='edge')
    return np.median(np.lib.stride_tricks.sliding_window_view(p, k), axis=1)


def _features(path):
    x = sound._pcm(path, RATE, 1)[:, 0].astype(np.float64)
    n = max(1, len(x) // HOP)
    pad = np.pad(x, (WIN // 2, WIN))
    fr = np.lib.stride_tricks.sliding_window_view(pad, WIN)[::HOP][:n]
    rms = np.sqrt((fr ** 2).mean(1)) + 1e-9
    db = 20 * np.log10(rms / np.percentile(rms, 95))
    mag = np.abs(np.fft.rfft(fr * np.hanning(WIN))) ** 2 + 1e-12
    hz = np.fft.rfftfreq(WIN, 1 / RATE)
    high = mag[:, hz > 3500].sum(1) / mag.sum(1)
    body = mag[:, (hz > 500) & (hz < 3500)].sum(1) / mag.sum(1)
    pre = np.append(x[:1], x[1:] - 0.95 * x[:-1])[::2]                    # 8 kHz is enough for two resonances
    f8 = np.lib.stride_tricks.sliding_window_view(np.pad(pre, (100, 200)), 200)[::HOP // 2][:n]
    form = _formants(f8, RATE // 2)
    f1, f2 = _median(form[:, 0], 5), _median(form[:, 1], 5)
    return {'db': db, 'high': high, 'body': body, 'f1': f1, 'f2': f2}


def built_in(path):
    f = _features(path)
    db, high, body, f1, f2 = (f[k] for k in ('db', 'high', 'body', 'f1', 'f2'))
    n = len(db)
    s = np.full(n, 'C')
    s[(f1 < 420) & (f2 >= 1250)] = 'B'
    s[(f1 < 420) & (f2 < 1250)] = 'F'
    s[(f1 >= 420) & (f1 < 620) & (f2 < 1150)] = 'E'
    s[f1 >= 620] = 'D'
    s[high > 0.45] = 'B'                                                   # hissing sounds: teeth together
    s[(body < 0.06) & (high < 0.2) & (db < -6)] = 'A'                      # humming with the lips shut
    s[db < -24] = 'A'
    quiet = db < -34
    i = 0
    while i < n:                                                          # a pause is rest; a very short gap is lips closing
        j = i
        while j < n and quiet[j] == quiet[i]:
            j += 1
        if quiet[i]:
            s[i:j] = 'X' if (j - i) * HOP / RATE >= 0.15 or i == 0 or j == n else 'A'
        i = j
    cues = []
    for k, v in enumerate(s):
        if cues and cues[-1][2] == v:
            cues[-1][1] = k + 1
        else:
            cues.append([k, k + 1, v])
    # a mouth cannot change 100 times a second: drop shapes shorter than 40 ms, but keep closures
    out = []
    for a, b, v in cues:
        if out and (b - a) < 4 and not (v == 'A' and b - a >= 2):
            out[-1][1] = b
        elif out and out[-1][2] == v:
            out[-1][1] = b
        else:
            out.append([a, b, v])
    return [{'start': round(a * HOP / RATE, 3), 'end': round(b * HOP / RATE, 3), 'value': str(v)} for a, b, v in out]


def scripted(path, text):
    """Mouth shapes from the recording and its words together. None when they do not fit each other."""
    return speech.shapes(text, _features(path), HOP / RATE) if text else None


def rhubarb(path, text='', program=None):
    program = program or os.environ.get('CREATORONE_RHUBARB')
    if not program or not os.path.isfile(program):
        return None
    with tempfile.TemporaryDirectory() as td:
        wav, dlg = os.path.join(td, 'l.wav'), os.path.join(td, 'l.txt')
        x = sound._pcm(path, RATE, 1)
        sound._write(wav, [np.repeat(x, 2, 1)], RATE)
        with open(dlg, 'w', encoding='utf-8') as f:
            f.write(text)
        p = subprocess.run([program, '-f', 'json', '--extendedShapes', 'GHX'] + (['-d', dlg] if text else []) + [wav], capture_output=True, text=True, timeout=900)
        if p.returncode != 0:
            return None
        return [{'start': float(c['start']), 'end': float(c['end']), 'value': c['value']} for c in json.loads(p.stdout)['mouthCues'] if c['value'] in SHAPES]


_CACHE = {}


def mouth(path, text=''):
    """Best available mouth shapes for one recorded line: guided by its words, else Rhubarb if installed, else by ear."""
    k = (sound._key(path), text, os.environ.get('CREATORONE_RHUBARB'))
    if k not in _CACHE:
        for name, get in (('script', scripted), ('rhubarb', rhubarb)):
            r = get(path, text)
            if r:
                _CACHE[k] = (name, r)
                break
        else:
            _CACHE[k] = ('built-in', built_in(path))
    return _CACHE[k]


def acting_problems(shot):
    out = []
    for cid, a in (shot.get('acting') or {}).items():
        if cid not in shot.get('characters', []):
            out.append('%s is not in this shot' % cid)
        for key, allowed in (('emotion', EMOTIONS), ('gaze', GAZES), ('gesture', GESTURES)):
            if a.get(key) is not None and a[key] not in allowed:
                out.append('%s: unknown %s %r' % (cid, key, a[key]))
        if not 0 <= float(a.get('intensity', 0.5)) <= 1:
            out.append('%s: intensity must be 0 to 1' % cid)
    return out


_WORDS = {'left': 'looking left', 'right': 'looking right', 'up': 'looking up', 'down': 'looking down', 'camera': 'looking at the camera', 'partner': 'looking at the other person',
          'explain': 'explaining with open hands', 'point': 'pointing', 'reach': 'reaching out', 'recoil': 'recoiling, hands up', 'clutch': 'hands clutched to the chest'}


def in_words(proj, shot):
    """The acting as a short description, for engines that only read text ({acting} in CREATORONE_GENERATOR_CMD, "acting_prompt" in the packet)."""
    out = []
    for cid, a in (shot.get('acting') or {}).items():
        k = float(a.get('intensity', .5))
        feel = a.get('emotion') if a.get('emotion') not in (None, 'neutral') else None
        bits = ([('slightly ' if k < .35 else 'very ' if k > .75 else '') + {'shock': 'shocked'}.get(feel, feel)] if feel else []) + [_WORDS[a[x]] for x in ('gaze', 'gesture') if a.get(x) in _WORDS]
        if bits:
            out.append('%s: %s' % (proj.data['bible']['characters'].get(cid, {}).get('name', cid), ', '.join(bits)))
    return '; '.join(out)


def shot_performance(proj, shot):
    """Per character in the shot: mouth shapes and acting, in seconds from the start of the shot. None when there is nothing."""
    out = {}
    who = lambda c: out.setdefault(c, {'mouth': [], 'speaking': []})
    for e in sound.place(proj, shot):
        if not e.get('path') or not e.get('character'):
            continue
        c = who(e['character'])
        method, cues = mouth(e['path'], e['text'])
        c['mouth_method'] = method
        c['speaking'].append([round(e['start'], 3), round(e['end'], 3)])
        for q in cues:                      # the same trim the sound got, so lips and voice share one clock
            a, b = max(q['start'], e['in']) - e['in'] + e['start'], min(q['end'], e['out']) - e['in'] + e['start']
            if b > a:
                c['mouth'].append({'start': round(a, 3), 'end': round(b, 3), 'value': q['value']})
    for cid, a in (shot.get('acting') or {}).items():
        c = who(cid)
        talk = c['speaking']
        c['acting'] = dict({'emotion': 'neutral', 'intensity': 0.5}, **a)
        c['acting'].update(start=round(max(0.0, talk[0][0] - SETTLE), 3) if talk else 0.0,
                           end=round(min(shot['seconds'], talk[-1][1] + SETTLE), 3) if talk else shot['seconds'])
    for c in out.values():
        c['mouth'].sort(key=lambda q: q['start'])
    return out or None


def write(proj, base):
    """base.performance.json: every character's mouth and acting in film time. None when no shot has any."""
    chars, t = {}, 0.0
    for _, sh in proj.all_shots():
        for cid, p in (shot_performance(proj, sh) or {}).items():
            c = chars.setdefault(cid, {'mouth': [], 'acting': [], 'methods': []})
            c['mouth'] += [dict(q, start=round(q['start'] + t, 3), end=round(q['end'] + t, 3)) for q in p['mouth']]
            if p.get('mouth_method') and p['mouth_method'] not in c['methods']:
                c['methods'].append(p['mouth_method'])
            if p.get('acting'):
                c['acting'].append(dict(p['acting'], shot=sh['id'], start=round(p['acting']['start'] + t, 3), end=round(p['acting']['end'] + t, 3)))
        t += sh['seconds']
    if not chars:
        return None
    with open(base + '.performance.json', 'w', encoding='utf-8') as f:
        json.dump({'schema': 'creatorone.performance/1', 'fps': proj.spec['fps'], 'seconds': round(t, 3), 'rest_shape': 'X', 'characters': chars}, f, indent=1)
    return {'file': proj.rel(base + '.performance.json'), 'characters': sorted(chars), 'mouth_cues': sum(len(c['mouth']) for c in chars.values())}


def blender_script(performance_file):
    """A script to run inside Blender: keys each character's mouth and acting from a .performance.json.
    A character is an object named like the character. Mouth shapes are shape keys Mouth_A ... Mouth_X, expressions are shape keys
    Emotion_worried and so on; keys that a model does not have are skipped and listed. Gaze drives shape keys
    Look_left, Look_right, Look_up, Look_down, Look_partner; a gesture plays the action Gesture_point (and so on) on the character's armature."""
    data = json.load(open(performance_file, encoding='utf-8'))
    return '''# CreatorOne performance -> Blender. Generated file.
import bpy
DATA = __DATA__
FADE = 1.5  # frames between two mouth shapes
scene, missing = bpy.context.scene, set()
fps = scene.render.fps / scene.render.fps_base
for name, perf in DATA["characters"].items():
    obj = bpy.data.objects.get(name)
    keys = obj.data.shape_keys.key_blocks if obj and getattr(obj.data, "shape_keys", None) else {}
    if not obj:
        missing.add(name)
    def key(k, frame, value):
        if k in keys:
            keys[k].value = value
            keys[k].keyframe_insert("value", frame=frame)
        elif obj:
            missing.add(name + "/" + k)
    for c in perf["mouth"]:
        a, b, k = c["start"] * fps + 1, c["end"] * fps + 1, "Mouth_" + c["value"]
        key(k, a - FADE / 2, 0.0)
        key(k, a + FADE / 2, 1.0)
        key(k, max(a + FADE / 2, b - FADE / 2), 1.0)
        key(k, b + FADE / 2, 0.0)
    for c in perf["acting"]:
        a, b = c["start"] * fps + 1, c["end"] * fps + 1
        if c["emotion"] != "neutral":
            k = "Emotion_" + c["emotion"]
            for f, v in ((a, 0.0), (a + 0.25 * fps, c["intensity"]), (max(a + 0.25 * fps, b - 0.25 * fps), c["intensity"]), (b, 0.0)):
                key(k, f, v)
        if c.get("gaze") and c["gaze"] != "camera":
            k = "Look_" + c["gaze"]
            for f, v in ((a, 0.0), (a + 0.2 * fps, 1.0), (max(a + 0.2 * fps, b - 0.2 * fps), 1.0), (b, 0.0)):
                key(k, f, v)
        if obj and c.get("gesture") and c["gesture"] != "none":
            action = bpy.data.actions.get("Gesture_" + c["gesture"])       # an arm movement saved in the model file, laid over what it already does
            rig = obj if obj.type == "ARMATURE" else obj.find_armature()
            if action and rig:
                rig.animation_data_create()
                track = rig.animation_data.nla_tracks.new()
                track.name = "CreatorOne gesture"
                strip = track.strips.new(action.name, round(a), action)
                strip.blend_in = strip.blend_out = 0.25 * fps
            else:
                missing.add(name + "/Gesture_" + c["gesture"])
print("CreatorOne: not found in this file:", sorted(missing) or "nothing missing")
'''.replace('__DATA__', repr(data))
