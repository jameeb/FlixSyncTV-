"""Render presets for 3D Studio's Blender RenderBridge (studio3d/render_presets.py, after BetterRender).

Run:  python -m pytest -q tests/test_render_presets.py
The Blender tests need bpy (or BPY_DIR) and are skipped without it; they render on the processor."""
import json
import os
import secrets
import subprocess
import sys
import textwrap

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "render_presets_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))

from studio3d import render_presets as rp  # noqa: E402
from studio3d import studio  # noqa: E402
from studio3d.codescene import loop  # noqa: E402

BLENDER = subprocess.run([sys.executable, "-c", "import bpy"], env=loop._env(), capture_output=True).returncode == 0
needs_blender = pytest.mark.skipif(not BLENDER, reason="Blender (bpy) is not installed here")


def test_builtins_are_complete_and_valid():
    for name, s in rp.BUILTIN.items():
        clean, bad = rp.check(s)
        assert bad is None, (name, bad)
        assert set(s) == set(rp.FIELDS) - {"time_limit"}, name
    assert rp.BUILTIN["draft"]["samples"] < rp.BUILTIN["standard"]["samples"] < rp.BUILTIN["final"]["samples"]


@pytest.mark.parametrize("bad", [{"samples": 0}, {"samples": 10 ** 6}, {"denoiser": "MAGIC"}, {"camera_cull": "yes"},
                                 {"bounces": True}, {"rm_rf": 1}, {"tile_size": "big"}, "not a dict"])
def test_check_refuses_unknown_and_out_of_range(bad):
    clean, why = rp.check(bad)
    assert clean is None and why


def test_resolve_caps_samples_and_applies_one_off_changes():
    r = rp.resolve("final", {"bounces": 6}, max_samples=20)
    assert r["samples"] == 20 and r["bounces"] == 6 and r["min_samples"] <= 20
    assert rp.resolve(None)["samples"] == rp.BUILTIN["standard"]["samples"]
    with pytest.raises(ValueError):
        rp.resolve("nope")
    with pytest.raises(ValueError):
        rp.resolve("draft", {"samples": -1})


def test_saved_presets_persist_per_person(tmp_path):
    d = str(tmp_path)
    rp.save(d, "alice", "My look", {"samples": 24, "bounces": 6})
    assert rp.load(d, "alice")["My look"] == {"samples": 24, "bounces": 6}
    assert rp.load(d, "bob") == {}                      # one person's presets are not another's
    r = rp.resolve("My look", None, rp.load(d, "alice"), max_samples=32)
    assert r["samples"] == 24 and r["bounces"] == 6 and r["denoise"] is True   # built on the standard preset
    with pytest.raises(ValueError):
        rp.save(d, "alice", "final", {"samples": 4})    # built-in names are taken
    with pytest.raises(ValueError):
        rp.save(d, "alice", "../../etc/passwd", {"samples": 4})
    with pytest.raises(ValueError):
        rp.save(d, "alice", "x", {"samples": 999})
    assert rp.delete(d, "alice", "My look") and not rp.delete(d, "alice", "My look")
    assert os.listdir(d) == ["alice.json"]              # names are made safe; nothing outside the folder


def test_a_person_cannot_escape_the_preset_folder(tmp_path):
    rp.save(str(tmp_path), "../../evil", "a", {"samples": 2})
    assert all(os.path.dirname(os.path.join(str(tmp_path), f)) == str(tmp_path) for f in os.listdir(tmp_path))


def test_job_check_refuses_bad_render_settings():
    base = {"actor": "tiger", "act": sorted(__import__("studio3d.shots", fromlist=["SHOTS"]).SHOTS)[0], "frames": 1}
    assert studio.problem(dict(base, render=rp.resolve("draft"))) is None
    assert "render preset" in studio.problem(dict(base, render={"samples": 4}))            # incomplete
    assert "render preset" in studio.problem(dict(base, render=dict(rp.resolve("draft"), samples=10 ** 6)))
    assert "render preset" in studio.plan_problem({"camera": {"path": [[0, 0, -5, 1]]}, "render": {"evil": 1}})


def test_routes_register_presets_and_keep_the_site_cap():
    src = open(os.path.join(os.path.dirname(HERE), "routes", "blender_routes.py")).read()
    for path in ('@router.get("/render-presets")', '@router.post("/render-presets")', '@router.delete("/render-presets/{name}")'):
        assert path in src
    assert "SITE_MAX_SAMPLES = 32" in src and 'plan.pop("render", None)' in src   # raw render settings from a plan are dropped
    for fn in ("list_render_presets", "save_render_preset", "delete_render_preset"):
        body = src.split("def " + fn)[1].split("\n\n")[0]
        assert "Depends(current_user)" in body.split(")")[0] + body.split("\n")[0], fn   # signed-in only


SCRIPT = textwrap.dedent("""
    import json, os, sys
    sys.path.insert(0, sys.argv[1])
    import bpy, render_presets as rp
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    bpy.ops.mesh.primitive_cube_add(); cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); S.collection.objects.link(cam)
    S.camera = cam; cam.location = (0, -6, 1); cam.rotation_euler = (1.45, 0, 0)
    S.render.resolution_x = 64; S.render.resolution_y = 36
    got = rp.install()
    c = S.cycles; cube = [o for o in S.objects if o.type == 'MESH'][0]
    cull = getattr(cube, 'use_camera_cull', None)
    if cull is None and hasattr(cube, 'cycles'): cull = getattr(cube.cycles, 'use_camera_cull', None)
    S.render.filepath = os.path.join(sys.argv[2], 'f.png'); bpy.ops.render.render(write_still=True)
    print('RESULT', json.dumps(dict(device=c.device, samples=c.samples, bounces=c.max_bounces, persistent=S.render.use_persistent_data,
          scene_cull=getattr(c, 'use_camera_cull', None), cube_cull=cull, percent=S.render.resolution_percentage,
          preview=getattr(c, 'preview_samples', None), applied=got is not None, png=os.path.isfile(S.render.filepath))))
""")


def _run(tmp_path, settings=None, gpu=False):
    f = tmp_path / "s.py"; f.write_text(SCRIPT)
    env = loop._env(); env.pop(rp.ENV, None); env.pop("CREATORONE_RENDER_GPU", None)
    if settings: env.update(rp.env_for(settings))
    if gpu: env["CREATORONE_RENDER_GPU"] = "1"
    p = subprocess.run([sys.executable, str(f), os.path.join(os.path.dirname(HERE), "studio3d"), str(tmp_path)], env=env,
                       capture_output=True, text=True, timeout=600)
    line = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    assert line, p.stdout[-2000:] + p.stderr[-2000:]
    return json.loads(line[0][7:])


@needs_blender
def test_blender_gets_the_preset_and_renders_on_the_processor(tmp_path):
    r = _run(tmp_path, rp.resolve("draft", {"samples": 3}))
    assert r["applied"] and r["png"]
    assert r["device"] == "CPU" and r["samples"] == 3 and r["bounces"] == 3 and r["percent"] == 50
    assert r["persistent"] is True and r["scene_cull"] is True and r["cube_cull"] is True
    assert r["preview"] == 3                              # draft is routed to both the final render and the viewport


@needs_blender
def test_gpu_switch_still_renders_when_there_is_no_card(tmp_path):
    r = _run(tmp_path, rp.resolve("draft", {"samples": 2}), gpu=True)
    assert r["png"] and r["device"] in ("CPU", "GPU")      # no card here -> it falls back to the processor and still draws


@needs_blender
def test_no_preset_changes_nothing(tmp_path):
    r = _run(tmp_path)
    assert not r["applied"] and r["png"]
