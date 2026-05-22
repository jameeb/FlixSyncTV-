"""
PanelVerse Mode System
======================
CreatorOne mode enforcement for comic/cinematic panel generation.

Modes:
    STATIC      — reading mode. No animation, no audio, no timeline.
                  Output: layered PNG / PSD.
    MULTIMEDIA  — watching mode. Motion + optional audio + timeline.
                  Output: video (handled by existing fusion pipeline).

Hard laws (per spec):
    - mode is immutable per scene
    - STATIC blocks Blender, WAN, UniAnimate, LTX, Panels engine, audio
    - MULTIMEDIA requires timeline + motion directives
"""

from __future__ import annotations

import os
import io
import uuid
import math
import logging
from enum import Enum
from pathlib import Path
from typing import Dict, Any, List, Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

logger = logging.getLogger(__name__)

PANEL_OUTPUT_DIR = Path(os.environ.get("PANEL_OUTPUT_DIR", "/app/backend/static/panel_outputs"))
PANEL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class PanelMode(str, Enum):
    STATIC = "STATIC"
    MULTIMEDIA = "MULTIMEDIA"


class PanelStyle(str, Enum):
    WESTERN = "western"
    MANGA = "manga"
    WEBTOON = "webtoon"


# Pipelines per mode — names match CreatorOne v4.0 vocabulary.
STATIC_PIPELINE = [
    "Script Intelligence",
    "NUMINA",
    "FramePack (Memory Only)",
    "PictureMe",
    "comicbubbles",
    "Manga109 Order",
    "LayoutGAN",
    "CreatorOne",
    "Panel Composer",
    "Encoder (PNG/PSD)",
]

MULTIMEDIA_PIPELINE_BASE = [
    "Script Intelligence",
    "NUMINA",
    "FramePack",
    "PictureMe",
    "Multishot",
    "RealisMotion",
    "Panels Engine",
    "KenBurns",
    "Parallax",
    "LTX",
    "WAN",
    "UniAnimate",
    "OVI",
    "S2V",
    "HeartLib",
    "Encoder",
]

# Banned engines per mode (hard restrictions).
STATIC_BANNED = {
    "Blender", "GPTBlender", "Physical Realism",
    "WAN", "UniAnimate", "WAN-Animate", "LTX",
    "Panels Engine", "OVI", "S2V", "HeartLib", "EmotionSync",
    "OmniVoice", "SyncMaster", "Open-Sora", "FastVideo",
    "KenBurns", "PushIn", "Parallax",
    "RackFocus", "DollyZoom", "DutchAngle", "HandheldShake",
}


def validate_mode_request(
    mode: PanelMode,
    requested_engines: List[str],
    has_audio: bool = False,
    has_timeline: bool = False,
    has_motion_directives: bool = False,
) -> Dict[str, Any]:
    """
    Enforce mode laws. Raises ValueError on illegal state.
    Returns a dict of validation info (warnings, normalized state).
    """
    errors: List[str] = []
    warnings: List[str] = []

    if mode == PanelMode.STATIC:
        illegal = [e for e in requested_engines if e in STATIC_BANNED]
        if illegal:
            errors.append(f"STATIC + banned engines: {illegal}")
        if has_audio:
            errors.append("STATIC + audio is forbidden")
        if has_motion_directives:
            errors.append("STATIC + motion directives is forbidden")
    elif mode == PanelMode.MULTIMEDIA:
        if not has_timeline:
            warnings.append("MULTIMEDIA without explicit timeline — default 5s applied")
        if not has_motion_directives:
            warnings.append("MULTIMEDIA without motion directives — KenBurns auto-applied")
    else:
        errors.append(f"Unknown mode: {mode}")

    if errors:
        raise ValueError("; ".join(errors))

    return {"mode": mode.value, "warnings": warnings, "engines_banned": list(STATIC_BANNED) if mode == PanelMode.STATIC else []}


def select_pipeline(mode: PanelMode, complex_camera: bool = False, environment_heavy: bool = False) -> List[str]:
    """Return the ordered pipeline for the requested mode."""
    if mode == PanelMode.STATIC:
        return STATIC_PIPELINE[:]
    
    pipeline = MULTIMEDIA_PIPELINE_BASE[:]
    # Conditional Blender
    if complex_camera or environment_heavy:
        # Insert Blender after RealisMotion
        idx = pipeline.index("RealisMotion") + 1
        pipeline.insert(idx, "Blender")
    return pipeline


# ---------- STATIC panel rendering ----------

