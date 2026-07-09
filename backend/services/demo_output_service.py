"""
Demo Output Service
===================
Generates a placeholder demo video when no GPU/cloud inference is available.
This lets creators validate the full UX end-to-end (pipeline visualization +
playable video) in the preview environment, even without ROCm/CUDA hardware.

The demo video is a 5-second clip with the prompt overlaid on a dark
background plus a "CreatorOne v4.0 — Demo Preview" watermark, encoded as
H.264 MP4 (browser-playable via HTML5 video).

To switch off demo mode and use real generation, set environment variable
ENABLE_DEMO_OUTPUT=false (default true when no GPU is detected).
"""

import os
import uuid
import logging
from pathlib import Path
from typing import Optional

import cv2
import numpy as np

from services import nextcloud_storage

logger = logging.getLogger(__name__)

DEMO_OUTPUT_DIR = Path(os.environ.get("DEMO_OUTPUT_DIR", "/app/backend/static/demo_videos"))
DEMO_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def _wrap_text(text: str, max_chars: int = 38) -> list:
    """Naively wrap text into lines."""
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        candidate = (cur + " " + w).strip()
        if len(candidate) <= max_chars:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:6]  # cap to 6 lines


def generate_demo_video(
    prompt: str,
    fusion_id: Optional[str] = None,
    duration_seconds: int = 5,
    fps: int = 24,
    width: int = 1280,
    height: int = 720,
) -> str:
    """
    Generate a placeholder demo video and return its absolute file path.
    """
    name = fusion_id or str(uuid.uuid4())
    out_path = DEMO_OUTPUT_DIR / f"demo_{name}.mp4"

    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    writer = cv2.VideoWriter(str(out_path), fourcc, fps, (width, height))
    if not writer.isOpened():
        raise RuntimeError(f"OpenCV could not open writer for {out_path}")

    total_frames = duration_seconds * fps
    lines = _wrap_text(prompt or "CreatorOne v4.0 Demo")

    font = cv2.FONT_HERSHEY_SIMPLEX
    title = "CreatorOne v4.0 — Demo Preview"
    subtitle = "Pipeline simulated. Deploy to GPU for real video."

    for i in range(total_frames):
        t = i / max(1, total_frames - 1)
        # Animated gradient background (purple → blue)
        r = int(20 + 30 * np.sin(2 * np.pi * t))
        g = int(15 + 10 * np.cos(2 * np.pi * t))
        b = int(80 + 50 * np.sin(2 * np.pi * t + 1.0))
        frame = np.full((height, width, 3), (b, g, r), dtype=np.uint8)

        # Subtle noise grain (cosmetic — non-security RNG is intentional here)
        noise = np.random.randint(0, 15, (height, width, 1), dtype=np.uint8)  # noqa: S311
        frame = cv2.add(frame, np.repeat(noise, 3, axis=2))

        # Title
        (tw, th), _ = cv2.getTextSize(title, font, 1.2, 3)
        cv2.putText(frame, title, ((width - tw) // 2, 80), font, 1.2, (255, 255, 255), 3, cv2.LINE_AA)

        # Prompt lines
        y = 200
        for line in lines:
            (lw, lh), _ = cv2.getTextSize(line, font, 1.0, 2)
            cv2.putText(frame, line, ((width - lw) // 2, y), font, 1.0, (200, 220, 255), 2, cv2.LINE_AA)
            y += int(lh * 2.0)

        # Progress bar
        bar_w = int((width - 200) * t)
        cv2.rectangle(frame, (100, height - 110), (width - 100, height - 80), (60, 60, 80), 2)
        cv2.rectangle(frame, (100, height - 110), (100 + bar_w, height - 80), (180, 130, 255), -1)

        # Subtitle
        (sw, sh), _ = cv2.getTextSize(subtitle, font, 0.7, 1)
        cv2.putText(frame, subtitle, ((width - sw) // 2, height - 40), font, 0.7, (180, 180, 200), 1, cv2.LINE_AA)

        writer.write(frame)

    writer.release()
    logger.info(f"Demo video generated: {out_path} ({total_frames} frames @ {fps} fps)")
    nextcloud_storage.archive("renders", out_path)
    return str(out_path)


def is_demo_mode_enabled() -> bool:
    """Return True if demo mode should be used (default: when no GPU)."""
    explicit = os.environ.get("ENABLE_DEMO_OUTPUT")
    if explicit is not None:
        return explicit.lower() in ("1", "true", "yes", "on")
    # Auto: enable when no CUDA/ROCm GPU available
    try:
        import torch  # type: ignore
        return not torch.cuda.is_available()
    except Exception:
        return True
