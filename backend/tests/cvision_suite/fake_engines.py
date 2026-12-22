"""Stand-in engines for CVision's unit tests. They speak the same HTTP APIs as FastSD CPU
(/api/generate, /api/models, /api/info) and the A1111 sdapi protocol, and return synthetic images
that depend on the seed and the prompt. They prove CVision's plumbing, not image quality: the
real-image test is real_generation_test.py against a real FastSD CPU server."""
from __future__ import annotations

import base64
import hashlib
import io
import json
import socket
import threading
import time

import uvicorn
from fastapi import FastAPI, HTTPException
from PIL import Image, ImageDraw

REQUIRED_FASTSD = {"prompt", "image_width", "image_height", "inference_steps", "guidance_scale", "number_of_images",
                   "seed", "use_seed", "diffusion_task", "lcm_model_id", "use_lcm_lora", "use_openvino"}


def synth(w, h, seed, prompt, src=None):
    hsh = hashlib.sha256(f"{seed}:{prompt}".encode()).digest()
    if src is not None:
        img = src.convert("RGB").resize((w, h))
        overlay = Image.new("RGB", (w, h), tuple(hsh[:3]))
        img = Image.blend(img, overlay, 0.25)
    else:
        img = Image.new("RGB", (w, h), tuple(hsh[:3]))
        d = ImageDraw.Draw(img)
        for i in range(6):
            b = hsh[3 + i * 4: 7 + i * 4]
            d.ellipse([b[0] * w // 255 - 40, b[1] * h // 255 - 40, b[0] * w // 255 + 40 + b[2] // 4,
                       b[1] * h // 255 + 40 + b[3] // 4], fill=tuple(hsh[(i * 3) % 29:(i * 3) % 29 + 3]))
    return img


def b64(img, fmt="PNG"):
    buf = io.BytesIO()
    img.save(buf, fmt)
    return base64.b64encode(buf.getvalue()).decode()


def unb64(s):
    return Image.open(io.BytesIO(base64.b64decode(s)))


def fastsd_app(log):
    app = FastAPI()

    @app.get("/api/info")
    def info():
        return {"device_type": "cpu", "device_name": "fake", "os": "Linux", "platform": "x", "processor": "x"}

    @app.get("/api/models")
    def models():
        return {"lcm_models": ["stabilityai/sd-turbo", "rupeshs/sdxs-512-0.9-orig-vae"],
                "stable_diffusion": ["Lykon/dreamshaper-8"], "openvino_models": ["rupeshs/sd-turbo-openvino"],
                "lcm_lora_models": ["latent-consistency/lcm-lora-sdv1-5"]}

    @app.post("/api/generate")
    def generate(body: dict):
        missing = REQUIRED_FASTSD - set(body)
        if missing:
            raise HTTPException(422, f"missing {sorted(missing)}")
        log.append(body)
        w, h, n = body["image_width"], body["image_height"], body["number_of_images"]
        src = unb64(body["init_image"]) if body["diffusion_task"] == "image_to_image" else None
        if body["diffusion_task"] == "image_to_image" and src is None:
            raise HTTPException(422, "no init image")
        imgs = [b64(synth(w, h, body["seed"] + i, body["prompt"], src), "JPEG") for i in range(n)]
        return {"images": imgs, "latency": 0.01, "error": ""}

    return app


def sdapi_app(log):
    app = FastAPI()
    state = {"model": "creatorone_base_v1.safetensors"}

    @app.get("/sdapi/v1/options")
    def options():
        return {"sd_model_checkpoint": state["model"]}

    @app.get("/sdapi/v1/sd-models")
    def sd_models():
        return [{"title": "creatorone_base_v1.safetensors [abc]", "model_name": "creatorone_base_v1"},
                {"title": "creatorone_anime_v1.safetensors [def]", "model_name": "creatorone_anime_v1"}]

    def _run(body, src=None):
        log.append(body)
        if "override_settings" in body:
            state["model"] = body["override_settings"]["sd_model_checkpoint"]
        n = body.get("batch_size", 1)
        seeds = [body["seed"] + i for i in range(n)]
        imgs = [b64(synth(body["width"], body["height"], s, body["prompt"], src)) for s in seeds]
        return {"images": imgs, "info": json.dumps({"all_seeds": seeds, "sd_model_name": state["model"]})}

    @app.post("/sdapi/v1/txt2img")
    def txt2img(body: dict):
        return _run(body)

    @app.post("/sdapi/v1/img2img")
    def img2img(body: dict):
        src = unb64(body["init_images"][0])
        if body.get("mask"):
            m = unb64(body["mask"]).convert("L")
            assert m.size == src.size, "mask size must match the source"
        return _run(body, src)

    return app


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


class Server:
    def __init__(self, app):
        self.port = free_port()
        self.server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=self.port, log_level="warning"))
        self.thread = threading.Thread(target=self.server.run, daemon=True)

    def __enter__(self):
        self.thread.start()
        for _ in range(100):
            if self.server.started:
                break
            time.sleep(0.05)
        return f"http://127.0.0.1:{self.port}"

    def __exit__(self, *a):
        self.server.should_exit = True
        self.thread.join(timeout=5)
