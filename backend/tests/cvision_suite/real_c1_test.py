"""CVision end to end on CreatorOne's own C1 model: drives CVision's API (job manager, C1 adapter, library) against
a running C1 service (python -m cvision.c1model.server). Checks every C1 capability CVision exposes and times it.

  C1_URL=http://127.0.0.1:8010 MONGO_URL=mongodb://localhost:27017 python3 real_c1_test.py OUT_DIR
"""
import asyncio
import base64
import io
import json
import os
import sys
import tempfile
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
OUT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "/tmp/cvision_c1")
os.makedirs(OUT, exist_ok=True)
os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ["DB_NAME"] = "cvision_c1_" + uuid.uuid4().hex[:6]
os.environ.setdefault("JWT_SECRET_KEY", "cvision-c1-test")
os.environ["CVISION_STORAGE_DIR"] = tempfile.mkdtemp(prefix="cvision_c1_")

import httpx  # noqa: E402
import numpy as np  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from jose import jwt  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from cvision.routes import router  # noqa: E402
from db import db, get_db  # noqa: E402

app = FastAPI()
app.include_router(router)
H = {"Authorization": "Bearer " + jwt.encode({"sub": "u_c1"}, os.environ["JWT_SECRET_KEY"], algorithm="HS256")}
R = {"runs": [], "checks": []}


def check(name, ok, detail=""):
    R["checks"].append({"check": name, "pass": bool(ok), "detail": detail})
    print(("PASS " if ok else "FAIL ") + name + (f" - {detail}" if detail else ""), flush=True)


async def main():
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", timeout=3600) as c:
        await db.users.insert_one({"id": "u_c1", "email": "c1@test", "role": "creator"})
        info = (await c.get("/api/cvision/info", headers=H)).json()
        check("C1 is CVision's default engine", info["default_engine"] == "creatorone_c1")
        eng = {e["name"]: e for e in (await c.get("/api/cvision/engines?health=true", headers=H)).json()}
        check("C1 service healthy", eng["creatorone_c1"]["health"]["ok"], json.dumps(eng["creatorone_c1"]["health"]))
        check("C1 marked production, others not", eng["creatorone_c1"]["production"] and
              not eng["fastsd_cpu"]["production"])
        models = (await c.get("/api/cvision/engines/creatorone_c1/models", headers=H)).json()["models"]
        check("C1 versions listed", len(models) >= 1, ", ".join(m["id"] for m in models))
        R["c1_versions"] = [m["id"] for m in models]

        async def run(label, body):
            t0 = time.perf_counter()
            r = await c.post("/api/cvision/generate", json=body, headers=H)
            if r.status_code != 200:
                check(f"{label}: submitted", False, r.text[:300])
                return None
            j = (await c.get(f"/api/cvision/jobs/{r.json()['id']}?wait=120", headers=H)).json()
            while j["status"] in ("queued", "running"):
                j = (await c.get(f"/api/cvision/jobs/{j['id']}?wait=60", headers=H)).json()
            rec = {"label": label, "status": j["status"], "wall_s": round(time.perf_counter() - t0, 2),
                   "timings": j.get("timings"), "error": j.get("error"), "images": []}
            for i, im in enumerate(j.get("images") or []):
                f = await c.get(im["url"], headers=H)
                img = Image.open(io.BytesIO(f.content))
                img.save(os.path.join(OUT, f"{label}_{i}.png"))
                a = np.asarray(img.convert("RGB"), dtype=np.float32)
                rec["images"].append({"id": im["id"], "size": img.size, "std": float(a.std()),
                                      "engine": im["recipe"]["engine"],
                                      "version": (im["recipe"].get("engine_meta") or {}).get("model")})
            R["runs"].append(rec)
            ok = j["status"] == "done" and rec["images"] and all(x["engine"] == "creatorone_c1" for x in rec["images"])
            check(f"{label}: made by C1", ok, j.get("error") or f"{rec['wall_s']}s")
            return rec

        t2i = await run("t2i_cinematic", {"prompt": "cinematic, night city street in the rain, neon light",
                                          "style": "cinematic", "seed": 11, "width": 256, "height": 256})
        await run("t2i_anime_batch", {"prompt": "anime, a swordsman on a cliff above the clouds", "style": "anime",
                                      "seed": 5, "batch": 3})
        await run("t2i_painting", {"prompt": "painting, landscape with trees and a river", "seed": 3})
        if t2i and t2i["images"]:
            src = t2i["images"][0]["id"]
            await run("i2i", {"task": "image_to_image", "source_image_id": src, "prompt": "cinematic, sunset",
                              "strength": 0.5, "seed": 2})
            await run("variation", {"task": "variation", "source_image_id": src, "prompt": "cinematic city",
                                    "variation": "subtle", "seed": 4, "batch": 2})
            m = Image.new("L", (256, 256), 0)
            ImageDraw.Draw(m).rectangle([64, 64, 192, 192], fill=255)
            buf = io.BytesIO()
            m.save(buf, "PNG")
            await run("inpaint", {"task": "inpaint", "source_image_id": src, "prompt": "cinematic, a glowing sign",
                                  "mask_png": base64.b64encode(buf.getvalue()).decode(), "seed": 6})
            await run("outpaint", {"task": "outpaint", "source_image_id": src, "prompt": "cinematic street",
                                   "outpaint": {"left": 64, "right": 64}, "seed": 7})
            await run("reference", {"prompt": "cinematic, the same scene at dawn", "seed": 8,
                                    "references": [{"image_id": src, "role": "character", "retention": "balanced"}]})
        r1 = await run("seed_a", {"prompt": "painting, a harbour", "seed": 99})
        r2 = await run("seed_b", {"prompt": "painting, a harbour", "seed": 99})
        if r1 and r2 and r1["images"] and r2["images"]:
            a = np.asarray(Image.open(os.path.join(OUT, "seed_a_0.png")))
            b = np.asarray(Image.open(os.path.join(OUT, "seed_b_0.png")))
            check("same seed reproduces", np.array_equal(a, b))
        lib = (await c.get("/api/cvision/library", headers=H)).json()
        made = sum(len(x["images"]) for x in R["runs"])
        check("every C1 image is in the library", lib["total"] == made, f"{lib['total']} of {made}")
    await get_db().client.drop_database(os.environ["DB_NAME"])
    R["passed"] = sum(x["pass"] for x in R["checks"])
    R["total"] = len(R["checks"])
    json.dump(R, open(os.path.join(OUT, "c1_results.json"), "w"), indent=2)
    for x in R["runs"]:
        print(f"{x['label']:16s} {x['status']:6s} wall {x['wall_s']:>6}s per image {(x['timings'] or {}).get('per_image_s')}s")
    for f in sorted(os.listdir(OUT)):
        if f.endswith(".png"):
            p = Image.open(os.path.join(OUT, f)).convert("RGB")
            p.thumbnail((256, 256))
            buf = io.BytesIO()
            p.save(buf, "JPEG", quality=85)
            print("CVIMG", f, base64.b64encode(buf.getvalue()).decode())
    print(f"{R['passed']}/{R['total']} checks passed")
    return R["passed"] == R["total"]


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(main()) else 1)
