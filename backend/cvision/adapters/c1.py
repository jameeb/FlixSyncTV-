"""CreatorOne C1 adapter: CVision's main engine, CreatorOne's own image model (cvision/c1model).

Talks to the C1 inference service (python -m cvision.c1model.server, C1_URL). Every capability here is the
model's own: text to image, image to image, variations, inpainting, outpainting, and reference-guided
generation (the reference image is fed to the model as tokens, not pasted in).
"""
from __future__ import annotations

import os
import random
from typing import Dict, List, Optional

import httpx

from .. import config
from .base import (Capabilities, EngineAdapter, EngineError, GeneratedImage, GenerationRequest, b64_to_pil,
                   pil_to_b64)


def c1_url() -> str:
    return os.environ.get("C1_URL", "").rstrip("/")


class C1Adapter(EngineAdapter):
    name = "creatorone_c1"
    label = "CreatorOne C1 (our own model)"
    kind = "c1"

    def __init__(self, url: Optional[str] = None):
        self._url = url

    @property
    def url(self) -> str:
        return (self._url if self._url is not None else c1_url()).rstrip("/")

    def configured(self) -> bool:
        return bool(self.url)

    def capabilities(self) -> Capabilities:
        return Capabilities(text_to_image=True, image_to_image=True, inpaint=True, outpaint=True, variation=True,
                            reference_edit=True, multi_reference=False, negative_prompt=True, seed=True, batch=True,
                            model_select=True, sampler_select=False, max_side=1024, size_multiple=8, max_batch=8,
                            notes="CreatorOne's own model, trained from scratch. v0.1-v0.2 draw 128x128, v0.3 "
                                  "draws 256x256 (other sizes are resized). It only knows words and styles from its training "
                                  "data; the model card lists them.")

    def _client(self) -> httpx.Client:
        if not self.url:
            raise EngineError("The CreatorOne C1 model service isn't attached. Set C1_URL.", "not_configured", 503)
        return httpx.Client(base_url=self.url, timeout=httpx.Timeout(config.request_timeout(), connect=5.0))

    def health(self) -> Dict:
        if not self.url:
            return {"ok": False, "reason": "C1_URL not set"}
        try:
            with self._client() as c:
                r = c.get("/c1/health")
                r.raise_for_status()
                return {"ok": True, **r.json()}
        except (httpx.HTTPError, EngineError, ValueError) as e:
            return {"ok": False, "reason": str(e)}

    def models(self) -> List[Dict]:
        try:
            with self._client() as c:
                h = c.get("/c1/health").json()
            return [{"id": v, "label": f"C1 {v}" + (" (latest)" if v == h.get("latest") else ""), "source": "own"}
                    for v in reversed(h.get("versions", []))]
        except (httpx.HTTPError, EngineError, ValueError):
            return []

    def info(self, version: Optional[str] = None) -> Dict:
        with self._client() as c:
            r = c.get("/c1/info", params={"version": version} if version else None)
            r.raise_for_status()
            return r.json()

    def build_payload(self, req: GenerationRequest) -> Dict:
        from ..c1model.styles import CVISION_TO_C1
        seed = req.seed if req.seed is not None else random.randint(0, 2**31 - 1)
        p: Dict = {"prompt": req.prompt, "negative": req.negative_prompt or "", "model": req.model,
                   "n": max(1, min(int(req.batch), 8)), "steps": max(1, min(int(req.steps or 25), 200)),
                   "guidance": float(req.guidance if req.guidance is not None else 4.0), "seed": int(seed),
                   "style": CVISION_TO_C1.get(req.extra.get("cvision_style") or "none", "any"),
                   "width": req.width, "height": req.height}
        if req.extra.get("c1_style"):
            p["style"] = req.extra["c1_style"]
        src = req.init_image
        if req.task in ("image_to_image", "variation", "inpaint", "outpaint"):
            if src is None:
                raise EngineError("This task needs a source image.", "missing_image", 422)
            p["strength"] = float(req.strength) if req.task not in ("inpaint", "outpaint") else 1.0
            if req.task == "outpaint":
                from .creatorone_engine import SDAPIAdapter
                pad = req.extra.get("outpaint", {})
                src, mask = SDAPIAdapter.outpaint_canvas(src, int(pad.get("left", 0)), int(pad.get("top", 0)),
                                                         int(pad.get("right", 0)), int(pad.get("bottom", 0)))
                p["mask_b64"] = pil_to_b64(mask)
                p["width"], p["height"] = src.width, src.height
            elif req.task == "inpaint":
                if req.mask_image is None:
                    raise EngineError("Inpainting needs a mask.", "missing_mask", 422)
                p["mask_b64"] = pil_to_b64(req.mask_image.convert("L"))
            p["init_b64"] = pil_to_b64(src.convert("RGB"))
        if req.references:
            p["reference_b64"] = pil_to_b64(req.references[0].convert("RGB"))
            if req.task == "reference_edit" and src is None:
                p.pop("strength", None)     # reference tokens guide a fresh image
        return p

    def generate(self, req: GenerationRequest) -> List[GeneratedImage]:
        p = self.build_payload(req)
        with self._client() as c:
            try:
                r = c.post("/c1/generate", json=p)
                r.raise_for_status()
                data = r.json()
            except httpx.HTTPError as e:
                detail = ""
                if isinstance(e, httpx.HTTPStatusError):
                    detail = e.response.text[:300]
                raise EngineError(f"CreatorOne C1 request failed: {e} {detail}".strip()) from e
        meta = {"engine": self.name, "model": data.get("version"), "engine_latency_s": data.get("latency"),
                "native_size": data.get("native_size"), "known_words": data.get("known_words"),
                "c1_style": p["style"], "steps": p["steps"]}
        return [GeneratedImage(image=b64_to_pil(b).convert("RGB"), seed=p["seed"] if i == 0 else None,
                               meta={**meta, "batch_index": i, "base_seed": p["seed"]})
                for i, b in enumerate(data.get("images") or [])]
