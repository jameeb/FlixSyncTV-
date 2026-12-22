"""Continuity across shots and segments.

1. Conditioning packet: what every shot is generated with, so identity, voice, environment, costume,
   lighting, story and motion carry from one shot (and one segment) to the next:
     - the continuity bible entries for the characters, environment, costume and lighting in the shot
       (reference images, voice references, a fixed per-character seed),
     - the previous shot's last frame as the first-frame anchor (same scene), and the next shot's first
       frame as an end anchor when a segment is regenerated between existing neighbours,
     - motion carried over (the previous shot's end motion state),
     - compressed story history (Long Video Agent style: recent segments in full, older ones shortened).
2. Checks (the VideoAgent quality-control stage, see qc.py): measured on the rendered files, never assumed.
"""
import hashlib
import os
import sys

import numpy as np

from . import media, performance

HISTORY_FULL_SEGMENTS = 2
HISTORY_MAX_CHARS = 1500
# Provisional: own voice scored 0.744, the 8 other KTRU voices 0.458-0.599 on stand-in audio (Dec 21). Re-calibrate on real CreatorOne voice output.
VOICE_MIN = 0.68

# Thresholds for the stand-in-independent measurements (0..1 RGB scale). Calibrated on the test clips;
# real CreatorOne footage needs its own calibration run (see REPORT.md).
TH = {
    'colour_shift': 0.06,      # mean absolute change of per-channel means across a same-scene cut
    'luma_shift': 0.05,        # change of mean brightness across a same-scene cut
    'hist_min': 0.70,          # colour histogram overlap across a same-scene cut
    'motion_ratio_max': 3.0,   # motion energy right after the cut vs right before (and inverse)
    'scene_drift': 0.08,       # colour drift of a shot vs the scene's first shot
    'loudness_lu': 2.0,        # segment loudness vs project target
}


def stable_seed(*parts):
    return int(hashlib.sha256('|'.join(str(p) for p in parts).encode()).hexdigest()[:8], 16)


# ---------------- compressed story history ----------------
def compressed_history(project, upto_index):
    """Story so far for segment upto_index: last HISTORY_FULL_SEGMENTS summaries in full, older ones
    cut to their first sentence, oldest dropped first so the text stays under HISTORY_MAX_CHARS."""
    prior = [s for s in project.segments if s['index'] < upto_index and s.get('summary')]
    full = prior[-HISTORY_FULL_SEGMENTS:]
    older = prior[:-HISTORY_FULL_SEGMENTS] if len(prior) > HISTORY_FULL_SEGMENTS else []
    short = ['%s: %s' % (s['id'], s['summary'].split('. ')[0].rstrip('.') + '.') for s in older]
    recent = ['%s: %s' % (s['id'], s['summary']) for s in full]
    logline = project.data['bible'].get('story', {}).get('logline', '')
    parts = ([logline] if logline else []) + short + recent
    while sum(len(p) + 1 for p in parts) > HISTORY_MAX_CHARS and len(parts) > 1 + len(recent):
        parts.pop(1 if logline else 0)
    return '\n'.join(parts)


# ---------------- conditioning packet ----------------
def packet(project, seg, shot, anchor_png=None, end_anchor_png=None, carry=None, fault=None):
    b = project.data['bible']
    chars = {}
    for cid in shot.get('characters', []):
        c = dict(b['characters'].get(cid, {'name': cid}))
        c['id'] = cid
        c['seed'] = c.get('seed', stable_seed(project.data['title'], cid))
        costume_id = shot.get('costume', {}).get(cid) or c.get('costume_default')
        if costume_id:
            c['costume'] = dict(b['costumes'].get(costume_id, {'name': costume_id}), id=costume_id)
        for k in ('identity_refs', 'voice_ref'):
            if isinstance(c.get(k), list):
                c[k] = [project.abspath(p) for p in c[k]]
            elif c.get(k):
                c[k] = project.abspath(c[k])
        chars[cid] = c
    env_id, light_id = shot.get('environment'), shot.get('lighting')
    sp = project.spec
    p = {
        'schema': 'creatorone.shot_packet/1',
        'project': project.data['title'], 'format': project.data['format'],
        'segment': seg['id'], 'shot': shot['id'], 'scene_id': shot.get('scene_id'),
        'seconds': shot['seconds'], 'frames': int(round(shot['seconds'] * sp['fps'])),
        'width': sp['width'], 'height': sp['height'], 'fps': sp['fps'], 'sample_rate': sp['sample_rate'],
        'prompt': shot.get('prompt', ''),
        'characters': chars, 'speaking': shot.get('speaking', []),
        'environment': dict(b['environments'].get(env_id, {}), id=env_id) if env_id else None,
        'lighting': dict(b['lighting'].get(light_id, {}), id=light_id) if light_id else None,
        'story_so_far': compressed_history(project, seg['index']),
        'segment_summary': seg.get('summary', ''),
        'first_frame_anchor': anchor_png, 'end_frame_anchor': end_anchor_png,
        'carry': carry or {},
        'performance': performance.shot_performance(project, shot),
        'acting_prompt': performance.in_words(project, shot),
        'framing': shot.get('framing', 'medium'),
        'seed': stable_seed(project.data['title'], shot['id'], shot.get('version', 0) + 1),
    }
    if p['environment'] and p['environment'].get('plate'):
        plate = os.path.realpath(project.abspath(p['environment']['plate']))
        if not plate.startswith(os.path.realpath(project.root) + os.sep):
            raise ValueError('the background picture must be inside the project')
        p['environment']['plate'] = plate
    if fault:
        p['fault'] = fault  # test only: lets the stand-in generator make a deliberate continuity break
    return p


