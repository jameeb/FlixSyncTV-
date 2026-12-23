"""CVision self-evaluation API (/api/cvision/self/*): inspect, improve, feedback, history, memory, locks, status.

The work runs on the C1 service (cvision/selfeval, /c1/self/*), next to the model it inspects. This layer adds the
account (every record is the user's own), the same safety checks as normal generation, and saves results into the
user's CVision library.
"""
from __future__ import annotations

import base64
import io
from typing import Dict, List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from ecosystem.common import current_creator

from . import config, library, safety, styles
from .adapters.c1 import c1_url
from .c1model.styles import CVISION_TO_C1

router = APIRouter(prefix="/api/cvision/self", tags=["CVision self-evaluation"])


def _client() -> httpx.Client:
    u = c1_url()
    if not u:
        raise HTTPException(503, "The CreatorOne C1 model service isn't attached (C1_URL).")
    return httpx.Client(base_url=u, timeout=httpx.Timeout(config.request_timeout(), connect=5.0))


def _call(method: str, path: str, **kw):
    try:
        with _client() as c:
            r = c.request(method, path, **kw)
    except httpx.HTTPError as e:
        raise HTTPException(502, f"C1 self-evaluation request failed: {e}")
    if r.status_code >= 400:
        raise HTTPException(r.status_code, r.json().get("detail", r.text[:300]) if r.headers.get(
            "content-type", "").startswith("application/json") else r.text[:300])
    return r


def _b64(img) -> str:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _pil(b64: str):
    from PIL import Image
    im = Image.open(io.BytesIO(base64.b64decode(b64)))
    im.load()
    return im


def _mine(gen: Dict, user: Dict):
    if gen.get("owner") != user["id"]:
        raise HTTPException(404, "not found")


class InspectIn(BaseModel):
    image_id: str
    prompt: Optional[str] = None
    style: Optional[str] = None
    reference_image_id: Optional[str] = None


@router.post("/inspect")
async def inspect(req: InspectIn, user: Dict = Depends(current_creator)):
    try:
        doc = await library.get(user["id"], req.image_id)
        img = await library.open_image(user["id"], req.image_id)
        ref = await library.open_image(user["id"], req.reference_image_id) if req.reference_image_id else None
    except library.LibraryError as e:
        raise HTTPException(e.status, e.message)
    r = doc.get("recipe") or {}
    prompt = req.prompt if req.prompt is not None else (r.get("user_prompt") or r.get("prompt") or "")
    style = CVISION_TO_C1.get(req.style or r.get("style") or "none", "any")
    body = {"image_b64": _b64(img.convert("RGB")), "prompt": prompt, "style": style, "owner": user["id"],
            "record": True, "reference_b64": _b64(ref.convert("RGB")) if ref else None}
    return _call("POST", "/c1/self/inspect", json=body).json() | {"image_id": req.image_id}


