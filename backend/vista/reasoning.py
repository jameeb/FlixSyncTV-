"""Ask several models the same thing, compare what they say, decide. No model is required and none is fixed.

The method is Beam from Big-AGI (MIT, (c) 2023-2026 Enrico Ros): "scatter" one question to many models, then "gather" the answers by comparing,
choosing or merging. Big-AGI is a TypeScript chat program where a person does the choosing; this is a new Python version for a program that
has to choose on its own, so answers are weighed by confidence and by how often that model has been right in this production.
"""
import json
import time
from concurrent.futures import ThreadPoolExecutor, wait

SURE = 0.35     # weight (confidence x trust) an objection needs to stop a take on its own


class Unavailable(RuntimeError):
    """This model cannot answer this question here. Never counted as agreement."""


class Answer(dict):
    """model, choice, confidence 0..1, reason, evidence, seconds, error."""


def scatter(question, models, timeout=600, workers=2):
    """models: {name: callable(question) -> dict(choice, confidence, reason, ...)}. One failing or slow model never stops the others."""
    def ask(item):
        n, f = item; t = time.time()
        try: r = Answer(f(question)); r.update(model=n, error=None)
        except Unavailable as e: r = Answer(model=n, choice=None, confidence=0.0, reason=str(e), error="unavailable")
        except Exception as e: r = Answer(model=n, choice=None, confidence=0.0, reason="%s: %s" % (type(e).__name__, e), error="failed")
        r["seconds"] = round(time.time() - t, 2); return r
    ex = ThreadPoolExecutor(workers); fs = {ex.submit(ask, i): i[0] for i in models.items()}; done, late = wait(fs, timeout); ex.shutdown(wait=False, cancel_futures=True)
    out = [f.result() for f in done] + [Answer(model=fs[f], choice=None, confidence=0.0, reason="no answer in %ss" % timeout, error="timeout", seconds=timeout) for f in late]
    return sorted(out, key=lambda a: list(models).index(a["model"]))


def compare(answers, trust=lambda m: .5):
    """The table a person would read: who said what, how sure, how much that model is trusted, and where they disagree."""
    rows = [dict(model=a["model"], choice=a["choice"], confidence=round(a["confidence"], 2), trust=round(trust(a["model"]), 2), weight=round(a["confidence"] * trust(a["model"]), 3), reason=a.get("reason", ""), error=a["error"], seconds=a["seconds"]) for a in answers]
    said = {r["choice"] for r in rows if r["error"] is None and r["choice"] is not None}
    return {"rows": rows, "disagree": len(said) > 1, "answered": sum(r["error"] is None and r["choice"] is not None for r in rows), "asked": len(rows)}


def choose(answers, trust=lambda m: .5):
    """The choice with most weight behind it. -> choice, share of the weight, and the table."""
    t = compare(answers, trust); w = {}
    for r in t["rows"]:
        if r["error"] is None and r["choice"] is not None: w[r["choice"]] = w.get(r["choice"], 0) + r["weight"]
    if not w: return {"choice": None, "share": 0.0, **t}
    c = max(sorted(w), key=lambda k: w[k]); return {"choice": c, "share": round(w[c] / sum(w.values()), 2), **t}


def guard(answers, trust=lambda m: .5, need=2):
    """For approvals. One well-founded objection is enough to refuse; an unsure one, or too few answers, sends it to a person."""
    t = compare(answers, trust); bad = [r for r in t["rows"] if r["choice"] == "fail"]; ok = [r for r in t["rows"] if r["choice"] == "pass"]
    v = "fail" if any(r["weight"] >= SURE for r in bad) else "ask" if bad or len(ok) < need else "pass"
    return {"verdict": v, "against": [r["model"] for r in bad], **t}


class LanguageModel:
    """Optional. Any chat model behind an OpenAI-style address (llama.cpp, Ollama, ...) or a local transformers model. VISTA works without one."""
    def __init__(self, cfg): self.cfg = cfg

    def __call__(self, question):
        if self.cfg.llm_backend == "none": raise Unavailable("no language model is set up")
        from .understanding.embeddings import models
        if self.cfg.llm_backend == "local" and not models.on_disk("llm", self.cfg): raise Unavailable("the language model is not on this machine")
        if not getattr(self, "ok", False) and not self._can_tell(): raise Unavailable("the language model cannot tell a good shot from a broken one, so it does not vote")
        self.ok = True; return self._judge(question)

    def _can_tell(self):
        """A judge must first show it can say no. A small model that passes everything looks agreeable and is worthless."""
        good = dict(asked="a man writes at a desk, then looks up", measured={"writing seen": True, "head turn seen": True, "lips match": .90, "lips needed": .80, "frozen": False}); bad = dict(asked=good["asked"], measured={"writing seen": False, "head turn seen": False, "lips match": .20, "lips needed": .80, "frozen": True}); said = []
        for q in (good, bad):
            try: said.append(self._judge(q)["choice"])
            except Exception: said.append(None)                                          # no usable answer is not an answer
        return said == ["pass", "fail"]

    def _judge(self, question):
        from .understanding.reasoning.llm import get_llm
        text = get_llm(self.cfg).chat([{"role": "system", "content": 'You review film shots from measurements. Reply only with JSON: {"choice": "pass" or "fail", "confidence": 0 to 1, "reason": "one sentence"}.'},
                                       {"role": "user", "content": json.dumps(question, default=str)[:6000]}], max_new_tokens=120)
        r = json.loads(text[text.index("{"):text.rindex("}") + 1])
        if r.get("choice") not in ("pass", "fail"): raise ValueError("the model did not choose")
        return dict(choice=r["choice"], confidence=min(max(float(r.get("confidence", .5)), 0), 1), reason=str(r.get("reason", ""))[:300])
