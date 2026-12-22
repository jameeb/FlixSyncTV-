"""Long-form project manifest: one episode or film made of segments, each made of shots.

Layout on disk (everything relative to the project folder, so a project can be moved between machines):
  project.json                 the manifest (this module)
  shots/<SEG>/<SHOT>.v<N>.mp4  every generated take, old versions kept
  segments/<SEG>.v<N>.mp4      joined segment, normalised to the project spec (re-made only when it changes)
  anchors/                     boundary frames handed to the next shot as its first-frame anchor
  exports/                     finished episode / film files and their verification reports
"""
import copy
import json
import os
import tempfile
import time

from . import presets

SCHEMA = 'creatorone.longform/1'

DEFAULT_SPEC = {'width': 1920, 'height': 1080, 'fps': 24, 'sample_rate': 48000, 'channels': 2,
                'video_codec': 'libx264', 'crf': 20, 'x264_preset': 'veryfast', 'audio_bitrate': '192k',
                'loudness_lufs': -16.0, 'true_peak': -1.5}


def _now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


class Project:
    def __init__(self, root, data):
        self.root = os.path.abspath(root)
        self.data = data

    # ---------- persistence ----------
    @property
    def path(self):
        return os.path.join(self.root, 'project.json')

    @classmethod
    def load(cls, root):
        with open(os.path.join(root, 'project.json')) as f:
            data = json.load(f)
        if data.get('schema') != SCHEMA:
            raise ValueError('Not a CreatorOne long-form project: %s' % root)
        return cls(root, data)

    def save(self):
        self.data['updated'] = _now()
        fd, tmp = tempfile.mkstemp(dir=self.root, prefix='.project.', suffix='.json')
        with os.fdopen(fd, 'w') as f:
            json.dump(self.data, f, indent=1)
        os.replace(tmp, self.path)

    def abspath(self, rel):
        return rel if os.path.isabs(rel) else os.path.join(self.root, rel)

    def rel(self, path):
        return os.path.relpath(path, self.root)

    # ---------- accessors ----------
    @property
    def spec(self):
        return self.data['spec']

    @property
    def segments(self):
        return self.data['segments']

    def segment(self, seg_id):
        for s in self.segments:
            if s['id'] == seg_id or str(s['index']) == str(seg_id):
                return s
        raise KeyError('No segment %r' % seg_id)

    def shot(self, shot_id):
        for s in self.segments:
            for sh in s['shots']:
                if sh['id'] == shot_id:
                    return s, sh
        raise KeyError('No shot %r' % shot_id)

    def all_shots(self):
        for s in self.segments:
            for sh in s['shots']:
                yield s, sh

    def previous_shot(self, shot_id):
        prev = None
        for s, sh in self.all_shots():
            if sh['id'] == shot_id:
                return prev
            prev = (s, sh)
        return None

    def next_shot(self, shot_id):
        found = False
        for s, sh in self.all_shots():
            if found:
                return s, sh
            found = sh['id'] == shot_id
        return None

    def planned_seconds(self):
        return round(sum(sh['seconds'] for _, sh in self.all_shots()), 6)

    def current_take(self, shot):
        for t in shot.get('takes', []):
            if t['version'] == shot.get('version'):
                return t
        return None

    def summary(self):
        segs = []
        for s in self.segments:
            done = sum(1 for sh in s['shots'] if self.current_take(sh))
            segs.append({'id': s['id'], 'title': s.get('title'), 'seconds': s['target_seconds'],
                         'shots': len(s['shots']), 'shots_generated': done, 'version': s.get('version', 0),
                         'status': s.get('status')})
        return {'title': self.data['title'], 'format': self.data['format'],
                'format_label': presets.FORMATS[self.data['format']]['label'],
                'target_seconds': self.data['target_seconds'], 'planned_seconds': self.planned_seconds(),
                'segments': segs, 'exports': self.data.get('exports', [])[-3:]}


def create(root, title, fmt, minutes=None, segments=None, bible=None, beats=None, spec=None,
           shot_max_seconds=10.0, generator_name=None):
    """Plan a new episode or film to the runtime standards and write its manifest.

    bible: continuity bible {characters, environments, costumes, lighting, story} (see continuity.py)
    beats: optional per-segment story plan: [{title, summary, scenes: [{scene_id, environment, lighting,
           characters, costume, story, prompts: [..per shot..],
           cues: [..per shot: [{start, end, text}]..], lines: [..per shot, see sound.py..], effects: [..per shot..],
           acting: [..per shot, see performance.py..]}]}]; shots are spread over the scenes.
    """
    sp = dict(DEFAULT_SPEC)
    sp.update(spec or {})
    key, target, plan = presets.plan_lengths(fmt, minutes, segments, shot_max_seconds, sp['fps'])
    os.makedirs(root, exist_ok=True)
    if os.path.exists(os.path.join(root, 'project.json')):
        raise FileExistsError('A project already exists in %s' % root)
    bible = copy.deepcopy(bible or {})
    for k in ('characters', 'environments', 'costumes', 'lighting'):
        bible.setdefault(k, {})
    bible.setdefault('story', {})
    segs = []
    for i, p in enumerate(plan, 1):
        beat = (beats or [])[i - 1] if beats and i - 1 < len(beats) else {}
        scenes = beat.get('scenes') or [{'scene_id': 'SC%02d-1' % i}]
        sid = 'S%02d' % i
        shots = []
        n = len(p['shots'])
        for j, secs in enumerate(p['shots'], 1):
            sc = scenes[min(len(scenes) - 1, (j - 1) * len(scenes) // n)]
            prompts = sc.get('prompts') or []
            k = sum(1 for x in shots if x['scene_id'] == sc['scene_id'])
            shots.append({
                'id': '%s-SH%03d' % (sid, j), 'seconds': secs, 'scene_id': sc['scene_id'],
                'prompt': prompts[k] if k < len(prompts) else (sc.get('prompt') or sc.get('story') or ''),
                'characters': list(sc.get('characters', [])), 'speaking': list(sc.get('speaking', sc.get('characters', [])[:1])),
                'environment': sc.get('environment'), 'lighting': sc.get('lighting'),
                'costume': dict(sc.get('costume', {})), 'cues': list((sc.get('cues') or [])[k]) if k < len(sc.get('cues') or []) else [],
                'lines': list((sc.get('lines') or [])[k]) if k < len(sc.get('lines') or []) else [],
                'effects': list((sc.get('effects') or [])[k]) if k < len(sc.get('effects') or []) else [],
                'acting': dict((sc.get('acting') or [])[k]) if k < len(sc.get('acting') or []) else {},
                'version': 0, 'takes': []})
        segs.append({'id': sid, 'index': i, 'title': beat.get('title', 'Segment %d' % i),
                     'summary': beat.get('summary', ''), 'target_seconds': p['seconds'],
                     'shots': shots, 'version': 0, 'renders': [], 'status': 'planned'})
    data = {'schema': SCHEMA, 'title': title, 'format': key, 'target_seconds': target,
            'created': _now(), 'spec': sp, 'bible': bible,
            'generator': {'name': generator_name, 'shot_max_seconds': shot_max_seconds},
            'segments': segs, 'exports': [], 'log': []}
    proj = Project(root, data)
    for d in ('shots', 'segments', 'anchors', 'exports'):
        os.makedirs(os.path.join(root, d), exist_ok=True)
    proj.save()
    return proj
