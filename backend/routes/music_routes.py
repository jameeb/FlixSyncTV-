"""CreatorOne Music Studio API (ACE-Step 1.5 engine, Demucs stems, server-side editing). Signed-in users only; each user's
projects live under CREATORONE_MUSIC_ROOT/<user id>/<project>. Generation and stems run as background jobs (poll /jobs)."""
import os
import re
import threading
import uuid
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ecosystem.common import current_user

router = APIRouter(prefix="/api/music", tags=["CreatorOne Music Studio"])
JOBS: Dict[str, dict] = {}
_LOCK = threading.Lock()


def _root(user, project):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", project or ""): raise HTTPException(400, "project name: letters, digits, _ and - only")
    base = os.environ.get("CREATORONE_MUSIC_ROOT", os.path.join(os.environ.get("CREATORONE_DATA", "/tmp/creatorone"), "music"))
    return os.path.join(base, re.sub(r"[^A-Za-z0-9_-]", "_", str(user["id"])), project)


def _studio(user, project):
    from creatorone_music.studio import MusicStudio
    return MusicStudio(_root(user, project))


def _job(owner, fn):
    jid = uuid.uuid4().hex[:12]; JOBS[jid] = {"owner": str(owner), "state": "running"}
    def run():
        try: r = fn(); JOBS[jid].update(state="done" if (not isinstance(r, dict) or r.get("status", "ok") == "ok") else "failed", result=r)
        except Exception as e: JOBS[jid].update(state="failed", error=str(e)[:500])
    threading.Thread(target=lambda: (_LOCK.acquire(), run(), _LOCK.release()), daemon=True).start()   # one job at a time: 8 GB machines
    return {"job": jid}


class Gen(BaseModel):
    project: str
    name: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_-]{1,64}$")
    caption: str = Field(..., min_length=2, max_length=1000)
    lyrics: str = Field("", max_length=4000)
    instrumental: bool = False
    bpm: Optional[int] = Field(None, ge=30, le=300)
    key: str = Field("", max_length=20)
    time_signature: str = Field("", max_length=4)
    seconds: float = Field(30, ge=5, le=240)
    seed: int = 0
    playlist: Optional[str] = Field(None, pattern=r"^[A-Za-z0-9_ -]{1,64}$")


class Scene(BaseModel):
    id: str = Field(..., pattern=r"^[A-Za-z0-9_-]{1,64}$")
    emotion: str = "calm"
    action: bool = False
    seconds: float = Field(20, ge=5, le=240)
    words: str = Field("", max_length=200)


class Score(BaseModel):
    project: str
    scenes: List[Scene] = Field(..., min_length=1, max_length=200)
    theme: Optional[dict] = None


class Edit(BaseModel):
    project: str
    track: str
    steps: list = Field(..., min_length=1, max_length=20)


@router.post("/generate")
def generate(g: Gen, user: Dict = Depends(current_user)):
    ms = _studio(user, g.project); req = g.model_dump(exclude={"project", "name", "playlist"})
    return _job(user["id"], lambda: ms.generate(req, name=g.name, playlist=g.playlist))


@router.post("/score")
def score(s: Score, user: Dict = Depends(current_user)):
    ms = _studio(user, s.project)
    if s.theme or not ms.d["theme"]: ms.set_theme(**{k: v for k, v in (s.theme or {}).items() if k in ("key", "bpm", "instruments", "seed", "time_signature")})
    return _job(user["id"], lambda: {"status": "ok", "cues": ms.score_film([x.model_dump() for x in s.scenes])})


@router.get("/jobs/{jid}")
def job(jid: str, user: Dict = Depends(current_user)):
    j = JOBS.get(jid)
    if not j or j["owner"] != str(user["id"]): raise HTTPException(404, "no such job")
    return {k: v for k, v in j.items() if k != "owner"}


@router.get("/library/{project}")
def library(project: str, user: Dict = Depends(current_user)):
    ms = _studio(user, project)
    return {"theme": ms.d["theme"], "playlists": ms.d["playlists"], "queue": ms.d["queue"][-50:],
            "tracks": {k: {"req": v["req"], "engine": v.get("engine"), "license": v.get("license"), "timings": v.get("timings"), "stems": sorted(v.get("stems", {}))} for k, v in ms.d["tracks"].items()}}


@router.post("/stems/{project}/{track}")
def stems(project: str, track: str, user: Dict = Depends(current_user)):
    ms = _studio(user, project)
    if track not in ms.d["tracks"]: raise HTTPException(404, "no such track")
    return _job(user["id"], lambda: {"status": "ok", "stems": sorted(ms.stems(track))})


@router.post("/edit")
def edit(e: Edit, user: Dict = Depends(current_user)):
    ms = _studio(user, e.project)
    if e.track not in ms.d["tracks"]: raise HTTPException(404, "no such track")
    try: return {"track": ms.edit(e.track, e.steps)}
    except ValueError as x: raise HTTPException(400, str(x))


@router.get("/file/{project}/{track}")
def file(project: str, track: str, stem: Optional[str] = None, user: Dict = Depends(current_user)):
    ms = _studio(user, project); t = ms.d["tracks"].get(track)
    if not t: raise HTTPException(404, "no such track")
    p = t.get("stems", {}).get(stem) if stem else t["file"]
    if not p or not os.path.isfile(p): raise HTTPException(404, "no such file")
    return FileResponse(p, media_type="audio/wav", filename=os.path.basename(p))
