"""What VISTA reads from a clip. Every clip, real or made, is first brought to the same size and speed (256 x 128, 8 a second), so it is the film that is compared and not the file."""
import subprocess

import cv2
import numpy as np

W, H, FPS = 256, 128, 8
AREA = dict(motion="motion", camera="camera", light="light", detail="picture quality", stay="consistency", cut="editing")
NAMES = {
    "motion.amount": "how much moves", "motion.local": "how much moves on its own, apart from the camera", "motion.jerk": "sudden changes of speed", "motion.still": "frames where nothing changes", "motion.repeat": "movement that repeats exactly",
    "camera.speed": "camera speed", "camera.shake": "camera shake", "camera.zoom": "zoom", "light.flicker": "brightness that jumps", "light.level": "brightness", "light.contrast": "contrast", "light.black": "depth of the blacks", "light.warmth": "warm or cold", "light.colour": "strength of colour",
    "light.palette": "range of colours", "detail.sharp": "sharpness", "detail.fine": "fine detail against coarse", "detail.drift": "picture getting softer", "detail.grid": "blocky grid", "stay.warp": "shapes that do not hold", "stay.boil": "surfaces that shimmer", "stay.points": "details that vanish within a second", "stay.rough": "movement that tears", "stay.drift": "colours that wander", "cut.rate": "cuts per second"}
KEYS = list(NAMES)
_flow = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)


