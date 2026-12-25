"""CVision benchmark: the same prompts, the same seeds, the same settings, for any C1 version.

  python -m cvision.selfeval.bench --model MODELS/c1-v0.2-owner --inspector SELF_DIR/inspector --store SELF_DIR \
      --replay replay.pt --out bench_c1-v0.2-owner.json [--seeds 4]

Measures (all ours, all recorded):
  * inspection: mean overall score, pass / needs-fix / fail counts, mean number of real defects, each area's mean
  * prompt accuracy (C1 reading its own picture), C1-Critic realism
  * diversity: how different the pictures are across seeds (C1-AE latent distance)
  * base-data denoising loss on fixed held-out latents with fixed noise (lower = nothing forgotten)
  * previously failed: re-runs the prompts + seeds of pictures filed as failed, scores them again
  * user-approved: how close new pictures for an approved prompt land to the approved picture
Per-item scores are saved so two versions can be compared item by item (promote.py).
"""
from __future__ import annotations

import argparse
import json
import os
import time
from typing import Dict, List

import numpy as np
import torch

from ..c1model.diffusion import alpha_sigma
from ..c1model.model import C1Model
from .strategy import categorize

SUITE = [
    ("photorealism", "photograph", "photograph, a portrait of a man in a street"),
    ("photorealism", "photograph", "photograph, a house by a lake with trees"),
    ("cinematic", "cinematic", "cinematic film still, a lone figure walking in orange fog"),
    ("cinematic", "cinematic", "cinematic film still, city street at night with neon lights"),
    ("anime", "anime", "anime, a girl with blue hair in a school uniform"),
    ("anime", "anime", "anime, a warrior with a sword under a red sky"),
    ("manga", "manga", "manga, black and white drawing of a boy running"),
    ("character_portrait", "painting", "painting, portrait of a woman, oil on canvas"),
    ("environments", "painting", "painting, landscape with mountains and a river"),
    ("environments", "photograph", "photograph, sunset over the sea"),
    ("architecture", "photograph", "photograph, a stone cathedral with tall towers"),
    ("vehicles", "photograph", "photograph, a red car parked on a street"),
    ("science_fiction", "scifi", "a spaceship over a futuristic city"),
    ("fantasy", "fantasy", "fantasy painting, a dragon flying over a castle"),
    ("fantasy", "kaiju", "a giant monster attacking a city at night"),
    ("cinematic", "billboard", "a billboard by the highway"),
]


def base_loss(m: C1Model, replay_path: str, n: int = 192) -> float:
    rp = torch.load(replay_path, weights_only=False)
    idx = np.random.default_rng(99).choice(len(rp["latents"]), min(n, len(rp["latents"])), replace=False)
    g = torch.Generator().manual_seed(7)
    out = []
    with torch.no_grad():
        for b0 in range(0, len(idx), 32):
            ii = idx[b0:b0 + 32]
            z0 = rp["latents"][ii, 0].float()
            t = torch.rand(len(ii), generator=g).clamp(0.02, 0.98)
            eps = torch.randn(z0.shape, generator=g)
            a, s = alpha_sigma(t, shift=float(m.unet.config.get("noise_shift", 1.0)))
            zt = a[:, None, None, None] * z0 + s[:, None, None, None] * eps
            v = a[:, None, None, None] * eps - s[:, None, None, None] * z0
            ids, mk = m.tok.batch([rp["captions"][i] for i in ii])
            ctx, cm = m.unet.build_context(m.text(ids, mk), mk)
            sty = torch.tensor([m.style_id(rp["styles"][i]) for i in ii])
            out.append(((m.unet(zt, t, sty, ctx, cm) - v) ** 2).mean(dim=(1, 2, 3)))
    return float(torch.cat(out).mean())


