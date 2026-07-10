"""
CreatorOne v4.0 — Subsystem Node Registry & Adapters
====================================================
CreatorOne directs; subsystems execute. Every pipeline stage is a swappable
open-source node. Attach a self-hosted inference endpoint per stage (env var
or runtime override via /api/director/nodes) and that stage goes live;
unattached stages run in simulation mode.

Node contracts:
* Motion Engine (video): POST {ep}/generate {prompt, resolution, num_seconds, aspect_ratio}
    -> {"job_id"}; GET {ep}/status/{id} -> {"status", "video_url"}
* All other stages:      POST {ep}/execute {stage, prompt, num_seconds}
    -> {"job_id"}; GET {ep}/status/{id} -> {"status", "output": {...}}

Deployable wrapper servers live in /app/gpu_nodes/. Nothing ties to any vendor.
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

from services import nextcloud_storage

load_dotenv()

logger = logging.getLogger(__name__)

_OUTPUT_DIR = Path("/app/backend/generated_videos")
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# CreatorOne v4.0 Internal Routing Architecture — display pipeline.
PIPELINE_STAGES = [
    {"id": "script_intelligence", "name": "Script Intelligence", "detail": "Prompt intelligence + NUMINA reasoning → scene graph"},
    {"id": "temporal_foundation", "name": "Temporal Foundation", "detail": "FramePack — start / end frame anchors locked"},
    {"id": "first_frame_lock", "name": "First Frame Lock", "detail": "FFGO · MagiHuman · Lynx — pose, identity, composition locked"},
    {"id": "shot_planning", "name": "Shot Planning", "detail": "MultiShotMaster — multi-shot plan generated"},
    {"id": "timeline_control", "name": "Timeline Control", "detail": "RealisMotion — keyframes · pacing · transitions"},
    {"id": "world_build", "name": "World Build", "detail": "Blender · BlenderGPT — geometry + physical realism"},
    {"id": "motion_engine", "name": "Motion Engine", "detail": "Open-Sora · UniAnimate · Mocha · FastVideo execution"},
    {"id": "facial_intelligence", "name": "Facial Intelligence", "detail": "Ovi → EmotionSync → OmniVoice → SyncMaster → Lynx"},
    {"id": "score_mix", "name": "Score & Mix", "detail": "HeartLib — score composed · dialogue-priority mix"},
    {"id": "continuity_output", "name": "Continuity & Output", "detail": "SkyReels · LongLive → Encoder / OpenXR"},
]

# Swappable open-source nodes, keyed by the pipeline stage they serve.
RENDER_NODES = {
    "script_intelligence": {
        "env": "SCRIPT_INTEL_ENDPOINT",
        "projects": [
            {"name": "GPUStack", "repo": "https://github.com/gpustack/gpustack"},
            {"name": "awesome-claude-prompts", "repo": "https://github.com/langgptai/awesome-claude-prompts"},
            {"name": "NUMINA", "repo": ""},
        ],
    },
    "temporal_foundation": {
        "env": "FRAMEPACK_ENDPOINT",
        "projects": [
            {"name": "FramePack", "repo": "https://github.com/lllyasviel/FramePack"},
        ],
    },
    "first_frame_lock": {
        "env": "FFGO_ENDPOINT",
        "projects": [
            {"name": "FFGO Video Customization", "repo": "https://github.com/zli12321/FFGO-Video-Customization"},
            {"name": "MagiHuman", "repo": "https://github.com/GAIR-NLP/daVinci-MagiHuman"},
            {"name": "Lynx", "repo": "https://github.com/bytedance/lynx"},
        ],
    },
    "shot_planning": {
        "env": "MULTISHOT_ENDPOINT",
        "projects": [
            {"name": "MultiShotMaster", "repo": "https://github.com/KlingAIResearch/MultiShotMaster"},
        ],
    },
    "timeline_control": {
        "env": "REALISMOTION_ENDPOINT",
        "projects": [
            {"name": "RealisMotion", "repo": "https://github.com/JingyunLiang/RealisMotion"},
        ],
    },
    "world_build": {
        "env": "WORLD_BUILD_ENDPOINT",
        "projects": [
            {"name": "Blender", "repo": "https://www.blender.org"},
            {"name": "BlenderGPT", "repo": "https://github.com/gd3kr/BlenderGPT"},
            {"name": "Physical Modeling", "repo": "https://github.com/AllenDowney/PhysicalModelingInMatlab"},
        ],
    },
    "motion_engine": {
        "env": "OPEN_SORA_ENDPOINT",
        "projects": [
            {"name": "Open-Sora", "repo": "https://github.com/hpcaitech/Open-Sora"},
            {"name": "UniAnimate", "repo": "https://github.com/ali-vilab/UniAnimate"},
            {"name": "Mocha", "repo": "https://github.com/mochajs/mocha"},
            {"name": "FastVideo", "repo": "https://github.com/hao-ai-lab/FastVideo"},
        ],
    },
    "facial_intelligence": {
        "env": "FACIAL_STACK_ENDPOINT",
        "projects": [
            {"name": "Ovi", "repo": "https://github.com/character-ai/Ovi"},
            {"name": "EmotionSync", "repo": "https://github.com/PranaliSawant1211/Mood-SYNC-AI-driven-emotion-based-playlist"},
            {"name": "OmniVoice", "repo": "https://github.com/k2-fsa/OmniVoice"},
            {"name": "SyncMaster", "repo": "https://github.com/MTSWebServices/syncmaster"},
        ],
    },
    "score_mix": {
        "env": "HEARTLIB_ENDPOINT",
        "projects": [
            {"name": "HeartLib", "repo": "https://github.com/HeartMuLa/heartlib"},
        ],
    },
    "continuity_output": {
        "env": "CONTINUITY_ENDPOINT",
        "projects": [
            {"name": "SkyReels-V2", "repo": "https://github.com/SkyworkAI/SkyReels-V2"},
            {"name": "LongLive", "repo": "https://github.com/NVlabs/LongLive"},
            {"name": "OpenXR SDK", "repo": "https://github.com/KhronosGroup/OpenXR-SDK"},
        ],
    },
    "image_engine": {
        "env": "SD_WEBUI_ENDPOINT",
        "projects": [
            {"name": "SD WebUI (AMDGPU)", "repo": "https://github.com/lshqqytiger/stable-diffusion-webui-amdgpu"},
            {"name": "SD WebUI (A1111)", "repo": "https://github.com/AUTOMATIC1111/stable-diffusion-webui"},
        ],
    },
    "preview_renderer": {
        "env": "PREVIEW_RENDERER_ENDPOINT",
        "projects": [
            {"name": "renderling", "repo": "https://github.com/schell/renderling"},
            {"name": "wgpu", "repo": "https://github.com/gfx-rs/wgpu"},
        ],
    },
    "functions_node": {
        "env": "FUNCTIONS_ENDPOINT",
        "projects": [
            {"name": "cloud (WASM)", "repo": "https://github.com/lambdachad/cloud"},
            {"name": "Wasmer", "repo": "https://github.com/wasmerio/wasmer"},
        ],
    },
    "voice_node": {
        "env": "VOICE_NODE_ENDPOINT",
        "projects": [
            {"name": "OmniVoice", "repo": "https://github.com/k2-fsa/OmniVoice"},
            {"name": "Coqui XTTS", "repo": "https://github.com/coqui-ai/TTS"},
            {"name": "Piper", "repo": "https://github.com/rhasspy/piper"},
        ],
    },
    "data_layer": {
        "env": "DATA_LAYER_ENDPOINT",
        "projects": [
            {"name": "service-engine", "repo": "https://github.com/sudowing/service-engine"},
            {"name": "PostgreSQL", "repo": "https://www.postgresql.org"},
        ],
    },
}

# Service nodes: not pipeline stages, but attachable engines shown in the Nodes panel.
SERVICE_NODES = [
    {"id": "image_engine", "name": "Image Engine", "detail": "Stable Diffusion — storyboard & enhancement frames"},
    {"id": "preview_renderer", "name": "Preview Renderer", "detail": "renderling · wgpu — real-time WebGPU PBR scene preview"},
    {"id": "functions_node", "name": "Functions Node", "detail": "Wasmer WASM — self-hosted serverless post-processing & plugins"},
    {"id": "voice_node", "name": "Voice Node", "detail": "OmniVoice · Coqui XTTS · Piper — self-hosted TTS & voice cloning"},
    {"id": "data_layer", "name": "Data Layer", "detail": "service-engine — auto-provisioned REST/GraphQL/gRPC over your own DB"},
]

# Runtime overrides (set via /api/director/nodes, persisted in Mongo).
_runtime_overrides: dict[str, str] = {}


class MotionEngineError(RuntimeError):
    pass


def set_runtime_endpoint(stage_id: str, url: str) -> None:
    _runtime_overrides[stage_id] = (url or "").strip().rstrip("/")


def node_endpoint(stage_id: str) -> Optional[str]:
    node = RENDER_NODES.get(stage_id)
    if not node:
        return None
    override = _runtime_overrides.get(stage_id)
    if override:
        return override
    ep = os.getenv(node["env"], "").strip().rstrip("/")
    return ep or None


def node_attached(stage_id: str) -> bool:
    return node_endpoint(stage_id) is not None


def nodes_status() -> dict:
    return {
        sid: {
            "projects": n["projects"],
            "env": n["env"],
            "endpoint": node_endpoint(sid) or "",
            "attached": node_attached(sid),
        }
        for sid, n in RENDER_NODES.items()
    }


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
    """Submit to the Motion Engine node and poll until done. Returns (filename, url, meta)."""
    base = node_endpoint("motion_engine")
    if not base:
        raise MotionEngineError("Motion Engine node not attached (OPEN_SORA_ENDPOINT / runtime override missing)")

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=5.0)) as client:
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
            raise MotionEngineError(f"Motion Engine node submit failed: {e}") from e
        if not remote_id:
            raise MotionEngineError("Motion Engine node did not return a job_id")

        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            await asyncio.sleep(poll_interval)
            try:
                s = await client.get(f"{base}/status/{remote_id}")
                s.raise_for_status()
                data = s.json()
            except httpx.HTTPError as e:
                logger.warning("Motion Engine node poll error for %s: %s", remote_id, e)
                continue
            status = data.get("status")
            if status == "completed":
                video_url = data.get("video_url", "")
                if not video_url:
                    raise MotionEngineError("Motion Engine node completed without a video_url")
                if video_url.startswith("/"):
                    video_url = f"{base}{video_url}"
                dl = await client.get(video_url)
                dl.raise_for_status()
                filename = f"{job_id}.mp4"
                (_OUTPUT_DIR / filename).write_bytes(dl.content)
                nextcloud_storage.archive("renders", _OUTPUT_DIR / filename)
                return filename, f"/api/media/video/{filename}", {
                    "provider": "open-sora",
                    "endpoint": base,
                    "resolution": resolution,
                    "duration": duration_seconds,
                }
            if status == "failed":
                raise MotionEngineError(f"Motion Engine render failed: {data.get('error', 'unknown')}")

    raise MotionEngineError(f"Motion Engine node timed out after {max_wait}s")


async def execute_stage_via_node(
    stage_id: str,
    prompt: str,
    *,
    job_id: str,
    duration_seconds: int = 4,
    poll_interval: float = 3.0,
    max_wait: int = 300,
) -> dict:
    """Generic subsystem execution. Returns the node's output dict."""
    base = node_endpoint(stage_id)
    if not base:
        raise MotionEngineError(f"No node attached for stage '{stage_id}'")

    async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=5.0)) as client:
        try:
            r = await client.post(f"{base}/execute", json={
                "stage": stage_id,
                "prompt": prompt,
                "num_seconds": duration_seconds,
            })
            r.raise_for_status()
            remote_id = r.json().get("job_id")
        except httpx.HTTPError as e:
            raise MotionEngineError(f"Node submit failed for '{stage_id}': {e}") from e
        if not remote_id:
            raise MotionEngineError(f"Node for '{stage_id}' did not return a job_id")

        deadline = time.monotonic() + max_wait
        while time.monotonic() < deadline:
            await asyncio.sleep(poll_interval)
            try:
                s = await client.get(f"{base}/status/{remote_id}")
                s.raise_for_status()
                data = s.json()
            except httpx.HTTPError as e:
                logger.warning("Node poll error for %s/%s: %s", stage_id, remote_id, e)
                continue
            status = data.get("status")
            if status == "completed":
                return {**(data.get("output") or {}), "provider": stage_id, "endpoint": base}
            if status == "failed":
                raise MotionEngineError(f"Stage '{stage_id}' failed on node: {data.get('error', 'unknown')}")

    raise MotionEngineError(f"Node for '{stage_id}' timed out after {max_wait}s")


