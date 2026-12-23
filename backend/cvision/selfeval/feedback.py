"""User direction. The user's word weighs more than any automatic score.

  * "this looks artificial" (or any complaint) -> CVision finds which measured characteristics of THAT picture are
    furthest from real pictures and says so in plain words; those areas get more weight in this user's future
    inspections, the settings that made it are marked down (3x an automatic score), and the picture is filed as
    failed so it can serve as a negative example.
  * approve / rate 4-5 -> filed as user-approved (a positive training example), settings marked up.
  * "keep this character / this look" -> a lock: later requests with the lock reuse its reference pictures (C1
    reference tokens), its prompt wording and style, and the inspector checks the new picture against it.
  * "A is better than B" -> a user comparison, the strongest signal the reward model trains on.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from .inspector import ALL_CATEGORIES, DEFAULT_WEIGHTS, PLAIN
from .strategy import Strategy

TAGS = {
    "artificial": (r"artificial|fake|ai[- ]?look|plastic|cgi|unreal|uncanny|waxy|not real",
                   ["texture_detail", "reflections_materials", "cinematic_realism", "lighting_shadows"]),
    "hands": (r"hand|finger|limb|arm|leg", ["hands_limbs", "body_proportions"]),
    "face": (r"face|eye|nose|mouth|teeth|facial", ["facial_anatomy_identity"]),
    "body": (r"body|proportion|anatomy|torso", ["body_proportions"]),
    "lighting": (r"light|dark|bright|exposure|shadow|dim|washed", ["lighting_shadows"]),
    "colour": (r"colou?r|saturat|tint|cast|hue", ["color_accuracy"]),
    "composition": (r"compos|frame|framing|crop|cut off|centered|off-?center", ["camera_composition"]),
    "perspective": (r"perspective|depth|flat|distort|scale|warp", ["depth_perspective"]),
    "texture": (r"blur|soft|smear|mush|detail|texture|sharp", ["texture_detail", "artifacts"]),
    "geometry": (r"shape|geometry|melt|broken|wrong object|deform", ["object_geometry", "artifacts"]),
    "prompt": (r"not what i asked|wrong|missing|ignored|prompt|didn'?t follow", ["prompt_accuracy"]),
    "character": (r"character|identity|look different|doesn'?t look like|consisten", ["character_consistency"]),
    "style": (r"style|anime|cinematic|look of", ["style_match"]),
}
POSITIVE = r"\b(love|great|perfect|approve|keep|good|nice|exactly|yes)\b"


def parse(text: str) -> Dict:
    t = (text or "").lower()
    tags = [k for k, (rx, _) in TAGS.items() if re.search(rx, t)]
    cats = list(dict.fromkeys(c for k in tags for c in TAGS[k][1]))
    negative = bool(tags) and not re.search(POSITIVE, t) or bool(re.search(r"\b(bad|wrong|ugly|off|weird|broken|artificial|fake)\b", t))
    return {"tags": tags, "categories": cats, "negative": negative,
            "positive": bool(re.search(POSITIVE, t)) and not negative}


def explain(report: Dict, categories: List[str], top: int = 4) -> Dict:
    """Which measured characteristics of this picture sit furthest from real pictures, within the categories the
    user's words point at (or all categories when the words point nowhere)."""
    cats = report.get("categories", {})
    pool = categories or list(cats)
    items = []
    for c in pool:
        v = cats.get(c, {})
        for f, s in (v.get("features") or {}).items():
            items.append((s, c, f))
        if v.get("measured") and not v.get("features") and v.get("score") is not None:
            items.append((v["score"], c, c))
    items.sort()
    found = [{"category": c, "characteristic": PLAIN.get(f, f.replace("_", " ")), "feature": f,
              "real_percentile": round(100 * s, 1)} for s, c, f in items[:top]]
    unmeasured = [c for c in pool if not cats.get(c, {}).get("measured")]
    return {"responsible": found, "not_measured": unmeasured,
            "summary": ("; ".join(f"{x['characteristic']} (worse than {100 - x['real_percentile']:.0f}% of real "
                                  f"pictures)" for x in found) or "no measured characteristic stands out")}


def apply_feedback(store, gen_id: str, *, owner: str = "", text: str = "", rating: Optional[int] = None,
                   approve: Optional[bool] = None, lock: Optional[Dict] = None,
                   prefer_over: Optional[str] = None) -> Dict:
    g = store.get(gen_id)
    if g is None:
        raise KeyError(gen_id)
    p = parse(text)
    label = "approved" if (approve or (rating or 0) >= 4 or (p["positive"] and not p["negative"] and approve is not False)) \
        else "rejected" if (approve is False or (rating is not None and rating <= 2)) \
        else "correction" if p["negative"] else "note"
    exp = explain(g["inspection"] or {}, p["categories"]) if label in ("rejected", "correction") else {}
    store.add_feedback(gen_id, rating=rating, label=label, text=text, tags=p["tags"], explanation=exp, owner=owner)
    # this user's inspection weights: the areas they complain about count more next time
    if label in ("rejected", "correction") and p["categories"] and owner:
        w = {**DEFAULT_WEIGHTS, **store.weights(owner)}
        for c in p["categories"]:
            if c in ALL_CATEGORIES:
                store.set_weight(owner, c, min(3.0, w.get(c, 1.0) * 1.15))
    # memory: user verdict on the settings that made the picture (3x weight)
    arm = (g["settings"] or {}).get("arm")
    if arm:
        reward = {"approved": 1.0, "rejected": 0.0, "correction": 0.15}.get(label)
        if rating is not None:
            reward = (rating - 1) / 4
        if reward is not None:
            Strategy(store).record(g["category"], arm, reward, user=True)
    out = {"gen_id": gen_id, "label": label, "tags": p["tags"], "bucket": store.get(gen_id)["bucket"],
           "explanation": exp}
    if prefer_over:
        store.add_comparison(gen_id, prefer_over, gen_id, "user", 1.0, text[:200])
        out["preferred_over"] = prefer_over
    if lock and label == "approved":
        lid = store.add_lock(owner=owner, kind=lock.get("kind", "character"), name=lock.get("name") or "approved look",
                             gen_ids=[gen_id] + list(lock.get("extra_ids") or []),
                             prompt_fragment=lock.get("prompt_fragment", ""), style=g["style"],
                             settings={k: v for k, v in (g["settings"] or {}).items() if k in ("guidance", "steps", "arm")})
        out["lock_id"] = lid
    store.event("feedback", {"gen_id": gen_id, "label": label, "tags": p["tags"]})
    return out
