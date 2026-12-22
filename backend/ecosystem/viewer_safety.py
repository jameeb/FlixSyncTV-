"""FlixSyncTV viewer safety: age verification, profile visibility and parental controls.

The rules that keep minors away from adult titles, enforced on the server for every catalog read and playback:
  1. The account must hold an adult age status at the required level (default: "verified", set only by an admin
     after an ID check, or by a configured verification provider). A self-declared date of birth alone is not enough
     unless AFTER_DARK_REQUIRED_LEVEL=self_declared is set on purpose.
  2. A declared age under 18 locks the account out of adult titles. Only an admin can lift that lock.
  3. Kids profiles can never be cleared for adult titles, whatever the account status.
  4. The account owner turns After Dark on per profile, behind a parental PIN.
  5. Each viewing session on a cleared profile is unlocked with that PIN (4-hour session token), so a child using a
     parent's profile still meets the PIN. Can be switched off with AFTER_DARK_SESSION_REQUIRED=0.
  6. The 10 PM - 5 AM window is promotion only and plays no part in these checks.
"""
from __future__ import annotations

import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional

from passlib.context import CryptContext

from .common import clean, db, now_iso
from .maturity import (ADULT_AGE, DEFAULT_PROFILE_MAX_AGE, KIDS_PROFILE_MAX_AGE, age_from_dob, rating_age)

_pwd = CryptContext(schemes=["bcrypt"], deprecated="auto")
LEVELS = {"none": 0, "rejected": 0, "minor": 0, "self_declared": 1, "verified": 2}
SESSION_HOURS = 4


class SafetyError(Exception):
    def __init__(self, code: str, message: str, status: int = 403):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status


def required_level() -> str:
    lvl = os.environ.get("AFTER_DARK_REQUIRED_LEVEL", "verified")
    return lvl if lvl in ("self_declared", "verified") else "verified"


def session_required() -> bool:
    return os.environ.get("AFTER_DARK_SESSION_REQUIRED", "1") not in ("0", "false", "no")


# ----------------------------------------------------------------------------- age status
async def age_status(user_id: str) -> Dict:
    doc = clean(await db.fs_age_status.find_one({"user_id": user_id}))
    return doc or {"user_id": user_id, "status": "none"}


async def declare_dob(user_id: str, dob: str) -> Dict:
    try:
        age = age_from_dob(dob)
    except ValueError as e:
        raise SafetyError("bad_dob", str(e), 422)
    if age > 120:
        raise SafetyError("bad_dob", "date of birth is not plausible", 422)
    cur = await age_status(user_id)
    status = cur.get("status", "none")
    if status in ("minor", "rejected"):
        raise SafetyError("locked", "This account's age status can only be changed by FlixSyncTV support.", 403)
    if status == "verified":
        raise SafetyError("already_verified", "This account is already verified.", 409)
    new_status = "minor" if age < ADULT_AGE else "self_declared"
    entry = {"at": now_iso(), "event": "declared", "age": age, "result": new_status}
    await db.fs_age_status.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "status": new_status, "dob_declared": dob, "age_at_declaration": age,
                  "updated_at": now_iso()}, "$push": {"history": entry}}, upsert=True)
    return await age_status(user_id)


async def admin_set_verification(user_id: str, approve: bool, admin_id: str, method: str, note: str = "") -> Dict:
    cur = await age_status(user_id)
    if approve:
        if cur.get("status") == "none" or cur.get("age_at_declaration") is None:
            raise SafetyError("no_declaration", "The account has not declared a date of birth yet.", 409)
        if cur.get("status") == "minor" or int(cur.get("age_at_declaration", 0)) < ADULT_AGE:
            raise SafetyError("minor", "A declared age under 18 cannot be verified as adult.", 409)
    new_status = "verified" if approve else "rejected"
    entry = {"at": now_iso(), "event": "admin_review", "by": admin_id, "method": method, "note": note[:500],
             "result": new_status}
    await db.fs_age_status.update_one(
        {"user_id": user_id},
        {"$set": {"user_id": user_id, "status": new_status, "verified_by": admin_id, "verified_at": now_iso(),
                  "method": method, "updated_at": now_iso()}, "$push": {"history": entry}}, upsert=True)
    return await age_status(user_id)


def account_cleared(status_doc: Dict) -> bool:
    st = status_doc.get("status", "none")
    if st in ("minor", "rejected", "none"):
        return False
    if int(status_doc.get("age_at_declaration") or 0) < ADULT_AGE:
        return False
    return LEVELS.get(st, 0) >= LEVELS[required_level()]


# ----------------------------------------------------------------------------- parental PIN
def _valid_pin(pin: Optional[str]) -> bool:
    return bool(pin) and re.fullmatch(r"\d{4,8}", pin) is not None


async def set_parental_pin(user_id: str, new_pin: str, current_pin: Optional[str]) -> Dict:
    if not _valid_pin(new_pin):
        raise SafetyError("bad_pin", "The PIN must be 4 to 8 digits.", 422)
    existing = await db.fs_parental.find_one({"user_id": user_id})
    if existing and not (current_pin and _pwd.verify(current_pin, existing["pin_hash"])):
        raise SafetyError("pin_wrong", "The current parental PIN is wrong.", 403)
    await db.fs_parental.update_one({"user_id": user_id},
                                    {"$set": {"user_id": user_id, "pin_hash": _pwd.hash(new_pin), "set_at": now_iso()}},
                                    upsert=True)
    return {"pin_set": True}


async def check_pin(user_id: str, pin: Optional[str]) -> None:
    existing = await db.fs_parental.find_one({"user_id": user_id})
    if not existing:
        raise SafetyError("no_pin", "Set a parental PIN first.", 409)
    if not (pin and _pwd.verify(pin, existing["pin_hash"])):
        raise SafetyError("pin_wrong", "The parental PIN is wrong.", 403)


