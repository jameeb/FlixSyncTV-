"""Pixel-level image measurements for the CVision inspector (numpy + OpenCV only, no outside scoring networks).

Every analyzer returns raw measurements ("features"). The inspector turns them into 0-1 scores by comparing them
with the same measurements taken on real photographs / frames (calibration.py): a score of 0.30 means "worse than
70% of real images on this measure". So nothing here claims an absolute quality number.

Some measures are direct (exposure clipping, sharpness, noise, colour cast); some are heuristics (light-direction
coherence, vanishing-point agreement, specular highlights). Each feature carries its kind so reports can say which.
"""
from __future__ import annotations

import colorsys
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from PIL import Image

WORK = 256          # analysis size (long side); generated C1 images are 128-256 px


@dataclass
class Defect:
    kind: str                       # e.g. "artifact_blotch", "overexposed", "off_prompt_colour"
    category: str                   # inspector category it belongs to
    severity: float                 # 0-1
    note: str
    box: Optional[Tuple[float, float, float, float]] = None   # x0, y0, x1, y1 as fractions of the image

    def to_dict(self):
        return {"kind": self.kind, "category": self.category, "severity": round(float(self.severity), 3),
                "note": self.note, "box": [round(float(v), 4) for v in self.box] if self.box else None}


@dataclass
class Measured:
    features: Dict[str, float] = field(default_factory=dict)
    kinds: Dict[str, str] = field(default_factory=dict)      # feature -> "direct" | "heuristic"
    defects: List[Defect] = field(default_factory=list)

    def add(self, name, value, kind="direct"):
        self.features[name] = float(value)
        self.kinds[name] = kind


def prep(img: Image.Image) -> np.ndarray:
    img = img.convert("RGB")
    w, h = img.size
    s = WORK / max(w, h)
    if abs(s - 1) > 1e-3:
        img = img.resize((max(8, round(w * s)), max(8, round(h * s))), Image.BICUBIC)
    return np.asarray(img, dtype=np.uint8)