def run(model_dir: str, inspector_dir: str, replay: str, seeds: int = 4, store=None, steps: int = 25,
        guidance: float = 4.0, threads: int = 4, suite=None) -> Dict:
    torch.set_num_threads(threads)
    from .inspector import Inspector
    from .understanding import latent_features
    m = C1Model.load(model_dir, "cpu")
    insp = Inspector.from_dir(inspector_dir, model=m)
    suite = suite or SUITE
    items, t0 = [], time.time()
    feats_by_prompt = {}
    for cat, style, prompt in suite:
        for s in range(seeds):
            img = m.generate(prompt, n=1, steps=steps, guidance=guidance, seed=s, style=style)[0]
            rep = insp.inspect(img, prompt, style, model=m, words=False)
            real_defects = [d for d in rep["defects"] if d["severity"] >= 0.5]
            items.append({"key": f"{prompt}|{s}", "category": cat, "style": style, "overall": rep["overall"],
                          "verdict": rep["verdict"], "defects": len(real_defects),
                          "prompt": rep["categories"]["prompt_accuracy"].get("score"),
                          "realism": rep["features"].get("critic_realism"),
                          "areas": {c: v["score"] for c, v in rep["categories"].items() if v.get("score") is not None}})
            feats_by_prompt.setdefault(prompt, []).append(latent_features(m, img))
    div = []
    for fs in feats_by_prompt.values():
        f = np.stack(fs)
        d = np.linalg.norm(f[:, None] - f[None], axis=2)
        div.append(d[np.triu_indices(len(f), 1)].mean())
    res = {"model": m.card.get("version") or os.path.basename(model_dir), "model_dir": model_dir,
           "inspector": insp.cal.get("source"), "n": len(items), "seeds": seeds, "steps": steps, "guidance": guidance,
           "mean_overall": float(np.mean([i["overall"] for i in items])),
           "verdicts": {v: sum(i["verdict"] == v for i in items) for v in ("pass", "needs_fix", "fail", "uncertain")},
           "mean_defects": float(np.mean([i["defects"] for i in items])),
           "mean_prompt": float(np.mean([i["prompt"] for i in items if i["prompt"] is not None])),
           "mean_realism": float(np.mean([i["realism"] for i in items if i["realism"] is not None]))
           if any(i["realism"] is not None for i in items) else None,
           "diversity": float(np.mean(div)), "base_data_loss": base_loss(m, replay),
           "areas": {}, "items": items}
    for c in items[0]["areas"]:
        vals = [i["areas"][c] for i in items if c in i["areas"]]
        res["areas"][c] = float(np.mean(vals))
    by_cat = {}
    for i in items:
        by_cat.setdefault(i["category"], []).append(i["overall"])
    res["by_category"] = {c: float(np.mean(v)) for c, v in by_cat.items()}
    # previously failed and user-approved pictures from the learning store
    if store is not None:
        failed = store.history(limit=40, bucket="failed")
        rerun = []
        for g in failed:
            if g["action"] != "generate":
                continue
            st = g["settings"] or {}
            img = m.generate(st.get("prompt", g["prompt"]), n=1, steps=st.get("steps", steps),
                             guidance=st.get("guidance", guidance), seed=g["seed"], style=g["style"],
                             negative=g["negative"] or "")[0]
            rep = insp.inspect(img, g["prompt"], g["style"], model=m, words=False)
            rerun.append({"gen_id": g["id"], "old": g["overall"], "new": rep["overall"]})
        res["previously_failed"] = {"n": len(rerun), "items": rerun,
                                    "mean_old": float(np.mean([r["old"] for r in rerun if r["old"] is not None]))
                                    if rerun else None,
                                    "mean_new": float(np.mean([r["new"] for r in rerun])) if rerun else None}
        appr = store.history(limit=40, bucket="user_approved")
        sims = []
        for g in appr:
            ref = store.image(g["id"])
            img = m.generate(g["prompt"], n=1, steps=steps, guidance=guidance, seed=g["seed"], style=g["style"])[0]
            a, b = latent_features(m, img), latent_features(m, ref)
            sims.append(float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9)))
        res["user_approved"] = {"n": len(sims), "mean_similarity": float(np.mean(sims)) if sims else None}
    res["seconds"] = round(time.time() - t0, 1)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--inspector", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--store", default=None)
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    store = None
    if a.store:
        from .store import Store
        store = Store(a.store)
    r = run(a.model, a.inspector, a.replay, a.seeds, store, threads=a.threads)
    json.dump(r, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in r.items() if k != "items"}, indent=1))


if __name__ == "__main__":
    main()
