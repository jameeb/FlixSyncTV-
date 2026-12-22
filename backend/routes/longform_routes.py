"""Long-form episodes and films: /api/longform (added Dec 21 2026).

CreatorOne runtime standards: micro episode 10 min, half-hour 22 min, one-hour 45-60 min, short film 10-60 min,
feature 80-90+ min. A project is planned as segments and shots, generated shot by shot with the continuity packet
(characters, voices, environment, costume, lighting, story so far, first-frame anchor), joined into segments,
checked by the VideoAgent QC stage, and exported at its full runtime by joining segment files without re-encoding.
One segment can be regenerated or replaced with an edited file without rebuilding the others.

The generator is the CreatorOne Video Model, reached through CREATORONE_GENERATOR_CMD or CREATORONE_GENERATOR_URL
on the AI worker. Projects live on disk under LONGFORM_DIR (default /mnt/encrypted_data/longform, the media volume), one folder per project.
Jobs run in-process (the API runs one worker, see deploy notes). Every job is also recorded in the project folder
(jobs/<id>.json) with its progress, so after a restart it is reported as interrupted and can be started again;
finished shots are kept and only the missing ones are made. A running generate job can be cancelled between shots.
"""
import glob
import os
import shutil
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from auth import User, get_current_user
from creatorone_runtime import generator as G, media, performance as PF, pipeline, presets, project as P, qc as QC, recovery as R, sound as S

router = APIRouter(prefix="/api/longform", tags=["Long-form episodes and films"])
ROOT = os.environ.get("LONGFORM_DIR", "/mnt/encrypted_data/longform")
JOBS: Dict[str, Dict[str, Any]] = {}
_LOCKS: Dict[str, threading.Lock] = {}
_STOP: Dict[str, threading.Event] = {}
MAX_AUDIO = 100 << 20


def _user_dir(user: User) -> str:
    d = os.path.join(ROOT, "".join(c for c in str(user.id) if c.isalnum() or c in "-_"))
    os.makedirs(d, exist_ok=True)
    return d


def _project(user: User, project_id: str) -> P.Project:
    if not project_id.replace("-", "").isalnum():
        raise HTTPException(status_code=400, detail="Bad project id")
    d = os.path.join(_user_dir(user), project_id)
    if not os.path.isfile(os.path.join(d, "project.json")):
        raise HTTPException(status_code=404, detail="Project not found")
    return P.Project.load(d)


def _generator():
    try:
        return G.get_generator()
    except RuntimeError as e:
        raise HTTPException(status_code=503, detail=str(e))


