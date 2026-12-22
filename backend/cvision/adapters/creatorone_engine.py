"""CreatorOne Image Engine adapter.

The CreatorOne Image Engine already in this repo (services/sd_image_service.py, Studio node
'image_engine') is a self-hosted Stable Diffusion server speaking the A1111 sdapi protocol
(stable-diffusion-webui, its AMD/DirectML fork, Forge, SD.Next or any compatible server, started
with --api). Your own CreatorOne image checkpoint loads into that server; CVision picks it by name
with override_settings.sd_model_checkpoint.

The same class also serves any other sdapi-compatible local model server (CVISION_EXTRA_ENGINES).
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional

import httpx
from PIL import Image, ImageOps

from .. import config
from .base import (Capabilities, EngineAdapter, EngineError, GeneratedImage, GenerationRequest, b64_to_pil,
                   pil_to_b64, snap)


class SDAPIAdapter(EngineAdapter):
    kind = "a1111"

    def __init__(self, name: str = "creatorone_image_engine", url: Optional[str] = None,
                 label: str = "CreatorOne Image Engine"):
        self.name, self.label = name, label
        self._url = url

    @property
    def url(self) -> str:
        return (self._url if self._url is not None else config.creatorone_engine_url()).rstrip("/")

    def configured(self) -> bool:
        return bool(self.url)

    def capabilities(self) -> Capabilities:
        return Capabilities(text_to_image=True, image_to_image=True, inpaint=True, outpaint=True, variation=True,
                            reference_edit=True, multi_reference=False, negative_prompt=True, seed=True, batch=True,
                            model_select=True, sampler_select=True, max_side=2048, size_multiple=8, max_batch=8,
                            notes="Runs whatever checkpoint the engine has loaded (CPU, DirectML or ROCm builds). "
                                  "One reference image at a time.")

    def _client(self) -> httpx.Client:
        if not self.url:
            raise EngineError(f"{self.label} is not attached. Set CREATORONE_IMAGE_ENGINE_URL or attach the "
                              "Image Engine node.", "not_configured", 503)
        return httpx.Client(base_url=self.url, timeout=httpx.Timeout(config.request_timeout(), connect=5.0))

    def health(self) -> Dict:
        if not self.url:
            return {"ok": False, "reason": "no endpoint set"}
        try:
            with self._client() as c:
                r = c.get("/sdapi/v1/options")
                r.raise_for_status()
                opts = r.json()
            return {"ok": True, "loaded_model": opts.get("sd_model_checkpoint")}
        except (httpx.HTTPError, EngineError, ValueError) as e:
            return {"ok": False, "reason": str(e)}

    def models(self) -> List[Dict]:
        try:
            with self._client() as c:
                r = c.get("/sdapi/v1/sd-models")
                r.raise_for_status()
                return [{"id": m.get("title") or m.get("model_name"), "label": m.get("model_name"),
                         "source": "server"} for m in r.json()]
        except (httpx.HTTPError, EngineError, ValueError):
            return []

    @staticmethod
    def outpaint_canvas(img: Image.Image, left: int, top: int, right: int, bottom: int):
        """Grow the canvas and build the mask (white = new area to paint)."""
        w, h = img.size
        canvas = Image.new("RGB", (w + left + right, h + top + bottom))
        # edge-stretch fill gives the model colours to continue from instead of black
        filled = ImageOps.pad(img.convert("RGB"), canvas.size, method=Image.BICUBIC)
        canvas.paste(filled, (0, 0))
        canvas.paste(img.convert("RGB"), (left, top))
        mask = Image.new("L", canvas.size, 255)
        mask.paste(0, (left, top, left + w, top + h))
        return canvas, mask

    def build_payload(self, req: GenerationRequest) -> Dict:
        caps = self.capabilities()
        seed = req.seed if req.seed is not None else random.randint(0, 2**31 - 1)
        p: Dict = {"prompt": req.prompt, "negative_prompt": req.negative_prompt or "",
                   "steps": max(1, min(int(req.steps or 25), 150)), "cfg_scale": float(req.guidance or 7.0),
                   "seed": int(seed), "batch_size": max(1, min(int(req.batch), caps.max_batch)), "n_iter": 1}
        if req.sampler:
            p["sampler_name"] = req.sampler
        if req.model:
            p["override_settings"] = {"sd_model_checkpoint": req.model}
            p["override_settings_restore_afterwards"] = False
        w = snap(req.width, 8, 256, caps.max_side)
        h = snap(req.height, 8, 256, caps.max_side)
        endpoint = "/sdapi/v1/txt2img"
        if req.task == "text_to_image":
            p.update(width=w, height=h)
        else:
            src = req.init_image if req.init_image is not None else (req.references[0] if req.references else None)
            if src is None:
                raise EngineError("This task needs a source image.", "missing_image", 422)
            src = src.convert("RGB")
            mask = req.mask_image
            if req.task == "outpaint":
                pad = req.extra.get("outpaint", {})
                src, mask = self.outpaint_canvas(src, int(pad.get("left", 0)), int(pad.get("top", 0)),
                                                 int(pad.get("right", 0)), int(pad.get("bottom", 0)))
                w = snap(src.width, 8, 256, caps.max_side)
                h = snap(src.height, 8, 256, caps.max_side)
            elif req.task == "inpaint" and mask is None:
                raise EngineError("Inpainting needs a mask.", "missing_mask", 422)
            else:
                w, h = (w, h) if req.extra.get("resize_source") else (snap(src.width, 8, 256, caps.max_side),
                                                                       snap(src.height, 8, 256, caps.max_side))
            endpoint = "/sdapi/v1/img2img"
            p.update(init_images=[pil_to_b64(src)], width=w, height=h,
                     denoising_strength=max(0.0, min(float(req.strength if req.task != "outpaint" else 0.95), 1.0)))
            if mask is not None:
                p.update(mask=pil_to_b64(mask.convert("L").resize(src.size)), inpainting_fill=1,
                         inpaint_full_res=False, mask_blur=8, inpainting_mask_invert=0)
        p["_endpoint"] = endpoint
        return p

    def generate(self, req: GenerationRequest) -> List[GeneratedImage]:
        payload = self.build_payload(req)
        endpoint = payload.pop("_endpoint")
        with self._client() as c:
            try:
                r = c.post(endpoint, json=payload)
                r.raise_for_status()
                data = r.json()
            except httpx.HTTPError as e:
                raise EngineError(f"{self.label} request failed: {e}") from e
        imgs = data.get("images") or []
        if not imgs:
            raise EngineError(f"{self.label} returned no images")
        seeds = []
        try:
            import json as _json
            info = _json.loads(data.get("info") or "{}")
            seeds = info.get("all_seeds") or []
        except ValueError:
            pass
        out = []
        for i, b in enumerate(imgs[: payload["batch_size"]]):
            out.append(GeneratedImage(image=b64_to_pil(b).convert("RGB"),
                                      seed=seeds[i] if i < len(seeds) else (payload["seed"] if i == 0 else None),
                                      meta={"engine": self.name, "model": req.model, "endpoint": endpoint,
                                            "steps": payload["steps"], "width": payload.get("width"),
                                            "height": payload.get("height"), "batch_index": i}))
        return out
