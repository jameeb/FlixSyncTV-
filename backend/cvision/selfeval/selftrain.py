"""Self-training round v2: learn from the model's OWN best native samples, on prompts the benchmark never uses.

  python -m cvision.selfeval.selftrain collect --model MODELS/c1-v0.2-owner --inspector INS --out DATA_DIR \
      [--samples 6] [--style-fallback]
  python -m cvision.selfeval.selftrain train --model MODELS/c1-v0.2-owner --data DATA_DIR --replay replay.pt \
      --version c1-v0.2-self2 --out CANDIDATES_DIR [--minutes 40]

What changed from round 1 (each change answers a measured problem, see diagnose.py / phase-2 report):
  * winners are native samples: the exact latent the model produced at production settings, not a sharpened /
    re-toned / repainted picture made with settings or words the training prompt doesn't carry
  * prompts come from a separate training pool (bench2.TRAIN_POOL), never the benchmark's test prompts
  * many more pairs: every training prompt x N seeds, ranked by the inspector; a pair is used only when its score
    gap is larger than the measured seed-to-seed noise
  * held-out pairs (prompts kept out of training) measure whether the preference generalises; training keeps the
    step where held-out preference is best and stops when it stops improving (round 1 reached 100% on its own
    49 pairs and kept going)
  * supervised steps on each prompt's best native sample (rejection-sampling fine-tuning), plus base replay so
    nothing is forgotten; the base-data loss may not rise more than 0.5% at the kept step
The trained model is exported as a NEW candidate folder (never into models/, never over an existing folder).
It serves nowhere: only the bench2 gates (promote.check_v2) can mark it as a development champion.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import os
import random
import shutil
import time
from typing import Dict, List

import numpy as np
import torch
import torch.nn.functional as F

from ..c1model.diffusion import alpha_sigma, training_loss
from ..c1model.model import C1Model


def sample_with_latent(m: C1Model, prompt: str, seed: int, style: str, steps: int = 25, guidance: float = 4.0):
    cap = {}
    orig = m.ae.decode

    def dec(z):
        cap["z"] = z.detach().clone()
        return orig(z)
    m.ae.decode = dec
    try:
        img = m.generate(prompt, n=1, steps=steps, guidance=guidance, seed=seed, style=style)[0]
    finally:
        del m.ae.decode
    return img, cap["z"][0]


def collect(a):
    from .bench2 import resolve_style, train_pool
    from .inspector import Inspector
    torch.set_num_threads(a.threads)
    m = C1Model.load(a.model, "cpu")
    ins = Inspector.from_dir(a.inspector, model=m)
    pool = train_pool()
    os.makedirs(a.out, exist_ok=True)
    os.makedirs(os.path.join(a.out, "img"), exist_ok=True)
    lat, scores, verdicts, meta = [], [], [], []
    t0 = time.time()
    for k, t in enumerate(pool):
        st = resolve_style(m, t["style"], a.style_fallback)
        zs, sc, vd = [], [], []
        for s in range(a.samples):
            seed = a.seed0 + 100 * k + s
            img, z = sample_with_latent(m, t["prompt"], seed, st)
            rep = ins.inspect(img, t["prompt"], st, model=m, words=False, styles=False)
            zs.append(z)
            sc.append(rep["overall"] if rep["overall"] is not None else 0.0)
            vd.append(rep["verdict"])
            img.save(os.path.join(a.out, "img", f"{k:03d}_{s}.png"))
        lat.append(torch.stack(zs))
        scores.append(sc)
        verdicts.append(vd)
        meta.append({**t, "style_used": st})
        if (k + 1) % 10 == 0:
            print(f"{k + 1}/{len(pool)} prompts, {time.time() - t0:.0f}s", flush=True)
    torch.save({"latents": torch.stack(lat), "scores": torch.tensor(scores), "verdicts": verdicts, "meta": meta,
                "model": m.card.get("version"), "samples": a.samples, "seed0": a.seed0,
                "inspector": "cvision-inspector-2", "style_fallback": a.style_fallback},
               os.path.join(a.out, "samples.pt"))
    s = np.array(scores)
    info = {"prompts": len(pool), "samples": a.samples, "mean": float(s.mean()), "mean_best": float(s.max(1).mean()),
            "best_minus_mean": float((s.max(1) - s.mean(1)).mean()), "seed_sd": float(s.std(1).mean()),
            "seconds": round(time.time() - t0)}
    json.dump(info, open(os.path.join(a.out, "collect_summary.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))


def build(data, min_margin: float, val_share: float, seed: int):
    S = data["scores"].numpy()
    P, N = S.shape
    rng = np.random.default_rng(seed)
    order = rng.permutation(P)
    nval = max(4, int(round(P * val_share)))
    val_p, tr_p = set(order[:nval].tolist()), order[nval:]
    pairs, val, sft = [], [], []
    for p in range(P):
        o = np.argsort(-S[p])
        cand = [(o[0], o[-1]), (o[1], o[-2]), (o[0], o[-2])] if N >= 4 else [(o[0], o[-1])]
        for w, l in cand:
            if S[p, w] - S[p, l] >= min_margin:
                (val if p in val_p else pairs).append((p, int(w), int(l), float(S[p, w] - S[p, l])))
        if p not in val_p and data["verdicts"][p][o[0]] != "fail":
            sft.append((p, int(o[0])))
    return pairs, val, sft, sorted(val_p)


def train(a):
    from .learn import add_lora, merge_lora, sha
    torch.set_num_threads(a.threads)
    torch.manual_seed(a.seed)
    rnd = random.Random(a.seed)
    vdir = os.path.join(a.out, a.version)
    if os.path.exists(vdir):
        raise SystemExit(f"{vdir} already exists: versions are never overwritten")
    data = torch.load(os.path.join(a.data, "samples.pt"), weights_only=False)
    if a.scores:
        # another ranking of the same samples (e.g. only the inspector areas that agree with outside judges);
        # the samples, latents and held-out split stay the same
        alt = torch.load(a.scores, weights_only=False)
        data = dict(data, scores=alt["scores"])
        print(f"ranking samples by {alt.get('name', a.scores)}", flush=True)
    pairs, val, sft, val_prompts = build(data, a.min_margin, a.val_share, a.seed)
    L, meta = data["latents"], data["meta"]
    print(f"train pairs {len(pairs)}, held-out pairs {len(val)} ({len(val_prompts)} prompts), "
          f"supervised winners {len(sft)}", flush=True)
    if len(pairs) < 8:
        raise SystemExit("too few pairs above the noise margin")
    m = C1Model.load(a.model, "cpu")
    ref = copy.deepcopy(m.unet).eval()
    for p in ref.parameters():
        p.requires_grad_(False)
    unet = m.unet.train()
    shift = float(unet.config.get("noise_shift", 1.0))   # train with the schedule this denoiser was made with
    for p in unet.parameters():
        p.requires_grad_(False)
    params = add_lora(unet, a.rank)
    if a.train_styles:
        unet.style.weight.requires_grad_(True)          # lets untrained style rows learn from winners
    text = m.text.eval()
    rp = torch.load(a.replay, weights_only=False)
    rlat, rcap, rsty = rp["latents"], rp["captions"], rp["styles"]
    vidx = np.random.default_rng(99).choice(len(rlat), min(128, len(rlat)), replace=False)

    def cond(texts, styles):
        ids, mk = m.tok.batch(texts)
        with torch.no_grad():
            tt = text(ids, mk)
        ctx, cm = unet.build_context(tt, mk)
        return ctx, cm, torch.tensor([m.style_id(s) for s in styles])

    def err(net, zt, t, v, ctx, cm, sty):
        return ((net(zt, t, sty, ctx, cm) - v) ** 2).mean(dim=(1, 2, 3))

    def dpo_terms(net, batch, gen=None):
        zw = torch.stack([L[p, w] for p, w, _, _ in batch])
        zl = torch.stack([L[p, l] for p, _, l, _ in batch])
        t = torch.rand(len(batch), generator=gen).clamp(0.05, 0.95)
        eps = torch.randn(zw.shape, generator=gen)
        al, sg = alpha_sigma(t, shift=shift)
        A, S = al[:, None, None, None], sg[:, None, None, None]
        ctx, cm, sty = cond([meta[p]["prompt"] for p, *_ in batch], [meta[p]["style_used"] for p, *_ in batch])
        ew = err(net, A * zw + S * eps, t, A * eps - S * zw, ctx, cm, sty)
        el = err(net, A * zl + S * eps, t, A * eps - S * zl, ctx, cm, sty)
        with torch.no_grad():
            rw = err(ref, A * zw + S * eps, t, A * eps - S * zw, ctx, cm, sty)
            rl = err(ref, A * zl + S * eps, t, A * eps - S * zl, ctx, cm, sty)
        return -((ew - rw) - (el - rl))

    @torch.no_grad()
    def val_pref():
        if not val:
            return None
        g = torch.Generator().manual_seed(123)
        acc = []
        for rep in range(3):
            for b0 in range(0, len(val), 16):
                acc.append((dpo_terms(unet, val[b0:b0 + 16], g) > 0).float())
        return float(torch.cat(acc).mean())

    @torch.no_grad()
    def base_val(net):
        g = torch.Generator().manual_seed(7)
        out = []
        for b0 in range(0, len(vidx), 32):
            ii = vidx[b0:b0 + 32]
            z0 = rlat[ii, 0].float()
            t = torch.rand(len(ii), generator=g).clamp(0.02, 0.98)
            eps = torch.randn(z0.shape, generator=g)
            al, sg = alpha_sigma(t, shift=shift)
            zt = al[:, None, None, None] * z0 + sg[:, None, None, None] * eps
            v = al[:, None, None, None] * eps - sg[:, None, None, None] * z0
            ctx, cm, sty = cond([rcap[i] for i in ii], [rsty[i] for i in ii])
            out.append(err(net, zt, t, v, ctx, cm, sty))
        return float(torch.cat(out).mean())

    before = base_val(ref)
    unet.eval()
    v0 = val_pref()
    unet.train()
    print(f"before: base-data loss {before:.4f}, held-out preference {v0}", flush=True)
    opt = torch.optim.AdamW([p for p in unet.parameters() if p.requires_grad], lr=a.lr, weight_decay=0.0)
    best = {"step": 0, "val": v0 if v0 is not None else 0.0, "state": None, "base": before}
    t0, step, log, bad = time.time(), 0, [], 0
    while time.time() - t0 < a.minutes * 60:
        sel = [pairs[i] for i in np.random.default_rng(step).choice(len(pairs), min(a.batch // 2, len(pairs)), replace=False)]
        inside = dpo_terms(unet, sel)
        dpo = -F.logsigmoid(a.beta * inside).mean()
        loss = dpo
        info = {"dpo": float(dpo.detach()), "pref_acc": float((inside.detach() > 0).float().mean())}
        if sft and a.sft_weight > 0:
            ss = [sft[i] for i in np.random.default_rng(10_000 + step).choice(len(sft), min(4, len(sft)), replace=False)]
            z0 = torch.stack([L[p, w] for p, w in ss])
            ctx, cm, sty = cond([meta[p]["prompt"] for p, _ in ss], [meta[p]["style_used"] for p, _ in ss])
            l_sft, _, _ = training_loss(lambda z, tt: unet(z, tt, sty, ctx, cm), z0, shift=shift)
            loss = loss + a.sft_weight * l_sft
            info["sft"] = float(l_sft)
        ri = np.random.default_rng(20_000 + step).choice(len(rlat), a.batch // 2)
        z0 = rlat[ri, rnd.randrange(rlat.shape[1])].float()
        ctx, cm, sty = cond([rcap[i] for i in ri], [rsty[i] for i in ri])
        l_rep, _, _ = training_loss(lambda z, tt: unet(z, tt, sty, ctx, cm), z0, shift=shift)
        loss = loss + a.replay_weight * l_rep
        info["replay"] = float(l_rep)
        opt.zero_grad()
        loss.backward()
        torch.nn.utils.clip_grad_norm_([p for p in unet.parameters() if p.requires_grad], 1.0)
        opt.step()
        step += 1
        if step % a.eval_every == 0:
            unet.eval()
            vp, bl = val_pref(), base_val(unet)
            unet.train()
            info.update(step=step, min=round((time.time() - t0) / 60, 1), val_pref=vp, base_loss=round(bl, 5))
            ok_base = bl <= before * 1.005
            if vp is not None and vp > best["val"] + 1e-6 and ok_base:
                best = {"step": step, "val": vp, "base": bl,
                        "state": {k: v.detach().clone() for k, v in unet.state_dict().items()}}
                bad = 0
            else:
                bad += 1
            info["kept_step"] = best["step"]
            log.append(info)
            print(json.dumps(info), flush=True)
            if bad >= a.patience:
                print("held-out preference stopped improving: early stop", flush=True)
                break
    if best["state"] is None:
        print("no step beat the starting point on held-out pairs: exporting nothing", flush=True)
        json.dump({"version": a.version, "exported": False, "log": log, "before": before, "val_before": v0},
                  open(os.path.join(a.data, f"train_{a.version}_log.json"), "w"), indent=1)
        return
    unet.load_state_dict(best["state"])
    unet.eval()
    merge_lora(unet)
    os.makedirs(vdir)
    for f in ("autoencoder.pt", "tokenizer.json", "config.json"):
        shutil.copy(os.path.join(a.model, f), os.path.join(vdir, f))
    torch.save({"unet": unet.state_dict(), "text": m.text.state_dict()}, os.path.join(vdir, "denoiser.pt"))
    parent = m.card
    card = {**{k: parent.get(k) for k in ("name", "trained_from_scratch", "third_party_pretrained_weights", "data",
                                          "styles_trained", "styles_untrained", "style_fallback", "limits")},
            "version": a.version, "parent": parent.get("version"),
            "created": datetime.datetime.utcnow().isoformat() + "Z",
            "self_improvement": {
                "method": f"self-training round v2: LoRA rank {a.rank} + Diffusion-DPO (beta {a.beta}) on the model's own "
                          f"native samples ranked by cvision-inspector-2 + supervised steps on each prompt's best "
                          f"sample + base replay; held-out-preference early stop; merged into the weights",
                "data": os.path.basename(os.path.normpath(a.data)), "ranking": a.scores or "inspector overall",
                "train_pairs": len(pairs),
                "heldout_pairs": len(val), "supervised_examples": len(sft), "min_margin": a.min_margin,
                "user_validated_only": False,
                "note": "learned from the system's own automatic judgement (inspector), not user-checked; "
                        "held-out judges were not used for training",
                "kept_step": best["step"], "steps_run": step, "heldout_pref_before": v0, "heldout_pref_kept": best["val"],
                "base_data_loss_before": before, "base_data_loss_kept": best["base"], "log": log},
            "status": "candidate (not promoted, not deployed)"}
    card["files"] = {f: sha(os.path.join(vdir, f)) for f in ("autoencoder.pt", "denoiser.pt", "tokenizer.json",
                                                             "config.json")}
    json.dump(card, open(os.path.join(vdir, "model_card.json"), "w"), indent=2)
    print(json.dumps({k: v for k, v in card["self_improvement"].items() if k != "log"}, indent=1))


def agree(a):
    """How well the training ranking (inspector) agrees with the held-out judges on the collected samples.
    Measurement only: the judges' numbers are never written into the training data."""
    from PIL import Image
    from .diagnose import spearman
    from .judges import Judges
    data = torch.load(os.path.join(a.data, "samples.pt"), weights_only=False)
    S = data["scores"].numpy()
    j = Judges(a.detectors)
    R, H = np.zeros_like(S), np.full_like(S, np.nan)
    for p in range(S.shape[0]):
        for k in range(S.shape[1]):
            jd = j.judge(Image.open(os.path.join(a.data, "img", f"{p:03d}_{k}.png")), data["meta"][p]["prompt"])
            R[p, k] = jd["recognisability"]
            if jd["prompt_hit"] is not None:
                H[p, k] = jd["prompt_hit"]
    rho = [spearman(S[p], R[p]) for p in range(len(S)) if np.std(R[p]) > 0 and np.std(S[p]) > 0]
    bw = [R[p, S[p].argmax()] >= R[p, S[p].argmin()] for p in range(len(S))]
    hits = [(H[p, S[p].argmax()], H[p, S[p].argmin()]) for p in range(len(S)) if not np.isnan(H[p]).any()]
    out = {"prompts": int(len(S)), "within_prompt_spearman_mean": float(np.mean(rho)),
           "best_vs_worst_recognisability_agrees": float(np.mean(bw)),
           "best_hit_rate": float(np.mean([h[0] for h in hits])) if hits else None,
           "worst_hit_rate": float(np.mean([h[1] for h in hits])) if hits else None,
           "mean_hit_rate": float(np.nanmean(H)) if not np.isnan(H).all() else None}
    json.dump(out, open(os.path.join(a.data, "agreement.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))


def rescore(a):
    """Rank the same collected samples by only those of CVision's OWN inspector measures that agree with the
    outside judges on TRAINING-pool prompts (area_agreement.json, made by scoring the collected samples once with
    both). The judges choose which own measures to trust; their numbers never enter the ranking or the training.
    Each chosen measure is turned into within-prompt ranks, weighted by its agreement."""
    rows = json.load(open(os.path.join(a.data, "area_rows.json")))
    ag = json.load(open(os.path.join(a.data, "area_agreement.json")))
    use = {k: v["recog_rho"] for k, v in ag.items()
           if k != "overall" and v.get("recog_rho") is not None and v["recog_rho"] >= a.min_rho and v["n"] >= 30}
    for item in (a.extra or []):
        # an own measure chosen for agreeing with the judge on a DIFFERENT question (e.g. prompt_accuracy vs the
        # judge's prompt-recognised hits), weighted by that agreement
        k, w = item.split(":")
        use[k] = float(w)
    if not use:
        raise SystemExit("no own measure agrees with the outside judges: nothing to rank by")
    data = torch.load(os.path.join(a.data, "samples.pt"), weights_only=False)
    P, N = data["scores"].shape
    out = np.zeros((P, N))
    for p in range(P):
        sub = sorted([r for r in rows if r["p"] == p], key=lambda r: r["k"])
        tot = np.zeros(N)
        for k, w in use.items():
            def val(r):
                if k == "defects_neg":
                    return -r["defects"]
                if k == "critic_realism":
                    return r["feats"].get("critic_realism", 0.0)
                return r["areas"].get(k, np.nan)
            v = np.array([val(r) for r in sub], float)
            if np.isnan(v).any() or v.std() == 0:
                continue
            tot += w * (np.argsort(np.argsort(v)) / (N - 1))
        out[p] = tot / sum(use.values())
    path = os.path.join(a.data, a.name)
    torch.save({"scores": torch.tensor(out, dtype=torch.float32), "name": "own measures that agree with outside judges",
                "weights": use}, path)
    print(json.dumps({"measures": use, "file": path}, indent=1))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("collect")
    c.add_argument("--model", required=True)
    c.add_argument("--inspector", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--samples", type=int, default=6)
    c.add_argument("--seed0", type=int, default=100_000)
    c.add_argument("--style-fallback", action="store_true")
    c.add_argument("--threads", type=int, default=4)
    t = sub.add_parser("train")
    t.add_argument("--model", required=True)
    t.add_argument("--data", required=True)
    t.add_argument("--replay", required=True)
    t.add_argument("--version", required=True)
    t.add_argument("--out", required=True)
    t.add_argument("--minutes", type=float, default=40)
    t.add_argument("--rank", type=int, default=16)
    t.add_argument("--beta", type=float, default=500.0)
    t.add_argument("--lr", type=float, default=1e-4)
    t.add_argument("--batch", type=int, default=16)
    t.add_argument("--sft-weight", type=float, default=0.5)
    t.add_argument("--replay-weight", type=float, default=1.0)
    t.add_argument("--min-margin", type=float, default=0.04)
    t.add_argument("--val-share", type=float, default=0.15)
    t.add_argument("--eval-every", type=int, default=100)
    t.add_argument("--patience", type=int, default=4)
    t.add_argument("--train-styles", action="store_true")
    t.add_argument("--scores", default=None, help="file with another ranking of the same samples")
    t.add_argument("--threads", type=int, default=4)
    t.add_argument("--seed", type=int, default=0)
    r = sub.add_parser("rescore")
    r.add_argument("--data", required=True)
    r.add_argument("--min-rho", type=float, default=0.05)
    r.add_argument("--extra", nargs="*", default=None, help="measure:weight added to the ranking")
    r.add_argument("--name", default="scores_aligned.pt")
    g = sub.add_parser("agree")
    g.add_argument("--data", required=True)
    g.add_argument("--detectors", required=True)
    a = ap.parse_args()
    {"collect": collect, "train": train, "agree": agree, "rescore": rescore}[a.cmd](a)


if __name__ == "__main__":
    main()