def _job(kind: str, pr: P.Project, project_id: str, fn) -> Dict[str, Any]:
    """fn(project, on_progress, should_stop) runs on a fresh copy of the project, loaded once this job owns it."""
    lock = _LOCKS.setdefault(project_id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Another job is running on this project")
    jid = uuid.uuid4().hex[:12]
    j = {"job_id": jid, "kind": kind, "project_id": project_id, "state": "running", "started": time.time()}
    stop = threading.Event()

    def record():
        try:
            R.write_job(pr.root, j)
        except OSError:  # a full disk must not hide the job's real outcome
            pass

    def on_progress(p):
        j["progress"] = p
        record()

    def run():
        state = "failed"
        try:
            j["result"] = fn(P.Project.load(pr.root), on_progress, stop.is_set)
            state = "completed"
        except R.Cancelled as e:
            state = "cancelled"
            j["error"] = str(e)
        except R.GenerationIncomplete as e:
            j.update(error=str(e), result=e.result, resumable=True)
        except Exception as e:  # noqa: BLE001
            j["error"] = "%s: %s" % (type(e).__name__, e)
        finally:
            j["seconds"] = round(time.time() - j["started"], 1)
            j["state"] = state
            record()
            _STOP.pop(jid, None)
            lock.release()
    JOBS[jid] = j
    _STOP[jid] = stop
    record()
    threading.Thread(target=run, daemon=True).start()
    return {"job_id": jid, "state": "running", "kind": kind}


class CreateRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    format: str = Field(..., description="micro_episode | half_hour_episode | one_hour_episode | short_film | feature_film")
    minutes: Optional[float] = Field(None, description="Within the format's range; default is the format's standard length")
    segments: Optional[int] = None
    width: int = 1920
    height: int = 1080
    fps: int = 24
    shot_seconds: float = Field(10.0, gt=0.5, le=120.0, description="Longest clip the generator makes in one pass")
    bible: Optional[Dict[str, Any]] = None
    beats: Optional[List[Dict[str, Any]]] = None


class RedoRequest(BaseModel):
    shots: Optional[List[str]] = None


@router.get("/formats")
async def formats():
    return {"formats": presets.describe(),
            "note": "Runtimes are content lengths. Projects are generated in segments and shots and joined; "
                    "10 minutes is a segment size, not a maximum."}


@router.post("/projects")
async def create(req: CreateRequest, user: User = Depends(get_current_user)):
    pid = uuid.uuid4().hex[:16]
    try:
        pr = P.create(os.path.join(_user_dir(user), pid), req.title, req.format, req.minutes, req.segments,
                      req.bible, req.beats, {"width": req.width, "height": req.height, "fps": req.fps}, req.shot_seconds)
    except presets.RuntimeStandardError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return dict(pr.summary(), project_id=pid)


@router.get("/projects")
async def list_projects(user: User = Depends(get_current_user)):
    out = []
    for pid in sorted(os.listdir(_user_dir(user))):
        try:
            out.append(dict(P.Project.load(os.path.join(_user_dir(user), pid)).summary(), project_id=pid))
        except Exception:  # noqa: BLE001
            continue
    return {"projects": out}


@router.get("/projects/{project_id}")
async def get_project(project_id: str, user: User = Depends(get_current_user)):
    return dict(_project(user, project_id).summary(), project_id=project_id)


@router.get("/projects/{project_id}/impact")
def impact(project_id: str, user: User = Depends(get_current_user)):
    """Which shots were made from inputs that have changed since, and what changed. Changes nothing."""
    return R.changed_shots(_project(user, project_id))


@router.get("/projects/{project_id}/jobs")
def project_jobs(project_id: str, user: User = Depends(get_current_user)):
    return {"jobs": R.list_jobs(_project(user, project_id).root, _STOP)[:50]}


class SoundRequest(BaseModel):
    class Line(BaseModel):
        text: str = Field("", max_length=2000)
        character: Optional[str] = None
        audio: Optional[str] = Field(None, description="Path returned by the audio upload")
        start: Optional[float] = Field(None, ge=0, le=600, description="Seconds from the start of the shot")

    class Effect(BaseModel):
        src: str = Field(..., description="Path returned by the audio upload")
        at: float = Field(0.0, ge=0, le=600)
        lufs: float = Field(-22.0, ge=-60, le=-6)
    lines: Optional[List[Line]] = Field(None, max_length=50)
    effects: Optional[List[Effect]] = Field(None, max_length=50)
    acting: Optional[Dict[str, Dict[str, Any]]] = Field(None, description="Per character: emotion, intensity, gaze, gesture")


@contextmanager
def _editing(user: User, project_id: str):
    """Load, change and save a project while no job is running on it."""
    _project(user, project_id)
    lock = _LOCKS.setdefault(project_id, threading.Lock())
    if not lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="A job is running on this project")
    try:
        pr = _project(user, project_id)
        yield pr
        pr.save()
    finally:
        lock.release()


