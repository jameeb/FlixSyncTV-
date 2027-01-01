"""Render presets for 3D Studio's Blender RenderBridge (studio.py -> render3d.py / model3d.py / codescene).

Ideas taken from BetterRender (github.com/Tzutzu42/BetterRender, MIT LICENSE file; its manifest says GPL-3.0-or-later):
one-click draft and final presets, people's own saved presets that persist, sampling/denoising routed to the final
render, the viewport or both, a denoiser that falls back when it is missing, and the optimizers (camera culling,
persistent data, tile size). Written fresh here for our renderer, which runs headless on plain processors:

* CPU is the default and always works. A graphics card is used only when the server sets CREATORONE_RENDER_GPU=1
  AND Blender really finds one; otherwise it stays on the processor (BetterRender always forces GPU).
* The built-in presets are sized for processors (BetterRender's final preset is 256 samples and 32 bounces).
* Everything is checked: only known settings, inside fixed ranges, so a saved preset can't ask the server for
  more than the website allows.

No bpy at import time: the web server imports this to list, check and save presets; Blender imports it to apply them.
"""
import json
import os
import re

ENV = "CREATORONE_RENDER_PRESET"

# name -> (low, high) for numbers, a tuple of choices for words, bool for on/off
FIELDS = {
    "samples": (1, 128), "min_samples": (0, 64), "adaptive": bool, "noise_threshold": (0.001, 0.5),
    "time_limit": (0.0, 600.0), "denoise": bool, "denoiser": ("OPENIMAGEDENOISE", "OPTIX"),
    "denoise_passes": ("RGB", "RGB_ALBEDO", "RGB_ALBEDO_NORMAL"), "denoise_prefilter": ("NONE", "FAST", "ACCURATE"),
    "denoise_quality": ("FAST", "BALANCED", "HIGH"),
    "bounces": (0, 32), "diffuse_bounces": (0, 32), "glossy_bounces": (0, 32), "transmission_bounces": (0, 32),
    "volume_bounces": (0, 32), "transparent_bounces": (0, 64), "clamp_direct": (0.0, 100.0),
    "clamp_indirect": (0.0, 100.0), "filter_glossy": (0.0, 10.0), "caustics": bool,
    "resolution_percent": (10, 100), "camera_cull": bool, "persistent_data": bool, "tile_size": (32, 4096),
    "target": ("render", "viewport", "both"),
}

BUILTIN = {
    # quick look while building a scene: a few samples, short light paths, half size, reuse data between frames
    "draft": dict(samples=6, min_samples=0, adaptive=True, noise_threshold=0.1, denoise=True, denoiser="OPENIMAGEDENOISE",
                  denoise_passes="RGB_ALBEDO", denoise_prefilter="FAST", denoise_quality="FAST", bounces=3,
                  diffuse_bounces=2, glossy_bounces=2, transmission_bounces=4, volume_bounces=0, transparent_bounces=8,
                  clamp_direct=0.0, clamp_indirect=5.0, filter_glossy=1.0, caustics=False, resolution_percent=50,
                  camera_cull=True, persistent_data=True, tile_size=512, target="both"),
    # what the studio used before presets existed
    "standard": dict(samples=12, min_samples=0, adaptive=True, noise_threshold=0.05, denoise=True, denoiser="OPENIMAGEDENOISE",
                     denoise_passes="RGB_ALBEDO", denoise_prefilter="ACCURATE", denoise_quality="BALANCED", bounces=5,
                     diffuse_bounces=3, glossy_bounces=3, transmission_bounces=6, volume_bounces=0, transparent_bounces=8,
                     clamp_direct=0.0, clamp_indirect=10.0, filter_glossy=1.0, caustics=False, resolution_percent=100,
                     camera_cull=True, persistent_data=True, tile_size=1024, target="render"),
    # best the website allows on processors (the route still caps samples at 32)
    "final": dict(samples=32, min_samples=4, adaptive=True, noise_threshold=0.02, denoise=True, denoiser="OPENIMAGEDENOISE",
                  denoise_passes="RGB_ALBEDO_NORMAL", denoise_prefilter="ACCURATE", denoise_quality="HIGH", bounces=8,
                  diffuse_bounces=4, glossy_bounces=4, transmission_bounces=8, volume_bounces=1, transparent_bounces=16,
                  clamp_direct=0.0, clamp_indirect=10.0, filter_glossy=1.0, caustics=False, resolution_percent=100,
                  camera_cull=True, persistent_data=True, tile_size=2048, target="render"),
}
LABELS = {"draft": "Draft (fast preview)", "standard": "Standard", "final": "Final (best quality)"}
_NAME = re.compile(r"^[A-Za-z0-9 _.-]{1,40}$")


