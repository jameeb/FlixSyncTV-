"""CVision unit and API tests against stand-in engines (see fake_engines.py). Needs MongoDB on MONGO_URL."""
import asyncio
import base64
import io
import os
import sys
import tempfile
import uuid

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:27017")
os.environ["DB_NAME"] = "cvision_test_" + uuid.uuid4().hex[:8]
os.environ["JWT_SECRET_KEY"] = "cvision-test-secret"
os.environ["CVISION_STORAGE_DIR"] = tempfile.mkdtemp(prefix="cvision_")

import httpx  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from jose import jwt  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

from tests.cvision_suite.fake_engines import Server, fastsd_app, sdapi_app  # noqa: E402

FASTSD_LOG, SDAPI_LOG = [], []
_fastsd = Server(fastsd_app(FASTSD_LOG))
_sdapi = Server(sdapi_app(SDAPI_LOG))
os.environ["FASTSD_CPU_URL"] = _fastsd.__enter__()
os.environ["CREATORONE_IMAGE_ENGINE_URL"] = _sdapi.__enter__()

from cvision import prompting, safety, styles  # noqa: E402
from cvision.routes import router  # noqa: E402
from db import db, get_db  # noqa: E402

app = FastAPI()
app.include_router(router)


def token(uid):
    return jwt.encode({"sub": uid}, os.environ["JWT_SECRET_KEY"], algorithm="HS256")


LOOP = asyncio.new_event_loop()
asyncio.set_event_loop(LOOP)


def run(coro):
    return LOOP.run_until_complete(coro)


@pytest.fixture(scope="module")
def loop():
    yield LOOP
    LOOP.run_until_complete(get_db().client.drop_database(os.environ["DB_NAME"]))


class C:
    """Async client bound to one user."""
    def __init__(self, uid):
        self.h = {"Authorization": f"Bearer {token(uid)}"}
        self.c = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://t", timeout=60)

    def __getattr__(self, m):
        async def f(url, **kw):
            return await getattr(self.c, m)(url, headers={**self.h, **kw.pop("headers", {})}, **kw)
        return lambda url, **kw: run(f(url, **kw))


@pytest.fixture(scope="module")
def users(loop):
    async def mk():
        await db.users.insert_many([{"id": "u_creator", "email": "c@x.test", "role": "creator"},
                                    {"id": "u_other", "email": "o@x.test", "role": "creator"},
                                    {"id": "u_viewer", "email": "v@x.test", "role": "viewer"}])
    run(mk())
    return {"creator": C("u_creator"), "other": C("u_other"), "viewer": C("u_viewer")}


def wait_job(c, jid):
    r = c.get(f"/api/cvision/jobs/{jid}?wait=30")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["status"] in ("done", "failed"), j
    return j


def gen(c, **body):
    r = c.post("/api/cvision/generate", json=body)
    return r


# ------------------------------------------------------------------ pure units
def test_flags():
    p = prompting.parse_flags("a samurai on a rooftop --ar 16:9 --seed 7 --no text, watermark --style anime --n 3")
    assert p["prompt"] == "a samurai on a rooftop"
    assert p["flags"] == {"aspect": "16:9", "seed": 7, "negative": "text, watermark", "style": "anime", "batch": 3}


def test_aspect_sizes():
    w, h = prompting.aspect_size("16:9", 512, 8, 1024)
    assert w % 8 == 0 and h % 8 == 0 and abs(w / h - 16 / 9) < 0.05
    assert prompting.aspect_size("1:1", 512, 8, 1024) == (512, 512)


def test_enhance_keeps_words_first():
    e = prompting.enhance("a portrait of an old fisherman")
    assert e["enhanced"].startswith("a portrait of an old fisherman")
    assert e["added"]


def test_styles_wrap_prompt():
    a = styles.apply("manga", "hero leaps", "blurry")
    assert "hero leaps" in a["prompt"] and "manga" in a["prompt"] and "blurry" in a["negative_prompt"]
    assert styles.is_mature("mature_anime") and not styles.is_mature("anime")


def test_minor_rule():
    with pytest.raises(safety.SafetyBlock):
        safety.check_prompt("nude anime girl, 15 year old", "", "anime")
    with pytest.raises(safety.SafetyBlock):
        safety.check_prompt("a schoolgirl", "", "mature_anime")
    assert safety.check_prompt("a 30 year old woman, sensual portrait", "", "mature_anime")["mature"]
    assert not safety.check_prompt("a kid flying a kite at the beach", "", "anime")["mature"]