@router.post("/projects/{project_id}/audio")
def upload_audio(project_id: str, file: UploadFile = File(...), user: User = Depends(get_current_user)):
    """Store a recorded line or a background sound. Kept as WAV; returns the path to use and its measured speech."""
    pr = _project(user, project_id)
    d = os.path.join(pr.root, "audio")
    os.makedirs(d, exist_ok=True)
    name = uuid.uuid4().hex[:16]
    raw, out = os.path.join(d, "." + name), os.path.join(d, name + ".wav")
    try:
        size = 0
        with open(raw, "wb") as f:
            while chunk := file.file.read(1 << 20):
                size += len(chunk)
                if size > MAX_AUDIO:
                    raise HTTPException(status_code=413, detail="Sound files can be up to 100 MB")
                f.write(chunk)
        try:
            media.run([media.FFMPEG, "-v", "error", "-y", "-format_whitelist", "wav,mp3,flac,ogg,aac,mov,matroska", "-i", raw, "-map", "0:a:0",
                       "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", out], timeout=300)
            m = S.measure(out)
        except (RuntimeError, OSError):
            if os.path.exists(out):
                os.remove(out)
            raise HTTPException(status_code=400, detail="This is not a sound file CreatorOne can use")
    finally:
        if os.path.exists(raw):
            os.remove(raw)
    return {"audio": pr.rel(out), "speech_seconds": m["seconds"], "lufs": m["lufs"]}


@router.put("/projects/{project_id}/shots/{shot_id}/sound")
def set_sound(project_id: str, shot_id: str, req: SoundRequest, user: User = Depends(get_current_user)):
    """Set a shot's spoken lines, sound effects and acting. Only the parts sent are changed. Answers with the dialogue check."""
    with _editing(user, project_id) as pr:
        try:
            _, shot = pr.shot(shot_id)
        except KeyError:
            raise HTTPException(status_code=404, detail="Shot not found")
        for path in [ln.audio for ln in req.lines or []] + [e.src for e in req.effects or []]:
            if path:
                try:
                    S.resolve(pr, path)
                except S.SoundError as e:
                    raise HTTPException(status_code=400, detail=str(e))
        if req.acting is not None:
            try:
                bad = PF.acting_problems(dict(shot, acting=req.acting))
            except (TypeError, ValueError):
                bad = ["intensity must be a number from 0 to 1"]
            if bad:
                raise HTTPException(status_code=400, detail="; ".join(bad))
            shot["acting"] = req.acting
        if req.lines is not None:
            shot["lines"] = [ln.model_dump(exclude_none=True) for ln in req.lines]
        if req.effects is not None:
            shot["effects"] = [e.model_dump() for e in req.effects]
        return S.check(pr)


@router.get("/projects/{project_id}/dialogue")
def dialogue(project_id: str, user: User = Depends(get_current_user)):
    """Does every line fit its shot? Changes nothing."""
    return S.check(_project(user, project_id))


@router.post("/projects/{project_id}/dialogue/fit")
def fit_dialogue(project_id: str, user: User = Depends(get_current_user)):
    """Lengthen shots that are too short for their lines. The film keeps its planned length."""
    with _editing(user, project_id) as pr:
        return {"fit": S.fit(pr), "check": S.check(pr)}


@router.post("/projects/{project_id}/generate")
async def generate(project_id: str, include_changed: bool = False, ignore_dialogue: bool = False, user: User = Depends(get_current_user)):
    """Make the missing shots (also the way to resume). include_changed also remakes shots whose inputs changed."""
    pr, gen = _project(user, project_id), _generator()
    missing = R.missing_references(pr)
    if missing:
        raise HTTPException(status_code=400, detail={"message": "Character reference files are missing. Add them before "
                                                     "generating, or these characters will not keep their look or voice.",
                                                     "missing": missing})
    talk = S.check(pr)
    if talk["issues"] and not ignore_dialogue:
        raise HTTPException(status_code=400, detail={"message": "Some lines do not fit their shots. Use dialogue/fit, or generate with "
                                                     "ignore_dialogue=true.", "issues": talk["issues"]})
    return _job("generate", pr, project_id, lambda p, progress, stop: {
        "generate": pipeline.generate(p, gen, include_changed=include_changed, on_progress=progress, should_stop=stop),
        "render": pipeline.render_all(p)})