def check(settings):
    """-> (clean settings, None) or (None, reason). Unknown keys and out-of-range values are refused, not guessed."""
    if not isinstance(settings, dict): return None, "a preset is a set of named settings"
    out = {}
    for k, v in settings.items():
        rule = FIELDS.get(k)
        if rule is None: return None, f"unknown setting: {k}"
        if rule is bool:
            if not isinstance(v, bool): return None, f"{k} must be true or false"
        elif isinstance(rule[0], str):
            if v not in rule: return None, f"{k} must be one of {', '.join(rule)}"
        else:
            if isinstance(v, bool) or not isinstance(v, (int, float)): return None, f"{k} must be a number"
            lo, hi = rule
            if not lo <= v <= hi: return None, f"{k} must be from {lo} to {hi}"
            v = int(v) if isinstance(lo, int) else float(v)
        out[k] = v
    return out, None


def resolve(name=None, overrides=None, user_presets=None, max_samples=None):
    """built-in or saved preset (+ one-off changes) -> full settings; samples held to the caller's cap"""
    base = dict(BUILTIN["standard"])
    if name:
        if name in BUILTIN: base = dict(BUILTIN[name])
        elif user_presets and name in user_presets: base.update(user_presets[name])
        else: raise ValueError(f"no preset called {name}")
    if overrides:
        clean, bad = check(overrides)
        if bad: raise ValueError(bad)
        base.update(clean)
    if max_samples is not None:
        base["samples"] = min(base["samples"], int(max_samples)); base["min_samples"] = min(base["min_samples"], base["samples"])
    return base


# ---- people's own presets, kept across sessions (one small JSON file per person, like BetterRender's preset file)
def _store(folder, who):
    safe = re.sub(r"[^A-Za-z0-9_-]", "_", str(who))[:80] or "anon"
    os.makedirs(folder, exist_ok=True); return os.path.join(folder, f"{safe}.json")


def load(folder, who):
    try:
        with open(_store(folder, who)) as f: data = json.load(f)
        return {k: v for k, v in data.get("presets", {}).items() if _NAME.match(k) and not check(v)[1]}
    except (OSError, ValueError):
        return {}


def save(folder, who, name, settings, limit=50):
    if not isinstance(name, str) or not _NAME.match(name): raise ValueError("preset names are 1-40 letters, numbers, spaces, _ . -")
    if name.lower() in BUILTIN: raise ValueError("that name belongs to a built-in preset")
    clean, bad = check(settings)
    if bad: raise ValueError(bad)
    p = load(folder, who)
    if name not in p and len(p) >= limit: raise ValueError(f"at most {limit} saved presets")
    p[name] = clean; path = _store(folder, who); tmp = path + ".tmp"
    with open(tmp, "w") as f: json.dump({"version": 1, "presets": p}, f, indent=1)
    os.replace(tmp, path); return p


def delete(folder, who, name):
    p = load(folder, who)
    if name not in p: return False
    del p[name]; path = _store(folder, who); tmp = path + ".tmp"
    with open(tmp, "w") as f: json.dump({"version": 1, "presets": p}, f, indent=1)
    os.replace(tmp, path); return True


def env_for(settings):
    """what the job puts in the Blender process's environment"""
    return {ENV: json.dumps(settings, sort_keys=True)}


# ---- inside Blender
def _gpu_ok(bpy):
    if os.environ.get("CREATORONE_RENDER_GPU") != "1": return False
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try: prefs.compute_device_type = kind
            except TypeError: continue
            prefs.get_devices()
            if any(d.type != "CPU" for d in prefs.devices):
                for d in prefs.devices: d.use = d.type != "CPU"
                return True
    except Exception:
        pass
    return False