def read(path, start=0., seconds=None):
    """-> frames (n, 128, 256, 3) RGB at 8 a second, cut to 2:1"""
    v = f"fps={FPS},crop='min(iw,ih*2)':'min(ih,iw/2)',scale={W}:{H}:flags=area"; c = ["ffmpeg", "-v", "error", "-ss", str(start), "-i", path] + (["-t", str(seconds)] if seconds else []) + ["-vf", v, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.run(c, capture_output=True); n = len(p.stdout) // (W * H * 3)
    if n < 2: raise ValueError(f"{path}: could not be read ({p.stderr.decode()[-200:].strip()})")
    return np.frombuffer(p.stdout[:n * W * H * 3], np.uint8).reshape(n, H, W, 3)


def fit(im):
    """Any picture to the same size."""
    h, w = im.shape[:2]; a, b = min(w, h * 2), min(h, w // 2); im = im[(h - b) // 2:(h + b) // 2, (w - a) // 2:(w + a) // 2]; return cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA) if im.shape[:2] != (H, W) else im


def measure(F, signal=False):
    """frames -> {name: number}. Plain facts about the clip; whether they are good is VISTA's to learn. signal=True also gives how ten of them run from frame to frame."""
    F = [np.ascontiguousarray(f) for f in F]; n = len(F)
    if n < 6: raise ValueError("a clip needs at least 6 frames (three quarters of a second)")
    G = [cv2.cvtColor(f, cv2.COLOR_RGB2GRAY) for f in F]; g = [x.astype(np.float32) for x in G]; hp = [x - cv2.GaussianBlur(x, (0, 0), 1.5) for x in g]; con = float(np.mean([x.std() for x in g])) + 4.
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); s = (slice(8, -8, 8), slice(8, -8, 8)); A = np.stack([xx[s].ravel() - W / 2, yy[s].ravel() - H / 2, np.ones(xx[s].size)], 1)
    amount, local, cam, zoom, warp, boil, rough, cuts, mf = [], [], [], [], [], [], [], 0, []
    small = [cv2.resize(x, (32, 16), interpolation=cv2.INTER_AREA) for x in g]; diff = [float(np.abs(small[i] - small[i - 1]).mean()) for i in range(1, n)]; med = float(np.median(diff))
    for i in range(1, n):
        if diff[i - 1] > max(14., 5 * med):
            hs = [cv2.calcHist([F[j]], [0, 1, 2], None, [6] * 3, [0, 256] * 3).ravel() for j in (i - 1, i)]
            if cv2.compareHist(hs[0], hs[1], cv2.HISTCMP_CORREL) < .75: cuts += 1; continue
        f = _flow.calc(G[i], G[i - 1], None); fx, fy = f[s][..., 0].ravel(), f[s][..., 1].ravel(); w = np.ones(len(fx))
        for _ in range(4):                                                      # the camera is what most of the picture agrees on
            M = np.linalg.lstsq(A * w[:, None], np.stack([fx, fy], 1) * w[:, None], rcond=None)[0]; r = np.hypot(*(np.stack([fx, fy], 1) - A @ M).T); w = 1 / (1 + (r / (np.median(r) + .15)) ** 2)
        amount.append(np.percentile(np.hypot(fx, fy), 90)); local.append(np.percentile(r, 90)); cam.append(M[2]); zoom.append((M[0, 0] + M[1, 1]) / 2 * 100); mf.append(cv2.resize(f, (32, 16), interpolation=cv2.INTER_AREA))
        back = cv2.remap(g[i - 1], xx + f[..., 0], yy + f[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); inn = (slice(6, -6), slice(6, -6)); d = np.abs(cv2.GaussianBlur(g[i] - back, (0, 0), 1.2))[inn]; warp.append(float(np.percentile(d, 95)) / con)
        hb = cv2.remap(hp[i - 1], xx + f[..., 0], yy + f[..., 1], cv2.INTER_LINEAR)[inn]; h1 = hp[i][inn]; boil.append(1 - float((hb * h1).sum() / np.sqrt((hb ** 2).sum() * (h1 ** 2).sum() + 1e-6)))
        gx = f[:, 1:] - f[:, :-1]; rough.append(float(np.percentile(np.abs(gx).sum(2), 97)) / (1 + amount[-1]))
    if len(amount) < 4: raise ValueError("too many cuts to measure movement")
    cam = np.array(cam); sp = np.hypot(*cam.T); acc = np.hypot(*np.diff(cam, axis=0).T); L = np.array(mf); jerk = np.abs(L[2:] - 2 * L[1:-1] + L[:-2]).mean((1, 2, 3)) / (np.abs(L[1:-1]).mean((1, 2, 3)) + .25)
    sm = cv2.GaussianBlur(cam.astype(np.float32), (1, 5), 1.2); shake = float(np.hypot(*(cam - sm).T).mean()); lum = np.array([x.mean() for x in g]); fl = np.abs(lum[2:] - 2 * lum[1:-1] + lum[:-2])
    v = L.reshape(len(L), -1); v = v / (np.linalg.norm(v, axis=1, keepdims=True) + 1e-3 * v.shape[1] ** .5); C = v @ v.T; rep = [np.diag(C, k).mean() for k in range(4, max(5, len(v) - 3))]; near = np.mean([np.diag(C, k).mean() for k in (1, 2)])
    sharp = np.array([x.std() for x in hp]) / con; t = np.linspace(-.5, .5, n); mid = g[n // 2]; P = np.abs(np.fft.fft2(mid - mid.mean())) ** 2; fr = np.hypot(*np.meshgrid(np.fft.fftfreq(W), np.fft.fftfreq(H))); fine = np.log10(P[(fr > .22) & (fr < .45)].mean() + 1) - np.log10(P[(fr > .03) & (fr < .10)].mean() + 1)
    e = np.abs(np.diff(np.mean(np.abs(np.array(hp[::max(1, n // 8)])), (0, 1)))); ed = np.mean([np.abs(x[:, 1:] - x[:, :-1]).mean(0) for x in g[::max(1, n // 8)]], 0); ph = np.array([ed[k::8].mean() for k in range(8)]); grid = float(ph.max() / (np.median(ph) + 1e-3) - 1)
    keep = []
    for a in range(0, max(1, n - FPS), max(4, n // 4)):                         # can a detail still be found one second later, and back again?
        p = cv2.goodFeaturesToTrack(G[a], 120, .02, 5)
        if p is None: continue
        q, live = p, np.ones(len(p), bool); b = min(n - 1, a + FPS)
        for k in range(a, b): q, st, _ = cv2.calcOpticalFlowPyrLK(G[k], G[k + 1], q, None, winSize=(13, 13), maxLevel=2); live &= st.ravel() > 0
        o, live2 = q, live
        for k in range(b, a, -1): o, st, _ = cv2.calcOpticalFlowPyrLK(G[k], G[k - 1], o, None, winSize=(13, 13), maxLevel=2); live2 = live2 & (st.ravel() > 0)
        keep.append(float((live2 & (np.linalg.norm((o - p).reshape(-1, 2), axis=1) < 1.5)).mean()))
    lab = np.array([cv2.cvtColor(cv2.resize(f, (64, 32), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32).mean(0) for f in F]); mlab = cv2.cvtColor(F[n // 2], cv2.COLOR_RGB2LAB).astype(np.float32); hist = np.histogram2d(mlab[..., 1].ravel(), mlab[..., 2].ravel(), 24, [[96, 160], [96, 160]])[0]; hist = hist[hist > 0] / hist.sum()
    out = {"motion.amount": np.median(amount), "motion.local": np.median(local), "motion.jerk": np.median(jerk) if len(jerk) else 0, "motion.still": np.mean([d < .12 for d in diff]), "motion.repeat": max(0., (max(rep) if rep else 0) - max(near, 0)) if len(v) >= 12 else 0., "camera.speed": np.median(sp), "camera.shake": shake, "camera.zoom": abs(np.median(zoom)),
           "light.flicker": np.median(fl) / con * 10, "light.level": lum.mean(), "light.contrast": con, "light.black": np.percentile(mid, 2), "light.warmth": lab[:, 2].mean() - 128, "light.colour": np.hypot(mlab[..., 1] - 128, mlab[..., 2] - 128).mean(), "light.palette": -(hist * np.log2(hist)).sum(),
           "detail.sharp": sharp.mean(), "detail.fine": fine, "detail.drift": -np.polyfit(t, sharp / sharp.mean(), 1)[0], "detail.grid": grid, "stay.warp": np.median(warp), "stay.boil": np.median(boil), "stay.points": 1 - (np.mean(keep) if keep else .5), "stay.rough": np.median(rough), "stay.drift": np.abs(np.diff(cv2.GaussianBlur(lab[:, 1:], (1, 5), 1.5), axis=0)).mean() * FPS, "cut.rate": cuts / (n / FPS)}
    out = {k: float(np.nan_to_num(out[k])) for k in KEYS}
    if not signal: return out
    k = min(len(amount), len(sharp) - 1); S = np.stack([np.log(np.array(amount[:k]) + .1), np.log(np.array(local[:k]) + .1), cam[:k, 0] / 4, cam[:k, 1] / 4, np.array(zoom[:k]), np.log(np.array(warp[:k]) + .02), np.array(boil[:k]), np.log(np.array(rough[:k]) + .02), (lum[1:k + 1] - lum[:k]) / con * 5, np.log(sharp[1:k + 1] + 1e-3)], 0)
    return out, np.nan_to_num(S).clip(-9, 9).astype(np.float32)
