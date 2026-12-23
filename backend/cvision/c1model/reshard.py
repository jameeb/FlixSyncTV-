"""Rebuild an owner-supplied shard at another size from the original files, keeping exactly the same crops.

build_dataset_frames.py cuts each picture into deterministic square crops (crop index k), filters them and records
the file and crop index in each image's provenance. This re-cuts the same crop from the same original at a new
size (e.g. 272 for a 256-px model), keeps every caption, style and provenance record, and refreshes the sha256.

  C1_STORE=272 python -m cvision.c1model.reshard OLD_SHARD NEW_SHARD --inputs RAW_DIR [MORE_DIRS...]
"""
import argparse
import hashlib
import json
import os

import numpy as np
from PIL import Image

from .build_dataset_frames import crops, square
from .data import STORE, manifest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--inputs", nargs="+", required=True, help="folders holding the original files")
    a = ap.parse_args()
    where = {}
    for d in a.inputs:
        for root, _, fs in os.walk(d):
            for f in fs:
                where.setdefault(f, os.path.join(root, f))
    metas = [json.loads(line) for line in open(os.path.join(a.old, "meta.jsonl"))]
    imgs, out, missing, upscaled = [], [], [], 0
    cache = {}
    for m in metas:
        pv = m["provenance"]
        f, k = pv["file"], int(pv.get("crop", 0))
        if f not in where:
            missing.append(f)
            continue
        if f not in cache:
            cache = {f: crops(Image.open(where[f]).convert("RGB"))}
        cs = dict(cache[f])
        if k not in cs:
            missing.append(f"{f}#{k}")
            continue
        if min(cs[k].size) < STORE:
            upscaled += 1
        arr = square(cs[k])
        imgs.append(arr)
        out.append({**m, "sha256": hashlib.sha256(arr.tobytes()).hexdigest()[:16]})
    if missing:
        raise SystemExit(f"{len(missing)} originals not found, e.g. {missing[:5]}")
    os.makedirs(a.new, exist_ok=True)
    np.save(os.path.join(a.new, "images.npy"), np.stack(imgs))
    with open(os.path.join(a.new, "meta.jsonl"), "w") as fh:
        for m in out:
            fh.write(json.dumps(m) + "\n")
    man = manifest(out)
    old_man = json.load(open(os.path.join(a.old, "manifest.json")))
    man["filter"] = old_man.get("filter")
    man["resharded_from"] = {"store": int(np.load(os.path.join(a.old, "images.npy"), mmap_mode="r").shape[1]),
                             "meta_sha256": old_man.get("meta_sha256"), "upscaled_crops": upscaled}
    json.dump(man, open(os.path.join(a.new, "manifest.json"), "w"), indent=2)
    print(f"{a.old} -> {a.new}: {len(imgs)} crops at {STORE}px ({upscaled} needed upscaling)")


if __name__ == "__main__":
    main()
