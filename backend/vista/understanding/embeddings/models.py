"""
Lazy model registry. Each model loads on first use and can be released, so the whole
toolset never has to sit in RAM at once (the original loaded LaViLa, ViCLIP, RT-DETR,
CLIP and DINOv2-g together on a 24 GB GPU).

All models run on CPU in FP32; with cfg.int8, Linear layers get dynamic INT8
quantization (torch.ao.quantization.quantize_dynamic) where it is known to work.
"""

import gc
import threading
from typing import Dict, List, Optional

import numpy as np
import torch

from vista.understanding.configuration.config import Config, resolve_device

from . import builtin

_LOCK = threading.Lock()
_CACHE: Dict[str, object] = {}


def _q(model, cfg: Config):
    if cfg.int8 and resolve_device(cfg) == "cpu":
        try:
            return torch.ao.quantization.quantize_dynamic(model, {torch.nn.Linear}, dtype=torch.qint8)
        except Exception:
            return model  # FP32 fallback
    return model


def on_disk(name: str, cfg: Config) -> bool:
    """Is the full model here already? Without allow_download a missing one is replaced by a built-in part, never fetched."""
    if cfg.allow_download:
        return True
    if name == "detector":
        import glob, os
        return bool(glob.glob(os.path.join(torch.hub.get_dir(), "checkpoints", "fasterrcnn_mobilenet_v3_large_fpn*")))
    from huggingface_hub import try_to_load_from_cache
    repo = getattr(cfg.models, name)
    return any(isinstance(try_to_load_from_cache(repo, f), str) for f in ("model.safetensors", "pytorch_model.bin"))


def status(cfg: Config) -> Dict[str, str]:
    part = {"clip": "missing: required", "dino": "built-in (colours + CLIP)", "text": "built-in (CLIP text)", "captioner": "built-in (CLIP word lists)",
            "vqa": "not available", "detector": "built-in (OpenCV faces; people only)", "llm": "not available"}
    return {n: getattr(cfg.models, n) if on_disk(n, cfg) else alt for n, alt in part.items()}


def get(name: str, cfg: Config):
    with _LOCK:
        if name not in _CACHE:
            _CACHE[name] = _LOADERS[name](cfg)
        return _CACHE[name]


def release(*names: str):
    with _LOCK:
        for n in names or list(_CACHE):
            _CACHE.pop(n, None)
    gc.collect()


def loaded() -> List[str]:
    return list(_CACHE)


def _clip(cfg):
    from transformers import CLIPModel, CLIPProcessor
    m = CLIPModel.from_pretrained(cfg.models.clip).eval()
    return {"model": m, "proc": CLIPProcessor.from_pretrained(cfg.models.clip)}


def _dino(cfg):
    from transformers import AutoImageProcessor, AutoModel
    return {"model": AutoModel.from_pretrained(cfg.models.dino).eval(), "proc": AutoImageProcessor.from_pretrained(cfg.models.dino)}


def _text(cfg):
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(cfg.models.text, device="cpu")


def _captioner(cfg):
    from transformers import BlipForConditionalGeneration, BlipProcessor
    m = BlipForConditionalGeneration.from_pretrained(cfg.models.captioner).eval()
    return {"model": _q(m, cfg), "proc": BlipProcessor.from_pretrained(cfg.models.captioner)}


def _vqa(cfg):
    from transformers import BlipForQuestionAnswering, BlipProcessor
    m = BlipForQuestionAnswering.from_pretrained(cfg.models.vqa).eval()
    return {"model": _q(m, cfg), "proc": BlipProcessor.from_pretrained(cfg.models.vqa)}


def _detector(cfg):
    import torchvision
    from torchvision.models.detection import FasterRCNN_MobileNet_V3_Large_FPN_Weights as W
    m = torchvision.models.detection.fasterrcnn_mobilenet_v3_large_fpn(weights=W.DEFAULT, box_score_thresh=cfg.detect_min_score).eval()
    return {"model": m, "categories": W.DEFAULT.meta["categories"]}


_LOADERS = {"clip": _clip, "dino": _dino, "text": _text, "captioner": _captioner, "vqa": _vqa, "detector": _detector}


