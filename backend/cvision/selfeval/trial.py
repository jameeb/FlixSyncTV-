"""Run the full loop on the benchmark prompts and measure what it did.

  python -m cvision.selfeval.trial --model MODELS/c1-v0.2-owner --inspector INSPECTOR_DIR --store SELF_DIR \
      --out trial.json --sheet trial.jpg [--seeds 100 101] [--candidates 2] [--rounds 2]

Reports: how often the loop found a measurably better picture, the mean score before / after, which fixes worked
(how often each fix beat the picture it started from, and by how much), and time per request. The sheet shows the
first try next to the kept picture for each run.
"""
from __future__ import annotations

import argparse
import json
import time

import numpy as np
import torch
from PIL import Image, ImageDraw

from ..c1model.model import C1Model
from .bench import SUITE
from .inspector import Inspector
from .loop import LocalGenerator, Loop
from .store import Store


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--inspector", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sheet", default=None)
    ap.add_argument("--seeds", type=int, nargs="+", default=[100])
    ap.add_argument("--candidates", type=int, default=2)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--threads", type=int, default=4)
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    m = C1Model.load(a.model, "cpu")
    st = Store(a.store)
    insp = Inspector.from_dir(a.inspector, model=m)
    files = (m.card or {}).get("files") or {}
    lp = Loop(gen=LocalGenerator(m), inspector=insp, store=st, model=m, model_version=m.card.get("version", ""),
              checkpoint_sha=(files.get("denoiser.pt") or "")[:16])
    ev0 = len([e for e in st.db.execute("SELECT id FROM events")])
    runs, rows = [], []
    for seed in a.seeds:
        for cat, style, prompt in SUITE:
            t = time.time()
            r = lp.run(prompt, style=style, seed=seed, candidates=a.candidates, rounds=a.rounds, owner="trial")
            first = st.get(r["first_id"])
            runs.append({"prompt": prompt, "style": style, "seed": seed, "category": cat,
                         "first": r["first_score"], "best": r["score"], "improved": r["improved"],
                         "first_verdict": first["inspection"]["verdict"], "best_verdict": r["report"]["verdict"],
                         "first_id": r["first_id"], "best_id": r["best_id"], "trace": r["trace"],
                         "seconds": round(time.time() - t, 1)})
            rows.append((st.image(r["first_id"]), r["image"], prompt, r["first_score"], r["score"]))
            print(f"{prompt[:50]:50s} {r['first_score']:.3f} -> {r['score']:.3f} {r['seconds']}s", flush=True)
    evs = [json.loads(e["data"]) for e in st.db.execute("SELECT data FROM events WHERE kind='fix_result' AND id>?", (ev0,))]
    by_act = {}
    for e in evs:
        d = by_act.setdefault(e["action"], {"tries": 0, "wins": 0, "gains": []})
        d["tries"] += 1
        d["wins"] += e["gain"] > 1e-4
        d["gains"].append(e["gain"])
    fixes = {k: {"tries": v["tries"], "beat_start": v["wins"], "win_rate": round(v["wins"] / v["tries"], 3),
                 "mean_gain_when_better": round(float(np.mean([g for g in v["gains"] if g > 1e-4])), 4)
                 if v["wins"] else None} for k, v in sorted(by_act.items())}
    res = {"model": m.card.get("version"), "runs": len(runs), "improved": sum(r["improved"] for r in runs),
           "mean_first": float(np.mean([r["first"] for r in runs])), "mean_best": float(np.mean([r["best"] for r in runs])),
           "verdicts_first": {v: sum(r["first_verdict"] == v for r in runs) for v in ("pass", "needs_fix", "fail", "uncertain")},
           "verdicts_best": {v: sum(r["best_verdict"] == v for r in runs) for v in ("pass", "needs_fix", "fail", "uncertain")},
           "fixes": fixes, "seconds_per_request": float(np.mean([r["seconds"] for r in runs])),
           "buckets": st.bucket_counts(), "memory_best": {c: lp.strategy.best(c) for c in sorted({r["category"] for r in runs})},
           "items": runs}
    json.dump(res, open(a.out, "w"), indent=1)
    if a.sheet:
        cell = 160
        im = Image.new("RGB", (2 * cell + 260, len(rows) * (cell + 4)), "black")
        d = ImageDraw.Draw(im)
        for i, (f, b, p, s0, s1) in enumerate(rows):
            y = i * (cell + 4)
            im.paste(f.resize((cell, cell)), (0, y))
            im.paste(b.resize((cell, cell)), (cell, y))
            d.text((2 * cell + 6, y + 4), p[:40], fill="white")
            d.text((2 * cell + 6, y + 20), p[40:80], fill="white")
            d.text((2 * cell + 6, y + 44), f"first {s0:.2f} -> kept {s1:.2f}", fill="yellow" if s1 > s0 else "gray")
        im.save(a.sheet, quality=90)
    print(json.dumps({k: v for k, v in res.items() if k != "items"}, indent=1))


if __name__ == "__main__":
    main()
