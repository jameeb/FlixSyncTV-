"""Self-correction: turn the inspector's defects into targeted fixes.

Region problems are repainted with C1 inpainting inside a mask around the flagged area; C1's inpainting copies
every unmasked pixel back exactly, so the rest of the picture does not change. Global problems get a global fix
(tone correction, a gentle image-to-image pass, a re-prompt, a reference-guided redo). Every fix is only a
candidate: the loop re-inspects it and keeps it only if it measures better.
"""
from __future__ import annotations

from typing import Dict, List, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

REGION_KINDS = {"artifact_blotch": "clean detailed surface", "looks_generated": "coherent detailed shapes",
                "distorted_face": "well-formed face, symmetrical eyes", "malformed_hand": "natural hand, five fingers",
                "body_proportions_off": "natural body proportions"}
TONE_KINDS = {"overexposed", "crushed_shadows", "oversaturated", "unusual_clip_highlights", "unusual_clip_shadows",
              "unusual_rms_contrast", "unusual_lum_mean", "unusual_cast_strength", "unusual_sat_mean",
              "unusual_sat_extreme_share", "unusual_tonal_entropy"}
TEXTURE_KINDS = {"unusual_flat_tile_share", "unusual_hf_energy", "unusual_sharpness_lapvar",
                 "unusual_local_detail_median", "unusual_mf_energy", "unusual_noise_sigma", "looks_artificial"}
LIGHT_KINDS = {"unusual_light_coherence", "unusual_shadow_share", "unusual_specular_blobs"}
COMPOSITION_KINDS = {"subject_cut_off", "unusual_subject_to_thirds", "unusual_subject_at_border",
                     "unusual_near_level_tilt_deg", "unusual_saliency_spread"}
PERSPECTIVE_KINDS = {"unusual_vanishing_spread", "unusual_depth_sharpness_range"}
PROMPT_KINDS = {"missing_from_image", "off_prompt_colour"}
PATTERN_KINDS = {"grid_pattern", "unusual_banding", "unusual_grid_peak_ratio", "unusual_repetition_peak",
                 "unusual_blotch_tiles", "unusual_blotch_max"}


def mask_from_boxes(size, boxes: List, grow: float = 0.25) -> Optional[Image.Image]:
    w, h = size
    m = Image.new("L", size, 0)
    d = ImageDraw.Draw(m)
    any_ = False
    for b in boxes:
        if not b:
            continue
        x0, y0, x1, y1 = b
        gx, gy = (x1 - x0) * grow, (y1 - y0) * grow
        d.rectangle([max(0, (x0 - gx) * w), max(0, (y0 - gy) * h), min(w, (x1 + gx) * w), min(h, (y1 + gy) * h)],
                    fill=255)
        any_ = True
    return m if any_ else None


def tone_fix(img: Image.Image, cal: Dict) -> Image.Image:
    """Move luminance mean / contrast / colour balance / saturation towards the middle of real pictures."""
    a = np.asarray(img.convert("RGB"), np.float32)
    f = cal.get("features", {})
    med = lambda k, d: float(np.median(f[k])) if f.get(k) else d  # noqa: E731
    lum = a @ np.array([0.299, 0.587, 0.114], np.float32)
    mu, sd = lum.mean(), lum.std() + 1e-3
    t_mu, t_sd = med("lum_mean", 110.0), med("rms_contrast", 55.0)
    # partial move (half way) so we don't overcorrect stylised pictures
    mu2, sd2 = mu + 0.5 * (t_mu - mu), sd + 0.5 * (t_sd - sd)
    a = (a - mu) * (sd2 / sd) + mu2
    ch = a.reshape(-1, 3).mean(0)
    a = a + 0.5 * (ch.mean() - ch)          # half-strength grey-world white balance
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    hsv = np.asarray(out.convert("HSV"), np.float32)
    s_now, s_t = hsv[..., 1].mean() / 255, med("sat_mean", 0.35)
    if s_now > 1e-3:
        out = ImageEnhance.Color(out).enhance(float(np.clip(1 + 0.5 * (s_t / s_now - 1), 0.6, 1.6)))
    return out


