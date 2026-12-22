"""Turns a CVision request into a prepared job: style, flags, enhancement, references, character,
safety checks and the engine capability check. Routes stay thin; tests call this directly too."""
from __future__ import annotations

import base64
import io
from typing import Dict, List, Optional

from PIL import Image

from . import config, library, prompting, registry, safety, styles
from .adapters.base import EngineError, GenerationRequest
from .jobs import JobError, manager


def _decode_png(data: Optional[str]) -> Optional[Image.Image]:
    if not data:
        return None
    if data.startswith("data:"):
        data = data.split(",", 1)[1]
    try:
        img = Image.open(io.BytesIO(base64.b64decode(data)))
        img.load()
        return img
    except Exception:
        raise JobError("The mask isn't a readable image.", 422)


async def prepare_generation(user: Dict, body: Dict) -> Dict:
    owner = user["id"]
    engine_name = body.get("engine") or config.default_engine()
    try:
        engine = registry.get(engine_name)
    except EngineError as e:
        raise JobError(e.message, e.status, e.code)
    if not engine.configured():
        raise JobError(f"{engine.label} isn't attached on this server yet.", 503, "not_configured")
    caps = engine.capabilities()
    task = body.get("task") or "text_to_image"

    parsed = prompting.parse_flags(body.get("prompt") or "")
    flags = parsed["flags"]
    prompt = parsed["prompt"]
    style = (body.get("style") or flags.get("style") or "none").lower()
    if style not in styles.STYLES:
        raise JobError(f"Unknown style '{style}'", 422)
    negative = ", ".join(x for x in [body.get("negative_prompt") or "", flags.get("negative", "")] if x)
    if not prompt and task == "text_to_image":
        raise JobError("Write a prompt first.", 422)

    notes: Dict = {"flags": flags}
    if body.get("enhance"):
        e = prompting.enhance(prompt, style)
        prompt = e["enhanced"]
        notes["enhanced"] = e["added"]

    # character consistency
    character = None
    if body.get("character_id"):
        try:
            character = await library.get_character(owner, body["character_id"])
        except library.LibraryError as e:
            raise JobError(e.message, e.status)
        prompt = prompting.character_prompt(character, prompt)

    # references
    refs: List[Dict] = list(body.get("references") or [])
    if character and character.get("reference_image_ids") and not refs:
        refs = [{"image_id": character["reference_image_ids"][0], "role": "character", "retention": "balanced",
                 "label": character.get("name")}]
    ref_images: List[Image.Image] = []
    plan = prompting.reference_plan(refs, prompt) if refs else None
    if plan and plan["primary"]:
        prompt = plan["prompt"]
        for r in refs:
            try:
                ref_images.append(await library.open_image(owner, r["image_id"]))
            except library.LibraryError as e:
                raise JobError(e.message, e.status)
        if len(ref_images) > 1 and not caps.multi_reference:
            notes["references"] = (f"{engine.label} takes one reference image; the first ({plan['primary']['role']}) "
                                   "drives the image and the others are added as text guidance.")
            ref_images = ref_images[:1]
        if task == "text_to_image":
            task = "reference_edit"

    applied = styles.apply(style, prompt, negative)
    prompt, negative = applied["prompt"], applied["negative_prompt"]

    # safety: site moderation keywords, After Dark gate, character protection
    try:
        notes.update(safety.check_prompt(prompt, negative, style))
        if notes.get("mature"):
            await safety.require_mature_clearance(user)
        g = safety.guard_prompt(prompt, negative, supports_negative=caps.negative_prompt, mode=task,
                                has_reference=bool(ref_images))
    except safety.SafetyBlock as e:
        raise JobError(e.message, e.status, e.code)
    prompt, negative = g["prompt"], g["negative_prompt"]
    notes["identity_guard"] = g["identity_guard"]

    if not caps.supports(task):
        raise JobError(f"{engine.label} can't do {task.replace('_', ' ')}. "
                       f"Pick an engine that lists it.", 422, "unsupported")
    if (task in ("inpaint", "outpaint")) and not caps.supports(task):
        raise JobError(f"{engine.label} has no {task}.", 422, "unsupported")

    # source image
    init = None
    parent_id = None
    if body.get("source_image_id"):
        try:
            init = await library.open_image(owner, body["source_image_id"])
        except library.LibraryError as e:
            raise JobError(e.message, e.status)
        parent_id = body["source_image_id"]
    if task in ("image_to_image", "inpaint", "outpaint", "variation") and init is None:
        raise JobError("Pick a source image from the library first.", 422)
    mask = _decode_png(body.get("mask_png"))
    if body.get("mask_image_id"):
        mask = await library.open_image(owner, body["mask_image_id"])
    if task == "inpaint" and mask is None:
        raise JobError("Paint the area to change first.", 422)

    # size
    aspect = body.get("aspect") or flags.get("aspect")
    base = int(body.get("base_size") or 512)
    if body.get("width") and body.get("height"):
        w, h = int(body["width"]), int(body["height"])
    elif aspect:
        w, h = prompting.aspect_size(aspect, base, caps.size_multiple, caps.max_side)
    elif init is not None:
        w, h = init.size
    else:
        w, h = prompting.aspect_size(styles.get_style(style).get("aspect", "1:1"), base, caps.size_multiple,
                                     caps.max_side)
    w = max(config.MIN_SIDE, min(w, caps.max_side))
    h = max(config.MIN_SIDE, min(h, caps.max_side))

    batch = int(flags["batch"] if flags.get("batch") and int(body.get("batch") or 1) == 1 else (body.get("batch") or 1))
    if batch < 1 or batch > config.MAX_BATCH:
        raise JobError(f"Batch must be 1 to {config.MAX_BATCH}.", 422)
    seed = body.get("seed") if body.get("seed") is not None else flags.get("seed")
    if seed is None and character and character.get("seed") is not None:
        seed = int(character["seed"])
    strength = body.get("strength")
    if strength is None:
        strength = plan["strength"] if plan and plan.get("strength") else 0.6
    if task == "variation":
        strength = {"subtle": 0.35, "strong": 0.65}.get(body.get("variation", "subtle"), float(strength))
    if flags.get("chaos") is not None and task != "text_to_image":
        strength = min(0.95, float(strength) + flags["chaos"] / 300)

    model = body.get("model")
    default_steps = 25
    if engine.kind == "fastsd":
        from .adapters.fastsd_cpu import DEFAULT_MODEL, MODEL_CATALOG, parse_model
        try:
            default_steps = MODEL_CATALOG.get(parse_model(model or DEFAULT_MODEL)["key"], {}).get("steps", 4)
        except EngineError as e:
            raise JobError(e.message, e.status, e.code)
    req = GenerationRequest(task=task, prompt=prompt, negative_prompt=negative, width=w, height=h,
                            steps=int(body.get("steps") or flags.get("steps") or 0) or default_steps,
                            guidance=float(body["guidance"]) if body.get("guidance") is not None
                            else {"fastsd": 1.0, "c1": 4.0}.get(engine.kind, 7.0),
                            seed=int(seed) if seed is not None else None, batch=batch, model=model,
                            sampler=body.get("sampler"), strength=float(strength), init_image=init,
                            mask_image=mask, references=ref_images,
                            extra={"outpaint": body.get("outpaint") or {}, "tiny_vae": bool(body.get("tiny_vae")),
                                   "cvision_style": style})
    recipe = {"task": task, "prompt": prompt, "user_prompt": body.get("prompt"), "negative_prompt": negative,
              "style": style, "engine": engine.name, "model": model, "width": w, "height": h,
              "steps": req.steps, "guidance": req.guidance, "strength": req.strength if task != "text_to_image"
              else None, "references": refs, "character_id": body.get("character_id"),
              "mature": bool(notes.get("mature")), "collection": body.get("collection"),
              "identity_guard": notes.get("identity_guard")}
    spec = {k: v for k, v in body.items() if k not in ("mask_png",)}
    return {"engine": engine.name, "request": req, "recipe": recipe, "notes": notes, "parent_id": parent_id,
            "spec": spec}


async def submit_generation(user: Dict, body: Dict, kind: str = "generate") -> Dict:
    prepared = await prepare_generation(user, body)
    return await manager.submit(user["id"], kind, prepared.pop("spec"), prepared)
