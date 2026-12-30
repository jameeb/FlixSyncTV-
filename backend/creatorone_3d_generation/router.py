"""The site's 3D generation API, mounted under /api/creatorone/3d-generation.

Signed-in creators only. Every request is tied to a project the person owns; reference files
are uploaded into that project and are private to their owner; jobs and their files are
visible only to the person who started them. The finished asset can be handed straight to
3D Studio's existing Blender queue to become a film.
"""
from __future__ import annotations

import hashlib
import os
import time
import uuid
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from .catalog import catalog
from .contracts import GenerationRequest, MAX_REFERENCES
from .runtime import get_runtime

IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}
VIDEO_TYPES = {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".m4v": "video/mp4"}
MAX_IMAGE_BYTES = 25 << 20
MAX_VIDEO_BYTES = 400 << 20
MEDIA_TYPES = {"glb": "model/gltf-binary", "ply": "application/octet-stream", "json": "application/json",
               "png": "image/png", "npy": "application/octet-stream"}


class JobBody(BaseModel):
    project_id: str = Field(min_length=1, max_length=128)
    task: str = Field(min_length=1, max_length=64)
    prompt: str = Field(default="", max_length=2000)
    reference_ids: list[str] = Field(default_factory=list, max_length=MAX_REFERENCES)
    provider: Optional[str] = Field(default=None, max_length=64)
    options: dict[str, Any] = Field(default_factory=dict)


class OmniBody(BaseModel):
    frames: int = Field(96, ge=1, le=3600)
    move: str = Field("orbit", pattern="^(orbit|push_in|still)$")
    preset: str = "draft"
    width: int = 1280
    height: int = 720
    fps: int = 24
    textured: bool = True
    title: Optional[str] = Field(None, max_length=120)


class FilmBody(BaseModel):
    move: str = Field(default="orbit", pattern="^(orbit|push_in|still)$")
    frames: int = Field(default=96, ge=24, le=720)
    width: int = Field(default=960, ge=160, le=1920)
    samples: int = Field(default=12, ge=1, le=64)


