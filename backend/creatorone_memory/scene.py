"""Scene memory: the remembered picture as two layers (what is in front, and what is behind it) on real depth."""
import ctypes
import os
import subprocess
import tempfile

import cv2
import numpy as np

JUMP = 0.05          # a face spanning a larger relative depth step is an edge between two surfaces
_LIB = None


def _lib():
    global _LIB
    if _LIB is None:
        src = os.path.join(os.path.dirname(__file__), 'raster.c')
        so = os.path.join(tempfile.mkdtemp(prefix='c1mem_'), 'raster.so')
        subprocess.run([os.environ.get('CC', 'cc'), '-O3', '-ffast-math', '-shared', '-fPIC', src, '-o', so, '-lm'], check=True)
        _LIB = ctypes.CDLL(so)
    return _LIB


def _p(a, t=ctypes.c_float):
    return a.ctypes.data_as(ctypes.POINTER(t))


class SceneMemory:
    def __init__(self, rgb, depth, focal, reach=0.05):
        """rgb: start frame at output size; depth: same picture's depth (any size, 0 = sky); focal in picture widths;
        reach: how far behind an edge the hidden layer is prepared, in picture widths."""
        self.h, self.w = h, w = rgb.shape[:2]
        self.rgb, self.f = rgb, focal * w
        d = cv2.resize(depth, (w, h), interpolation=cv2.INTER_NEAREST)
        far = float(np.percentile(d[d > 0], 99.5)) * 2 if (d > 0).any() else 10.0
        d[d <= 0] = far
        d = cv2.medianBlur(d, 5)
        d = self._snap(rgb, d)                                            # move depth edges onto the picture's own edges
        self.unit = float(np.median(d[h // 4:, w // 4:3 * w // 4]))       # camera moves are measured in this
        self.d = d
        # near side of every depth edge
        k = np.ones((5, 5), np.uint8)
        mx = cv2.dilate(d, k)
        self.edge = (mx - d) > 0.08 * d
        r = max(8, int(reach * w))
        # hidden layer: take the surface just behind each edge and extend it under the thing in front
        near = cv2.dilate(self.edge.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))) > 0
        s = 4                                                            # local "far" level, found at quarter size
        sm = cv2.resize(d, (w // s, h // s), interpolation=cv2.INTER_NEAREST)
        kk = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r // s + 1,) * 2)
        farlv = cv2.resize(cv2.erode(cv2.dilate(sm, kk), np.ones((3, 3), np.uint8)), (w, h))
        self.hide = near & (d < farlv / 1.08)
        hole = cv2.dilate(self.hide.astype(np.uint8), np.ones((9, 9), np.uint8))      # keep edge colours out of the fill
        self.back_rgb = self._texture(rgb, hole)
        self.back_d = self._fill(d[..., None].astype(np.float32), hole)[..., 0]
        # soft edge of the front layer so silhouettes are not stair-stepped
        self.alpha = cv2.GaussianBlur(1 - cv2.dilate(self.edge.astype(np.float32), np.ones((3, 3), np.uint8)), (0, 0), 0.8)

    @staticmethod
    def _snap(rgb, d):
        rgb = np.ascontiguousarray(rgb); h, w = d.shape
        lo, hi = float(np.log(d.min())), float(np.log(d.max()))
        q = np.ascontiguousarray(((np.log(d) - lo) / max(hi - lo, 1e-6) * 255).astype(np.uint8))
        k = np.ones((3, 3), np.uint8)
        band = np.ascontiguousarray(cv2.dilate(((cv2.dilate(d, k) - cv2.erode(d, k)) > 0.04 * d).astype(np.uint8), np.ones((13, 13), np.uint8)))
        for r, sig in ((7, 18.0), (4, 14.0)):
            o = np.empty_like(q)
            _lib().snap(_p(rgb, ctypes.c_uint8), _p(q, ctypes.c_uint8), _p(band, ctypes.c_uint8), w, h, r, ctypes.c_float(sig), _p(o, ctypes.c_uint8)); q = o
        return np.where(band > 0, np.exp(q.astype(np.float32) / 255 * (hi - lo) + lo), d).astype(np.float32)

    @staticmethod
    def _texture(img, hole):
        """Fill the hidden layer with matching nearby texture (patch search in C); smooth fill is the starting point."""
        s = 2
        h, w = hole.shape[0] // s, hole.shape[1] // s
        base = SceneMemory._fill(img, hole)
        a = np.ascontiguousarray(cv2.resize(base, (w, h), interpolation=cv2.INTER_AREA))
        m = np.ascontiguousarray((cv2.resize(hole, (w, h), interpolation=cv2.INTER_AREA) > 0).astype(np.uint8))
        if not m.any():
            return img
        _lib().texture(_p(a, ctypes.c_uint8), _p(m, ctypes.c_uint8), w, h, 7)
        up = cv2.resize(a, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC)
        k = cv2.GaussianBlur(hole.astype(np.float32), (0, 0), 1.5)[..., None]
        k = np.maximum(k, hole[..., None])
        return np.clip(up * k + img * (1 - k), 0, 255).astype(np.uint8)

    @staticmethod
    def _fill(img, hole):
        """Push-pull fill from the visible surroundings, coarse to fine; no generative model."""
        a = img.astype(np.float32); w = (1 - hole).astype(np.float32)
        if a.ndim == 2: a = a[..., None]
        pyr = [(a * w[..., None], w)]
        while max(pyr[-1][1].shape) > 1:                                               # all the way down: an empty coarse cell would pull the fill to zero
            p, q = pyr[-1]
            sz = (max(1, q.shape[1] // 2), max(1, q.shape[0] // 2))
            p2 = cv2.resize(p, sz, interpolation=cv2.INTER_AREA).reshape(sz[1], sz[0], -1)
            pyr.append((p2, cv2.resize(q, sz, interpolation=cv2.INTER_AREA)))
        cur = pyr[-1][0] / np.maximum(pyr[-1][1], 1e-6)[..., None]
        for p, q in reversed(pyr[:-1]):
            up = cv2.resize(cur, (q.shape[1], q.shape[0]), interpolation=cv2.INTER_LINEAR).reshape(q.shape[0], q.shape[1], -1)
            t = np.clip(q, 0, 1)[..., None]
            cur = p + up * (1 - t)
        return np.clip(cur, 0, 255).astype(np.uint8) if img.dtype == np.uint8 else cur

    def _draw(self, dep, mv, R, t, zoom, jump, step, xyz=None, use=None):
        """-> source map (x, y) and coverage for one layer seen from the new camera."""
        h, w = self.h, self.w
        gy, gx = np.mgrid[0:h + step - 1:step, 0:w + step - 1:step].astype(np.float32)      # reaches the last row and column
        iy, ix = np.minimum(gy.astype(int), h - 1), np.minimum(gx.astype(int), w - 1)
        z = np.ascontiguousarray(dep[iy, ix])
        px, py = (gx, gy) if mv is None else (gx + mv[iy, ix, 0], gy + mv[iy, ix, 1])
        X, Y, Z = ((px - w / 2) * z / self.f, (py - h / 2) * z / self.f, z) if xyz is None else xyz
        Q = [(R[k, 0] * X + R[k, 1] * Y + R[k, 2] * Z + t[k]).astype(np.float32) for k in range(3)]
        zz = np.ascontiguousarray(Q[2]); inv = self.f * zoom / np.maximum(zz, 1e-6)
        sx = np.ascontiguousarray((Q[0] * inv + w / 2).astype(np.float32))
        sy = np.ascontiguousarray((Q[1] * inv + h / 2).astype(np.float32))
        mapx = np.full((h, w), -1, np.float32); mapy = mapx.copy()
        own = np.zeros((h, w), np.uint8); zb = np.full((h, w), 1e30, np.float32)
        ok = (zz > 0.02 * self.unit).astype(np.uint8)
        if use is not None:
            ok = np.ascontiguousarray(ok & use)
        _lib().raster(_p(sx), _p(sy), _p(zz), _p(z), _p(ok, ctypes.c_uint8), z.shape[1], z.shape[0], ctypes.c_float(step),
                      ctypes.c_float(jump), w, h, _p(zb), _p(mapx), _p(mapy), _p(own, ctypes.c_uint8), 1)
        return mapx, mapy, own

    def grid(self, step):
        h, w = self.h, self.w
        gy, gx = np.mgrid[0:h + step - 1:step, 0:w + step - 1:step]
        return np.minimum(gy, h - 1), np.minimum(gx, w - 1)

    def frame(self, R=np.eye(3), t=np.zeros(3), zoom=1.0, move=None, step=1, measure=False):
        """R,t: world-to-camera (OpenCV axes, units of the depth map). move: (H,W,2) pixel displacement of the scene.
        -> picture, and {'miss': share outside the remembered picture, 'invented': share shown from the hidden layer}."""
        ax, ay, ao = self._draw(self.d, move, R, t, zoom, JUMP * step, step)               # real surfaces, edges cut
        cx, cy, co = self._draw(self.d, move, R, t, zoom, 1e9, step)                       # same, edges joined
        # where a joined face is stretched the surface behind has come into view: use the hidden layer there instead
        g = np.minimum(np.hypot(cv2.Sobel(cx, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(cy, cv2.CV_32F, 1, 0, ksize=3)),
                       np.hypot(cv2.Sobel(cx, cv2.CV_32F, 0, 1, ksize=3), cv2.Sobel(cy, cv2.CV_32F, 0, 1, ksize=3))) / 8
        big = np.maximum(np.hypot(cv2.Sobel(cx, cv2.CV_32F, 1, 0, ksize=3), cv2.Sobel(cy, cv2.CV_32F, 1, 0, ksize=3)),
                         np.hypot(cv2.Sobel(cx, cv2.CV_32F, 0, 1, ksize=3), cv2.Sobel(cy, cv2.CV_32F, 0, 1, ksize=3))) / 8
        joined = np.clip((g * zoom - 0.35) / 0.35, 0, 1) * np.clip((2.5 - big) / 0.8, 0, 1) * co
        joined = cv2.GaussianBlur(joined.astype(np.float32), (0, 0), 1.0) * co
        a = ao.astype(np.float32) * cv2.remap(self.alpha, ax, ay, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        hid = (1 - a) * (1 - joined)
        info = {'miss': float((co == 0).mean()), 'invented': float((hid * co).mean())}
        if measure:
            return None, info
        bx, by, bo = self._draw(self.back_d, None, R, t, zoom, 1e9, step)
        tex = lambda img, x, y: cv2.remap(img, x, y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        out = tex(self.back_rgb, bx, by)
        j = joined[..., None]; out = tex(self.rgb, cx, cy) * j + out * (1 - j)
        out = tex(self.rgb, ax, ay) * a[..., None] + out * (1 - a[..., None])
        none = (co == 0) & (bo == 0)
        out = np.clip(out, 0, 255).astype(np.uint8)
        if none.any():
            out = self._fill(out, none.astype(np.uint8))
        return out, info
