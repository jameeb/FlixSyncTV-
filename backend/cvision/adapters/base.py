"""The adapter contract every CVision engine follows.

An adapter turns one GenerationRequest into images. It must say honestly what it supports
(capabilities); the job manager refuses a request that needs a feature the engine lacks
instead of pretending.
"""
from __future__ import annotations

import base64
import io
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from PIL import Image

TASKS = ("text_to_image", "image_to_image", "inpaint", "outpaint", "variation", "reference_edit")


@dataclass
class Capabilities:
    text_to_image: bool = False
    image_to_image: bool = False
    inpaint: bool = False
    outpaint: bool = False
    variation: bool = False
    reference_edit: bool = False          # edit guided by a reference image
    multi_reference: bool = False         # more than one reference image at once
    negative_prompt: bool = False
    seed: bool = True
    batch: bool = True
    model_select: bool = False
    sampler_select: bool = False
    max_side: int = 1024
    size_multiple: int = 8
    max_batch: int = 4
    notes: str = ""

    def supports(self, task: str) -> bool:
        return bool(getattr(self, task, False))

    def to_dict(self) -> Dict:
        return asdict(self)


@dataclass
class GenerationRequest:
    task: str = "text_to_image"
    prompt: str = ""
    negative_prompt: str = ""
    width: int = 512
    height: int = 512
    steps: int = 4
    guidance: float = 1.0
    seed: Optional[int] = None
    batch: int = 1
    model: Optional[str] = None
    sampler: Optional[str] = None
    strength: float = 0.6               # how far image_to_image may move from the source (0..1)
    init_image: Optional[Image.Image] = None
    mask_image: Optional[Image.Image] = None   # white = repaint
    references: List[Image.Image] = field(default_factory=list)
    extra: Dict = field(default_factory=dict)


@dataclass
class GeneratedImage:
    image: Image.Image
    seed: Optional[int]
    meta: Dict = field(default_factory=dict)


class EngineError(RuntimeError):
    def __init__(self, message: str, code: str = "engine_error", status: int = 502):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status


class EngineAdapter(ABC):
    name: str = "base"
    label: str = "Engine"
    kind: str = "base"

    @abstractmethod
    def capabilities(self) -> Capabilities: ...

    @abstractmethod
    def configured(self) -> bool:
        """True when an endpoint / install is set up (does not mean it is reachable)."""

    @abstractmethod
    def health(self) -> Dict:
        """Live check. Returns {"ok": bool, ...}."""

    def models(self) -> List[Dict]:
        return []

    @abstractmethod
    def generate(self, req: GenerationRequest) -> List[GeneratedImage]: ...

    def describe(self) -> Dict:
        return {"name": self.name, "label": self.label, "kind": self.kind, "configured": self.configured(),
                "capabilities": self.capabilities().to_dict()}


# ---------------------------------------------------------------- helpers shared by adapters
def pil_to_b64(img: Image.Image, fmt: str = "PNG") -> str:
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def b64_to_pil(data: str) -> Image.Image:
    if "," in data[:80] and data.strip().startswith("data:"):
        data = data.split(",", 1)[1]
    img = Image.open(io.BytesIO(base64.b64decode(data)))
    img.load()
    return img


def snap(v: int, multiple: int, lo: int, hi: int) -> int:
    v = max(lo, min(hi, int(v)))
    return max(multiple, (v // multiple) * multiple)
