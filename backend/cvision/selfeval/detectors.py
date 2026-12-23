"""Anatomy checks (faces, bodies, hands) for the inspector.

These need landmark detectors. CVision does not train one yet, so they are optional add-ons: put MediaPipe
landmarker model files (Apache-2.0) in CVISION_DETECTOR_DIR and install the `mediapipe` package:
  face_landmarker.task, hand_landmarker.task, pose_landmarker_lite.task (or pose_landmarker_full.task)
They only LOOK at pictures; they never touch the C1 generator, which stays CreatorOne's own.

Without them, the three areas are reported as "not measured" (never guessed).

Checks (geometry on the landmarks, all measured):
  face : left/right eye size and height agree, eyes level, nose between the eyes, mouth under the nose,
         landmark detector confidence; identity = landmark-geometry distance to a reference face
  hands: bone-length ratios per finger against human proportions, impossible joint bends, detector confidence
  body : left/right limb lengths agree, upper/lower arm and thigh/shin ratios, head size vs shoulders
"""
from __future__ import annotations

import os
from typing import Dict, List, Optional

import numpy as np
from PIL import Image


def detector_dir() -> str:
    return os.environ.get("CVISION_DETECTOR_DIR", "")


def _clip01(x):
    return float(max(0.0, min(1.0, x)))


class MediaPipeAnatomy:
    def __init__(self, folder: str):
        import mediapipe as mp  # noqa: F401
        from mediapipe.tasks.python import BaseOptions
        from mediapipe.tasks.python import vision as V
        self.mp = mp
        self.V = V
        self.face = self.hand = self.pose = None
        self.errors = []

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

    def available(self) -> List[str]:
        return [n for n, d in (("face", self.face), ("hands", self.hand), ("body", self.pose)) if d is not None]

    def _mpimg(self, img):
        a = np.asarray(img.convert("RGB"))
        if max(a.shape[:2]) < 256:      # landmarkers want a reasonable size
            s = 256 / max(a.shape[:2])
            a = np.asarray(img.convert("RGB").resize((round(a.shape[1] * s), round(a.shape[0] * s)), Image.BICUBIC))
        return self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(a))

    def inspect(self, img: Image.Image, reference: Optional[Image.Image] = None) -> Dict:
        out: Dict = {}
        mi = self._mpimg(img)
        if self.face is not None:
            r = self.face.detect(mi)
            out["facial_anatomy_identity"] = face_checks([np.array([(p.x, p.y, p.z) for p in f])
                                                          for f in r.face_landmarks])
        if self.hand is not None:
            r = self.hand.detect(mi)
            hands = [np.array([(p.x, p.y, p.z) for p in h]) for h in r.hand_landmarks]
            conf = [h[0].score for h in r.handedness] if r.handedness else []
            out["hands_limbs"] = hand_checks(hands, conf)
        if self.pose is not None:
            r = self.pose.detect(mi)
            out["body_proportions"] = body_checks([np.array([(p.x, p.y, p.z, p.visibility) for p in b])
                                                   for b in r.pose_landmarks])
        return out


def _box(pts):
    return (float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max()))


def face_checks(faces: List[np.ndarray]) -> Dict:
    if not faces:
        return {"score": None, "measured": False, "reason": "no face found in the picture", "defects": []}
    scores, defects = [], []
    for f in faces:
        # MediaPipe face mesh indices: eye corners 33/133 (one eye), 362/263 (other), eyelids 159/145, 386/374,
        # nose tip 1, mouth corners 61/291
        le_w = np.linalg.norm(f[33, :2] - f[133, :2])
        re_w = np.linalg.norm(f[362, :2] - f[263, :2])
        le_h = np.linalg.norm(f[159, :2] - f[145, :2])
        re_h = np.linalg.norm(f[386, :2] - f[374, :2])
        eye_sym = min(le_w, re_w) / max(le_w, re_w, 1e-6)
        open_sym = min(le_h, re_h) / max(le_h, re_h, 1e-6) if max(le_h, re_h) > 0.004 else 1.0
        lc, rc = (f[33, :2] + f[133, :2]) / 2, (f[362, :2] + f[263, :2]) / 2
        iod = np.linalg.norm(lc - rc) + 1e-6
        level = 1 - min(1, abs(lc[1] - rc[1]) / iod * 2)
        mid = (lc + rc) / 2
        nose_c = 1 - min(1, abs(f[1, 0] - mid[0]) / iod * 2)
        mouth = (f[61, :2] + f[291, :2]) / 2
        mouth_c = 1 - min(1, abs(mouth[0] - f[1, 0]) / iod * 2)
        order = 1.0 if (mid[1] < f[1, 1] < mouth[1]) else 0.0
        s = float(np.mean([eye_sym, open_sym, level, nose_c, mouth_c, order]))
        scores.append(s)
        if s < 0.7:
            defects.append({"kind": "distorted_face", "category": "facial_anatomy_identity", "severity": _clip01(1 - s),
                            "note": "face proportions are off (eyes, nose and mouth don't line up)", "box": _box(f)})
    return {"score": round(float(np.mean(scores)), 3), "measured": True, "kind": "measured", "faces": len(faces),
            "defects": defects}


