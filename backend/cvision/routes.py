"""CVision API (/api/cvision/*). Part of CreatorOne Studios; every route needs a creator account."""
from __future__ import annotations

import io
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from ecosystem.common import current_creator

from . import config, edits, library, prompting, registry, service, styles
from .adapters.base import TASKS, EngineError
from .jobs import JobError, manager, recover_after_restart

router = APIRouter(prefix="/api/cvision", tags=["CVision image studio"])
_recovered = False


def _err(e: Exception):
    raise HTTPException(status_code=getattr(e, "status", 400), detail=getattr(e, "message", str(e)))


async def _once():
    global _recovered
    if not _recovered:
        _recovered = True
        await recover_after_restart()


@router.get("/info")
async def info(user: Dict = Depends(current_creator)):
    await _once()
    return {"app": "CVision", "tasks": TASKS, "styles": styles.list_styles(), "aspects": list(styles.ASPECTS),
            "engines": registry.describe_all(), "default_engine": config.default_engine(),
            "limits": {"max_batch": config.MAX_BATCH, "min_side": config.MIN_SIDE, "max_side": config.MAX_SIDE},
            "edit_ops": sorted(edits.OPS), "reference_roles": list(prompting.REFERENCE_ROLES),
            "flags": ["--ar W:H", "--seed N", "--no words", "--style name", "--steps N", "--batch N", "--chaos N"]}


@router.get("/engines")
async def engines(health: bool = False, user: Dict = Depends(current_creator)):
    return registry.describe_all(check_health=health)


@router.get("/engines/{name}/models")
async def engine_models(name: str, user: Dict = Depends(current_creator)):
    try:
        return {"engine": name, "models": registry.get(name).models()}
    except EngineError as e:
        _err(e)


