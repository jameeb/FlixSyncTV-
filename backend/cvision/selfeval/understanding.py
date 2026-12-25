"""C1 looking at pictures: CreatorOne's own model used as the visual-understanding part of the inspector.

Prompt accuracy uses the C1 denoiser as a classifier ("diffusion classifier", Li et al. 2023; Clark & Jaini 2023):
an image matches a text if the denoiser, told that text, predicts the noise added to the image's latent better than
when it is told something else. We add the same noise at the same times for every text, so differences come from
the text alone. From that we get:

  * prompt_rank     : share of unrelated captions the real prompt beats (1.0 = prompt fits better than all of them)
  * prompt_gain     : how much the prompt lowers the denoising error versus an empty prompt (relative)
  * word attribution: drop one word at a time; a word whose removal changes nothing isn't visible in the image
  * style match     : which style label explains the picture best
  * reference pull  : whether a reference image (character / style lock) explains the picture

How well this works depends on how much the model knows; calibrate() measures it on real captioned images.
"""
from __future__ import annotations

import json
import os
import random
from typing import Dict, List, Optional

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

from ..c1model.diffusion import alpha_sigma
from ..c1model.model import C1Model, to_tensor

STOP = {"a", "an", "the", "of", "and", "with", "in", "on", "at", "to", "for", "by", "is", "it", "its", ",", ".",
        "from", "into", "over", "under", "near", "very", "some"}

DISTRACTORS = [
    "a bowl of fruit on a wooden table", "a snowy mountain range under a clear sky", "a red sports car on a road",
    "a portrait of an old man with a beard", "a city street at night with neon lights", "a field of sunflowers",
    "a cat sleeping on a sofa", "an ancient stone temple in the jungle", "a stormy sea with a lighthouse",
    "a bowl of noodles", "a giant monster attacking a city", "handwritten notes on lined paper",
    "a billboard by the highway", "an anime girl with blue hair", "a spaceship in orbit around a planet",
    "a medieval castle on a hill", "a forest path in autumn", "a desert with sand dunes at sunset",
    "a woman walking in the rain with an umbrella", "a bridge over a river at dawn",
]


