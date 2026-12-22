"""A small synthetic shard (coloured shapes with exact captions) made by our own code. Used to test the training
pipeline end to end and to measure prompt following, since every caption is known to be true."""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw

from .data import STORE, manifest

COLOURS = {"red": (220, 40, 40), "green": (40, 180, 60), "blue": (40, 70, 220), "yellow": (240, 210, 40),
           "white": (240, 240, 240), "black": (15, 15, 15), "orange": (240, 140, 30), "purple": (140, 50, 180)}
SHAPES = ["circle", "square", "triangle"]


def draw(shape, fg, bg, rng):
    img = Image.new("RGB", (STORE, STORE), COLOURS[bg])
    d = ImageDraw.Draw(img)
    r = int(rng.integers(30, 55))
    cx, cy = (int(v) for v in rng.integers(r + 8, STORE - r - 8, 2))
    if shape == "circle":
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COLOURS[fg])
    elif shape == "square":
        d.rectangle([cx - r, cy - r, cx + r, cy + r], fill=COLOURS[fg])
    else:
        d.polygon([(cx, cy - r), (cx - r, cy + r), (cx + r, cy + r)], fill=COLOURS[fg])
    return np.asarray(img, dtype=np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.out, exist_ok=True)
    imgs, metas = [], []
    names = list(COLOURS)
    for i in range(a.n):
        fg, bg = rng.choice(names, 2, replace=False)
        sh = SHAPES[int(rng.integers(0, 3))]
        imgs.append(draw(sh, fg, bg, rng))
        metas.append({"id": f"syn-{i}", "caption": f"a {fg} {sh} on a {bg} background", "style": "any",
                      "licence": "synthetic-own", "source": "creatorone-synthetic", "fg": str(fg), "bg": str(bg),
                      "shape": sh})
    np.save(os.path.join(a.out, "images.npy"), np.stack(imgs))
    with open(os.path.join(a.out, "meta.jsonl"), "w") as f:
        for m in metas:
            f.write(json.dumps(m) + "\n")
    json.dump(manifest(metas), open(os.path.join(a.out, "manifest.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
