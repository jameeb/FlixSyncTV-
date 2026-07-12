"""
CreatorOne Kaggle Kernel Poller.

Watches every kernel pushed via `/api/gpu/rotation/kaggle/kernel/push` and
executes the closed loop:

  running → complete → download outputs → vault upload (retry+confirm) →
    register reel → mark session done.

Everything upstream (kernel push, model attachment) already happens
synchronously; this task fills in the async completion path so the user
can walk away and come back to a finished reel.
"""
from __future__ import annotations

import asyncio
import logging
import os
import tempfile
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from services import kaggle_kernel, vault_uploader

logger = logging.getLogger(__name__)

_task: asyncio.Task | None = None
POLL_SECONDS = 60

# Local staging dir for MP4s so the Motion Engine bridge can serve them
# unauthenticated via /api/media/video/{filename} — the Open-Sora contract
# expects a raw MP4 downloadable via the URL returned in /status.
_LOCAL_STAGE_DIR = Path("/app/backend/generated_video")
_LOCAL_STAGE_DIR.mkdir(parents=True, exist_ok=True)


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def _pushed_col(db: AsyncIOMotorDatabase):
    return db["kaggle_pushed_kernels"]


async def _reels_col(db: AsyncIOMotorDatabase):
    return db["studio_reels"]


async def register_pushed(
    db: AsyncIOMotorDatabase,
    kernel_ref: str,
    kernel_id: int,
    prompt: str,
    session_id: str | None = None,
) -> None:
    """Called by the /push endpoint immediately after a successful Kaggle push."""
    col = await _pushed_col(db)
    await col.update_one(
        {"kernel_ref": kernel_ref},
        {"$set": {
            "kernel_ref": kernel_ref,
            "kernel_id": kernel_id,
            "prompt": prompt,
            "session_id": session_id,
            "status": "running",
            "pushed_at": _now().isoformat(),
        }, "$setOnInsert": {"_id": uuid.uuid4().hex}},
        upsert=True,
    )


async def _download_output_zip(kernel_ref: str, dest_dir: Path) -> list[Path]:
    """Kaggle returns an output tarball via /kernels/output — fetch and extract."""
    resp = await kaggle_kernel.kernel_output(kernel_ref)
    files_meta = resp.get("files", [])
    downloaded: list[Path] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(300.0, connect=10.0), follow_redirects=True) as client:
        for f in files_meta:
            url = f.get("url")
            name = f.get("fileName") or f.get("name")
            if not url or not name:
                continue
            target = dest_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            try:
                r = await client.get(url, headers=kaggle_kernel._hdrs())
                r.raise_for_status()
                target.write_bytes(r.content)
                downloaded.append(target)
                # If it's a zip, extract MP4s inline.
                if name.endswith(".zip"):
                    with zipfile.ZipFile(target) as z:
                        for zi in z.namelist():
                            if zi.lower().endswith((".mp4", ".webm", ".mov")):
                                extracted = dest_dir / Path(zi).name
                                extracted.write_bytes(z.read(zi))
                                downloaded.append(extracted)
            except httpx.HTTPError as e:
                logger.warning("failed to download %s: %s", url, e)
    return downloaded


