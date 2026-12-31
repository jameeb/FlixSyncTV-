"""3D Studio's code-built scenes (studio3d/codescene): plan -> scene script -> check -> preview -> fix -> film.

Run:  python -m pytest -q tests/test_codescene.py
The drawing tests need Blender (bpy, or BPY_DIR) and are skipped without it; they draw tiny films on the processor."""
import ast
import json
import os
import secrets
import subprocess
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
os.environ.setdefault("MONGO_URL", "mongodb://localhost:1")
os.environ.setdefault("DB_NAME", "codescene_test")
os.environ.setdefault("JWT_SECRET_KEY", "t3st-" + secrets.token_urlsafe(40))

from studio3d.codescene import loop, plan as planner, writer  # noqa: E402


def _blender():
    p = subprocess.run([sys.executable, "-c", "import bpy"], env=loop._env(), capture_output=True)
    return p.returncode == 0


BLENDER = _blender()
needs_blender = pytest.mark.skipif(not BLENDER, reason="Blender (bpy) is not installed here")


def _plan(**more):
    p = {"seconds": 1.0, "fps": 12, "width": 192, "height": 108, "samples": 2, "seed": 1,
         "sky": {"colour": [150, 170, 190]}, "ground": {"colour": [70, 70, 60]},
         "lights": [{"kind": "sun", "strength": 3}],
         "things": [{"kind": "block", "id": "hero", "at": [0, 0, 0], "size": [1, 1, 2], "colour": [200, 60, 40], "subject": True}],
         "camera": {"path": [[0, 0, -8, 1.5], [1, 1, -7, 1.6]], "look": "hero", "lens": 35}}
    p.update(more); return p


def test_a_plan_is_checked_before_anything_is_drawn():
    assert writer.check(_plan()) == []
    assert "the camera has no path" in writer.check(_plan(camera={}))
    assert any("unknown kind" in b for b in writer.check(_plan(things=[{"kind": "dragon"}])))
    assert any("needs a file" in b for b in writer.check(_plan(things=[{"kind": "model"}])))


def test_the_script_is_plain_python_a_person_can_edit():
    s = writer.write(_plan(titles=[{"text": "THE TITAN GUARDIAN"}]), "/lib")
    ast.parse(s)
    assert "block(id='hero'" in s and "camera(path=" in s and "title(text='THE TITAN GUARDIAN'" in s and "subject=True" in s


def test_vista_shot_words_become_a_scene():
    p = planner.from_shot({"prompt": "Night. The kaiju stomps through the city; a tower collapses, smoke and an explosion.", "camera": "orbit", "seconds": 6,
                           "characters": [{"name": "Drakehorse", "model": "/x/drake.glb"}, {"name": "Tiger"}]})
    kinds = [t["kind"] for t in p["things"]]
    assert {"city", "tower", "smoke", "fire", "debris", "model"} <= set(kinds)
    assert p["sky"]["strength"] < .5                                        # night
    assert p["camera"]["look"] == "Drakehorse" and len(p["camera"]["path"]) == 7   # orbit follows the creature
    assert p["camera"]["shake"] > 0                                           # stomping shakes the camera
    assert any("Tiger has no 3D model" in u for u in p["unplaced"])            # nobody dropped without a word
    assert next(t for t in p["things"] if t["kind"] == "tower")["falls_at"] == pytest.approx(1.8)


def test_fixes_change_only_what_was_found_wrong():
    p = _plan(camera={"path": [[0, 0, -8, 1.5]], "look": [0, 20, 0], "lens": 35}, things=[{"kind": "block", "id": "hero"}, {"kind": "smoke", "id": "bad"}])
    q, done = loop.fix(p, [{"what": "out_of_frame", "id": "hero"}])
    assert q["camera"]["look"] == "hero" and q["camera"]["lens"] == 35 and "follows hero" in done[0]
    q2, _ = loop.fix(q, [{"what": "out_of_frame", "id": "hero"}])
    assert q2["camera"]["lens"] < 35                                          # already following: widen
    q3, _ = loop.fix(p, [{"what": "too_dark", "frame": 1}])
    assert q3["exposure"] == 1.0 and q3["things"] == p["things"]
    q4, done4 = loop.fix(p, [{"what": "broken", "id": "bad", "detail": "x"}])
    assert [t["id"] for t in q4["things"]] == ["hero"] and "left out bad" in done4[0]


def test_the_measuring_finds_a_lost_subject_and_a_black_frame(tmp_path):
    import cv2
    import numpy as np
    cv2.imwrite(str(tmp_path / "0001.png"), np.zeros((20, 20, 3), np.uint8))
    rep = {"errors": [], "ids": {"o1": "hero"}, "in_view": [{"t": 0, "subjects": {"o1": {"visible": .2, "box": None, "fills": .1}}}]}
    w = {i["what"] for i in loop.look(rep, str(tmp_path), [1])}
    assert w == {"out_of_frame", "empty"}


