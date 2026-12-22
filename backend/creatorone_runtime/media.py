"""ffmpeg / ffprobe helpers (CPU only). No GPU, no network."""
import hashlib
import json
import os
import re
import subprocess

import numpy as np

FFMPEG = os.environ.get('CREATORONE_FFMPEG', 'ffmpeg')
FFPROBE = os.environ.get('CREATORONE_FFPROBE', 'ffprobe')


def run(args, timeout=None):
    p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if p.returncode != 0:
        raise RuntimeError('%s failed (%d): %s' % (args[0], p.returncode, p.stderr[-1500:]))
    return p


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(chunk), b''):
            h.update(b)
    return h.hexdigest()


def probe(path):
    out = run([FFPROBE, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', path]).stdout
    d = json.loads(out)
    v = next((s for s in d['streams'] if s['codec_type'] == 'video'), None)
    a = next((s for s in d['streams'] if s['codec_type'] == 'audio'), None)
    info = {'duration': float(d['format'].get('duration', 0) or 0), 'size': int(d['format'].get('size', 0) or 0)}
    if v:
        num, den = (v.get('avg_frame_rate') or v.get('r_frame_rate') or '0/1').split('/')
        info['video'] = {'codec': v['codec_name'], 'width': v['width'], 'height': v['height'],
                         'pix_fmt': v.get('pix_fmt'), 'fps': round(float(num) / float(den or 1), 3) if float(den or 1) else 0,
                         'frames': int(v['nb_frames']) if v.get('nb_frames', 'N/A').isdigit() else None,
                         'duration': float(v.get('duration', 0) or 0)}
    if a:
        info['audio'] = {'codec': a['codec_name'], 'sample_rate': int(a['sample_rate']), 'channels': a['channels'],
                         'duration': float(a.get('duration', 0) or 0)}
    return info


def frame_at(path, t, w=160, h=90, from_end=False):
    """One frame as float32 RGB array (h, w, 3) in 0..1, small for fast comparison."""
    seek = ['-sseof', '-%.3f' % max(t, 0.05)] if from_end else ['-ss', '%.3f' % t]
    p = subprocess.run([FFMPEG, '-v', 'error'] + seek + ['-i', path, '-frames:v', '1', '-vf',
                        'scale=%d:%d:flags=area' % (w, h), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True)
    if p.returncode != 0 or len(p.stdout) < w * h * 3:
        raise RuntimeError('could not read frame at %.3fs of %s: %s' % (t, path, p.stderr[-400:]))
    return np.frombuffer(p.stdout[:w * h * 3], np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0


def frames_window(path, start, seconds, fps=8, w=160, h=90, from_end=False):
    """A short run of small frames (for motion measurements) starting at start, or ending at the clip end."""
    seek = ['-sseof', '-%.3f' % seconds] if from_end else ['-ss', '%.3f' % start]
    p = subprocess.run([FFMPEG, '-v', 'error'] + seek + ['-i', path, '-t', '%.3f' % seconds, '-vf',
                        'fps=%d,scale=%d:%d:flags=area' % (fps, w, h), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True)
    n = len(p.stdout) // (w * h * 3)
    if n == 0:
        raise RuntimeError('no frames read from %s: %s' % (path, p.stderr[-400:]))
    return np.frombuffer(p.stdout[:n * w * h * 3], np.uint8).reshape(n, h, w, 3).astype(np.float32) / 255.0


def save_frame_png(path, t, out, from_end=False):
    seek = ['-sseof', '-%.3f' % max(t, 0.05)] if from_end else ['-ss', '%.3f' % t]
    run([FFMPEG, '-v', 'error', '-y'] + seek + ['-i', path, '-frames:v', '1', out])
    return out


def loudness(path):
    """Integrated loudness (LUFS) of the file's audio, EBU R128."""
    p = subprocess.run([FFMPEG, '-hide_banner', '-nostats', '-i', path, '-map', 'a:0', '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+|-inf) LUFS', p.stderr)
    if not m:
        return None
    return None if m[-1] == '-inf' else float(m[-1])
