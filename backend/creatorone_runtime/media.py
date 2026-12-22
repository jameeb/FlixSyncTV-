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
    out = run([FFPROBE, '-v', 'error', '-show_format', '-show_streams', '-show_data_hash', 'md5', '-of', 'json', path]).stdout
    d = json.loads(out)
    v = next((s for s in d['streams'] if s['codec_type'] == 'video'), None)
    a = next((s for s in d['streams'] if s['codec_type'] == 'audio'), None)
    info = {'duration': float(d['format'].get('duration', 0) or 0), 'size': int(d['format'].get('size', 0) or 0)}
    if v:
        num, den = (v.get('avg_frame_rate') or v.get('r_frame_rate') or '0/1').split('/')
        info['video'] = {'codec': v['codec_name'], 'width': v['width'], 'height': v['height'],
                         'pix_fmt': v.get('pix_fmt'), 'fps': round(float(num) / float(den or 1), 3) if float(den or 1) else 0,
                         'frames': int(v['nb_frames']) if v.get('nb_frames', 'N/A').isdigit() else None,
                         'duration': float(v.get('duration', 0) or 0),
                         'setup': v.get('extradata_hash'), 'bit_rate': int(v.get('bit_rate', 0) or 0)}
    if a:
        info['audio'] = {'codec': a['codec_name'], 'sample_rate': int(a['sample_rate']), 'channels': a['channels'],
                         'duration': float(a.get('duration', 0) or 0)}
    return info


def even_frames(path, fps):
    """True when the picture's frames follow each other at exactly one frame-time, from the very start of the file."""
    out = run([FFPROBE, '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'packet=pts_time', '-of', 'csv=p=0', path]).stdout
    try:
        t = np.sort([float(x.strip(',')) for x in out.split()])
    except ValueError:
        return False
    return bool(len(t) and np.abs(t - np.arange(len(t)) / fps).max() < 0.2 / fps)


def _tail(t):
    # The last frame starts one frame-time before the end (0.125 s at 8 fps), so read the final second and keep its last frame.
    return ['-sseof', '-%.3f' % max(t, 1.0)]


def frame_at(path, t, w=160, h=90, from_end=False):
    """One frame as float32 RGB array (h, w, 3) in 0..1, small for fast comparison. from_end gives the very last frame."""
    seek = _tail(t) if from_end else ['-ss', '%.3f' % t]
    p = subprocess.run([FFMPEG, '-v', 'error'] + seek + ['-i', path] + ([] if from_end else ['-frames:v', '1']) + ['-vf',
                        'scale=%d:%d:flags=area' % (w, h), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'],
                       capture_output=True)
    n = w * h * 3
    if p.returncode != 0 or len(p.stdout) < n:
        raise RuntimeError('could not read frame at %.3fs of %s: %s' % (t, path, p.stderr[-400:]))
    k = (len(p.stdout) // n - 1) * n if from_end else 0
    return np.frombuffer(p.stdout[k:k + n], np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0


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
    """from_end saves the very last frame, at any frame rate."""
    seek = _tail(t) if from_end else ['-ss', '%.3f' % t]
    if os.path.exists(out):
        os.remove(out)
    run([FFMPEG, '-v', 'error', '-y'] + seek + ['-i', path] + (['-update', '1'] if from_end else ['-frames:v', '1']) + [out])
    if not os.path.isfile(out):          # ffmpeg reports success even when it wrote no picture
        raise RuntimeError('no frame could be saved from %s' % path)
    return out


def loudness(path):
    """Integrated loudness (LUFS) of the file's audio, EBU R128."""
    p = subprocess.run([FFMPEG, '-hide_banner', '-nostats', '-i', path, '-map', 'a:0', '-af', 'ebur128', '-f', 'null', '-'],
                       capture_output=True, text=True)
    m = re.findall(r'I:\s+(-?[\d.]+|-inf) LUFS', p.stderr)
    if not m:
        return None
    return None if m[-1] == '-inf' else float(m[-1])
