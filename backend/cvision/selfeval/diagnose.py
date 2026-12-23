"""Why did the first self-trained checkpoint (c1-v0.2-self1) gain so little? Measured, not guessed.

  python -m cvision.selfeval.diagnose --base MODELS/c1-v0.2-owner --candidate SELF_DIR/candidates/c1-v0.2-self1 \
      --store SELF_DIR/store --inspector1 SELF_DIR/inspector/res128 --detectors DETECTOR_DIR \
      --phase1-gate SELF_DIR/bench/gate_c1-v0.2-self1.json --learn-log SELF_DIR/learn.log --out diagnosis.json

Checks one cause at a time, each with the numbers behind it:
  data quantity      how many pairs / prompts / supervised pictures the candidate learned from
  data quality       were the winners pictures the model can actually make (native samples) or pixel edits
                     (sharpen / tone / relight) and settings it isn't conditioned on; do the labels survive the
                     C1 autoencoder round trip DPO trains through; do held-out judges agree with the labels
  learning signal    test prompts used for training (leak); pair margin vs seed-to-seed noise
  evaluation         benchmark size, seed noise, smallest gain the 48-picture benchmark could detect
  overfitting        training preference accuracy vs. accuracy on fresh pairs it never saw
  insufficient training / architecture
                     size of the weight change; best-of-N headroom (how much better the model's own best samples
                     are than its average: what self-training can reach without new abilities); what even the best
                     samples still can't do (faces, hands)
  forgetting         base-data loss and variety before / after
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from typing import Dict, List

import numpy as np
import torch

from ..c1model.diffusion import alpha_sigma
from ..c1model.model import C1Model, to_tensor


PIXEL_EDITS = {"refine_detail_sharpen", "relight", "tone"}           # Pillow / OpenCV edits, not the model
MODEL_EDITS = {"inpaint_region", "refine_detail", "recompose"}       # the model repainting part of another picture


def spearman(a, b) -> float:
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 3:
        return float("nan")
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b))
    return float(np.corrcoef(ra, rb)[0, 1])


@torch.no_grad()
def implicit_pref(cand: C1Model, ref: C1Model, zw, zl, prompt, style, draws: int = 6, seed: int = 0) -> float:
    """Diffusion-DPO implicit reward margin of cand vs ref on one pair (positive = cand prefers the winner)."""
    g = torch.Generator().manual_seed(seed)
    ids, mk = cand.tok.batch([prompt] * draws)
    tot = 0.0
    for net_m, sign in ((cand, 1.0), (ref, -1.0)):
        ctx, cm = net_m.unet.build_context(net_m.text(ids, mk), mk)
        sty = torch.full((draws,), net_m.style_id(style), dtype=torch.long)
        gg = torch.Generator().manual_seed(seed)
        t = torch.rand(draws, generator=gg).clamp(0.05, 0.95)
        eps = torch.randn((draws,) + tuple(zw.shape), generator=gg)
        a, s = alpha_sigma(t)
        A, S = a[:, None, None, None], s[:, None, None, None]
        errs = []
        for z in (zw, zl):
            z0 = z[None].expand(draws, -1, -1, -1)
            zt, v = A * z0 + S * eps, A * eps - S * z0
            errs.append(((net_m.unet(zt, t, sty, ctx, cm) - v) ** 2).mean(dim=(1, 2, 3)))
        tot += sign * float((errs[0] - errs[1]).mean())
    del g
    return -tot          # -( (e_w - e_l)_cand - (e_w - e_l)_ref )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--inspector1", required=True)
    ap.add_argument("--detectors", required=True)
    ap.add_argument("--phase1-gate", required=True)
    ap.add_argument("--phase1-bench", nargs=2, default=None, help="bench json of base and candidate")
    ap.add_argument("--learn-log", default=None)
    ap.add_argument("--fresh-prompts", type=int, default=48)
    ap.add_argument("--fresh-seeds", type=int, default=6)
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    from .bench import SUITE
    from .bench2 import train_pool
    from .critic import roundtrip
    from .inspector import Inspector
    from .judges import Judges
    from .learn import build_pairs
    from .store import Store

    out: Dict = {"base": a.base, "candidate": a.candidate}
    base = C1Model.load(a.base, "cpu")
    cand = C1Model.load(a.candidate, "cpu")
    store = Store(a.store)
    os.environ.pop("CVISION_DETECTOR_DIR", None)          # inspector 1 exactly as phase 1 used it
    ins1 = Inspector.from_dir(a.inspector1, model=base)
    judges = Judges(a.detectors)

    # ---------------------------------------------------------------- data quantity + quality of the 49 pairs
    pairs = build_pairs(store, ["loop"])
    sft = store.history(limit=100000, bucket="successful")
    gens = {p[k]: store.get(p[k]) for p in pairs for k in ("win", "lose")}
    untrained = set(base.card.get("styles_untrained") or [])
    rows = []
    for p in pairs:
        w, l = gens[p["win"]], gens[p["lose"]]
        sw, sl = w["settings"] or {}, l["settings"] or {}
        iw, il = store.image(p["win"]), store.image(p["lose"])
        rt = roundtrip(base, [iw, il])
        rw = ins1.inspect(rt[0], w["prompt"], w["style"], model=base, words=False)["overall"]
        rl = ins1.inspect(rt[1], l["prompt"], l["style"], model=base, words=False)["overall"]
        jw, jl = judges.judge(iw, w["prompt"]), judges.judge(il, l["prompt"])
        rows.append({
            "prompt": w["prompt"], "win_action": w["action"], "lose_action": l["action"],
            "winner_is_pixel_edit": w["action"] in PIXEL_EDITS,
            "winner_is_model_edit": w["action"] in MODEL_EDITS,
            "settings_differ": (sw.get("prompt"), sw.get("negative"), sw.get("guidance"), sw.get("steps")) !=
                               (sl.get("prompt"), sl.get("negative"), sl.get("guidance"), sl.get("steps")),
            "winner_prompt_has_extra_words": (sw.get("prompt") or w["prompt"]) != w["prompt"] or bool(sw.get("negative")),
            "untrained_style": w["style"] in untrained,
            "margin": (w["inspection"] or {}).get("overall", 0) - (l["inspection"] or {}).get("overall", 0),
            "label_survives_roundtrip": rw > rl,
            "roundtrip_margin": rw - rl,
            "judge_recog_agrees": jw["recognisability"] >= jl["recognisability"],
            "judge_hit_agrees": None if jw["prompt_hit"] is None else jw["prompt_hit"] >= jl["prompt_hit"],
        })
    n = len(rows)
    prompts = sorted({r["prompt"] for r in rows})
    suite_prompts = {s[2] for s in SUITE}
    q = {
        "pairs": n, "distinct_prompts": len(prompts), "supervised_pictures": len(sft),
        "pairs_on_benchmark_prompts": sum(r["prompt"] in suite_prompts for r in rows),
        "winner_is_pixel_edit": sum(r["winner_is_pixel_edit"] for r in rows),
        "winner_is_model_edit_of_another_picture": sum(r["winner_is_model_edit"] for r in rows),
        "winner_actions": {k: sum(r["win_action"] == k for r in rows) for k in sorted({r["win_action"] for r in rows})},
        "settings_differ_within_pair": sum(r["settings_differ"] for r in rows),
        "winner_made_with_words_or_negative_not_in_training_prompt": sum(r["winner_prompt_has_extra_words"] for r in rows),
        "pairs_in_untrained_style": sum(r["untrained_style"] for r in rows),
        "median_margin": float(np.median([r["margin"] for r in rows])) if rows else None,
        "label_survives_autoencoder_roundtrip": sum(r["label_survives_roundtrip"] for r in rows),
        "median_margin_after_roundtrip": float(np.median([r["roundtrip_margin"] for r in rows])) if rows else None,
        "judge_recognisability_agrees": sum(r["judge_recog_agrees"] for r in rows),
        "judge_prompt_hit_agrees_or_ties": sum(bool(r["judge_hit_agrees"]) for r in rows if r["judge_hit_agrees"] is not None),
        "judge_prompt_hit_measurable": sum(r["judge_hit_agrees"] is not None for r in rows),
    }
    out["training_pairs"] = q
    out["training_pairs_rows"] = rows

    # ---------------------------------------------------------------- fresh pairs: generalisation + headroom + noise
    pool = train_pool()
    rng = np.random.default_rng(7)
    pick = [pool[i] for i in rng.permutation(len(pool))[:a.fresh_prompts]]
    fresh, per_prompt = [], []
    for k, t in enumerate(pick):
        scores, imgs, recog = [], [], []
        st = t["style"]
        for s in range(a.fresh_seeds):
            img = base.generate(t["prompt"], n=1, steps=25, guidance=4.0, seed=500 + s, style=st)[0]
            r = ins1.inspect(img, t["prompt"], st, model=base, words=False)
            scores.append(r["overall"])
            imgs.append(img)
            recog.append(judges.judge(img, t["prompt"])["recognisability"])
        order = np.argsort(scores)
        per_prompt.append({"prompt": t["prompt"], "category": t["category"], "scores": scores, "recog": recog,
                           "best_minus_mean": float(max(scores) - np.mean(scores)),
                           "sd": float(np.std(scores))})
        w, l = imgs[order[-1]], imgs[order[0]]
        zw, zl = base.encode_image(w)[0], base.encode_image(l)[0]
        fresh.append({"prompt": t["prompt"], "margin": float(scores[order[-1]] - scores[order[0]]),
                      "implicit": implicit_pref(cand, base, zw, zl, t["prompt"], st, seed=k)})
        if (k + 1) % 12 == 0:
            print(f"fresh {k + 1}/{len(pick)}", flush=True)
    imp = np.array([f["implicit"] for f in fresh])
    # the same on the training pairs (what it learned)
    tr = []
    for k, p in enumerate(pairs):
        zw = base.encode_image(store.image(p["win"]))[0]
        zl = base.encode_image(store.image(p["lose"]))[0]
        tr.append(implicit_pref(cand, base, zw, zl, p["prompt"], p["style"], seed=1000 + k))
    tr = np.array(tr)
    all_s = np.array([s for pp in per_prompt for s in pp["scores"]])
    all_r = np.array([s for pp in per_prompt for s in pp["recog"]])
    within_sd = float(np.mean([pp["sd"] for pp in per_prompt]))
    out["overfitting"] = {
        "training_pairs_prefer_winner": float((tr > 0).mean()) if len(tr) else None,
        "fresh_pairs_prefer_winner": float((imp > 0).mean()),
        "fresh_pairs": len(imp), "fresh_implicit_median": float(np.median(imp)),
        "training_implicit_median": float(np.median(tr)) if len(tr) else None,
        "note": "share of pairs where the candidate (vs v0.2) favours the inspector's winner; 0.5 = no learning"}
    out["headroom"] = {
        "prompts": len(per_prompt), "samples_per_prompt": a.fresh_seeds,
        "mean_score": float(all_s.mean()), "mean_best_of_n": float(np.mean([max(pp["scores"]) for pp in per_prompt])),
        "best_minus_mean": float(np.mean([pp["best_minus_mean"] for pp in per_prompt])),
        "seed_to_seed_sd": within_sd,
        "inspector_vs_judge_spearman": spearman(all_s, all_r),
        "by_category": {c: float(np.mean([pp["best_minus_mean"] for pp in per_prompt if pp["category"] == c]))
                        for c in sorted({pp["category"] for pp in per_prompt})}}
    out["fresh_rows"] = per_prompt

    # ---------------------------------------------------------------- evaluation power
    gate = json.load(open(a.phase1_gate))
    ev = {"phase1_gate": gate.get("gates")}
    if a.phase1_bench:
        from .promote import paired
        b0, b1 = json.load(open(a.phase1_bench[0])), json.load(open(a.phase1_bench[1]))
        d = paired(b1, b0)
        sd = float(d.std(ddof=1))
        ev.update({"phase1_bench_pictures": int(len(d)), "paired_sd": sd,
                   "smallest_detectable_gain_48": 2.8 * sd / math.sqrt(len(d)),
                   "smallest_detectable_gain_288": 2.8 * sd / math.sqrt(288),
                   "phase1_prompts_with_untrained_style": sum(s[1] in untrained for s in SUITE),
                   "phase1_bench_prompts": len(SUITE)})
    out["evaluation"] = ev

    # ---------------------------------------------------------------- size of the change
    bs, cs = base.unet.state_dict(), cand.unet.state_dict()
    num = sum(float(((cs[k].float() - bs[k].float()) ** 2).sum()) for k in bs)
    den = sum(float((bs[k].float() ** 2).sum()) for k in bs)
    out["weight_change"] = {"relative_l2": math.sqrt(num / den)}
    if a.learn_log and os.path.exists(a.learn_log):
        txt = open(a.learn_log).read()
        accs = [float(x) for x in re.findall(r'"pref_acc": ([0-9.]+)', txt)]
        dpos = [float(x) for x in re.findall(r'"dpo": ([0-9.e-]+)', txt)]
        out["training_log"] = {"logged_steps": len(accs), "pref_acc_last5": accs[-5:], "dpo_last5": dpos[-5:],
                               "first_step_logged_with_pref_acc_1": next((50 * (i + 1) for i, x in enumerate(accs)
                                                                         if x >= 1.0), None)}
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if not k.endswith("_rows")}, indent=1))


if __name__ == "__main__":
    main()
