"""Integration tests against the real neighbouring code.
Run: python3 tests/test_integration.py <flixsynctv_repo> <openshot_edl_importer.py> [results.json]"""
import ast
import copy
import importlib.util
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))                       # project-files layout
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))  # FlixSyncTV backend/tests/creatorone_camera
sys.path.insert(0, HERE)

from creatorone_camera.adapters import (classify_beat, sacarr_plan, storyboard_to_scene,  # noqa: E402
                                         runtime_camera_block, write_package)
from creatorone_camera.evaluate import evaluate  # noqa: E402
from creatorone_camera.export import blender_script  # noqa: E402
from creatorone_camera.planner import plan_scene  # noqa: E402
from scenarios import SCENES  # noqa: E402

REPO, EDL_PY = sys.argv[1], sys.argv[2]
RES = []


def check(name, fn):
    try:
        RES.append({"test": name, "pass": True, "detail": fn()})
    except AssertionError as e:
        RES.append({"test": name, "pass": False, "detail": str(e)})


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


sac = load(os.path.join(REPO, "backend/services/sacarr_orchestrator.py"), "sacarr_orchestrator")


def t_sacarr_release():
    mm = sac.MiniMaxInterpreter()
    g = mm.interpret("A giant monster fights another monster in the city harbour, wide shot", {"duration": 20})
    d = g.model_dump(mode="json")
    d["elements"] = [
        {"element_id": "titan", "element_type": "character", "properties": {"kind": "kaiju", "height": 100, "position": [0, 0, 0]}},
        {"element_id": "rival", "element_type": "character", "properties": {"kind": "kaiju", "height": 80, "position": [180, 0, 0]}},
        {"element_id": "soldier", "element_type": "prop", "properties": {"position": [-20, 0, -300], "height": 1.8}},
        {"element_id": "soldier2", "element_type": "prop", "properties": {"position": [150, 0, -260], "height": 1.8}},
    ]
    d["keyframes"] = [{"beat": "scale_reveal", "subject": "titan", "duration": 6},
                      {"beat": "fight", "subjects": ["titan", "rival"], "duration": 5},
                      {"beat": "impact", "subjects": ["rival", "titan"], "duration": 4, "impact_at": 2.4},
                      {"beat": "hero_pose", "subject": "titan", "duration": 4}]
    out = sacarr_plan(d, genre="kaiju")
    assert out["status"] == "released", out["audit"]
    # camera elements validate against the real SceneElement / SceneGraph models
    els = [sac.SceneElement(**e) for e in out["camera_elements"]]
    d2 = copy.deepcopy(d)
    d2["elements"] += [e.model_dump(mode="json") for e in els]
    g2 = sac.SceneGraph(**d2)
    assert "cameras" in sac.OpenClawOrchestrator.DOMAIN_OWNERSHIP["blender"]
    again = sacarr_plan(d, genre="kaiju")
    assert again["audit"]["plan_hash"] == out["audit"]["plan_hash"]
    return {"status": out["status"], "camera_elements": len(els), "graph_elements": len(g2.elements),
            "attempts": out["audit"]["attempts"], "magnus": out["audit"]["magnus_review"]}


def t_sacarr_blocks_bad_input():
    d = {"intent_category": "action", "elements": [
        {"element_id": "titan", "element_type": "character", "properties": {"kind": "kaiju", "height": 100, "position": [0, 0, 0]}}],
        "keyframes": [{"beat": "scale_reveal", "subject": "titan", "duration": 6}], "input_hash": "x"}
    out = sacarr_plan(d, genre="kaiju")  # no human-scale reference anywhere: the kaiju scale rule cannot be met
    assert out["status"] == "blocked" and not out["camera_elements"], out["status"]
    return {"status": out["status"], "attempts": len(out["audit"]["attempts"]), "magnus": out["audit"]["magnus_review"]}


def t_sacarr_defaults_from_text_only():
    g = sac.MiniMaxInterpreter().interpret("Two people argue in a small kitchen", {"duration": 12})
    out = sacarr_plan(g)
    assert out["status"] == "released", out["audit"]
    return {"genre_used": out["plan"].profile.key, "defaults_used_for": out["audit"]["defaults_used_for"],
            "shots": len(out["camera_elements"])}


