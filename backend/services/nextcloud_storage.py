"""
CreatorOne Asset Vault — self-hosted Nextcloud (WebDAV) archiving.

Configure via PUT /api/storage/config (URL + username + app password).
When configured, every generated artifact (renders, storyboards, enhancements)
is mirrored to the user's own Nextcloud under CreatorOne/{category}/.
Uploads run in daemon threads and never block or break generation.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

COLLECTION = "storage_settings"
_CACHE_TTL = 60.0
_cache: dict = {"cfg": None, "ts": 0.0}
_mongo = None


def _collection():
    global _mongo
    if _mongo is None:
        from pymongo import MongoClient
        _mongo = MongoClient(os.environ["MONGO_URL"])
    return _mongo[os.environ["DB_NAME"]][COLLECTION]


def get_config(force: bool = False) -> dict:
    now = time.time()
    if not force and _cache["cfg"] is not None and now - _cache["ts"] < _CACHE_TTL:
        return _cache["cfg"]
    try:
        doc = _collection().find_one({"_id": "nextcloud"}) or {}
    except Exception:
        logger.warning("Vault config read failed", exc_info=True)
        doc = {}
    cfg = {
        "url": (doc.get("url") or "").rstrip("/"),
        "username": doc.get("username") or "",
        "app_password": doc.get("app_password") or "",
    }
    _cache.update(cfg=cfg, ts=now)
    return cfg


def save_config(url: str, username: str, app_password: str) -> None:
    url = (url or "").strip().rstrip("/")
    if not url:
        _collection().delete_one({"_id": "nextcloud"})
        _cache.update(cfg=None, ts=0.0)
        return
    if not app_password:
        existing = _collection().find_one({"_id": "nextcloud"}) or {}
        app_password = existing.get("app_password") or ""
    _collection().update_one(
        {"_id": "nextcloud"},
        {"$set": {"url": url, "username": username.strip(), "app_password": app_password}},
        upsert=True,
    )
    _cache.update(cfg=None, ts=0.0)


def configured() -> bool:
    cfg = get_config()
    return bool(cfg["url"] and cfg["username"] and cfg["app_password"])


def _dav_root(cfg: dict) -> str:
    return f"{cfg['url']}/remote.php/dav/files/{cfg['username']}"


def test_connection() -> Tuple[bool, str]:
    cfg = get_config(force=True)
    if not (cfg["url"] and cfg["username"] and cfg["app_password"]):
        return False, "Vault not configured"
    try:
        r = httpx.request(
            "PROPFIND", f"{_dav_root(cfg)}/",
            auth=(cfg["username"], cfg["app_password"]),
            headers={"Depth": "0"},
            timeout=httpx.Timeout(10.0, connect=5.0),
        )
        if r.status_code in (200, 207):
            return True, "Connected"
        if r.status_code == 401:
            return False, "Authentication failed — check username / app password"
        return False, f"Nextcloud responded HTTP {r.status_code}"
    except httpx.HTTPError as e:
        return False, f"Unreachable: {e}"


def _mkcol(client: httpx.Client, root: str, path: str) -> None:
    r = client.request("MKCOL", f"{root}/{path}")
    if r.status_code not in (201, 405):  # 405 = already exists
        logger.warning("Vault MKCOL %s -> HTTP %s", path, r.status_code)


def _upload(category: str, file_path: str) -> None:
    cfg = get_config()
    if not (cfg["url"] and cfg["username"] and cfg["app_password"]):
        return
    p = Path(file_path)
    if not p.exists():
        logger.warning("Vault archive skipped — missing file %s", file_path)
        return
    root = _dav_root(cfg)
    try:
        with httpx.Client(
            auth=(cfg["username"], cfg["app_password"]),
            timeout=httpx.Timeout(120.0, connect=5.0),
        ) as client:
            _mkcol(client, root, "CreatorOne")
            _mkcol(client, root, f"CreatorOne/{category}")
            r = client.put(f"{root}/CreatorOne/{category}/{p.name}", content=p.read_bytes())
            if r.status_code in (201, 204):
                logger.info("Vault archived %s/%s (%d bytes)", category, p.name, p.stat().st_size)
            else:
                logger.warning("Vault upload %s failed: HTTP %s", p.name, r.status_code)
    except Exception:
        logger.warning("Vault upload failed for %s", file_path, exc_info=True)


def archive(category: str, file_path) -> None:
    """Fire-and-forget mirror of a generated artifact to the vault."""
    if not configured():
        return
    threading.Thread(target=_upload, args=(category, str(file_path)), daemon=True).start()
