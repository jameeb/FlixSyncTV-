"""
Nano Banana Image Service
=========================
Thin wrapper around the Emergent-hosted Gemini 3.1 Flash Image Preview
model (a.k.a. "Nano Banana"). Two capabilities:

* Text → image  (used by PictureBoardus storyboard frames)
* Image + text → image  (used by the Enhancement System upscaler / finisher)

Generated PNGs are written under ``/app/backend/generated_images/`` and
exposed at ``/api/media/generated/{filename}`` via ``server.py``.

Env: ``EMERGENT_LLM_KEY`` (already provisioned).
"""

from __future__ import annotations

import base64
import io
import logging
import os
import uuid
from pathlib import Path
from typing import Optional, Tuple

import httpx
from dotenv import load_dotenv
try:  # a hosted service; the self-hosted site runs without it, and its pages must still load and use the site's own Image Engine node
    from emergentintegrations.llm.chat import LlmChat, UserMessage, ImageContent
except ImportError:
    LlmChat = UserMessage = ImageContent = None

from services import nextcloud_storage

load_dotenv()

logger = logging.getLogger(__name__)

MODEL_PROVIDER = "gemini"
MODEL_ID = "gemini-3.1-flash-image-preview"

_OUTPUT_DIR = Path("/app/backend/generated_images")
_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# HTTP client for downloading remote source images (Enhancement input URLs).
_HTTP_TIMEOUT = 20.0


class NanoBananaError(RuntimeError):
    """Raised when the underlying image API call fails."""


def _api_key() -> str:
    if LlmChat is None:
        raise NanoBananaError("No image engine: attach an Image Engine node (SD_WEBUI_ENDPOINT)")
    key = os.getenv("EMERGENT_LLM_KEY")
    if not key:
        raise NanoBananaError("EMERGENT_LLM_KEY is not configured")
    return key


def _new_chat(session_id: str, system_message: str):
    # A fresh LlmChat per call — per playbook guidance.
    return (
        LlmChat(api_key=_api_key(), session_id=session_id, system_message=system_message)
        .with_model(MODEL_PROVIDER, MODEL_ID)
        .with_params(modalities=["image", "text"])
    )


def _ext_from_mime(mime: str) -> str:
    return {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/webp": ".webp",
    }.get((mime or "").lower(), ".png")


def _save_image(img_bytes: bytes, mime: str, filename: Optional[str] = None, category: str = "images") -> Tuple[str, str]:
    """Save bytes with correct extension and return (filename, public_url)."""
    ext = _ext_from_mime(mime)
    filename = filename or f"{uuid.uuid4().hex}{ext}"
    out = _OUTPUT_DIR / filename
    out.write_bytes(img_bytes)
    nextcloud_storage.archive(category, out)
    public_url = f"/api/media/generated/{filename}"
    return filename, public_url


async def _fetch_source_bytes(source_url: str) -> bytes:
    """Fetch a source image (data URL, local file, or remote http URL)."""
    if source_url.startswith("data:"):
        _, _, b64 = source_url.partition(",")
        return base64.b64decode(b64)

    if source_url.startswith("/api/media/generated/"):
        local = _OUTPUT_DIR / Path(source_url).name
        if local.exists():
            return local.read_bytes()

    async with httpx.AsyncClient(timeout=_HTTP_TIMEOUT, follow_redirects=True) as client:
        r = await client.get(source_url)
        r.raise_for_status()
        return r.content


# ─────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────

async def generate_from_prompt(
    prompt: str,
    *,
    session_id: Optional[str] = None,
    system_message: str = "You are a professional cinematographer and storyboard artist.",
) -> Tuple[str, str, dict]:
    """
    Text → image. Returns (filename, public_url, meta).
    """
    if not prompt or len(prompt) < 3:
        raise NanoBananaError("Prompt is too short")

    sid = session_id or f"pb-{uuid.uuid4().hex[:8]}"
    chat = _new_chat(sid, system_message)

    try:
        text, images = await chat.send_message_multimodal_response(UserMessage(text=prompt))
    except Exception as e:  # noqa: BLE001 — bubble a clean error to the API caller.
        logger.exception("Nano Banana text-to-image failed")
        raise NanoBananaError(f"Image generation failed: {e}") from e

    if not images:
        raise NanoBananaError("Model returned no images")

    img = images[0]
    img_bytes = base64.b64decode(img["data"])
    filename, url = _save_image(img_bytes, img.get("mime_type", ""), category="storyboards")
    return filename, url, {"provider": MODEL_PROVIDER, "model": MODEL_ID, "text": text or "", "mime": img.get("mime_type")}


async def edit_image(
    source_url: str,
    prompt: str,
    *,
    session_id: Optional[str] = None,
    system_message: str = "You are a cinema-grade image enhancer.",
) -> Tuple[str, str, dict]:
    """
    Image + text → image (upscale / finish / restyle).
    Returns (filename, public_url, meta).
    """
    if not prompt or len(prompt) < 3:
        raise NanoBananaError("Prompt is too short")

    src_bytes = await _fetch_source_bytes(source_url)
    src_b64 = base64.b64encode(src_bytes).decode("ascii")

    sid = session_id or f"enh-{uuid.uuid4().hex[:8]}"
    chat = _new_chat(sid, system_message)

    try:
        text, images = await chat.send_message_multimodal_response(
            UserMessage(text=prompt, file_contents=[ImageContent(src_b64)])
        )
    except Exception as e:  # noqa: BLE001
        logger.exception("Nano Banana image-to-image failed")
        raise NanoBananaError(f"Image edit failed: {e}") from e

    if not images:
        raise NanoBananaError("Model returned no images")

    img = images[0]
    img_bytes = base64.b64decode(img["data"])
    filename, url = _save_image(img_bytes, img.get("mime_type", ""), category="enhancements")
    return filename, url, {"provider": MODEL_PROVIDER, "model": MODEL_ID, "text": text or "", "mime": img.get("mime_type")}


def read_generated(filename: str) -> Optional[bytes]:
    """Utility used by the /api/media/generated/{filename} endpoint."""
    path = _OUTPUT_DIR / filename
    if not path.exists() or not path.is_file():
        return None
    return path.read_bytes()


def output_dir() -> Path:
    return _OUTPUT_DIR