async def script_intelligence_via_node(
    prompt: str,
    *,
    system_message: str = "You are CreatorOne's Script Intelligence subsystem.",
    max_tokens: int = 1200,
) -> str:
    """
    Run script reasoning on a self-hosted OpenAI-compatible LLM node (GPUStack).
    Model: SCRIPT_INTEL_MODEL env, else first model reported by {ep}/v1/models.
    Auth: optional Bearer SCRIPT_INTEL_API_KEY.
    """
    base = node_endpoint("script_intelligence")
    if not base:
        raise MotionEngineError("Script Intelligence node not attached")
    headers = {}
    api_key = os.getenv("SCRIPT_INTEL_API_KEY", "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    async with httpx.AsyncClient(timeout=httpx.Timeout(90.0, connect=5.0), headers=headers) as client:
        model = os.getenv("SCRIPT_INTEL_MODEL", "").strip()
        if not model:
            try:
                r = await client.get(f"{base}/v1/models")
                r.raise_for_status()
                models = r.json().get("data", [])
                model = models[0]["id"] if models else ""
            except httpx.HTTPError as e:
                raise MotionEngineError(f"Script Intelligence node model discovery failed: {e}") from e
        if not model:
            raise MotionEngineError("Script Intelligence node reports no served models")

        try:
            r = await client.post(f"{base}/v1/chat/completions", json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_message},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": max_tokens,
                "temperature": 0.4,
            })
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"]
        except (httpx.HTTPError, KeyError, IndexError) as e:
            raise MotionEngineError(f"Script Intelligence node inference failed: {e}") from e
