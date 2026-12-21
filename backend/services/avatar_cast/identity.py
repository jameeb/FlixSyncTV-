"""Identity and voice checks for cast avatars (the MAGNUS B.O.C.E. identity / continuity gate for the cast).

Two backends:
  * 'identity_protection' - the existing CreatorOne stage (creatorone-video-model/identity_protection: dlib face
    descriptors and audio_identity). Used automatically when CREATORONE_IDENTITY_DIR points at it and its
    dependencies (dlib, scipy) are installed. This is the production path; nothing is duplicated.
  * 'numpy' - a dependency-light fallback (numpy + Pillow + ffmpeg) so the API tier can still check identity:
    grey-world lighting normalisation, gradient-orientation grid, local-binary-pattern texture and chromaticity
    histograms for faces; MFCC statistics for voices. Thresholds are calibrated per avatar from its own
    approved references against the other cast members' references.

Verdicts per frame / clip: PASS, FLAG (ambiguous or weak), FAIL (looks like another cast member = substitution),
UNVERIFIED (no approved references, or a check that cannot run here). Nothing is reported as passed unless measured.
"""
import io
import os
import subprocess
import sys

import numpy as np
from PIL import Image

SIZE = 96
FACE_MARGIN = 0.03      # own score must beat the best other cast member by this much
VOICE_MARGIN = 0.02


# ---------------------------------------------------------------- image features (numpy backend)
def _load(img):
    if isinstance(img, Image.Image):
        return img.convert('RGB')
    if isinstance(img, np.ndarray):
        a = img if img.dtype == np.uint8 else (np.clip(img, 0, 1) * 255).astype(np.uint8)
        return Image.fromarray(a).convert('RGB')
    if isinstance(img, (bytes, bytearray)):
        return Image.open(io.BytesIO(img)).convert('RGB')
    return Image.open(img).convert('RGB')


