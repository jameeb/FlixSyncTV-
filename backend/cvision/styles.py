"""Creative modes. Each mode is a prompt recipe plus sensible defaults; it never changes what the
person asked for, it only adds look and quality words around it.

`mature: True` modes sit behind FlixSyncTV's After Dark age check (safety.py)."""
from __future__ import annotations

from typing import Dict, Optional

STYLES: Dict[str, Dict] = {
    "none": {"label": "No style", "prefix": "", "suffix": "", "negative": "", "aspect": "1:1"},
    "anime": {"label": "Anime", "prefix": "anime key visual, cel shading, clean line art,",
              "suffix": "vibrant colours, expressive eyes, detailed background, studio-quality anime",
              "negative": "photo, photorealistic, 3d render, blurry, extra fingers, deformed hands",
              "aspect": "16:9", "engine_hint": "lora:stablediffusionapi/anything-v5"},
    "manga": {"label": "Manga", "prefix": "black and white manga panel, ink drawing, screentone shading,",
              "suffix": "dynamic composition, crisp ink lines, high contrast",
              "negative": "colour, colourful, photo, 3d, blurry", "aspect": "2:3",
              "engine_hint": "lora:stablediffusionapi/anything-v5"},
    "mature_anime": {"label": "Mature anime (18+)", "mature": True,
                     "prefix": "mature anime illustration, adult characters, seinen style, cinematic lighting,",
                     "suffix": "sensual atmosphere, detailed, adult proportions",
                     "negative": "child, childlike, young-looking, loli, school uniform, blurry, deformed",
                     "aspect": "2:3", "engine_hint": "lora:stablediffusionapi/anything-v5"},
    "photoreal": {"label": "Photorealistic", "prefix": "RAW photo,",
                  "suffix": "85mm lens, natural skin texture, soft key light, sharp focus, high detail, film grain",
                  "negative": "cartoon, anime, illustration, painting, plastic skin, blurry, deformed",
                  "aspect": "3:2", "engine_hint": "lora:Lykon/dreamshaper-8"},
    "cinematic": {"label": "Cinematic", "prefix": "cinematic film still,",
                  "suffix": "anamorphic lens, dramatic lighting, shallow depth of field, colour graded, 35mm film",
                  "negative": "flat lighting, cartoon, blurry, text, watermark", "aspect": "21:9",
                  "engine_hint": "lora:Lykon/dreamshaper-8"},
    "360_view": {"label": "360 view", "prefix": "360 view,",
                 "suffix": "equirectangular panorama or tiny planet or inverted tunnel view, curved horizon, full surround scene",
                 "negative": "flat perspective, cropped, blurry, watermark", "aspect": "2:1"},
    "billboard": {"label": "Billboard / signage", "prefix": "outdoor billboard photo,",
                  "suffix": "large clear lettering, readable sign text, daylight, street or highway setting",
                  "negative": "garbled text, misspelled words, blurry", "aspect": "16:9"},
    "handwriting": {"label": "Handwriting", "prefix": "handwriting on paper,",
                    "suffix": "ink pen strokes, natural letter spacing, lined paper texture",
                    "negative": "typed font, printed text, blurry", "aspect": "3:4"},
    "kaiju": {"label": "Kaiju", "prefix": "kaiju film still, giant monster,",
              "suffix": "towering scale, city destruction, smoke and debris, dramatic low angle, cinematic lighting",
              "negative": "small, toy, cute, cartoon, blurry", "aspect": "16:9"},
    "fantasy": {"label": "Fantasy", "prefix": "epic fantasy concept art,",
                "suffix": "painterly, volumetric light, intricate detail, sweeping scale",
                "negative": "modern, photo, blurry, low detail", "aspect": "16:9"},
    "scifi": {"label": "Science fiction", "prefix": "science fiction concept art,",
              "suffix": "hard-surface detail, neon rim light, atmospheric haze, futuristic",
              "negative": "medieval, blurry, low detail", "aspect": "16:9"},
    "illustration": {"label": "Illustration", "prefix": "digital illustration,",
                     "suffix": "clean shapes, rich colour, professional artwork",
                     "negative": "photo, blurry, messy", "aspect": "4:5"},
    "midjourney": {"label": "Painterly (Midjourney-like)", "prefix": "",
                   "suffix": "highly detailed, dramatic composition, rich colour palette, artstation trending",
                   "negative": "blurry, low quality, watermark", "aspect": "1:1",
                   "engine_hint": "lora:prompthero/openjourney-v4"},
    "comic": {"label": "Western comic", "prefix": "comic book art, bold ink outlines, halftone,",
              "suffix": "dynamic pose, flat colours", "negative": "photo, blurry", "aspect": "2:3"},
    "pixel": {"label": "Pixel art", "prefix": "pixel art,", "suffix": "16-bit, limited palette, crisp pixels",
              "negative": "blurry, photo, smooth gradients", "aspect": "1:1"},
    "watercolor": {"label": "Watercolour", "prefix": "watercolour painting,",
                   "suffix": "soft washes, paper texture, loose brushwork", "negative": "photo, 3d, harsh lines",
                   "aspect": "4:5"},
    "3d_render": {"label": "3D render", "prefix": "3d render, octane,",
                  "suffix": "global illumination, subsurface scattering, studio lighting",
                  "negative": "flat, 2d, sketch, blurry", "aspect": "1:1"},
    "poster": {"label": "Key art / poster", "prefix": "movie poster key art,",
               "suffix": "bold composition, dramatic lighting, high detail", "negative": "blurry, text, watermark",
               "aspect": "2:3"},
}

ASPECTS = {"1:1": (1, 1), "4:5": (4, 5), "2:3": (2, 3), "3:2": (3, 2), "16:9": (16, 9), "9:16": (9, 16),
           "21:9": (21, 9), "3:4": (3, 4), "4:3": (4, 3)}


def get_style(name: Optional[str]) -> Dict:
    return STYLES.get((name or "none").lower(), STYLES["none"])


def is_mature(name: Optional[str]) -> bool:
    return bool(get_style(name).get("mature"))


def size_for(aspect: str, base: int = 512, multiple: int = 8, max_side: int = 1024):
    """Pixel size for an aspect ratio with about base*base pixels."""
    a, b = ASPECTS.get(aspect, (1, 1))
    area = base * base
    w = (area * a / b) ** 0.5
    h = w * b / a
    scale = min(1.0, max_side / max(w, h))
    w, h = int(w * scale) // multiple * multiple, int(h * scale) // multiple * multiple
    return max(multiple * 32, w), max(multiple * 32, h)


def apply(style: Optional[str], prompt: str, negative: str = "") -> Dict:
    s = get_style(style)
    parts = [s.get("prefix", "").strip(), prompt.strip(), s.get("suffix", "").strip()]
    full = " ".join(p for p in parts if p)
    neg = ", ".join(n for n in [negative.strip(), s.get("negative", "").strip()] if n)
    return {"prompt": full, "negative_prompt": neg, "style": style or "none"}


def list_styles():
    return [{"id": k, "label": v["label"], "mature": bool(v.get("mature")), "aspect": v.get("aspect"),
             "engine_hint": v.get("engine_hint")} for k, v in STYLES.items()]