def _arr(x) -> np.ndarray:
    """Newer transformers wrap the vector in an output object; older ones return it bare."""
    return (x if isinstance(x, torch.Tensor) else x.pooler_output).numpy()


def _norm(x: np.ndarray) -> np.ndarray:
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-9, None)


@torch.no_grad()
def clip_images(images: List[np.ndarray], cfg: Config) -> np.ndarray:
    c = get("clip", cfg)
    out = []
    for i in range(0, len(images), cfg.batch_size):
        inp = c["proc"](images=list(images[i:i + cfg.batch_size]), return_tensors="pt")
        out.append(_arr(c["model"].get_image_features(**inp)))
    return _norm(np.concatenate(out)) if out else np.zeros((0, 512), np.float32)


@torch.no_grad()
def clip_texts(texts: List[str], cfg: Config) -> np.ndarray:
    c = get("clip", cfg)
    inp = c["proc"](text=list(texts), return_tensors="pt", padding=True, truncation=True)
    return _norm(_arr(c["model"].get_text_features(**inp)))


@torch.no_grad()
def dino_images(images: List[np.ndarray], cfg: Config) -> np.ndarray:
    if not on_disk("dino", cfg):
        return builtin.look(images, clip_images(images, cfg)) if images else np.zeros((0, 704), np.float32)
    d = get("dino", cfg)
    out = []
    for i in range(0, len(images), cfg.batch_size):
        inp = d["proc"](images=list(images[i:i + cfg.batch_size]), return_tensors="pt")
        out.append(d["model"](**inp).pooler_output.numpy())
    return _norm(np.concatenate(out)) if out else np.zeros((0, 384), np.float32)


def text_embed(texts: List[str], cfg: Config) -> np.ndarray:
    if not on_disk("text", cfg):
        return np.concatenate([clip_texts([t or "nothing" for t in texts[i:i + 32]], cfg) for i in range(0, len(texts), 32)]) if texts else np.zeros((0, 512), np.float32)
    return np.asarray(get("text", cfg).encode(list(texts), batch_size=32, normalize_embeddings=True, show_progress_bar=False))


@torch.no_grad()
def caption(images: List[np.ndarray], cfg: Config, prompt: Optional[str] = None) -> List[str]:
    if not images:
        return []
    if not on_disk("captioner", cfg):
        return builtin.caption(images, cfg, clip_images, clip_texts, prompt)
    c = get("captioner", cfg)
    caps = []
    for i in range(0, len(images), cfg.batch_size):
        batch = list(images[i:i + cfg.batch_size])
        inp = c["proc"](images=batch, text=[prompt] * len(batch) if prompt else None, return_tensors="pt")
        ids = c["model"].generate(**inp, max_new_tokens=30, num_beams=3)
        caps += [c["proc"].decode(x, skip_special_tokens=True).strip() for x in ids]
    return caps


@torch.no_grad()
def vqa(images: List[np.ndarray], question: str, cfg: Config) -> List[str]:
    if not images:
        return []
    if not on_disk("vqa", cfg):
        return [""] * len(images)                                                      # no model that can answer: say nothing rather than guess
    v = get("vqa", cfg)
    inp = v["proc"](images=list(images), text=[question] * len(images), return_tensors="pt")
    ids = v["model"].generate(**inp, max_new_tokens=12)
    return [v["proc"].decode(x, skip_special_tokens=True).strip() for x in ids]


@torch.no_grad()
def detect(images: List[np.ndarray], cfg: Config):
    """[(boxes xyxy float32 Nx4, scores N, labels list[str])] per image."""
    if not images:
        return []
    if not on_disk("detector", cfg):
        return builtin.detect(images, cfg)
    d = get("detector", cfg)
    t = [torch.from_numpy(np.ascontiguousarray(im)).permute(2, 0, 1).float() / 255 for im in images]
    res = d["model"](t)
    out = []
    for r in res:
        keep = r["scores"] >= cfg.detect_min_score
        out.append((r["boxes"][keep].numpy(), r["scores"][keep].numpy(),
                    [d["categories"][int(l)] for l in r["labels"][keep]]))
    return out