class EnhanceIn(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    style: Optional[str] = None


@router.post("/prompt/enhance")
async def enhance(req: EnhanceIn, user: Dict = Depends(current_creator)):
    return prompting.enhance(req.prompt, req.style)


class GenerateIn(BaseModel):
    prompt: str = Field("", max_length=4000)
    negative_prompt: str = Field("", max_length=2000)
    task: str = "text_to_image"
    engine: Optional[str] = None
    model: Optional[str] = None
    style: Optional[str] = None
    aspect: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    base_size: Optional[int] = Field(None, ge=256, le=1024)
    steps: Optional[int] = Field(None, ge=1, le=150)
    guidance: Optional[float] = Field(None, ge=0, le=30)
    seed: Optional[int] = Field(None, ge=0, le=2**32 - 1)
    batch: int = Field(1, ge=1, le=8)
    strength: Optional[float] = Field(None, ge=0.0, le=1.0)
    sampler: Optional[str] = None
    source_image_id: Optional[str] = None
    mask_png: Optional[str] = None
    mask_image_id: Optional[str] = None
    references: List[Dict] = []
    character_id: Optional[str] = None
    enhance: bool = False
    outpaint: Dict = {}
    variation: Optional[str] = None
    collection: Optional[str] = None
    tiny_vae: bool = False


@router.post("/generate")
async def generate(req: GenerateIn, user: Dict = Depends(current_creator)):
    await _once()
    if req.task not in TASKS:
        raise HTTPException(422, f"task must be one of {', '.join(TASKS)}")
    try:
        return await service.submit_generation(user, req.model_dump())
    except JobError as e:
        _err(e)


class VariationIn(BaseModel):
    image_id: str
    strength: str = "subtle"
    count: int = Field(4, ge=1, le=8)
    engine: Optional[str] = None
    model: Optional[str] = None
    prompt: Optional[str] = None


@router.post("/variations")
async def variations(req: VariationIn, user: Dict = Depends(current_creator)):
    try:
        src = await library.get(user["id"], req.image_id)
        r = src.get("recipe") or {}
        body = {"task": "variation", "source_image_id": req.image_id, "variation": req.strength,
                "batch": req.count, "prompt": req.prompt or r.get("user_prompt") or r.get("prompt") or "same image",
                "style": r.get("style"), "engine": req.engine or r.get("engine"), "model": req.model or r.get("model")}
        return await service.submit_generation(user, body, kind="variations")
    except (JobError, library.LibraryError) as e:
        _err(e)


@router.get("/jobs")
async def jobs(limit: int = 30, user: Dict = Depends(current_creator)):
    return await manager.list(user["id"], limit)


@router.get("/jobs/{jid}")
async def job(jid: str, wait: float = Query(0, ge=0, le=120), user: Dict = Depends(current_creator)):
    try:
        if wait:
            try:
                return await manager.wait(user["id"], jid, timeout=wait)
            except JobError as e:
                if e.status != 504:
                    raise
        return await manager.get(user["id"], jid)
    except JobError as e:
        _err(e)


@router.post("/jobs/{jid}/cancel")
async def cancel(jid: str, user: Dict = Depends(current_creator)):
    try:
        return await manager.cancel(user["id"], jid)
    except JobError as e:
        _err(e)


# ------------------------------------------------------------------------------------ library
@router.get("/library")
async def library_list(collection: Optional[str] = None, favorite: Optional[bool] = None, q: Optional[str] = None,
                       limit: int = 60, skip: int = 0, user: Dict = Depends(current_creator)):
    return await library.list_images(user["id"], collection=collection, favorite=favorite, q=q, limit=limit,
                                     skip=skip)


@router.post("/upload")
async def upload(file: UploadFile = File(...), user: Dict = Depends(current_creator)):
    try:
        return await library.import_upload(user["id"], await file.read(), file.filename or "upload")
    except library.LibraryError as e:
        _err(e)


@router.get("/images/{iid}")
async def image(iid: str, user: Dict = Depends(current_creator)):
    try:
        return await library.get(user["id"], iid)
    except library.LibraryError as e:
        _err(e)


@router.get("/images/{iid}/history")
async def image_history(iid: str, user: Dict = Depends(current_creator)):
    try:
        return await library.history(user["id"], iid)
    except library.LibraryError as e:
        _err(e)


class ImagePatch(BaseModel):
    favorite: Optional[bool] = None
    collection: Optional[str] = None
    tags: Optional[List[str]] = None
    title: Optional[str] = None


@router.patch("/images/{iid}")
async def image_update(iid: str, req: ImagePatch, user: Dict = Depends(current_creator)):
    try:
        return await library.update(user["id"], iid, req.model_dump(exclude_none=True))
    except library.LibraryError as e:
        _err(e)


@router.delete("/images/{iid}")
async def image_delete(iid: str, user: Dict = Depends(current_creator)):
    try:
        return await library.delete(user["id"], iid)
    except library.LibraryError as e:
        _err(e)


@router.get("/files/{iid}")
async def file(iid: str, t: str, thumb: bool = False):
    from db import db
    doc = await db.cvision_images.find_one({"id": iid}, {"_id": 0, "owner_id": 1, "file": 1, "id": 1})
    if not doc or not library.check_token(iid, doc["owner_id"], t):
        raise HTTPException(404, "Not found")
    path = library.file_path(doc, thumb)
    return FileResponse(path, media_type="image/jpeg" if thumb else "image/png",
                        headers={"Cache-Control": "private, max-age=3600"})


# ------------------------------------------------------------------------------------ editing
class EditIn(BaseModel):
    image_id: str
    ops: List[Dict]


@router.post("/edit")
async def edit(req: EditIn, user: Dict = Depends(current_creator)):
    try:
        src = await library.get(user["id"], req.image_id)
        img = await library.open_image(user["id"], req.image_id)
        out, log = edits.apply_ops(img, req.ops)
        recipe = {"task": "edit", "ops": log, "from": req.image_id,
                  "prompt": (src.get("recipe") or {}).get("prompt"), "mature": src.get("mature", False)}
        return await library.save_image(user["id"], out, recipe, parent_id=req.image_id, source="edited")
    except (library.LibraryError, edits.EditError) as e:
        _err(e)


class UpscaleIn(BaseModel):
    image_id: str
    factor: int = 2
    refine: bool = False
    engine: Optional[str] = None
    model: Optional[str] = None
    refine_strength: float = Field(0.25, ge=0.05, le=0.6)


@router.post("/upscale")
async def upscale(req: UpscaleIn, user: Dict = Depends(current_creator)):
    """Lanczos upscale on CPU; with refine=true an engine then redraws fine detail at the new size
    (a light image-to-image pass)."""
    try:
        src = await library.get(user["id"], req.image_id)
        big, log = edits.apply_ops(await library.open_image(user["id"], req.image_id),
                                   [{"op": "upscale", "factor": req.factor}])
        saved = await library.save_image(user["id"], big, {"task": "upscale", "ops": log, "from": req.image_id,
                                                           "mature": src.get("mature", False)},
                                         parent_id=req.image_id, source="edited")
        if not req.refine:
            return {"image": saved, "job": None}
        r = src.get("recipe") or {}
        body = {"task": "image_to_image", "source_image_id": saved["id"], "strength": req.refine_strength,
                "prompt": r.get("prompt") or "high detail, sharp focus", "engine": req.engine or r.get("engine"),
                "model": req.model or r.get("model"), "width": big.width, "height": big.height}
        return {"image": saved, "job": await service.submit_generation(user, body, kind="upscale_refine")}
    except (library.LibraryError, edits.EditError, JobError) as e:
        _err(e)


class LayerIn(BaseModel):
    image_id: str
    x: int = 0
    y: int = 0
    scale: float = 1.0
    rotation: float = 0
    opacity: float = 1.0
    blend: str = "normal"
    flip: bool = False
    remove_background: bool = False


class ComposeIn(BaseModel):
    width: int = Field(1024, ge=64, le=4096)
    height: int = Field(1024, ge=64, le=4096)
    background: str = "#000000"
    layers: List[LayerIn] = Field(..., min_length=1, max_length=24)
    harmonize: bool = False
    prompt: str = ""
    engine: Optional[str] = None
    model: Optional[str] = None
    strength: float = Field(0.35, ge=0.05, le=0.8)
    style: Optional[str] = None


@router.post("/compose")
async def compose(req: ComposeIn, user: Dict = Depends(current_creator)):
    """Layer composition. harmonize=true blends the layers into one scene with a light engine pass."""
    try:
        layers, mature = [], False
        for L in req.layers:
            doc = await library.get(user["id"], L.image_id)
            mature = mature or doc.get("mature", False)
            img = await library.open_image(user["id"], L.image_id)
            if L.remove_background:
                img, _ = edits.remove_background(img)
            layers.append((img, L.model_dump()))
        out = edits.compose({"width": req.width, "height": req.height, "background": req.background}, layers)
        saved = await library.save_image(user["id"], out, {
            "task": "compose", "layers": [L.model_dump() for L in req.layers], "mature": mature,
            "canvas": {"width": req.width, "height": req.height, "background": req.background}},
            parent_id=req.layers[0].image_id, source="edited")
        if not req.harmonize:
            return {"image": saved, "job": None}
        body = {"task": "image_to_image", "source_image_id": saved["id"], "strength": req.strength,
                "prompt": req.prompt or "one coherent scene, consistent lighting", "engine": req.engine,
                "model": req.model, "style": req.style, "width": req.width, "height": req.height}
        return {"image": saved, "job": await service.submit_generation(user, body, kind="harmonize")}
    except (library.LibraryError, edits.EditError, JobError) as e:
        _err(e)


@router.get("/compare")
async def compare(before: str, after: str, user: Dict = Depends(current_creator)):
    try:
        a = await library.open_image(user["id"], before)
        b = await library.open_image(user["id"], after)
    except library.LibraryError as e:
        _err(e)
    buf = io.BytesIO()
    edits.compare(a, b).save(buf, "PNG")
    return Response(buf.getvalue(), media_type="image/png")


# ------------------------------------------------------------------------------------ characters
class CharacterIn(BaseModel):
    id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=120)
    description: str = Field("", max_length=2000)
    seed: Optional[int] = Field(None, ge=0, le=2**32 - 1)
    reference_image_ids: List[str] = []
    style: Optional[str] = None


@router.get("/characters")
async def characters(user: Dict = Depends(current_creator)):
    return await library.list_characters(user["id"])


@router.post("/characters")
async def save_character(req: CharacterIn, user: Dict = Depends(current_creator)):
    try:
        return await library.save_character(user["id"], req.model_dump())
    except library.LibraryError as e:
        _err(e)