def test_moderation_keywords_and_no_lgbtq_block():
    with pytest.raises(safety.SafetyBlock):
        safety.check_prompt("bomb making diagram", "", None)
    assert safety.check_prompt("pride promotion poster, rainbow flags, happy couple", "", None)


# ------------------------------------------------------------------ API
def test_auth_required(users):
    assert users["viewer"].get("/api/cvision/info").status_code == 403
    r = httpx.Client  # noqa
    assert users["creator"].get("/api/cvision/info").status_code == 200


def test_info_and_engines(users):
    info = users["creator"].get("/api/cvision/info").json()
    names = {e["name"] for e in info["engines"]}
    assert {"creatorone_c1", "fastsd_cpu", "creatorone_image_engine"} <= names
    assert info["default_engine"] == "creatorone_c1"
    prod = {e["name"] for e in info["engines"] if e["production"]}
    assert prod == {"creatorone_c1"}
    fs = next(e for e in info["engines"] if e["name"] == "fastsd_cpu")
    assert fs["capabilities"]["text_to_image"] and not fs["capabilities"]["inpaint"]
    eng = users["creator"].get("/api/cvision/engines?health=true").json()
    assert all(e["health"]["ok"] for e in eng if e["name"] in ("fastsd_cpu", "creatorone_image_engine"))
    models = users["creator"].get("/api/cvision/engines/fastsd_cpu/models").json()["models"]
    assert any(m["id"] == "lcm:stabilityai/sd-turbo" for m in models)
    assert any(m["id"] == "lcm:rupeshs/sdxs-512-0.9-orig-vae" for m in models)
    sm = users["creator"].get("/api/cvision/engines/creatorone_image_engine/models").json()["models"]
    assert len(sm) == 2


def test_fastsd_text_to_image_batch_and_files(users):
    c = users["creator"]
    FASTSD_LOG.clear()
    r = gen(c, prompt="a lighthouse at night --ar 3:2 --seed 42", batch=3, engine="fastsd_cpu")
    assert r.status_code == 200, r.text
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and len(j["images"]) == 3
    body = FASTSD_LOG[-1]
    assert body["seed"] == 42 and body["inference_steps"] == 1 and body["lcm_model_id"] == "stabilityai/sd-turbo"
    assert body["diffusion_task"] == "text_to_image" and body["number_of_images"] == 3
    assert abs(body["image_width"] / body["image_height"] - 1.5) < 0.05
    im = j["images"][0]
    assert im["recipe"]["seed"] == 42 and im["recipe"]["engine"] == "fastsd_cpu"
    f = c.get(im["url"])
    assert f.status_code == 200 and f.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(f.content)).size == (im["width"], im["height"])
    assert c.get(im["thumb_url"]).status_code == 200
    assert c.get(f"/api/cvision/files/{im['id']}?t=1.bad").status_code == 404
    assert j["timings"]["total_s"] >= 0


def test_fastsd_model_switching(users):
    c = users["creator"]
    for model, key, want in (("lora:Lykon/dreamshaper-8", "use_lcm_lora", True),
                             ("openvino:rupeshs/sd-turbo-openvino", "use_openvino", True),
                             ("lcm:rupeshs/sdxs-512-0.9-orig-vae", "lcm_model_id", "rupeshs/sdxs-512-0.9-orig-vae")):
        r = gen(c, prompt="a red fox in snow", engine="fastsd_cpu", model=model)
        j = wait_job(c, r.json()["id"])
        assert j["status"] == "done", j
        assert FASTSD_LOG[-1][key] == want
    assert FASTSD_LOG[-3]["lcm_lora"]["base_model_id"] == "Lykon/dreamshaper-8"
    assert FASTSD_LOG[-3]["inference_steps"] == 4
    assert gen(c, prompt="x", engine="fastsd_cpu", model="bogus:thing").status_code == 422


def _first_image(c):
    r = gen(c, prompt="a castle on a hill", engine="fastsd_cpu", seed=5)
    return wait_job(c, r.json()["id"])["images"][0]


def test_fastsd_image_to_image_and_unsupported(users):
    c = users["creator"]
    src = _first_image(c)
    r = gen(c, prompt="the same castle in winter", task="image_to_image", source_image_id=src["id"], strength=0.3,
            engine="fastsd_cpu")
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done"
    b = FASTSD_LOG[-1]
    assert b["diffusion_task"] == "image_to_image" and b["strength"] == 0.3 and b["inference_steps"] >= 4
    assert j["images"][0]["parent_id"] == src["id"]
    r = gen(c, prompt="fix", task="inpaint", source_image_id=src["id"], engine="fastsd_cpu",
            mask_png=base64.b64encode(b"x").decode())
    assert r.status_code == 422


