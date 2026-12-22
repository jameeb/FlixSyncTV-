"""CVision real-image test: drives CVision's own API (job manager, adapters, library) against a REAL FastSD CPU
server with real model weights, on CPU. Measures timings and checks the images are real pictures (not blank,
not noise), that a fixed seed reproduces, and that model switching works.

  FASTSD_CPU_URL=http://127.0.0.1:8000 MONGO_URL=mongodb://localhost:27017 python3 real_generation_test.py OUT_DIR

Writes OUT_DIR/results.json and every image as PNG. Exit code 1 if any check fails.
"""
import asyncio
import hashlib
import io
import json
import os
import platform
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/tmp/cvision_real")
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ["DB_NAME"] = "cvision_real_" + uuid.uuid4().hex[:6]
os.environ.setdefault("JWT_SECRET_KEY", "cvision-real-test")
os.environ["CVISION_STORAGE_DIR"] = tempfile.mkdtemp(prefix="cvision_real_")
os.environ.setdefault("CVISION_ENGINE_TIMEOUT", "1800")

import httpx  # noqa: E402
import numpy as np  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from jose import jwt  # noqa: E402
from PIL import Image  # noqa: E402

from cvision.routes import router  # noqa: E402
from db import db, get_db  # noqa: E402

app = FastAPI()
app.include_router(router)
H = {"Authorization": "Bearer " + jwt.encode({"sub": "u_real"}, os.environ["JWT_SECRET_KEY"], algorithm="HS256")}
results = {"host": {"cpu_count": os.cpu_count(), "platform": platform.platform(), "processor": platform.processor()},
           "fastsd_url": os.environ.get("FASTSD_CPU_URL"), "runs": [], "checks": []}


