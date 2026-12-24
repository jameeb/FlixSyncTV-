"""Bring footage into VISTA's private record: real clips the video model was trained on, and what the models made. Only measurements are kept.

A film is either for learning or for testing, never both, and the split is the video model's own, so neither has seen the test films.
"""
import hashlib
import json
import os

import cv2
import numpy as np

from .measures import FPS, fit, measure, read

FAULTS = ("softening", "flicker", "stutter", "shaking", "melting", "shimmer")


def spoil(F, fault, much, rng):
    """Put a known fault into real frames, so VISTA can be tested on mistakes whose name is certain. much: 0 mild .. 1 strong"""
    F = [f.copy() for f in F]; n = len(F); h, w = F[0].shape[:2]; out = []
    if fault == "stutter":
        i, step = 0, int(2 + 2 * much)
        while len(out) < n: out += [F[i]] * step; i = min(n - 1, i + step)
        return out[:n]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); f0 = [[rng.normal(0, 1, (4, 7, 2)).astype(np.float32) for _ in range(2)] for _ in range(3)]; sp = rng.uniform(.8, 1.6, 3)
    for i, f in enumerate(F):
        if fault == "softening": k = (.5 + 1.3 * much) * (i + 1) / n * 1.6; f = cv2.GaussianBlur(f, (0, 0), max(k, .2))
        elif fault == "flicker": f = np.clip(f.astype(np.float32) * (1 + rng.normal(0, .025 + .07 * much)), 0, 255).astype(np.uint8)
        elif fault == "shaking": d = rng.normal(0, .8 + 2.4 * much, 2); f = cv2.warpAffine(f, np.float32([[1, 0, d[0]], [0, 1, d[1]]]), (w, h), borderMode=cv2.BORDER_REFLECT)
        elif fault == "melting":                                                # things slowly change shape while nothing pushes them
            t = i / FPS * 2 * np.pi; g = sum(np.sin(t * s * .45) * a + np.cos(t * s * .45) * b for (a, b), s in zip(f0, sp)) * (1.1 + 2.4 * much); g = cv2.resize(g.astype(np.float32), (w, h), interpolation=cv2.INTER_CUBIC); f = cv2.remap(f, xx + g[..., 0], yy + g[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        elif fault == "shimmer": z = cv2.GaussianBlur(rng.normal(0, 1, (h, w)).astype(np.float32), (0, 0), 1.); z *= (3 + 9 * much) / z.std(); f = np.clip(f + z[..., None], 0, 255).astype(np.uint8)
        else: raise ValueError(fault)
        out.append(f)
    return out


def seen(F, look):
    """What CLIP sees in the first, middle and last frame. look: frames -> (n, 512), or None to leave it out."""
    return None if look is None else np.asarray(look([F[0], F[len(F) // 2], F[-1]]), np.float32)


def cached(path):
    """One clip of the video model's own training cache."""
    z = np.load(path, allow_pickle=False); j, o = z["jpeg"], z["offsets"]; e = z["clip_img"].astype(np.float32) if "clip_img" in z.files else None; return (None if e is None else e / np.linalg.norm(e, axis=1, keepdims=True)), [fit(cv2.cvtColor(cv2.imdecode(j[o[i]:o[i + 1]], 1), cv2.COLOR_BGR2RGB)) for i in range(len(o) - 1)]


def _exam(sample, n):
    """Which faults a clip gets and how strong: spread evenly over all clips, different inside each film, the same every time. Films kept for the exam get every fault."""
    h = hashlib.sha256(sample.encode()).digest(); k = int.from_bytes(h[:4], "big"); return [(FAULTS[(k + j) % len(FAULTS)], h[8 + j] / 255) for j in range(n)]


def _spoiled(store, r, F, e, f, much, film, split, licence, fa):
    m, g = measure(spoil(F, f, much, np.random.RandomState(int(much * 1e6) + len(F))), True); store.clip(f"spoiled:{r['sample_id']}:{f}", "generated", film, split, m, r["media_type"], f"spoil:{f}:{much:.2f}", r["source_file"], licence, len(F) / FPS, g, e, fa)


def respoil(store, manifest, longest=40, licence="unverified", say=print):
    """Make the known-fault clips again for real clips already on record."""
    root = os.path.dirname(manifest); have = {c["id"]: c for c in store.clips()}; n = 0
    for r in (json.loads(l) for l in open(manifest, encoding="utf-8")):
        c = have.get("real:" + r["sample_id"])
        if not c: continue
        todo = [(f, u) for f, u in _exam(r["sample_id"], len(FAULTS) if c["split"] == "test" else 1) if f"spoiled:{r['sample_id']}:{f}" not in have]
        if not todo: continue
        e, F = cached(os.path.join(root, r["cache_file"])); a = max(0, (len(F) - longest) // 2); F = F[a:a + longest]
        for f, u in todo: _spoiled(store, r, F, e, f, u, c["film"], c["split"], licence, c["facts"]); n += 1
        if n % 100 < len(todo): say("made", n)
    return n


def real(store, manifest, per_film=16, longest=40, faults=True, licence="unverified", say=print, only=None):
    """manifest: the video model's data cache list. Reads each clip once; clips already on record are skipped."""
    root = os.path.dirname(manifest); R = [json.loads(l) for l in open(manifest, encoding="utf-8")]; films = {}
    for r in R:
        if r["frames"] >= 12: films.setdefault(r["project_id"], []).append(r)
    have = {c["id"] for c in store.clips()}; n = bad = 0
    for film in sorted(films):
        L = films[film]; L = [L[i] for i in np.unique(np.linspace(0, len(L) - 1, min(per_film, len(L))).astype(int))]; split = "test" if L[0]["dataset_split"] == "validation" else "learn"
        if only and split != only: continue
        for r in L:
            i = "real:" + r["sample_id"]
            if i in have: continue
            try:
                e, F = cached(os.path.join(root, r["cache_file"])); fa = dict(genre=r["genre"], pace=r["motion_bucket"], shot=round(r["end_sec"] - r["start_sec"], 2)); a = max(0, (len(F) - longest) // 2); F = F[a:a + longest]
                m, g = measure(F, True); store.clip(i, "reference", film, split, m, r["media_type"], "", r["source_file"], licence, len(F) / FPS, g, e, fa)
                if faults:
                    for f, much in _exam(r["sample_id"], len(FAULTS) if split == "test" else 1): _spoiled(store, r, F, e, f, much, film, split, licence, fa)
                n += 1
            except Exception as e: bad += 1; say(film, r["sample_id"], str(e)[:90])
        say(film, split, n)
    return dict(read=n, could_not=bad)


def made(store, path, engine, film, split, kind="", longest=40, every=None, look=None, role="generated"):
    """A video a model made, in pieces of five seconds. It enters as 'generated', whatever anyone thinks of it."""
    have = {c["id"] for c in store.clips()}; name = f"{'made' if engine else 'realfile'}:{os.path.basename(path)}:"
    if any(i.startswith(name) for i in have): return sum(i.startswith(name) for i in have)
    F = read(path); k = 0
    for a in range(0, len(F) - 11, every or longest):
        try: m, g = measure(F[a:a + longest], True); store.clip(f"{name}{a}", role, film, split, m, kind, engine, path, "own" if engine else "unverified", len(F[a:a + longest]) / FPS, g, seen(F[a:a + longest], look)); k += 1
        except ValueError: pass
    return k
