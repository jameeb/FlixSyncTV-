"""C1 inference service: CreatorOne's own image model behind a small HTTP API, for CVision.

  python -m cvision.c1model.server --models MODELS_DIR --port 8010
MODELS_DIR holds version folders plus registry.json; the registry's "latest" loads by default and any listed
version can be asked for by name. Runs on CPU by default; uses a GPU when PyTorch sees one.

API: GET /c1/info, GET /c1/health, POST /c1/generate
"""
import argparse
import base64
import io
import json
import os
import threading
import time
from typing import Dict, List, Optional

import torch
import uvicorn
from fastapi import FastAPI, HTTPException
from PIL import Image
from pydantic import BaseModel, Field

from .model import C1Model

app = FastAPI(title="CreatorOne C1 image model")
_models: Dict[str, C1Model] = {}
_lock = threading.Lock()
MODELS_DIR = os.environ.get("C1_MODELS_DIR", "")


def registry() -> Dict:
    p = os.path.join(MODELS_DIR, "registry.json")
    if not os.path.exists(p):
        raise HTTPException(503, "No C1 model versions in C1_MODELS_DIR yet")
    return json.load(open(p))


def champion() -> Optional[str]:
    """The version promoted by the self-evaluation gate (MODELS_DIR/champion.json), if any. It serves by default;
    without it the registry's "latest" does, as before."""
    p = os.path.join(MODELS_DIR, "champion.json")
    if os.path.exists(p):
        try:
            return json.load(open(p)).get("champion")
        except (OSError, ValueError):
            return None
    return None


def get_model(version: Optional[str]) -> C1Model:
    reg = registry()
    v = version or champion() or reg.get("latest")
    if v not in {x["version"] for x in reg["versions"]}:
        raise HTTPException(404, f"C1 version '{v}' is not in the registry")
    with _lock:
        if v not in _models:
            if len(_models) >= 2:
                _models.pop(next(iter(_models)))
            _models[v] = C1Model.load(os.path.join(MODELS_DIR, v))
        return _models[v]


def b64_img(s: Optional[str]) -> Optional[Image.Image]:
    if not s:
        return None
    if s.startswith("data:"):
        s = s.split(",", 1)[1]
    im = Image.open(io.BytesIO(base64.b64decode(s)))
    im.load()
    return im


def img_b64(im: Image.Image) -> str:
    buf = io.BytesIO()
    im.save(buf, "PNG")
    return base64.b64encode(buf.getvalue()).decode()


@app.get("/c1/health")
def health():
    reg = registry()
    return {"ok": True, "latest": reg.get("latest"), "champion": champion(), "versions": [v["version"] for v in reg["versions"]],
            "device": "cuda" if torch.cuda.is_available() else "cpu", "threads": torch.get_num_threads()}


@app.get("/c1/info")
def info(version: Optional[str] = None):
    m = get_model(version)
    c = m.card
    return {"version": c.get("version"), "parent": c.get("parent"), "resolution": m.res,
            "styles": m.styles, "styles_trained": c.get("styles_trained", {}),
            "styles_untrained": c.get("styles_untrained", []), "metrics": c.get("metrics"),
            "data": {k: c.get("data", {}).get(k) for k in ("images", "by_licence", "by_source", "meta_sha256")},
            "trained_from_scratch": c.get("trained_from_scratch"), "limits": c.get("limits")}


class GenIn(BaseModel):
    prompt: str = ""
    negative: str = ""
    model: Optional[str] = None
    n: int = Field(1, ge=1, le=8)
    steps: int = Field(25, ge=1, le=200)
    guidance: float = Field(4.0, ge=0.0, le=20.0)
    seed: int = 0
    style: Optional[str] = None
    init_b64: Optional[str] = None
    strength: float = Field(1.0, ge=0.0, le=1.0)
    mask_b64: Optional[str] = None
    reference_b64: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None


@app.post("/c1/generate")
def generate(req: GenIn):
    m = get_model(req.model)
    t0 = time.perf_counter()
    imgs = m.generate(req.prompt, n=req.n, steps=req.steps, guidance=req.guidance, seed=req.seed,
                      style=req.style, init=b64_img(req.init_b64), strength=req.strength,
                      mask=b64_img(req.mask_b64), reference=b64_img(req.reference_b64), negative=req.negative)
    native = time.perf_counter() - t0
    if req.width and req.height and (req.width, req.height) != (m.res, m.res):
        # the model draws its own native size (128 or 256); other sizes are resized (Lanczos) and the reply says so
        imgs = [i.resize((req.width, req.height), Image.LANCZOS) for i in imgs]
    return {"images": [img_b64(i) for i in imgs], "seeds": [req.seed] * len(imgs), "version": m.card.get("version"),
            "latency": round(native, 3), "native_size": [m.res, m.res],
            "known_words": round(m.tok.known_fraction(req.prompt), 2)}


try:    # self-evaluation API (/c1/self/*); the generator works without it
    from ..selfeval.service import router as _self_router
    app.include_router(_self_router)
except ImportError as _e:   # pragma: no cover
    print(f"C1 self-evaluation API not loaded: {_e}")


def main():
    global MODELS_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", default=MODELS_DIR)
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--host", default="0.0.0.0")
    a = ap.parse_args()
    MODELS_DIR = a.models
    os.environ["C1_MODELS_DIR"] = a.models
    uvicorn.run(app, host=a.host, port=a.port)


if __name__ == "__main__":
    main()