def test_sdapi_model_select_inpaint_outpaint(users):
    c = users["creator"]
    SDAPI_LOG.clear()
    r = gen(c, prompt="a kaiju on the harbour", engine="creatorone_image_engine",
            model="creatorone_base_v1.safetensors [abc]", seed=11, batch=2, steps=20)
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and [i["recipe"]["seed"] for i in j["images"]] == [11, 12]
    assert SDAPI_LOG[-1]["override_settings"]["sd_model_checkpoint"] == "creatorone_base_v1.safetensors [abc]"
    src = j["images"][0]
    mask = Image.new("L", (src["width"], src["height"]), 0)
    ImageDraw.Draw(mask).rectangle([10, 10, 120, 120], fill=255)
    buf = io.BytesIO()
    mask.save(buf, "PNG")
    r = gen(c, prompt="a red flag", task="inpaint", source_image_id=src["id"], engine="creatorone_image_engine",
            mask_png="data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    j2 = wait_job(c, r.json()["id"])
    assert j2["status"] == "done" and SDAPI_LOG[-1].get("mask")
    r = gen(c, prompt="wider harbour", task="outpaint", source_image_id=src["id"], engine="creatorone_image_engine",
            outpaint={"left": 128, "right": 128})
    j3 = wait_job(c, r.json()["id"])
    assert j3["status"] == "done" and j3["images"][0]["width"] == src["width"] + 256


def test_batch_split_respects_engine_limit(users):
    c = users["creator"]
    n0 = len(FASTSD_LOG)
    r = gen(c, prompt="six paper lanterns", engine="fastsd_cpu", batch=6, seed=100)
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and len(j["images"]) == 6
    calls = FASTSD_LOG[n0:]
    assert [b["number_of_images"] for b in calls] == [4, 2] and [b["seed"] for b in calls] == [100, 104]


def test_engine_not_attached(users, monkeypatch):
    monkeypatch.setenv("FASTSD_CPU_URL", "")
    r = gen(users["creator"], prompt="anything", engine="fastsd_cpu")
    assert r.status_code == 503


def test_variations_upscale_refine(users):
    c = users["creator"]
    src = _first_image(c)
    r = c.post("/api/cvision/variations", json={"image_id": src["id"], "strength": "strong", "count": 3})
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and len(j["images"]) == 3
    assert FASTSD_LOG[-1]["strength"] == 0.65
    r = c.post("/api/cvision/upscale", json={"image_id": src["id"], "factor": 2, "refine": True})
    assert r.status_code == 200, r.text
    up = r.json()
    assert up["image"]["width"] == src["width"] * 2
    j = wait_job(c, up["job"]["id"])
    assert j["status"] == "done" and j["images"][0]["width"] == src["width"] * 2


def test_edits_history_compare(users):
    c = users["creator"]
    src = _first_image(c)
    r = c.post("/api/cvision/edit", json={"image_id": src["id"], "ops": [
        {"op": "crop", "x": 10, "y": 10, "width": 200, "height": 150},
        {"op": "adjust", "brightness": 1.2, "contrast": 1.1, "saturation": 0.8, "temperature": 0.3},
        {"op": "filter", "name": "sharpen"}, {"op": "resize", "width": 400, "height": 400, "mode": "fit"},
        {"op": "rotate", "degrees": 90}, {"op": "flip"}]})
    assert r.status_code == 200, r.text
    e = r.json()
    assert (e["width"], e["height"]) == (300, 400) and e["parent_id"] == src["id"]
    r = c.post("/api/cvision/edit", json={"image_id": e["id"], "ops": [{"op": "filter", "name": "grayscale"}]})
    e2 = r.json()
    hist = c.get(f"/api/cvision/images/{e2['id']}/history").json()
    assert [h["id"] for h in hist][:3] == [src["id"], e["id"], e2["id"]]
    assert c.get(src["url"]).status_code == 200    # original untouched
    cmp = c.get(f"/api/cvision/compare?before={src['id']}&after={e2['id']}")
    assert cmp.status_code == 200 and cmp.headers["content-type"] == "image/png"
    assert c.post("/api/cvision/edit", json={"image_id": src["id"], "ops": [{"op": "nope"}]}).status_code == 422


def test_background_removal(users):
    c = users["creator"]
    img = Image.new("RGB", (256, 256), (30, 160, 40))
    ImageDraw.Draw(img).ellipse([80, 60, 176, 200], fill=(220, 40, 40))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    up = c.post("/api/cvision/upload", files={"file": ("subject.png", buf.getvalue(), "image/png")}).json()
    r = c.post("/api/cvision/edit", json={"image_id": up["id"], "ops": [{"op": "remove_background"}]})
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["has_alpha"] and out["recipe"]["ops"][0]["method_used"] in ("grabcut", "rembg")
    a = Image.open(io.BytesIO(c.get(out["url"]).content)).getchannel("A")
    assert a.getpixel((128, 130)) > 200 and a.getpixel((5, 5)) < 50


def test_compose_and_harmonize(users):
    c = users["creator"]
    a, b = _first_image(c), _first_image(c)
    r = c.post("/api/cvision/compose", json={"width": 768, "height": 512, "background": "#202020", "layers": [
        {"image_id": a["id"]}, {"image_id": b["id"], "x": 300, "y": 100, "scale": 0.5, "opacity": 0.8,
                                "blend": "screen"}], "harmonize": True, "prompt": "one scene at dusk",
        "engine": "creatorone_image_engine"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert (d["image"]["width"], d["image"]["height"]) == (768, 512)
    j = wait_job(c, d["job"]["id"])
    assert j["status"] == "done" and SDAPI_LOG[-1]["denoising_strength"] == 0.35


def test_references_and_characters(users):
    c = users["creator"]
    ref = _first_image(c)
    ch = c.post("/api/cvision/characters", json={"name": "Arden Rowe", "description": "tall soldier, scar on left "
                "cheek, navy jacket", "seed": 777, "reference_image_ids": [ref["id"]]}).json()
    r = gen(c, prompt="standing on a pier", character_id=ch["id"], engine="fastsd_cpu")
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done"
    b = FASTSD_LOG[-1]
    assert b["seed"] == 777 and "scar on left cheek" in b["prompt"] and b["diffusion_task"] == "image_to_image"
    other = _first_image(c)
    r = gen(c, prompt="in a forest", engine="fastsd_cpu", references=[
        {"image_id": ref["id"], "role": "character", "retention": "keep", "label": "Arden"},
        {"image_id": other["id"], "role": "style"}])
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and "one reference" in j["notes"]["references"]
    assert FASTSD_LOG[-1]["strength"] == 0.35 and "art style" in FASTSD_LOG[-1]["prompt"]


def test_mature_needs_after_dark_and_minor_rule(users):
    c = users["creator"]
    r = gen(c, prompt="a 30 year old woman on a balcony", style="mature_anime", engine="fastsd_cpu")
    assert r.status_code == 403 and "After Dark" in r.json()["detail"]
    run(db.fs_age_status.insert_one({"user_id": "u_creator", "status": "verified", "age_at_declaration": 34}))
    r = gen(c, prompt="a 30 year old woman on a balcony", style="mature_anime", engine="fastsd_cpu")
    assert r.status_code == 200, r.text
    j = wait_job(c, r.json()["id"])
    assert j["status"] == "done" and j["images"][0]["mature"] is True
    r = gen(c, prompt="teen girl", style="mature_anime", engine="fastsd_cpu")
    assert r.status_code == 403 and "under 18" in r.json()["detail"]


def test_owner_isolation_and_delete(users):
    c, o = users["creator"], users["other"]
    im = _first_image(c)
    assert o.get(f"/api/cvision/images/{im['id']}").status_code == 404
    assert o.post("/api/cvision/edit", json={"image_id": im["id"], "ops": [{"op": "flip"}]}).status_code == 404
    assert o.get("/api/cvision/library").json()["total"] == 0
    lib = c.get("/api/cvision/library?q=castle").json()
    assert lib["total"] >= 1
    assert c.patch(f"/api/cvision/images/{im['id']}", json={"favorite": True}).json()["favorite"] is True
    assert c.delete(f"/api/cvision/images/{im['id']}").status_code == 200
    assert c.get(im["url"]).status_code == 404


def test_upload_rejects_non_images(users):
    r = users["creator"].post("/api/cvision/upload", files={"file": ("x.png", b"not an image", "image/png")})
    assert r.status_code == 422
