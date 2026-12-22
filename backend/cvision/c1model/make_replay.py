"""Encode a model version's own training shards to C1-AE latents, so a later style fine-tune can keep rehearsing the
base data (and not forget it) without shipping the images themselves.

  python -m cvision.c1model.make_replay --model MODELS_DIR/c1-v0.1 --data SHARD... --out replay.pt
"""
import argparse
import json
import os

import torch

from .autoencoder import C1AutoEncoder
from .data import center, load_shards, manifest


@torch.no_grad()
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cfg = json.load(open(os.path.join(a.model, "config.json")))
    ae = C1AutoEncoder(**cfg["autoencoder"])
    ae.load_state_dict(torch.load(os.path.join(a.model, "autoencoder.pt"), map_location="cpu", weights_only=True))
    ae.eval()
    imgs, metas = load_shards(a.data)
    lat = []
    for i in range(0, len(imgs), 128):
        u = imgs[i:i + 128]
        lat.append(torch.stack([ae.encode(center(u)), ae.encode(center(u, flip=True))], 1).half())
    lat = torch.cat(lat)
    torch.save({"latents": lat, "captions": [m["caption"] for m in metas], "styles": [m["style"] for m in metas],
                "licences": [m["licence"] for m in metas], "manifest": manifest(metas)}, a.out)
    print(f"replay {tuple(lat.shape)} -> {a.out} ({os.path.getsize(a.out) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
