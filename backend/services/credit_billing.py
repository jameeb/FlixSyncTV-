"""
Proportional credit billing for CreatorOne AI Studio exports.

Rule (set by the owner, Dec 21 2026):
    1 credit = 1 minute of FINAL exported video.
    credits = exact final exported runtime in seconds / 60, to two decimals
    (rounded to the nearest hundredth: 10 s = 0.17, 18 s = 0.30, 30 s = 0.50,
    45 s = 0.75, 60 s = 1.00, 90 s = 1.50, 120 s = 2.00).

    * Charged only after a successful final export.
    * Failed exports cost nothing.
    * Drafts, previews, editing, scripts, subtitles, images, regenerations
      before final export, compliance scans, trailers and Private Mode tests are free.
    * Each CreatorOne Studios tier's monthly credits are used first (Basic 87,
      Pro 255, Premium 400, Ultimate 480), then purchased credit packs.
    * Owner/admin accounts have unlimited credits internally (charged 0).
    * Same rule for every engine: CreatorOne, Realtimeone, SkyReel, LongLive.
    * Subscription tiers, monthly allowances, feature access and prices are
      NOT changed here; an allowance of N credits is now N minutes.

Balances are stored as whole hundredths of a credit (int) so fractional
deductions never drift the way floats would (0.1 + 0.2 != 0.3).
"""

from __future__ import annotations

import json
import shutil
import subprocess
from decimal import Decimal, ROUND_HALF_UP, InvalidOperation
from typing import Optional, Union

HUNDREDTHS_PER_CREDIT = 100
SECONDS_PER_CREDIT = 60

# The only billable action.
FINAL_EXPORT = "final"

# Everything else a creator does in the studio is free.
FREE_KINDS = frozenset({
    "draft", "preview", "edit", "editing", "script", "subtitle", "subtitles",
    "image", "images", "regeneration", "regenerate", "compliance_scan",
    "compliance", "trailer", "trailers", "private_mode", "private_mode_test", "private_test",
})

# Same billing for all four engines. Names are normalised so "SkyReels-V2",
# "skyreel", "Long Live", "RealtimeOne", "Creator One" all land on one key.
ENGINE_ALIASES = {
    "creatorone": "creatorone", "creator": "creatorone", "creatoronestudio": "creatorone",
    "creatoroneaistudio": "creatorone",
    "realtimeone": "realtimeone", "realtime": "realtimeone",
    "skyreel": "skyreel", "skyreels": "skyreel", "skyreelsv2": "skyreel", "skyreelv2": "skyreel",
    "longlive": "longlive",
}
BILLED_ENGINES = ("creatorone", "realtimeone", "skyreel", "longlive")

Number = Union[int, float, str, Decimal]


def credits_hundredths_for_seconds(seconds: Number) -> int:
    """Exact runtime (seconds) -> cost in hundredths of a credit.

    seconds / 60 rounded half-up to 2 decimals, returned as an int
    (e.g. 30 s -> 50, meaning 0.50 credits). Never rounds up to a full minute.
    """
    try:
        s = Decimal(str(seconds))
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid duration: {seconds!r}")
    if not s.is_finite() or s < 0:
        raise ValueError(f"invalid duration: {seconds!r}")
    credits = (s / Decimal(SECONDS_PER_CREDIT)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return int(credits * HUNDREDTHS_PER_CREDIT)


def hundredths_to_credits(h: int) -> float:
    """Int hundredths -> float credits with 2 decimals, for API responses only."""
    return float((Decimal(int(h)) / HUNDREDTHS_PER_CREDIT).quantize(Decimal("0.01")))


def format_credits(h: int) -> str:
    return f"{hundredths_to_credits(h):.2f}"


def credits_to_hundredths(credits: Number) -> int:
    """Whole/decimal credits (e.g. an allowance of 5) -> hundredths."""
    return int((Decimal(str(credits)) * HUNDREDTHS_PER_CREDIT).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def normalize_kind(kind: Optional[str]) -> str:
    k = (kind or FINAL_EXPORT).strip().lower().replace("-", "_").replace(" ", "_")
    if k in ("final", "final_export", "export"):
        return FINAL_EXPORT
    return k


def is_billable(kind: Optional[str]) -> bool:
    """Only a final export is billable. Unknown kinds are treated as billable
    only if they are 'final'; anything listed in FREE_KINDS is free."""
    return normalize_kind(kind) == FINAL_EXPORT


def normalize_engine(engine: Optional[str]) -> str:
    if not engine:
        return "creatorone"
    key = "".join(ch for ch in engine.lower() if ch.isalnum())
    return ENGINE_ALIASES.get(key, key)


def probe_duration_seconds(path: str) -> float:
    """Measure the real runtime of an exported file with ffprobe.

    Uses the container duration (what a player shows). Raises if the file
    can't be read, so a broken export is treated as failed and not billed.
    """
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise RuntimeError("ffprobe not installed")
    out = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
        capture_output=True, text=True, timeout=60,
    )
    if out.returncode != 0:
        raise ValueError(f"cannot read exported file: {out.stderr.strip()[:200]}")
    try:
        dur = float(json.loads(out.stdout)["format"]["duration"])
    except (KeyError, ValueError, TypeError):
        raise ValueError("exported file has no duration")
    if dur <= 0:
        raise ValueError("exported file has zero duration")
    return dur


async def ensure_ledger_indexes(db) -> None:
    """One ledger row per export: a retried 'export finished' call can never charge twice."""
    await db.credit_ledger.create_index("export_id", unique=True)
