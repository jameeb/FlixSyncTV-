"""FlixSyncTV distribution + viewer safety API. Mounted only when FLIXSYNC_PRODUCT is viewer or all.

  /api/distribution/*   signed ingest + status for CreatorOne Studios; admin review queue
  /api/catalog/*        destinations, browsing, title pages, playback tokens and streams (all age-gated)
  /api/viewer-safety/*  age declaration, admin verification, parental PIN, profile controls
  /api/after-dark/*     the After Dark window, gate state and session unlock
"""
from __future__ import annotations

import json
from typing import Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from . import distribution, maturity, product, signing, viewer_safety
from .common import current_admin, current_profile, current_user

router = APIRouter(tags=["FlixSyncTV distribution"])
AD_HEADER = "X-After-Dark-Session"


def _derr(e):
    raise HTTPException(status_code=getattr(e, "status", 400), detail=getattr(e, "message", str(e)))


# ----------------------------------------------------------------------------- signed hand-off
@router.post("/api/distribution/ingest", status_code=202)
async def ingest(request: Request, x_c1_timestamp: Optional[str] = Header(None),
                 x_c1_signature: Optional[str] = Header(None)):
    body = await request.body()
    try:
        signing.verify_body(body, x_c1_timestamp, x_c1_signature)
    except signing.SignatureError as e:
        raise HTTPException(401, str(e))
    try:
        return await distribution.ingest(json.loads(body))
    except distribution.DistributionError as e:
        _derr(e)
    except json.JSONDecodeError:
        raise HTTPException(400, "bad json")


@router.get("/api/distribution/submissions/{package_id}")
async def submission_status(package_id: str, x_c1_timestamp: Optional[str] = Header(None),
                            x_c1_signature: Optional[str] = Header(None)):
    try:
        signing.verify_body(f"/api/distribution/submissions/{package_id}".encode(), x_c1_timestamp, x_c1_signature)
    except signing.SignatureError as e:
        raise HTTPException(401, str(e))
    try:
        return await distribution.submission(package_id)
    except distribution.DistributionError as e:
        _derr(e)


# ----------------------------------------------------------------------------- admin review
@router.get("/api/distribution/review")
async def review_queue(status: str = "pending_review", admin: Dict = Depends(current_admin)):
    return await distribution.review_queue(status)


@router.get("/api/distribution/review/{package_id}")
async def review_detail(package_id: str, admin: Dict = Depends(current_admin)):
    try:
        return await distribution.review_detail(package_id)
    except distribution.DistributionError as e:
        _derr(e)


class ApproveIn(BaseModel):
    rating_override: Optional[str] = None
    note: str = ""


@router.post("/api/distribution/review/{package_id}/approve")
async def approve(package_id: str, req: ApproveIn, admin: Dict = Depends(current_admin)):
    try:
        return await distribution.approve(package_id, admin, req.rating_override, req.note)
    except (distribution.DistributionError, ValueError) as e:
        _derr(e)


class RejectIn(BaseModel):
    reason: str = Field(..., min_length=1, max_length=1000)


@router.post("/api/distribution/review/{package_id}/reject")
async def reject(package_id: str, req: RejectIn, admin: Dict = Depends(current_admin)):
    try:
        return await distribution.reject(package_id, admin, req.reason)
    except distribution.DistributionError as e:
        _derr(e)


@router.post("/api/distribution/refresh")
async def refresh(admin: Dict = Depends(current_admin)):
    return await distribution.refresh_states()


# ----------------------------------------------------------------------------- catalog
@router.get("/api/catalog/info")
async def catalog_info():
    return {**product.describe(), "destinations": distribution.DESTINATION_LABELS,
            "after_dark_sections": maturity.AFTER_DARK_SECTIONS, "ratings": maturity.RATING_LABELS}


@router.get("/api/catalog/destinations")
async def destinations(ctx: Dict = Depends(current_profile)):
    return await distribution.destinations(ctx["user"], ctx["profile"])


@router.get("/api/catalog/browse")
async def browse(destination: Optional[str] = None, section: Optional[str] = None, theater: Optional[str] = None,
                 ctx: Dict = Depends(current_profile), x_ad: Optional[str] = Header(None, alias=AD_HEADER)):
    await distribution.refresh_states()
    return await distribution.browse(ctx["user"], ctx["profile"], x_ad, destination, section, theater)