@router.post("/projects/{project_id}/scenes/{scene_id}/regenerate")
async def regenerate_scene(project_id: str, scene_id: str, user: User = Depends(get_current_user)):
    """Remake every shot of one scene, in whichever segments it runs through. Nothing else is touched."""
    pr, gen = _project(user, project_id), _generator()
    if not any(sh.get("scene_id") == scene_id for _, sh in pr.all_shots()):
        raise HTTPException(status_code=404, detail="Scene not found")
    return _job("generate", pr, project_id, lambda p, progress, stop: {
        "generate": pipeline.generate(p, gen, scene=scene_id, on_progress=progress, should_stop=stop), "render": pipeline.render_all(p)})


@router.post("/projects/{project_id}/segments/{segment_id}/regenerate")
async def regenerate(project_id: str, segment_id: str, req: RedoRequest, user: User = Depends(get_current_user)):
    pr, gen = _project(user, project_id), _generator()
    try:
        pr.segment(segment_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Segment not found")
    return _job("regenerate", pr, project_id, lambda p, *_: pipeline.regenerate_segment(p, gen, segment_id, req.shots))


@router.post("/projects/{project_id}/segments/{segment_id}/replace")
async def replace(project_id: str, segment_id: str, file: UploadFile = File(...), user: User = Depends(get_current_user)):
    pr = _project(user, project_id)
    try:
        pr.segment(segment_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="Segment not found")
    tmp_dir = tempfile.mkdtemp(dir=pr.root, prefix=".upload-")
    path = os.path.join(tmp_dir, "edit.mp4")
    with open(path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    def work(p, *_):
        try:
            return pipeline.replace_segment_file(p, segment_id, path)
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    return _job("replace", pr, project_id, work)


@router.post("/projects/{project_id}/qc")
async def run_qc(project_id: str, user: User = Depends(get_current_user)):
    pr = _project(user, project_id)
    return _job("qc", pr, project_id, lambda p, *_: QC.run(p))


@router.post("/projects/{project_id}/export")
async def export(project_id: str, user: User = Depends(get_current_user)):
    pr = _project(user, project_id)
    return _job("export", pr, project_id, lambda p, *_: pipeline.export(p))


@router.get("/projects/{project_id}/exports/latest")
async def latest_export(project_id: str, user: User = Depends(get_current_user)):
    pr = _project(user, project_id)
    ex = pr.data.get("exports") or []
    if not ex:
        raise HTTPException(status_code=404, detail="No export yet")
    return FileResponse(pr.abspath(ex[-1]["export"]), media_type="video/mp4",
                        filename=os.path.basename(ex[-1]["export"]))


def _find_job(user: User, job_id: str) -> Dict[str, Any]:
    if job_id.isalnum():
        for p in glob.glob(os.path.join(_user_dir(user), "*", "jobs", job_id + ".json")):
            return JOBS.get(job_id) or R.read_job(p)
        j = JOBS.get(job_id)
        if j and os.path.isdir(os.path.join(_user_dir(user), j["project_id"])):
            return j
    raise HTTPException(status_code=404, detail="Job not found")


@router.get("/jobs/{job_id}")
def job(job_id: str, user: User = Depends(get_current_user)):
    return _find_job(user, job_id)


@router.post("/jobs/{job_id}/cancel")
def cancel_job(job_id: str, user: User = Depends(get_current_user)):
    """Stops a generate job after the shot it is making. Finished shots are kept."""
    j = _find_job(user, job_id)
    if j["state"] != "running" or job_id not in _STOP or j["kind"] != "generate":
        raise HTTPException(status_code=409, detail="Only a running generate job can be cancelled")
    _STOP[job_id].set()
    return {"job_id": job_id, "state": "cancelling"}
