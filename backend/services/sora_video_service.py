"""
Sora 2 Video Service
====================
Blocking wrapper around Emergent-hosted OpenAI Sora 2 text-to-video.

The underlying `text_to_video` call is blocking (2-5 min typical). This
helper is intended to be run inside a thread executor / background task
so the FastAPI event loop stays free.

Env: ``EMERGENT_LLM_KEY`` (already provisioned).
"""

from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from emergentintegrations.llm.openai.video_generation import OpenAIVideoGeneration

load_dotenv()

logger = logging.getLogger(__name__)

_OUTPUT_DIR = Path("/app/backend/generated_videos")
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Allow-list per Sora 2 API constraints.
ALLOWED_SIZES = ("1280x720", "1792x1024", "1024x1792", "1024x1024")
ALLOWED_DURATIONS = (4, 8, 12)


class SoraVideoError(RuntimeError):
    pass


def _api_key() -> str:
    key = os.getenv("EMERGENT_LLM_KEY")
    if not key:
        raise SoraVideoError("EMERGENT_LLM_KEY is not configured")
    return key


def _pick_size(aspect_ratio: str, requested_size: Optional[str]) -> str:
    """Map front-end aspect ratio → nearest Sora-supported size."""
    if requested_size and requested_size in ALLOWED_SIZES:
        return requested_size
    if aspect_ratio == "9:16":
        return "1024x1792"
    if aspect_ratio == "1:1":
        return "1024x1024"
    # 16:9 and everything else use 1280x720 (fastest / cheapest).
    return "1280x720"


def _pick_duration(seconds: int) -> int:
    """Snap requested duration to the nearest Sora-supported value."""
    if seconds <= 4:
        return 4
    if seconds <= 8:
        return 8
    return 12


def output_dir() -> Path:
    return _OUTPUT_DIR


def read_generated(filename: str) -> Optional[bytes]:
    p = _OUTPUT_DIR / filename
    if not p.exists() or not p.is_file():
        return None
    return p.read_bytes()


def generate_video(
    prompt: str,
    *,
    job_id: str,
    aspect_ratio: str = "16:9",
    duration_seconds: int = 4,
    size: Optional[str] = None,
    model: Literal["sora-2", "sora-2-pro"] = "sora-2",
    max_wait_time: int = 600,
) -> tuple[str, str, dict]:
    """
    Blocking call. Returns (filename, public_url, meta).
    Meant to run inside a thread executor.
    """
    if not prompt or len(prompt) < 3:
        raise SoraVideoError("Prompt is too short")

    final_size = _pick_size(aspect_ratio, size)
    final_duration = _pick_duration(duration_seconds)

    video_gen = OpenAIVideoGeneration(api_key=_api_key())
    try:
        video_bytes = video_gen.text_to_video(
            prompt=prompt,
            model=model,
            size=final_size,
            duration=final_duration,
            max_wait_time=max_wait_time,
        )
    except Exception as e:  # noqa: BLE001 — bubble a clean, printable error
        logger.exception("Sora 2 text_to_video failed")
        raise SoraVideoError(f"Sora 2 call failed: {e}") from e

    if not video_bytes:
        raise SoraVideoError("Sora 2 returned empty bytes")

    filename = f"{job_id or uuid.uuid4().hex}.mp4"
    out_path = _OUTPUT_DIR / filename
    video_gen.save_video(video_bytes, str(out_path))

    return filename, f"/api/media/video/{filename}", {
        "provider": "openai",
        "model": model,
        "size": final_size,
        "duration": final_duration,
    }