def _set(obj, attr, value):
    """set when this Blender has it and accepts it (names move between versions)"""
    if hasattr(obj, attr):
        try: setattr(obj, attr, value); return True
        except (TypeError, ValueError, AttributeError): return False
    return False


def apply(scene, settings, bpy=None):
    """push settings onto a Blender scene. Sampling/denoise go to the final render, the viewport or both (target);
    light paths, resolution percent and the optimizers are global."""
    import bpy as _bpy
    bpy = bpy or _bpy
    r = scene.render; r.engine = "CYCLES"; c = scene.cycles; s = settings
    c.device = "GPU" if _gpu_ok(bpy) else "CPU"
    _set(c, "max_bounces", s["bounces"]); _set(c, "diffuse_bounces", s["diffuse_bounces"]); _set(c, "glossy_bounces", s["glossy_bounces"])
    _set(c, "transmission_bounces", s["transmission_bounces"]); _set(c, "volume_bounces", s["volume_bounces"])
    _set(c, "transparent_max_bounces", s["transparent_bounces"]); _set(c, "sample_clamp_direct", s["clamp_direct"])
    _set(c, "sample_clamp_indirect", s["clamp_indirect"]); _set(c, "blur_glossy", s["filter_glossy"])
    _set(c, "caustics_reflective", s["caustics"]); _set(c, "caustics_refractive", s["caustics"])
    r.resolution_percentage = s["resolution_percent"]
    _set(c, "use_auto_tile", True); _set(c, "tile_size", s["tile_size"])
    _set(c, "use_camera_cull", s["camera_cull"])
    for o in scene.objects:   # objects cull only when they say so too
        if o.type in ("MESH", "CURVES", "CURVE", "VOLUME", "POINTCLOUD") and not getattr(o, "is_shadow_catcher", False):
            _set(o, "use_camera_cull", s["camera_cull"]); cy = getattr(o, "cycles", None)
            if cy is not None: _set(cy, "use_camera_cull", s["camera_cull"])
    r.use_persistent_data = s["persistent_data"]
    den = lambda attr: _set(c, attr, s["denoiser"]) or _set(c, attr, "OPENIMAGEDENOISE")
    if s["target"] in ("render", "both"):
        c.use_adaptive_sampling = s["adaptive"]; c.adaptive_threshold = s["noise_threshold"]; c.samples = s["samples"]
        _set(c, "adaptive_min_samples", s["min_samples"]); _set(c, "time_limit", float(s.get("time_limit", 0.0)))
        c.use_denoising = s["denoise"]; den("denoiser"); _set(c, "denoising_input_passes", s["denoise_passes"])
        _set(c, "denoising_prefilter", s["denoise_prefilter"]); _set(c, "denoising_quality", s["denoise_quality"])
    if s["target"] in ("viewport", "both"):
        _set(c, "use_preview_adaptive_sampling", s["adaptive"]); _set(c, "preview_adaptive_threshold", s["noise_threshold"])
        _set(c, "preview_samples", s["samples"]); _set(c, "preview_adaptive_min_samples", s["min_samples"])
        _set(c, "use_preview_denoising", s["denoise"]); den("preview_denoiser")
        _set(c, "preview_denoising_input_passes", s["denoise_passes"]); _set(c, "preview_denoising_prefilter", s["denoise_prefilter"])
        _set(c, "preview_denoising_quality", s["denoise_quality"])
    return c.device


def install():
    """called by the Blender scripts right after they build their scene: if the job chose a preset, it is applied
    just before each render starts (objects added later still get camera culling). No preset -> nothing changes."""
    raw = os.environ.get(ENV)
    if not raw: return None
    settings = json.loads(raw)
    import bpy

    def _pre(scene, *_):
        apply(scene, settings, bpy)
    if _pre not in bpy.app.handlers.render_init: bpy.app.handlers.render_init.append(_pre)
    apply(bpy.context.scene, settings, bpy)
    return settings
