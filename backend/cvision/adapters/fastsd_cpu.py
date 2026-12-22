"""FastSD CPU adapter (github.com/rupeshs/fastsdcpu, MIT).

FastSD CPU runs as its own service: `python src/app.py --api --port 8000` (see
deploy/flixsynctv/docker-compose.cvision.yml). CVision talks to its REST API:
POST /api/generate with an LCMDiffusionSetting body, GET /api/models, GET /api/info.

Model ids in CVision say which FastSD mode to use:
  lcm:<hf id>        an LCM / turbo model, e.g. lcm:stabilityai/sd-turbo (1-4 steps)
  lora:<hf id>       a normal SD 1.5 model sped up with LCM-LoRA, e.g. lora:Lykon/dreamshaper-8
  openvino:<hf id>   an OpenVINO export, e.g. openvino:rupeshs/sd-turbo-openvino (fastest on Intel/AMD CPUs)
FastSD CPU has no inpainting endpoint, so inpaint/outpaint are reported as unsupported.
"""
from __future__ import annotations

import math
import random
from typing import Dict, List, Optional

import httpx

from .. import config
from .base import (Capabilities, EngineAdapter, EngineError, GeneratedImage, GenerationRequest, b64_to_pil,
                   pil_to_b64, snap)

DEFAULT_MODEL = "lcm:stabilityai/sd-turbo"
LCM_LORA_SD15 = "latent-consistency/lcm-lora-sdv1-5"
LCM_LORA_SDXL = "latent-consistency/lcm-lora-sdxl"

# A short catalog with the licence of each suggested model, so nobody ships an output from a model whose
# licence doesn't allow it. Any other id FastSD CPU can load also works; it just has no catalog entry.
MODEL_CATALOG: Dict[str, Dict] = {
    "lcm:stabilityai/sd-turbo": {"label": "SD-Turbo (fastest test model)", "steps": 1, "guidance": 1.0, "size": 512,
                                  "licence": "Stability AI Community License (check revenue limits)",
                                  "styles": ["general"]},
    "lora:Lykon/dreamshaper-8": {"label": "DreamShaper 8 + LCM-LoRA", "steps": 4, "guidance": 1.0, "size": 512,
                                  "licence": "CreativeML OpenRAIL-M", "styles": ["photoreal", "fantasy", "cinematic"]},
    "lora:stablediffusionapi/anything-v5": {"label": "Anything V5 + LCM-LoRA (anime)", "steps": 4, "guidance": 1.0,
                                             "size": 512, "licence": "CreativeML OpenRAIL-M", "styles": ["anime", "manga"]},
    "lora:prompthero/openjourney-v4": {"label": "Openjourney v4 + LCM-LoRA (Midjourney-like look)", "steps": 4,
                                        "guidance": 1.0, "size": 512, "licence": "CreativeML OpenRAIL-M",
                                        "styles": ["illustration", "fantasy"]},
    "openvino:rupeshs/sd-turbo-openvino": {"label": "SD-Turbo OpenVINO", "steps": 1, "guidance": 1.0, "size": 512,
                                            "licence": "Stability AI Community License", "styles": ["general"]},
    "lcm:rupeshs/sdxs-512-0.9-orig-vae": {"label": "SDXS 512 (1 step)", "steps": 1, "guidance": 1.0, "size": 512,
                                           "licence": "OpenRAIL++", "styles": ["general"]},
}


def parse_model(model: Optional[str]) -> Dict:
    m = (model or DEFAULT_MODEL).strip()
    mode, _, mid = m.partition(":")
    if not mid:
        mode, mid = "lcm", m
    if mode not in ("lcm", "lora", "openvino"):
        raise EngineError(f"Unknown FastSD CPU model mode '{mode}'. Use lcm:, lora: or openvino:", "bad_model", 422)
    return {"mode": mode, "id": mid, "key": f"{mode}:{mid}"}


