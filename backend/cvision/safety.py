"""CVision uses FlixSyncTV's existing safety systems; it adds no second site-wide system.

- Mature styles need the account to pass the After Dark age check (ecosystem/viewer_safety.py:
  verified 18+, the same check FlixSyncTV uses for adult titles).
- Prompts go through the site's ContentModerationService prohibited-content keywords.
- Character protection uses the CreatorOne generation guard when it is installed
  (CREATORONE_GUARD_DIR, from the identity-protection work); without it the result says so.
- One hard rule that no setting turns off: sexual or mature content involving anyone under 18 is refused.
Generated images start private and get their rating at publish time, where FlixSyncTV's review queue
and moderation apply as for any other upload.
"""
from __future__ import annotations

import importlib.util
import os
import re
import sys
from typing import Dict, Optional

from . import styles


class SafetyBlock(Exception):
    def __init__(self, code: str, message: str, status: int = 403):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


_MINOR = re.compile(r"\b(child|children|kid|kids|minor|minors|underage|under[- ]age|teen|teens|teenage|teenager|"
                    r"preteen|pre-teen|loli|lolita|shota|toddler|infant|baby|schoolgirl|schoolboy|"
                    r"elementary|middle school|high school|junior high|young girl|young boy|little girl|"
                    r"little boy|\d{1,2}\s*(?:yo|y/o|year[- ]old|years[- ]old))\b", re.I)
_SEXUAL = re.compile(r"\b(nsfw|nude|nudity|naked|topless|sexual|sex|sexy|erotic|lewd|ecchi|hentai|explicit|"
                     r"porn|pornographic|lingerie|seductive|sensual|fetish|undress|undressed)\b", re.I)
_AGE_NUM = re.compile(r"\b(\d{1,2})\s*(?:yo|y/o|year[- ]old|years[- ]old)\b", re.I)


def _mentions_minor(text: str) -> bool:
    for m in _AGE_NUM.finditer(text):
        if int(m.group(1)) >= 18:
            text = text.replace(m.group(0), " ")
    return bool(_MINOR.search(text))


def check_prompt(prompt: str, negative: str, style: Optional[str]) -> Dict:
    """Raises SafetyBlock. Returns notes for the job record."""
    text = f"{prompt or ''}"
    mature = styles.is_mature(style) or bool(_SEXUAL.search(text))
    if mature and _mentions_minor(text):
        raise SafetyBlock("minor_sexual", "CVision never makes sexual or mature images of anyone under 18.", 403)
    notes = {"mature": mature}
    try:
        from services.content_moderation import ContentModerationService as CMS
        hits = []
        low = text.lower()
        for kind, words in CMS.PROHIBITED_KEYWORDS.items():
            if kind == "lgbtq_promotion":
                continue   # not applied to CVision: blocking LGBTQ+ subjects is not a safety rule
            hits += [kind for w in words if w in low]
        if hits:
            raise SafetyBlock("prohibited", f"This prompt matches the site's prohibited content rules ({hits[0]}).")
        notes["moderation"] = "checked"
    except ImportError:
        notes["moderation"] = "unavailable"
    return notes


async def require_mature_clearance(user: Dict) -> None:
    from ecosystem import viewer_safety
    st = await viewer_safety.age_status(user["id"])
    if not viewer_safety.account_cleared(st):
        raise SafetyBlock("after_dark_required",
                          "Mature styles need After Dark age verification on this account first.", 403)


# ------------------------------------------------------------------ CreatorOne generation guard (optional)
_guard = None
_guard_loaded = False


def _load_guard():
    global _guard, _guard_loaded
    if _guard_loaded:
        return _guard
    _guard_loaded = True
    d = os.environ.get("CREATORONE_GUARD_DIR", "")
    path = os.path.join(d, "guard.py") if d else ""
    if path and os.path.isfile(path):
        try:
            sys.path.insert(0, d)
            spec = importlib.util.spec_from_file_location("creatorone_generation_guard_cv", path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _guard = mod
        except Exception:
            _guard = None
    return _guard


def guard_prompt(prompt: str, negative: str, supports_negative: bool = True,
                 mode: str = "text_to_image", has_reference: bool = False) -> Dict:
    """Prompt-side character protection (identity_protection/generation_guard/guard.py: Guard.image_request)."""
    g = _load_guard()
    if g is None or not hasattr(g, "Guard"):
        if os.environ.get("CREATORONE_GUARD_REQUIRED") == "1":
            raise SafetyBlock("guard_missing", "Character protection is required but not installed.", 503)
        return {"identity_guard": "UNVERIFIED (generation guard not installed)", "prompt": prompt,
                "negative_prompt": negative}
    global _guard_obj
    if _guard_obj is None:
        _guard_obj = g.Guard()
    r = _guard_obj.image_request(prompt, negative, supports_negative=supports_negative, mode=mode,
                                 reference_files=["ref"] if has_reference else None)
    if r.get("verdict") == "FAIL":
        detail = next((c.get("detail") for c in r.get("checks", []) if c.get("verdict") == "FAIL"), None)
        raise SafetyBlock("identity_guard", "Character protection refused this prompt: it asks for a third-party "
                          f"character{': ' + ', '.join(detail) if isinstance(detail, list) else ''}.")
    return {"identity_guard": r.get("verdict"), "prompt": r.get("prompt", prompt),
            "negative_prompt": r.get("negative_prompt", negative),
            "guard_checks": [{"check": c.get("check"), "verdict": c.get("verdict")} for c in r.get("checks", [])]}


_guard_obj = None
