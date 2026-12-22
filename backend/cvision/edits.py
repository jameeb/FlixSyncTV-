"""Local editing operations (Pillow, plus OpenCV when it is installed). All CPU, no network.

apply_ops() runs an ordered list of operations on one image and returns a new image; the
library stores the result as a new version with the op list, so edits are non-destructive.
compose() builds a layered composition (the Collage Diffusion idea: arrange cut-out layers,
then optionally let an engine blend them with a light image-to-image pass).
"""
from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps


class EditError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message, self.status = message, status


def _num(op: Dict, key: str, default: float, lo: float, hi: float) -> float:
    try:
        v = float(op.get(key, default))
    except (TypeError, ValueError):
        raise EditError(f"{key} must be a number")
    return max(lo, min(hi, v))


def _crop(img, op):
    x, y = int(op.get("x", 0)), int(op.get("y", 0))
    w, h = int(op.get("width", img.width - x)), int(op.get("height", img.height - y))
    x, y = max(0, x), max(0, y)
    w, h = max(1, min(w, img.width - x)), max(1, min(h, img.height - y))
    return img.crop((x, y, x + w, y + h))


def _resize(img, op):
    w = int(_num(op, "width", img.width, 16, 8192))
    h = int(_num(op, "height", img.height, 16, 8192))
    mode = op.get("mode", "fit")
    if mode == "stretch":
        return img.resize((w, h), Image.LANCZOS)
    if mode == "fill":
        return ImageOps.fit(img, (w, h), Image.LANCZOS)
    sc = min(w / img.width, h / img.height)
    return img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.LANCZOS)


def _adjust(img, op):
    out = img
    alpha = img.getchannel("A") if "A" in img.getbands() else None
    rgb = img.convert("RGB")
    for key, cls in (("brightness", ImageEnhance.Brightness), ("contrast", ImageEnhance.Contrast),
                     ("saturation", ImageEnhance.Color), ("sharpness", ImageEnhance.Sharpness)):
        if key in op:
            rgb = cls(rgb).enhance(_num(op, key, 1.0, 0.0, 4.0))
    if "temperature" in op:   # -1 cool .. +1 warm
        t = _num(op, "temperature", 0.0, -1.0, 1.0)
        r, g, b = rgb.split()
        r = r.point(lambda v: max(0, min(255, int(v * (1 + 0.15 * t)))))
        b = b.point(lambda v: max(0, min(255, int(v * (1 - 0.15 * t)))))
        rgb = Image.merge("RGB", (r, g, b))
    out = rgb
    if alpha is not None:
        out = rgb.convert("RGBA")
        out.putalpha(alpha)
    return out


def _filter(img, op):
    name = op.get("name")
    rgb = img.convert("RGB")
    if name == "grayscale":
        return ImageOps.grayscale(rgb).convert("RGB")
    if name == "sepia":
        g = ImageOps.grayscale(rgb)
        return ImageOps.colorize(g, (40, 26, 13), (255, 240, 192))
    if name == "blur":
        return img.filter(ImageFilter.GaussianBlur(_num(op, "radius", 2, 0.1, 50)))
    if name == "sharpen":
        return img.filter(ImageFilter.UnsharpMask(radius=2, percent=int(_num(op, "amount", 150, 10, 500))))
    if name == "edges":
        return rgb.filter(ImageFilter.FIND_EDGES)
    if name == "posterize":
        return ImageOps.posterize(rgb, int(_num(op, "bits", 4, 1, 8)))
    if name == "invert":
        return ImageOps.invert(rgb)
    if name == "vignette":
        w, h = rgb.size
        mask = Image.radial_gradient("L").resize((w, h)).point(lambda v: 255 - int(v * _num(op, "amount", 0.6, 0, 1)))
        return Image.composite(rgb, Image.new("RGB", (w, h)), mask)
    raise EditError(f"Unknown filter '{name}'")


def remove_background(img: Image.Image, method: str = "auto") -> Tuple[Image.Image, str]:
    """Cut the subject out. Uses rembg (U^2-Net, CPU) when installed with its model, otherwise OpenCV GrabCut
    seeded with the centre of the frame. Returns (RGBA image, method used)."""
    if method in ("auto", "rembg"):
        try:
            from rembg import remove  # optional dependency; downloads its model once
            out = remove(img.convert("RGB"))
            return out.convert("RGBA"), "rembg"
        except Exception:
            if method == "rembg":
                raise EditError("rembg is not installed on this server.", 501)
    try:
        import cv2
        import numpy as np
    except ImportError:
        raise EditError("Background removal needs opencv-python-headless or rembg on this server.", 501)
    rgb = np.array(img.convert("RGB"))[:, :, ::-1].copy()
    h, w = rgb.shape[:2]
    mask = np.zeros((h, w), np.uint8)
    mx, my = max(1, w // 12), max(1, h // 12)
    rect = (mx, my, w - 2 * mx, h - 2 * my)
    bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
    cv2.grabCut(rgb, mask, rect, bgd, fgd, 5, cv2.GC_INIT_WITH_RECT)
    alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype("uint8")
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0)
    out = img.convert("RGBA")
    out.putalpha(Image.fromarray(alpha))
    return out, "grabcut"


