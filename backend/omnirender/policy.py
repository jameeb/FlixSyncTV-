"""Lite and Core rules. The server decides the mode from the signed-in account; nothing a browser sends can widen it.

Core needs BOTH an internal (admin) account AND a named place on the Core member list. A creator or viewer account can
never be put on that list, and an account that becomes a creator stops being accepted at once."""
from dataclasses import dataclass, field
from typing import Dict, Tuple

LITE, CORE = 'lite', 'core'


class Denied(Exception):
    def __init__(self, message, status=403):
        super().__init__(message); self.message, self.status = message, status


@dataclass(frozen=True)
class Mode:
    name: str
    title: str
    max_pixels: int
    fps: Tuple[int, ...]
    max_active_jobs: int            # per creator for Lite, for the whole studio for Core
    max_running_tasks: int
    frames_per_day: int
    max_frames_per_job: int
    priority: Tuple[int, int]       # allowed range; Core's floor is above Lite's ceiling
    attempts: int
    asset_bytes: int
    presets: Dict[str, Dict] = field(default_factory=dict)


MODES = {
    LITE: Mode(LITE, 'OmniRender Lite', 1920 * 1080, (24, 30), 2, 2, 7200, 3600, (1, 40), 3, 50 << 20, {
        'draft':       {'supersample': 1, 'crf': 23, 'encode': 'veryfast'},
        'anime':       {'supersample': 1, 'crf': 18, 'encode': 'medium', 'grade': 'clean'},
        'live_action': {'supersample': 1, 'crf': 18, 'encode': 'medium', 'grade': 'natural'}}),
    CORE: Mode(CORE, 'OmniRender Core', 3840 * 2160, (24, 30, 60), 20, 64, 1_000_000, 250_000, (50, 100), 5, 2 << 30, {
        'studio_anime':       {'supersample': 1, 'crf': 12, 'encode': 'slow', 'grade': 'clean', 'invent': 0.01},
        'studio_live_action': {'supersample': 1, 'crf': 12, 'encode': 'slow', 'grade': 'natural', 'invent': 0.01},
        'studio_review':      {'supersample': 1, 'crf': 18, 'encode': 'medium', 'invent': 0.01}}),
}
# Sizes that have passed a real render test (docs/omnirender/TEST_RESULTS.md). Anything else is refused, not promised.
VERIFIED = {(1280, 720): (24, 30), (1920, 1080): (24,)}


async def allow(db, user, mode):
    """The single gate for people. Raises Denied unless this account may use this mode right now."""
    if mode not in MODES:
        raise Denied('No such render mode', 404)
    role = (user or {}).get('role')
    if mode == LITE:
        if role != 'creator':
            raise Denied('OmniRender Lite is for CreatorHub creator accounts')
        return MODES[LITE]
    if role != 'admin' or not await db.omnirender_core_members.find_one({'user_id': user['id']}):
        raise Denied('No such render mode', 404)            # does not confirm to outsiders that Core is here
    return MODES[CORE]


async def grant_core(db, by, user_id):
    if (by or {}).get('role') != 'admin':
        raise Denied('Not allowed')
    who = await db.users.find_one({'id': user_id}, {'_id': 0, 'role': 1})
    if not who:
        raise Denied('No such account', 404)
    if who.get('role') != 'admin':
        raise Denied('Core is for internal studio accounts only; creator and viewer accounts cannot be added', 409)
    await db.omnirender_core_members.update_one({'user_id': user_id}, {'$set': {'user_id': user_id, 'by': by['id']}}, upsert=True)


async def revoke_core(db, by, user_id):
    if (by or {}).get('role') != 'admin':
        raise Denied('Not allowed')
    await db.omnirender_core_members.delete_one({'user_id': user_id})