@router.get("/api/catalog/titles/{title_id}")
async def title(title_id: str, ctx: Dict = Depends(current_profile),
                x_ad: Optional[str] = Header(None, alias=AD_HEADER)):
    try:
        return await distribution.get_title(ctx["user"], ctx["profile"], x_ad, title_id)
    except distribution.DistributionError as e:
        _derr(e)


@router.get("/api/catalog/titles/{title_id}/poster")
async def poster(title_id: str, ctx: Dict = Depends(current_profile),
                 x_ad: Optional[str] = Header(None, alias=AD_HEADER)):
    from .common import clean, db
    try:
        await distribution.get_title(ctx["user"], ctx["profile"], x_ad, title_id)
        t = clean(await db.fs_titles.find_one({"id": title_id}))
        if not t.get("poster"):
            raise HTTPException(404)
        return FileResponse(distribution.safe_media(t["poster"]))
    except distribution.DistributionError as e:
        _derr(e)


class PlayIn(BaseModel):
    unit: int = 0
    trailer: bool = False


@router.post("/api/catalog/titles/{title_id}/play")
async def play(title_id: str, req: PlayIn, ctx: Dict = Depends(current_profile),
               x_ad: Optional[str] = Header(None, alias=AD_HEADER)):
    try:
        return await distribution.play(ctx["user"], ctx["profile"], x_ad, title_id, req.unit, req.trailer)
    except distribution.DistributionError as e:
        _derr(e)


@router.get("/api/catalog/stream/{token}/{file_path:path}")
async def stream(token: str, file_path: str):
    """HLS playlists, segments, subtitles and panels behind a playback token from /play."""
    try:
        r = await distribution.resolve_stream(token)
    except distribution.DistributionError as e:
        _derr(e)
    tok, t = r["token"], r["title"]
    if file_path == "subtitles.srt" and not tok["trailer"]:
        sub = t["units"][tok["unit"]].get("subtitles")
        if not sub:
            raise HTTPException(404)
        return FileResponse(distribution.safe_media(sub), media_type="text/plain")
    if file_path.startswith("panel/") and not tok["trailer"]:
        try:
            k = int(file_path.split("/", 1)[1])
            return FileResponse(distribution.safe_media(t["units"][tok["unit"]]["panels"][k]))
        except (ValueError, IndexError, distribution.DistributionError):
            raise HTTPException(404)
    from services.vod_media_service import VODMediaError, get_vod_media_service
    from routes.vod_media_routes import MEDIA_TYPES
    if not tok.get("job_id"):
        raise HTTPException(404)
    try:
        p = get_vod_media_service().safe_hls_path(tok["job_id"], file_path)
    except VODMediaError:
        raise HTTPException(404)
    return FileResponse(p, media_type=MEDIA_TYPES.get(p.suffix, "application/octet-stream"),
                        headers={"Cache-Control": "private, max-age=600"})


@router.get("/api/catalog/public/{title_id}/{rest:path}")
async def public_media(title_id: str, rest: str):
    """All-ages titles only (rated 12 and under): the copies listed in the public CineVerse / PanelVerse stores."""
    from .common import clean, db
    t = clean(await db.fs_titles.find_one({"id": title_id}))
    if not t or t["adult"] or t["rating_age"] > distribution.PUBLIC_MAX_AGE or distribution._title_state(t) != "live":
        raise HTTPException(404)
    try:
        if rest == "poster" and t.get("poster"):
            return FileResponse(distribution.safe_media(t["poster"]))
        if rest.startswith("panel/"):
            _, i, k = rest.split("/")
            return FileResponse(distribution.safe_media(t["units"][int(i)]["panels"][int(k)]))
        i, file_path = rest.split("/", 1)
        from services.vod_media_service import get_vod_media_service
        from routes.vod_media_routes import MEDIA_TYPES
        p = get_vod_media_service().safe_hls_path(t["units"][int(i)]["job_id"], file_path)
        return FileResponse(p, media_type=MEDIA_TYPES.get(p.suffix, "application/octet-stream"))
    except Exception:
        raise HTTPException(404)


