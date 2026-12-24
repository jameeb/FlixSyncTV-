"""Labelled sample sheets for one or more C1 versions, side by side, same prompts and seeds.

  python -m cvision.c1model.results_sheet --models DIR_A DIR_B --out sheet.jpg [--per 4] [--steps 25]

Rows are prompts (with their style), columns are versions; each cell shows --per samples. Nothing is cherry-picked:
seeds are fixed (0..per-1) for every row and version.
"""
import argparse
import json
import os
import time

from PIL import Image, ImageDraw

from .model import C1Model

PROMPTS = [
    ("cinematic", "cinematic wide shot of a city skyline at sunset, dramatic clouds"),
    ("cinematic", "cinematic portrait of a person by a window, soft light"),
    ("photograph", "photograph of mountains and a lake"),
    ("anime", "one piece anime, straw hat pirate grinning, bright sky"),
    ("anime", "solo leveling anime, hunter with glowing blue eyes, dark shadows"),
    ("anime", "dragon ball anime, super saiyan with golden aura"),
    ("anime", "jujutsu kaisen anime, white-haired sorcerer with glowing blue eyes"),
    ("anime", "studio ghibli anime, forest spirit under a tree, soft colours"),
    ("anime", "cyberpunk edgerunners anime, neon city at night"),
    ("kaiju", "kaiju, giant monster roaring over a burning city"),
    ("kaiju", "kaiju, drlagonscilla firing the helix sunburst blast"),
    ("cinematic", "cinematic film still, lone figure walking in thick orange fog"),
    ("cinematic", "cinematic film still, man in a suit lit by green neon, rain"),
    ("handwriting", "handwriting, cursive, neat cursive paragraph in black ink on lined paper"),
    ("handwriting", "handwriting, copperplate calligraphy, red calligraphy quote on lined paper"),
    ("billboard", "billboard, red billboard on a highway, text: \"OPEN NOW\""),
    ("billboard", "billboard, movie billboard over a city street, text: \"COMING SOON\""),
    ("360_view", "360 view, tiny planet view of a city square with trees and blue sky"),
    ("painting", "painting of flowers in a vase"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--per", type=int, default=4)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--guidance", type=float, default=4.0)
    a = ap.parse_args()
    models = [C1Model.load(m, device="cpu") for m in a.models]
    names = [os.path.basename(os.path.normpath(m)) for m in a.models]
    cell, pad, lab = max(m.res for m in models), 6, 220
    W = lab + len(models) * (a.per * cell + pad)
    H = 28 + len(PROMPTS) * (cell + pad)
    sheet = Image.new("RGB", (W, H), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    for j, n in enumerate(names):
        d.text((lab + j * (a.per * cell + pad) + 4, 8), f"{n} ({models[j].res}px)", fill=(240, 240, 240))
    timing = {n: [] for n in names}
    for i, (style, prompt) in enumerate(PROMPTS):
        y = 28 + i * (cell + pad)
        d.text((6, y + 4), f"[{style}]", fill=(255, 200, 90))
        words, line, ly = prompt.split(), "", y + 20
        for w in words:
            if len(line) + len(w) > 32:
                d.text((6, ly), line, fill=(210, 210, 210)); ly += 13; line = ""
            line += w + " "
        d.text((6, ly), line, fill=(210, 210, 210))
        for j, m in enumerate(models):
            st = style if style in m.styles else "any"
            t = time.time()
            ims = m.generate(prompt, n=a.per, steps=a.steps, guidance=a.guidance, seed=0, style=st)
            timing[names[j]].append((time.time() - t) / a.per)
            for k, im in enumerate(ims):
                sheet.paste(im.resize((cell, cell)), (lab + j * (a.per * cell + pad) + k * cell, y))
    sheet.save(a.out, quality=92)
    info = {"models": names, "prompts": PROMPTS, "per": a.per, "steps": a.steps, "guidance": a.guidance,
            "native_px": {n: m.res for n, m in zip(names, models)},
            "seconds_per_image_cpu": {n: round(sum(v) / len(v), 2) for n, v in timing.items()}}
    json.dump(info, open(os.path.splitext(a.out)[0] + ".json", "w"), indent=2)
    print(json.dumps(info, indent=2))


if __name__ == "__main__":
    main()
