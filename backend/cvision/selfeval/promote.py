"""Promotion gate and rollback for C1 versions. A new checkpoint only serves after it measures better.

  python -m cvision.selfeval.promote check   --models MODELS --candidate bench_new.json --current bench_cur.json
                                             [--original bench_v01.json]
  python -m cvision.selfeval.promote promote --models MODELS --candidate bench_new.json --current bench_cur.json
  python -m cvision.selfeval.promote rollback --models MODELS
  python -m cvision.selfeval.promote status  --models MODELS

MODELS/champion.json says which version serves (the C1 service reads it before registry "latest"), with the full
history, so any earlier version can be put back. Version folders are never deleted or overwritten.

Gates (all must pass; same prompts and seeds, compared item by item):
  1. overall inspection score higher, and the 95% bootstrap interval of the paired difference is above 0
  2. defects per picture not up by more than 0.1
  3. prompt accuracy not down by more than 0.02
  4. base-data denoising loss not up by more than 1% (nothing forgotten)
  5. diversity not down by more than 10% (no collapse onto a few safe pictures)
  6. previously failed pictures: not worse than the current model on them (when there are any)
  7. user-approved looks: similarity not down by more than 0.02 (when there are any)
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
from typing import Dict, Optional

import numpy as np


def paired(cand: Dict, cur: Dict, key="overall"):
    a = {i["key"]: i[key] for i in cand["items"] if i.get(key) is not None}
    b = {i["key"]: i[key] for i in cur["items"] if i.get(key) is not None}
    ks = sorted(set(a) & set(b))
    return np.array([a[k] - b[k] for k in ks])


def bootstrap(d: np.ndarray, n: int = 4000, seed: int = 0):
    rng = np.random.default_rng(seed)
    means = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def check(cand: Dict, cur: Dict, original: Optional[Dict] = None) -> Dict:
    d = paired(cand, cur)
    lo, hi = bootstrap(d) if len(d) else (0.0, 0.0)
    gates = []

    def gate(name, ok, detail):
        gates.append({"gate": name, "pass": bool(ok), "detail": detail})

    gate("overall score better", d.mean() > 0 and lo > 0,
         f"mean change {d.mean():+.4f} over {len(d)} paired pictures, 95% interval [{lo:+.4f}, {hi:+.4f}]")
    gate("defects not up", cand["mean_defects"] <= cur["mean_defects"] + 0.1,
         f"{cur['mean_defects']:.2f} -> {cand['mean_defects']:.2f} per picture")
    gate("prompt accuracy kept", cand["mean_prompt"] >= cur["mean_prompt"] - 0.02,
         f"{cur['mean_prompt']:.3f} -> {cand['mean_prompt']:.3f}")
    gate("nothing forgotten", cand["base_data_loss"] <= cur["base_data_loss"] * 1.01,
         f"base-data loss {cur['base_data_loss']:.4f} -> {cand['base_data_loss']:.4f}")
    gate("variety kept", cand["diversity"] >= cur["diversity"] * 0.9,
         f"diversity {cur['diversity']:.3f} -> {cand['diversity']:.3f}")
    pf_c, pf_o = (cand.get("previously_failed") or {}), (cur.get("previously_failed") or {})
    if pf_c.get("n") and pf_o.get("n"):
        gate("previously failed not worse", pf_c["mean_new"] >= pf_o["mean_new"] - 0.005,
             f"{pf_o['mean_new']:.3f} -> {pf_c['mean_new']:.3f} on {pf_c['n']} pictures")
    ua_c, ua_o = (cand.get("user_approved") or {}), (cur.get("user_approved") or {})
    if ua_c.get("n") and ua_o.get("n"):
        gate("approved looks kept", ua_c["mean_similarity"] >= ua_o["mean_similarity"] - 0.02,
             f"{ua_o['mean_similarity']:.3f} -> {ua_c['mean_similarity']:.3f}")
    res = {"candidate": cand["model"], "current": cur["model"], "promote": all(g["pass"] for g in gates),
           "gates": gates, "mean_overall": {"current": cur["mean_overall"], "candidate": cand["mean_overall"]}}
    if original:
        res["mean_overall"]["original"] = original["mean_overall"]
    return res


def _champ_path(models):
    return os.path.join(models, "champion.json")


def load_champion(models: str) -> Dict:
    p = _champ_path(models)
    if os.path.exists(p):
        return json.load(open(p))
    return {"champion": None, "history": []}


def save_champion(models: str, c: Dict):
    tmp = _champ_path(models) + ".tmp"
    json.dump(c, open(tmp, "w"), indent=2)
    os.replace(tmp, _champ_path(models))


def set_champion(models: str, version: str, reason: str, evidence: Optional[Dict] = None):
    if not os.path.isdir(os.path.join(models, version)):
        raise SystemExit(f"no version folder {version}")
    c = load_champion(models)
    c["history"].append({"version": version, "from": c.get("champion"), "at": datetime.datetime.utcnow().isoformat() + "Z",
                         "reason": reason, "evidence": evidence})
    c["champion"] = version
    save_champion(models, c)
    # keep the C1 service's registry listing the version (it serves only listed versions)
    reg_p = os.path.join(models, "registry.json")
    reg = json.load(open(reg_p)) if os.path.exists(reg_p) else {"model": "CreatorOne C1", "versions": []}
    if version not in {v["version"] for v in reg["versions"]}:
        reg["versions"].append({"version": version})
    json.dump(reg, open(reg_p, "w"), indent=2)
    return c


def rollback(models: str) -> Dict:
    c = load_champion(models)
    if not c["history"] or not c["history"][-1].get("from"):
        raise SystemExit("nothing to roll back to")
    prev = c["history"][-1]["from"]
    return set_champion(models, prev, f"rollback from {c['champion']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["check", "promote", "rollback", "status", "init"])
    ap.add_argument("--models", required=True)
    ap.add_argument("--candidate")
    ap.add_argument("--current")
    ap.add_argument("--original")
    ap.add_argument("--version", help="for init: the version that serves now")
    a = ap.parse_args()
    if a.cmd == "status":
        print(json.dumps(load_champion(a.models), indent=2))
        return
    if a.cmd == "init":
        c = load_champion(a.models)
        if c["champion"]:
            raise SystemExit(f"champion already set: {c['champion']}")
        print(json.dumps(set_champion(a.models, a.version, "starting point"), indent=2))
        return
    if a.cmd == "rollback":
        print(json.dumps(rollback(a.models), indent=2))
        return
    cand, cur = json.load(open(a.candidate)), json.load(open(a.current))
    orig = json.load(open(a.original)) if a.original else None
    res = check(cand, cur, orig)
    print(json.dumps(res, indent=2))
    if a.cmd == "promote":
        champ = load_champion(a.models)["champion"]
        if champ and champ != cur["model"]:
            raise SystemExit(f"--current must be the serving version ({champ}), got {cur['model']}")
        if not res["promote"]:
            raise SystemExit("not promoted: a gate failed (the current version keeps serving)")
        set_champion(a.models, cand["model"], "passed every gate", res)
        print(f"promoted {cand['model']}")


if __name__ == "__main__":
    main()
