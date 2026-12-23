"""CVision reward model: learns which of two pictures is better, from the inspection numbers of both.

Trained on comparisons (Bradley-Terry): user choices are the validated signal and weigh 5x; user ratings become
pairs too (an approved picture beats a rejected one of the same kind); comparisons the loop made on its own weigh
0.2 and only teach the starting point. Without user data it mostly re-learns the inspector, and is reported so.

  python -m cvision.selfeval.reward --store DIR --out reward.json
"""
from __future__ import annotations

import argparse
import json
import random
from typing import Dict, List, Optional, Tuple

import numpy as np

from .inspector import feature_vector

SOURCE_WEIGHT = {"user": 5.0, "rating": 3.0, "inspector": 0.2, "loop": 0.2}


class RewardModel:
    def __init__(self, w: Optional[np.ndarray] = None, mu=None, sd=None, meta: Optional[Dict] = None):
        self.w, self.mu, self.sd = w, mu, sd
        self.meta = meta or {}

    def _x(self, report: Dict) -> np.ndarray:
        x = feature_vector(report)
        return (x - self.mu) / self.sd if self.mu is not None else x

    def logit(self, report: Dict) -> float:
        return float(self._x(report) @ self.w[:-1] + self.w[-1])

    def score(self, report: Dict) -> float:
        return float(1 / (1 + np.exp(-self.logit(report))))

    def prefer(self, a: Dict, b: Dict) -> float:
        """Probability that a is better than b."""
        return float(1 / (1 + np.exp(-(self.logit(a) - self.logit(b)))))

    def save(self, path):
        json.dump({"w": self.w.tolist(), "mu": self.mu.tolist(), "sd": self.sd.tolist(), "meta": self.meta},
                  open(path, "w"), indent=1)

    @classmethod
    def load(cls, path) -> "RewardModel":
        d = json.load(open(path))
        return cls(np.array(d["w"]), np.array(d["mu"]), np.array(d["sd"]), d.get("meta"))


def collect_pairs(store) -> List[Tuple[str, str, float, str]]:
    """(winner_id, loser_id, weight, source)"""
    pairs = []
    for c in store.comparisons():
        if c["winner"] not in (c["a_id"], c["b_id"]) or abs(c["margin"]) < 1e-4 and c["source"] != "user":
            continue
        lo = c["b_id"] if c["winner"] == c["a_id"] else c["a_id"]
        pairs.append((c["winner"], lo, SOURCE_WEIGHT.get(c["source"], 0.2), c["source"]))
    # ratings -> pairs within the same category
    fb = {}
    for f in store.feedback_all():
        fb[f["gen_id"]] = f
    good, bad = {}, {}
    for gid, f in fb.items():
        g = store.get(gid)
        if g is None:
            continue
        if f["label"] == "approved" or (f["rating"] or 0) >= 4:
            good.setdefault(g["category"], []).append(gid)
        elif f["label"] in ("rejected", "correction") or (f["rating"] or 5) <= 2:
            bad.setdefault(g["category"], []).append(gid)
    for cat in good:
        for gw in good[cat]:
            for gl in bad.get(cat, []):
                pairs.append((gw, gl, SOURCE_WEIGHT["rating"], "rating"))
    return pairs


def train(store, l2: float = 1e-3, epochs: int = 2000, lr: float = 0.05, seed: int = 0) -> Tuple[RewardModel, Dict]:
    pairs = collect_pairs(store)
    ids = sorted({i for p in pairs for i in p[:2]})
    reps = store.inspections_for(ids)
    pairs = [p for p in pairs if p[0] in reps and p[1] in reps]
    if len(pairs) < 4:
        raise ValueError(f"only {len(pairs)} usable comparisons; need at least 4")
    X = {i: feature_vector(r) for i, r in reps.items()}
    allx = np.stack(list(X.values()))
    mu, sd = allx.mean(0), allx.std(0) + 1e-3
    Xn = {i: (x - mu) / sd for i, x in X.items()}
    rnd = random.Random(seed)
    rnd.shuffle(pairs)
    n_val = max(1, len(pairs) // 5)
    val, tr = pairs[:n_val], pairs[n_val:]
    d = allx.shape[1]
    w = np.zeros(d + 1)
    D = np.stack([Xn[a] - Xn[b] for a, b, _, _ in tr])
    W = np.array([p[2] for p in tr])
    for _ in range(epochs):
        z = D @ w[:-1]
        p = 1 / (1 + np.exp(-z))
        g = -((1 - p) * W) @ D / W.sum() + l2 * w[:-1]
        w[:-1] -= lr * g * 10
    model = RewardModel(w, mu, sd)

    def acc(ps, src=None):
        ps = [p for p in ps if src is None or p[3] == src]
        if not ps:
            return None
        return float(np.mean([(Xn[a] - Xn[b]) @ w[:-1] > 0 for a, b, _, _ in ps]))

    by_src = {}
    for p in pairs:
        by_src[p[3]] = by_src.get(p[3], 0) + 1
    metrics = {"pairs": len(pairs), "by_source": by_src, "train_acc": acc(tr), "heldout_acc": acc(val),
               "heldout_user_acc": acc(val, "user"), "heldout_rating_acc": acc(val, "rating"),
               "user_validated": by_src.get("user", 0) + by_src.get("rating", 0) > 0,
               "note": ("trained only on automatic comparisons: it re-learns the inspector, not the user"
                        if by_src.get("user", 0) + by_src.get("rating", 0) == 0 else "includes user choices")}
    model.meta = metrics
    return model, metrics


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    from .store import Store
    m, met = train(Store(a.store))
    m.save(a.out)
    print(json.dumps(met, indent=2))


if __name__ == "__main__":
    main()
