"""Calibration: what the inspector's measurements look like on REAL pictures, so scores mean something.

  python -m cvision.selfeval.calibration --model DIR --owner SHARD... [--critic critic.pt] --out calibration.json

For every feature we store the sorted values from real images at the model's resolution. A generated image's score
on a feature is then a percentile against real images (see score_feature). Only numbers are stored, no pictures.
"""
from __future__ import annotations

import argparse
import json
import os
from typing import Dict, List

import numpy as np
from PIL import Image

from .analyzers import measure_all

# direction per feature: "lower" = lower is better, "higher" = higher is better, "two" = closest to real is best
DIRECTION = {
    "sharpness_lapvar": "two", "hf_energy": "two", "mf_energy": "two", "flat_tile_share": "lower",
    "local_detail_median": "two", "noise_sigma": "two",
    "lum_mean": "two", "rms_contrast": "two", "clip_highlights": "lower", "clip_shadows": "lower",
    "tonal_entropy": "higher", "light_coherence": "higher", "shadow_share": "two", "specular_blobs": "two",
    "cast_strength": "lower", "sat_mean": "two", "sat_extreme_share": "lower",
    "subject_to_thirds": "lower", "saliency_spread": "two", "subject_at_border": "lower", "long_lines": "two",
    "near_level_tilt_deg": "lower", "oblique_lines": "two", "vanishing_spread": "lower",
    "depth_sharpness_range": "two", "grid_peak_ratio": "lower", "banding": "lower", "blotch_tiles": "lower",
    "blotch_max": "lower", "repetition_peak": "lower", "background_edge_density": "two", "edge_density": "two",
    "critic_realism": "higher", "critic_worst_patch": "higher",
}


def score_feature(value: float, real_sorted: List[float], direction: str) -> float:
    r = np.asarray(real_sorted)
    if len(r) == 0:
        return float("nan")
    below = np.searchsorted(r, value, side="right") / len(r)      # share of real <= value
    above = 1 - np.searchsorted(r, value, side="left") / len(r)    # share of real >= value
    if direction == "lower":
        return float(above)
    if direction == "higher":
        return float(below)
    return float(min(1.0, 2 * min(below, above)))


