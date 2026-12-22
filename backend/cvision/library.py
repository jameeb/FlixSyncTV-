"""The one CVision image library: every generated, edited or uploaded image, with its full recipe.

Files live under CVISION_STORAGE_DIR/<owner>/; records live in MongoDB (cvision_images).
Edits never overwrite: each edit is a new record pointing at its parent (parent_id, root_id),
so any earlier version can be reopened (non-destructive history).
"""
from __future__ import annotations

import hashlib
import hmac
import io
import os
import time
from pathlib import Path
from typing import Dict, List, Optional

from PIL import Image

from db import db
from ecosystem.common import clean, new_id, now_iso, secret_key

from . import config

THUMB = 384


class LibraryError(Exception):
    def __init__(self, message: str, status: int = 404):
        super().__init__(message)
        self.message, self.status = message, status


def _owner_dir(owner_id: str) -> Path:
    safe = "".join(ch for ch in owner_id if ch.isalnum() or ch in "-_") or "anon"
    d = config.storage_root() / safe
    (d / "thumbs").mkdir(parents=True, exist_ok=True)
    return d


def file_token(image_id: str, owner_id: str, ttl: int = 6 * 3600) -> str:
    exp = int(time.time()) + ttl
    sig = hmac.new(secret_key().encode(), f"cvision:{image_id}:{owner_id}:{exp}".encode(), hashlib.sha256).hexdigest()
    return f"{exp}.{sig[:40]}"


def check_token(image_id: str, owner_id: str, token: str) -> bool:
    try:
        exp_s, sig = token.split(".", 1)
        exp = int(exp_s)
    except (ValueError, AttributeError):
        return False
    if exp < time.time():
        return False
    want = hmac.new(secret_key().encode(), f"cvision:{image_id}:{owner_id}:{exp}".encode(),
                    hashlib.sha256).hexdigest()[:40]
    return hmac.compare_digest(want, sig)


def _urls(doc: Dict) -> Dict:
    t = file_token(doc["id"], doc["owner_id"])
    doc["url"] = f"/api/cvision/files/{doc['id']}?t={t}"
    doc["thumb_url"] = f"/api/cvision/files/{doc['id']}?t={t}&thumb=1"
    return doc


async def save_image(owner_id: str, img: Image.Image, recipe: Dict, *, parent_id: Optional[str] = None,
                     source: str = "generated") -> Dict:
    iid = new_id("img_")
    d = _owner_dir(owner_id)
    img = img.convert("RGBA") if img.mode in ("RGBA", "LA", "P") and "A" in img.getbands() else img.convert("RGB")
    path = d / f"{iid}.png"
    img.save(path, "PNG")
    th = img.copy()
    th.thumbnail((THUMB, THUMB))
    th.convert("RGB").save(d / "thumbs" / f"{iid}.jpg", "JPEG", quality=85)
    root_id = iid
    if parent_id:
        parent = await db.cvision_images.find_one({"id": parent_id, "owner_id": owner_id})
        root_id = (parent or {}).get("root_id") or parent_id
    doc = {"id": iid, "owner_id": owner_id, "file": str(path), "width": img.width, "height": img.height,
           "has_alpha": "A" in img.getbands(), "bytes": path.stat().st_size, "source": source,
           "parent_id": parent_id, "root_id": root_id, "created_at": now_iso(), "favorite": False,
           "collection": recipe.pop("collection", None) if isinstance(recipe, dict) else None,
           "recipe": recipe, "mature": bool(recipe.get("mature")), "tags": recipe.get("tags", [])}
    await db.cvision_images.insert_one(dict(doc))
    return _urls(clean(doc))


async def get(owner_id: str, image_id: str) -> Dict:
    doc = clean(await db.cvision_images.find_one({"id": image_id, "owner_id": owner_id}))
    if not doc:
        raise LibraryError("Image not found")
    return _urls(doc)


