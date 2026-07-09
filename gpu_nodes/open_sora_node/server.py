"""
CreatorOne Motion Engine node — Open-Sora (hpcaitech) wrapper.

Run this ON the GPU machine where Open-Sora is installed:
    OPEN_SORA_DIR=/path/to/Open-Sora uvicorn server:app --host 0.0.0.0 --port 8100

Contract (consumed by CreatorOne backend):
    GET  /health
    POST /generate {prompt, resolution, num_seconds, aspect_ratio} -> {"job_id"}
    GET  /status/{job_id} -> {"status", "video_url"}
    GET  /videos/{filename}
"""

import os
import subprocess
import threading
import uuid
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

OPEN_SORA_DIR = Path(os.environ["OPEN_SORA_DIR"])
OUTPUT_DIR = Path(os.environ.get("NODE_OUTPUT_DIR", "/tmp/creatorone_videos"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# resolution -> Open-Sora inference config
CONFIGS = {
    "720p": "configs/diffusion/inference/t2i2v_768px.py",
    "480p": "configs/diffusion/inference/256px.py",
}

app = FastAPI(title="CreatorOne Motion Engine Node (Open-Sora)")
JOBS: dict[str, dict] = {}


class GenerateRequest(BaseModel):
    prompt: str
    resolution: str = "720p"
    num_seconds: int = 4
    aspect_ratio: str = "16:9"


def _run(job_id: str, req: GenerateRequest) -> None:
    JOBS[job_id]["status"] = "running"
    save_dir = OUTPUT_DIR / job_id
    save_dir.mkdir(parents=True, exist_ok=True)
    config = CONFIGS.get(req.resolution, CONFIGS["480p"])
    cmd = [
        "torchrun", "--nproc_per_node", "1", "--standalone",
        "scripts/diffusion/inference.py", config,
        "--prompt", req.prompt,
        "--save-dir", str(save_dir),
        "--offload", "True",
    ]
    try:
        subprocess.run(cmd, cwd=OPEN_SORA_DIR, check=True, timeout=1800)
        mp4s = sorted(save_dir.rglob("*.mp4"), key=lambda p: p.stat().st_mtime)
        if not mp4s:
            raise RuntimeError("Open-Sora produced no MP4 output")
        final = OUTPUT_DIR / f"{job_id}.mp4"
        final.write_bytes(mp4s[-1].read_bytes())
        JOBS[job_id].update(status="completed", video_url=f"/videos/{job_id}.mp4")
    except Exception as e:  # noqa: BLE001
        JOBS[job_id].update(status="failed", error=str(e))


@app.get("/health")
def health():
    return {"ok": True, "node": "motion_engine", "project": "Open-Sora"}


@app.post("/generate")
def generate(req: GenerateRequest):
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


@app.get("/videos/{filename}")
def video(filename: str):
    if "/" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    full = OUTPUT_DIR / filename
    if not full.exists():
        raise HTTPException(status_code=404, detail="Not found")
    return FileResponse(full, media_type="video/mp4")
