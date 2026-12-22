"""CVision settings, all from environment variables so Coolify / docker-compose can set them."""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Dict, List


def storage_root() -> Path:
    root = Path(os.environ.get("CVISION_STORAGE_DIR")
                or os.path.join(os.environ.get("STUDIO_MEDIA_ROOT", "/tmp/creatorone_studio_media"), "cvision"))
    root.mkdir(parents=True, exist_ok=True)
    return root


def fastsd_url() -> str:
    """FastSD CPU API server (python src/app.py --api). Empty = not attached."""
    return os.environ.get("FASTSD_CPU_URL", "").rstrip("/")


def creatorone_engine_url() -> str:
    """CreatorOne Image Engine (A1111 sdapi protocol). Falls back to the Studio node registry."""
    url = os.environ.get("CREATORONE_IMAGE_ENGINE_URL", "").rstrip("/")
    if url:
        return url
    try:
        from services import motion_engine  # existing node registry (SD_WEBUI_ENDPOINT / Studio -> Nodes)
        return (motion_engine.node_endpoint("image_engine") or "").rstrip("/")
    except Exception:
        return ""


def extra_engines() -> List[Dict]:
    """More local engines: CVISION_EXTRA_ENGINES='[{"name":"anime-xl","kind":"a1111","url":"http://..."}]'.
    kind is a1111 (any sdapi-compatible server) or fastsd (another FastSD CPU server)."""
    raw = os.environ.get("CVISION_EXTRA_ENGINES", "").strip()
    if not raw:
        return []
    try:
        items = json.loads(raw)
    except json.JSONDecodeError:
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        if isinstance(it, dict) and it.get("name") and it.get("url") and it.get("kind") in ("a1111", "fastsd"):
            out.append({"name": str(it["name"]), "kind": it["kind"], "url": str(it["url"]).rstrip("/"),
                        "label": str(it.get("label") or it["name"])})
    return out


def default_engine() -> str:
    return os.environ.get("CVISION_DEFAULT_ENGINE", "creatorone_c1")


def worker_count() -> int:
    try:
        return max(1, min(8, int(os.environ.get("CVISION_WORKERS", "1"))))
    except ValueError:
        return 1


def request_timeout() -> float:
    try:
        return float(os.environ.get("CVISION_ENGINE_TIMEOUT", "900"))
    except ValueError:
        return 900.0


MAX_BATCH = 8
MAX_SIDE = 2048
MIN_SIDE = 256
