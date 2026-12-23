"""Stand-ins for models that are not on this machine, built from what always is: OpenCV's own face finder and the CLIP model.

They are weaker than the full models and say so: `models.status()` lists which part runs on which. Nothing here downloads.
  detector   OpenCV face finder (front and side) -> the person's upper body. Finds people only, and only with a visible face.
  captioner  CLIP picks from fixed lists (place, action, framing, light). It can only say what is in the lists.
  text       CLIP's text side.
  dino       clothing and hair colours beside CLIP, for telling people apart.
"""
import cv2
import numpy as np

PLACES = ["an office", "a design studio", "a film production office", "a street", "a city", "a stadium", "a forest", "a house", "a stage", "a hallway", "a plaza", "a beach", "a kitchen", "a car", "space"]
ACTIONS = ["writing in a notebook", "drawing sketches on paper", "talking to the camera", "holding a tablet", "typing on a computer", "walking", "running", "fighting", "eating", "standing still"]
FRAMING = ["a close-up of a face", "a medium shot of a person from the waist up", "a wide shot of a whole place"]
LIGHT = ["daylight", "night", "indoor lamps", "sunset"]
_cv = {}


def _cascades():
    if not hasattr(cv2, "CascadeClassifier"): raise RuntimeError("this OpenCV has no face finder: use opencv-python-headless below 5, or the full person detector")
    if "front" not in _cv:
        _cv["front"] = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_alt2.xml")
        _cv["side"] = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    return _cv


def faces(im):
    """-> [(x, y, w, h, score 0..1)], overlapping finds merged, best first."""
    g = cv2.equalizeHist(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY)); c = _cascades(); lo = max(16, int(min(g.shape) * .06)); found = []
    for name, flip in (("front", 0), ("side", 0), ("side", 1)):
        a = cv2.flip(g, 1) if flip else g
        r, _, w = c[name].detectMultiScale3(a, 1.1, 5, minSize=(lo, lo), outputRejectLevels=True)
        for (x, y, bw, bh), s in zip(r, np.ravel(w)):
            found.append((g.shape[1] - x - bw if flip else x, y, bw, bh, float(1 / (1 + np.exp(-(s - 1.5))))))
    out = []
    for f in sorted(found, key=lambda f: -f[4]):
        if all(abs(f[0] + f[2] / 2 - o[0] - o[2] / 2) > .5 * max(f[2], o[2]) or abs(f[1] + f[3] / 2 - o[1] - o[3] / 2) > .5 * max(f[3], o[3]) for o in out): out.append(f)
    return out


def detect(images, cfg):
    res = []
    for im in images:
        H, W = im.shape[:2]; b, s = [], []
        for x, y, w, h, p in faces(im):
            if p >= cfg.detect_min_score: b.append([max(0, x - .9 * w), max(0, y - .35 * h), min(W, x + 1.9 * w), min(H, y + 3.2 * h)]); s.append(p)
        res.append((np.array(b, np.float32).reshape(-1, 4), np.array(s, np.float32), ["person"] * len(b)))
    return res


def look(images, clip):
    """clip: normalised CLIP vectors of the same crops."""
    out = []
    for im, c in zip(images, clip):
        h = cv2.cvtColor(cv2.resize(im, (48, 72), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2HSV); f = []
        for a, b in ((0, 14), (34, 72)):                                            # hair, clothes
            H = cv2.calcHist([h[a:b]], [0, 1, 2], None, [8, 3, 4], [0, 180, 0, 256, 0, 256]); H = cv2.GaussianBlur(H.reshape(8, 12), (3, 3), 0).ravel(); f.append(np.sqrt(H / max(H.sum(), 1e-6)))
        f = np.concatenate(f) / np.sqrt(2); out.append(np.concatenate([c * np.sqrt(.4), f * np.sqrt(.6)]))
    return np.array(out, np.float32)


def caption(images, cfg, embed_images, embed_texts, prompt=None):
    if "bank" not in _cv:
        _cv["bank"] = {k: embed_texts(["a photo of " + x if k != "act" else "a photo of a person " + x for x in v], cfg) for k, v in (("place", PLACES), ("act", ACTIONS), ("frame", FRAMING), ("light", LIGHT))}
    B, E = _cv["bank"], embed_images(images, cfg); out = []
    for im, e in zip(images, E):
        def pick(k, names):
            p = np.exp(100 * (B[k] @ e)); p /= p.sum(); i = int(p.argmax()); return names[i], float(p[i])
        who = len(faces(im)); fr, _ = pick("frame", FRAMING); pl, pp = pick("place", PLACES); ac, pa = pick("act", ACTIONS); li, pl2 = pick("light", LIGHT); w = [fr]
        if who or "wide" not in fr:
            if pa > .4: w = [fr.replace("a person", "a person " + ac) if "a person" in fr else fr + ", " + ac]
        if pp > .4: w.append("in " + pl)
        if pl2 > .5: w.append(li)
        out.append(", ".join(w))
    return out