class C1Eye:
    def __init__(self, model: C1Model, k: int = 12, seed: int = 1234, batch: int = 96):
        self.m = model
        self.k = k
        self.batch = batch
        g = torch.Generator().manual_seed(seed)
        zc = model.unet.config["zc"]
        # fixed times spread over the informative middle of the schedule, fixed noise (common random numbers)
        self.t = torch.linspace(0.15, 0.85, k)
        self.eps = torch.randn(k, zc, model.latent, model.latent, generator=g)

    @torch.no_grad()
    def latent(self, img: Image.Image) -> torch.Tensor:
        return self.m.ae.encode(to_tensor(img, self.m.res)[None])[0]

    @torch.no_grad()
    def errors(self, z0: torch.Tensor, texts: List[str], style: Optional[str] = None,
               reference: Optional[torch.Tensor] = None, styles: Optional[List[str]] = None) -> np.ndarray:
        """Mean v-prediction error of z0 for each text (or each style when styles is given)."""
        m = self.m
        conds = styles if styles is not None else texts
        n = len(conds)
        a, s = alpha_sigma(self.t, shift=float(m.unet.config.get("noise_shift", 1.0)))
        zt = a[:, None, None, None] * z0[None] + s[:, None, None, None] * self.eps         # (k, c, h, w)
        v = a[:, None, None, None] * self.eps - s[:, None, None, None] * z0[None]
        if styles is not None:
            ids, mk = m.tok.batch([texts[0]] * n)
            sty = torch.tensor([m.style_id(x) for x in styles])
        else:
            ids, mk = m.tok.batch(texts)
            sty = torch.full((n,), m.style_id(style), dtype=torch.long)
        tt = m.text(ids, mk)
        ref = reference[None].expand(n, -1, -1, -1) if reference is not None else None
        ctx, cm = m.unet.build_context(tt, mk, ref)
        # every condition x every (t, eps): rows = n*k
        rows = [(i, j) for i in range(n) for j in range(self.k)]
        out = np.zeros((n, self.k), np.float32)
        for b0 in range(0, len(rows), self.batch):
            rb = rows[b0:b0 + self.batch]
            ci = torch.tensor([r[0] for r in rb])
            ki = torch.tensor([r[1] for r in rb])
            pred = m.unet(zt[ki], self.t[ki], sty[ci], ctx[ci], cm[ci])
            err = ((pred - v[ki]) ** 2).mean(dim=(1, 2, 3))
            for (i, j), e in zip(rb, err.tolist()):
                out[i, j] = e
        return out.mean(1)

    def content_words(self, prompt: str) -> List[str]:
        return [w for w in self.m.tok.words(prompt) if w not in STOP and w.isalnum()]

    @torch.no_grad()
    def prompt_report(self, img: Image.Image, prompt: str, style: Optional[str] = None,
                      words: bool = True, n_distract: int = 10, seed: int = 0) -> Dict:
        z0 = self.latent(img)
        rnd = random.Random(seed)
        pl = (prompt or "").lower()
        distract = [d for d in DISTRACTORS if not (set(d.split()) & set(self.content_words(pl)) - STOP)]
        distract = rnd.sample(distract, min(n_distract, len(distract)))
        texts = [prompt, ""] + distract
        cw = self.content_words(prompt) if words else []
        cw = list(dict.fromkeys(cw))[:10]
        drops = []
        for w in cw:
            toks = [x for x in self.m.tok.words(prompt) if x != w]
            drops.append(" ".join(toks))
        e = self.errors(z0, texts + drops, style)
        ep, eu, ed = e[0], e[1], e[2:2 + len(distract)]
        rank = float((ed > ep).mean()) if len(ed) else 0.0
        gain = float((eu - ep) / (eu + 1e-8))
        attrib = []
        for w, ew in zip(cw, e[2 + len(distract):]):
            attrib.append({"word": w, "known": w in self.m.tok.index, "effect": float((ew - ep) / (ep + 1e-8))})
        return {"prompt_rank": rank, "prompt_gain": gain, "words": attrib,
                "unknown_words": [w for w in cw if w not in self.m.tok.index]}

    @torch.no_grad()
    def style_report(self, img: Image.Image, prompt: str, wanted: Optional[str] = None) -> Dict:
        z0 = self.latent(img)
        cand = [s for s in self.m.styles if s != "any"]
        e = self.errors(z0, [prompt], styles=cand)
        order = np.argsort(e)
        res = {"best_style": cand[int(order[0])], "top3": [cand[int(i)] for i in order[:3]]}
        if wanted and wanted in cand:
            res["wanted_rank"] = float((e > e[cand.index(wanted)]).mean())
        return res

    @torch.no_grad()
    def reference_report(self, img: Image.Image, reference: Image.Image, prompt: str = "",
                         style: Optional[str] = None) -> Dict:
        z0 = self.latent(img)
        zr = self.latent(reference)
        with_ref = self.errors(z0, [prompt], style, reference=zr)[0]
        without = self.errors(z0, [prompt], style)[0]
        f1, f2 = latent_features(self.m, img), latent_features(self.m, reference)
        cos = float(F.cosine_similarity(torch.from_numpy(f1), torch.from_numpy(f2), dim=0))
        return {"reference_gain": float((without - with_ref) / (without + 1e-8)), "latent_similarity": cos}


@torch.no_grad()
def latent_features(model: C1Model, img: Image.Image) -> np.ndarray:
    z = model.ae.encode(to_tensor(img, model.res)[None])
    pooled = F.adaptive_avg_pool2d(z, 4).flatten(1)
    return torch.cat([z.mean((2, 3)), z.std((2, 3)), pooled], 1)[0].numpy()


def calibrate(eye: C1Eye, samples: List[Dict], out: Optional[str] = None) -> Dict:
    """samples: [{"image": PIL, "caption": str, "style": str}] real captioned images the model was NOT trained on.
    Measures how often the true caption beats distractors (chance = 0.5)."""
    ranks, gains = [], []
    for i, s in enumerate(samples):
        r = eye.prompt_report(s["image"], s["caption"], s.get("style"), words=False, seed=i)
        ranks.append(r["prompt_rank"])
        gains.append(r["prompt_gain"])
    res = {"n": len(samples), "mean_prompt_rank": float(np.mean(ranks)) if ranks else None,
           "mean_prompt_gain": float(np.mean(gains)) if gains else None, "chance_rank": 0.5,
           "ranks": [float(x) for x in ranks], "gains": [float(x) for x in gains]}
    if out:
        json.dump(res, open(out, "w"), indent=2)
    return res
