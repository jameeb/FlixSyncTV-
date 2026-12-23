"""Anatomy checks (faces, eyes, teeth, ears, hands, fingers, bodies) for the inspector. Phase 2.

These use landmark / segmentation models as JUDGES only. They never touch the C1 generator, which stays
CreatorOne's own. Put the MediaPipe model files (Apache-2.0) in CVISION_DETECTOR_DIR and install `mediapipe`:
  face_landmarker.task (478 points incl. irises), hand_landmarker.task, pose_landmarker_full.task (or _lite),
  selfie_multiclass_256x256.tflite (skin / hair / clothes mask, used to count fingers)
Without them the anatomy areas say "not measured" (never guessed).

What is measured (all geometry on the detector's points, or pixels inside the regions they find):
  face  : eye size and opening left vs right, irises the same size and looking the same way, eyes level,
          nose between the eyes, mouth under the nose, eyes-nose-mouth order, whole-face mirror symmetry
          (3D, pose-corrected), teeth (open mouth: a clean tooth row or dark mouth, not mush; heuristic),
          ears (from the body model's ear points: both at a sensible height and distance; when visible)
  identity: face-shape signature distance to a reference face (pose / scale / position removed)
  hands : finger bone length ratios against human proportions, impossible joint bends, fingers counted on the
          skin silhouette (more than 5 = extra fingers; heuristic), detector confidence
  body  : left/right limb lengths, upper/lower limb ratios, shoulder vs hip width, head size vs shoulders
Each face / hand / body gets a quality number 0-1 from fixed human-proportion formulas. With an anatomy
calibration (made from REAL pictures by `python -m cvision.selfeval.quality calibrate`), scores become
"as well-formed as X% of real faces / hands / bodies" instead.
"Expected but not found" (the prompt asks for a face / hands / a person and the detector finds none) is reported
as found = False so the benchmark can count it; the inspector scores it 0 for that area.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

import numpy as np
from PIL import Image


def detector_dir() -> str:
    return os.environ.get("CVISION_DETECTOR_DIR", "")


def _clip01(x):
    return float(max(0.0, min(1.0, x)))


# -------------------------------------------------------------------------------------------- what the prompt asks for
FACE_WORDS = r"\b(portrait|face|faces|man|woman|men|women|girl|boy|child|kid|person|people|actor|actress|selfie|" \
             r"close-?up|headshot|smiling|smile|laughing|old man|old woman|bride|king|queen|soldier|warrior|" \
             r"samurai|detective|astronaut|chef|doctor|teacher|student)\b"
HAND_WORDS = r"\b(hand|hands|holding|holds|fingers|finger|waving|wave|fist|palm|gripping|grips|pointing|" \
             r"clapping|praying|handshake|typing|playing (the )?(piano|guitar|violin))\b"
BODY_WORDS = r"\b(person|people|man|woman|girl|boy|figure|warrior|soldier|dancer|dancing|standing|walking|running|" \
             r"jumping|full body|full-body|athlete|samurai|knight|astronaut|crowd)\b"


def expectations(prompt: str) -> Dict[str, bool]:
    p = (prompt or "").lower()
    return {"face": bool(re.search(FACE_WORDS, p)), "hands": bool(re.search(HAND_WORDS, p)),
            "body": bool(re.search(BODY_WORDS, p))}


# ------------------------------------------------------------------------------------------------ face mesh indices
R_EYE = [33, 7, 163, 144, 145, 153, 154, 155, 133, 246, 161, 160, 159, 158, 157, 173]
L_EYE = [263, 249, 390, 373, 374, 380, 381, 382, 362, 466, 388, 387, 386, 385, 384, 398]
R_BROW = [46, 53, 52, 65, 55, 70, 63, 105, 66, 107]
L_BROW = [276, 283, 282, 295, 285, 300, 293, 334, 296, 336]
OVAL_R = [109, 67, 103, 54, 21, 162, 127, 234, 93, 132, 58, 172, 136, 150, 149, 176, 148]
OVAL_L = [338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377]
LIP_R = [61, 185, 40, 39, 37, 146, 91, 181, 84, 78, 95, 88, 178, 87, 191, 80, 81, 82]
LIP_L = [291, 409, 270, 269, 267, 375, 321, 405, 314, 308, 324, 318, 402, 317, 415, 310, 311, 312]
NOSE_R = [129, 98, 49, 48, 64]
NOSE_L = [358, 327, 279, 278, 294]
MIRROR_R = R_EYE + R_BROW + OVAL_R + LIP_R + NOSE_R
MIRROR_L = L_EYE + L_BROW + OVAL_L + LIP_L + NOSE_L
MIDLINE = [10, 152, 1, 4, 0, 17, 13, 14, 168, 6, 197, 195, 5, 2, 199, 175]
INNER_MOUTH = [78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308, 324, 318, 402, 317, 14, 87, 178, 88, 95]
SIGNATURE = sorted(set(MIRROR_R + MIRROR_L + MIDLINE))


def _procrustes_rms(X: np.ndarray, Y: np.ndarray) -> float:
    """RMS distance after the best rotation + translation of Y onto X (no scaling)."""
    Xc, Yc = X - X.mean(0), Y - Y.mean(0)
    U, _, Vt = np.linalg.svd(Yc.T @ Xc)
    d = np.sign(np.linalg.det(U @ Vt))
    D = np.diag([1, 1, d])
    R = U @ D @ Vt
    return float(np.sqrt(((Yc @ R - Xc) ** 2).sum(1).mean()))


def face_signature(f: np.ndarray) -> np.ndarray:
    """Pose / scale / position-free face shape: signature points centred, scaled to unit size."""
    P = f[SIGNATURE].astype(np.float64).copy()
    P -= P.mean(0)
    P /= np.sqrt((P ** 2).sum(1).mean()) + 1e-9
    return P


def signature_distance(a: np.ndarray, b: np.ndarray) -> float:
    return _procrustes_rms(a, b)


def mirror_residual(f: np.ndarray) -> float:
    """How far the face is from its own mirror image, in eye-distance units (0 = perfectly symmetric)."""
    idx = MIRROR_R + MIRROR_L + MIDLINE
    sw = MIRROR_L + MIRROR_R + MIDLINE
    X = f[idx].astype(np.float64)
    Y = f[sw].astype(np.float64) * np.array([-1.0, 1.0, 1.0])
    lc, rc = f[R_EYE].mean(0), f[L_EYE].mean(0)
    iod = np.linalg.norm((lc - rc)[:2]) + 1e-6
    return _procrustes_rms(X, Y) / iod


def _poly_mask(pts: np.ndarray, w: int, h: int) -> np.ndarray:
    import cv2
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.round(pts).astype(np.int32)], 1)
    return m.astype(bool)


def teeth_check(arr: np.ndarray, f: np.ndarray) -> Optional[Dict]:
    """Open mouth only. Inside the inner-lip outline real mouths show teeth (bright, low colour) and/or a dark
    cavity, with a clean edge between them. Generated mush is mid-grey, mottled and has no clean edge.
    Heuristic; returns None when the mouth is closed."""
    h, w = arr.shape[:2]
    lc, rc = f[R_EYE, :2].mean(0), f[L_EYE, :2].mean(0)
    iod = np.linalg.norm(lc - rc) + 1e-6
    gap = np.linalg.norm(f[13, :2] - f[14, :2])
    if gap / iod < 0.10:
        return None
    pts = f[INNER_MOUTH, :2] * np.array([w, h])
    mk = _poly_mask(pts, w, h)
    if mk.sum() < 12:
        return None
    px = arr[mk].astype(np.float32) / 255.0
    lum = px @ np.array([0.299, 0.587, 0.114])
    sat = px.max(1) - px.min(1)
    teeth = (lum > 0.55) & (sat < 0.30)
    dark = lum < 0.22
    clean = float((teeth | dark).mean())
    # mottling: local variance inside the mouth vs. its overall spread
    import cv2
    g = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255.0
    lap = np.abs(cv2.Laplacian(g, cv2.CV_32F))[mk]
    mottle = float(np.median(lap) / (lum.std() + 0.05))
    return {"mouth_open": round(float(gap / iod), 3), "teeth_or_cavity_share": round(clean, 3),
            "teeth_share": round(float(teeth.mean()), 3), "mottle": round(mottle, 3),
            "score": round(_clip01(0.75 * clean + 0.25 * (1 - min(1.0, mottle))), 3)}


def face_measures(f: np.ndarray, arr: Optional[np.ndarray] = None, pose: Optional[np.ndarray] = None) -> Dict:
    """All face numbers for one face (f = 478 x 3 normalised landmarks)."""
    le_w = np.linalg.norm(f[33, :2] - f[133, :2])
    re_w = np.linalg.norm(f[362, :2] - f[263, :2])
    le_h = np.linalg.norm(f[159, :2] - f[145, :2])
    re_h = np.linalg.norm(f[386, :2] - f[374, :2])
    lc, rc = (f[33, :2] + f[133, :2]) / 2, (f[362, :2] + f[263, :2]) / 2
    iod = np.linalg.norm(lc - rc) + 1e-6
    mid = (lc + rc) / 2
    mouth = (f[61, :2] + f[291, :2]) / 2
    m = {
        "eye_size_match": min(le_w, re_w) / max(le_w, re_w, 1e-6),
        "eye_open_match": (min(le_h, re_h) / max(le_h, re_h, 1e-6)) if max(le_h, re_h) / iod > 0.04 else 1.0,
        "eyes_level": 1 - min(1, abs(lc[1] - rc[1]) / iod * 2),
        "nose_centred": 1 - min(1, abs(f[1, 0] - mid[0]) / iod * 2),
        "mouth_centred": 1 - min(1, abs(mouth[0] - f[1, 0]) / iod * 2),
        "feature_order": 1.0 if (mid[1] < f[1, 1] < mouth[1]) else 0.0,
        "eye_spacing": float(iod / (np.linalg.norm(f[234, :2] - f[454, :2]) + 1e-6)),   # eye gap vs face width
    }
    if len(f) >= 478:
        # irises: 468 / 473 centres, ring points 469-472 / 474-477
        r_ir = np.linalg.norm(f[469:473, :2] - f[468, :2], axis=1).mean()
        l_ir = np.linalg.norm(f[474:478, :2] - f[473, :2], axis=1).mean()
        m["iris_size_match"] = min(r_ir, l_ir) / max(r_ir, l_ir, 1e-6)
        # gaze: iris position across each eye (0 = inner corner, 1 = outer corner); both eyes should agree
        def rel(c, a, b):
            v = b - a
            return float(np.dot(c - a, v) / (np.dot(v, v) + 1e-9))
        gr = rel(f[468, :2], f[133, :2], f[33, :2])
        gl = rel(f[473, :2], f[362, :2], f[263, :2])
        m["gaze_agree"] = 1 - min(1.0, abs((1 - gr) - gl) * 2.5)      # mirrored: inner/outer swap
        m["iris_in_eye"] = 1.0 if (0.05 < gr < 0.95 and 0.05 < gl < 0.95) else 0.0
    m["mirror_residual"] = mirror_residual(f)
    m["symmetry"] = float(np.exp(-m["mirror_residual"] / 0.12))
    eyes = [m["eye_size_match"], m["eye_open_match"], m.get("iris_size_match", 1.0), m.get("gaze_agree", 1.0),
            m.get("iris_in_eye", 1.0)]
    m["eyes_score"] = float(np.mean(eyes))
    if arr is not None:
        t = teeth_check(arr, f)
        if t:
            m["teeth"] = t
            m["teeth_score"] = t["score"]
    if pose is not None:
        e = ear_check(pose, f)
        if e:
            m["ears"] = e
            m["ears_score"] = e["score"]
    parts = [m["eyes_score"], m["eyes_level"], m["nose_centred"], m["mouth_centred"], m["feature_order"],
             m["symmetry"]] + [m[k] for k in ("teeth_score", "ears_score") if k in m]
    m["quality"] = float(np.mean(parts))
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating, int)) and not isinstance(v, bool) else v)
            for k, v in m.items()}


def ear_check(pose: np.ndarray, f: np.ndarray) -> Optional[Dict]:
    """Ears from the body model (points 7, 8; nose 0; eyes 2, 5). Needs both ears visible (frontal-ish head)."""
    vis = pose[:, 3]
    if vis[7] < 0.6 or vis[8] < 0.6 or vis[0] < 0.6:
        return None
    # the pose must belong to this face: nose points close
    if np.linalg.norm(pose[0, :2] - f[1, :2]) > 0.08:
        return None
    dl, dr = np.linalg.norm(pose[7, :2] - pose[0, :2]), np.linalg.norm(pose[8, :2] - pose[0, :2])
    yaw = abs(f[1, 0] - (f[234, 0] + f[454, 0]) / 2) / (abs(f[454, 0] - f[234, 0]) + 1e-6)
    dist_match = min(dl, dr) / max(dl, dr, 1e-6)
    expected = max(0.2, 1 - 2.2 * yaw)                 # turning the head makes one ear closer
    dist_ok = 1 - min(1.0, max(0.0, expected - dist_match) / max(expected, 1e-3))
    eye_y = (pose[2, 1] + pose[5, 1]) / 2
    mouth_y = (f[13, 1] + f[14, 1]) / 2
    span = max(mouth_y - eye_y, 1e-3)
    h_ok = [1 - min(1.0, max(0.0, (eye_y - span * 0.8) - e[1], e[1] - (mouth_y + span * 0.4)) / span)
            for e in (pose[7, :2], pose[8, :2])]
    return {"distance_match": round(float(dist_match), 3), "height_ok": round(float(np.mean(h_ok)), 3),
            "score": round(float(0.5 * dist_ok + 0.5 * np.mean(h_ok)), 3)}


FINGERS = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)]
TYPICAL = {0: (1.0, 0.7, 0.65), 1: (1.0, 0.62, 0.45), 2: (1.0, 0.68, 0.45), 3: (1.0, 0.66, 0.45), 4: (1.0, 0.6, 0.45)}


def count_fingers(skin: np.ndarray, hand: np.ndarray) -> Optional[Dict]:
    """Fingers on the skin mask around one detected hand. Circles around the palm centre (1.3-2.3 palm radii) cross
    each finger once; the crossing toward the wrist is the arm and is dropped. The count seen on most circles at
    its upper end is reported. Heuristic: curled fingers hide, touching fingers merge, so only "more than 5"
    is treated as a defect (extra fingers)."""
    h, w = skin.shape
    pts = hand[:, :2] * np.array([w, h])
    palm = pts[[0, 5, 9, 13, 17]]
    pc = palm.mean(0)
    pr = float(np.linalg.norm(palm - pc, axis=1).mean())
    if pr < 4:
        return None
    wrist_ang = np.arctan2(pts[0, 1] - pc[1], pts[0, 0] - pc[0])
    ang = np.linspace(-np.pi, np.pi, 360, endpoint=False)
    counts = []
    for k in (1.3, 1.5, 1.7, 1.9, 2.1, 2.3):
        r = k * pr
        xs, ys = np.round(pc[0] + r * np.cos(ang)).astype(int), np.round(pc[1] + r * np.sin(ang)).astype(int)
        inside = (xs >= 0) & (xs < w) & (ys >= 0) & (ys < h)
        on = np.zeros(360, bool)
        on[inside] = skin[ys[inside], xs[inside]]
        if on.all() or not on.any():
            continue
        start = int(np.argmin(on))                 # rotate so the sequence starts off-skin
        seq = np.roll(on, -start)
        angs = np.roll(ang, -start)
        runs, i = [], 0
        while i < 360:
            if seq[i]:
                j = i
                while j < 360 and seq[j]:
                    j += 1
                if j - i >= 3:
                    runs.append(float(np.angle(np.exp(1j * angs[(i + j - 1) // 2]))))
                i = j
            else:
                i += 1
        n = sum(1 for a_ in runs if abs(np.angle(np.exp(1j * (a_ - wrist_ang)))) > np.radians(35))
        counts.append(n)
    if not counts:
        return None
    c = sorted(counts)
    seen = c[-2] if len(c) >= 2 else c[-1]
    return {"fingers_seen": int(seen) if seen > 0 else None, "per_circle": counts}


def hand_measures(h: np.ndarray, conf: float, skin: Optional[np.ndarray] = None) -> Dict:
    errs, bends = [], 0
    for fi, (a, b, c, d) in enumerate(FINGERS):
        l1, l2, l3 = (np.linalg.norm(h[b] - h[a]), np.linalg.norm(h[c] - h[b]), np.linalg.norm(h[d] - h[c]))
        if l1 < 1e-5:
            continue
        r = np.array([l2 / l1, l3 / l1])
        errs.append(float(np.abs(np.log((r + 1e-6) / np.array(TYPICAL[fi][1:]))).mean()))
        v1, v2 = h[c] - h[b], h[d] - h[c]
        cos = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9))
        if cos < -0.5:
            bends += 1
    ratio = float(np.exp(-np.mean(errs))) if errs else 0.5
    m = {"bone_ratio": ratio, "impossible_bends": bends, "confidence": float(conf)}
    fc = count_fingers(skin, h) if skin is not None else None
    if fc:
        m["fingers_seen"] = fc["fingers_seen"]
        m["finger_count_ok"] = None if fc["fingers_seen"] is None else (0.0 if fc["fingers_seen"] > 5 else 1.0)
    parts = [ratio, 1.0 - min(1.0, bends / 2), float(conf)]
    if m.get("finger_count_ok") is not None:
        parts.append(m["finger_count_ok"])
    m["quality"] = float(np.mean(parts))
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}


def body_measures(b: np.ndarray) -> Optional[Dict]:
    vis = b[:, 3]
    m: Dict = {}
    sym = []
    for (a1, a2), (b1, b2) in (((11, 13), (12, 14)), ((13, 15), (14, 16)), ((23, 25), (24, 26)), ((25, 27), (26, 28))):
        if min(vis[[a1, a2, b1, b2]]) < 0.5:
            continue
        la, lb = np.linalg.norm(b[a1, :2] - b[a2, :2]), np.linalg.norm(b[b1, :2] - b[b2, :2])
        sym.append(min(la, lb) / max(la, lb, 1e-6))
    ratio = []
    for up, lo in (((11, 13), (13, 15)), ((12, 14), (14, 16)), ((23, 25), (25, 27)), ((24, 26), (26, 28))):
        if min(vis[[*up, *lo]]) < 0.5:
            continue
        u, l_ = np.linalg.norm(b[up[0], :2] - b[up[1], :2]), np.linalg.norm(b[lo[0], :2] - b[lo[1], :2])
        ratio.append(float(np.exp(-abs(np.log((l_ + 1e-6) / (u + 1e-6))))))
    if sym:
        m["limb_symmetry"] = float(np.mean(sym))
    if ratio:
        m["limb_ratio"] = float(np.mean(ratio))
    if min(vis[[11, 12, 23, 24]]) >= 0.5:
        sw = np.linalg.norm(b[11, :2] - b[12, :2])
        hw = np.linalg.norm(b[23, :2] - b[24, :2])
        m["shoulder_hip"] = float(sw / (hw + 1e-6))
        # humans: shoulders ~1.1-1.6x hip width in 2D (frontal); score falls off outside
        m["shoulder_hip_ok"] = float(np.exp(-max(0.0, abs(np.log(m["shoulder_hip"] / 1.35)) - 0.25) / 0.3))
        if min(vis[[7, 8]]) >= 0.5:
            head = np.linalg.norm(b[7, :2] - b[8, :2])
            m["head_shoulder"] = float(head / (sw + 1e-6))
            # head (ear to ear) ~0.35-0.6 of shoulder width
            m["head_size_ok"] = float(np.exp(-max(0.0, abs(np.log(m["head_shoulder"] / 0.45)) - 0.3) / 0.3))
    parts = [m[k] for k in ("limb_symmetry", "limb_ratio", "shoulder_hip_ok", "head_size_ok") if k in m]
    if not parts:
        return None
    m["quality"] = float(np.mean(parts))
    m["box"] = _box(b[vis > 0.5][:, :2]) if (vis > 0.5).sum() > 2 else None
    return {k: (round(float(v), 4) if isinstance(v, (float, np.floating)) else v) for k, v in m.items()}


def _box(pts):
    return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))


def _pct(value: float, real: Optional[List[float]]) -> float:
    if not real:
        return value
    r = np.asarray(real)
    return float(np.searchsorted(r, value, side="right") / len(r))


class MediaPipeAnatomy:
    def __init__(self, folder: str, calibration: Optional[Dict] = None):
        import mediapipe as mp  # noqa: F401
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as V
        self.mp = mp
        self.V = V
        self.face = self.hand = self.pose = self.seg = None
        self.errors = []
        self.cal = calibration or {}

        def make(label, fn):
            try:
                return fn()
            except Exception as e:      # one detector failing doesn't stop the others; the reason is kept
                self.errors.append(f"{label}: {type(e).__name__}: {str(e)[:160]}")
                return None
        f = os.path.join(folder, "face_landmarker.task")
        if os.path.exists(f):
            self.face = make("face", lambda: V.FaceLandmarker.create_from_options(V.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=f), num_faces=4, output_face_blendshapes=False)))
        h = os.path.join(folder, "hand_landmarker.task")
        if os.path.exists(h):
            self.hand = make("hands", lambda: V.HandLandmarker.create_from_options(V.HandLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=h), num_hands=6, min_hand_detection_confidence=0.3)))
        for name in ("pose_landmarker_full.task", "pose_landmarker_lite.task"):
            p = os.path.join(folder, name)
            if os.path.exists(p):
                self.pose = make("body", lambda: V.PoseLandmarker.create_from_options(V.PoseLandmarkerOptions(
                    base_options=BaseOptions(model_asset_path=p), num_poses=4)))
                break
        s = os.path.join(folder, "selfie_multiclass_256x256.tflite")
        if os.path.exists(s):
            self.seg = make("skin mask", lambda: V.ImageSegmenter.create_from_options(V.ImageSegmenterOptions(
                base_options=BaseOptions(model_asset_path=s), output_category_mask=True)))

    def available(self) -> List[str]:
        return [n for n, d in (("face", self.face), ("hands", self.hand), ("body", self.pose)) if d is not None]

    def _prep(self, img):
        a = np.asarray(img.convert("RGB"))
        if max(a.shape[:2]) < 256:      # landmarkers want a reasonable size
            s = 256 / max(a.shape[:2])
            a = np.asarray(img.convert("RGB").resize((round(a.shape[1] * s), round(a.shape[0] * s)), Image.BICUBIC))
        a = np.ascontiguousarray(a)
        return a, self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=a)

    def raw(self, img: Image.Image) -> Dict:
        """Detector output for one picture: faces (478x3), hands (21x3 + confidence), bodies (33x4), skin mask."""
        arr, mi = self._prep(img)
        out = {"arr": arr, "faces": [], "hands": [], "hand_conf": [], "bodies": [], "skin": None}
        if self.face is not None:
            out["faces"] = [np.array([(p.x, p.y, p.z) for p in f]) for f in self.face.detect(mi).face_landmarks]
        if self.hand is not None:
            r = self.hand.detect(mi)
            out["hands"] = [np.array([(p.x, p.y, p.z) for p in h]) for h in r.hand_landmarks]
            out["hand_conf"] = [h[0].score for h in r.handedness] if r.handedness else []
            if out["hands"] and self.seg is not None:
                cm = np.squeeze(self.seg.segment(mi).category_mask.numpy_view())
                out["skin"] = (cm == 2) | (cm == 3)
        if self.pose is not None:
            out["bodies"] = [np.array([(p.x, p.y, p.z, p.visibility) for p in b])
                             for b in self.pose.detect(mi).pose_landmarks]
        return out

    def measure(self, img: Image.Image) -> Dict:
        r = self.raw(img)
        pose0 = r["bodies"][0] if r["bodies"] else None
        faces = []
        for f in r["faces"]:
            pose_f = None
            for b in r["bodies"]:
                if np.linalg.norm(b[0, :2] - f[1, :2]) < 0.08:
                    pose_f = b
            fm = face_measures(f, r["arr"], pose_f)
            fm["box"] = _box(f)
            fm["_signature"] = face_signature(f)
            faces.append(fm)
        hands = [dict(hand_measures(h, r["hand_conf"][k] if k < len(r["hand_conf"]) else 0.5, r["skin"]),
                      box=_box(h)) for k, h in enumerate(r["hands"])]
        bodies = [x for x in (body_measures(b) for b in r["bodies"]) if x]
        del pose0
        return {"faces": faces, "hands": hands, "bodies": bodies}

    def inspect(self, img: Image.Image, reference: Optional[Image.Image] = None, prompt: str = "") -> Dict:
        exp = expectations(prompt)
        ms = self.measure(img)
        cal = self.cal.get("anatomy", {})
        out: Dict = {}
        # ---- face
        if self.face is not None:
            fs = ms["faces"]
            if fs:
                q = [_pct(f["quality"], cal.get("face_quality")) for f in fs]
                defects = []
                for f, qq in zip(fs, q):
                    if qq < 0.15 or f["feature_order"] == 0:
                        defects.append({"kind": "distorted_face", "category": "facial_anatomy_identity",
                                        "severity": _clip01(0.9 - qq), "box": f["box"],
                                        "note": "face is malformed compared with real faces (eyes, nose, mouth "
                                                "or symmetry off)"})
                    if f.get("eyes_score", 1) < 0.6:
                        defects.append({"kind": "mismatched_eyes", "category": "facial_anatomy_identity",
                                        "severity": _clip01(1 - f["eyes_score"]), "box": f["box"],
                                        "note": "the two eyes don't match (size, opening or gaze)"})
                    if f.get("teeth_score") is not None and f["teeth_score"] < 0.4:
                        defects.append({"kind": "mushy_teeth", "category": "facial_anatomy_identity",
                                        "severity": 0.6, "box": f["box"], "note": "open mouth shows mush, not teeth"})
                sub = {k: round(float(np.mean([f[k] for f in fs if k in f])), 3)
                       for k in ("eyes_score", "symmetry", "teeth_score", "ears_score", "eyes_level", "nose_centred",
                                 "mouth_centred") if any(k in f for f in fs)}
                out["facial_anatomy_identity"] = {"score": round(float(np.mean(q)), 3), "measured": True,
                                                  "kind": "measured", "found": True, "faces": len(fs),
                                                  "expected": exp["face"], "parts": sub, "defects": defects,
                                                  "calibrated": bool(cal.get("face_quality"))}
                if reference is not None:
                    idn = self.identity(img, reference, ms=ms)
                    if idn is not None:
                        out["facial_anatomy_identity"]["identity"] = idn
            elif exp["face"]:
                out["facial_anatomy_identity"] = {"score": 0.0, "measured": True, "kind": "measured", "found": False,
                                                  "expected": True, "reason": "the prompt asks for a face; no face "
                                                  "found in the picture", "defects": [
                                                      {"kind": "face_missing", "category": "facial_anatomy_identity",
                                                       "severity": 0.6, "note": "a face was asked for but none is "
                                                       "recognisable"}]}
            else:
                out["facial_anatomy_identity"] = {"score": None, "measured": False, "found": False, "expected": False,
                                                  "reason": "no face in the picture (none asked for)", "defects": []}
        # ---- hands
        if self.hand is not None:
            hs = ms["hands"]
            if hs:
                q = [_pct(h["quality"], cal.get("hand_quality")) for h in hs]
                defects = []
                for h, qq in zip(hs, q):
                    if h.get("fingers_seen") and h["fingers_seen"] > 5:
                        defects.append({"kind": "extra_fingers", "category": "hands_limbs", "severity": 0.85,
                                        "box": h["box"], "note": f"{h['fingers_seen']} fingers counted on one hand"})
                    elif qq < 0.15:
                        defects.append({"kind": "malformed_hand", "category": "hands_limbs",
                                        "severity": _clip01(0.9 - qq), "box": h["box"],
                                        "note": "hand or finger proportions are wrong"})
                out["hands_limbs"] = {"score": round(float(np.mean(q)), 3), "measured": True, "kind": "measured",
                                      "found": True, "hands": len(hs), "expected": exp["hands"],
                                      "fingers_seen": [h.get("fingers_seen") for h in hs], "defects": defects,
                                      "calibrated": bool(cal.get("hand_quality"))}
            elif exp["hands"]:
                out["hands_limbs"] = {"score": 0.0, "measured": True, "kind": "measured", "found": False,
                                      "expected": True, "reason": "the prompt asks for hands; no hand found",
                                      "defects": [{"kind": "hands_missing", "category": "hands_limbs",
                                                   "severity": 0.6, "note": "hands were asked for but none is "
                                                   "recognisable"}]}
            else:
                out["hands_limbs"] = {"score": None, "measured": False, "found": False, "expected": False,
                                      "reason": "no hands in the picture (none asked for)", "defects": []}
        # ---- body
        if self.pose is not None:
            bs = ms["bodies"]
            if bs:
                q = [_pct(b["quality"], cal.get("body_quality")) for b in bs]
                defects = [{"kind": "body_proportions_off", "category": "body_proportions",
                            "severity": _clip01(0.9 - qq), "box": b.get("box"),
                            "note": "limb lengths / shoulder-hip / head size don't match human proportions"}
                           for b, qq in zip(bs, q) if qq < 0.15]
                out["body_proportions"] = {"score": round(float(np.mean(q)), 3), "measured": True,
                                           "kind": "measured", "found": True, "people": len(bs),
                                           "expected": exp["body"], "defects": defects,
                                           "calibrated": bool(cal.get("body_quality"))}
            elif exp["body"]:
                out["body_proportions"] = {"score": 0.0, "measured": True, "kind": "measured", "found": False,
                                           "expected": True, "reason": "the prompt asks for a person; no body found",
                                           "defects": [{"kind": "person_missing", "category": "body_proportions",
                                                        "severity": 0.5, "note": "a person was asked for but no "
                                                        "body is recognisable"}]}
            else:
                out["body_proportions"] = {"score": None, "measured": False, "found": False, "expected": False,
                                           "reason": "no person in the picture (none asked for)", "defects": []}
        out["_raw"] = {"faces": [{k: v for k, v in f.items() if not k.startswith("_")} for f in ms["faces"]],
                       "hands": ms["hands"], "bodies": ms["bodies"]}
        return out

    def identity(self, img: Image.Image, reference: Image.Image, ms: Optional[Dict] = None) -> Optional[Dict]:
        """Same face as the reference? Face-shape signature distance (pose, scale and position removed), scored
        against real same-face / different-face distances when calibrated."""
        ms = ms or self.measure(img)
        mr = self.measure(reference)
        if not ms["faces"] or not mr["faces"]:
            return {"measured": False, "reason": "no face in the " + ("picture" if not ms["faces"] else "reference")}
        ref = max(mr["faces"], key=lambda f: (f["box"][2] - f["box"][0]))["_signature"]
        d = min(signature_distance(ref, f["_signature"]) for f in ms["faces"])
        cal = self.cal.get("anatomy", {}).get("identity")
        if cal:
            same, diff = cal["same_median"], cal["different_median"]
            score = _clip01((diff - d) / max(diff - same, 1e-6))
        else:
            score = float(np.exp(-d / 0.08))
        return {"measured": True, "distance": round(float(d), 4), "score": round(score, 3),
                "calibrated": bool(cal)}


class NoDetectors:
    def __init__(self, reason):
        self.reason = reason
        self.errors = []

    def available(self):
        return []

    def inspect(self, img, reference=None, prompt=""):
        return {"_reason": self.reason}


def load_detectors(calibration: Optional[Dict] = None):
    d = detector_dir()
    if not d or not os.path.isdir(d):
        return NoDetectors("no face / hand / pose detector installed (set CVISION_DETECTOR_DIR); not measured")
    try:
        det = MediaPipeAnatomy(d, calibration)
        if not det.available():
            return NoDetectors(f"no usable landmarker in {d} ({'; '.join(det.errors) or 'no model files'}); "
                               "not measured")
        if det.errors:
            det.reason = "; ".join(det.errors)
        return det
    except Exception as e:      # package missing or model unreadable: say so, don't guess
        return NoDetectors(f"anatomy detectors couldn't start ({type(e).__name__}: {str(e)[:200]}); not measured")


# kept for older callers / tests
def face_checks(faces: List[np.ndarray]) -> Dict:
    if not faces:
        return {"score": None, "measured": False, "reason": "no face found in the picture", "defects": []}
    ms = [face_measures(f) for f in faces]
    return {"score": round(float(np.mean([m["quality"] for m in ms])), 3), "measured": True, "kind": "measured",
            "faces": len(faces), "defects": [{"kind": "distorted_face", "category": "facial_anatomy_identity",
                                              "severity": _clip01(1 - m["quality"]), "box": _box(f),
                                              "note": "face proportions are off"}
                                             for f, m in zip(faces, ms) if m["quality"] < 0.7]}


def hand_checks(hands: List[np.ndarray], conf: List[float]) -> Dict:
    if not hands:
        return {"score": None, "measured": False, "reason": "no hand found in the picture", "defects": []}
    ms = [hand_measures(h, conf[k] if k < len(conf) else 0.5) for k, h in enumerate(hands)]
    return {"score": round(float(np.mean([m["quality"] for m in ms])), 3), "measured": True, "kind": "measured",
            "hands": len(hands), "defects": [{"kind": "malformed_hand", "category": "hands_limbs",
                                              "severity": _clip01(1 - m["quality"]), "box": _box(h),
                                              "note": "hand or finger proportions are wrong"}
                                             for h, m in zip(hands, ms) if m["quality"] < 0.6]}


def body_checks(bodies: List[np.ndarray]) -> Dict:
    if not bodies:
        return {"score": None, "measured": False, "reason": "no person found in the picture", "defects": []}
    ms = [x for x in (body_measures(b) for b in bodies) if x]
    if not ms:
        return {"score": None, "measured": False, "reason": "person found but limbs not visible enough", "defects": []}
    return {"score": round(float(np.mean([m["quality"] for m in ms])), 3), "measured": True, "kind": "measured",
            "people": len(ms), "defects": [{"kind": "body_proportions_off", "category": "body_proportions",
                                            "severity": _clip01(1 - m["quality"]), "box": m.get("box"),
                                            "note": "limb lengths don't match"} for m in ms if m["quality"] < 0.65]}