def _grad_hist(g, cells=6, bins=9):
    gy, gx = np.gradient(g)
    mag = np.hypot(gx, gy)
    ang = (np.arctan2(gy, gx) % np.pi) / np.pi * bins
    b = np.minimum(ang.astype(int), bins - 1)
    h, w = g.shape
    out = []
    for i in range(cells):
        for j in range(cells):
            ys, xs = slice(i * h // cells, (i + 1) * h // cells), slice(j * w // cells, (j + 1) * w // cells)
            hh = np.bincount(b[ys, xs].ravel(), weights=mag[ys, xs].ravel(), minlength=bins)
            out.append(hh / (np.linalg.norm(hh) + 1e-6))
    return np.concatenate(out)


def _lbp_hist(g, cells=3):
    c = g[1:-1, 1:-1]
    code = np.zeros_like(c, dtype=np.int32)
    nb = [g[:-2, :-2], g[:-2, 1:-1], g[:-2, 2:], g[1:-1, 2:], g[2:, 2:], g[2:, 1:-1], g[2:, :-2], g[1:-1, :-2]]
    for k, n in enumerate(nb):
        code |= ((n >= c).astype(np.int32) << k)
    # number of 0/1 transitions + count of ones -> 16 coarse rotation-tolerant patterns
    bits = np.stack([(code >> k) & 1 for k in range(8)], -1)
    trans = np.abs(np.diff(np.concatenate([bits, bits[..., :1]], -1), axis=-1)).sum(-1)
    ones = bits.sum(-1)
    pat = np.where(trans <= 2, ones, 9) + np.where(trans <= 2, 0, np.minimum(trans // 2, 6))
    pat = np.minimum(pat, 15)
    h, w = pat.shape
    out = []
    for i in range(cells):
        for j in range(cells):
            hh = np.bincount(pat[i * h // cells:(i + 1) * h // cells, j * w // cells:(j + 1) * w // cells].ravel(), minlength=16).astype(float)
            out.append(hh / (np.linalg.norm(hh) + 1e-6))
    return np.concatenate(out)


def _chroma_hist(rgb, bins=8):
    s = rgb.sum(-1) + 1e-6
    r, g = rgb[..., 0] / s, rgb[..., 1] / s
    ri, gi = np.clip((r * bins * 1.5).astype(int), 0, bins - 1), np.clip((g * bins * 1.5).astype(int), 0, bins - 1)
    hh = np.bincount((ri * bins + gi).ravel(), minlength=bins * bins).astype(float)
    return hh / (np.linalg.norm(hh) + 1e-6)


def face_embedding(img, center=0.85):
    im = _load(img)
    w, h = im.size
    cw, ch = int(w * center), int(h * center)
    im = im.crop(((w - cw) // 2, (h - ch) // 2, (w - cw) // 2 + cw, (h - ch) // 2 + ch)).resize((SIZE, SIZE), Image.BILINEAR)
    a = np.asarray(im).astype(np.float64) / 255.0
    a = a / (a.reshape(-1, 3).mean(0) + 1e-6) * 0.5          # grey-world: removes colour cast / exposure
    g = a.mean(-1)
    g = (g - g.mean()) / (g.std() + 1e-6)                    # contrast normalisation
    parts = [(_grad_hist(g), 1.0), (_lbp_hist(g), 0.7), (_chroma_hist(np.clip(a, 0, None)), 0.5)]
    v = np.concatenate([p / (np.linalg.norm(p) + 1e-9) * wgt for p, wgt in parts])
    return v / (np.linalg.norm(v) + 1e-9)


def _face_pair(img):
    im = _load(img)
    return [face_embedding(im), face_embedding(im.transpose(Image.FLIP_LEFT_RIGHT))]


def _cos(a, b):
    return float(np.dot(a, b) / ((np.linalg.norm(a) * np.linalg.norm(b)) + 1e-9))


# ---------------------------------------------------------------- voice features (numpy backend)
SR = 16000


def decode_audio(path, sr=SR, max_sec=60):
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-t', str(max_sec), '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, dtype=np.float32).astype(np.float64)


def _mel_fb(n_fft=512, n_mels=40, sr=SR, fmin=60, fmax=7600):
    def hz2mel(f): return 2595 * np.log10(1 + f / 700)
    def mel2hz(m): return 700 * (10 ** (m / 2595) - 1)
    pts = mel2hz(np.linspace(hz2mel(fmin), hz2mel(fmax), n_mels + 2))
    bins = np.floor((n_fft + 1) * pts / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1))
    for m in range(1, n_mels + 1):
        l, c, r = bins[m - 1], bins[m], bins[m + 1]
        for k in range(l, c):
            fb[m - 1, k] = (k - l) / max(c - l, 1)
        for k in range(c, r):
            fb[m - 1, k] = (r - k) / max(r - c, 1)
    return fb


_FB = _mel_fb()
_DCT = np.cos(np.pi / 40 * (np.arange(40)[None, :] + 0.5) * np.arange(20)[:, None])


def voice_embedding(y):
    if isinstance(y, str):
        y = decode_audio(y)
    y = y - y.mean()
    y = y / (np.abs(y).max() + 1e-9)
    n, hop = 400, 160
    if len(y) < n * 4:
        raise ValueError('audio too short for a voice check')
    frames = np.lib.stride_tricks.sliding_window_view(y, n)[::hop] * np.hamming(n)
    energy = (frames ** 2).mean(1)
    keep = energy > np.percentile(energy, 30)               # voiced / speech frames only
    spec = np.abs(np.fft.rfft(frames[keep], 512)) ** 2
    mel = np.log(spec @ _FB.T + 1e-8)
    mfcc = mel @ _DCT.T                                      # 20 coefficients
    mfcc = mfcc[:, 1:]                                       # drop c0 (loudness)
    d = np.diff(mfcc, axis=0)
    centroid = (spec * np.arange(spec.shape[1])).sum(1) / (spec.sum(1) + 1e-9)
    v = np.concatenate([mfcc.mean(0), mfcc.std(0), d.std(0), [centroid.mean() / 50, centroid.std() / 50]])
    return v


# ---------------------------------------------------------------- backend selection
def _ip_modules():
    d = os.environ.get('CREATORONE_IDENTITY_DIR')
    if not d or not os.path.isdir(d):
        return None
    for p in (d, os.path.join(d, 'generation_guard')):
        if p not in sys.path:
            sys.path.insert(0, p)
    try:
        import face_id  # noqa
        import audio_identity  # noqa
        face_id._models()
        return {'face_id': face_id, 'audio_identity': audio_identity}
    except Exception:
        return None


def backend():
    return 'identity_protection' if _ip_modules() else 'numpy'


# ---------------------------------------------------------------- gallery + checks
class Gallery:
    """Approved references for the avatars of one production (or any set), embedded once."""

    def __init__(self, store, avatar_ids):
        self.store, self.ids = store, list(avatar_ids)
        self.face, self.voice, self.voice_norm = {}, {}, None
        self.mods = _ip_modules()
        for aid in self.ids:
            for r in store.refs(aid, approved_only=True):
                if r['kind'] in ('face', 'body', 'wardrobe'):
                    self.face.setdefault(aid, []).extend(self._face_emb(r['path']))
                elif r['kind'] == 'voice':
                    try:
                        self.voice.setdefault(aid, []).append(voice_embedding(r['path']))
                    except Exception:
                        pass
        allv = [v for vs in self.voice.values() for v in vs]
        if len(allv) >= 2:
            m = np.mean(allv, 0); s = np.std(allv, 0) + 1e-6
            self.voice_norm = (m, s)
        self.thresholds = self._calibrate()

    def _face_emb(self, img):
        if self.mods:
            try:
                ds = self.mods['face_id'].descriptors(img)
                if ds:
                    return [('dlib', d) for d in ds[:1]]
            except Exception:
                pass
        return [('numpy', e) for e in _face_pair(img)]

    def _vnorm(self, v):
        if self.voice_norm is None:
            return v
        return (v - self.voice_norm[0]) / self.voice_norm[1]

    @staticmethod
    def _sim(kind, a, b):
        if kind == 'dlib':
            return 1.0 - float(np.linalg.norm(a - b)) / 1.2   # dlib distance 0.6 -> 0.5
        return _cos(a, b)

    def _face_scores(self, embs):
        out = {}
        for aid, refs in self.face.items():
            sims = sorted((self._sim(k, e, r) for (k, e) in embs for (kr, r) in refs if k == kr), reverse=True)
            if sims:
                out[aid] = float(np.mean(sims[:2]))
        return out

    def _calibrate(self):
        """Per avatar: own leave-one-reference-out similarity vs best similarity to the others' references.
        Threshold = midpoint, floored by the lowest own similarity minus a small tolerance. Measured, not assumed."""
        th = {}
        for aid, refs in self.face.items():
            own_pairs = [refs[i:i + 2] for i in range(0, len(refs), 2)]   # (image, mirror) pairs per reference
            if len(own_pairs) < 2:
                th[aid] = {'face_min': None, 'note': 'needs at least 2 approved face references to calibrate'}
                continue
            own, other = [], []
            for i, pair in enumerate(own_pairs):
                rest = [x for j, p in enumerate(own_pairs) if j != i for x in p]
                own.append(max(self._sim(k, e, r) for (k, e) in pair for (kr, r) in rest if k == kr))
                for bid, brefs in self.face.items():
                    if bid != aid:
                        other.append(max(self._sim(k, e, r) for (k, e) in pair for (kr, r) in brefs if k == kr))
            lo_own = min(own)
            hi_other = max(other) if other else lo_own - 0.2
            th[aid] = {'face_min': round(min((lo_own + hi_other) / 2, lo_own - 0.005), 4), 'own_min': round(lo_own, 4),
                       'other_max': round(hi_other, 4), 'separable': lo_own > hi_other}
        return th

    def check_frame(self, aid, img):
        if aid not in self.face:
            return {'verdict': 'UNVERIFIED', 'reason': 'no approved face references for %s' % aid}
        embs = self._face_emb(img)
        sc = self._face_scores(embs)
        own = sc.get(aid)
        others = {k: v for k, v in sc.items() if k != aid}
        best_other = max(others.items(), key=lambda kv: kv[1]) if others else (None, -1.0)
        thr = self.thresholds.get(aid, {}).get('face_min')
        res = {'avatar_id': aid, 'own': round(own, 4), 'best_other': best_other[0], 'best_other_score': round(best_other[1], 4),
               'threshold': thr, 'backend': embs[0][0] if embs else None}
        if best_other[0] and best_other[1] > own + FACE_MARGIN:
            res.update(verdict='FAIL', reason='looks more like %s than %s (possible face substitution)' % (best_other[0], aid))
        elif thr is not None and own < thr:
            res.update(verdict='FLAG', reason='identity score %.3f under %s\'s threshold %.3f' % (own, aid, thr))
        elif best_other[0] and own - best_other[1] < FACE_MARGIN:
            res.update(verdict='FLAG', reason='ambiguous between %s and %s' % (aid, best_other[0]))
        elif thr is None:
            res.update(verdict='UNVERIFIED', reason='threshold not calibrated (needs 2+ approved references)')
        else:
            res['verdict'] = 'PASS'
        return res

    def check_voice(self, aid, audio):
        if aid not in self.voice:
            return {'verdict': 'UNVERIFIED', 'reason': 'no approved voice reference for %s' % aid}
        try:
            v = self._vnorm(voice_embedding(audio))
        except Exception as e:
            return {'verdict': 'UNVERIFIED', 'reason': str(e)}
        sc = {k: max(_cos(v, self._vnorm(r)) for r in rs) for k, rs in self.voice.items()}
        own = sc[aid]
        others = {k: s for k, s in sc.items() if k != aid}
        bo = max(others.items(), key=lambda kv: kv[1]) if others else (None, -1.0)
        res = {'avatar_id': aid, 'own': round(own, 4), 'best_other': bo[0], 'best_other_score': round(bo[1], 4), 'backend': 'numpy'}
        if bo[0] and bo[1] > own + VOICE_MARGIN:
            res.update(verdict='FAIL', reason='sounds more like %s than %s (possible voice substitution)' % (bo[0], aid))
        elif bo[0] and own - bo[1] < VOICE_MARGIN:
            res.update(verdict='FLAG', reason='ambiguous between %s and %s' % (aid, bo[0]))
        elif not bo[0]:
            res.update(verdict='UNVERIFIED', reason='only one voice in the gallery; cannot rule out substitution')
        else:
            res['verdict'] = 'PASS'
        return res


def sequence_check(gallery, aid, frames):
    """Multi-shot continuity for one avatar: per-frame verdicts plus drift (slope of identity score over the sequence)."""
    rows = [gallery.check_frame(aid, f) for f in frames]
    scores = [r['own'] for r in rows if 'own' in r]
    slope = float(np.polyfit(np.arange(len(scores)), scores, 1)[0]) if len(scores) >= 3 else 0.0
    verdicts = [r['verdict'] for r in rows]
    if 'FAIL' in verdicts:
        v = 'FAIL'
    elif 'FLAG' in verdicts or slope < -0.01:
        v = 'FLAG'
    elif all(x == 'PASS' for x in verdicts) and verdicts:
        v = 'PASS'
    else:
        v = 'UNVERIFIED'
    return {'avatar_id': aid, 'verdict': v, 'frames': rows, 'drift_slope': round(slope, 5),
            'proportions': 'UNVERIFIED (no pose estimator in this build; checked by face identity only)'}
