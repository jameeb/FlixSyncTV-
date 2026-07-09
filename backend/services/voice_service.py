"""
CreatorOne Voice Node — self-hosted TTS adapter.

Attach via the 'voice_node' service (VOICE_NODE_ENDPOINT env var or
Studio → Nodes). Works with any OSS TTS server that speaks either of:

  A. Coqui XTTS style     POST /api/tts        {text, voice, language}  -> audio bytes
  B. Async job style      POST /synthesize     {text, voice, language}  -> {"job_id"}
                          GET  /status/{id}                              -> {"status": ..., "audio_url"}

The adapter tries (A) first (fastest, most common), falls back to (B) for
larger open-source stacks like OmniVoice.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path
from typing import Optional

import httpx

from services import motion_engine
from services.motion_engine import MotionEngineError

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(120.0, connect=5.0)
_OUTPUT_DIR = Path("/app/backend/generated_audio")
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def output_dir() -> Path:
    return _OUTPUT_DIR


def _endpoint() -> str:
    base = motion_engine.node_endpoint("voice_node")
    if not base:
        raise MotionEngineError("Voice Node not attached")
    return base


def _save_audio(data: bytes, ext: str = "wav") -> tuple[str, str]:
    fname = f"voice_{uuid.uuid4().hex[:12]}.{ext}"
    (_OUTPUT_DIR / fname).write_bytes(data)
    return fname, f"/api/media/generated-audio/{fname}"


async def synthesize(
    text: str,
    *,
    voice: str = "default",
    language: str = "en",
    max_wait: int = 120,
    poll_interval: float = 2.0,
) -> tuple[str, str, dict]:
    """Synthesize speech via the attached voice node.

    Returns (filename, public_url, meta). Raises MotionEngineError on failure.
    """
    base = _endpoint()
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        # Try Path A — synchronous /api/tts (Coqui XTTS style)
        try:
            r = await client.post(
                f"{base}/api/tts",
                json={"text": text, "voice": voice, "language": language},
            )
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("audio/"):
                fname, url = _save_audio(r.content)
                return fname, url, {"engine": "voice_node", "mode": "sync", "voice": voice, "language": language}
        except httpx.HTTPError as e:
            logger.info("Voice Node /api/tts unavailable, trying async path: %s", e)

        # Path B — async /synthesize + poll /status/{id}
        try:
            r = await client.post(
                f"{base}/synthesize",
                json={"text": text, "voice": voice, "language": language},
            )
            r.raise_for_status()
            job_id = r.json().get("job_id")
            if not job_id:
                raise MotionEngineError("Voice Node /synthesize returned no job_id")

            elapsed = 0.0
            while elapsed < max_wait:
                await asyncio.sleep(poll_interval)
                elapsed += poll_interval
                s = await client.get(f"{base}/status/{job_id}")
                s.raise_for_status()
                payload = s.json()
                status = payload.get("status")
                if status == "completed":
                    audio_url = payload.get("audio_url")
                    if not audio_url:
                        raise MotionEngineError("Voice Node reported completed but no audio_url")
                    a = await client.get(audio_url if audio_url.startswith("http") else f"{base}{audio_url}")
                    a.raise_for_status()
                    fname, url = _save_audio(a.content)
                    return fname, url, {
                        "engine": "voice_node", "mode": "async", "voice": voice, "language": language,
                        "job_id": job_id,
                    }
                if status == "failed":
                    raise MotionEngineError(f"Voice Node reported failed: {payload.get('error', 'unknown')}")
            raise MotionEngineError(f"Voice Node timed out after {max_wait}s")
        except httpx.HTTPError as e:
            raise MotionEngineError(f"Voice Node unreachable: {e}") from e


async def health() -> Optional[bool]:
    """Return True/False/None (None = node not attached)."""
    if not motion_engine.node_attached("voice_node"):
        return None
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(4.0)) as client:
            r = await client.get(f"{_endpoint()}/health")
            return r.status_code == 200
    except (httpx.HTTPError, MotionEngineError):
        return False
