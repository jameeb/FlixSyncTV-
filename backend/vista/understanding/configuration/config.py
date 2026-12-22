"""
Configuration, hardware detection and the three quality modes (fast / balanced / high).

CPU is the default device. An accelerator is only used if the config asks for it
explicitly AND torch reports it present; nothing ever requires one.
"""

import json
import os
import platform
from dataclasses import asdict, dataclass, field, replace
from typing import Dict, Optional

MODES = ("fast", "balanced", "high")


@dataclass
class ModelNames:
    # Every model here runs on CPU. Originals are listed in docs/AUDIT.md.
    captioner: str = "Salesforce/blip-image-captioning-base"   # replaces LaViLa TimeSformer-L + GPT2-XL
    vqa: str = "Salesforce/blip-vqa-base"                       # replaces Video-LLaVA-7B
    clip: str = "openai/clip-vit-base-patch32"                  # replaces ViCLIP-L (segments) and CLIP via CUDA
    dino: str = "facebook/dinov2-small"                         # replaces DINOv2 ViT-g/14 (re-ID)
    text: str = "sentence-transformers/all-MiniLM-L6-v2"        # replaces OpenAI text-embedding-3-large
    detector: str = "fasterrcnn_mobilenet_v3_large_fpn"         # replaces RT-DETR-L (ultralytics)
    llm: str = "Qwen/Qwen2.5-0.5B-Instruct"                     # replaces GPT-4 (local by default)


@dataclass
class Config:
    mode: str = "balanced"
    device: str = "cpu"
    threads: int = 0                  # 0 = all detected cores
    segment_seconds: float = 2.0      # original: 2-second segments, one caption each
    caption_frames: int = 1           # frames captioned per segment
    embed_frames: int = 4             # frames averaged into a segment's CLIP embedding
    track_fps: float = 5.0            # original tracked at 15 fps on GPU
    detect_min_score: float = 0.5
    reid_samples: int = 5             # crops embedded per track (original: 5)
    frame_short_side: int = 384       # decode size; detection/captioning work on this
    batch_size: int = 8
    llm_backend: str = "local"        # local | openai_compatible | none
    llm_url: str = ""                 # for openai_compatible (llama.cpp server, Ollama, vLLM-CPU, ...)
    llm_api_key: str = ""
    max_llm_steps: int = 8
    int8: bool = True                 # dynamic INT8 quantization of Linear layers where it works
    allow_download: bool = False      # False: a model that is not on disk is replaced by a built-in part (embeddings/builtin.py)
    data_dir: str = "data/vista"
    models: ModelNames = field(default_factory=ModelNames)

    @staticmethod
    def for_mode(mode: str, **overrides) -> "Config":
        if mode not in MODES:
            raise ValueError(f"mode must be one of {MODES}")
        presets = {
            "fast": dict(caption_frames=1, embed_frames=2, track_fps=2.0, frame_short_side=320, reid_samples=3),
            "balanced": dict(caption_frames=1, embed_frames=4, track_fps=5.0, frame_short_side=384, reid_samples=5),
            "high": dict(caption_frames=3, embed_frames=8, track_fps=10.0, frame_short_side=512, reid_samples=8),
        }
        return replace(Config(mode=mode, **presets[mode]), **overrides)

    @staticmethod
    def load(path: Optional[str] = None, **overrides) -> "Config":
        base: Dict = {}
        if path and os.path.isfile(path):
            with open(path) as f:
                base = json.load(f)
        models = ModelNames(**base.pop("models", {}))
        mode = overrides.pop("mode", base.pop("mode", "balanced"))
        cfg = Config.for_mode(mode, **{**base, **overrides})
        return replace(cfg, models=models)

    def to_dict(self) -> Dict:
        return asdict(self)


def detect_hardware() -> Dict:
    """What this machine has. Never assumes a CPU model or RAM size."""
    info = {"platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version(),
            "logical_cpus": os.cpu_count() or 1}
    try:
        info["usable_cpus"] = len(os.sched_getaffinity(0))
    except AttributeError:
        info["usable_cpus"] = info["logical_cpus"]
    try:
        with open("/proc/meminfo") as f:
            mem = {l.split(":")[0]: int(l.split()[1]) for l in f if l.split()[0] in ("MemTotal:", "MemAvailable:")}
        info["ram_gb"] = round(mem.get("MemTotal", 0) / 1024 / 1024, 1)
        info["ram_available_gb"] = round(mem.get("MemAvailable", 0) / 1024 / 1024, 1)
    except OSError:
        pass
    try:
        with open("/proc/cpuinfo") as f:
            for line in f:
                if line.startswith("model name"):
                    info["cpu_model"] = line.split(":", 1)[1].strip()
                    break
    except OSError:
        pass
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda_available"] = bool(torch.cuda.is_available())
        info["torch_threads"] = torch.get_num_threads()
    except ImportError:
        info["torch"] = None
    return info


def apply_threads(cfg: Config) -> int:
    import torch
    n = cfg.threads or detect_hardware().get("usable_cpus", 1)
    torch.set_num_threads(max(1, n))
    return n


def resolve_device(cfg: Config) -> str:
    """CPU unless the config explicitly asks for cuda AND it exists."""
    if cfg.device == "cpu":
        return "cpu"
    try:
        import torch
        if cfg.device.startswith("cuda") and torch.cuda.is_available():
            return cfg.device
    except ImportError:
        pass
    return "cpu"
