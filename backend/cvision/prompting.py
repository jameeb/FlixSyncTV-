"""Prompt tools: Midjourney-style flags, prompt enhancement, reference roles and character consistency.

Everything here is plain, local text processing: no hosted language model is needed.
"""
from __future__ import annotations

import re
from typing import Dict, List, Optional

from .styles import ASPECTS, STYLES

def parse_flags(prompt: str) -> Dict:
    """Read Midjourney-style flags off the end of a prompt.
    Supported: --ar W:H, --seed N, --no a, b, --style name, --steps N, --batch N (alias --n), --chaos N (0-100)."""
    text = prompt or ""
    idx = text.find(" --")
    if text.startswith("--"):
        idx = 0
    if idx < 0:
        return {"prompt": text.strip(), "flags": {}}
    head, tail = text[:idx], text[idx:]
    flags: Dict = {}
    for m in re.finditer(r"--(\w+)((?:\s+(?!--)[^\s]+)*)", tail):
        key, val = m.group(1).lower(), (m.group(2) or "").strip()
        if key == "ar" and re.fullmatch(r"\d{1,2}:\d{1,2}", val):
            flags["aspect"] = val
        elif key == "seed" and val.isdigit():
            flags["seed"] = int(val)
        elif key == "no" and val:
            flags["negative"] = val
        elif key == "style" and val.lower() in STYLES:
            flags["style"] = val.lower()
        elif key == "steps" and val.isdigit():
            flags["steps"] = int(val)
        elif key in ("batch", "n") and val.isdigit():
            flags["batch"] = int(val)
        elif key == "chaos" and val.isdigit():
            flags["chaos"] = max(0, min(100, int(val)))
    return {"prompt": head.strip(), "flags": flags}


def aspect_size(aspect: str, base: int, multiple: int, max_side: int):
    return _free_aspect(aspect, base, multiple, max_side)


def _free_aspect(aspect: str, base: int, multiple: int, max_side: int):
    try:
        a, b = (int(x) for x in aspect.split(":"))
        if a <= 0 or b <= 0:
            raise ValueError
    except (ValueError, AttributeError):
        a, b = 1, 1
    area = base * base
    w = (area * a / b) ** 0.5
    h = w * b / a
    s = min(1.0, max_side / max(w, h))
    return max(256, int(w * s) // multiple * multiple), max(256, int(h * s) // multiple * multiple)


# --------------------------------------------------------------------------- enhancement
_SUBJECT_HINTS = {
    "portrait": "detailed face, natural expression, catchlight in the eyes",
    "landscape": "wide vista, layered depth, atmospheric perspective",
    "city": "architectural detail, street-level depth, ambient light",
    "monster": "massive scale, textured skin, imposing silhouette",
    "kaiju": "massive scale, textured skin, imposing silhouette, tiny buildings for scale",
    "robot": "hard-surface panels, mechanical joints, specular highlights",
    "food": "appetising, shallow depth of field, soft window light",
    "car": "glossy reflections, dynamic angle, studio rim light",
    "character": "full character design, clear silhouette, consistent outfit",
    "warrior": "heroic stance, battle-worn armour, dramatic rim light",
}
_LIGHT_WORDS = ("light", "lit", "sunset", "sunrise", "neon", "glow", "shadow", "noir", "golden hour", "moon")
_QUALITY = "highly detailed, sharp focus, balanced composition"


def enhance(prompt: str, style: Optional[str] = None) -> Dict:
    """Add the details a short prompt usually leaves out (subject detail, lighting, quality), keeping the
    person's own words first and unchanged."""
    base = (prompt or "").strip().rstrip(",.")
    low = base.lower()
    added: List[str] = []
    for key, hint in _SUBJECT_HINTS.items():
        if re.search(rf"\b{key}s?\b", low) and hint not in low:
            added.append(hint)
            break
    if not any(w in low for w in _LIGHT_WORDS):
        added.append("cinematic lighting" if (style or "") in ("cinematic", "poster", "photoreal")
                     else "soft dramatic lighting")
    if "detail" not in low:
        added.append(_QUALITY)
    out = base if not added else f"{base}, {', '.join(added)}"
    return {"original": prompt, "enhanced": out, "added": added}


# --------------------------------------------------------------------------- references and characters
REFERENCE_ROLES = {
    "character": "keep this character's face, hair and outfit",
    "style": "match this image's art style and colour palette",
    "location": "set the scene in this location",
    "composition": "follow this layout and framing",
    "pose": "use this pose",
}
RETENTION_STRENGTH = {"keep": 0.35, "balanced": 0.55, "loose": 0.75}   # img2img strength: lower = closer to source


def reference_plan(references: List[Dict], prompt: str) -> Dict:
    """Turn labelled references into one prompt and pick the image that drives image-to-image.
    references: [{"image_id", "role", "retention": keep|balanced|loose, "label"}]
    Engines that take one reference use the highest-priority one; the rest become text guidance."""
    order = ["character", "composition", "pose", "location", "style"]
    refs = sorted([r for r in references if r.get("role") in REFERENCE_ROLES],
                  key=lambda r: order.index(r["role"]))
    if not refs:
        return {"prompt": prompt, "primary": None, "strength": None, "guidance": []}
    primary = refs[0]
    guidance = []
    for r in refs:
        label = (r.get("label") or "").strip()
        g = REFERENCE_ROLES[r["role"]]
        guidance.append(f"{g} ({label})" if label else g)
    strength = RETENTION_STRENGTH.get(primary.get("retention", "balanced"), 0.55)
    return {"prompt": f"{prompt}. {'; '.join(guidance)}", "primary": primary, "strength": strength,
            "guidance": guidance}


def character_prompt(character: Dict, prompt: str) -> str:
    """Character consistency on engines without identity adapters: the locked description goes in every prompt,
    and the job uses the character's locked seed and reference sheet as the image-to-image source."""
    desc = (character.get("description") or "").strip()
    name = (character.get("name") or "").strip()
    if not desc:
        return prompt
    return f"{prompt}. {name + ': ' if name else ''}{desc}"
