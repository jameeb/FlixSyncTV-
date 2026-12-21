"""
CreatorOne generic subsystem node template.

Copy this folder, implement ``run_stage()`` with the real open-source
project's inference (MultiShotMaster, RealisMotion, BlenderGPT, HeartLib,
SkyReels, facial stack, ...), then run:
    uvicorn server:app --host 0.0.0.0 --port 8102

Contract (consumed by CreatorOne backend):
    GET  /health
    POST /execute {stage, prompt, num_seconds} -> {"job_id"}
    GET  /status/{job_id} -> {"status", "output": {...}}
"""

import threading
import uuid

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import billing_report

NODE_NAME = "stage_node"  # e.g. "shot_planning"
PROJECT = "your-project"  # e.g. "MultiShotMaster"

app = FastAPI(title=f"CreatorOne Node ({PROJECT})")
JOBS: dict[str, dict] = {}


class ExecuteRequest(BaseModel):
    stage: str = NODE_NAME
    prompt: str
    num_seconds: int = 4
    # Billing: set only when this job renders the creator's FINAL export.
    # Generations are free; a final export is billed by its measured runtime.
    final_export: bool = False
    export_kind: str = "final"   # trailer / preview / draft are free
    engine: str = PROJECT        # e.g. SkyReel, LongLive, Realtimeone, CreatorOne
    resolution: str = "1080p"


def run_stage(req: ExecuteRequest) -> dict:
    """Implement the real inference here. Return the stage output dict."""
    raise NotImplementedError(f"Wire {PROJECT} inference here")


def _run(job_id: str, req: ExecuteRequest) -> None:
    JOBS[job_id]["status"] = "running"
    try:
        output = run_stage(req)
        JOBS[job_id].update(status="completed", output=output)
    except Exception as e:  # noqa: BLE001
        JOBS[job_id].update(status="failed", error=str(e))
    if req.final_export:
        # run_stage() should return {"video_path": "/path/to/final.mp4", ...}
        job = JOBS[job_id]
        path = (job.get("output") or {}).get("video_path")
        JOBS[job_id]["billing"] = billing_report.report_export(
            path, succeeded=job["status"] == "completed" and bool(path),
            engine=req.engine, export_kind=req.export_kind, resolution=req.resolution,
            error=job.get("error"), export_id=f"gpu:{NODE_NAME}:{job_id}", source="gpu_node")


@app.get("/health")
def health():
    return {"ok": True, "node": NODE_NAME, "project": PROJECT}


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