def plan(report: Dict, max_plans: int = 4) -> List[Dict]:
    """Ordered list of fixes for this report's defects."""
    kinds = {}
    for d in report.get("defects", []):
        kinds.setdefault(d["kind"], []).append(d)
    plans = []
    region = [d for k, ds in kinds.items() if k in REGION_KINDS for d in ds if d.get("box")]
    if region:
        region = sorted(region, key=lambda d: -d["severity"])[:3]
        hint = ", ".join(dict.fromkeys(REGION_KINDS[d["kind"]] for d in region))
        plans.append({"action": "inpaint_region", "boxes": [d["box"] for d in region], "hint": hint,
                      "why": f"repaint {len(region)} flagged region(s): " + "; ".join(d["note"] for d in region[:2])})
    if set(kinds) & PROMPT_KINDS:
        missing = [d["note"].split("'")[1] for d in kinds.get("missing_from_image", []) if "'" in d["note"]]
        plans.append({"action": "re_prompt", "emphasis": missing,
                      "why": "the picture doesn't show " + (", ".join(missing) if missing else "the asked colours")})
    if set(kinds) & TONE_KINDS:
        plans.append({"action": "tone", "why": "exposure / colour is outside what real pictures show"})
    if set(kinds) & (TEXTURE_KINDS | PATTERN_KINDS):
        plans.append({"action": "refine_detail", "strength": 0.35,
                      "why": "surfaces look smeared, plastic or patterned; re-draw fine detail"})
    if set(kinds) & LIGHT_KINDS:
        plans.append({"action": "relight", "strength": 0.4, "why": "lighting isn't consistent"})
    if set(kinds) & (COMPOSITION_KINDS | PERSPECTIVE_KINDS):
        plans.append({"action": "recompose", "why": "framing or perspective is off"})
    if "identity_drift" in kinds:
        plans.insert(0, {"action": "reference_regen", "why": "the character drifted from the approved look"})
    if not plans and report.get("verdict") != "pass":
        plans.append({"action": "new_seed", "why": "no single defect stands out; try a different start"})
    return plans[:max_plans]


def apply(p: Dict, *, gen, img: Image.Image, prompt: str, style: str, settings: Dict, seed: int, cal: Dict,
          negative: str = "", reference: Optional[Image.Image] = None, critic_mask: Optional[Image.Image] = None
          ) -> List[Dict]:
    """Run one fix. gen = generator (generate(prompt, ...) -> [PIL]). Returns candidates [{image, action, ...}]."""
    act = p["action"]
    g, steps = settings.get("guidance", 4.0), settings.get("steps", 25)
    out = []
    if act == "inpaint_region":
        mask = mask_from_boxes(img.size, p["boxes"])
        if critic_mask is not None and mask is not None:
            mask = Image.fromarray(np.maximum(np.asarray(mask), np.asarray(critic_mask.resize(img.size))))
        if mask is None:
            return []
        for k in range(2):
            ims = gen.generate(f"{prompt}, {p['hint']}", n=1, steps=steps, guidance=g, seed=seed + 101 + k,
                               style=style, init=img, mask=mask, strength=1.0, negative=negative)
            out.append({"image": ims[0], "action": act, "mask_share": float(np.asarray(mask).mean() / 255),
                        "seed": seed + 101 + k})
    elif act == "re_prompt":
        emph = p.get("emphasis") or []
        new_p = (", ".join(emph) + ", " + prompt) if emph else prompt
        for k in range(2):
            ims = gen.generate(new_p, n=1, steps=max(steps, 30), guidance=min(8.0, g + 1.5), seed=seed + 201 + k,
                               style=style, negative=negative)
            out.append({"image": ims[0], "action": act, "prompt": new_p, "seed": seed + 201 + k})
    elif act == "tone":
        out.append({"image": tone_fix(img, cal), "action": act})
    elif act in ("refine_detail", "relight"):
        words = "detailed texture, sharp focus" if act == "refine_detail" else "consistent soft directional light"
        for k in range(2):
            ims = gen.generate(f"{prompt}, {words}", n=1, steps=steps, guidance=g, seed=seed + 301 + k, style=style,
                               init=img, strength=p.get("strength", 0.35), negative=negative)
            out.append({"image": ims[0], "action": act, "seed": seed + 301 + k})
        if act == "refine_detail":
            out.append({"image": img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=70, threshold=2)),
                        "action": "refine_detail_sharpen"})
    elif act == "recompose":
        for k in range(2):
            ims = gen.generate(prompt, n=1, steps=steps, guidance=g, seed=seed + 401 + k, style=style,
                               negative=negative)
            out.append({"image": ims[0], "action": act, "seed": seed + 401 + k})
    elif act == "reference_regen" and reference is not None:
        for k in range(2):
            ims = gen.generate(prompt, n=1, steps=steps, guidance=g, seed=seed + 501 + k, style=style,
                               reference=reference, negative=negative)
            out.append({"image": ims[0], "action": act, "seed": seed + 501 + k})
    elif act == "new_seed":
        for k in range(2):
            ims = gen.generate(prompt, n=1, steps=steps, guidance=g, seed=seed + 601 + k, style=style,
                               negative=negative)
            out.append({"image": ims[0], "action": act, "seed": seed + 601 + k})
    return out
