"""CreatorOne Graphics Core (graphics_core, wgpu): the same picture from the shader and from NumPy, a working
fallback without any graphics hardware, and the render bridge / OmniRender using it.

Run:  python -m pytest -q tests/test_graphics_core.py
The shader tests need wgpu and some adapter (a card, or Mesa's llvmpipe software adapter); skipped without one."""
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import graphics_core as gc  # noqa: E402


def _use(mode):
    os.environ["CREATORONE_GRAPHICS"] = mode; gc._STATE.clear()


def _soft():
    _use("software"); ok = gc.info()["backend"] == "wgpu"; _use("numpy"); return ok


SOFT = _soft()
needs_adapter = pytest.mark.skipif(not SOFT, reason="no wgpu adapter here (install wgpu + mesa-vulkan-drivers)")
rng = np.random.default_rng(7)
FG = rng.integers(0, 256, (90, 160, 4)).astype(np.float32)
BG = rng.integers(0, 256, (90, 160, 3)).astype(np.float32)


def teardown_module():
    _use("auto")


def test_default_is_numpy_without_permission():
    os.environ.pop("CREATORONE_GPU", None); _use("auto")
    assert gc.info()["backend"] == "numpy"          # no graphics card is touched unless the server allows it


def test_over_matches_plain_alpha_math():
    _use("numpy")
    a = FG[..., 3:] / 255
    want = np.clip(FG[..., :3] * a + BG * (1 - a) + 1e-4, 0, 255).astype(np.uint8)
    assert np.array_equal(gc.over(FG, BG), want)
    one = gc.over(FG, [10, 20, 30]); assert one.shape == (90, 160, 3) and one.dtype == np.uint8
    opaque = FG.copy(); opaque[..., 3] = 255; assert np.array_equal(gc.over(opaque, BG), FG[..., :3].astype(np.uint8))


def test_match_moves_colour_toward_reference():
    _use("numpy")
    m = np.ones(BG.shape[:2], bool); o = gc.match(BG, m, [100, 120, 140], [10, 10, 10], 1.0).astype(np.float32)
    assert np.allclose(o.reshape(-1, 3).mean(0), [100, 120, 140], atol=1.5)
    assert np.allclose(o.reshape(-1, 3).std(0), [10, 10, 10], atol=1.5)
    assert np.array_equal(gc.match(BG, m, [0, 0, 0], [1, 1, 1], 0.0), np.clip(BG + 1e-4, 0, 255).astype(np.uint8))


def test_blur_matches_opencv():
    import cv2
    _use("numpy")
    a = gc.blur(BG, 1.5); k, r = gc._kernel(1.5)
    b = cv2.sepFilter2D(BG, -1, k, k, borderType=cv2.BORDER_REPLICATE)
    assert np.abs(a - b).max() < 1e-2


@needs_adapter
@pytest.mark.parametrize("op", ["over", "match", "blur"])
def test_shader_gives_the_same_picture_as_numpy(op):
    m = np.zeros(BG.shape[:2], bool); m[20:60, 30:120] = True
    run = {"over": lambda: gc.over(FG, BG), "match": lambda: gc.match(BG, m, [90, 100, 110], [25, 30, 35], .7),
           "blur": lambda: gc.blur(BG, 2.0)}[op]
    _use("numpy"); a = run().astype(np.float32)
    _use("software"); assert gc.info()["backend"] == "wgpu"; b = run().astype(np.float32)
    _use("numpy")
    assert np.abs(a - b).max() <= (1.0 if op != "blur" else 1e-2)


def test_missing_adapter_falls_back_to_numpy(monkeypatch):
    import builtins
    real = builtins.__import__
    monkeypatch.setattr(builtins, "__import__", lambda n, *a, **k: (_ for _ in ()).throw(ImportError()) if n == "wgpu" else real(n, *a, **k))
    _use("gpu"); i = gc.info(); assert i["backend"] == "numpy" and "wgpu" in i["device"]
    assert gc.over(FG, BG).shape == (90, 160, 3)
    _use("numpy")


def test_render_bridge_and_omnirender_use_it():
    root = os.path.dirname(HERE)
    assert "graphics_core.over(" in open(os.path.join(root, "studio3d", "studio.py")).read()
    assert "graphics_core.over(" in open(os.path.join(root, "omnirender", "engines.py")).read()
    src = open(os.path.join(root, "routes", "blender_routes.py")).read()
    assert '@router.get("/graphics-core")' in src and "def graphics_core_info(user: Dict = Depends(current_user))" in src
