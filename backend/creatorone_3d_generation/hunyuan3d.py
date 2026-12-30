"""Client for Tencent Hunyuan3D-2.1's documented local HTTP API."""
from __future__ import annotations
import base64, os, time
from pathlib import Path
from typing import Any
import httpx

class Hunyuan3DClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: float = 3600):
        self.base_url = (base_url or os.environ.get("CREATORONE_HUNYUAN3D_URL", "http://127.0.0.1:8081")).rstrip("/")
        self.api_key = api_key or os.environ.get("HY3D_API_KEY", "")
        self.timeout = timeout
        if not self.api_key:
            raise RuntimeError("HY3D_API_KEY is not configured for the local Hunyuan3D service")

    def health(self) -> bool:
        r = httpx.get(self.base_url + "/health", timeout=5)
        r.raise_for_status()
        return r.json().get("status") == "healthy"

    def generate(self, image_path: str, output_path: str, options: dict[str, Any] | None = None) -> dict[str, Any]:
        image = Path(image_path).expanduser()
        if not image.is_file():
            raise FileNotFoundError(image)
        payload = {"image": base64.b64encode(image.read_bytes()).decode("ascii")}
        allowed = {"remove_background", "texture", "seed", "octree_resolution", "num_inference_steps", "guidance_scale", "num_chunks", "face_count"}
        payload.update({k: v for k, v in (options or {}).items() if k in allowed})
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=httpx.Timeout(self.timeout, connect=10)) as client:
            submitted = client.post(self.base_url + "/send", json=payload, headers=headers)
            submitted.raise_for_status()
            uid = submitted.json()["uid"]
            deadline = time.monotonic() + self.timeout
            while time.monotonic() < deadline:
                status = client.get(self.base_url + f"/status/{uid}", headers=headers)
                status.raise_for_status()
                body = status.json()
                state = body.get("status", {})
                if state.get("status") == "completed":
                    encoded = state.get("model_base64")
                    if not encoded:
                        raise RuntimeError("Hunyuan3D reported completion without model_base64")
                    target = Path(output_path).expanduser()
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(base64.b64decode(encoded, validate=True))
                    return {"provider_job_id": uid, "status": "completed", "artifacts": [{"kind": "model", "format": "glb", "path": str(target)}]}
                if state.get("status") == "error":
                    raise RuntimeError(str(state.get("error", "Hunyuan3D generation failed")))
                time.sleep(2)
        raise TimeoutError(f"Hunyuan3D job {uid} exceeded {self.timeout:g}s")
