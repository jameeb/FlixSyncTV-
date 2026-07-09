"""
CreatorOne Temporal Foundation node — FramePack (lllyasviel) wrapper.

Run FramePack's gradio server first (python demo_gradio.py --port 7860), then:
    FRAMEPACK_GRADIO_URL=http://127.0.0.1:7860 uvicorn server:app --host 0.0.0.0 --port 8101

Contract (consumed by CreatorOne backend):
    GET  /health
    POST /execute {stage, prompt, num_seconds} -> {"job_id"}
    GET  /status/{job_id} -> {"status", "output": {start_frame_url, end_frame_url}}
    GET  /frames/{filename}
"""

import os
import subprocess
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from gradio_client import Client
from PIL import Image
from pydantic import BaseModel

FRAMEPACK_URL = os.environ.get("FRAMEPACK_GRADIO_URL", "http://127.0.0.1:7860")
OUTPUT_DIR = Path(os.environ.get("NODE_OUTPUT_DIR", "/tmp/creatorone_frames"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="CreatorOne Temporal Foundation Node (FramePack)")
JOBS: dict[str, dict] = {}


class ExecuteRequest(BaseModel):
    stage: str = "temporal_foundation"
    prompt: str
    num_seconds: int = 4


def _neutral_start_frame(path: Path) -> None:
    """FramePack is I2V; without an input image use a neutral start frame."""
    Image.new("RGB", (1280, 720), (16, 20, 28)).save(path)


def _extract_frame(video_path: str, out_path: Path, position: str) -> None:
    args = ["ffmpeg", "-y"]
    if position == "last":
        args += ["-sseof", "-0.2"]
    args += ["-i", video_path, "-frames:v", "1", str(out_path)]
    subprocess.run(args, check=True, capture_output=True, timeout=120)


def _run(job_id: str, req: ExecuteRequest) -> None:
    JOBS[job_id]["status"] = "running"
    try:
        start_input = OUTPUT_DIR / f"{job_id}_input.png"
        _neutral_start_frame(start_input)
        client = Client(FRAMEPACK_URL)
        video_path = client.predict(
            str(start_input), req.prompt,
            max(24, req.num_seconds * 24), 7.5, 25, -1,
            api_name="/generate",
        )
        if isinstance(video_path, (list, tuple)):
            video_path = video_path[0]
        start_png = OUTPUT_DIR / f"{job_id}_start.png"
        end_png = OUTPUT_DIR / f"{job_id}_end.png"
        _extract_frame(str(video_path), start_png, "first")
        _extract_frame(str(video_path), end_png, "last")
        JOBS[job_id].update(status="completed", output={
            "start_frame_url": f"/frames/{start_png.name}",
            "end_frame_url": f"/frames/{end_png.name}",
        })
    except Exception as e:  # noqa: BLE001
        JOBS[job_id].update(status="failed", error=str(e))


@app.get("/health")
def health():
    return {"ok": True, "node": "temporal_foundation", "project": "FramePack"}


@app.post("/execute")
def execute(req: ExecuteRequest):
    job_id = uuid.uuid4().hex
    JOBS[job_id] = {"status": "queued"}
    threading.Thread(target=_run, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id}


@app.get("/status/{job_id}")
def status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return {"job_id": job_id, **job}


@app.get("/frames/{filename}")
def frame(filename: str):
    if "/" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    full = OUTPUT_DIR / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(full, media_type="image/png")
