"""Evaluate a C1 model version with measurements we can run ourselves (no third-party scoring networks).

  python -m cvision.c1model.evaluate --model MODELS_DIR/c1-v0.1 --data SHARD... --out EVAL_DIR [--synthetic]

Measures: autoencoder reconstruction (PSNR/SSIM) on held-out images; generation speed; latent Frechet distance
between generated and real held-out images, measured in C1-AE's own latent space (lower is closer; it is NOT
FID and can't be compared with published FID numbers); colour-statistics gap; diversity across seeds; image-to-image
layout keeping; inpainting leaving the unmasked area exact; reference pull (generations with a reference image land
closer to it); and on the synthetic shard, prompt following (right colours in the right place).
Writes metrics.json and contact sheets.
"""
import argparse
import json
import os
import time

import numpy as np
import torch
from PIL import Image, ImageDraw

from .autoencoder import psnr, ssim
from .data import center, load_shards
from .model import C1Model, to_tensor


def frechet(a, b):
    mu1, mu2 = a.mean(0), b.mean(0)
    c1, c2 = np.cov(a, rowvar=False), np.cov(b, rowvar=False)
    from numpy.linalg import eigvals
    ev = eigvals(c1 @ c2)
    tr_sqrt = np.sum(np.sqrt(np.clip(ev.real, 0, None)))
    return float(((mu1 - mu2) ** 2).sum() + np.trace(c1) + np.trace(c2) - 2 * tr_sqrt)


def feats(model, imgs):
    """Pooled C1-AE latent features: 4 channels x (mean, std) + 4x4 average-pooled map = 72 dims."""
    with torch.no_grad():
        z = model.ae.encode(torch.stack([to_tensor(i, model.res) for i in imgs]))
        pooled = torch.nn.functional.adaptive_avg_pool2d(z, 4).flatten(1)
        return torch.cat([z.mean((2, 3)), z.std((2, 3)), pooled], 1).numpy()


def sheet(rows, labels, path, cell=0):
    w = max(len(r) for r in rows)
    cell = cell or max(rows[0][0].size[0], 128)
    im = Image.new("RGB", (w * cell, len(rows) * (cell + 14)), "black")
    d = ImageDraw.Draw(im)
    for y, (r, lab) in enumerate(zip(rows, labels)):
        d.text((2, y * (cell + 14)), lab[:110], fill="white")
        for x, img in enumerate(r):
            im.paste(img.resize((cell, cell)), (x * cell, y * (cell + 14) + 14))
    im.save(path, quality=90)