def build(images: List[Image.Image], critic=None, model=None) -> Dict:
    feats: Dict[str, List[float]] = {}
    for im in images:
        m = measure_all(im)
        for k, v in m.features.items():
            if k.startswith("prompt_colour"):
                continue
            feats.setdefault(k, []).append(v)
    if critic is not None and model is not None:
        from .critic import roundtrip
        for b in range(0, len(images), 64):
            rt = roundtrip(model, images[b:b + 64])
            j = critic.judge(rt)
            feats.setdefault("critic_realism", []).extend(j["realism"].tolist())
            feats.setdefault("critic_worst_patch", []).extend(
                np.sort(j["map"].reshape(len(rt), -1), 1)[:, :6].mean(1).tolist())
    return {"n_images": len(images), "features": {k: sorted(float(x) for x in v) for k, v in feats.items()},
            "directions": DIRECTION}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--owner", nargs="+", required=True, help="real-picture shards (owner-supplied / open data)")
    ap.add_argument("--critic", default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max", type=int, default=1200)
    ap.add_argument("--real-overall", type=int, default=150, help="real pictures run through the whole inspector")
    ap.add_argument("--prompt-samples", type=int, default=120,
                    help="real captioned pictures used to calibrate prompt accuracy (C1 reading them)")
    a = ap.parse_args()
    from ..c1model.data import load_shards
    from ..c1model.model import C1Model
    model = C1Model.load(a.model, "cpu")
    imgs, metas = load_shards(a.owner)
    rng = np.random.default_rng(0)
    idx = rng.permutation(len(imgs))[:a.max]
    pics = [Image.fromarray(np.asarray(imgs[i])).resize((model.res, model.res), Image.BICUBIC) for i in idx]
    critic = None
    if a.critic:
        from .critic import C1Critic
        critic = C1Critic.load(a.critic)
    cal = build(pics, critic, model)
    if a.prompt_samples:
        from .understanding import C1Eye, calibrate
        eye = C1Eye(model)
        sub = idx[:a.prompt_samples]
        pc = calibrate(eye, [{"image": pics[k], "caption": metas[i]["caption"], "style": metas[i]["style"]}
                             for k, i in enumerate(sub)])
        cal["prompt"] = {"gains": sorted(pc["gains"]), "mean_rank": pc["mean_prompt_rank"], "n": pc["n"],
                         "note": "real pictures with their own captions; chance rank = 0.5"}
    if a.real_overall:
        # the whole inspector on real pictures: sets what "typical real" means for the verdict
        from .inspector import Inspector
        from .understanding import C1Eye
        ins = Inspector(cal, critic, C1Eye(model))
        ro = []
        for k, i in enumerate(idx[-a.real_overall:]):
            r = ins.inspect(pics[len(idx) - a.real_overall + k], metas[i]["caption"], metas[i]["style"], model=model,
                            words=False)
            ro.append(r["overall"])
        cal["real_overall"] = sorted(float(x) for x in ro if x is not None)
    cal["source"] = {"shards": [os.path.basename(os.path.dirname(os.path.normpath(s))) for s in a.owner],
                     "resolution": model.res, "model": model.card.get("version"),
                     "styles": {s: sum(1 for i in idx if metas[i]["style"] == s) for s in
                                sorted({metas[i]["style"] for i in idx})}}
    json.dump(cal, open(a.out, "w"))
    print(f"calibration from {len(pics)} real pictures -> {a.out}")


def refresh_real_overall(model_dir: str, inspector_dir: str, owner_dir: str, n: int = 150) -> Dict:
    """Re-run the CURRENT inspector (incl. phase-2 areas and anatomy) on real owner pictures and store what a
    typical real picture scores, so the verdict thresholds match the inspector version. Writes calibration.json."""
    from ..c1model.data import load_shards
    from ..c1model.model import C1Model
    from .inspector import INSPECTOR_VERSION, Inspector
    model = C1Model.load(model_dir, "cpu")
    ins = Inspector.from_dir(inspector_dir, model=model)
    from .quality import shard_dirname
    sd = shard_dirname(model.res)
    shards = [os.path.join(owner_dir, d, sd) for d in sorted(os.listdir(owner_dir))
              if os.path.isdir(os.path.join(owner_dir, d, sd))]
    imgs, metas = load_shards(shards)
    idx = np.random.default_rng(5).permutation(len(imgs))[:n]
    ro = []
    for i in idx:
        pic = Image.fromarray(np.asarray(imgs[i])).resize((model.res, model.res), Image.BICUBIC)
        r = ins.inspect(pic, metas[i]["caption"], metas[i]["style"], model=model, words=False, styles=False)
        if r["overall"] is not None:
            ro.append(r["overall"])
    path = os.path.join(inspector_dir, "calibration.json")
    cal = json.load(open(path))
    cal.setdefault("real_overall_history", {})[cal.get("real_overall_version", "cvision-inspector-1")] = cal.get("real_overall")
    cal["real_overall"] = sorted(float(x) for x in ro)
    cal["real_overall_version"] = INSPECTOR_VERSION
    cal["real_overall_note"] = "inspect(words=False, styles=False), as bench2 and selftrain call it"
    json.dump(cal, open(path, "w"))
    return {"n": len(ro), "median": float(np.median(ro)), "p25": float(np.percentile(ro, 25)),
            "p3": float(np.percentile(ro, 3))}


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "refresh":
        # python -m cvision.selfeval.calibration refresh MODEL_DIR INSPECTOR_DIR OWNER_DIR
        print(json.dumps(refresh_real_overall(sys.argv[2], sys.argv[3], sys.argv[4]), indent=1))
    else:
        main()