# ---------------- measurements ----------------
def _hist(img, bins=8):
    q = np.clip((img * bins).astype(int), 0, bins - 1)
    idx = q[..., 0] * bins * bins + q[..., 1] * bins + q[..., 2]
    h = np.bincount(idx.ravel(), minlength=bins ** 3).astype(np.float64)
    return h / h.sum()


def look(img):
    luma = float((img @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean())
    return {'mean_rgb': [round(float(x), 4) for x in img.reshape(-1, 3).mean(0)], 'luma': round(luma, 4)}


def motion_energy(frames):
    if len(frames) < 2:
        return 0.0
    return float(np.abs(np.diff(frames, axis=0)).mean())


def boundary(a_path, b_path, same_scene):
    """Measure a cut between the end of file a and the start of file b."""
    fa = media.frame_at(a_path, 0.05, from_end=True)
    fb = media.frame_at(b_path, 0.0)
    la, lb = look(fa), look(fb)
    colour = float(np.abs(np.array(la['mean_rgb']) - np.array(lb['mean_rgb'])).mean())
    luma = abs(la['luma'] - lb['luma'])
    hist = float(np.minimum(_hist(fa), _hist(fb)).sum())
    ma = motion_energy(media.frames_window(a_path, 0, 1.0, from_end=True))
    mb = motion_energy(media.frames_window(b_path, 0, 1.0))
    ratio = (max(ma, mb) + 1e-4) / (min(ma, mb) + 1e-4)
    m = {'colour_shift': round(colour, 4), 'luma_shift': round(luma, 4), 'hist_overlap': round(hist, 4),
         'motion_before': round(ma, 5), 'motion_after': round(mb, 5), 'motion_ratio': round(ratio, 3),
         'same_scene': same_scene}
    problems = []
    if same_scene:
        if colour > TH['colour_shift']:
            problems.append('colour shift %.3f > %.3f' % (colour, TH['colour_shift']))
        if luma > TH['luma_shift']:
            problems.append('lighting shift %.3f > %.3f' % (luma, TH['luma_shift']))
        if hist < TH['hist_min']:
            problems.append('look changed (overlap %.2f < %.2f)' % (hist, TH['hist_min']))
        if ratio > TH['motion_ratio_max'] and max(ma, mb) > 0.004:
            problems.append('motion jump x%.1f' % ratio)
    m['status'] = 'PASS' if not problems else 'FLAG'
    m['problems'] = problems
    return m


def technical(path, spec, seconds=None, tol_frames=1):
    info = media.probe(path)
    problems = []
    v, a = info.get('video'), info.get('audio')
    if not v:
        problems.append('no video stream')
    else:
        if (v['width'], v['height']) != (spec['width'], spec['height']):
            problems.append('size %dx%d, project is %dx%d' % (v['width'], v['height'], spec['width'], spec['height']))
        if abs(v['fps'] - spec['fps']) > 0.01:
            problems.append('fps %s, project is %s' % (v['fps'], spec['fps']))
    if not a:
        problems.append('no audio stream')
    if seconds is not None and abs(info['duration'] - seconds) > tol_frames / spec['fps'] + 0.05:
        problems.append('length %.3fs, planned %.3fs' % (info['duration'], seconds))
    return {'status': 'PASS' if not problems else 'FAIL', 'problems': problems, 'probe': info}


# ---------------- identity and voice (CreatorOne identity_protection, read-only) ----------------
def _identity_modules():
    d = os.environ.get('CREATORONE_IDENTITY_DIR')
    if not d or not os.path.isdir(d):
        return None
    if d not in sys.path:
        sys.path.insert(0, d)
    try:
        import consistency  # noqa
        import audio_identity  # noqa
        return consistency, audio_identity
    except Exception:
        return None


def identity_check(video_path, profile_path, samples=6):
    """Character identity across a segment, scored by identity_protection's consistency stage against the
    character's approved profile. UNVERIFIED when the module or profile is not available."""
    mods = _identity_modules()
    if not mods or not profile_path or not os.path.isfile(profile_path):
        return {'status': 'UNVERIFIED', 'reason': 'identity_protection or profile not available'}
    import json
    consistency, _ = mods
    prof = json.load(open(profile_path))
    dur = media.probe(video_path)['duration']
    frames = []
    for i in range(samples):
        t = dur * (i + 0.5) / samples
        frames.append((media.frame_at(video_path, t, 640, 360) * 255).astype(np.uint8))
    res = consistency.sequence_eval(frames, prof)
    return {'status': res['verdict'], 'identity_min': round(res['identity_min'], 4),
            'identity_mean': round(res['identity_mean'], 4), 'threshold': prof.get('thresholds', {}).get('identity_min'),
            'drift_slope': round(res['identity_slope_per_frame'], 5), 'flagged_frames': res['flagged_frames']}


def voice_check(audio_source, voice_ref, threshold=None):
    """Voice continuity: speaker similarity of the shot/segment audio against the character's voice reference."""
    mods = _identity_modules()
    if not mods or not voice_ref or not os.path.isfile(voice_ref):
        return {'status': 'UNVERIFIED', 'reason': 'identity_protection or voice reference not available'}
    _, AI = mods
    y = AI.decode(audio_source)[:AI.SR * 30]
    r = AI.decode(voice_ref)[:AI.SR * 30]
    s = AI.similarity(AI.features(y), AI.features(r))[0]
    th = VOICE_MIN if threshold is None else threshold
    return {'status': 'PASS' if s >= th else 'FLAG', 'similarity': round(float(s), 4), 'threshold': th}
