"""
Asset Vault settings — self-hosted Nextcloud archiving for generated assets.
"""

import asyncio
import logging

from fastapi import APIRouter, HTTPException, Depends
from ecosystem.common import current_admin_id
from pydantic import BaseModel

from services import nextcloud_storage

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/storage", tags=["storage"])


class StorageConfig(BaseModel):
    url: str = ""
    username: str = ""
    app_password: str = ""


@router.get("/config")
async def get_storage_config():
    cfg = nextcloud_storage.get_config(force=True)
    return {
        "configured": nextcloud_storage.configured(),
        "url": cfg["url"],
        "username": cfg["username"],
    }


@router.put("/config")
async def put_storage_config(body: StorageConfig, _admin: str = Depends(current_admin_id)):
    url = body.url.strip()
    if url and not url.startswith(("http://", "https://")):
        raise HTTPException(status_code=422, detail="URL must start with http:// or https:// (or be empty to disconnect)")
    if url and not body.username.strip():
        raise HTTPException(status_code=422, detail="Username is required")
    nextcloud_storage.save_config(url, body.username, body.app_password)
    if not url:
        return {"configured": False, "connected": False, "message": "Vault disconnected"}
    loop = asyncio.get_running_loop()
    ok, msg = await loop.run_in_executor(None, nextcloud_storage.test_connection)
    return {"configured": True, "connected": ok, "message": msg}


@router.post("/test")
async def test_storage(_admin: str = Depends(current_admin_id)):
    loop = asyncio.get_running_loop()
    ok, msg = await loop.run_in_executor(None, nextcloud_storage.test_connection)
    return {"connected": ok, "message": msg}


@router.get("/browse")
async def browse_vault(path: str = ""):
    """List a folder in the CreatorOne/ vault root.

    `path` is relative to CreatorOne/ (e.g. '', 'renders'). Returns
    { configured, connected, path, entries: [{name, path, is_dir, size, mtime, content_type}] }.
    """
    if not nextcloud_storage.configured():
        return {"configured": False, "connected": False, "path": path, "entries": [], "message": "Vault not configured"}
    loop = asyncio.get_running_loop()
    ok, msg, entries = await loop.run_in_executor(None, nextcloud_storage.list_folder, path)
    return {
        "configured": True,
        "connected": ok,
        "path": path,
        "entries": entries,
        "message": msg,
    }
