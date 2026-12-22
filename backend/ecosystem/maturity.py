"""Content ratings, After Dark rules and the After Dark promotional window.

One numeric scale is used everywhere: the minimum viewer age a title is suitable for.
US film / TV labels map onto it so creators can pick the label they know.
"""
from __future__ import annotations

from datetime import datetime, time
from typing import Dict, Optional
from zoneinfo import ZoneInfo

ADULT_AGE = 18

# label -> minimum age
RATING_LABELS: Dict[str, int] = {
    "ALL": 0, "G": 0, "TV-Y": 0, "TV-G": 0,
    "7+": 7, "TV-Y7": 7, "PG": 7, "TV-PG": 7,
    "13+": 13, "PG-13": 13, "TV-14": 13,
    "16+": 16, "R": 17, "TV-MA": 17, "17+": 17,
    "18+": 18, "NC-17": 18, "AFTER-DARK-18": 18,
}

KIDS_PROFILE_MAX_AGE = 12          # a kids profile never sees anything above 7+/TV-Y7..PG (caps at 12)
DEFAULT_PROFILE_MAX_AGE = 17       # a normal adult profile: up to R / TV-MA. 18+ needs After Dark clearance.
PUBLIC_STORE_MAX_AGE = 13          # legacy public stores (CineVerse theaters, PanelVerse library) have no age gate

AFTER_DARK_SECTIONS = {
    "midnight_cinema": "Midnight Cinema",
    "adult_anime": "Adult Anime",
    "ecchi_nights": "Ecchi Nights",
    "late_night_thrillers": "Late Night Thrillers",
}

PEAK_START = time(22, 0)
PEAK_END = time(5, 0)
PEAK_LABEL = "\U0001F319 After Dark Peak"
DEFAULT_TZ = "America/Chicago"


def rating_age(label: Optional[str]) -> int:
    """Minimum age for a rating label. Unknown or missing ratings are treated as adult (fail closed)."""
    if label is None:
        return ADULT_AGE
    key = str(label).strip().upper()
    if key in RATING_LABELS:
        return RATING_LABELS[key]
    raise ValueError(f"unknown rating label: {label!r}")


def is_adult_rating(label: Optional[str]) -> bool:
    return rating_age(label) >= ADULT_AGE


def age_from_dob(dob: str, today: Optional[datetime] = None) -> int:
    d = datetime.strptime(dob, "%Y-%m-%d").date()
    t = (today or datetime.utcnow()).date()
    if d > t:
        raise ValueError("date of birth is in the future")
    return t.year - d.year - ((t.month, t.day) < (d.month, d.day))


def after_dark_window(now_utc: Optional[datetime] = None, tz: str = DEFAULT_TZ) -> Dict:
    """Promotional window only. It never blocks or allows playback; it only drives the badge and theme hint."""
    try:
        zone = ZoneInfo(tz)
    except Exception:
        zone = ZoneInfo(DEFAULT_TZ)
        tz = DEFAULT_TZ
    now = (now_utc or datetime.now(ZoneInfo("UTC"))).astimezone(zone)
    t = now.time()
    peak = t >= PEAK_START or t < PEAK_END
    return {
        "peak": peak,
        "indicator": PEAK_LABEL if peak else None,
        "window": "22:00-05:00",
        "timezone": tz,
        "local_time": now.strftime("%H:%M"),
        "suggest_dark_theme": peak,
        "note": "Promotional programming window only. All titles stay available at every hour.",
    }