DEFAULT_PROMPTS = [
    ("painting", "painting, landscape with trees and a river, oil on canvas"),
    ("painting", "painting, portrait of a woman, oil on canvas"),
    ("photograph", "photograph, city street with buildings"),
    ("photograph", "photograph, portrait of a man"),
    ("japanese_print", "japanese print, mount fuji and waves, woodblock print"),
    ("print", "print, ship at sea, etching"),
    ("drawing", "drawing, study of a horse, graphite on paper"),
    ("watercolor", "watercolor, flowers in a vase"),
    ("cinematic", "cinematic, mountain lake at sunset"),
    ("cinematic", "cinematic, city lights at night"),
    ("anime", "anime, a girl with a sword on a hill"),
    ("fantasy", "fantasy, a castle above the clouds"),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--data", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--steps", type=int, default=25)
    ap.add_argument("--guidance", type=float, default=4.0)
    ap.add_argument("--n-fd", type=int, default=128)
    ap.add_argument("--synthetic", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    m = C1Model.load(a.model, device="cpu")
    imgs, metas = load_shards(a.data)
    val_idx = np.arange(len(metas))[::50][:256]
    res = {"model": m.card.get("version"), "steps": a.steps, "guidance": a.guidance}
    # 1. autoencoder
    with torch.no_grad():
        x = center(imgs[val_idx[:128]])
        y = m.ae.decode(m.ae.encode(x))
    res["ae_val_psnr_db"], res["ae_val_ssim"] = psnr(y, x), float(ssim(y, x))
    o = (imgs.shape[1] - m.res) // 2
    real = [Image.fromarray(np.ascontiguousarray(imgs[i][o:o + m.res, o:o + m.res])) for i in val_idx]
    # 2. speed
    t = time.perf_counter()
    m.generate("painting, a landscape", n=1, steps=a.steps, guidance=a.guidance, seed=0)
    res["seconds_per_image_batch1"] = round(time.perf_counter() - t, 3)
    t = time.perf_counter()
    m.generate("painting, a landscape", n=4, steps=a.steps, guidance=a.guidance, seed=0)
    res["seconds_per_image_batch4"] = round((time.perf_counter() - t) / 4, 3)
    # 3. held-out captions -> latent FD, colour gap
    caps = [metas[i] for i in val_idx[: a.n_fd]]
    gen = []
    for i in range(0, len(caps), 8):
        chunk = caps[i:i + 8]
        for j, c in enumerate(chunk):
            gen += m.generate(c["caption"], n=1, steps=a.steps, guidance=a.guidance, seed=1000 + i + j,
                              style=c["style"])
    res["latent_fd_vs_heldout"] = frechet(feats(m, gen), feats(m, real[: len(gen)]))
    # reference point: the same distance between two halves of the real held-out set
    half = len(real) // 2
    res["latent_fd_real_vs_real"] = frechet(feats(m, real[:half]), feats(m, real[half:2 * half]))
    ga = np.stack([np.asarray(g, dtype=np.float32) for g in gen])
    ra = np.stack([np.asarray(r, dtype=np.float32) for r in real[: len(gen)]])
    res["colour_mean_gap"] = float(np.abs(ga.mean((0, 1, 2)) - ra.mean((0, 1, 2))).mean())
    res["colour_std_gap"] = float(np.abs(ga.std((0, 1, 2)) - ra.std((0, 1, 2))).mean())
    sheet([gen[k:k + 8] for k in range(0, min(32, len(gen)), 8)],
          [c["caption"] for c in caps[0:32:8]], os.path.join(a.out, "heldout_captions.jpg"))
    sheet([real[k:k + 8] for k in range(0, 32, 8)], ["real held-out images"] * 4,
          os.path.join(a.out, "heldout_real.jpg"))
    # 4. fixed prompts, 4 seeds each; diversity
    prompts = [("any", m_["caption"]) for m_ in metas[:4]] if a.synthetic else DEFAULT_PROMPTS
    rows, div = [], []
    for st, p in prompts:
        out = m.generate(p, n=4, steps=a.steps, guidance=a.guidance, seed=7, style=st)
        rows.append(out)
        arr = np.stack([np.asarray(o, dtype=np.float32) / 255 for o in out])
        div.append(float(np.mean([np.abs(arr[i] - arr[j]).mean() for i in range(4) for j in range(i + 1, 4)])))
    res["diversity_mean_abs_diff"] = float(np.mean(div))
    sheet(rows, [p for _, p in prompts], os.path.join(a.out, "prompts.jpg"))
    # 5. image-to-image keeps layout; inpainting keeps unmasked pixels; reference pull
    src = real[0]
    i2i = m.generate("painting", n=1, steps=a.steps, seed=3, init=src, strength=0.5)[0]
    g1 = np.asarray(src.convert("L"), dtype=np.float32).ravel()
    g2 = np.asarray(i2i.convert("L"), dtype=np.float32).ravel()
    res["img2img_layout_correlation_s0.5"] = float(np.corrcoef(g1, g2)[0, 1])
    mask = Image.new("L", (m.res, m.res), 0)
    ImageDraw.Draw(mask).rectangle([m.res // 4, m.res // 4, 3 * m.res // 4, 3 * m.res // 4], fill=255)
    inp = m.generate("painting", n=1, steps=a.steps, seed=4, init=src, strength=1.0, mask=mask)[0]
    a_src, a_inp = np.asarray(src, dtype=np.int16), np.asarray(inp, dtype=np.int16)
    keep = np.asarray(mask) == 0
    res["inpaint_unmasked_max_diff"] = int(np.abs(a_src[keep] - a_inp[keep]).max())
    res["inpaint_masked_mean_change"] = float(np.abs(a_src[~keep] - a_inp[~keep]).mean())
    pulls = []
    for k in range(8):
        ref = real[10 + k]
        cap = metas[val_idx[10 + k]]["caption"]
        zr = feats(m, [ref])
        with_ref = feats(m, m.generate(cap, n=1, steps=a.steps, seed=50 + k, reference=ref))
        no_ref = feats(m, m.generate(cap, n=1, steps=a.steps, seed=50 + k))
        pulls.append(float(np.linalg.norm(no_ref - zr) - np.linalg.norm(with_ref - zr)))
    res["reference_pull_mean"] = float(np.mean(pulls))
    res["reference_pull_positive"] = int(sum(p > 0 for p in pulls))
    # 5b. does it follow the prompt? (prompt/seed ratio > 1 and caption gain; see prompt_test.py)
    from .prompt_test import caption_gain, prompt_seed_ratio
    res.update(prompt_seed_ratio(m, steps=a.steps, guidance=a.guidance))
    with torch.no_grad():
        vz = torch.cat([m.ae.encode(center(imgs[val_idx[i:i + 32]])) for i in range(0, len(val_idx), 32)])
    res.update(caption_gain(m, vz, [metas[i]["caption"] for i in val_idx], [metas[i]["style"] for i in val_idx]))
    sheet([[src, i2i, inp]], ["source | image-to-image 0.5 | inpaint centre"], os.path.join(a.out, "edit.jpg"))
    # 6. synthetic prompt following
    if a.synthetic:
        from .synthetic import COLOURS
        names = list(COLOURS)
        hits, total = 0, 0
        rng = np.random.default_rng(0)
        for k in range(24):
            fg, bg = rng.choice(names, 2, replace=False)
            sh = ["circle", "square", "triangle"][k % 3]
            o = m.generate(f"a {fg} {sh} on a {bg} background", n=1, steps=a.steps, guidance=a.guidance,
                           seed=k)[0]
            arr = np.asarray(o, dtype=np.float32)
            corner = arr[:10, :10].reshape(-1, 3).mean(0)
            near = min(names, key=lambda c: np.abs(np.array(COLOURS[c]) - corner).sum())
            pix = arr.reshape(-1, 3)
            dist_fg = np.abs(pix - np.array(COLOURS[fg])).sum(1)
            hits += int(near == bg) + int((dist_fg < 90).mean() > 0.03)
            total += 2
        res["synthetic_prompt_following"] = hits / total
    json.dump(res, open(os.path.join(a.out, "metrics.json"), "w"), indent=2)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