class FastSDCPUAdapter(EngineAdapter):
    kind = "fastsd"

    def __init__(self, name: str = "fastsd_cpu", url: Optional[str] = None, label: str = "FastSD CPU"):
        self.name, self.label = name, label
        self._url = url

    @property
    def url(self) -> str:
        return (self._url if self._url is not None else config.fastsd_url()).rstrip("/")

    def configured(self) -> bool:
        return bool(self.url)

    def capabilities(self) -> Capabilities:
        return Capabilities(text_to_image=True, image_to_image=True, variation=True, reference_edit=True,
                            multi_reference=False, inpaint=False, outpaint=False, negative_prompt=True, seed=True,
                            batch=True, model_select=True, sampler_select=False, max_side=1024, size_multiple=8,
                            max_batch=4, notes="CPU only. No inpainting in FastSD CPU's API. One reference image "
                                               "at a time (used as the image-to-image source).")

    def _client(self) -> httpx.Client:
        if not self.url:
            raise EngineError("FastSD CPU is not attached. Set FASTSD_CPU_URL.", "not_configured", 503)
        return httpx.Client(base_url=self.url, timeout=httpx.Timeout(config.request_timeout(), connect=5.0))

    def health(self) -> Dict:
        if not self.url:
            return {"ok": False, "reason": "FASTSD_CPU_URL not set"}
        try:
            with self._client() as c:
                r = c.get("/api/info")
                r.raise_for_status()
                return {"ok": True, "info": r.json()}
        except (httpx.HTTPError, EngineError) as e:
            return {"ok": False, "reason": str(e)}

    def models(self) -> List[Dict]:
        out = [{"id": k, **v, "source": "catalog"} for k, v in MODEL_CATALOG.items()]
        try:
            with self._client() as c:
                r = c.get("/api/models")
                r.raise_for_status()
                data = r.json()
            known = {o["id"] for o in out}
            for mid in data.get("lcm_models", []):
                if f"lcm:{mid}" not in known:
                    out.append({"id": f"lcm:{mid}", "label": mid, "source": "server"})
            for mid in data.get("stable_diffusion", []):
                if f"lora:{mid}" not in known:
                    out.append({"id": f"lora:{mid}", "label": f"{mid} + LCM-LoRA", "source": "server"})
            for mid in data.get("openvino_models", []):
                if f"openvino:{mid}" not in known:
                    out.append({"id": f"openvino:{mid}", "label": mid, "source": "server"})
        except (httpx.HTTPError, EngineError, ValueError):
            pass
        return out

    def build_payload(self, req: GenerationRequest) -> Dict:
        m = parse_model(req.model)
        cat = MODEL_CATALOG.get(m["key"], {})
        caps = self.capabilities()
        w = snap(req.width, caps.size_multiple, 256, caps.max_side)
        h = snap(req.height, caps.size_multiple, 256, caps.max_side)
        seed = req.seed if req.seed is not None else random.randint(0, 2**31 - 1)
        steps = max(1, min(int(req.steps or cat.get("steps", 4)), 25))
        task = "text_to_image"
        payload: Dict = {
            "prompt": req.prompt,
            "negative_prompt": req.negative_prompt or "",
            "image_width": w, "image_height": h,
            "inference_steps": steps,
            "guidance_scale": float(req.guidance if req.guidance is not None else cat.get("guidance", 1.0)),
            "number_of_images": max(1, min(int(req.batch), caps.max_batch)),
            "seed": int(seed), "use_seed": True,
            "use_safety_checker": False,   # moderation is FlixSyncTV's own system at publish time
            "use_tiny_auto_encoder": bool(req.extra.get("tiny_vae", False)),
            "use_offline_model": False,
            "use_openvino": m["mode"] == "openvino",
            "use_lcm_lora": m["mode"] == "lora",
            "lcm_model_id": m["id"] if m["mode"] == "lcm" else "stabilityai/sd-turbo",
            "openvino_lcm_model_id": m["id"] if m["mode"] == "openvino" else "rupeshs/sd-turbo-openvino",
            "lcm_lora": {"base_model_id": m["id"] if m["mode"] == "lora" else "Lykon/dreamshaper-8",
                         "lcm_lora_id": req.extra.get("lcm_lora_id") or (LCM_LORA_SDXL if "xl" in m["id"].lower()
                                                                          else LCM_LORA_SD15)},
            "token_merging": 0,
            "clip_skip": int(req.extra.get("clip_skip", 1)),
        }
        src = req.init_image if req.init_image is not None else (req.references[0] if req.references else None)
        if req.task in ("image_to_image", "variation", "reference_edit"):
            if src is None:
                raise EngineError("This task needs a source image.", "missing_image", 422)
            task = "image_to_image"
            strength = max(0.05, min(float(req.strength), 1.0))
            # turbo / LCM schedulers run steps*strength denoising steps; keep at least one
            payload["inference_steps"] = max(steps, math.ceil(1.0 / strength))
            payload["strength"] = strength
            payload["init_image"] = pil_to_b64(src.convert("RGB").resize((w, h)), "PNG")
        elif req.task != "text_to_image":
            raise EngineError(f"FastSD CPU can't do {req.task}.", "unsupported", 422)
        payload["diffusion_task"] = task
        return payload

    def generate(self, req: GenerationRequest) -> List[GeneratedImage]:
        payload = self.build_payload(req)
        with self._client() as c:
            try:
                r = c.post("/api/generate", json=payload)
                r.raise_for_status()
                data = r.json()
            except httpx.HTTPError as e:
                raise EngineError(f"FastSD CPU request failed: {e}") from e
        if data.get("error"):
            raise EngineError(f"FastSD CPU error: {data['error']}")
        imgs = data.get("images") or []
        if not imgs:
            raise EngineError("FastSD CPU returned no images")
        meta = {"engine": self.name, "model": parse_model(req.model)["key"], "engine_latency_s": data.get("latency"),
                "steps": payload["inference_steps"], "width": payload["image_width"],
                "height": payload["image_height"], "task": payload["diffusion_task"]}
        base = payload["seed"]
        # FastSD seeds a batch from one generator; the first image reproduces with the base seed + batch 1.
        return [GeneratedImage(image=b64_to_pil(b).convert("RGB"), seed=base if i == 0 else None,
                               meta={**meta, "batch_index": i, "base_seed": base}) for i, b in enumerate(imgs)]
