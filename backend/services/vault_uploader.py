"""
CreatorOne Vault Uploader — retry-with-confirm upload to the Nextcloud vault.

Fills the gap in `nextcloud_storage.archive()` (fire-and-forget, no retry,
no confirmation). Every upload attempt is logged to the `vault_uploads`
MongoDB collection so the orchestrator can:

  - block Vast.ai/Kaggle shutdown until an upload confirms
  - retry from a background scheduler on transient failures
  - surface stuck uploads in the UI

Contract:
  upload_with_retry(local_path, remote_subdir, session_id) ->
    {
      "ok": bool,
      "attempts": int,
      "remote_url": str | None,
      "size": int | None,
      "error": str | None,
      "upload_id": str,
    }
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from motor.motor_asyncio import AsyncIOMotorDatabase

from services import nextcloud_storage

logger = logging.getLogger(__name__)

# Exponential backoff schedule (seconds) — 5 attempts, ~17 min max wait.
BACKOFF_SCHEDULE = [10, 30, 90, 300, 900]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _md5(path: Path) -> str:
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


async def _uploads_col(db: AsyncIOMotorDatabase):
    return db["vault_uploads"]


def _sync_put(cfg: dict, remote_path: str, body: bytes, timeout_s: float = 300.0) -> tuple[int, int]:
    """PUT a file to Nextcloud WebDAV and PROPFIND back for size confirmation."""
    root = nextcloud_storage._dav_root(cfg)
    with httpx.Client(
        auth=(cfg["username"], cfg["app_password"]),
        timeout=httpx.Timeout(timeout_s, connect=10.0),
    ) as client:
        # Ensure parent dirs exist.
        parts = remote_path.strip("/").split("/")
        acc = ""
        for seg in parts[:-1]:
            acc = f"{acc}/{seg}" if acc else seg
            r = client.request("MKCOL", f"{root}/{acc}")
            if r.status_code not in (201, 405):  # 405 = exists
                logger.debug("MKCOL %s -> %s", acc, r.status_code)
        # PUT the body.
        r = client.put(f"{root}/{remote_path}", content=body)
        put_code = r.status_code
        if put_code not in (201, 204):
            return put_code, 0
        # PROPFIND to confirm size (Nextcloud returns getcontentlength).
        p = client.request(
            "PROPFIND", f"{root}/{remote_path}",
            headers={"Depth": "0"},
        )
        if p.status_code not in (200, 207):
            return put_code, 0
        # Parse getcontentlength from the XML.
        import re
        m = re.search(r"<d:getcontentlength[^>]*>(\d+)</d:getcontentlength>", p.text)
        return put_code, int(m.group(1)) if m else 0


async def upload_with_retry(
    db: AsyncIOMotorDatabase,
    local_path: str | Path,
    remote_subdir: str = "renders",
    session_id: Optional[str] = None,
    filename: Optional[str] = None,
) -> dict:
    """Upload a local file to the vault with exponential-backoff retry and
    size confirmation. Records every attempt to the `vault_uploads` collection.
    """
    p = Path(local_path)
    if not p.exists():
        return {"ok": False, "attempts": 0, "error": f"local file missing: {p}", "upload_id": None}

    if not nextcloud_storage.configured():
        return {"ok": False, "attempts": 0, "error": "vault not configured", "upload_id": None}

    cfg = nextcloud_storage.get_config(force=True)
    body = p.read_bytes()
    expected_size = len(body)
    expected_md5 = _md5(p)
    fname = filename or p.name
    remote_path = f"CreatorOne/{remote_subdir.strip('/')}/{fname}"

    upload_id = uuid.uuid4().hex
    col = await _uploads_col(db)
    await col.insert_one({
        "_id": upload_id,
        "session_id": session_id,
        "local_path": str(p),
        "remote_path": remote_path,
        "size": expected_size,
        "md5": expected_md5,
        "status": "pending",
        "attempts": 0,
        "created_at": _now().isoformat(),
    })

    last_error: Optional[str] = None
    loop = asyncio.get_running_loop()

    for attempt in range(1, len(BACKOFF_SCHEDULE) + 1):
        try:
            put_code, confirmed_size = await loop.run_in_executor(
                None, _sync_put, cfg, remote_path, body, 300.0,
            )
            if put_code in (201, 204) and confirmed_size == expected_size:
                await col.update_one({"_id": upload_id}, {"$set": {
                    "status": "ok",
                    "attempts": attempt,
                    "confirmed_size": confirmed_size,
                    "completed_at": _now().isoformat(),
                }})
                logger.info("Vault confirmed %s (%d bytes) in %d attempts", remote_path, confirmed_size, attempt)
                return {
                    "ok": True,
                    "attempts": attempt,
                    "remote_url": f"{cfg['url']}/remote.php/dav/files/{cfg['username']}/{remote_path}",
                    "size": confirmed_size,
                    "error": None,
                    "upload_id": upload_id,
                }
            last_error = f"put={put_code}, confirmed_size={confirmed_size} != {expected_size}"
        except httpx.HTTPError as e:
            last_error = f"http error: {e}"
        except Exception as e:
            last_error = f"unexpected: {e}"

        await col.update_one({"_id": upload_id}, {"$set": {
            "status": "retrying",
            "attempts": attempt,
            "last_error": last_error,
            "last_attempt_at": _now().isoformat(),
        }})
        # Sleep only if there are more attempts to make.
        if attempt < len(BACKOFF_SCHEDULE):
            wait = BACKOFF_SCHEDULE[attempt - 1]
            logger.warning("Vault upload attempt %d failed (%s) — retrying in %ds", attempt, last_error, wait)
            await asyncio.sleep(wait)

    await col.update_one({"_id": upload_id}, {"$set": {
        "status": "failed",
        "last_error": last_error,
        "failed_at": _now().isoformat(),
    }})
    return {"ok": False, "attempts": len(BACKOFF_SCHEDULE), "error": last_error, "upload_id": upload_id}


async def list_pending(db: AsyncIOMotorDatabase, session_id: Optional[str] = None) -> list[dict]:
    q: dict[str, Any] = {"status": {"$in": ["pending", "retrying", "failed"]}}
    if session_id:
        q["session_id"] = session_id
    col = await _uploads_col(db)
    docs = await col.find(q).to_list(length=200)
    for d in docs:
        d.pop("_id", None)
    return docs


async def all_confirmed(db: AsyncIOMotorDatabase, session_id: str) -> bool:
    """Return True iff every upload attached to `session_id` is status=ok."""
    col = await _uploads_col(db)
    pending = await col.count_documents({
        "session_id": session_id,
        "status": {"$ne": "ok"},
    })
    return pending == 0