STORY = {"title": "Harbour test storyboard", "genre": "kaiju",
         "characters": [{"id": "titan", "kind": "kaiju", "height": 100, "position": [0, 0, 0]},
                        {"id": "rival", "kind": "kaiju", "height": 80, "position": [180, 0, 0]}],
         "foreground": [{"id": "soldier", "pos": [-20, 0, -300], "height": 1.8},
                        {"id": "soldier2", "pos": [150, 0, -260], "height": 1.8}],
         "shots": [{"id": "S1", "description": "Aerial view of the harbour skyline at dawn.", "characters": ["titan"], "duration": 5},
                   {"id": "S2", "description": "The titan rises from the water and towers over the soldiers.", "characters": ["titan"], "duration": 6},
                   {"id": "S3", "description": "The two giants clash in the harbour.", "characters": ["titan", "rival"], "duration": 5},
                   {"id": "S4", "description": "The titan's tail slams into the rival.", "characters": ["rival", "titan"], "duration": 4},
                   {"id": "S5", "description": "The titan roars.", "characters": ["titan"], "duration": 4}]}


def t_storyboard():
    sc = storyboard_to_scene(STORY)
    kinds = [b["kind"] for b in sc["beats"]]
    assert kinds == ["geography", "scale_reveal", "fight", "impact", "hero_pose"], kinds
    assert set(sc["subjects"]) == {"titan", "rival"}  # nothing added
    p = plan_scene(sc)
    r = evaluate(p)
    assert r["all_pass"], {k: v["failures"] for k, v in r["checks"].items() if not v["pass"]}
    return {"kinds": kinds, "eval": f"{r['passed']}/{r['total']}"}


def t_classifier_table():
    cases = {"She whispers through tears": "emotional", "He says \"get out\"": "dialogue",
             "The tower collapses into the street": "destruction", "Ren powers up, aura blazing": "power_up",
             "The thief sprints across the roof": "chase", "A figure suddenly appears behind her": "scare"}
    got = {k: classify_beat(k, 2) for k in cases}
    assert got == cases, got
    return len(cases)


def t_edl_with_openshot_regexes():
    src = open(EDL_PY).read()
    tree = ast.parse(src)
    rx = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") in ("title_regex", "clips_regex", "clip_name_regex", "source_regex"):
            call = node.value
            rx[node.targets[0].id] = re.compile(ast.literal_eval(call.args[0]))
    assert len(rx) == 4
    p = plan_scene(copy.deepcopy(SCENES["drama"]))
    with tempfile.TemporaryDirectory() as td:
        info = write_package(p, td, render=True, width=160, height=90)
        text = open(os.path.join(td, "cinema_studios.edl")).read()
        events, names, sources = [], [], []
        for line in text.splitlines():
            for r in rx["clips_regex"].findall(line):
                events.append(r)
            names += rx["clip_name_regex"].findall(line)
            sources += rx["source_regex"].findall(line)
        assert rx["title_regex"].findall(text)[0].strip() == p.scene["title"]
        assert len(events) == len(p.shots) and len(sources) == len(p.shots), (len(events), len(p.shots))
        for (idx, tape, typ, et, s_in, s_out, r_in, r_out), src_f, shot in zip(events, sources, p.shots):
            assert tape == "AX" and typ == "V" and et == "C"
            f = lambda tc: (lambda h, m, s, fr: ((h * 60 + m) * 60 + s) * 24 + fr)(*map(int, tc.split(":")))
            assert f(r_out.strip()) - f(r_in.strip()) == shot["frames"]
            assert os.path.exists(os.path.join(td, src_f.strip())), src_f
        files = sorted(os.listdir(os.path.join(td, "shots")))
    return {"events": len(events), "package_files": len(files), "all_pass": info["all_pass"]}


def t_blender_script_compiles():
    p = plan_scene(copy.deepcopy(SCENES["fantasy_epic"]))
    code = blender_script(p.paths[0])
    compile(code, "blender_cam.py", "exec")
    return {"lines": code.count("\n"), "note": "syntax only; not run inside Blender"}


def t_packet_block():
    p = plan_scene(copy.deepcopy(SCENES["pure_anime"]))
    b = runtime_camera_block(p.shots[1], p.paths[1])
    s = json.dumps(b)
    assert len(b["conditioning"]["extrinsics_rel"]) == p.shots[1]["frames"]
    return {"bytes": len(s), "move": b["move"]}


for n, fn in list(globals().items()):
    if n.startswith("t_"):
        check(n[2:], fn)
for r in RES:
    print(("PASS " if r["pass"] else "FAIL ") + r["test"], "" if r["pass"] else r["detail"])
ok = sum(r["pass"] for r in RES)
print(f"{ok}/{len(RES)} integration tests passed")
if len(sys.argv) > 3:
    json.dump({"passed": ok, "total": len(RES), "results": RES}, open(sys.argv[3], "w"), indent=1, default=str)
sys.exit(0 if ok == len(RES) else 1)
