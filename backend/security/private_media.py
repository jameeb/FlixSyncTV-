"""Private media: uploads that belong to one person, served only to them or through a signed link.

* Uploads stream to disk in chunks (no whole-file reads), with a size limit per kind and a check
  that the bytes really are the claimed type.
* Every file gets a record in `media_files` (owner, project, kind, size, sha256).
* The owner downloads with their session; anyone else needs a signed link the owner made,
  which names one file and expires (default 1 hour). Links work in <video>/<img> tags because
  they need no cookie. Video supports seeking (HTTP Range).
* Files live under MEDIA_DIR (default /mnt/encrypted_data/uploads) and are never served by a
  static file server.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import time
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile

KINDS = {
    "video": ({".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}, "MEDIA_MAX_VIDEO_MB", 20480),
    "audio": ({".mp3", ".wav", ".aac", ".flac", ".ogg", ".m4a"}, "MEDIA_MAX_AUDIO_MB", 1024),
    "image": ({".jpg", ".jpeg", ".png", ".webp", ".gif"}, "MEDIA_MAX_IMAGE_MB", 50),
    "animation": ({".gif", ".webm", ".apng", ".png"}, "MEDIA_MAX_ANIMATION_MB", 500),
}
TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".m4v": "video/mp4", ".webm": "video/webm",
         ".mkv": "video/x-matroska", ".avi": "video/x-msvideo", ".mp3": "audio/mpeg", ".wav": "audio/wav",
         ".aac": "audio/aac", ".flac": "audio/flac", ".ogg": "audio/ogg", ".m4a": "audio/mp4",
         ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp",
         ".gif": "image/gif", ".apng": "image/apng"}


def media_dir() -> Path:
    p = Path(os.environ.get("MEDIA_DIR", "/mnt/encrypted_data/uploads"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def looks_like(head: bytes, ext: str) -> bool:
    """Magic-number check: the first bytes must match the file type."""
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext in (".png", ".apng"):
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext == ".gif":
        return head[:6] in (b"GIF87a", b"GIF89a")
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext in (".mp4", ".mov", ".m4v", ".m4a"):
        return head[4:8] in (b"ftyp", b"moov", b"mdat", b"wide", b"free", b"skip")
    if ext in (".webm", ".mkv"):
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if ext == ".avi":
        return head[:4] == b"RIFF" and head[8:12] == b"AVI "
    if ext == ".wav":
        return head[:4] == b"RIFF" and head[8:12] == b"WAVE"
    if ext == ".mp3":
        return head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if ext == ".flac":
        return head[:4] == b"fLaC"
    if ext == ".ogg":
        return head[:4] == b"OggS"
    if ext == ".aac":
        return len(head) > 1 and head[0] == 0xFF and (head[1] & 0xF6) == 0xF0
    return False


async def owns_project(db, user: dict, project_id: str) -> bool:
    uid, email = str(user.get("id")), user.get("email")
    if await db.projects.find_one({"id": project_id, "creator_id": uid}, {"_id": 0, "id": 1}):
        return True
    owners = [uid] + ([email] if email else [])
    return bool(await db.studio_projects.find_one({"project_id": project_id, "owner_id": {"$in": owners}}, {"_id": 0, "project_id": 1}))


async def save_upload(db, file: UploadFile, kind: str, user: dict, project_id: Optional[str] = None,
                      episode_id: Optional[str] = None) -> dict:
    exts, env, default_mb = KINDS[kind]
    ext = Path(file.filename or "").suffix.lower()
    if ext not in exts:
        raise HTTPException(status_code=400, detail=f"Invalid {kind} format. Allowed: {', '.join(sorted(exts))}")
    if project_id and not await owns_project(db, user, project_id):
        raise HTTPException(status_code=404, detail="Project not found")
    limit = int(os.environ.get(env, default_mb)) << 20
    file_id = uuid.uuid4().hex
    folder = media_dir() / kind
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{file_id}{ext}"
    h, size, head = hashlib.sha256(), 0, b""
    try:
        with open(path, "wb") as out:
            while True:
                chunk = await file.read(1 << 20)
                if not chunk:
                    break
                if len(head) < 16:
                    head += chunk[:16 - len(head)]
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status_code=413, detail=f"File is larger than {limit >> 20} MB")
                h.update(chunk)
                out.write(chunk)
        if size == 0 or not looks_like(head, ext):
            raise HTTPException(status_code=415, detail="The file's contents do not match its type")
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    os.chmod(path, 0o600)
    doc = {"id": file_id, "owner": str(user["id"]), "project_id": project_id, "episode_id": episode_id,
           "kind": kind, "ext": ext, "path": str(path), "filename": (file.filename or "")[:200],
           "bytes": size, "sha256": h.hexdigest(), "created_at": time.time(), "visibility": "private"}
    await db.media_files.insert_one(dict(doc))
    return doc


# ---------------------------------------------------------------- signed links

def _key() -> bytes:
    from security.session_auth import jwt_secret
    return hmac.new(jwt_secret().encode(), b"flixsync-private-media-v1", hashlib.sha256).digest()


def sign(file_id: str, expires: int) -> str:
    return hmac.new(_key(), f"{file_id}:{expires}".encode(), hashlib.sha256).hexdigest()


def signed_url(file_id: str, ttl_s: int = 3600) -> tuple[str, int]:
    ttl_s = max(30, min(int(ttl_s), 7 * 86400))
    exp = int(time.time()) + ttl_s
    return f"/api/media/{file_id}?exp={exp}&sig={sign(file_id, exp)}", exp


def check_signature(file_id: str, exp: int, sig: str) -> bool:
    if exp < time.time():
        return False
    return hmac.compare_digest(sign(file_id, int(exp)), sig or "")
