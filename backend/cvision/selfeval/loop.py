"""Generate -> Inspect -> Learn -> Improve, one request at a time.

 1. generate candidates with the ways of generating the memory rates best for this kind of picture
 2. inspect each (inspector.py)
 3. list its defects
 4. compare with the prompt and any reference / locked character (part of the inspection)
 5. decide what to fix (correct.plan)
 6. adjust: pick the fix and the settings
 7. make the improved version(s)
 8. compare old and new (inspection score, plus the reward model once it is trained); keep the better one
 9. record everything: picture, settings, model version, scores, defects, the comparison
10. feed the result back into the memory so the next request starts from what worked

It never hands back a picture that measured worse than one it already had.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional

from PIL import Image

from . import correct
from .strategy import Strategy, categorize


class LocalGenerator:
    """Runs a C1 model in this process."""
    def __init__(self, model):
        self.m = model

    def generate(self, prompt, n=1, steps=25, guidance=4.0, seed=0, style=None, init=None, mask=None,
                 strength=1.0, reference=None, negative=""):
        return self.m.generate(prompt, n=n, steps=steps, guidance=guidance, seed=seed, style=style, init=init,
                               mask=mask, strength=strength, reference=reference, negative=negative)


class Loop:
    def __init__(self, *, gen, inspector, store, model=None, reward=None, model_version: str = "",
                 checkpoint_sha: str = "", rng=None):
        self.gen, self.insp, self.store, self.model = gen, inspector, store, model
        self.reward = reward
        self.version, self.sha = model_version, checkpoint_sha
        self.strategy = Strategy(store, rng)

    def _score(self, report: Dict) -> float:
        """Inspection score, blended with the reward model when one is trained (it learns from user choices)."""
        s = report.get("overall") or 0.0
        if self.reward is not None:
            return 0.5 * s + 0.5 * float(self.reward.score(report))
        return s

    def _inspect(self, img, prompt, style, reference):
        return self.insp.inspect(img, prompt, style, reference=reference, model=self.model)

    def run(self, prompt: str, *, style: str = "any", negative: str = "", seed: int = 0, candidates: int = 2,
            rounds: int = 2, reference: Optional[Image.Image] = None, owner: str = "", lock: Optional[Dict] = None,
            reference_ids: Optional[List[str]] = None, explore: bool = True) -> Dict:
        t0 = time.time()
        trace: List[str] = []
        category = categorize(prompt, style)
        if lock:
            if lock.get("prompt_fragment"):
                prompt = f"{prompt}, {lock['prompt_fragment']}"
            style = lock.get("style") or style
            trace.append(f"using the locked {lock['kind']} '{lock['name']}'")
        arms = self.strategy.choose(category, k=candidates) if explore else [self.strategy.best(category)] * candidates
        trace.append(f"kind of picture: {category}; memory picked {', '.join(arms)}")
        entries = []
        for k, arm in enumerate(arms):
            st = Strategy.settings(arm, prompt, negative)
            img = self.gen.generate(st["prompt"], n=1, steps=st["steps"], guidance=st["guidance"], seed=seed + k,
                                    style=style, negative=st["negative"], reference=reference)[0]
            rep = self._inspect(img, prompt, style, reference)
            gid = self.store.add_generation(img, prompt=prompt, style=style, negative=st["negative"],
                                            category=category, settings=st, seed=seed + k,
                                            model_version=self.version, checkpoint_sha=self.sha, owner=owner,
                                            action="generate", reference_ids=reference_ids,
                                            lock_id=lock["id"] if lock else None)
            self.store.add_inspection(gid, rep)
            sc = self._score(rep)
            self.strategy.record(category, arm, sc)
            entries.append({"id": gid, "image": img, "report": rep, "score": sc, "arm": arm, "settings": st,
                            "seed": seed + k})
        entries.sort(key=lambda e: -e["score"])
        for e in entries[1:]:
            self.store.add_comparison(entries[0]["id"], e["id"], entries[0]["id"], "loop",
                                      entries[0]["score"] - e["score"], "first candidates")
        best = entries[0]
        trace.append(f"best first try: {best['score']:.3f} ({best['report']['verdict']})")
        for r in range(1, rounds + 1):
            if best["report"]["verdict"] == "pass":
                trace.append("passed inspection; no fix needed")
                break
            plans = correct.plan(best["report"])
            if not plans:
                break
            cmask = None
            if any(p["action"] == "inpaint_region" for p in plans):
                self._inspect(best["image"], prompt, style, reference)       # refresh critic map for this picture
                cmask = self.insp.critic_mask(best["image"].size)
            improved = False
            for p in plans:
                cands = correct.apply(p, gen=self.gen, img=best["image"], prompt=prompt, style=style,
                                      settings=best["settings"], seed=best["seed"] + 1000 * r,
                                      cal=self.insp.cal, negative=best["settings"].get("negative", ""),
                                      reference=reference, critic_mask=cmask)
                for c in cands:
                    rep = self._inspect(c["image"], prompt, style, reference)
                    sc = self._score(rep)
                    gid = self.store.add_generation(
                        c["image"], prompt=prompt, style=style, negative=best["settings"].get("negative", ""),
                        category=category, settings={**best["settings"], **{k: v for k, v in c.items() if k != "image"}},
                        seed=c.get("seed", best["seed"]), model_version=self.version, checkpoint_sha=self.sha,
                        parent_id=best["id"], round_=r, action=c["action"], owner=owner,
                        reference_ids=reference_ids, lock_id=lock["id"] if lock else None)
                    self.store.add_inspection(gid, rep)
                    win = gid if sc > best["score"] else best["id"]
                    self.store.add_comparison(best["id"], gid, win, "loop", sc - best["score"], c["action"])
                    self.store.event("fix_result", {"action": c["action"], "category": category,
                                                    "gain": sc - best["score"], "why": p["why"]})
                    trace.append(f"round {r}: {c['action']} -> {sc:.3f} "
                                 f"({'better' if sc > best['score'] else 'not better'}); {p['why']}")
                    if sc > best["score"] + 1e-4:
                        best = {"id": gid, "image": c["image"], "report": rep, "score": sc,
                                "arm": best["arm"], "settings": best["settings"], "seed": c.get("seed", best["seed"])}
                        improved = True
            if not improved:
                trace.append(f"round {r}: no fix measured better; keeping the best so far")
                break
        first = entries[0]
        return {"best_id": best["id"], "image": best["image"], "report": best["report"], "score": best["score"],
                "first_id": first["id"], "first_score": first["score"], "category": category,
                "improved": best["id"] != first["id"], "trace": trace, "seconds": round(time.time() - t0, 1)}
