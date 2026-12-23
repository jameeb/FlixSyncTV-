"""Phase-2 picture measurements: photorealism, cinematic lighting, anime quality, object geometry, fine texture.

All pixel measurements, no learned weights except where noted. Each is turned into a score by comparing with REAL
pictures of the same kind (percentile, like calibration.py), so "0.7" means "closer to real pictures than ~70% of
real pictures are to their own middle". Domains:
  photo     : real photographs / film frames (owner cinematic set, 360 views, billboards)
  cinematic : real film frames only (owner cinematic set)
  anime     : real anime / manga frames (owner anime sets)

  python -m cvision.selfeval.quality calibrate --model MODELS/c1-v0.2-owner --owner OWNER_DIR \
      --detectors DETECTOR_DIR --out SELF_DIR/inspector/res128/quality_calibration.json

The same command also measures, on the real pictures, the anatomy numbers (face / hand / body quality, face
identity same-vs-different distances) and what the independent judges see, so those scores are real-referenced too.
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Dict, List, Optional

import numpy as np
from PIL import Image

DIRECTION_Q = {
    # photorealism
    "spectral_slope": "two", "grad_kurtosis": "two", "noise_floor": "two", "sat_p95": "two", "micro_contrast": "two",
    # cinematic lighting
    "key_fill_ratio": "two", "dynamic_range": "two", "highlight_rolloff": "higher", "shadow_detail": "two",
    "warm_cool_split": "two", "vignette": "two", "light_direction_strength": "two",
    # anime
    "line_sharpness": "two", "dark_line_share": "two", "flat_region_share": "two", "palette_error": "two",
    "edge_continuity": "two",
    # object geometry
    "straight_edge_share": "two", "contour_jitter": "lower", "closed_shapes": "two",
    # fine texture (band energies, relative)
    "band_fine": "two", "band_mid": "two", "band_coarse": "two", "texture_anisotropy": "two",
}
AREA_FEATURES = {
    "photorealism": ["spectral_slope", "grad_kurtosis", "noise_floor", "sat_p95", "micro_contrast"],
    "cinematic_lighting": ["key_fill_ratio", "dynamic_range", "highlight_rolloff", "shadow_detail",
                           "warm_cool_split", "vignette", "light_direction_strength"],
    "anime_quality": ["line_sharpness", "dark_line_share", "flat_region_share", "palette_error", "edge_continuity"],
    "object_geometry_px": ["straight_edge_share", "contour_jitter", "closed_shapes"],
    "fine_texture": ["band_fine", "band_mid", "band_coarse", "texture_anisotropy"],
}
AREA_DOMAIN = {"photorealism": "photo", "cinematic_lighting": "cinematic", "anime_quality": "anime",
               "object_geometry_px": "photo", "fine_texture": "photo"}
PLAIN_Q = {
    "spectral_slope": "natural fall-off of detail from coarse to fine", "grad_kurtosis": "edge statistics of a photo",
    "noise_floor": "camera-like grain", "sat_p95": "colour strength", "micro_contrast": "fine local contrast",
    "key_fill_ratio": "key-to-fill light ratio", "dynamic_range": "use of the tonal range",
    "highlight_rolloff": "smooth highlights (not clipped)", "shadow_detail": "detail inside the shadows",
    "warm_cool_split": "warm / cool colour separation", "vignette": "edge darkening",
    "light_direction_strength": "strength of one main light direction",
    "line_sharpness": "crisp line art", "dark_line_share": "ink lines on the edges", "flat_region_share":
    "clean flat colour areas", "palette_error": "limited, clean palette", "edge_continuity": "unbroken lines",
    "straight_edge_share": "straight edges where objects have them", "contour_jitter": "wobbly outlines",
    "closed_shapes": "objects with closed outlines", "band_fine": "finest detail", "band_mid": "mid detail",
    "band_coarse": "coarse structure", "texture_anisotropy": "texture direction",
}


def _arr(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGB"), dtype=np.float32) / 255.0


def _lum(a):
    return a @ np.array([0.299, 0.587, 0.114], np.float32)


def photo_features(a: np.ndarray) -> Dict[str, float]:
    import cv2
    g = _lum(a)
    h, w = g.shape
    F = np.abs(np.fft.fftshift(np.fft.fft2(g - g.mean()))) ** 2
    yy, xx = np.indices(F.shape)
    r = np.hypot(yy - h / 2, xx - w / 2).astype(int)
    rad = np.bincount(r.ravel(), F.ravel()) / np.maximum(np.bincount(r.ravel()), 1)
    ks = np.arange(2, min(h, w) // 2 - 2)
    slope = float(np.polyfit(np.log(ks), np.log(rad[ks] + 1e-9), 1)[0])
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    gm = np.hypot(gx, gy).ravel()
    kurt = float(((gm - gm.mean()) ** 4).mean() / (gm.var() ** 2 + 1e-9))
    hp = g - cv2.GaussianBlur(g, (0, 0), 1.0)
    noise = float(np.median(np.abs(hp)) * 1.4826)
    sat = a.max(2) - a.min(2)
    loc = cv2.GaussianBlur(g, (0, 0), 2.0)
    mc = float(np.median(np.abs(g - loc)))
    return {"spectral_slope": slope, "grad_kurtosis": float(np.log(kurt + 1e-6)), "noise_floor": noise,
            "sat_p95": float(np.percentile(sat, 95)), "micro_contrast": mc}


def lighting_features(a: np.ndarray) -> Dict[str, float]:
    import cv2
    g = _lum(a)
    h, w = g.shape
    p = np.percentile(g, [1, 10, 50, 90, 99])
    key_fill = float(np.log((p[3] + 0.02) / (p[1] + 0.02)))
    dyn = float(p[4] - p[0])
    near = (g > 0.97).mean()
    bright = (g > 0.85).mean()
    rolloff = float(1 - near / (bright + 1e-3)) if bright > 0.002 else 1.0
    dark = g < max(0.25, p[1] + 0.05)
    loc = np.abs(g - cv2.GaussianBlur(g, (0, 0), 1.5))
    shadow = float(loc[dark].mean() / (loc.mean() + 1e-4)) if dark.sum() > 20 else 1.0
    hi, lo = g >= p[3], g <= p[1]
    def warm(m):
        if m.sum() < 10:
            return 0.0
        px = a[m]
        return float((px[:, 0] - px[:, 2]).mean())
    split = warm(hi) - warm(lo)
    yy, xx = np.indices(g.shape)
    rr = np.hypot((yy - h / 2) / h, (xx - w / 2) / w)
    vig = float(g[rr < 0.2].mean() - g[rr > 0.45].mean())
    gx, gy = cv2.Sobel(cv2.GaussianBlur(g, (0, 0), 3), cv2.CV_32F, 1, 0), cv2.Sobel(
        cv2.GaussianBlur(g, (0, 0), 3), cv2.CV_32F, 0, 1)
    mag = np.hypot(gx, gy) + 1e-6
    direction = float(np.hypot((gx).sum(), (gy).sum()) / mag.sum())
    return {"key_fill_ratio": key_fill, "dynamic_range": dyn, "highlight_rolloff": rolloff,
            "shadow_detail": shadow, "warm_cool_split": float(split), "vignette": vig,
            "light_direction_strength": direction}


def anime_features(a: np.ndarray) -> Dict[str, float]:
    import cv2
    g = _lum(a)
    u8 = (g * 255).astype(np.uint8)
    edges = cv2.Canny(u8, 60, 140) > 0
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    gm = np.hypot(gx, gy)
    # crisp lines: gradient at edge pixels vs. gradient one pixel away (blurry edges spread the gradient)
    if edges.sum() > 20:
        dil = cv2.dilate(edges.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        ring = dil & ~edges
        sharp = float(gm[edges].mean() / (gm[ring].mean() + 1e-4))
        darker = cv2.erode(u8, np.ones((3, 3), np.uint8))
        dark_line = float((g[edges] < 0.35).mean() + 0.0 * darker.mean())
        n, lab, st, _ = cv2.connectedComponentsWithStats(edges.astype(np.uint8), 8)
        sizes = st[1:, cv2.CC_STAT_AREA]
        cont = float((sizes[sizes >= 15].sum()) / (sizes.sum() + 1e-6))
    else:
        sharp, dark_line, cont = 1.0, 0.0, 0.0
    loc_var = cv2.GaussianBlur(g * g, (0, 0), 1.5) - cv2.GaussianBlur(g, (0, 0), 1.5) ** 2
    flat = float((loc_var < 2e-4).mean())
    px = a.reshape(-1, 3)
    rng = np.random.default_rng(0)
    sample = px[rng.choice(len(px), min(2000, len(px)), replace=False)]
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 20, 1e-3)
    _, lab, cen = cv2.kmeans(sample.astype(np.float32), 12, None, crit, 2, cv2.KMEANS_PP_CENTERS)
    err = float(np.sqrt(((sample - cen[lab.ravel()]) ** 2).sum(1)).mean())
    return {"line_sharpness": sharp, "dark_line_share": dark_line, "flat_region_share": flat, "palette_error": err,
            "edge_continuity": cont}


def geometry_features(a: np.ndarray) -> Dict[str, float]:
    import cv2
    g = (_lum(a) * 255).astype(np.uint8)
    edges = cv2.Canny(g, 50, 130)
    ne = int((edges > 0).sum())
    lines = cv2.HoughLinesP(edges, 1, np.pi / 180, 18, minLineLength=10, maxLineGap=2)
    straight = 0.0
    if lines is not None and ne:
        straight = float(min(1.0, sum(np.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2 in np.asarray(lines).reshape(-1, 4).astype(np.float32)) / ne))
    cs, _ = cv2.findContours(edges, cv2.RETR_LIST, cv2.CHAIN_APPROX_NONE)
    jit, closed, total = [], 0, 0
    for c in cs:
        if len(c) < 20:
            continue
        total += 1
        p = c[:, 0].astype(np.float32)
        sm = cv2.GaussianBlur(p[None], (0, 0), 2.0)[0] if len(p) > 8 else p
        jit.append(float(np.linalg.norm(p - sm, axis=1).mean()))
        if np.linalg.norm(p[0] - p[-1]) < 3 and cv2.contourArea(c) > 30:
            closed += 1
    return {"straight_edge_share": straight, "contour_jitter": float(np.mean(jit)) if jit else 0.0,
            "closed_shapes": float(closed / total) if total else 0.0}


def texture_features(a: np.ndarray) -> Dict[str, float]:
    import cv2
    g = _lum(a)
    b1 = g - cv2.GaussianBlur(g, (0, 0), 0.8)
    b2 = cv2.GaussianBlur(g, (0, 0), 0.8) - cv2.GaussianBlur(g, (0, 0), 2.0)
    b3 = cv2.GaussianBlur(g, (0, 0), 2.0) - cv2.GaussianBlur(g, (0, 0), 5.0)
    e = np.array([np.mean(b1 ** 2), np.mean(b2 ** 2), np.mean(b3 ** 2)]) + 1e-9
    e = e / e.sum()
    gx, gy = cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)
    jxx, jyy, jxy = (gx * gx).mean(), (gy * gy).mean(), (gx * gy).mean()
    aniso = float(np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / (jxx + jyy + 1e-9))
    return {"band_fine": float(e[0]), "band_mid": float(e[1]), "band_coarse": float(e[2]),
            "texture_anisotropy": aniso}


def measure(img: Image.Image) -> Dict[str, float]:
    a = _arr(img)
    out = {}
    for fn in (photo_features, lighting_features, anime_features, geometry_features, texture_features):
        out.update(fn(a))
    return {k: float(v) for k, v in out.items()}


def _score(v, real, direction):
    from .calibration import score_feature
    return score_feature(v, real, direction)


def area_scores(feats: Dict[str, float], cal: Optional[Dict], areas=None) -> Dict[str, Dict]:
    """Per-area score vs the area's real-picture domain. Missing calibration -> not measured."""
    out = {}
    for area in (areas or AREA_FEATURES):
        dom = AREA_DOMAIN[area]
        real = ((cal or {}).get("domains", {}).get(dom) or {})
        got = {}
        for f in AREA_FEATURES[area]:
            if f in feats and real.get(f):
                got[f] = _score(feats[f], real[f], DIRECTION_Q[f])
        if not got:
            out[area] = {"score": None, "measured": False, "reason": f"no real-picture calibration for {dom}"}
            continue
        worst = min(got, key=got.get)
        out[area] = {"score": round(0.6 * float(np.mean(list(got.values()))) + 0.4 * got[worst], 3),
                     "measured": True, "kind": "measured", "domain": dom,
                     "features": {k: round(v, 3) for k, v in got.items()}, "weakest": PLAIN_Q.get(worst, worst)}
    return out