def check(name, ok, detail=""):
    results["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f" - {detail}" if detail else ""), flush=True)


def stats(img):
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    gray = a.mean(axis=2)
    # high-frequency energy vs. total: pure noise ~1, blank ~0, real pictures in between
    dx = np.abs(np.diff(gray, axis=1)).mean()
    return {"std": float(a.std()), "mean": float(a.mean()), "edge_energy": float(dx),
            "unique_colours": int(len(np.unique(a.reshape(-1, 3)[::7], axis=0)))}


async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", timeout=3600) as c:
        await db.users.insert_one({"id": "u_real", "email": "real@test", "role": "creator"})
        eng = (await c.get("/api/cvision/engines?health=true", headers=H)).json()
        fs = next(e for e in eng if e["name"] == "fastsd_cpu")
        check("fastsd_cpu reachable", fs["health"]["ok"], json.dumps(fs["health"])[:300])
        results["fastsd_info"] = fs["health"].get("info")

        async def run(label, body):
            t0 = time.perf_counter()
            r = await c.post("/api/cvision/generate", json=body, headers=H)
            if r.status_code != 200:
                check(f"{label}: submitted", False, r.text[:300])
                return None
            jid = r.json()["id"]
            while True:
                j = (await c.get(f"/api/cvision/jobs/{jid}", headers=H)).json()
                if j["status"] in ("done", "failed", "cancelled"):
                    break
                await asyncio.sleep(0.5)
            wall = round(time.perf_counter() - t0, 2)
            rec = {"label": label, "status": j["status"], "wall_s": wall, "timings": j.get("timings"),
                   "error": j.get("error"), "body": {k: v for k, v in body.items() if k != "mask_png"}, "images": []}
            for i, im in enumerate(j.get("images") or []):
                f = await c.get(im["url"], headers=H)
                img = Image.open(io.BytesIO(f.content))
                name = f"{label}_{i}.png"
                img.save(os.path.join(OUT, name))
                rec["images"].append({"file": name, "size": img.size, "seed": im["recipe"].get("seed"),
                                      "sha256": hashlib.sha256(img.tobytes()).hexdigest()[:16],
                                      "engine_latency_s": (im["recipe"].get("engine_meta") or {}).get(
                                          "engine_latency_s"), **stats(img), "image_id": im["id"]})
            results["runs"].append(rec)
            check(f"{label}: job done", j["status"] == "done", j.get("error") or f"{wall}s wall")
            return rec

        def looks_real(rec, label):
            for im in rec["images"]:
                ok = im["std"] > 12 and im["unique_colours"] > 500 and 0.5 < im["edge_energy"] < 60
                check(f"{label}: {im['file']} is a real picture", ok,
                      f"std {im['std']:.1f}, colours {im['unique_colours']}, edge {im['edge_energy']:.2f}")

        # 1. cold start (model download + load) and warm
        r1 = await run("t2i_sdturbo_cold", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                            "prompt": "a red vintage car parked on a cobblestone street, golden hour",
                                            "seed": 1234, "width": 512, "height": 512})
        if r1 and r1["images"]:
            looks_real(r1, "t2i_sdturbo_cold")
        r2 = await run("t2i_sdturbo_warm", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                            "prompt": "a red vintage car parked on a cobblestone street, golden hour",
                                            "seed": 1234, "width": 512, "height": 512})
        if r1 and r2 and r1["images"] and r2["images"]:
            looks_real(r2, "t2i_sdturbo_warm")
            check("same seed reproduces the same image", r1["images"][0]["sha256"] == r2["images"][0]["sha256"])
        # 2. batch with styles and Midjourney-style flags
        r3 = await run("t2i_batch_anime_flags", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                                 "prompt": "a swordswoman on a cliff above the clouds --ar 3:2 --seed 77 --no text",
                                                 "style": "anime", "batch": 2})
        if r3 and r3["images"]:
            looks_real(r3, "t2i_batch_anime_flags")
            check("batch returned 2 images", len(r3["images"]) == 2)
            check("--ar 3:2 respected", abs(r3["images"][0]["size"][0] / r3["images"][0]["size"][1] - 1.5) < 0.05,
                  str(r3["images"][0]["size"]))
            check("batch images differ", r3["images"][0]["sha256"] != r3["images"][1]["sha256"])
        # 3. image to image from the library
        if r1 and r1["images"]:
            r4 = await run("i2i_sdturbo", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                           "task": "image_to_image", "source_image_id": r1["images"][0]["image_id"],
                                           "prompt": "a blue vintage car on a cobblestone street, snowy night",
                                           "strength": 0.5, "seed": 9})
            if r4 and r4["images"]:
                looks_real(r4, "i2i_sdturbo")
                a = np.asarray(Image.open(os.path.join(OUT, r1["images"][0]["file"])).convert("L").resize((128, 128)),
                               dtype=np.float32)
                b = np.asarray(Image.open(os.path.join(OUT, r4["images"][0]["file"])).convert("L").resize((128, 128)),
                               dtype=np.float32)
                corr = float(np.corrcoef(a.ravel(), b.ravel())[0, 1])
                check("image-to-image keeps the source layout", corr > 0.3, f"correlation {corr:.2f}")
                r5 = await run("variation_subtle", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                                    "task": "variation", "variation": "subtle",
                                                    "source_image_id": r1["images"][0]["image_id"],
                                                    "prompt": "a red vintage car on a cobblestone street", "seed": 3})
                if r5 and r5["images"]:
                    looks_real(r5, "variation_subtle")
        # 4. model switching: a normal SD 1.5 model sped up with LCM-LoRA
        if os.environ.get("CVISION_REAL_SKIP_LORA") != "1":
            r6 = await run("t2i_dreamshaper8_lcmlora", {"engine": "fastsd_cpu", "model": "lora:Lykon/dreamshaper-8",
                                                        "prompt": "portrait of an old fisherman, weathered face",
                                                        "style": "photoreal", "seed": 42, "width": 512, "height": 512})
            if r6 and r6["images"]:
                looks_real(r6, "t2i_dreamshaper8_lcmlora")
            r7 = await run("t2i_back_to_sdturbo", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                                   "prompt": "a red vintage car parked on a cobblestone street, golden hour",
                                                   "seed": 1234, "width": 512, "height": 512})
            if r7 and r1 and r7["images"] and r1["images"]:
                check("switching back to SD-Turbo reproduces the first image",
                      r7["images"][0]["sha256"] == r1["images"][0]["sha256"])
        # 5. speed options: tiny VAE decoder (TAESD) and the OpenVINO build of SD-Turbo
        r8 = await run("t2i_sdturbo_tinyvae", {"engine": "fastsd_cpu", "model": "lcm:stabilityai/sd-turbo",
                                               "prompt": "a lighthouse on a rocky coast at dawn", "seed": 5,
                                               "width": 512, "height": 512, "tiny_vae": True})
        if r8 and r8["images"]:
            looks_real(r8, "t2i_sdturbo_tinyvae")
        if os.environ.get("CVISION_REAL_SKIP_OPENVINO") != "1":
            r9 = await run("t2i_sdturbo_openvino_cold", {"engine": "fastsd_cpu", "model": "openvino:rupeshs/sd-turbo-openvino",
                                                         "prompt": "a lighthouse on a rocky coast at dawn", "seed": 5,
                                                         "width": 512, "height": 512})
            r10 = await run("t2i_sdturbo_openvino_warm", {"engine": "fastsd_cpu",
                                                          "model": "openvino:rupeshs/sd-turbo-openvino",
                                                          "prompt": "a harbour at night with fishing boats", "seed": 6,
                                                          "width": 512, "height": 512})
            for rr, lb in ((r9, "t2i_sdturbo_openvino_cold"), (r10, "t2i_sdturbo_openvino_warm")):
                if rr and rr["images"]:
                    looks_real(rr, lb)
        # 6. library storage and retrieval
        lib = (await c.get("/api/cvision/library?limit=200", headers=H)).json()
        made = sum(len(r["images"]) for r in results["runs"])
        check("every generated image is in the library", lib["total"] == made, f"{lib['total']} of {made}")
        if lib["items"]:
            e = await c.post("/api/cvision/edit", headers=H, json={"image_id": lib["items"][-1]["id"], "ops": [
                {"op": "upscale", "factor": 2}, {"op": "adjust", "contrast": 1.1}]})
            check("edit on a real image (2x upscale)", e.status_code == 200 and e.json()["width"] == 1024,
                  e.text[:200] if e.status_code != 200 else "")
    await get_db().client.drop_database(os.environ["DB_NAME"])
    results["passed"] = sum(1 for c in results["checks"] if c["pass"])
    results["total"] = len(results["checks"])
    json.dump(results, open(os.path.join(OUT, "results.json"), "w"), indent=2)
    # small previews in the log, so the images can be looked at where the artifact can't be downloaded
    import base64
    for r in results["runs"]:
        for im in r["images"]:
            p = Image.open(os.path.join(OUT, im["file"])).convert("RGB")
            p.thumbnail((320, 320))
            buf = io.BytesIO()
            p.save(buf, "JPEG", quality=80)
            print("CVIMG", im["file"], base64.b64encode(buf.getvalue()).decode())
    print(f"\n{results['passed']}/{results['total']} checks passed")
    for r in results["runs"]:
        print(f"{r['label']:32s} {r['status']:6s} wall {r['wall_s']:>7}s  per image "
              f"{(r['timings'] or {}).get('per_image_s')}s  engine {[i['engine_latency_s'] for i in r['images']]}")
    return results["passed"] == results["total"]


if __name__ == "__main__":
    ok = asyncio.run(main())
    sys.exit(0 if ok else 1)