def gray(a: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(a, cv2.COLOR_RGB2GRAY).astype(np.float32)


# ----------------------------------------------------------------------------------------------- texture and detail
def texture(a: np.ndarray, m: Measured):
    g = gray(a)
    lap = cv2.Laplacian(g, cv2.CV_32F, ksize=3)
    m.add("sharpness_lapvar", float(lap.var()))
    f = np.abs(np.fft.fftshift(np.fft.fft2(g - g.mean())))
    h, w = g.shape
    yy, xx = np.mgrid[-h // 2:h - h // 2, -w // 2:w - w // 2]
    r = np.sqrt((yy / (h / 2)) ** 2 + (xx / (w / 2)) ** 2)
    tot = f.sum() + 1e-6
    m.add("hf_energy", float(f[(r > 0.5) & (r <= 1.0)].sum() / tot))       # share of fine detail
    m.add("mf_energy", float(f[(r > 0.15) & (r <= 0.5)].sum() / tot))
    # "plastic" smoothness: share of 8x8 tiles with almost no local variation (waxy skin, smeared surfaces)
    t = 8
    hh, ww = (h // t) * t, (w // t) * t
    tiles = g[:hh, :ww].reshape(hh // t, t, ww // t, t).std(axis=(1, 3))
    m.add("flat_tile_share", float((tiles < 2.0).mean()))
    m.add("local_detail_median", float(np.median(tiles)))
    # noise: robust sigma of the finest residual (Immerkaer-style), in grey levels
    k = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)
    res = cv2.filter2D(g, -1, k)
    m.add("noise_sigma", float(np.sqrt(np.pi / 2) * np.abs(res).mean() / 6.0))


# ---------------------------------------------------------------------------------------------- lighting / exposure
def lighting(a: np.ndarray, m: Measured):
    g = gray(a)
    m.add("lum_mean", float(g.mean()))
    m.add("rms_contrast", float(g.std()))
    m.add("clip_highlights", float((g >= 250).mean()))
    m.add("clip_shadows", float((g <= 5).mean()))
    hist = np.histogram(g, 64, (0, 256))[0].astype(np.float64)
    p = hist / hist.sum()
    m.add("tonal_entropy", float(-(p[p > 0] * np.log2(p[p > 0])).sum()))
    # light-direction coherence (heuristic): smooth luminance gradients in a 3x3 grid; real scenes lit by one key
    # light tend to point the same way across regions; muddled generated light points everywhere.
    bl = cv2.GaussianBlur(g, (0, 0), 6)
    gx, gy = cv2.Sobel(bl, cv2.CV_32F, 1, 0), cv2.Sobel(bl, cv2.CV_32F, 0, 1)
    h, w = g.shape
    vecs = []
    for i in range(3):
        for j in range(3):
            sx = gx[i * h // 3:(i + 1) * h // 3, j * w // 3:(j + 1) * w // 3].mean()
            sy = gy[i * h // 3:(i + 1) * h // 3, j * w // 3:(j + 1) * w // 3].mean()
            vecs.append((sx, sy))
    v = np.array(vecs)
    mag = np.linalg.norm(v, axis=1).sum() + 1e-6
    m.add("light_coherence", float(np.linalg.norm(v.sum(0)) / mag), "heuristic")
    # shadow structure: share of the image in soft-edged dark regions (cast shadows) - a scene with no shadows at
    # all reads flat
    dark = (bl < np.percentile(bl, 25)).astype(np.uint8)
    m.add("shadow_share", float(dark.mean()), "heuristic")
    # specular highlights / material response (heuristic): small bright, low-saturation blobs
    hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV)
    spec = ((hsv[..., 2] > 235) & (hsv[..., 1] < 40)).astype(np.uint8)
    n, _, stats, _ = cv2.connectedComponentsWithStats(spec, 8)
    small = [s for s in stats[1:] if 2 <= s[cv2.CC_STAT_AREA] <= 0.002 * g.size]
    m.add("specular_blobs", float(len(small)), "heuristic")
    if m.features["clip_highlights"] > 0.08:
        m.defects.append(Defect("overexposed", "lighting", min(1, m.features["clip_highlights"] * 4),
                                f"{m.features['clip_highlights']:.0%} of pixels are blown-out white"))
    if m.features["clip_shadows"] > 0.15:
        m.defects.append(Defect("crushed_shadows", "lighting", min(1, m.features["clip_shadows"] * 2.5),
                                f"{m.features['clip_shadows']:.0%} of pixels are pure black"))


# ------------------------------------------------------------------------------------------------------- colour
COLOUR_WORDS = {"red": 0, "orange": 30, "yellow": 55, "gold": 48, "golden": 48, "green": 120, "teal": 175,
                "cyan": 185, "blue": 220, "navy": 230, "purple": 275, "violet": 275, "magenta": 305, "pink": 330}
NEUTRAL_WORDS = {"black": "dark", "white": "light", "grey": "grey", "gray": "grey", "silver": "grey"}


def colour(a: np.ndarray, m: Measured, prompt: str = ""):
    f = a.astype(np.float32)
    means = f.reshape(-1, 3).mean(0)
    m.add("cast_strength", float(np.abs(means - means.mean()).max() / (means.mean() + 1e-3)))
    hsv = cv2.cvtColor(a, cv2.COLOR_RGB2HSV).astype(np.float32)
    sat = hsv[..., 1] / 255.0
    m.add("sat_mean", float(sat.mean()))
    m.add("sat_extreme_share", float((sat > 0.92).mean()))
    hue = hsv[..., 0] * 2.0            # OpenCV hue 0-180 -> degrees
    words = re.findall(r"[a-z]+", (prompt or "").lower())
    asked = [w for w in words if w in COLOUR_WORDS]
    if asked:
        chroma = (sat > 0.25) & (hsv[..., 2] > 40)
        shares = []
        for w in dict.fromkeys(asked):
            d = np.abs(((hue - COLOUR_WORDS[w]) + 180) % 360 - 180)
            share = float(((d < 22) & chroma).mean())
            shares.append(share)
            m.add(f"prompt_colour_{w}", share)
            if share < 0.02:
                m.defects.append(Defect("off_prompt_colour", "color", 0.6,
                                        f"the prompt asks for {w}, but almost none of the image is {w}"))
        m.add("prompt_colour_share", float(np.mean(shares)))
    if m.features["sat_extreme_share"] > 0.2:
        m.defects.append(Defect("oversaturated", "color", min(1, m.features["sat_extreme_share"] * 2),
                                f"{m.features['sat_extreme_share']:.0%} of the image is at full saturation"))


# ------------------------------------------------------------------------------------------------- composition
def saliency(g: np.ndarray) -> np.ndarray:
    """Spectral-residual saliency (Hou & Zhang 2007), computed here with numpy."""
    small = cv2.resize(g, (64, 64), interpolation=cv2.INTER_AREA)
    f = np.fft.fft2(small)
    logamp = np.log(np.abs(f) + 1e-6)
    phase = np.angle(f)
    resid = logamp - cv2.blur(logamp, (3, 3))
    s = np.abs(np.fft.ifft2(np.exp(resid + 1j * phase))) ** 2
    s = cv2.GaussianBlur(s.astype(np.float32), (0, 0), 2.5)
    s = cv2.resize(s, (g.shape[1], g.shape[0]))
    return s / (s.max() + 1e-9)


def composition(a: np.ndarray, m: Measured):
    g = gray(a)
    h, w = g.shape
    s = saliency(g)
    ys, xs = np.mgrid[0:h, 0:w]
    tot = s.sum() + 1e-9
    cx, cy = (s * xs).sum() / tot / w, (s * ys).sum() / tot / h
    thirds = [(x, y) for x in (1 / 3, 2 / 3, 0.5) for y in (1 / 3, 2 / 3, 0.5)]
    m.add("subject_to_thirds", float(min(np.hypot(cx - x, cy - y) for x, y in thirds)), "heuristic")
    m.add("saliency_spread", float((s > 0.5).mean()), "heuristic")
    border = np.concatenate([s[:3].ravel(), s[-3:].ravel(), s[:, :3].ravel(), s[:, -3:].ravel()])
    m.add("subject_at_border", float((border > 0.6).mean()), "heuristic")
    # horizon / verticals tilt from long straight lines
    edges = cv2.Canny(g.astype(np.uint8), 60, 160)
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 40, minLineLength=max(20, w // 5), maxLineGap=4)
    tilts = []
    segs = []
    if lines is not None:
        for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4)[:, :4].astype(float):
            ang = np.degrees(np.arctan2(y2 - y1, x2 - x1)) % 180
            segs.append((x1, y1, x2, y2, ang))
            for ref in (0, 90, 180):
                if abs(ang - ref) < 8:
                    tilts.append(abs(ang - ref))
    m.add("long_lines", float(len(segs)))
    m.add("near_level_tilt_deg", float(np.median(tilts)) if tilts else 0.0, "heuristic")
    if m.features["subject_at_border"] > 0.35:
        m.defects.append(Defect("subject_cut_off", "composition", min(1, m.features["subject_at_border"]),
                                "the main subject runs off the edge of the frame"))
    return segs


# ----------------------------------------------------------------------------------------- depth and perspective
def perspective(a: np.ndarray, segs, m: Measured):
    """Heuristic: in a real perspective view, the non-horizontal, non-vertical long lines meet near a few vanishing
    points. Many scattered intersections = inconsistent perspective."""
    g = gray(a)
    h, w = g.shape
    obl = [s for s in segs if 12 < s[4] < 78 or 102 < s[4] < 168]
    m.add("oblique_lines", float(len(obl)), "heuristic")
    if len(obl) >= 3:
        pts = []
        for i in range(len(obl)):
            for j in range(i + 1, len(obl)):
                x1, y1, x2, y2, _ = obl[i]
                x3, y3, x4, y4, _ = obl[j]
                d = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
                if abs(d) < 1e-6:
                    continue
                px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / d
                py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / d
                if -2 * w < px < 3 * w and -2 * h < py < 3 * h:
                    pts.append((px / w, py / h))
        if len(pts) >= 3:
            p = np.array(pts)
            med = np.median(p, 0)
            m.add("vanishing_spread", float(np.median(np.linalg.norm(p - med, axis=1))), "heuristic")
    # depth cue: does sharpness change across the frame (depth of field / aerial perspective) or is it uniform
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    bands = [lap[i * h // 4:(i + 1) * h // 4].mean() for i in range(4)]
    m.add("depth_sharpness_range", float((max(bands) - min(bands)) / (np.mean(bands) + 1e-6)), "heuristic")


# ---------------------------------------------------------------------------------------- generation artifacts
def artifacts(a: np.ndarray, m: Measured):
    g = gray(a)
    h, w = g.shape
    # checkerboard / grid: energy at exact periodic peaks (upsampling artifacts) vs their neighbourhood
    f = np.abs(np.fft.fftshift(np.fft.fft2(g - g.mean())))
    peaks = []
    for period in (2, 4, 8, 16):
        for (dy, dx) in ((0, w // period), (h // period, 0), (h // period, w // period)):
            y, x = h // 2 + dy, w // 2 + dx
            if 1 <= y < h - 1 and 1 <= x < w - 1 and (dy or dx):
                ring = f[y - 2:y + 3, x - 2:x + 3].copy()
                c = ring[2, 2]
                ring[2, 2] = 0
                peaks.append(c / (ring.sum() / 24 + 1e-6))
    m.add("grid_peak_ratio", float(np.max(peaks)) if peaks else 1.0)
    # banding: long runs of identical values in smooth gradients
    dif = np.abs(np.diff(g, axis=1))
    smooth = cv2.GaussianBlur(g, (0, 0), 2)
    grad = np.abs(np.diff(smooth, axis=1))
    band = ((dif == 0) & (grad > 0.3) & (grad < 2.0)).mean()
    m.add("banding", float(band))
    # blotches: 16x16 tiles whose colour statistics are far from every neighbour (smears, melted patches)
    t = max(8, min(h, w) // 12)
    lab = cv2.cvtColor(a, cv2.COLOR_RGB2LAB).astype(np.float32)
    gh, gw = h // t, w // t
    stats = np.zeros((gh, gw, 6), np.float32)
    for i in range(gh):
        for j in range(gw):
            tile = lab[i * t:(i + 1) * t, j * t:(j + 1) * t].reshape(-1, 3)
            stats[i, j, :3] = tile.mean(0)
            stats[i, j, 3:] = tile.std(0)
    odd = np.zeros((gh, gw), np.float32)
    for i in range(gh):
        for j in range(gw):
            nb = [stats[y, x] for y in range(max(0, i - 1), min(gh, i + 2)) for x in range(max(0, j - 1), min(gw, j + 2))
                  if (y, x) != (i, j)]
            if nb:
                d = np.linalg.norm(np.array(nb) - stats[i, j], axis=1)
                odd[i, j] = d.min()
    thr = max(18.0, float(np.percentile(odd, 97)))
    hot = np.argwhere(odd >= thr)
    m.add("blotch_tiles", float(len(hot) / max(1, gh * gw)))
    m.add("blotch_max", float(odd.max()))
    for (i, j) in hot[:4]:
        if odd[i, j] >= 26:
            m.defects.append(Defect("artifact_blotch", "artifacts", min(1, odd[i, j] / 60),
                                    "a patch that doesn't match anything around it (smear or melted detail)",
                                    (j * t / w, i * t / h, (j + 1) * t / w, (i + 1) * t / h)))
    # repeated tiles (copy-paste texture): normalized autocorrelation secondary peak
    gg = (g - g.mean()) / (g.std() + 1e-6)
    ac = np.real(np.fft.ifft2(np.abs(np.fft.fft2(gg)) ** 2)) / gg.size
    ac[0, 0] = 0
    ac[:3, :3] = ac[-3:, -3:] = ac[:3, -3:] = ac[-3:, :3] = 0
    m.add("repetition_peak", float(ac.max()))
    if m.features["grid_peak_ratio"] > 12:
        m.defects.append(Defect("grid_pattern", "artifacts", min(1, m.features["grid_peak_ratio"] / 40),
                                "a regular grid or checkerboard pattern from upsampling"))


# ------------------------------------------------------------------------------------------- environment detail
def environment(a: np.ndarray, m: Measured):
    """How much structured detail the background carries: edge density outside the most salient area."""
    g = gray(a)
    s = saliency(g)
    edges = cv2.Canny(g.astype(np.uint8), 50, 150) > 0
    bg = s < 0.35
    m.add("background_edge_density", float(edges[bg].mean()) if bg.any() else 0.0, "heuristic")
    m.add("edge_density", float(edges.mean()))


def measure_all(img: Image.Image, prompt: str = "") -> Measured:
    a = prep(img)
    m = Measured()
    texture(a, m)
    lighting(a, m)
    colour(a, m, prompt)
    segs = composition(a, m)
    perspective(a, segs, m)
    artifacts(a, m)
    environment(a, m)
    return m


def hue_name(rgb) -> str:
    h, l, s = colorsys.rgb_to_hls(*[c / 255 for c in rgb])
    if s < 0.15:
        return "grey"
    deg = h * 360
    return min(COLOUR_WORDS, key=lambda w: abs(((deg - COLOUR_WORDS[w]) + 180) % 360 - 180))
