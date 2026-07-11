"""GPU Rotation background scheduler.

Wakes every minute, checks if the current session has ≤ TRANSITION_LEAD_MINUTES
remaining, and if so calls `transition_next` to gracefully end the session
(triggering vault upload / Vast.ai shutdown) and start the next platform.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from motor.motor_asyncio import AsyncIOMotorDatabase

from services import gpu_rotation

logger = logging.getLogger(__name__)

_task: asyncio.Task | None = None
POLL_SECONDS = 60


async def _tick(db: AsyncIOMotorDatabase) -> None:
    state = await gpu_rotation.get_state(db)
    expires_iso = state.get("current_session_expires_at")
    if not expires_iso or not state.get("current_session_id"):
        return
    expires = datetime.fromisoformat(expires_iso)
    remaining_min = (expires - datetime.now(timezone.utc)).total_seconds() / 60.0
    if remaining_min <= gpu_rotation.TRANSITION_LEAD_MINUTES:
        logger.info(
            "GPU rotation: %s has %.1f min left → auto-transitioning",
            state.get("current_platform"), remaining_min,
        )
        try:
            await gpu_rotation.transition_next(db, reason=f"auto (T-{int(remaining_min)}min)")
        except Exception as e:
            logger.warning("auto-transition failed: %s", e)


async def _loop(db: AsyncIOMotorDatabase) -> None:
    while True:
        try:
            await _tick(db)
        except Exception as e:
            logger.warning("scheduler tick error: %s", e)
        await asyncio.sleep(POLL_SECONDS)


async def start_scheduler(db: AsyncIOMotorDatabase) -> None:
    global _task
    if _task and not _task.done():
        return
    _task = asyncio.create_task(_loop(db))


async def stop_scheduler() -> None:
    global _task
    if _task:
        _task.cancel()
        _task = None