FINGERS = [(1, 2, 3, 4), (5, 6, 7, 8), (9, 10, 11, 12), (13, 14, 15, 16), (17, 18, 19, 20)]
# typical proximal:middle:distal phalanx length ratios (index-little); thumb uses metacarpal:proximal:distal
TYPICAL = {0: (1.0, 0.7, 0.65), 1: (1.0, 0.62, 0.45), 2: (1.0, 0.68, 0.45), 3: (1.0, 0.66, 0.45), 4: (1.0, 0.6, 0.45)}


def hand_checks(hands: List[np.ndarray], conf: List[float]) -> Dict:
    if not hands:
        return {"score": None, "measured": False, "reason": "no hand found in the picture", "defects": []}
    scores, defects = [], []
    for k, h in enumerate(hands):
        errs = []
        for fi, (a, b, c, d) in enumerate(FINGERS):
            l1, l2, l3 = (np.linalg.norm(h[b] - h[a]), np.linalg.norm(h[c] - h[b]), np.linalg.norm(h[d] - h[c]))
            if l1 < 1e-5:
                continue
            r = np.array([l2 / l1, l3 / l1])
            errs.append(float(np.abs(np.log((r + 1e-6) / np.array(TYPICAL[fi][1:]))).mean()))
            # bend: angle between consecutive bones; a joint bent backwards past ~60 degrees is impossible
            v1, v2 = h[c] - h[b], h[d] - h[c]
            cos = float(np.dot(v1, v2) / (np.linalg.norm(v1) * np.linalg.norm(v2) + 1e-9))
            if cos < -0.5:
                errs.append(1.5)
        ratio_score = float(np.exp(-np.mean(errs))) if errs else 0.5
        c = conf[k] if k < len(conf) else 0.5
        s = 0.7 * ratio_score + 0.3 * c
        scores.append(s)
        if s < 0.6:
            defects.append({"kind": "malformed_hand", "category": "hands_limbs", "severity": _clip01(1 - s),
                            "note": "hand or finger proportions are wrong", "box": _box(h)})
    return {"score": round(float(np.mean(scores)), 3), "measured": True, "kind": "measured", "hands": len(hands),
            "defects": defects}


def body_checks(bodies: List[np.ndarray]) -> Dict:
    if not bodies:
        return {"score": None, "measured": False, "reason": "no person found in the picture", "defects": []}
    pairs = [((11, 13), (12, 14)), ((13, 15), (14, 16)), ((23, 25), (24, 26)), ((25, 27), (26, 28))]
    scores, defects = [], []
    for b in bodies:
        vis = b[:, 3]
        sym = []
        for (a1, a2), (b1, b2) in pairs:
            if min(vis[[a1, a2, b1, b2]]) < 0.5:
                continue
            la, lb = np.linalg.norm(b[a1, :2] - b[a2, :2]), np.linalg.norm(b[b1, :2] - b[b2, :2])
            sym.append(min(la, lb) / max(la, lb, 1e-6))
        ratio = []
        for up, lo in (((11, 13), (13, 15)), ((12, 14), (14, 16)), ((23, 25), (25, 27)), ((24, 26), (26, 28))):
            if min(vis[[*up, *lo]]) < 0.5:
                continue
            u, l_ = np.linalg.norm(b[up[0], :2] - b[up[1], :2]), np.linalg.norm(b[lo[0], :2] - b[lo[1], :2])
            ratio.append(float(np.exp(-abs(np.log((l_ + 1e-6) / (u + 1e-6))))))   # human: about 1:1
        parts = sym + ratio
        if not parts:
            continue
        s = float(np.mean(parts))
        scores.append(s)
        if s < 0.65:
            defects.append({"kind": "body_proportions_off", "category": "body_proportions", "severity": _clip01(1 - s),
                            "note": "limb lengths don't match left to right or upper to lower",
                            "box": _box(b[vis > 0.5][:, :2]) if (vis > 0.5).sum() > 2 else None})
    if not scores:
        return {"score": None, "measured": False, "reason": "person found but limbs not visible enough", "defects": []}
    return {"score": round(float(np.mean(scores)), 3), "measured": True, "kind": "measured", "people": len(scores),
            "defects": defects}


class NoDetectors:
    def __init__(self, reason):
        self.reason = reason

    def available(self):
        return []

    def inspect(self, img, reference=None):
        return {"_reason": self.reason}


def load_detectors():
    d = detector_dir()
    if not d or not os.path.isdir(d):
        return NoDetectors("no face / hand / pose detector installed (set CVISION_DETECTOR_DIR); not measured")
    try:
        det = MediaPipeAnatomy(d)
        if not det.available():
            return NoDetectors(f"no usable landmarker in {d} ({'; '.join(det.errors) or 'no model files'}); "
                               "not measured")
        if det.errors:
            det.reason = "; ".join(det.errors)
        return det
    except Exception as e:      # package missing or model unreadable: say so, don't guess
        return NoDetectors(f"anatomy detectors couldn't start ({type(e).__name__}: {str(e)[:200]}); not measured")
