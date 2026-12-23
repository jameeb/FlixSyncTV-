"""Self-evaluation API on the C1 service (/c1/self/*). CVision's backend reaches it through /api/cvision/self/*.

  POST /c1/self/inspect      look at a picture: scores per area, defects with regions, verdict
  POST /c1/self/improve      generate -> inspect -> fix -> compare -> record, returns the best measured picture
  POST /c1/self/feedback     user rating / approval / complaint / "A is better than B" / lock a look
  GET  /c1/self/generations  history (filter by owner, bucket)
  GET  /c1/self/generations/{id}   one picture with inspection, feedback and its before/after lineage
  GET  /c1/self/image/{id}   the picture file
  GET  /c1/self/memory       what the memory has learned per kind of picture
  GET  /c1/self/locks        approved characters / looks
  GET  /c1/self/status       buckets, serving version, inspector, reward model, last benchmark
"""
from __future__ import annotations

import base64
import io
import json
import os
from typing import Dict, List, Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from PIL import Image
from pydantic import BaseModel, Field

from . import engine
from .feedback import apply_feedback
from .loop import LocalGenerator, Loop

router = APIRouter(prefix="/c1/self", tags=["C1 self-evaluation"])


def _img(s: Optional[str]) -> Optional[Image.Image]:
    if not s:
        return None
    if s.startswith("data:"):
        s = s.split(",", 1)[1]
    im = Image.open(io.BytesIO(base64.b64decode(s)))
    im.load()
    return im.convert("RGB")


def _b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


def _model(version: Optional[str]):
    from ..c1model import server
    return server.get_model(version)


class InspectIn(BaseModel):
    image_b64: str
    prompt: str = ""
    style: Optional[str] = None
    reference_b64: Optional[str] = None
    model: Optional[str] = None
    owner: str = ""
    record: bool = False
    words: bool = True


@router.post("/inspect")
def inspect(req: InspectIn):
    m = _model(req.model)
    img = _img(req.image_b64)
    rep = engine.inspector(m, req.owner).inspect(img, req.prompt, req.style, reference=_img(req.reference_b64),
                                                 model=m, words=req.words)
    out = {"report": rep, "version": m.card.get("version")}
    if req.record:
        st = engine.store()
        from .strategy import categorize
        gid = st.add_generation(img, prompt=req.prompt, style=req.style or "any",
                                category=categorize(req.prompt, req.style), model_version=m.card.get("version") or "",
                                checkpoint_sha=engine.checkpoint_sha(m), owner=req.owner, action="inspected_upload")
        st.add_inspection(gid, rep)
        out["gen_id"] = gid
    return out


class ImproveIn(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=2000)
    style: str = "any"
    negative: str = ""
    seed: int = 0
    candidates: int = Field(2, ge=1, le=6)
    rounds: int = Field(2, ge=0, le=4)
    reference_b64: Optional[str] = None
    lock_id: Optional[str] = None
    model: Optional[str] = None
    owner: str = ""
    library_ids: List[str] = []


@router.post("/improve")
def improve(req: ImproveIn):
    m = _model(req.model)
    st = engine.store()
    lock = st.get_lock(req.lock_id) if req.lock_id else None
    if req.lock_id and not lock:
        raise HTTPException(404, "no such lock")
    ref = _img(req.reference_b64)
    if lock and ref is None and lock["gen_ids"]:
        ref = st.image(lock["gen_ids"][0])
    loop = Loop(gen=LocalGenerator(m), inspector=engine.inspector(m, req.owner), store=st, model=m,
                reward=engine.reward_model(), model_version=m.card.get("version") or "",
                checkpoint_sha=engine.checkpoint_sha(m))
    r = loop.run(req.prompt, style=req.style, negative=req.negative, seed=req.seed, candidates=req.candidates,
                 rounds=req.rounds, reference=ref, owner=req.owner, lock=lock)
    first = st.get(r["first_id"])
    return {"best_id": r["best_id"], "image_b64": _b64(r["image"]), "report": r["report"], "score": r["score"],
            "first_id": r["first_id"], "first_image_b64": _b64(st.image(r["first_id"])),
            "first_score": r["first_score"], "first_report": first["inspection"], "improved": r["improved"],
            "category": r["category"], "trace": r["trace"], "seconds": r["seconds"],
            "version": m.card.get("version")}


class FeedbackIn(BaseModel):
    gen_id: str
    owner: str = ""
    text: str = ""
    rating: Optional[int] = Field(None, ge=1, le=5)
    approve: Optional[bool] = None
    lock: Optional[Dict] = None
    prefer_over: Optional[str] = None


@router.post("/feedback")
def feedback(req: FeedbackIn):
    try:
        return apply_feedback(engine.store(), req.gen_id, owner=req.owner, text=req.text, rating=req.rating,
                              approve=req.approve, lock=req.lock, prefer_over=req.prefer_over)
    except KeyError:
        raise HTTPException(404, "no such picture in the learning store")


@router.get("/generations")
def generations(owner: Optional[str] = None, bucket: Optional[str] = None, limit: int = 50):
    return {"items": engine.store().history(owner, min(limit, 500), bucket), "buckets": engine.store().bucket_counts()}


@router.get("/generations/{gid}")
def generation(gid: str):
    st = engine.store()
    g = st.get(gid)
    if g is None:
        raise HTTPException(404, "not found")
    lin = st.lineage(gid)
    g["lineage"] = [{"id": x["id"], "parent_id": x["parent_id"], "action": x["action"], "round": x["round"],
                     "overall": (x["inspection"] or {}).get("overall"),
                     "verdict": (x["inspection"] or {}).get("verdict")} for x in lin]
    return g


@router.get("/image/{gid}")
def image(gid: str):
    g = engine.store().get(gid)
    if g is None or not os.path.exists(g["image_path"]):
        raise HTTPException(404, "not found")
    return FileResponse(g["image_path"], media_type="image/png")


@router.get("/memory")
def memory(category: Optional[str] = None):
    from .strategy import ARMS, Strategy
    st = engine.store()
    rows = st.memory(category)
    cats = sorted({r["category"] for r in rows})
    s = Strategy(st)
    return {"rows": rows, "best": {c: s.best(c) for c in cats}, "arms": ARMS}


@router.get("/locks")
def locks(owner: Optional[str] = None):
    return {"locks": engine.store().locks(owner)}


@router.get("/status")
def status():
    from ..c1model import server
    st = engine.store()
    champ = server.champion()
    rw = engine.reward_model()
    bench_dir = os.path.join(engine.self_dir(), "bench")
    benches = {}
    if os.path.isdir(bench_dir):
        for f in sorted(os.listdir(bench_dir)):
            if f.endswith(".json"):
                try:
                    b = json.load(open(os.path.join(bench_dir, f)))
                    benches[f] = {k: b.get(k) for k in ("model", "mean_overall", "verdicts", "mean_defects",
                                                        "mean_prompt", "mean_realism", "diversity", "base_data_loss")}
                except (OSError, ValueError):
                    pass
    return {"buckets": st.bucket_counts(), "champion": champ, "reward_model": rw.meta if rw else None,
            "inspector_root": engine.inspector_root(), "benchmarks": benches}
