"""C1 training data: shards of STORExSTORE images (144 for 128-px models, 272 for 256-px models) with captions, styles and a licence record for every image.

Shard folder:
  images.npy     uint8 (N, STORE, STORE, 3)
  meta.jsonl     one line per image: id, caption, style, licence, source, credit, sha256
  manifest.json  totals per style and per licence, plus a sha256 of meta.jsonl (recorded in the model card)
"""
import hashlib
import json
import os
from typing import Dict, List

import numpy as np
import torch

# size the dataset builders write; set C1_STORE=272 for a 256-px model. Training reads the size from the shard.
STORE = int(os.environ.get("C1_STORE", "144"))


def res_for(store: int) -> int:
    """Model resolution for a shard size: 144 -> 128, 272 -> 256."""
    return store // 64 * 64
# Every training image carries a provenance record. Open-licence sets record the licence (CC BY credits go to
# ATTRIBUTION.md). Material the project owner supplies (his films, anime, cinematography references) is recorded
# as "owner-supplied" with where it came from and how it was obtained (build_dataset_frames.py); the loader
# refuses an image with no provenance record.
ALLOWED_LICENCES = {"CC0-1.0", "public-domain", "own-work", "synthetic-own", "CC-BY-2.0", "CC-BY-2.5", "CC-BY-3.0",
                    "CC-BY-4.0", "CC-BY-SA-3.0", "CC-BY-SA-4.0", "owner-supplied"}


def load_shards(folders: List[str]):
    imgs, metas = [], []
    for f in folders:
        a = np.load(os.path.join(f, "images.npy"), mmap_mode="r")
        m = [json.loads(line) for line in open(os.path.join(f, "meta.jsonl"))]
        assert len(m) == a.shape[0], f"{f}: images and meta disagree"
        bad = [x for x in m if x.get("licence") not in ALLOWED_LICENCES
               or (x.get("licence") == "owner-supplied" and not x.get("provenance"))]
        if bad:
            raise ValueError(f"{f}: {len(bad)} images without an allowed licence, e.g. {bad[0].get('id')}")
        imgs.append(np.asarray(a))
        metas += m
    return np.concatenate(imgs, 0), metas


def manifest(metas: List[Dict]) -> Dict:
    by_style, by_lic, by_src = {}, {}, {}
    for m in metas:
        by_style[m["style"]] = by_style.get(m["style"], 0) + 1
        by_lic[m["licence"]] = by_lic.get(m["licence"], 0) + 1
        by_src[m["source"]] = by_src.get(m["source"], 0) + 1
    h = hashlib.sha256("\n".join(json.dumps(m, sort_keys=True) for m in metas).encode()).hexdigest()
    return {"images": len(metas), "by_style": by_style, "by_licence": by_lic, "by_source": by_src,
            "meta_sha256": h}


def views(batch_u8: np.ndarray, rng: np.random.Generator, size: int = 0, zoom: bool = False) -> torch.Tensor:
    """Random crop (+ optional zoom) and flip, to [-1, 1] float tensor (B, 3, size, size)."""
    b, store = batch_u8.shape[0], batch_u8.shape[1]
    size = size or res_for(store)
    out = np.empty((b, size, size, 3), dtype=np.uint8)
    for i in range(b):
        img = batch_u8[i]
        if zoom and rng.random() < 0.5:
            s = int(rng.integers(int(store * 0.6), store + 1))
            y, x = rng.integers(0, store - s + 1, 2)
            crop = img[y:y + s, x:x + s]
            idx = (np.arange(size) * s / size).astype(int)
            crop = crop[idx][:, idx]
        else:
            y, x = rng.integers(0, store - size + 1, 2)
            crop = img[y:y + size, x:x + size]
        if rng.random() < 0.5:
            crop = crop[:, ::-1]
        out[i] = crop
    return torch.from_numpy(out).permute(0, 3, 1, 2).float() / 127.5 - 1.0


def center(batch_u8: np.ndarray, size: int = 0, flip: bool = False) -> torch.Tensor:
    store = batch_u8.shape[1]
    size = size or res_for(store)
    o = (store - size) // 2
    c = batch_u8[:, o:o + size, o:o + size]
    if flip:
        c = c[:, :, ::-1]
    return torch.from_numpy(np.ascontiguousarray(c)).permute(0, 3, 1, 2).float() / 127.5 - 1.0
