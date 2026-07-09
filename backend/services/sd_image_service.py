"""
CreatorOne Image Engine node — self-hosted Stable Diffusion WebUI adapter.

Speaks the A1111/sdapi REST protocol (works with stable-diffusion-webui and
the AMDGPU fork). Attach via the 'image_engine' node (SD_WEBUI_ENDPOINT or
Studio → Nodes). The WebUI must be launched with --api.
"""

from __future__ import annotations

import base64
import logging

import httpx

from services import motion_engine
from services.motion_engine import MotionEngineError
from services.nano_banana_image_service import _save_image, _fetch_source_bytes

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(180.0, connect=5.0)


def _endpoint() -> str:
    base = motion_engine.node_endpoint("image_engine")
    if not base:
        raise MotionEngineError("Image Engine node not attached")
    return base


async def generate_image(
    prompt: str,
    *,
    category: str = "storyboards",
    width: int = 1024,
    height: int = 576,
    steps: int = 25,
) -> tuple[str, str, dict]:
    """txt2img on the SD node. Returns (filename, public_url, meta)."""
    base = _endpoint()
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            r = await client.post(f"{base}/sdapi/v1/txt2img", json={
                "prompt": prompt,
                "negative_prompt": "blurry, low quality, watermark, text",
                "steps": steps,
                "width": width,
                "height": height,
                "cfg_scale": 7,
            })
            r.raise_for_status()
            images = r.json().get("images", [])
        except httpx.HTTPError as e:
            raise MotionEngineError(f"Image Engine txt2img failed: {e}") from e
    if not images:
        raise MotionEngineError("Image Engine returned no images")
    img_bytes = base64.b64decode(images[0])
    filename, url = _save_image(img_bytes, "image/png", category=category)
    return filename, url, {"provider": "stable-diffusion", "endpoint": base}


async def enhance_image(
    source_url: str,
    prompt: str,
    *,
    width: int = 1920,
    height: int = 1080,
    denoising_strength: float = 0.3,
    steps: int = 25,
) -> tuple[str, str, dict]:
    """img2img enhancement pass on the SD node. Returns (filename, public_url, meta)."""
    base = _endpoint()
    src_bytes = await _fetch_source_bytes(source_url)
    src_b64 = base64.b64encode(src_bytes).decode("ascii")
    width = min(width, 2048)
    height = min(height, 2048)
    async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
        try:
            r = await client.post(f"{base}/sdapi/v1/img2img", json={
                "init_images": [src_b64],
                "prompt": prompt,
                "negative_prompt": "blurry, artifacts, watermark",
                "denoising_strength": denoising_strength,
                "steps": steps,
                "width": width,
                "height": height,
                "cfg_scale": 7,
            })
            r.raise_for_status()
            images = r.json().get("images", [])
        except httpx.HTTPError as e:
            raise MotionEngineError(f"Image Engine img2img failed: {e}") from e
    if not images:
        raise MotionEngineError("Image Engine returned no images")
    img_bytes = base64.b64decode(images[0])
    filename, url = _save_image(img_bytes, "image/png", category="enhancements")
    return filename, url, {"provider": "stable-diffusion", "endpoint": base}
