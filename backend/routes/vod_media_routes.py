"""
VOD media API routes — upload a film/episode, convert it to adaptive HLS on
the CPU, and stream it.

Register in server.py:
    from routes.vod_media_routes import router as vod_media_router
    app.include_router(vod_media_router)

Playback needs a logged-in viewer. hls.js sends the token on every playlist
and segment request with:
    new Hls({ xhrSetup: (xhr) => xhr.setRequestHeader("Authorization", "Bearer " + token) })
(Safari's built-in HLS player can't add headers; use hls.js there too.)
"""

import logging
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
import os
import re


def _range_response(path, request: Request, media_type: str):
    """HTTP Range (206) support. Starlette < 0.39 FileResponse ignores Range, so seeking needs this."""
    size = os.path.getsize(path)
    m = re.fullmatch(r"bytes=(\d*)-(\d*)", (request.headers.get("range") or "").strip())
    if not m or (m.group(1) == "" and m.group(2) == ""):
        return FileResponse(path, media_type=media_type, headers={"Accept-Ranges": "bytes"})
    if m.group(1) == "":  # suffix range: last N bytes
        start, end = max(0, size - int(m.group(2))), size - 1
    else:
        start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else size - 1
    if start >= size or end < start:
        raise HTTPException(status_code=416, detail="range not satisfiable", headers={"Content-Range": f"bytes */{size}"})
    end = min(end, size - 1)

    def chunks(chunk=1 << 20):
        with open(path, "rb") as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                data = f.read(min(chunk, left))
                if not data:
                    break
                left -= len(data); yield data

    return StreamingResponse(chunks(), status_code=206, media_type=media_type, headers={
        "Content-Range": f"bytes {start}-{end}/{size}", "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1)})
from pydantic import BaseModel, Field

from auth import User, get_current_creator, get_current_user
from services.vod_media_service import VODMediaError, get_vod_media_service

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/vod-media", tags=["VOD Media"])

MEDIA_TYPES = {".m3u8": "application/vnd.apple.mpegurl", ".ts": "video/mp2t"}


class TranscodeRequest(BaseModel):
    source_path: str = Field(..., description="File inside the VOD uploads folder (relative or absolute)")
    content_id: Optional[str] = Field(None, description="Catalog content id this video belongs to")


def _job_view(job):
    return {"id": job.id, "status": job.status, "progress": job.progress, "error": job.error,
            "content_id": job.content_id, "source": job.source, "renditions": job.renditions,
            "master_url": f"/api/vod-media/hls/{job.id}/master.m3u8" if job.status == "completed" else None,
            "created_at": job.created_at, "started_at": job.started_at, "finished_at": job.finished_at}


@router.post("/jobs", status_code=202)
async def create_job(req: TranscodeRequest, creator: User = Depends(get_current_creator)):
    """Queue an already-uploaded file for HLS conversion."""
    try:
        job = get_vod_media_service().submit(req.source_path, req.content_id)
    except VODMediaError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return _job_view(job)


@router.post("/upload", status_code=202)
async def upload_and_convert(file: UploadFile = File(...), content_id: Optional[str] = None,
                             creator: User = Depends(get_current_creator)):
    """Upload a video file and queue it for HLS conversion in one step."""
    svc = get_vod_media_service()
    path = svc.save_upload(file.filename, file.file)
    try:
        job = svc.submit(str(path), content_id)
    except VODMediaError as e:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(e))
    return _job_view(job)


@router.get("/jobs/{job_id}")
async def get_job(job_id: str, creator: User = Depends(get_current_creator)):
    job = get_vod_media_service().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    return _job_view(job)


@router.get("/hls/{job_id}/{file_path:path}")
async def serve_hls(job_id: str, file_path: str, viewer: User = Depends(get_current_user)):
    """Master playlist, rendition playlists and segments."""
    svc = get_vod_media_service()
    job = svc.get(job_id)
    if job is None or job.status != "completed":
        raise HTTPException(status_code=404, detail="not found")
    if (job.content_id or "").startswith("fs:"):
        # published FlixSyncTV titles play only through /api/catalog/stream (age gate + profile checks)
        raise HTTPException(status_code=404, detail="not found")
    try:
        p = svc.safe_hls_path(job_id, file_path)
    except VODMediaError:
        raise HTTPException(status_code=404, detail="not found")
    return FileResponse(p, media_type=MEDIA_TYPES.get(p.suffix, "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=3600"})


@router.get("/source/{job_id}")
async def stream_source(job_id: str, request: Request, creator: User = Depends(get_current_creator)):
    """The original upload, with seeking (HTTP Range -> 206 Partial Content)."""
    svc = get_vod_media_service()
    job = svc.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job not found")
    try:
        p = svc.safe_upload_path(job.source_path)
    except VODMediaError:
        raise HTTPException(status_code=404, detail="source not found")
    return _range_response(p, request, "video/mp4")