class ImproveIn(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    style: Optional[str] = "none"
    negative_prompt: str = ""
    seed: Optional[int] = Field(None, ge=0, le=2**31 - 1)
    candidates: int = Field(2, ge=1, le=6)
    rounds: int = Field(2, ge=0, le=4)
    lock_id: Optional[str] = None
    reference_image_id: Optional[str] = None
    model: Optional[str] = None


@router.post("/improve")
async def improve(req: ImproveIn, user: Dict = Depends(current_creator)):
    style = (req.style or "none").lower()
    if style not in styles.STYLES:
        raise HTTPException(422, f"Unknown style '{style}'")
    try:
        notes = safety.check_prompt(req.prompt, req.negative_prompt, style)
        if notes.get("mature"):
            await safety.require_mature_clearance(user)
        g = safety.guard_prompt(req.prompt, req.negative_prompt, has_reference=bool(req.reference_image_id))
    except safety.SafetyBlock as e:
        raise HTTPException(e.status, e.message)
    ref = None
    if req.reference_image_id:
        try:
            ref = await library.open_image(user["id"], req.reference_image_id)
        except library.LibraryError as e:
            raise HTTPException(e.status, e.message)
    import random
    body = {"prompt": g["prompt"], "style": CVISION_TO_C1.get(style, "any"), "negative": g["negative_prompt"],
            "seed": req.seed if req.seed is not None else random.randint(0, 2**31 - 1),
            "candidates": req.candidates, "rounds": req.rounds, "lock_id": req.lock_id, "owner": user["id"],
            "model": req.model, "reference_b64": _b64(ref.convert("RGB")) if ref else None}
    if req.lock_id:
        lk = _call("GET", "/c1/self/locks", params={"owner": user["id"]}).json()["locks"]
        if req.lock_id not in {x["id"] for x in lk}:
            raise HTTPException(404, "no such lock")
    r = _call("POST", "/c1/self/improve", json=body).json()
    recipe = {"engine": "creatorone_c1", "model": r.get("version"), "user_prompt": req.prompt, "prompt": g["prompt"],
              "style": style, "seed": body["seed"], "self_eval": {"gen_id": r["first_id"], "score": r["first_score"]},
              "task": "text_to_image", "mature": bool(notes.get("mature"))}
    first = await library.save_image(user["id"], _pil(r["first_image_b64"]), dict(recipe))
    best = first
    if r["improved"]:
        recipe2 = dict(recipe, self_eval={"gen_id": r["best_id"], "score": r["score"], "fixed_from": r["first_id"]},
                       task="self_improve")
        best = await library.save_image(user["id"], _pil(r["image_b64"]), recipe2, parent_id=first["id"],
                                        source="edited")
    return {"first": {"image": first, "gen_id": r["first_id"], "score": r["first_score"],
                      "verdict": (r.get("first_report") or {}).get("verdict")},
            "best": {"image": best, "gen_id": r["best_id"], "score": r["score"], "report": r["report"]},
            "improved": r["improved"], "trace": r["trace"], "category": r["category"], "seconds": r["seconds"]}


class FeedbackIn(BaseModel):
    gen_id: str
    text: str = Field("", max_length=1000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    approve: Optional[bool] = None
    lock: Optional[Dict] = None
    prefer_over: Optional[str] = None


@router.post("/feedback")
async def feedback(req: FeedbackIn, user: Dict = Depends(current_creator)):
    _mine(_call("GET", f"/c1/self/generations/{req.gen_id}").json(), user)
    if req.prefer_over:
        _mine(_call("GET", f"/c1/self/generations/{req.prefer_over}").json(), user)
    return _call("POST", "/c1/self/feedback", json=req.model_dump() | {"owner": user["id"]}).json()


@router.get("/history")
async def history(bucket: Optional[str] = None, limit: int = 50, user: Dict = Depends(current_creator)):
    return _call("GET", "/c1/self/generations", params={"owner": user["id"], "bucket": bucket, "limit": limit}).json()


@router.get("/generations/{gid}")
async def generation(gid: str, user: Dict = Depends(current_creator)):
    g = _call("GET", f"/c1/self/generations/{gid}").json()
    _mine(g, user)
    g.pop("image_path", None)
    return g


@router.get("/image/{gid}")
async def image(gid: str, user: Dict = Depends(current_creator)):
    _mine(_call("GET", f"/c1/self/generations/{gid}").json(), user)
    return Response(_call("GET", f"/c1/self/image/{gid}").content, media_type="image/png")


@router.get("/memory")
async def memory(category: Optional[str] = None, user: Dict = Depends(current_creator)):
    return _call("GET", "/c1/self/memory", params={"category": category} if category else None).json()


@router.get("/locks")
async def locks(user: Dict = Depends(current_creator)):
    return _call("GET", "/c1/self/locks", params={"owner": user["id"]}).json()


@router.get("/status")
async def status(user: Dict = Depends(current_creator)):
    s = _call("GET", "/c1/self/status").json()
    s.pop("inspector_root", None)
    return s