def test_web_plans_take_no_file_paths_and_need_sign_in():
    import mongomock_motor
    import motor.motor_asyncio as _motor
    _motor.AsyncIOMotorClient = mongomock_motor.AsyncMongoMockClient
    from fastapi.testclient import TestClient
    import server
    import db as _dbmod
    _dbmod.get_db = lambda: server.db
    os.environ["STUDIO3D_ENABLED"] = "1"
    with TestClient(server.app) as c:
        assert c.post("/api/blender/render-plan", json={"plan": _plan()}).status_code in (401, 403)
        r = c.post("/api/auth/register", json={"email": f"c{secrets.token_hex(4)}@example.com", "password": "correct-horse-1", "role": "creator"})
        h = {"Authorization": f"Bearer {r.json()['access_token']}"}
        bad = _plan(things=[{"kind": "model", "id": "x", "file": "/etc/passwd"}])
        r = c.post("/api/blender/render-plan", json={"plan": bad}, headers=h)
        assert r.status_code == 400 and "asset library" in r.json()["detail"]
        r = c.post("/api/blender/render-plan", json={"plan": _plan(seconds=30, fps=24)}, headers=h)
        assert r.status_code == 400


@needs_blender
def test_the_loop_fixes_a_lost_subject_and_draws_the_film(tmp_path):
    p = _plan(camera={"path": [[0, 0, -8, 1.5], [1, 0, -8, 1.5]], "look": [0, 40, 1.5], "lens": 60},
              things=[{"kind": "block", "id": "hero", "at": [-4, 0, 0], "size": [1, 1, 2], "subject": True},
                      {"kind": "model", "id": "missing", "file": str(tmp_path / "nothing.glb")}])
    r = loop.make(p, str(tmp_path / "shot"), tries=3, preview=2, say=lambda *_: None)
    changes = [c for x in r["rounds"] for c in x.get("changed", [])]
    assert any("left out missing" in c for c in changes)                       # the broken model was named and left out
    assert any("follows hero" in c for c in changes)                           # the lost subject was found again
    assert r["issues_left"] == [] and r["video"] and os.path.getsize(r["video"]) > 1000
    assert r["frames"] == 12


@needs_blender
def test_a_tower_really_falls_and_smoke_and_fire_draw(tmp_path):
    p = _plan(seconds=1.5, things=[{"kind": "tower", "id": "t", "at": [0, 6, 0], "floors": 4, "width": 3, "floor_h": 2, "falls_at": .25, "strength": 30},
                                   {"kind": "smoke", "id": "s", "at": [3, 8, 0], "size": [3, 3, 4]}, {"kind": "fire", "id": "f", "at": [-3, 8, 0], "size": [2, 2, 3]}],
              camera={"path": [[0, 0, -14, 4], [1.5, 2, -13, 4]], "look": [0, 6, 3], "lens": 30})
    script = os.path.join(str(tmp_path), "s.py"); open(script, "w").write(writer.write(p, loop.HERE))
    rep = loop.run(script, str(tmp_path / "f"), [1, 18])
    assert rep["errors"] == [] and rep["physics"][0]["pieces"] > 20
    import cv2
    a, b = (cv2.imread(str(tmp_path / "f" / ("%04d.png" % k))) for k in (1, 18))
    assert a is not None and b is not None and float(abs(a.astype(int) - b.astype(int)).mean()) > 1.0   # the picture changed: things moved


def test_the_scene_plays_as_a_threejs_page_and_geometry_is_checked_first(tmp_path):
    import re, shutil
    from studio3d.codescene import threejs
    p = _plan(things=[{"kind": "tower", "id": "t", "at": [0, 5, 0], "falls_at": .5}, {"kind": "block", "id": "b", "at": [0, 5, 0], "size": [2, 2, 2]},
                      {"kind": "smoke", "id": "s"}, {"kind": "fire", "id": "f"}, {"kind": "debris", "id": "d"}, {"kind": "city", "id": "c"}],
              titles=[{"text": "</script><b>x"}])
    assert {"what": "inside_each_other", "id": "t", "other": "b"} in threejs.problems(p)
    assert threejs.problems(_plan()) == []
    h = threejs.to_html(p)
    assert h.count("</script>") == 2                                          # words in the plan cannot end the page's script
    if shutil.which("node"):
        js = re.findall(r"<script>(.*?)</script>", h, re.S)[0]; f = tmp_path / "s.js"; f.write_text(js)
        assert subprocess.run(["node", "--check", str(f)]).returncode == 0