# ------------------------------------------------------------------------------------------------ calibration CLI
PHOTO_SETS = ("cinematic_dec22", "view360_dec22", "billboards_dec22", "kaiju_uploads_dec22")
CINE_SETS = ("cinematic_dec22",)


def shard_dirname(res: int) -> str:
    """Owner pictures come in 144 px crops ("shard") and 272 px crops ("shard272", same crops). Use the one at least
    as large as the model, so real pictures are never upscaled for calibration."""
    return "shard" if res <= 144 else "shard272"


def _load_set(owner_dir: str, names, res: int, limit: int, seed: int = 0):
    from ..c1model.data import load_shards
    sd = shard_dirname(res)
    paths = [os.path.join(owner_dir, n, sd) for n in names if os.path.isdir(os.path.join(owner_dir, n, sd))]
    if not paths:
        return [], []
    imgs, metas = load_shards(paths)
    idx = np.random.default_rng(seed).permutation(len(imgs))[:limit]
    return ([Image.fromarray(np.asarray(imgs[i])).resize((res, res), Image.BICUBIC) for i in idx],
            [metas[i] for i in idx])


def calibrate(owner_dir: str, res: int, detector_dir: Optional[str], limit: int = 600) -> Dict:
    anime_sets = sorted(n for n in os.listdir(owner_dir) if n.startswith("anime_"))
    doms = {"photo": PHOTO_SETS, "cinematic": CINE_SETS, "anime": tuple(anime_sets)}
    cal = {"domains": {}, "counts": {}, "resolution": res, "sets": {k: list(v) for k, v in doms.items()},
           "directions": DIRECTION_Q}
    pics_by_dom = {}
    for dom, names in doms.items():
        pics, _ = _load_set(owner_dir, names, res, limit)
        pics_by_dom[dom] = pics
        feats: Dict[str, List[float]] = {}
        for p in pics:
            for k, v in measure(p).items():
                feats.setdefault(k, []).append(v)
        cal["domains"][dom] = {k: sorted(v) for k, v in feats.items()}
        cal["counts"][dom] = len(pics)
    if detector_dir:
        os.environ["CVISION_DETECTOR_DIR"] = detector_dir
        from .detectors import load_detectors, signature_distance
        det = load_detectors()
        if det.available():
            fq, hq, bq, sigs, found = [], [], [], [], {"face": 0, "hands": 0, "body": 0}
            people, _ = _load_set(owner_dir, PHOTO_SETS + tuple(anime_sets), res, 2000, seed=1)
            for p in people:
                ms = det.measure(p)
                found["face"] += bool(ms["faces"])
                found["hands"] += bool(ms["hands"])
                found["body"] += bool(ms["bodies"])
                fq += [f["quality"] for f in ms["faces"]]
                hq += [h["quality"] for h in ms["hands"]]
                bq += [b["quality"] for b in ms["bodies"]]
                if ms["faces"]:
                    big = max(ms["faces"], key=lambda f: f["box"][2] - f["box"][0])
                    sigs.append((p, big["_signature"]))
            # identity: same face after a light change (flip-free: small resize + blur + jpeg) vs different faces
            same, diff = [], []
            import io
            for k, (p, s) in enumerate(sigs[:150]):
                buf = io.BytesIO()
                p.resize((res - 8, res - 8)).resize((res, res)).save(buf, "JPEG", quality=70)
                q = Image.open(io.BytesIO(buf.getvalue())).convert("RGB")
                mq = det.measure(q)
                if mq["faces"]:
                    same.append(min(signature_distance(s, f["_signature"]) for f in mq["faces"]))
                if k + 1 < len(sigs):
                    diff.append(signature_distance(s, sigs[(k + 7) % len(sigs)][1]))
            cal["anatomy"] = {"face_quality": sorted(fq), "hand_quality": sorted(hq), "body_quality": sorted(bq),
                              "real_found_rate": {k: round(v / max(len(people), 1), 3) for k, v in found.items()},
                              "real_pictures": len(people),
                              "identity": {"same_median": float(np.median(same)) if same else None,
                                           "different_median": float(np.median(diff)) if diff else None,
                                           "same_n": len(same), "different_n": len(diff)} if same and diff else None,
                              "note": "real owner-supplied pictures at the model's resolution, upscaled to 256 px "
                                      "for the detectors"}
            try:
                from .judges import Judges
                j = Judges(detector_dir)
                conf = [j.recognisability(p) for p in pics_by_dom["photo"][:300]]
                cal["judges"] = {"photo_recognisability": sorted(conf)}
            except Exception as e:          # judges optional
                cal["judges_error"] = str(e)[:200]
    return cal


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("calibrate")
    c.add_argument("--owner", required=True)
    c.add_argument("--res", type=int, default=128)
    c.add_argument("--detectors", default=None)
    c.add_argument("--limit", type=int, default=600)
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    cal = calibrate(a.owner, a.res, a.detectors, a.limit)
    json.dump(cal, open(a.out, "w"))
    print(json.dumps({"counts": cal["counts"], "anatomy": {k: (v if not isinstance(v, list) else len(v))
                                                           for k, v in (cal.get("anatomy") or {}).items()}}, indent=1))


if __name__ == "__main__":
    main()
