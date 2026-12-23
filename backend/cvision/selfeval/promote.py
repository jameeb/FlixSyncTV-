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
from typing import Dict, List, Optional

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



# ---------------------------------------------------------------------------------------------------- phase-2 gates
def _by_test(cand: Dict, cur: Dict, key="overall"):
    a = {i["key"]: i for i in cand["items"]}
    b = {i["key"]: i for i in cur["items"]}
    ks = sorted(set(a) & set(b))
    return [(a[k], b[k]) for k in ks]


def cluster_bootstrap(pairs, n: int = 4000, seed: int = 0, value=lambda x, y: x["overall"] - y["overall"]):
    """Bootstrap over TESTS (a test's seeds stay together), so repeated seeds don't count as independent."""
    by_test: Dict[str, List[float]] = {}
    for x, y in pairs:
        if x.get("overall") is None or y.get("overall") is None:
            continue
        by_test.setdefault(x["test"], []).append(value(x, y))
    tm = np.array([np.mean(v) for v in by_test.values()])
    if not len(tm):
        return 0.0, 0.0, 0.0
    rng = np.random.default_rng(seed)
    means = tm[rng.integers(0, len(tm), (n, len(tm)))].mean(1)
    return float(tm.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def check_v2(cand: Dict, cur: Dict, cat_floor: float = -0.01) -> Dict:
    """Promotion gate for bench2 results. Every gate must pass. A newer checkpoint is never promoted for being newer."""
    pairs = _by_test(cand, cur)
    gates = []

    def gate(name, ok, detail):
        gates.append({"gate": name, "pass": bool(ok), "detail": detail})

    m, lo, hi = cluster_bootstrap(pairs)
    gate("overall quality better", m > 0 and lo > 0,
         f"mean change {m:+.4f} over {len({x['test'] for x, _ in pairs})} tests x {len(cand['seeds'])} seeds, "
         f"95% interval [{lo:+.4f}, {hi:+.4f}]")
    seed_gain = {}
    for s in cand["seeds"]:
        d = [x["overall"] - y["overall"] for x, y in pairs if x["seed"] == s and x["overall"] is not None
             and y["overall"] is not None]
        seed_gain[s] = float(np.mean(d)) if d else 0.0
    gate("better on every seed (repeatable)", all(v > 0 for v in seed_gain.values()),
         ", ".join(f"seed {s}: {v:+.4f}" for s, v in seed_gain.items()))
    cat_res, improved = {}, 0
    for c in cand["by_category"]:
        cp = [(x, y) for x, y in pairs if x["category"] == c]
        cm, clo, chi = cluster_bootstrap(cp)
        cat_res[c] = {"change": round(cm, 4), "low": round(clo, 4), "high": round(chi, 4)}
        improved += cm > 0
    worst = min(cat_res, key=lambda c: cat_res[c]["low"])
    gate("no category gets measurably worse", all(v["low"] >= cat_floor for v in cat_res.values()),
         f"worst lower bound {worst} {cat_res[worst]['low']:+.4f} (floor {cat_floor:+.2f})")
    gate("most categories improve", improved >= (len(cat_res) + 1) // 2, f"{improved} of {len(cat_res)} improve")
    co, ko = cand["overall"], cur["overall"]
    gate("defects not up", co["mean_defects"] <= ko["mean_defects"] + 0.1,
         f"{ko['mean_defects']:.2f} -> {co['mean_defects']:.2f} per picture")
    was_pass = [(x, y) for x, y in pairs if y["verdict"] == "pass"]
    kept = sum(x["verdict"] == "pass" for x, _ in was_pass)
    gate("earlier successes kept", not was_pass or kept >= 0.9 * len(was_pass),
         f"{kept} of {len(was_pass)} pictures that passed before still pass")
    lost = {c: cur["by_category"][c]["pass"] - cand["by_category"][c]["pass"] for c in cand["by_category"]}
    gate("no category loses passes", all(v <= 1 for v in lost.values()),
         ", ".join(f"{c} {-v:+d}" for c, v in lost.items() if v))
    for k, lab in (("judge_prompt_hit", "held-out judge: prompt recognised"),
                   ("judge_recognisability", "held-out judge: recognisable picture")):
        if co.get(k) is not None and ko.get(k) is not None:
            gate(lab + " not worse", co[k] >= ko[k] - 0.02, f"{ko[k]:.3f} -> {co[k]:.3f}")
    for k, lab, worse in (("face_found_rate", "faces drawn when asked", "down"),
                          ("hand_found_rate", "hands drawn when asked", "down"),
                          ("body_found_rate", "people drawn when asked", "down"),
                          ("hands_with_extra_fingers", "hands with extra fingers", "up")):
        if co.get(k) is not None and ko.get(k) is not None:
            ok = co[k] >= ko[k] - 0.02 if worse == "down" else co[k] <= ko[k] + 0.02
            gate(lab + (" not down" if worse == "down" else " not up"), ok, f"{ko[k]:.3f} -> {co[k]:.3f}")
    re_c, re_o = cand["by_category"].get("reference_editing", {}), cur["by_category"].get("reference_editing", {})
    for k, lab in (("judge_reference_similarity", "edits keep the reference (held-out embedding)"),
                   ("face_identity", "edits keep the face identity")):
        if re_c.get(k) is not None and re_o.get(k) is not None:
            gate(lab, re_c[k] >= re_o[k] - 0.02, f"{re_o[k]:.3f} -> {re_c[k]:.3f}")
    gate("nothing forgotten", cand["base_data_loss"] <= cur["base_data_loss"] * 1.01,
         f"base-data loss {cur['base_data_loss']:.4f} -> {cand['base_data_loss']:.4f}")
    # Jamee's bar (Dec 23): a test under 80 fails; every category needs 8+ of 10 tests at 80 or more
    from .bench2 import BAR_SHARE, bar_check
    ref = (cand.get("bar") or {}).get("real_median_overall")
    floors = (cand.get("bar") or {}).get("frame_floors")
    rates = {c: float(np.mean([bar_check(i, ref, floors)["bar_pass"] if ref else False
                               for i in cand["items"] if i["category"] == c])) for c in cand["by_category"]}
    gate("Jamee's bar: 8 of 10 tests score 80+ in every category (typical real photo = 90; faces, hands, bodies, detail, shapes, identity no worse than the weakest quarter of real photos)", all(v >= BAR_SHARE for v in rates.values()),
         ", ".join(f"{c} {v * 100:.0f}%" for c, v in rates.items()))
    if cand.get("diversity") and cur.get("diversity"):
        gate("variety kept", cand["diversity"] >= cur["diversity"] * 0.9,
             f"diversity {cur['diversity']:.3f} -> {cand['diversity']:.3f}")
    return {"candidate": cand["model"], "current": cur["model"], "bench": "cvision-bench-2",
            "promote": all(g["pass"] for g in gates), "gates": gates, "by_category": cat_res,
            "seed_gain": seed_gain, "mean_overall": {"current": ko["mean_overall"], "candidate": co["mean_overall"]}}


def dev_promote(path: str, version: str, result: Dict, production: str = "c1-v0.2-owner") -> Dict:
    """Development champion pointer (not serving, not deployed). The production-safe checkpoint stays as named."""
    c = json.load(open(path)) if os.path.exists(path) else {"production_safe": production, "dev_champion": production,
                                                             "history": []}
    c["history"].append({"at": datetime.datetime.utcnow().isoformat() + "Z", "candidate": version,
                         "promoted": bool(result["promote"]), "from": c["dev_champion"],
                         "failed_gates": [g["gate"] for g in result["gates"] if not g["pass"]]})
    if result["promote"]:
        c["dev_champion"] = version
    json.dump(c, open(path, "w"), indent=2)
    return c


def main2():
    """python -m cvision.selfeval.promote check2 --candidate b2_new.json --current b2_cur.json [--dev-pointer F]"""
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--candidate", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--dev-pointer", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    res = check_v2(json.load(open(a.candidate)), json.load(open(a.current)))
    if a.out:
        json.dump(res, open(a.out, "w"), indent=2)
    if a.dev_pointer:
        res["pointer"] = dev_promote(a.dev_pointer, res["candidate"], res)
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "check2":
        main2()
    else:
        main()