def upscale(img: Image.Image, factor: int = 2) -> Image.Image:
    if factor not in (2, 3, 4):
        raise EditError("Upscale factor must be 2, 3 or 4")
    if max(img.size) * factor > 8192:
        raise EditError("That would be larger than 8192 pixels on a side")
    big = img.resize((img.width * factor, img.height * factor), Image.LANCZOS)
    return big.filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))


OPS = {"crop", "resize", "rotate", "flip", "adjust", "filter", "remove_background", "upscale", "expand_canvas"}


def apply_ops(img: Image.Image, ops: List[Dict]) -> Tuple[Image.Image, List[Dict]]:
    if not ops:
        raise EditError("No edits given")
    if len(ops) > 30:
        raise EditError("Up to 30 edits at once")
    log = []
    for op in ops:
        kind = op.get("op")
        if kind not in OPS:
            raise EditError(f"Unknown edit '{kind}'")
        if kind == "crop":
            img = _crop(img, op)
        elif kind == "resize":
            img = _resize(img, op)
        elif kind == "rotate":
            img = img.rotate(-_num(op, "degrees", 90, -360, 360), expand=True, resample=Image.BICUBIC)
        elif kind == "flip":
            img = ImageOps.mirror(img) if op.get("axis", "horizontal") == "horizontal" else ImageOps.flip(img)
        elif kind == "adjust":
            img = _adjust(img, op)
        elif kind == "filter":
            img = _filter(img, op)
        elif kind == "remove_background":
            img, used = remove_background(img, op.get("method", "auto"))
            op = {**op, "method_used": used}
        elif kind == "upscale":
            img = upscale(img, int(op.get("factor", 2)))
        elif kind == "expand_canvas":
            l, t, r, b = (int(_num(op, k, 0, 0, 2048)) for k in ("left", "top", "right", "bottom"))
            canvas = Image.new(img.mode, (img.width + l + r, img.height + t + b), op.get("color", "#000000"))
            canvas.paste(img, (l, t))
            img = canvas
        log.append(op)
    return img, log


_BLENDS = {
    "normal": None,
    "multiply": ImageChops.multiply,
    "screen": ImageChops.screen,
    "overlay": ImageChops.overlay,
    "lighten": ImageChops.lighter,
    "darken": ImageChops.darker,
}


def compose(canvas: Dict, layers: List[Tuple[Image.Image, Dict]]) -> Image.Image:
    """layers: [(image, {x, y, scale, rotation, opacity, blend, flip})] bottom to top."""
    w = int(_num(canvas, "width", 1024, 64, 4096))
    h = int(_num(canvas, "height", 1024, 64, 4096))
    base = Image.new("RGBA", (w, h), canvas.get("background", "#000000"))
    if len(layers) > 24:
        raise EditError("Up to 24 layers")
    for img, spec in layers:
        layer = img.convert("RGBA")
        s = _num(spec, "scale", 1.0, 0.02, 8.0)
        if s != 1.0:
            layer = layer.resize((max(1, int(layer.width * s)), max(1, int(layer.height * s))), Image.LANCZOS)
        if spec.get("flip"):
            layer = ImageOps.mirror(layer)
        rot = _num(spec, "rotation", 0, -360, 360)
        if rot:
            layer = layer.rotate(-rot, expand=True, resample=Image.BICUBIC)
        op = _num(spec, "opacity", 1.0, 0.0, 1.0)
        if op < 1.0:
            a = layer.getchannel("A").point(lambda v: int(v * op))
            layer.putalpha(a)
        x, y = int(spec.get("x", 0)), int(spec.get("y", 0))
        tile = Image.new("RGBA", base.size, (0, 0, 0, 0))
        tile.paste(layer, (x, y), layer)
        blend = _BLENDS.get(spec.get("blend", "normal"), None)
        if blend is None:
            base = Image.alpha_composite(base, tile)
        else:
            mixed = blend(base.convert("RGB"), tile.convert("RGB")).convert("RGBA")
            mixed.putalpha(tile.getchannel("A"))
            base = Image.alpha_composite(base, mixed)
    return base


def compare(before: Image.Image, after: Image.Image, gap: int = 8) -> Image.Image:
    h = max(before.height, after.height)
    a = before.convert("RGB").resize((int(before.width * h / before.height), h))
    b = after.convert("RGB").resize((int(after.width * h / after.height), h))
    out = Image.new("RGB", (a.width + b.width + gap, h), "#111111")
    out.paste(a, (0, 0))
    out.paste(b, (a.width + gap, 0))
    return out
