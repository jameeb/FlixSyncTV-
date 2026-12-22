"""Turn the project owner's own video material (films, anime, cinematography references) into a C1 training shard.

Runs where the files are (his laptop or any machine with the folder): ffmpeg samples frames, letterbox bars are
cut off, near-duplicate frames are dropped, and only sharp, well-exposed frames are kept. Each frame gets a
provenance record: the file it came from, the timestamp, who supplied it and how it was obtained.

  python -m cvision.c1model.build_dataset_frames OUT_DIR --inputs "D:/Training materials" --style cinematic \\
      --supplied-by "Jamee" --obtained "Google Drive folder 'Training materials'" [--every 2.0] [--captions captions.csv]

captions.csv (optional): file name, caption text, visible credit (e.g. a signature or copyright line).
Requires ffmpeg on PATH. Writes images.npy, meta.jsonl, manifest.json.
"""
import argparse
import csv
import hashlib
import json
import math
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image

from .build_dataset_commons import quality
from .data import STORE, manifest

VIDEO_EXT = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp"}


def ahash(arr):
    g = np.asarray(Image.fromarray(arr).convert("L").resize((16, 16), Image.BILINEAR), dtype=np.float32)
    return (g > g.mean()).flatten()


def strip_bars(img: Image.Image) -> Image.Image:
    a = np.asarray(img.convert("L"), dtype=np.float32)
    rows = np.where(a.mean(1) > 18)[0]
    cols = np.where(a.mean(0) > 18)[0]
    if len(rows) < 32 or len(cols) < 32:
        return img
    return img.crop((int(cols[0]), int(rows[0]), int(cols[-1]) + 1, int(rows[-1]) + 1))


def square(img: Image.Image) -> np.ndarray:
    w, h = img.size
    s = min(w, h)
    img = img.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
    return np.asarray(img.convert("RGB").resize((STORE, STORE), Image.BICUBIC), dtype=np.uint8)


def crops(img: Image.Image):
    """Tall or wide stills (phone wallpapers, posters) give several overlapping square crops instead of one."""
    w, h = img.size
    s = min(w, h)
    n = max(2, math.ceil(max(w, h) / s * 1.3)) if max(w, h) > 1.25 * s else 1
    out = []
    for k in range(n):
        off = 0 if n == 1 else int(k * (max(w, h) - s) / (n - 1))
        box = (0, off, s, off + s) if h > w else (off, 0, off + s, s)
        out.append((k, img.crop(box)))
    return out


def frames_from_video(path, every, tmp):
    for f in os.listdir(tmp):
        os.remove(os.path.join(tmp, f))
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"fps=1/{every},scale=-2:360",
                    "-q:v", "3", os.path.join(tmp, "f_%06d.jpg")], check=True)
    for name in sorted(os.listdir(tmp)):
        idx = int(name[2:8])
        yield (idx - 1) * every, Image.open(os.path.join(tmp, name)).convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--inputs", nargs="+", required=True, help="folders or files")
    ap.add_argument("--style", required=True, help="C1 style for these frames, e.g. cinematic, anime, manga")
    ap.add_argument("--supplied-by", required=True)
    ap.add_argument("--obtained", required=True, help="how the material was obtained, recorded per frame")
    ap.add_argument("--every", type=float, default=2.0, help="seconds between sampled frames")
    ap.add_argument("--captions", help="CSV: file name, caption")
    ap.add_argument("--min-sharpness", type=float, default=60.0)
    ap.add_argument("--min-contrast", type=float, default=28.0)
    ap.add_argument("--keep-similar", action="store_true", help="keep look-alike images (e.g. signs that differ only in their words)")
    ap.add_argument("--min-brightness", type=float, default=20.0, help="lower it for low-key film frames")
    ap.add_argument("--max-per-file", type=int, default=3000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    caps, credits = {}, {}
    if a.captions:
        for row in csv.reader(open(a.captions, encoding="utf-8")):
            if len(row) >= 2:
                caps[row[0].strip()] = row[1].strip()
            if len(row) >= 3 and row[2].strip():
                credits[row[0].strip()] = row[2].strip()
    files = []
    for p in a.inputs:
        if os.path.isdir(p):
            files += [os.path.join(p, f) for f in sorted(os.listdir(p))
                      if os.path.splitext(f)[1].lower() in VIDEO_EXT | IMAGE_EXT]
        else:
            files.append(p)
    imgs, metas, hashes = [], [], []
    stats = {"sampled": 0, "dark_or_flat": 0, "blurry": 0, "duplicate": 0, "kept": 0}
    tmp = tempfile.mkdtemp(prefix="c1frames_")
    for path in files:
        base = os.path.basename(path)
        title = os.path.splitext(base)[0].replace("_", " ")
        cap = caps.get(base) or caps.get(title) or title
        ext = os.path.splitext(path)[1].lower()
        src = frames_from_video(path, a.every, tmp) if ext in VIDEO_EXT else crops(Image.open(path).convert("RGB"))
        kept_here = 0
        for ts, img in src:
            stats["sampled"] += 1
            arr = square(strip_bars(img) if ext in VIDEO_EXT else img)
            q = quality(arr)
            if q["contrast"] < a.min_contrast or arr.mean() < a.min_brightness:
                stats["dark_or_flat"] += 1
                continue
            if q["sharpness"] < a.min_sharpness:
                stats["blurry"] += 1
                continue
            h = ahash(arr)
            if not a.keep_similar and any((h != o).sum() <= 12 for o in hashes[-400:]):
                stats["duplicate"] += 1
                continue
            hashes.append(h)
            imgs.append(arr)
            metas.append({"id": "own-" + hashlib.sha1(f"{base}:{ts}".encode()).hexdigest()[:12],
                          "caption": f"{a.style.replace('_', ' ')}, {cap}", "style": a.style,
                          "licence": "owner-supplied", "source": "owner-supplied",
                          "provenance": {"file": base, ("timestamp_s" if ext in VIDEO_EXT else "crop"): round(ts, 2),
                                         "supplied_by": a.supplied_by, "obtained": a.obtained,
                                         **({"visible_credit": credits[base]} if base in credits else {})},
                          "quality": q, "sha256": hashlib.sha256(arr.tobytes()).hexdigest()[:16]})
            stats["kept"] += 1
            kept_here += 1
            if kept_here >= a.max_per_file:
                break
        print(f"{base}: kept {kept_here} frames", flush=True)
    if not imgs:
        raise SystemExit("No frames passed the filters.")
    np.save(os.path.join(a.out, "images.npy"), np.stack(imgs))
    with open(os.path.join(a.out, "meta.jsonl"), "w") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    man = manifest(metas)
    man["filter"] = stats
    json.dump(man, open(os.path.join(a.out, "manifest.json"), "w"), indent=2)
    print(json.dumps(man, indent=2))


if __name__ == "__main__":
    main()
