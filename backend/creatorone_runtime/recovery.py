"""Retry rules, input fingerprints and saved job records for long generations.

Ideas adapted from Agnes Video Generator (MIT, github.com/lcy362/agnes-video-generator @ 486ab9f): one table that decides
which errors are worth retrying, "what changed -> what must be redone", and job state kept on disk so a restart is
resumable. Written for CreatorOne's own generator and project format. No Agnes code, API, key or service is used.
"""
import errno
import glob
import hashlib
import json
import os
import subprocess
import tempfile
import time
import urllib.error

from . import continuity

RETRIES = int(os.environ.get('CREATORONE_SHOT_RETRIES', '2'))            # extra attempts per shot
RETRY_WAIT = float(os.environ.get('CREATORONE_SHOT_RETRY_WAIT', '5'))    # seconds, grows with each attempt
MAX_FAILED_IN_A_ROW = 3                                                  # then the generator itself is assumed down


class UnusableOutput(RuntimeError):
    """The generator finished but its file cannot be used (unreadable, no picture, or far too short)."""


class GenerationIncomplete(RuntimeError):
    """Some shots are still missing. Everything that finished is saved; generate again to continue."""

    def __init__(self, message, result):
        super().__init__(message)
        self.result = result


class Cancelled(RuntimeError):
    pass


def retry_limit(e, limit=None):
    """How many extra attempts this error deserves. Unknown errors are retried; setup errors never are."""
    limit = RETRIES if limit is None else limit
    if isinstance(e, urllib.error.HTTPError):
        return limit if e.code in (408, 425, 429) or e.code >= 500 else 0
    if isinstance(e, subprocess.TimeoutExpired):
        return min(1, limit)                       # it already ran for hours
    if isinstance(e, subprocess.CalledProcessError):
        return 0 if e.returncode in (2, 126, 127) else limit     # bad arguments / not runnable / not found
    if isinstance(e, (FileNotFoundError, PermissionError, KeyError, IndexError, TypeError, NotImplementedError)):
        return 0
    if isinstance(e, OSError) and e.errno in (errno.ENOSPC, errno.EDQUOT, errno.EROFS):
        return 0
    return limit


# ---------- input fingerprints ----------
_FILE_HASH = {}


def _file_key(path):
    try:
        st = os.stat(path)
    except OSError:
        return 'missing'
    k = (path, st.st_size, st.st_mtime_ns)
    if k not in _FILE_HASH:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                h.update(b)
        _FILE_HASH[k] = h.hexdigest()
    return _FILE_HASH[k]


def _digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _refs(c):
    for k in ('identity_refs', 'voice_ref'):
        v = c.get(k)
        for i, p in enumerate(v if isinstance(v, list) else [v] if v else []):
            yield k, i, p


def shot_inputs(proj, seg, shot):
    """Fingerprint of everything the creator controls for a shot, by field, so a change can be named.
    Story history and neighbour frames are left out: they shift with every edit and would mark the whole film."""
    pk = continuity.packet(proj, seg, shot)
    if pk['environment']:
        pk['environment'].pop('ambience', None)     # background sound is laid on at the join; the picture does not depend on it
    chars, costumes, refs = {}, {}, {}
    for cid, c in pk['characters'].items():
        c = dict(c)
        costumes[cid] = c.pop('costume', None)
        refs[cid] = [(k, _file_key(p)) for k, _, p in _refs(c)]
        for k in ('identity_refs', 'voice_ref'):
            c.pop(k, None)
        chars[cid] = c
    return {'prompt': _digest(pk['prompt']), 'characters': _digest([chars, pk['speaking']]), 'costumes': _digest(costumes),
            'acting': _digest(shot.get('acting') or None), 'references': _digest(refs), 'environment': _digest(pk['environment']), 'lighting': _digest(pk['lighting']),
            'engine': _digest([shot.get('engine'), shot.get('framing')]),
            'format': _digest([pk[k] for k in ('seconds', 'width', 'height', 'fps')])}


def changed_shots(proj):
    """Shots whose current take was made from inputs that have changed since, and which inputs changed.
    Takes made before fingerprints existed are listed as unknown, never as changed."""
    changed, unknown = [], 0
    for seg, sh in proj.all_shots():
        t = proj.current_take(sh)
        if not t:
            continue
        if 'inputs' not in t:
            unknown += 1
            continue
        now = shot_inputs(proj, seg, sh)
        diff = [k for k in now if now[k] != t['inputs'].get(k, now[k])]
        if diff:
            changed.append({'shot': sh['id'], 'segment': seg['id'], 'changed': diff})
    return {'changed': changed, 'segments_to_render': sorted({c['segment'] for c in changed}),
            'takes_without_fingerprint': unknown}


def missing_references(proj, shots=None):
    """Character reference files that are named in the bible, used by these shots, and not on disk."""
    used = {c for _, sh in (shots if shots is not None else proj.all_shots()) for c in sh.get('characters', [])}
    out = []
    for cid in sorted(used):
        c = proj.data['bible']['characters'].get(cid, {})
        out += [{'character': cid, 'field': k, 'index': i} for k, i, p in _refs(c) if not os.path.isfile(proj.abspath(p))]
    return out


# ---------- job records ----------
def write_job(root, job):
    d = os.path.join(root, 'jobs')
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix='.job.')
    with os.fdopen(fd, 'w') as f:
        json.dump(dict(job, updated=time.time()), f, default=str)
    os.replace(tmp, os.path.join(d, job['job_id'] + '.json'))


def read_job(path, live=False):
    """A record still marked running whose process is gone is reported as interrupted, not as running forever."""
    with open(path) as f:
        j = json.load(f)
    if j.get('state') == 'running' and not live:
        j.update(state='interrupted', resumable=j.get('kind') in ('generate', 'qc', 'export'),
                 error='The server restarted during this job. Finished shots are saved; start it again to continue.')
    return j


def list_jobs(root, live_ids=()):
    out = []
    for p in glob.glob(os.path.join(root, 'jobs', '*.json')):
        try:
            out.append(read_job(p, os.path.basename(p)[:-5] in live_ids))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda j: j.get('started', 0), reverse=True)
