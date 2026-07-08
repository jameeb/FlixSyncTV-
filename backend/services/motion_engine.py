"""
CreatorOne v4.0 — Motion Engine Adapter
=======================================
CreatorOne directs; the Motion Engine executes. The executor is swappable:

* GPU mode        — a self-hosted Open-Sora inference node (hpcaitech/Open-Sora)
                    reachable at ``OPEN_SORA_ENDPOINT``. Contract:
                      POST {endpoint}/generate  {prompt, resolution, num_seconds, aspect_ratio}
                        -> {"job_id": "..."}
                      GET  {endpoint}/status/{job_id}
                        -> {"status": "queued|running|completed|failed", "video_url": "..."}
* Simulation mode — no GPU node attached; the routing pipeline still runs all
                    v4.0 subsystems and emits a placeholder output.

No third-party proprietary vendors. Nothing here ties to anyone.
"""

from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Optional

import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

_OUTPUT_DIR = Path("/app/backend/generated_videos")
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# CreatorOne v4.0 Internal Routing Architecture — display pipeline.
PIPELINE_STAGES = [
    {"id": "script_intelligence", "name": "Script Intelligence", "detail": "Intent decomposition → structured scene graph"},
    {"id": "temporal_foundation", "name": "Temporal Foundation", "detail": "FramePack — start / end frame anchors locked"},
    {"id": "first_frame_lock", "name": "First Frame Lock", "detail": "Pose · lighting · composition locked"},
    {"id": "shot_planning", "name": "Shot Planning", "detail": "Multi-shot plan generated"},
    {"id": "timeline_control", "name": "Timeline Control", "detail": "Keyframes · pacing · transitions"},
    {"id": "world_build", "name": "World Build", "detail": "Geometry + physical realism enforcement"},
    {"id": "motion_engine", "name": "Motion Engine", "detail": "Open-Sora execution node"},
    {"id": "facial_intelligence", "name": "Facial Intelligence", "detail": "Timing → emotion → voice → face fusion"},
    {"id": "score_mix", "name": "Score & Mix", "detail": "Score composed · dialogue-priority mix"},
    {"id": "continuity_output", "name": "Continuity & Output", "detail": "Scene continuity · longform memory → encode"},
]


class MotionEngineError(RuntimeError):
    pass


# Swappable open-source render nodes, keyed by the pipeline stage they serve.
RENDER_NODES = {
    "motion_engine": {"project": "Open-Sora", "repo": "https://github.com/hpcaitech/Open-Sora", "env": "OPEN_SORA_ENDPOINT"},
    "temporal_foundation": {"project": "FramePack", "repo": "https://github.com/lllyasviel/FramePack", "env": "FRAMEPACK_ENDPOINT"},
}


def node_endpoint(stage_id: str) -> Optional[str]:
    node = RENDER_NODES.get(stage_id)
    if not node:
        return None
    ep = os.getenv(node["env"], "").strip()
    return ep.rstrip("/") or None


def node_attached(stage_id: str) -> bool:
    return node_endpoint(stage_id) is not None


def nodes_status() -> dict:
    return {
        sid: {"project": n["project"], "repo": n["repo"], "attached": node_attached(sid)}
        for sid, n in RENDER_NODES.items()
    }


def endpoint() -> Optional[str]:
    return node_endpoint("motion_engine")


def gpu_attached() -> bool:
    return node_attached("motion_engine")


def output_dir() -> Path:
    return _OUTPUT_DIR


def read_generated(filename: str) -> Optional[bytes]:
    p = _OUTPUT_DIR / filename
    if not p.exists() or not p.is_file():
        return None
    return p.read_bytes()


async def generate_via_gpu(
    prompt: str,
    *,
    job_id: str,
    aspect_ratio: str = "16:9",
    duration_seconds: int = 4,
    resolution: str = "720p",
    poll_interval: float = 5.0,
    max_wait: int = 900,
) -> tuple[str, str, dict]:
    """Submit to the Open-Sora GPU node and poll until done. Returns (filename, url, meta)."""
    base = endpoint()
    if not base:
        raise MotionEngineError("OPEN_SORA_ENDPOINT is not configured — GPU node not attached")
    base = base.rstrip("/")

    async with httpx.AsyncClient(timeout=60) as client:
        try:
            r = await client.post(f"{base}/generate", json={
                "prompt": prompt,
                "resolution": resolution,
                "num_seconds": duration_seconds,
                "aspect_ratio": aspect_ratio,
            })
            r.raise_for_status()
            remote_id = r.json().get("job_id")
        except httpx.HTTPError as e:
            raise MotionEngineError(f"GPU node submit failed: {e}") from e
        if not remote_id:
            raise MotionEngineError("GPU node did not return a job_id")

        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            await asyncio.sleep(poll_interval)
            try:
                s = await client.get(f"{base}/status/{remote_id}")
                s.raise_for_status()
                data = s.json()
            except httpx.HTTPError as e:
                logger.warning("GPU node poll error for %s: %s", remote_id, e)
                continue
            status = data.get("status")
            if status == "completed":
                video_url = data.get("video_url", "")
                if not video_url:
                    raise MotionEngineError("GPU node completed without a video_url")
                if video_url.startswith("/"):
                    video_url = f"{base}{video_url}"
                dl = await client.get(video_url)
                dl.raise_for_status()
                filename = f"{job_id}.mp4"
                (_OUTPUT_DIR / filename).write_bytes(dl.content)
                return filename, f"/api/media/video/{filename}", {
                    "provider": "open-sora",
                    "endpoint": base,
                    "resolution": resolution,
                    "duration": duration_seconds,
                }
            if status == "failed":
                raise MotionEngineError(f"GPU node render failed: {data.get('error', 'unknown')}")

    raise MotionEngineError(f"GPU node timed out after {max_wait}s")


async def generate_anchors_via_gpu(
    prompt: str,
    *,
    job_id: str,
    duration_seconds: int = 4,
    poll_interval: float = 3.0,
    max_wait: int = 300,
) -> dict:
    """
    FramePack node: lock start / end frame anchors. Contract:
      POST {endpoint}/anchors {prompt, num_seconds} -> {"job_id": "..."}
      GET  {endpoint}/status/{job_id} -> {"status", "start_frame_url", "end_frame_url"}
    Returns {"start_frame_url", "end_frame_url", "provider"}.
    """
    base = node_endpoint("temporal_foundation")
    if not base:
        raise MotionEngineError("FRAMEPACK_ENDPOINT is not configured — anchor node not attached")

    async with httpx.AsyncClient(timeout=60) as client:
        try:
            r = await client.post(f"{base}/anchors", json={"prompt": prompt, "num_seconds": duration_seconds})
            r.raise_for_status()
            remote_id = r.json().get("job_id")
        except httpx.HTTPError as e:
            raise MotionEngineError(f"FramePack node submit failed: {e}") from e
        if not remote_id:
            raise MotionEngineError("FramePack node did not return a job_id")

        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            await asyncio.sleep(poll_interval)
            try:
                s = await client.get(f"{base}/status/{remote_id}")
                s.raise_for_status()
                data = s.json()
            except httpx.HTTPError as e:
                logger.warning("FramePack node poll error for %s: %s", remote_id, e)
                continue
            status = data.get("status")
            if status == "completed":
                return {
                    "start_frame_url": data.get("start_frame_url", ""),
                    "end_frame_url": data.get("end_frame_url", ""),
                    "provider": "framepack",
                }
            if status == "failed":
                raise MotionEngineError(f"FramePack anchor lock failed: {data.get('error', 'unknown')}")

    raise MotionEngineError(f"FramePack node timed out after {max_wait}s")