def _sniff(head: bytes, ext: str) -> bool:
    if ext == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if ext in (".jpg", ".jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == ".webp":
        return head[:4] == b"RIFF" and head[8:12] == b"WEBP"
    if ext in (".mp4", ".mov", ".m4v"):
        return head[4:8] == b"ftyp" or head[4:8] in (b"moov", b"mdat", b"wide")
    if ext == ".webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    return False


def create_router(current_creator, db, data_dir: Optional[str] = None, film_queue=None) -> APIRouter:
    """current_creator: the site's own dependency (signed-in creator). db: the site's MongoDB.
    film_queue: callable returning 3D Studio's existing render queue (optional)."""
    r = APIRouter(prefix="/api/creatorone/3d-generation", tags=["CreatorOne 3D Generation"])
    root = os.path.abspath(data_dir or os.environ.get("CREATORONE_3D_DATA", "/tmp/creatorone_3d"))
    refs_root = os.path.join(root, "references")
    os.makedirs(refs_root, exist_ok=True)

    def uid(user) -> str:
        return str(user["id"] if isinstance(user, dict) else user.id)

    async def owned_project(user, project_id: str) -> None:
        u = uid(user)
        email = user.get("email") if isinstance(user, dict) else getattr(user, "email", None)
        hit = await db.projects.find_one({"id": project_id, "creator_id": u}, {"_id": 0, "id": 1})
        if not hit:
            owners = [u] + ([email] if email else [])
            hit = await db.studio_projects.find_one({"project_id": project_id, "owner_id": {"$in": owners}}, {"_id": 0, "project_id": 1})
        if not hit:
            raise HTTPException(status_code=404, detail="Project not found")

    @r.get("/capabilities")
    async def capabilities(user=Depends(current_creator)):
        rt = get_runtime()
        return {"schema": "creatorone.3d-generation", "schema_version": "1.0", "runtime": rt.health(), **catalog(rt)}

    @r.post("/references")
    async def upload_reference(project_id: str = Form(..., max_length=128), file: UploadFile = File(...),
                               user=Depends(current_creator)):
        await owned_project(user, project_id)
        ext = os.path.splitext(file.filename or "")[1].lower()
        kind = "image" if ext in IMAGE_TYPES else "video" if ext in VIDEO_TYPES else None
        if not kind:
            raise HTTPException(status_code=415, detail="use a PNG, JPEG or WebP picture, or an MP4, MOV or WebM video")
        limit = MAX_IMAGE_BYTES if kind == "image" else MAX_VIDEO_BYTES
        ref_id = uuid.uuid4().hex
        folder = os.path.join(refs_root, uid(user))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, ref_id + ext)
        h, size, head = hashlib.sha256(), 0, b""
        with open(path, "wb") as out:
            while True:
                chunk = await file.read(1 << 20)
                if not chunk:
                    break
                if not head:
                    head = chunk[:16]
                size += len(chunk)
                if size > limit:
                    out.close(); os.remove(path)
                    raise HTTPException(status_code=413, detail=f"file is larger than {limit >> 20} MB")
                h.update(chunk); out.write(chunk)
        if size == 0 or not _sniff(head, ext):
            os.remove(path)
            raise HTTPException(status_code=415, detail="the file's contents do not match its type")
        import cv2
        if kind == "image":
            ok = cv2.imread(path, cv2.IMREAD_UNCHANGED) is not None
        else:
            cap = cv2.VideoCapture(path); ok = cap.read()[0]; cap.release()
        if not ok:
            os.remove(path)
            raise HTTPException(status_code=415, detail="the file could not be opened")
        doc = {"id": ref_id, "owner": uid(user), "project_id": project_id, "kind": kind, "ext": ext,
               "path": path, "bytes": size, "sha256": h.hexdigest(), "created_at": time.time(), "visibility": "private"}
        await db.creatorone_3d_references.insert_one(dict(doc))
        return {k: doc[k] for k in ("id", "project_id", "kind", "bytes", "sha256", "visibility")}

    @r.post("/jobs")
    async def create_job(body: JobBody, user=Depends(current_creator)):
        req = GenerationRequest(**body.model_dump())
        try:
            req.validate()
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        await owned_project(user, req.project_id)
        paths = []
        for ref in req.reference_ids:
            d = await db.creatorone_3d_references.find_one({"id": ref, "owner": uid(user), "project_id": req.project_id}, {"_id": 0})
            if not d or not os.path.isfile(d["path"]):
                raise HTTPException(status_code=404, detail="Reference not found in this project")
            paths.append(d["path"])
        try:
            return get_runtime().submit(uid(user), req.task, paths, req.prompt, req.options, req.provider,
                                        req.project_id, req.job_id)
        except ValueError as e:
            raise HTTPException(status_code=422, detail=str(e))
        except RuntimeError as e:
            raise HTTPException(status_code=503, detail=str(e))

    @r.get("/jobs")
    async def list_jobs(project_id: Optional[str] = None, user=Depends(current_creator)):
        return {"jobs": get_runtime().list(uid(user), project_id)}

    @r.get("/jobs/{job_id}")
    async def job_status(job_id: str, user=Depends(current_creator)):
        j = get_runtime().view(uid(user), job_id)
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")
        return j

    @r.post("/jobs/{job_id}/cancel")
    async def cancel_job(job_id: str, user=Depends(current_creator)):
        j = get_runtime().cancel(uid(user), job_id)
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")
        return j

    @r.get("/jobs/{job_id}/files/{name}")
    async def job_file(job_id: str, name: str, user=Depends(current_creator)):
        p = get_runtime().artifact_path(uid(user), job_id, name)
        if not p or not os.path.isfile(p):
            raise HTTPException(status_code=404, detail="File not found")
        ext = os.path.splitext(name)[1].lstrip(".").lower()
        return FileResponse(p, media_type=MEDIA_TYPES.get(ext, "application/octet-stream"), filename=name,
                            headers={"Cache-Control": "private, no-store"})

    @r.post("/jobs/{job_id}/film")
    async def film_from_job(job_id: str, body: FilmBody, user=Depends(current_creator)):
        """Hand the finished asset or set to 3D Studio's existing Blender queue."""
        if film_queue is None:
            raise HTTPException(status_code=503, detail="3D Studio rendering is not connected")
        rt = get_runtime()
        j = rt.view(uid(user), job_id)
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")
        glb = next((a["name"] for a in j["artifacts"] if a["type"] == "glb"), None)
        path = rt.artifact_path(uid(user), job_id, glb) if glb else None
        if not path:
            raise HTTPException(status_code=409, detail="this job has no finished 3D model to film")
        q = film_queue()
        try:
            out = q.add(uid(user), {"model": path, "move": body.move, "frames": body.frames,
                                    "width": body.width, "samples": body.samples})
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        return {"film_job": out, "follow": f"/api/blender/render/{out['id']}"}

    @r.post("/jobs/{job_id}/omnirender")
    async def omnirender_from_job(job_id: str, body: OmniBody, user=Depends(current_creator)):
        """Send the finished model to OmniRender Lite as a render job. Render machines split the film between them."""
        from omnirender.engines import ENGINES
        from omnirender.manager import Manager
        from omnirender.policy import Denied
        from omnirender.store import LocalStore
        rt = get_runtime()
        j = rt.view(uid(user), job_id)
        if not j:
            raise HTTPException(status_code=404, detail="Job not found")
        names = [a["name"] for a in j["artifacts"] if a["type"] == "glb"]
        pick = "asset_textured.glb" if body.textured and "asset_textured.glb" in names else (names[0] if names else None)
        path = rt.artifact_path(uid(user), job_id, pick) if pick else None
        if not path:
            raise HTTPException(status_code=409, detail="this job has no finished 3D model to render")
        m = Manager(db, LocalStore(), ENGINES)
        role = user.get("role") if isinstance(user, dict) else getattr(user, "role", None)
        who = {"id": uid(user), "role": getattr(role, "value", role)}     # OmniRender's own rules decide from these
        try:
            with open(path, "rb") as f:
                asset = await m.add_asset(who, "lite", f.read(), "model")
            job = await m.submit(who, "lite", {
                "title": body.title or f"3D model {job_id[:8]}", "engine": "model_shot", "preset": body.preset,
                "width": body.width, "height": body.height, "fps": body.fps,
                "scenes": [{"id": "model", "frames": body.frames, "model": asset["id"], "move": body.move}]})
        except Denied as e:
            raise HTTPException(status_code=e.status, detail=e.message)
        return {"omnirender_job": job, "follow": f"/api/omnirender/lite/jobs/{job['id']}", "model_file": pick}

    return r
