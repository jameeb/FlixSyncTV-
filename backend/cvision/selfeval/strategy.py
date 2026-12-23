"""Generation memory: which ways of generating work best for each kind of picture, kept across sessions and
model versions (it lives in the learning store, not in the model).

A "way of generating" (arm) is a settings preset: guidance, steps, a negative prompt, prompt wording help. For each
category (photorealism, cinematic, anime, manga, portraits, environments, architecture, vehicles, sci-fi, fantasy,
general) the store keeps how well each arm scored. New requests pick arms by Thompson sampling: mostly the best
known one, sometimes a less-tried one, so the memory keeps learning. User ratings count 3x an automatic score.
"""
from __future__ import annotations

import math
import random
import re
from typing import Dict, List, Optional

CATEGORIES = {
    "anime": ["anime", "shonen", "ghibli", "naruto", "one piece", "dragon ball", "jujutsu", "bleach", "solo leveling"],
    "manga": ["manga", "black and white comic", "screentone"],
    "character_portrait": ["portrait", "face", "headshot", "close-up", "close up", "character"],
    "architecture": ["building", "architecture", "temple", "castle", "cathedral", "house", "interior", "tower"],
    "vehicles": ["car", "truck", "train", "ship", "boat", "motorcycle", "plane", "aircraft", "vehicle"],
    "science_fiction": ["sci-fi", "scifi", "spaceship", "cyberpunk", "robot", "futuristic", "space station", "mecha"],
    "fantasy": ["fantasy", "dragon", "wizard", "elf", "magic", "kaiju", "monster", "sword"],
    "environments": ["landscape", "mountain", "forest", "ocean", "sea", "desert", "city", "street", "sky", "river",
                     "lake", "field"],
    "cinematic": ["cinematic", "film still", "movie", "anamorphic", "scene"],
    "photorealism": ["photo", "photograph", "photoreal", "realistic", "dslr", "35mm"],
}
STYLE_CATEGORY = {"anime": "anime", "mature_anime": "anime", "manga": "manga", "photoreal": "photorealism",
                  "photograph": "photorealism", "cinematic": "cinematic", "scifi": "science_fiction",
                  "fantasy": "fantasy", "kaiju": "fantasy"}

ARMS: Dict[str, Dict] = {
    "balanced":    {"guidance": 4.0, "steps": 25},
    "strong_text": {"guidance": 6.0, "steps": 30},
    "gentle":      {"guidance": 3.0, "steps": 25},
    "long":        {"guidance": 4.5, "steps": 40},
    "clean_neg":   {"guidance": 4.5, "steps": 30, "negative": "blurry, smeared, distorted, deformed, noise, artifacts"},
    "detail_words": {"guidance": 4.5, "steps": 30, "prompt_suffix": "detailed, sharp focus"},
}


def categorize(prompt: str, style: Optional[str] = None) -> str:
    p = (prompt or "").lower()
    if style and style in STYLE_CATEGORY:
        return STYLE_CATEGORY[style]
    best, hits = "general", 0
    for cat, words in CATEGORIES.items():
        n = sum(1 for w in words if re.search(r"\b" + re.escape(w) + r"\b", p))
        if n > hits:
            best, hits = cat, n
    return best


class Strategy:
    def __init__(self, store, rng: Optional[random.Random] = None, prior_n: float = 1.0, prior_mean: float = 0.4):
        self.store = store
        self.rng = rng or random.Random()
        self.prior_n, self.prior_mean = prior_n, prior_mean

    def stats(self, category: str) -> Dict[str, Dict]:
        rows = {r["arm"]: r for r in self.store.memory(category)}
        # fall back on what's known across all categories (shared knowledge) with half weight
        allrows = {}
        for r in self.store.memory():
            a = allrows.setdefault(r["arm"], {"n": 0.0, "s": 0.0})
            a["n"] += r["n"]
            a["s"] += r["reward_sum"]
        out = {}
        for arm in ARMS:
            r = rows.get(arm)
            n, s = (r["n"], r["reward_sum"]) if r else (0.0, 0.0)
            g = allrows.get(arm, {"n": 0.0, "s": 0.0})
            # this category's own record, plus other categories' record at half weight
            n2, s2 = n + 0.5 * (g["n"] - n), s + 0.5 * (g["s"] - s)
            mean = (s2 + self.prior_mean * self.prior_n) / (n2 + self.prior_n)
            out[arm] = {"n": n, "mean": mean, "n_eff": n2 + self.prior_n}
        return out

    def choose(self, category: str, k: int = 1, exclude: Optional[List[str]] = None) -> List[str]:
        st = self.stats(category)
        draws = []
        for arm, v in st.items():
            if exclude and arm in exclude:
                continue
            sd = 0.25 / math.sqrt(v["n_eff"])
            draws.append((self.rng.gauss(v["mean"], sd), arm))
        draws.sort(reverse=True)
        return [a for _, a in draws[:k]]

    def best(self, category: str) -> str:
        st = self.stats(category)
        return max(st, key=lambda a: st[a]["mean"])

    def record(self, category: str, arm: str, reward: float, user: bool = False):
        self.store.memory_update(category, arm, reward, user=user, weight=3.0 if user else 1.0)

    @staticmethod
    def settings(arm: str, prompt: str, negative: str = "") -> Dict:
        a = ARMS[arm]
        p = prompt + (", " + a["prompt_suffix"] if a.get("prompt_suffix") else "")
        neg = ", ".join(x for x in (negative, a.get("negative", "")) if x)
        return {"prompt": p, "negative": neg, "guidance": a["guidance"], "steps": a["steps"], "arm": arm}