# ----------------------------------------------------------------------------- profile controls
def _is_kids(profile: Optional[Dict]) -> bool:
    if profile is None:
        return True  # no profile chosen: treat as the most restricted case
    return bool(profile.get("is_kids_mode")) or profile.get("profile_type") == "kids"


async def profile_controls(profile: Optional[Dict]) -> Dict:
    if profile is None:
        return {"profile_id": None, "kids": True, "max_age": KIDS_PROFILE_MAX_AGE, "after_dark_enabled": False,
                "show_after_dark": False, "dark_theme": False, "timezone": None}
    doc = clean(await db.fs_profile_controls.find_one({"profile_id": profile["id"]})) or {}
    kids = _is_kids(profile)
    max_age = int(doc.get("max_age", KIDS_PROFILE_MAX_AGE if kids else DEFAULT_PROFILE_MAX_AGE))
    if kids:
        max_age = min(max_age, KIDS_PROFILE_MAX_AGE)
    ad = bool(doc.get("after_dark_enabled")) and not kids
    return {"profile_id": profile["id"], "kids": kids, "max_age": max_age, "after_dark_enabled": ad,
            "show_after_dark": ad and bool(doc.get("show_after_dark", True)),
            "dark_theme": bool(doc.get("dark_theme", False)), "timezone": doc.get("timezone")}


async def update_profile_controls(user: Dict, profile: Dict, changes: Dict, pin: Optional[str]) -> Dict:
    """Every change goes through the parental PIN. Turning After Dark on also needs a cleared adult account."""
    await check_pin(user["id"], pin)
    allowed = {k: changes[k] for k in ("max_age", "after_dark_enabled", "show_after_dark", "dark_theme", "timezone")
               if k in changes and changes[k] is not None}
    kids = _is_kids(profile)
    if "max_age" in allowed:
        allowed["max_age"] = max(0, min(int(allowed["max_age"]), ADULT_AGE - 1))  # 18+ only via After Dark
        if kids:
            allowed["max_age"] = min(allowed["max_age"], KIDS_PROFILE_MAX_AGE)
    if allowed.get("after_dark_enabled"):
        if kids:
            raise SafetyError("kids_profile", "A kids profile can never be cleared for After Dark.", 403)
        if not account_cleared(await age_status(user["id"])):
            raise SafetyError("age_not_verified", "The account must be age-verified as an adult first.", 403)
    allowed.update({"profile_id": profile["id"], "user_id": user["id"], "updated_at": now_iso()})
    await db.fs_profile_controls.update_one({"profile_id": profile["id"]}, {"$set": allowed}, upsert=True)
    if allowed.get("after_dark_enabled") is False:
        await db.fs_after_dark_sessions.delete_many({"profile_id": profile["id"]})
    return await profile_controls(profile)


# ----------------------------------------------------------------------------- After Dark session
async def unlock_session(user: Dict, profile: Optional[Dict], pin: Optional[str]) -> Dict:
    ctl = await profile_controls(profile)
    if not ctl["after_dark_enabled"]:
        raise SafetyError("profile_not_cleared", "After Dark is not turned on for this profile.", 403)
    if not account_cleared(await age_status(user["id"])):
        raise SafetyError("age_not_verified", "The account must be age-verified as an adult.", 403)
    await check_pin(user["id"], pin)
    token = secrets.token_urlsafe(32)
    exp = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    await db.fs_after_dark_sessions.insert_one({"token": token, "user_id": user["id"], "profile_id": profile["id"],
                                                "expires_at": exp.isoformat()})
    return {"session": token, "expires_at": exp.isoformat()}


async def session_valid(token: Optional[str], user: Dict, profile: Optional[Dict]) -> bool:
    if not session_required():
        return True
    if not token or profile is None:
        return False
    doc = await db.fs_after_dark_sessions.find_one({"token": token, "user_id": user["id"], "profile_id": profile["id"]})
    if not doc:
        return False
    return datetime.fromisoformat(doc["expires_at"]) > datetime.now(timezone.utc)


# ----------------------------------------------------------------------------- the one access decision
async def access_decision(user: Dict, profile: Optional[Dict], title: Dict, ad_session: Optional[str]) -> Dict:
    """Can this account + profile see / play this title right now? Fails closed."""
    try:
        age = rating_age(title.get("rating"))
    except ValueError:
        age = ADULT_AGE
    adult = age >= ADULT_AGE or bool(title.get("adult")) or title.get("destination") == "after_dark"
    ctl = await profile_controls(profile)
    if not adult:
        if age <= ctl["max_age"]:
            return {"allowed": True, "visible": True, "code": "ok"}
        return {"allowed": False, "visible": False, "code": "above_profile_rating",
                "reason": "This title is rated above this profile's limit."}
    if ctl["kids"]:
        return {"allowed": False, "visible": False, "code": "kids_profile", "reason": "Not available on this profile."}
    if not account_cleared(await age_status(user["id"])):
        return {"allowed": False, "visible": False, "code": "age_not_verified",
                "reason": "Adult titles need an age-verified account."}
    if not ctl["after_dark_enabled"]:
        return {"allowed": False, "visible": False, "code": "profile_not_cleared",
                "reason": "After Dark is off for this profile."}
    visible = ctl["show_after_dark"]
    if not await session_valid(ad_session, user, profile):
        return {"allowed": False, "visible": visible, "code": "session_locked",
                "reason": "Enter the parental PIN to unlock After Dark for this session."}
    return {"allowed": True, "visible": visible, "code": "ok"}
