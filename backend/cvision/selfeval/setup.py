"""Build the self-check for a C1 version in one go (needed once per new version / picture size).

  python -m cvision.selfeval.setup --model MODELS/c1-v0.3 --replay replay_c1-v0.3.pt \
      --owner OWNER/*/shard272 --inspector-root SELF_DIR/inspector --bench-dir SELF_DIR/bench [--n-fake 1600]

Steps (each skipped when its output already exists, so a stopped run can be restarted):
  1. critic data: real pictures (base replay decoded + owner crops, both through this version's autoencoder) and
     this version's own generations
  2. train C1-Critic on them (held-out AUC recorded)
  3. calibration against the real pictures (+ prompt reading + whole-inspector scores on real pictures)
  4. benchmark this version with its new inspector
Output: SELF_DIR/inspector/<version>/ (critic.pt, calibration.json, setup.json) and bench/bench_<version>.json.
The engine picks <version>/ automatically for that version.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time


def run(args, log):
    print("+", " ".join(args), flush=True)
    t = time.time()
    with open(log, "a") as f:
        r = subprocess.run([sys.executable, "-m"] + args, stdout=f, stderr=subprocess.STDOUT)
    if r.returncode:
        raise SystemExit(f"step failed ({' '.join(args[:2])}); see {log}")
    return round((time.time() - t) / 60, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--owner", nargs="+", required=True)
    ap.add_argument("--inspector-root", required=True)
    ap.add_argument("--bench-dir", required=True)
    ap.add_argument("--work", default=None)
    ap.add_argument("--n-fake", type=int, default=1600)
    ap.add_argument("--n-real", type=int, default=2400)
    ap.add_argument("--critic-minutes", type=float, default=18)
    ap.add_argument("--seeds", type=int, default=3)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    version = json.load(open(os.path.join(a.model, "model_card.json"))).get("version") or os.path.basename(
        os.path.normpath(a.model))
    out = os.path.join(a.inspector_root, version)
    work = a.work or os.path.join(out, "_work")
    os.makedirs(work, exist_ok=True)
    os.makedirs(a.bench_dir, exist_ok=True)
    log = os.path.join(out, "setup.log")
    rec = {"version": version, "model": a.model, "steps": {}}
    th = ["--threads", str(a.threads)]
    if not os.path.exists(os.path.join(work, "critic_data", "fake.npy")):
        rec["steps"]["critic_data_min"] = run(
            ["cvision.selfeval.critic", "make-data", "--model", a.model, "--replay", a.replay, "--owner", *a.owner,
             "--out", os.path.join(work, "critic_data"), "--n-fake", str(a.n_fake), "--n-real", str(a.n_real)] + th, log)
    if not os.path.exists(os.path.join(out, "critic.pt")):
        rec["steps"]["critic_train_min"] = run(
            ["cvision.selfeval.critic", "train", "--data", os.path.join(work, "critic_data"), "--out",
             os.path.join(out, "critic.pt"), "--minutes", str(a.critic_minutes)] + th, log)
    if not os.path.exists(os.path.join(out, "calibration.json")):
        rec["steps"]["calibration_min"] = run(
            ["cvision.selfeval.calibration", "--model", a.model, "--owner", *a.owner, "--critic",
             os.path.join(out, "critic.pt"), "--out", os.path.join(out, "calibration.json")], log)
    bench = os.path.join(a.bench_dir, f"bench_{version}.json")
    if not os.path.exists(bench):
        rec["steps"]["bench_min"] = run(
            ["cvision.selfeval.bench", "--model", a.model, "--inspector", out, "--replay", a.replay,
             "--seeds", str(a.seeds), "--out", bench] + th, log)
    from .critic import C1Critic
    rec["critic"] = C1Critic.load(os.path.join(out, "critic.pt")).extra
    cal = json.load(open(os.path.join(out, "calibration.json")))
    rec["calibration"] = {"real_pictures": cal.get("n_images"), "prompt": {k: v for k, v in (cal.get("prompt") or {}).items()
                                                                           if k != "gains"}}
    b = json.load(open(bench))
    rec["bench"] = {k: b.get(k) for k in ("mean_overall", "verdicts", "mean_defects", "mean_prompt", "mean_realism",
                                          "diversity", "base_data_loss")}
    json.dump(rec, open(os.path.join(out, "setup.json"), "w"), indent=2)
    print(json.dumps(rec, indent=2))


if __name__ == "__main__":
    main()
