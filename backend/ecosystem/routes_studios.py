"""CreatorOne Studios API (/api/studios/*). Mounted only when FLIXSYNC_PRODUCT is studios or all."""
from __future__ import annotations

import os
import re
import shutil
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import director, media, product, production, publishing, signing, story, universe
from .common import current_creator
from plan_gates import check_feature

router = APIRouter(prefix="/api/studios", tags=["CreatorOne Studios"])


def _err(e: Exception):
    status = getattr(e, "status", 400)
    raise HTTPException(status_code=status, detail=getattr(e, "message", str(e)))


@router.get("/info")
async def info():
    return {**product.describe(), "studio": "CreatorOne Studios", "stages": production.STAGES,
            "stage_tools": production.STAGE_TOOL, "formats": production.FORMATS,
            "destinations": {k: v["label"] for k, v in publishing.DESTINATIONS.items()},
            "categories": publishing.CATEGORIES}


# ----------------------------------------------------------------------------- universes / continuity
class UniverseIn(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    lore: List[str] = []


@router.post("/universes")
async def create_universe(req: UniverseIn, user: Dict = Depends(current_creator)):
    return await universe.create_universe(user["id"], req.name, req.description, req.lore)


@router.get("/universes")
async def list_universes(user: Dict = Depends(current_creator)):
    return await universe.list_universes(user["id"])


@router.get("/universes/{uid}")
async def get_universe(uid: str, user: Dict = Depends(current_creator)):
    try:
        return await universe.get_universe(uid, user["id"])
    except universe.ContinuityError as e:
        _err(e)


class LoreIn(BaseModel):
    text: str = Field(..., min_length=1, max_length=5000)
    production_id: Optional[str] = None


@router.post("/universes/{uid}/lore")
async def add_lore(uid: str, req: LoreIn, user: Dict = Depends(current_creator)):
    try:
        return await universe.add_lore(uid, user["id"], req.text, req.production_id)
    except universe.ContinuityError as e:
        _err(e)


@router.post("/universes/{uid}/characters")
async def add_character(uid: str, body: Dict, user: Dict = Depends(current_creator)):
    try:
        return await universe.save_character(uid, user["id"], body)
    except universe.ContinuityError as e:
        _err(e)


@router.put("/universes/{uid}/characters/{cid}")
async def edit_character(uid: str, cid: str, body: Dict, user: Dict = Depends(current_creator)):
    try:
        return await universe.save_character(uid, user["id"], body, cid)
    except universe.ContinuityError as e:
        _err(e)


@router.get("/universes/{uid}/characters/{cid}/versions")
async def character_versions(uid: str, cid: str, user: Dict = Depends(current_creator)):
    try:
        return await universe.character_versions(uid, user["id"], cid)
    except universe.ContinuityError as e:
        _err(e)


@router.post("/universes/{uid}/locations")
async def add_location(uid: str, body: Dict, user: Dict = Depends(current_creator)):
    try:
        return await universe.save_location(uid, user["id"], body)
    except universe.ContinuityError as e:
        _err(e)


@router.put("/universes/{uid}/locations/{lid}")
async def edit_location(uid: str, lid: str, body: Dict, user: Dict = Depends(current_creator)):
    try:
        return await universe.save_location(uid, user["id"], body, lid)
    except universe.ContinuityError as e:
        _err(e)


class HistoryIn(BaseModel):
    entity: str = Field(..., pattern="^(character|location)$")
    entity_id: str
    event: str = Field(..., min_length=1, max_length=2000)
    production_id: Optional[str] = None
    episode: Optional[str] = None
    status: Optional[str] = None


@router.post("/universes/{uid}/history")
async def add_history(uid: str, req: HistoryIn, user: Dict = Depends(current_creator)):
    try:
        return await universe.record_history(uid, user["id"], req.entity, req.entity_id, req.event,
                                             req.production_id, req.episode, req.status)
    except universe.ContinuityError as e:
        _err(e)


class PackIn(BaseModel):
    character_ids: List[str] = []
    location_id: Optional[str] = None


@router.post("/universes/{uid}/continuity-pack")
async def continuity_pack(uid: str, req: PackIn, user: Dict = Depends(current_creator)):
    try:
        return await universe.continuity_pack(user["id"], uid, req.character_ids, req.location_id)
    except universe.ContinuityError as e:
        _err(e)


@router.post("/universes/{uid}/check-scene")
async def check_scene(uid: str, scene: Dict, user: Dict = Depends(current_creator)):
    try:
        return await universe.check_scene(user["id"], uid, scene)
    except universe.ContinuityError as e:
        _err(e)


# ----------------------------------------------------------------------------- stateless intelligence
class ScriptIn(BaseModel):
    script: str = Field(..., min_length=1, max_length=2_000_000)
    title: str = "Untitled"
    profile: Optional[str] = None
    kinds: Dict[str, str] = {}


@router.post("/story/analyze")
async def story_analyze(req: ScriptIn, user: Dict = Depends(current_creator)):
    try:
        return story.analyze(req.script, req.title)
    except ValueError as e:
        raise HTTPException(422, str(e))


@router.post("/director/plan")
async def director_plan(req: ScriptIn, user: Dict = Depends(current_creator)):
    try:
        return director.direct_script(req.script, req.title, profile=req.profile, kinds=req.kinds)
    except ValueError as e:
        raise HTTPException(422, str(e))


# ----------------------------------------------------------------------------- productions + workflow
class ProductionIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    format: str
    idea: str = ""
    logline: str = ""
    universe_id: Optional[str] = None
    planned_rating: Optional[str] = None
    runtime_format: Optional[str] = None
    legacy: Dict = {}


@router.post("/productions")
async def create_production(req: ProductionIn, user: Dict = Depends(current_creator)):
    try:
        return await production.create(user["id"], req.title, req.format, req.idea, req.logline, req.universe_id,
                                       req.planned_rating, req.runtime_format, req.legacy)
    except production.ProductionError as e:
        _err(e)


@router.get("/productions")
async def list_productions(user: Dict = Depends(current_creator)):
    return await production.list_for(user["id"])


@router.get("/productions/{pid}")
async def get_production(pid: str, user: Dict = Depends(current_creator)):
    try:
        return await production.get(user["id"], pid)
    except production.ProductionError as e:
        _err(e)


class UnitIn(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    script_text: str = ""
    season: Optional[int] = None
    number: Optional[int] = None


@router.post("/productions/{pid}/units")
async def add_unit(pid: str, req: UnitIn, user: Dict = Depends(current_creator)):
    try:
        return await production.add_unit(user["id"], pid, req.title, req.script_text, req.season, req.number)
    except production.ProductionError as e:
        _err(e)


def _wrap(coro_fn):
    async def run(*a, **k):
        try:
            return await coro_fn(*a, **k)
        except (production.ProductionError, universe.ContinuityError, media.MediaError) as e:
            _err(e)
    return run


@router.post("/productions/{pid}/units/{unit_id}/story")
async def run_story(pid: str, unit_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(production.run_story)(user["id"], pid, unit_id)


@router.get("/productions/{pid}/units/{unit_id}/analysis")
async def get_analysis(pid: str, unit_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(production.get_analysis)(user["id"], pid, unit_id)


@router.post("/productions/{pid}/season-plan")
async def season_plan(pid: str, user: Dict = Depends(current_creator)):
    check_feature(user, "season_maker")
    return await _wrap(production.plan_season)(user["id"], pid)


class DirectIn(BaseModel):
    profile: Optional[str] = None


@router.post("/productions/{pid}/units/{unit_id}/direct")
async def run_director(pid: str, unit_id: str, req: DirectIn, user: Dict = Depends(current_creator)):
    return await _wrap(production.run_director)(user["id"], pid, unit_id, req.profile)


@router.get("/productions/{pid}/units/{unit_id}/director-plan")
async def get_plan(pid: str, unit_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(production.get_director_plan)(user["id"], pid, unit_id)


class PanelLayoutIn(BaseModel):
    style: str = "webtoon"


@router.post("/productions/{pid}/units/{unit_id}/panel-layout")
async def panel_layout(pid: str, unit_id: str, req: PanelLayoutIn, user: Dict = Depends(current_creator)):
    check_feature(user, "panelverse")
    return await _wrap(production.panel_layout)(user["id"], pid, unit_id, req.style)


class PanelsIn(BaseModel):
    asset_ids: List[str]


@router.post("/productions/{pid}/units/{unit_id}/panels")
async def attach_panels(pid: str, unit_id: str, req: PanelsIn, user: Dict = Depends(current_creator)):
    check_feature(user, "panelverse")
    return await _wrap(production.attach_panels)(user["id"], pid, unit_id, req.asset_ids)


@router.get("/productions/{pid}/visual-readiness")
async def visual_readiness(pid: str, user: Dict = Depends(current_creator)):
    return await _wrap(production.visual_readiness)(user["id"], pid)


@router.post("/productions/{pid}/units/{unit_id}/generation")
async def queue_generation(pid: str, unit_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(production.queue_generation)(user["id"], pid, unit_id)


class ClipIn(BaseModel):
    shot_id: str
    asset_id: str


@router.post("/productions/{pid}/units/{unit_id}/clips")
async def attach_clip(pid: str, unit_id: str, req: ClipIn, user: Dict = Depends(current_creator)):
    return await _wrap(production.attach_clip)(user["id"], pid, unit_id, req.shot_id, req.asset_id)


class CutIn(BaseModel):
    music_asset_id: Optional[str] = None
    burn_subtitles: bool = False
    trailer_seconds: float = Field(30.0, ge=5, le=180)


@router.post("/productions/{pid}/units/{unit_id}/final-cut")
async def final_cut(pid: str, unit_id: str, req: CutIn, user: Dict = Depends(current_creator)):
    return await _wrap(production.final_cut)(user["id"], pid, unit_id, req.music_asset_id, req.burn_subtitles,
                                             req.trailer_seconds)


class MotionIn(BaseModel):
    narration_asset_id: Optional[str] = None
    music_asset_id: Optional[str] = None
    seconds_per_panel: float = Field(4.0, ge=1, le=30)
    vertical: bool = False


@router.post("/productions/{pid}/units/{unit_id}/motion-story")
async def motion_story(pid: str, unit_id: str, req: MotionIn, user: Dict = Depends(current_creator)):
    return await _wrap(production.build_motion_story)(user["id"], pid, unit_id, req.narration_asset_id,
                                                      req.music_asset_id, req.seconds_per_panel, req.vertical)


class StageIn(BaseModel):
    status: str


@router.post("/productions/{pid}/stages/{stage}")
async def mark_stage(pid: str, stage: str, req: StageIn, user: Dict = Depends(current_creator)):
    return await _wrap(production.mark_stage)(user["id"], pid, stage, req.status)


# ----------------------------------------------------------------------------- shared asset library
@router.post("/productions/{pid}/assets")
async def upload_asset(pid: str, kind: str = Form(...), tool: str = Form("upload"), name: str = Form(""),
                       character_ids: str = Form(""), location_ids: str = Form(""), scene_id: str = Form(""),
                       file: UploadFile = File(...), user: Dict = Depends(current_creator)):
    await _wrap(production.get)(user["id"], pid)
    root = media.media_root()
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", os.path.basename(file.filename or "upload"))[:100] or "upload"
    rel = f"assets/{pid}/{uuid.uuid4().hex[:10]}_{stem}"
    dest = root / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f, length=1024 * 1024)
    split = lambda s: [x for x in s.split(",") if x.strip()]
    try:
        return await universe.register_asset(user["id"], pid, kind, tool, f"studio-media://{rel}", name or stem,
                                             split(character_ids), split(location_ids), scene_id or None)
    except universe.ContinuityError as e:
        dest.unlink(missing_ok=True)
        _err(e)


@router.get("/productions/{pid}/assets")
async def list_assets(pid: str, kind: Optional[str] = None, user: Dict = Depends(current_creator)):
    return await universe.list_assets(user["id"], production_id=pid, kind=kind)


@router.get("/assets/{asset_id}/file")
async def asset_file(asset_id: str, user: Dict = Depends(current_creator)):
    from .common import db, clean
    a = clean(await db.c1s_assets.find_one({"id": asset_id, "owner_id": user["id"]}))
    if not a:
        raise HTTPException(404, "not found")
    try:
        return FileResponse(production.local_path(a))
    except production.ProductionError as e:
        _err(e)


@router.get("/media/fetch")
async def signed_media(path: str, exp: str, sig: str):
    """Signed one-time-window download used only by FlixSyncTV to take its copy of published media."""
    try:
        signing.verify_path(path, exp, sig)
    except signing.SignatureError as e:
        raise HTTPException(403, str(e))
    root = media.media_root()
    p = (root / path).resolve()
    if root not in p.parents or not p.is_file():
        raise HTTPException(404, "not found")
    return FileResponse(p)


# ----------------------------------------------------------------------------- AI worker hand-off
@router.get("/worker/next-job")
async def worker_next_job(engine: str = Query(..., pattern="^(creatorone|omnianime)$"),
                          x_worker_token: Optional[str] = Header(None, alias="X-Worker-Token")):
    want = os.environ.get("STUDIO_WORKER_TOKEN")
    if not want or x_worker_token != want:
        raise HTTPException(403, "worker token required")
    return {"job": await production.next_job(engine)}


# ----------------------------------------------------------------------------- publishing
class PublishIn(BaseModel):
    destination: str
    unit_ids: List[str] = []
    title: str
    synopsis: str
    genre: str
    rating: str
    section: Optional[str] = None
    theater_slug: Optional[str] = None
    category: Optional[str] = None
    content_descriptors: List[str] = []
    language: Optional[str] = "en"
    credits: Optional[str] = None
    tags: List[str] = []
    poster_asset_id: str
    thumbnail_asset_id: Optional[str] = None
    trailer_asset_id: Optional[str] = None
    release_at: Optional[str] = None
    creator_name: Optional[str] = None


@router.post("/productions/{pid}/publish/prepare")
async def publish_prepare(pid: str, req: PublishIn, user: Dict = Depends(current_creator)):
    meta = req.model_dump()
    dest, units = meta.pop("destination"), meta.pop("unit_ids")
    check_feature(user, "flixsynctv_publishing")  # Basic exports to Filmhub only
    if dest in ("cineverse", "panelverse"):
        check_feature(user, dest)
    return await _wrap(publishing.prepare)(user, pid, dest, meta, units or None)


@router.post("/publish/{package_id}/submit")
async def publish_submit(package_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(publishing.submit)(user, package_id)


@router.get("/publish/{package_id}/status")
async def publish_status(package_id: str, user: Dict = Depends(current_creator)):
    return await _wrap(publishing.sync_status)(user, package_id)


@router.get("/publish")
async def publish_list(production_id: Optional[str] = None, user: Dict = Depends(current_creator)):
    return await publishing.list_packages(user, production_id)