async def open_image(owner_id: str, image_id: str) -> Image.Image:
    doc = await get(owner_id, image_id)
    img = Image.open(doc["file"])
    img.load()
    return img


async def list_images(owner_id: str, *, collection: Optional[str] = None, favorite: Optional[bool] = None,
                      root_id: Optional[str] = None, q: Optional[str] = None, limit: int = 60,
                      skip: int = 0) -> Dict:
    query: Dict = {"owner_id": owner_id}
    if collection:
        query["collection"] = collection
    if favorite is not None:
        query["favorite"] = favorite
    if root_id:
        query["root_id"] = root_id
    if q:
        query["recipe.prompt"] = {"$regex": __import__("re").escape(q), "$options": "i"}
    total = await db.cvision_images.count_documents(query)
    cur = db.cvision_images.find(query).sort("created_at", -1).skip(max(0, skip)).limit(max(1, min(limit, 200)))
    items = [_urls(clean(d)) async for d in cur]
    return {"total": total, "items": items}


async def history(owner_id: str, image_id: str) -> List[Dict]:
    doc = await get(owner_id, image_id)
    cur = db.cvision_images.find({"owner_id": owner_id, "root_id": doc["root_id"]}).sort("created_at", 1)
    return [_urls(clean(d)) async for d in cur]


async def update(owner_id: str, image_id: str, changes: Dict) -> Dict:
    allowed = {k: v for k, v in changes.items() if k in ("favorite", "collection", "tags", "title")}
    if allowed:
        r = await db.cvision_images.update_one({"id": image_id, "owner_id": owner_id}, {"$set": allowed})
        if r.matched_count == 0:
            raise LibraryError("Image not found")
    return await get(owner_id, image_id)


async def delete(owner_id: str, image_id: str) -> Dict:
    doc = await get(owner_id, image_id)
    await db.cvision_images.delete_one({"id": image_id, "owner_id": owner_id})
    for p in (Path(doc["file"]), Path(doc["file"]).parent / "thumbs" / f"{image_id}.jpg"):
        try:
            p.unlink()
        except FileNotFoundError:
            pass
    return {"deleted": image_id}


def file_path(doc: Dict, thumb: bool = False) -> str:
    if thumb:
        return str(Path(doc["file"]).parent / "thumbs" / f"{doc['id']}.jpg")
    return doc["file"]


async def import_upload(owner_id: str, data: bytes, filename: str) -> Dict:
    if len(data) > 25 * 1024 * 1024:
        raise LibraryError("Images up to 25 MB.", 413)
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        raise LibraryError("That file isn't an image CVision can read.", 422)
    if max(img.size) > 8192:
        raise LibraryError("Images up to 8192 pixels on a side.", 413)
    return await save_image(owner_id, img, {"task": "upload", "filename": os.path.basename(filename)[:200]},
                            source="upload")


# ------------------------------------------------------------------ characters (consistency profiles)
async def save_character(owner_id: str, data: Dict) -> Dict:
    cid = data.get("id") or new_id("chr_")
    doc = {"id": cid, "owner_id": owner_id, "name": (data.get("name") or "").strip()[:120],
           "description": (data.get("description") or "").strip()[:2000],
           "seed": data.get("seed"), "reference_image_ids": list(data.get("reference_image_ids") or [])[:8],
           "style": data.get("style"), "updated_at": now_iso()}
    for rid in doc["reference_image_ids"]:
        await get(owner_id, rid)   # must be the owner's own images
    await db.cvision_characters.update_one({"id": cid, "owner_id": owner_id}, {"$set": doc}, upsert=True)
    return doc


async def list_characters(owner_id: str) -> List[Dict]:
    return [clean(d) async for d in db.cvision_characters.find({"owner_id": owner_id}).sort("name", 1)]


async def get_character(owner_id: str, cid: str) -> Dict:
    doc = clean(await db.cvision_characters.find_one({"id": cid, "owner_id": owner_id}))
    if not doc:
        raise LibraryError("Character not found")
    return doc