async def _process_completed_kernel(db: AsyncIOMotorDatabase, doc: dict) -> None:
    """Runs the full closed-loop for one completed kernel."""
    kernel_ref = doc["kernel_ref"]
    col = await _pushed_col(db)
    with tempfile.TemporaryDirectory(prefix="creatorone_") as td:
        tdp = Path(td)
        try:
            files = await _download_output_zip(kernel_ref, tdp)
        except Exception as e:
            logger.warning("output download failed for %s: %s", kernel_ref, e)
            await col.update_one({"kernel_ref": kernel_ref}, {"$set": {
                "status": "output_download_failed",
                "last_error": str(e),
                "last_check_at": _now().isoformat(),
            }})
            return

        media = [f for f in files if f.suffix.lower() in (".mp4", ".webm", ".mov")]
        if not media:
            await col.update_one({"kernel_ref": kernel_ref}, {"$set": {
                "status": "complete_no_media",
                "last_check_at": _now().isoformat(),
            }})
            return

        # Upload each media file with retry+confirm — only if the vault is configured.
        # When the vault is not configured, we don't park; local staging still runs
        # so the Motion Engine bridge can serve the MP4.
        from services import nextcloud_storage
        vault_configured = nextcloud_storage.configured()
        upload_summaries: list[dict[str, Any]] = []
        all_ok = True
        if vault_configured:
            for m in media:
                res = await vault_uploader.upload_with_retry(
                    db, m,
                    remote_subdir=f"renders/kaggle/{kernel_ref.split('/')[-1]}",
                    session_id=doc.get("session_id"),
                )
                upload_summaries.append({
                    "file": m.name,
                    "ok": res["ok"],
                    "attempts": res["attempts"],
                    "remote_url": res.get("remote_url"),
                    "size": res.get("size"),
                    "error": res.get("error"),
                })
                if not res["ok"]:
                    all_ok = False

        if vault_configured and not all_ok:
            await col.update_one({"kernel_ref": kernel_ref}, {"$set": {
                "status": "awaiting_upload_retry",
                "uploads": upload_summaries,
                "last_check_at": _now().isoformat(),
            }})
            logger.warning("Kernel %s outputs failed to upload; parked for retry", kernel_ref)
            return

        # Register as a completed Reel in the studio.
        reel = {
            "_id": uuid.uuid4().hex,
            "kernel_ref": kernel_ref,
            "prompt": doc.get("prompt"),
            "assets": [u["remote_url"] for u in upload_summaries if u["ok"]],
            "created_at": _now().isoformat(),
            "source": "kaggle_wan22",
        }
        reels = await _reels_col(db)
        await reels.insert_one(reel)

        # Also stage a local unauthenticated MP4 copy so the Motion Engine
        # bridge can serve it at /api/media/video/{filename}.
        local_filename = None
        local_url = None
        primary = next((m for m in media if m.suffix.lower() == ".mp4"), media[0] if media else None)
        if primary:
            local_filename = f"motion_engine_{doc.get('kernel_id')}.mp4"
            (_LOCAL_STAGE_DIR / local_filename).write_bytes(primary.read_bytes())
            local_url = f"/api/media/video/{local_filename}"

        await col.update_one({"kernel_ref": kernel_ref}, {"$set": {
            "status": "reel_registered",
            "reel_id": reel["_id"],
            "uploads": upload_summaries,
            "local_video_url": local_url,
            "local_video_file": local_filename,
            "last_check_at": _now().isoformat(),
        }})
        logger.info("Kernel %s → reel %s registered (%d assets, local=%s)", kernel_ref, reel["_id"], len(reel["assets"]), local_filename)


async def _tick(db: AsyncIOMotorDatabase) -> None:
    col = await _pushed_col(db)
    watched = await col.find({"status": {"$in": ["running", "output_download_failed", "awaiting_upload_retry"]}}).to_list(length=50)

    for doc in watched:
        kernel_ref = doc["kernel_ref"]
        try:
            status = await kaggle_kernel.kernel_status(kernel_ref)
        except Exception as e:
            logger.debug("kernel_status(%s) failed: %s", kernel_ref, e)
            continue

        kaggle_status = status.get("status")
        if kaggle_status == "error":
            await col.update_one({"kernel_ref": kernel_ref}, {"$set": {
                "status": "kernel_error",
                "kaggle_failure": status.get("failureMessage"),
                "last_check_at": _now().isoformat(),
            }})
            continue

        # Kaggle reports "complete" once the notebook has finished. Also handle
        # `awaiting_upload_retry` by re-running the whole process (idempotent —
        # remote confirmation means files won't be re-uploaded if already there).
        if kaggle_status == "complete" or doc["status"] in ("output_download_failed", "awaiting_upload_retry"):
            await _process_completed_kernel(db, doc)


async def _loop(db: AsyncIOMotorDatabase) -> None:
    while True:
        try:
            await _tick(db)
        except Exception as e:
            logger.warning("kaggle poller tick error: %s", e)
        await asyncio.sleep(POLL_SECONDS)


async def start_poller(db: AsyncIOMotorDatabase) -> None:
    global _task
    if _task and not _task.done():
        return
    _task = asyncio.create_task(_loop(db))


async def stop_poller() -> None:
    global _task
    if _task:
        _task.cancel()
        _task = None
