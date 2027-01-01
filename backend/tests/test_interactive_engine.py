"""CreatorOne Interactive Graphics Engine (studio3d/codescene/playcanvas.py, PlayCanvas MIT): scene plans, models,
Gaussian splats and the CineVerse 3D theater as live pages; WebGPU first, WebGL2 fallback (draws without a card).

Run:  python -m pytest -q tests/test_interactive_engine.py
The browser test needs Playwright's Chromium and a local copy of the pinned engine (PLAYCANVAS_ENGINE_FILE =
path to playcanvas.min.mjs, e.g. from `npm pack playcanvas@<VERSION>`); it is skipped without them."""
import asyncio
import json
import os
import secrets
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "interactive_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))

from studio3d.codescene import playcanvas as pcv  # noqa: E402

PLAN = {"seconds": 3, "things": [{"kind": "block", "id": "a", "at": [0, 8, 0], "size": [2, 2, 3]}, {"kind": "tower", "at": [8, 20, 0], "falls_at": 1},
                                 {"kind": "fire", "at": [4, 12, 0]}, {"kind": "city"}, {"kind": "smoke", "at": [-4, 12, 0]}, {"kind": "debris", "at": [8, 20, 2]}],
        "camera": {"path": [[0, 0, -12, 3], [2, 2, -10, 3]], "look": "a"}, "titles": [{"text": "</script><b>x", "at_time": 1}]}


def test_pages_pin_the_engine_and_pick_webgpu_then_webgl2():
    for html in (pcv.to_html(PLAN), pcv.asset_html("blob:x", "model"), pcv.asset_html("blob:x", "splat"), pcv.theater_html("https://v/f.mp4", 3)):
        assert pcv.ENGINE in html and "@%s/" % pcv.VERSION in html
        assert "deviceTypes:gpu" in html and "['webgpu','webgl2']" in html
        assert "xrButtons(cam)" in html                  # VR / AR button when the browser offers WebXR


def test_plan_text_cannot_break_out_of_the_script():
    html = pcv.to_html(PLAN)
    assert "</script><b>" not in html and "<\\/script><b>x" in html


def test_bad_inputs_are_refused():
    with pytest.raises(ValueError):
        pcv.asset_html("blob:x", "exe")
    for bad in ("javascript:alert(1)", "data:text/html,x"):
        with pytest.raises(ValueError):
            pcv.asset_html(bad, "model")
        with pytest.raises(ValueError):
            pcv.theater_html(bad)


def test_routes_are_signed_in_and_never_take_addresses():
    src = open(os.path.join(os.path.dirname(HERE), "routes", "blender_routes.py")).read()
    assert '@router.post("/interactive")' in src and "def interactive_page(b: InteractiveRequest, user: Dict = Depends(current_user))" in src
    body = src.split("class InteractiveRequest")[1].split("@router")[0]
    assert "url" not in body                              # the browser fills in the address; the server never takes one
    assert 'engine: str = Field(default="threejs", pattern="^(threejs|playcanvas)$")' in src


ENGINE_FILE = os.environ.get("PLAYCANVAS_ENGINE_FILE")
try:
    import playwright  # noqa: F401
    HAVE_PW = bool(ENGINE_FILE and os.path.isfile(ENGINE_FILE))
except ImportError:
    HAVE_PW = False


@pytest.mark.skipif(not HAVE_PW, reason="needs Playwright Chromium and PLAYCANVAS_ENGINE_FILE")
def test_scene_and_model_draw_without_a_graphics_card():
    import cv2
    import numpy as np
    import trimesh
    from playwright.async_api import async_playwright
    eng = open(ENGINE_FILE, "rb").read(); glb = trimesh.creation.box((1, 1, 1.5)).export(file_type="glb")
    pages = {"plan": pcv.to_html(PLAN), "model": pcv.asset_html("https://assets.test/m.glb", "model")}

    async def run():
        out = {}
        async with async_playwright() as p:
            b = await p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            for name, html in pages.items():
                pg = await b.new_page(viewport={"width": 480, "height": 270}); errs = []
                pg.on("pageerror", lambda e: errs.append(str(e)))
                await pg.route("**/playcanvas@*/build/playcanvas.min.mjs", lambda r: r.fulfill(body=eng, content_type="text/javascript"))
                await pg.route("https://assets.test/m.glb", lambda r: r.fulfill(body=glb, content_type="model/gltf-binary"))
                await pg.route("https://page.test/", (lambda h: lambda r: r.fulfill(body=h, content_type="text/html"))(html))
                await pg.goto("https://page.test/")
                for _ in range(40):
                    st = await pg.evaluate("window.__engine||null")
                    if st and st.get("frames", 0) > 5 and (name == "plan" or st.get("loaded")): break
                    await pg.wait_for_timeout(500)
                shot = await pg.screenshot(); out[name] = (st, errs, float(cv2.imdecode(np.frombuffer(shot, np.uint8), 1).std()))
            await b.close()
        return out
    for name, (st, errs, spread) in asyncio.run(run()).items():
        assert st and st["frames"] > 5 and st["device"] in ("webgl2", "webgpu"), (name, st)
        assert not errs, (name, errs)
        assert spread > 10, name                           # a real picture, not a blank canvas
