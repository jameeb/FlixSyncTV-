from fastapi import APIRouter, HTTPException, Depends, UploadFile, File, Form, Query, Request
from fastapi.responses import FileResponse
from typing import Dict, List, Optional
from pydantic import BaseModel
import logging
import os

from db import db
from ecosystem.common import current_user
from security import private_media as pm

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/upload", tags=["Upload"])
media_router = APIRouter(prefix="/api/media", tags=["Private media"])

# Size limits per kind are MEDIA_MAX_<KIND>_MB; files live under MEDIA_DIR (private, never served statically).
ALLOWED_VIDEO, ALLOWED_AUDIO, ALLOWED_IMAGE, ALLOWED_ANIMATION = (pm.KINDS[k][0] for k in ("video", "audio", "image", "animation"))

class UploadResponse(BaseModel):
    file_id: str
    filename: str
    file_type: str
    size_bytes: int
    url: str
    visibility: str = "private"


def _answer(doc: dict) -> UploadResponse:
    return UploadResponse(file_id=doc["id"], filename=doc["filename"], file_type=doc["kind"],
                          size_bytes=doc["bytes"], url=f"/api/upload/files/{doc['id']}")


async def _upload(kind: str, file: UploadFile, user: Dict, project_id: Optional[str], episode_id: Optional[str] = None):
    doc = await pm.save_upload(db, file, kind, user, project_id, episode_id)
    logger.info("%s uploaded by %s -> %s (%d bytes)", kind, user.get("id"), doc["id"], doc["bytes"])
    return _answer(doc)


@router.post("/video", response_model=UploadResponse)
async def upload_video(file: UploadFile = File(...), project_id: Optional[str] = Form(None),
                       episode_id: Optional[str] = Form(None), user: Dict = Depends(current_user)):
    """Upload a video (MP4, MOV, M4V, WebM, MKV, AVI). Private to the uploader."""
    return await _upload("video", file, user, project_id, episode_id)


@router.post("/audio", response_model=UploadResponse)
async def upload_audio(file: UploadFile = File(...), project_id: Optional[str] = Form(None), user: Dict = Depends(current_user)):
    """Upload audio (MP3, WAV, AAC, FLAC, OGG, M4A). Private to the uploader."""
    return await _upload("audio", file, user, project_id)


@router.post("/image", response_model=UploadResponse)
async def upload_image(file: UploadFile = File(...), project_id: Optional[str] = Form(None), user: Dict = Depends(current_user)):
    """Upload an image (JPEG, PNG, WebP, GIF). Private to the uploader."""
    return await _upload("image", file, user, project_id)


@router.post("/animation", response_model=UploadResponse)
async def upload_animation(file: UploadFile = File(...), project_id: Optional[str] = Form(None), user: Dict = Depends(current_user)):
    """Upload an animation (GIF, WebM, APNG). Private to the uploader."""
    return await _upload("animation", file, user, project_id)


async def _mine(file_id: str, user: Dict) -> dict:
    doc = await db.media_files.find_one({"id": file_id, "owner": str(user["id"])}, {"_id": 0})
    if not doc or not os.path.isfile(doc["path"]):
        raise HTTPException(status_code=404, detail="File not found")
    return doc


def _serve(doc: dict, request: Request):
    """The file, with HTTP Range so video can seek (the site's Starlette FileResponse has no Range)."""
    from routes.vod_media_routes import _range_response
    response = _range_response(doc["path"], request, pm.TYPES.get(doc["ext"], "application/octet-stream"))
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@router.get("/files")
async def list_my_files(project_id: Optional[str] = None, user: Dict = Depends(current_user)):
    q = {"owner": str(user["id"])}
    if project_id:
        q["project_id"] = project_id
    docs = await db.media_files.find(q, {"_id": 0, "path": 0}).sort("created_at", -1).to_list(500)
    return {"files": docs}


@router.get("/files/{file_id}")
async def download_my_file(file_id: str, request: Request, user: Dict = Depends(current_user)):
    return _serve(await _mine(file_id, user), request)


@router.post("/files/{file_id}/link")
async def make_signed_link(file_id: str, ttl_s: int = Query(3600, ge=30, le=7 * 86400), user: Dict = Depends(current_user)):
    """A link to one private file that works without signing in, until it expires."""
    await _mine(file_id, user)
    url, exp = pm.signed_url(file_id, ttl_s)
    return {"url": url, "expires_at": exp}


@router.delete("/files/{file_id}")
async def delete_my_file(file_id: str, user: Dict = Depends(current_user)):
    doc = await _mine(file_id, user)
    try:
        os.remove(doc["path"])
    except FileNotFoundError:
        pass
    await db.media_files.delete_one({"id": file_id})
    return {"ok": True}


@media_router.get("/{file_id}")
async def signed_media(file_id: str, request: Request, exp: int = Query(...), sig: str = Query(..., max_length=128)):
    if not pm.check_signature(file_id, exp, sig):
        raise HTTPException(status_code=403, detail="Link expired or not valid")
    doc = await db.media_files.find_one({"id": file_id}, {"_id": 0})
    if not doc or not os.path.isfile(doc["path"]):
        raise HTTPException(status_code=404, detail="File not found")
    return _serve(doc, request)

@router.get("/limits")
async def get_upload_limits():
    """
    Get upload limits based on subscription tier
    """
    return {
        "free": {
            "max_file_size_mb": 100,
            "max_total_storage_gb": 5,
            "allowed_formats": "basic"
        },
        "basic": {
            "max_file_size_mb": 500,
            "max_total_storage_gb": 50,
            "allowed_formats": "standard"
        },
        "plus": {
            "max_file_size_mb": 2000,
            "max_total_storage_gb": 200,
            "allowed_formats": "advanced"
        },
        "premium": {
            "max_file_size_mb": 5000,
            "max_total_storage_gb": 1000,
            "allowed_formats": "all"
        }
    }