# ----------------------------------------------------------------------------- viewer safety
def _serr(e: viewer_safety.SafetyError):
    raise HTTPException(status_code=e.status, detail={"code": e.code, "message": e.message})


class DobIn(BaseModel):
    date_of_birth: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")


@router.get("/api/viewer-safety/age")
async def age(user: Dict = Depends(current_user)):
    st = await viewer_safety.age_status(user["id"])
    st.pop("dob_declared", None)
    st["cleared_for_adult"] = viewer_safety.account_cleared(st)
    st["required_level"] = viewer_safety.required_level()
    return st


@router.post("/api/viewer-safety/age/declare")
async def declare(req: DobIn, user: Dict = Depends(current_user)):
    try:
        st = await viewer_safety.declare_dob(user["id"], req.date_of_birth)
    except viewer_safety.SafetyError as e:
        _serr(e)
    st.pop("dob_declared", None)
    st["cleared_for_adult"] = viewer_safety.account_cleared(st)
    return st


class VerifyIn(BaseModel):
    approve: bool
    method: str = Field(..., min_length=2, max_length=100)
    note: str = ""


@router.post("/api/viewer-safety/admin/age/{user_id}")
async def admin_verify(user_id: str, req: VerifyIn, admin: Dict = Depends(current_admin)):
    try:
        st = await viewer_safety.admin_set_verification(user_id, req.approve, admin["id"], req.method, req.note)
    except viewer_safety.SafetyError as e:
        _serr(e)
    st.pop("dob_declared", None)
    return st


class PinIn(BaseModel):
    new_pin: str
    current_pin: Optional[str] = None


@router.post("/api/viewer-safety/parental-pin")
async def set_pin(req: PinIn, user: Dict = Depends(current_user)):
    try:
        return await viewer_safety.set_parental_pin(user["id"], req.new_pin, req.current_pin)
    except viewer_safety.SafetyError as e:
        _serr(e)


@router.get("/api/viewer-safety/profile-controls")
async def get_controls(ctx: Dict = Depends(current_profile)):
    return await viewer_safety.profile_controls(ctx["profile"])


class ControlsIn(BaseModel):
    pin: str
    max_age: Optional[int] = None
    after_dark_enabled: Optional[bool] = None
    show_after_dark: Optional[bool] = None
    dark_theme: Optional[bool] = None
    timezone: Optional[str] = None


@router.put("/api/viewer-safety/profile-controls")
async def put_controls(req: ControlsIn, ctx: Dict = Depends(current_profile)):
    if ctx["profile"] is None:
        raise HTTPException(400, "choose a profile (X-Profile-Id)")
    body = req.model_dump()
    pin = body.pop("pin")
    try:
        return await viewer_safety.update_profile_controls(ctx["user"], ctx["profile"], body, pin)
    except viewer_safety.SafetyError as e:
        _serr(e)


# ----------------------------------------------------------------------------- After Dark
@router.get("/api/after-dark/status")
async def after_dark_status(tz: Optional[str] = Query(None), ctx: Dict = Depends(current_profile)):
    ctl = await viewer_safety.profile_controls(ctx["profile"])
    st = await viewer_safety.age_status(ctx["user"]["id"])
    win = maturity.after_dark_window(tz=tz or ctl.get("timezone") or maturity.DEFAULT_TZ)
    cleared = viewer_safety.account_cleared(st) and ctl["after_dark_enabled"]
    return {"window": win, "dark_theme": ctl["dark_theme"] or (cleared and win["suggest_dark_theme"]),
            "account_verified": viewer_safety.account_cleared(st), "profile_cleared": ctl["after_dark_enabled"],
            "visible": cleared and ctl["show_after_dark"], "needs_session_pin": viewer_safety.session_required(),
            "sections": maturity.AFTER_DARK_SECTIONS if cleared and ctl["show_after_dark"] else {}}


class UnlockIn(BaseModel):
    pin: str


@router.post("/api/after-dark/unlock")
async def after_dark_unlock(req: UnlockIn, ctx: Dict = Depends(current_profile)):
    try:
        return await viewer_safety.unlock_session(ctx["user"], ctx["profile"], req.pin)
    except viewer_safety.SafetyError as e:
        _serr(e)