def _try_load_font(size: int) -> ImageFont.ImageFont:
    """Try to load a real font; fall back to PIL default."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(text: str, width_chars: int) -> List[str]:
    words = (text or "").split()
    lines, cur = [], ""
    for w in words:
        candidate = (cur + " " + w).strip()
        if len(candidate) <= width_chars:
            cur = candidate
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def _render_western_panel(prompt: str, width: int, height: int) -> Dict[str, Image.Image]:
    """
    Return ordered dict of layers (foreground/characters/fx/midground/background/text).
    Style: bold inks, halftone dots, kraft-paper background.
    """
    layers: Dict[str, Image.Image] = {}

    # Background — kraft paper + halftone
    bg = Image.new("RGB", (width, height), (245, 230, 200))
    draw = ImageDraw.Draw(bg)
    # Halftone dots
    for y in range(0, height, 18):
        for x in range(0, width, 18):
            r = 4 + ((x + y) // 64) % 3
            draw.ellipse([x, y, x + r, y + r], fill=(120, 90, 50))
    layers["background"] = bg

    # Midground — simple receding rectangles
    mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    for i, alpha in enumerate([90, 60, 35]):
        margin = 100 + i * 80
        md.rectangle([margin, margin, width - margin, height - margin],
                     outline=(40, 30, 20, alpha), width=4)
    layers["midground"] = mid

    # Characters silhouette — bold abstract figures
    chars = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chars)
    cx, cy = width // 2, int(height * 0.55)
    # Body
    cd.ellipse([cx - 90, cy - 220, cx + 90, cy - 60], fill=(220, 30, 30, 255), outline=(0, 0, 0, 255), width=6)
    cd.rectangle([cx - 110, cy - 60, cx + 110, cy + 200], fill=(30, 60, 180, 255), outline=(0, 0, 0, 255), width=6)
    layers["characters"] = chars

    # FX — speed lines
    fx = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fx)
    for i in range(0, width, 24):
        fd.line([(i, 0), (i + 80, height)], fill=(255, 230, 80, 180), width=3)
    layers["fx"] = fx

    # Foreground — bold panel border
    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fgd = ImageDraw.Draw(fg)
    fgd.rectangle([20, 20, width - 20, height - 20], outline=(0, 0, 0, 255), width=12)
    layers["foreground"] = fg

    # Text — speech bubble
    text = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(text)
    bubble_x, bubble_y = 80, 80
    bubble_w, bubble_h = width - 200, 200
    td.rounded_rectangle([bubble_x, bubble_y, bubble_x + bubble_w, bubble_y + bubble_h],
                         radius=40, fill=(255, 255, 255, 240), outline=(0, 0, 0, 255), width=6)
    # Tail
    td.polygon([(bubble_x + 100, bubble_y + bubble_h),
                (bubble_x + 140, bubble_y + bubble_h + 60),
                (bubble_x + 180, bubble_y + bubble_h)],
               fill=(255, 255, 255, 240), outline=(0, 0, 0, 255))
    font = _try_load_font(36)
    lines = _wrap_text(prompt or "POW!", 38)[:4]
    for i, line in enumerate(lines):
        td.text((bubble_x + 30, bubble_y + 30 + i * 44), line, fill=(0, 0, 0, 255), font=font)
    layers["text"] = text

    return layers


def _render_manga_panel(prompt: str, width: int, height: int) -> Dict[str, Image.Image]:
    """B&W with screentones, right-to-left reading hints."""
    layers: Dict[str, Image.Image] = {}

    bg = Image.new("RGB", (width, height), (250, 250, 250))
    layers["background"] = bg

    # Screentone midground
    mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    for y in range(0, height, 6):
        for x in range(0, width, 6):
            if (x + y * 2) % 36 < 8:
                md.ellipse([x, y, x + 2, y + 2], fill=(0, 0, 0, 220))
    layers["midground"] = mid

    # Speed lines fx
    fx = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fx)
    cx, cy = int(width * 0.7), int(height * 0.4)
    for angle in range(0, 360, 8):
        rad = math.radians(angle)
        x2 = cx + math.cos(rad) * 800
        y2 = cy + math.sin(rad) * 800
        fd.line([(cx, cy), (x2, y2)], fill=(0, 0, 0, 80), width=2)
    layers["fx"] = fx

    # Character silhouette in black
    chars = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chars)
    cd.ellipse([width // 2 - 80, height // 2 - 200, width // 2 + 80, height // 2 - 60],
               fill=(0, 0, 0, 255))
    cd.polygon([(width // 2 - 110, height // 2 + 200),
                (width // 2, height // 2 - 40),
                (width // 2 + 110, height // 2 + 200)], fill=(0, 0, 0, 255))
    layers["characters"] = chars

    # Bold black border
    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fgd = ImageDraw.Draw(fg)
    fgd.rectangle([10, 10, width - 10, height - 10], outline=(0, 0, 0, 255), width=8)
    layers["foreground"] = fg

    # Vertical text on the right (manga convention)
    text = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(text)
    font = _try_load_font(28)
    td.rounded_rectangle([width - 200, 60, width - 50, height - 100], radius=20,
                         fill=(255, 255, 255, 240), outline=(0, 0, 0, 255), width=4)
    lines = _wrap_text(prompt or "ドキドキ", 8)
    y = 100
    for line in lines[:8]:
        td.text((width - 180, y), line, fill=(0, 0, 0, 255), font=font)
        y += 36
    layers["text"] = text

    return layers


def _render_webtoon_panel(prompt: str, width: int, height: int) -> Dict[str, Image.Image]:
    """Tall vertical with soft gradients & full color."""
    layers: Dict[str, Image.Image] = {}

    # Vertical gradient bg
    bg = Image.new("RGB", (width, height), (255, 255, 255))
    bd = ImageDraw.Draw(bg)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(255 * (1 - t) + 180 * t)
        g = int(220 * (1 - t) + 200 * t)
        b = int(255 * (1 - t) + 235 * t)
        bd.line([(0, y), (width, y)], fill=(r, g, b))
    layers["background"] = bg

    # Soft midground shapes
    mid = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    md = ImageDraw.Draw(mid)
    md.ellipse([-200, -200, width + 200, 400], fill=(255, 200, 220, 100))
    md.ellipse([-100, height - 400, width + 100, height + 200], fill=(180, 200, 255, 100))
    mid = mid.filter(ImageFilter.GaussianBlur(20))
    layers["midground"] = mid

    # Sparkle fx
    fx = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fd = ImageDraw.Draw(fx)
    for i in range(30):
        x = (i * 197) % width
        y = (i * 313) % height
        r = 4 + (i % 4)
        fd.ellipse([x, y, x + r * 2, y + r * 2], fill=(255, 255, 255, 220))
    layers["fx"] = fx

    # Character
    chars = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    cd = ImageDraw.Draw(chars)
    cx, cy = width // 2, int(height * 0.55)
    cd.ellipse([cx - 70, cy - 200, cx + 70, cy - 60], fill=(255, 220, 200, 255), outline=(150, 90, 70, 255), width=4)
    cd.rectangle([cx - 80, cy - 60, cx + 80, cy + 180], fill=(180, 140, 255, 255), outline=(80, 50, 130, 255), width=4)
    layers["characters"] = chars

    # Subtle frame
    fg = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    fgd = ImageDraw.Draw(fg)
    fgd.rounded_rectangle([20, 20, width - 20, height - 20], radius=30,
                          outline=(80, 80, 110, 200), width=4)
    layers["foreground"] = fg

    # Caption box (webtoon style — at top)
    text = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    td = ImageDraw.Draw(text)
    td.rounded_rectangle([80, 80, width - 80, 220], radius=20,
                         fill=(255, 255, 255, 230), outline=(120, 120, 180, 255), width=3)
    font = _try_load_font(30)
    lines = _wrap_text(prompt or "...", 42)[:3]
    for i, line in enumerate(lines):
        td.text((100, 100 + i * 38), line, fill=(40, 40, 80, 255), font=font)
    layers["text"] = text

    return layers


_STYLE_RENDERERS = {
    PanelStyle.WESTERN: _render_western_panel,
    PanelStyle.MANGA: _render_manga_panel,
    PanelStyle.WEBTOON: _render_webtoon_panel,
}


def render_static_panel(
    prompt: str,
    style: PanelStyle = PanelStyle.WESTERN,
    job_id: Optional[str] = None,
    width: Optional[int] = None,
    height: Optional[int] = None,
) -> Dict[str, str]:
    """
    Render a static panel in the requested style.
    Returns {png_path, psd_path, job_id}.
    """
    job_id = job_id or str(uuid.uuid4())

    # Webtoon is tall vertical; others are landscape.
    if width is None or height is None:
        if style == PanelStyle.WEBTOON:
            width, height = 720, 1280
        else:
            width, height = 1280, 720

    renderer = _STYLE_RENDERERS.get(style, _render_western_panel)
    layers = renderer(prompt, width, height)

    # Composite flat PNG
    base = layers["background"].convert("RGBA")
    layer_order = ["background", "midground", "characters", "fx", "foreground", "text"]
    composite = base.copy()
    for name in layer_order[1:]:
        if name in layers:
            composite = Image.alpha_composite(composite, layers[name].convert("RGBA"))

    png_path = PANEL_OUTPUT_DIR / f"panel_{job_id}.png"
    composite.convert("RGB").save(png_path, "PNG", optimize=True)

    # Build PSD (one layer per element).
    psd_path = PANEL_OUTPUT_DIR / f"panel_{job_id}.psd"
    try:
        _write_psd(layers, layer_order, psd_path)
    except Exception as e:
        logger.warning(f"PSD write failed ({e}); falling back to multi-image TIFF")
        psd_path = PANEL_OUTPUT_DIR / f"panel_{job_id}.tiff"
        ims = [layers[n].convert("RGBA") for n in layer_order if n in layers]
        if ims:
            ims[0].save(psd_path, save_all=True, append_images=ims[1:], compression="tiff_deflate")

    logger.info(f"Static panel rendered: {png_path} + {psd_path}")
    return {
        "job_id": job_id,
        "png_path": str(png_path),
        "psd_path": str(psd_path),
        "style": style.value,
        "layers": layer_order,
    }


def _write_psd(layers: Dict[str, Image.Image], layer_order: List[str], out_path: Path) -> None:
    """
    Write a multi-layer PSD via psd-tools.
    Falls back to single-image PSD if anything goes wrong.
    """
    try:
        from psd_tools import PSDImage
        from psd_tools.api.layers import PixelLayer

        first = layers[layer_order[0]].convert("RGBA")
        psd = PSDImage.new(mode="RGBA", size=first.size, color=(255, 255, 255, 0))
        for name in layer_order:
            if name not in layers:
                continue
            img = layers[name].convert("RGBA")
            layer = PixelLayer.frompil(img, psd, layer_name=name, top=0, left=0)
            layer.name = name  # Force-set name in case frompil ignores layer_name kwarg
            psd.append(layer)
        psd.save(out_path)
    except Exception as e:
        # Fallback: single-image PSD via PIL
        logger.warning(f"Multi-layer PSD failed ({e}); writing flat PSD")
        # Re-composite
        base = layers[layer_order[0]].convert("RGBA").copy()
        for name in layer_order[1:]:
            if name in layers:
                base = Image.alpha_composite(base, layers[name].convert("RGBA"))
        base.convert("RGB").save(out_path, "PSD")


# ---------- MULTIMEDIA mode helpers ----------

def select_motion_directives(prompt: str, cinematic: bool = False) -> List[str]:
    """Return list of allowed motion directives for MULTIMEDIA mode."""
    directives = ["KenBurns", "PushIn", "Parallax"]
    if cinematic:
        directives += ["RackFocus", "DollyZoom", "DutchAngle", "HandheldShake"]
    return directives


def needs_blender(prompt: str, complex_camera: bool = False,
                  parallax_depth_required: bool = False,
                  environment_heavy: bool = False) -> bool:
    """Apply spec Blender trigger rule."""
    return complex_camera or parallax_depth_required or environment_heavy


# ---------- Public single entry-point ----------

def execute_panel_request(
    prompt: str,
    mode: PanelMode,
    style: Optional[PanelStyle] = None,
    cinematic: bool = False,
    complex_camera: bool = False,
    environment_heavy: bool = False,
    has_audio: bool = False,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Single source of truth used by the Fusion route.
    """
    # Default mode
    if mode is None:
        mode = PanelMode.STATIC

    if mode == PanelMode.STATIC:
        # Validate (no audio, no motion)
        validate_mode_request(
            mode=mode,
            requested_engines=[],
            has_audio=has_audio,
            has_timeline=False,
            has_motion_directives=False,
        )
        pipeline = select_pipeline(mode)
        rendered = render_static_panel(prompt, style or PanelStyle.WESTERN, job_id=job_id)
        return {
            "mode": mode.value,
            "style": rendered["style"],
            "pipeline": pipeline,
            "job_id": rendered["job_id"],
            "png_path": rendered["png_path"],
            "psd_path": rendered["psd_path"],
            "layers": rendered["layers"],
            "output_format": "image/png + image/vnd.adobe.photoshop",
        }
    
    # MULTIMEDIA — return planned pipeline (actual generation handled by fusion executor).
    use_blender = needs_blender(prompt, complex_camera, False, environment_heavy)
    pipeline = select_pipeline(mode, complex_camera=complex_camera, environment_heavy=environment_heavy)
    directives = select_motion_directives(prompt, cinematic=cinematic)
    validate_mode_request(
        mode=mode,
        requested_engines=pipeline,
        has_audio=has_audio,
        has_timeline=True,
        has_motion_directives=True,
    )
    return {
        "mode": mode.value,
        "pipeline": pipeline,
        "motion_directives": directives,
        "uses_blender": use_blender,
        "audio_route": "OVI+S2V" if has_audio else None,
        "output_format": "video/mp4",
    }
