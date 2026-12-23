"""Turn validated feedback into a better C1 checkpoint.

  python -m cvision.selfeval.learn --base MODELS/c1-v0.2-owner --store SELF_DIR --replay replay.pt \
      --version c1-v0.2-pref1 --out MODELS --minutes 30 [--sources user,rating] [--allow-auto]

Method (all on C1's own weights, CPU):
  * LoRA adapters (rank 8) on every attention / feed-forward layer of the C1 denoiser; the base stays frozen, so the
    change is small, separable, and the parent is untouched.
  * Diffusion-DPO (Wallace et al. 2023): for a pair of pictures from the SAME prompt, where one was judged better,
    push the model to denoise the better one more easily than its parent does, and the worse one less easily.
  * Curated supervised examples: user-approved (and, with --allow-auto, clearly successful) pictures are added as
    ordinary denoising targets. Uncertain pictures are never used.
  * Hard-example mining: pairs from kinds of picture that score worst are sampled more often.
  * Base replay: every batch also trains on the base model's own training latents so nothing is forgotten.
The result is exported as a NEW version folder (the parent is never overwritten). It is only a candidate:
promote.py decides, after the benchmark, whether it replaces the current model.

Data sources: "user" (user said A > B) and "rating" (approved vs rejected, same kind) are validated.
"loop" (the system's own fix-and-compare) is automatic; it is only used with --allow-auto, and the model card says
so, because the system would then be learning from its own judgement.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import json
import math
import os
import random
import shutil
import time
from typing import Dict, List

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

from ..c1model.diffusion import alpha_sigma, training_loss
from ..c1model.model import C1Model, to_tensor


class LoRALinear(nn.Module):
    def __init__(self, base: nn.Linear, r: int = 8, alpha: float = 8.0):
        super().__init__()
        self.base = base
        for p in self.base.parameters():
            p.requires_grad_(False)
        self.A = nn.Parameter(torch.randn(r, base.in_features) / math.sqrt(base.in_features))
        self.B = nn.Parameter(torch.zeros(base.out_features, r))
        self.scale = alpha / r

    def forward(self, x):
        return self.base(x) + (x @ self.A.t() @ self.B.t()) * self.scale

    def merged(self) -> nn.Linear:
        lin = copy.deepcopy(self.base)
        lin.weight.data += (self.B @ self.A) * self.scale
        return lin


TARGETS = ("qkv", "o1", "q2", "kv2", "o2")


def add_lora(unet: nn.Module, r: int = 8) -> List[nn.Parameter]:
    from ..c1model.layers import Attention
    params = []
    for mod in unet.modules():
        if isinstance(mod, Attention):
            for name in TARGETS:
                lin = getattr(mod, name)
                if isinstance(lin, nn.Linear):
                    lo = LoRALinear(lin, r)
                    setattr(mod, name, lo)
                    params += [lo.A, lo.B]
            ff0, ff2 = mod.ff[0], mod.ff[2]
            if isinstance(ff0, nn.Linear):
                mod.ff[0] = LoRALinear(ff0, r)
                mod.ff[2] = LoRALinear(ff2, r)
                params += [mod.ff[0].A, mod.ff[0].B, mod.ff[2].A, mod.ff[2].B]
    return params


def merge_lora(unet: nn.Module):
    from ..c1model.layers import Attention
    for mod in unet.modules():
        if isinstance(mod, Attention):
            for name in TARGETS:
                if isinstance(getattr(mod, name), LoRALinear):
                    setattr(mod, name, getattr(mod, name).merged())
            for i in (0, 2):
                if isinstance(mod.ff[i], LoRALinear):
                    mod.ff[i] = mod.ff[i].merged()
    return unet


def build_pairs(store, sources: List[str], min_margin: float = 0.02) -> List[Dict]:
    """Same-prompt preference pairs from the store, with where they came from."""
    from .reward import collect_pairs
    out = []
    for w, l, wt, src in collect_pairs(store):
        if src not in sources:
            continue
        gw, gl = store.get(w), store.get(l)
        if gw is None or gl is None or gw["prompt"] != gl["prompt"]:
            continue          # DPO needs both pictures from the same prompt
        if src == "loop":
            cs = [c for c in store.comparisons(["loop"]) if {c["a_id"], c["b_id"]} == {w, l}]
            if not cs or abs(cs[-1]["margin"]) < min_margin:
                continue
            if gw["bucket"] == "failed":
                continue
        out.append({"win": w, "lose": l, "prompt": gw["prompt"], "style": gw["style"], "category": gw["category"],
                    "source": src, "weight": wt, "win_score": (gw["inspection"] or {}).get("overall") or 0.5})
    return out


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--minutes", type=float, default=30)
    ap.add_argument("--sources", default="user,rating")
    ap.add_argument("--allow-auto", action="store_true", help="also learn from the loop's own comparisons")
    ap.add_argument("--rank", type=int, default=8)
    ap.add_argument("--beta", type=float, default=2000.0)
    ap.add_argument("--lr", type=float, default=2e-4)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--replay-weight", type=float, default=1.0)
    ap.add_argument("--sft-weight", type=float, default=0.5)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rnd = random.Random(a.seed)
    vdir = os.path.join(a.out, a.version)
    if os.path.exists(vdir):
        raise SystemExit(f"{vdir} already exists: versions are never overwritten, pick a new name")
    from .store import Store
    store = Store(a.store)
    sources = [s for s in a.sources.split(",") if s]
    if a.allow_auto and "loop" not in sources:
        sources.append("loop")
    pairs = build_pairs(store, sources)
    sft_ids = [g["id"] for g in store.history(limit=100000, bucket="user_approved")]
    if a.allow_auto:
        sft_ids += [g["id"] for g in store.history(limit=100000, bucket="successful")]
    print(f"preference pairs: {len(pairs)} ({ {s: sum(p['source'] == s for p in pairs) for s in sources} }); "
          f"supervised examples: {len(sft_ids)}", flush=True)
    if len(pairs) < 2 and not sft_ids:
        raise SystemExit("not enough validated feedback to learn from yet")

    m = C1Model.load(a.base, "cpu")
    ref_unet = copy.deepcopy(m.unet).eval()
    for p in ref_unet.parameters():
        p.requires_grad_(False)
    unet = m.unet.train()
    for p in unet.parameters():
        p.requires_grad_(False)
    params = add_lora(unet, a.rank)
    text = m.text.eval()
    print(f"LoRA parameters: {sum(p.numel() for p in params) / 1e6:.2f}M "
          f"(denoiser {sum(p.numel() for p in ref_unet.parameters()) / 1e6:.1f}M frozen)", flush=True)

    @torch.no_grad()
    def lat(gid):
        return m.ae.encode(to_tensor(store.image(gid), m.res)[None])[0]

    cache = {}
    for p in pairs:
        for k in ("win", "lose"):
            if p[k] not in cache:
                cache[p[k]] = lat(p[k])
    for g in sft_ids:
        if g not in cache:
            cache[g] = lat(g)
    sft = [(g, store.get(g)) for g in sft_ids]

    # hard-example mining: weight pairs from low-scoring kinds of picture up
    cat_score = {}
    for p in pairs:
        cat_score.setdefault(p["category"], []).append(p["win_score"])
    cat_mean = {c: float(np.mean(v)) for c, v in cat_score.items()}
    pw = np.array([p["weight"] * (1.5 - cat_mean[p["category"]]) for p in pairs]) if pairs else np.array([])
    pw = pw / pw.sum() if len(pw) else pw

    rp = torch.load(a.replay, weights_only=False)
    rp_lat, rp_caps, rp_sty = rp["latents"], rp["captions"], rp["styles"]
    val_idx = np.random.default_rng(99).choice(len(rp_lat), min(128, len(rp_lat)), replace=False)

    def cond(texts, styles):
        ids, mk = m.tok.batch(texts)
        with torch.no_grad():
            tt = text(ids, mk)
        ctx, cm = unet.build_context(tt, mk)
        sty = torch.tensor([m.style_id(s) for s in styles])
        return ctx, cm, sty

    def err(net, zt, t, v, ctx, cm, sty):
        return ((net(zt, t, sty, ctx, cm) - v) ** 2).mean(dim=(1, 2, 3))

    @torch.no_grad()
    def base_val(net):
        g = torch.Generator().manual_seed(7)
        out = []
        for b0 in range(0, len(val_idx), 32):
            ii = val_idx[b0:b0 + 32]
            z0 = rp_lat[ii, 0].float()
            t = torch.rand(len(ii), generator=g).clamp(0.02, 0.98)
            eps = torch.randn(z0.shape, generator=g)
            a_, s_ = alpha_sigma(t)
            zt = a_[:, None, None, None] * z0 + s_[:, None, None, None] * eps
            v = a_[:, None, None, None] * eps - s_[:, None, None, None] * z0
            ctx, cm, sty = cond([rp_caps[i] for i in ii], [rp_sty[i] for i in ii])
            out.append(err(net, zt, t, v, ctx, cm, sty))
        return float(torch.cat(out).mean())

    before = base_val(ref_unet)
    opt = torch.optim.AdamW(params, lr=a.lr, weight_decay=0.0)
    t0, step, log = time.time(), 0, []
    while time.time() - t0 < a.minutes * 60:
        loss = torch.zeros(())
        info = {}
        if len(pairs):
            sel = np.random.default_rng(step).choice(len(pairs), min(a.batch // 2, len(pairs)), p=pw)
            ps = [pairs[i] for i in sel]
            zw = torch.stack([cache[p["win"]] for p in ps])
            zl = torch.stack([cache[p["lose"]] for p in ps])
            t = torch.rand(len(ps)).clamp(0.05, 0.95)
            eps = torch.randn_like(zw)
            a_, s_ = alpha_sigma(t)
            A, S = a_[:, None, None, None], s_[:, None, None, None]
            ctx, cm, sty = cond([p["prompt"] for p in ps], [p["style"] for p in ps])
            ew, el = err(unet, A * zw + S * eps, t, A * eps - S * zw, ctx, cm, sty), \
                err(unet, A * zl + S * eps, t, A * eps - S * zl, ctx, cm, sty)
            with torch.no_grad():
                rw, rl = err(ref_unet, A * zw + S * eps, t, A * eps - S * zw, ctx, cm, sty), \
                    err(ref_unet, A * zl + S * eps, t, A * eps - S * zl, ctx, cm, sty)
            inside = -a.beta * ((ew - rw) - (el - rl))
            w = torch.tensor([p["weight"] for p in ps])
            dpo = -(F.logsigmoid(inside) * w).sum() / w.sum()
            loss = loss + dpo
            info["dpo"] = float(dpo)
            info["pref_acc"] = float((inside > 0).float().mean())
        if sft:
            ss = [sft[i] for i in np.random.default_rng(10_000 + step).choice(len(sft), min(4, len(sft)))]
            z0 = torch.stack([cache[g] for g, _ in ss])
            ctx, cm, sty = cond([d["prompt"] for _, d in ss], [d["style"] for _, d in ss])
            l_sft, _, _ = training_loss(lambda z, tt: unet(z, tt, sty, ctx, cm), z0)
            loss = loss + a.sft_weight * l_sft
            info["sft"] = float(l_sft)
        ri = np.random.default_rng(20_000 + step).choice(len(rp_lat), a.batch // 2)
        z0 = rp_lat[ri, rnd.randrange(2)].float()
        ctx, cm, sty = cond([rp_caps[i] for i in ri], [rp_sty[i] for i in ri])
        l_rep, _, _ = training_loss(lambda z, tt: unet(z, tt, sty, ctx, cm), z0)
        loss = loss + a.replay_weight * l_rep
        info["replay"] = float(l_rep)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        step += 1
        if step % 50 == 0:
            info.update(step=step, min=round((time.time() - t0) / 60, 1))
            log.append(info)
            print(json.dumps(info), flush=True)
    unet.eval()
    after = base_val(unet)
    merge_lora(unet)
    # export as a new version: copy the parent's autoencoder / tokenizer / config, write the merged denoiser
    os.makedirs(vdir)
    for f in ("autoencoder.pt", "tokenizer.json", "config.json"):
        shutil.copy(os.path.join(a.base, f), os.path.join(vdir, f))
    torch.save({"unet": unet.state_dict(), "text": m.text.state_dict()}, os.path.join(vdir, "denoiser.pt"))
    parent = m.card
    validated = all(s in ("user", "rating") for s in sources)
    card = {**{k: parent.get(k) for k in ("name", "trained_from_scratch", "third_party_pretrained_weights", "data",
                                          "styles_trained", "styles_untrained", "style_fallback", "limits")},
            "version": a.version, "parent": parent.get("version"),
            "created": datetime.datetime.utcnow().isoformat() + "Z",
            "self_improvement": {
                "method": "LoRA rank %d on attention/feed-forward + Diffusion-DPO (beta %g) + curated supervised "
                          "examples + base replay, merged into the weights" % (a.rank, a.beta),
                "pairs": len(pairs), "pair_sources": {s: sum(p["source"] == s for p in pairs) for s in sources},
                "supervised_examples": len(sft_ids), "user_validated_only": validated,
                "note": None if validated else "includes the system's own automatic comparisons (not user-checked)",
                "steps": step, "minutes": round((time.time() - t0) / 60, 1),
                "base_data_loss_before": before, "base_data_loss_after": after, "log_tail": log[-5:]},
            "status": "candidate (not promoted)"}
    card["files"] = {f: sha(os.path.join(vdir, f)) for f in ("autoencoder.pt", "denoiser.pt", "tokenizer.json",
                                                             "config.json")}
    json.dump(card, open(os.path.join(vdir, "model_card.json"), "w"), indent=2)
    reg_path = os.path.join(a.out, "registry.json")
    reg = json.load(open(reg_path)) if os.path.exists(reg_path) else {"model": "CreatorOne C1", "versions": []}
    reg["versions"] = [v for v in reg["versions"] if v["version"] != a.version] + [
        {"version": a.version, "parent": parent.get("version"), "created": card["created"],
         "files": card["files"], "status": "candidate"}]
    # "latest" is NOT moved: only promote.py changes which version serves
    json.dump(reg, open(reg_path, "w"), indent=2)
    print(json.dumps(card["self_improvement"], indent=2))


if __name__ == "__main__":
    main()
