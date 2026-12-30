"""Writes a scene script (plain Python for Blender) from a scene plan.

The plan is what VISTA (or a person in 3D Studio) decides: what is in the scene, how it moves, where the
camera goes. The script is what gets drawn. A person can open the script, change any line and draw it again:
procedural code and AI-made assets end up in the same file.

Plan (all keys optional except camera):
  {"seconds": 6, "fps": 24, "width": 1280, "height": 720, "samples": 16, "exposure": 0, "seed": 1,
   "sky": {"colour": [r,g,b], "strength": 1, "fog": 0},
   "ground": {"colour": [r,g,b]},
   "lights": [{"kind": "sun"|"lamp", ...}],
   "things": [{"kind": "model"|"block"|"city"|"tower"|"smoke"|"fire"|"debris", "id": "...", ...}],
   "camera": {"path": [[t,x,y,z],...], "look": [x,y,z] or "id", "lens": 35, "lens_keys": [...], "shake": 0, "cuts": [...]},
   "titles": [{"text": "...", "at_time": 0, "hold": 2}]}
"""
import json

KINDS = {"model", "creature", "block", "city", "tower", "smoke", "fire", "debris"}
LIGHTS = {"sun", "lamp"}


def _args(d, drop=("kind",)):
    return ", ".join("%s=%r" % (k, v) for k, v in d.items() if k not in drop)        # Python literals (True, None), not JSON


def check(plan):
    """what is wrong with a plan, before anything is drawn (an empty list when nothing is)"""
    bad = []
    if not isinstance(plan, dict): return ["the plan is not a dictionary"]
    cam = plan.get("camera") or {}
    if not cam.get("path"): bad.append("the camera has no path")
    for i, p in enumerate(cam.get("path") or []):
        if len(p) != 4: bad.append("camera key %d is not [t, x, y, z]" % i)
    s = plan.get("seconds", 4)
    if not (0 < s <= 120): bad.append("seconds must be between 0 and 120")
    for i, t in enumerate(plan.get("things", [])):
        if t.get("kind") not in KINDS: bad.append("thing %d: unknown kind %r (known: %s)" % (i, t.get("kind"), ", ".join(sorted(KINDS))))
        if t.get("kind") == "model" and not t.get("file"): bad.append("thing %d: a model needs a file" % i)
        if t.get("kind") == "creature" and not t.get("rig"): bad.append("thing %d: a creature needs its rig folder" % i)
    for i, l in enumerate(plan.get("lights", [])):
        if l.get("kind") not in LIGHTS: bad.append("light %d: unknown kind %r" % (i, l.get("kind")))
    return bad


def write(plan, lib_dir):
    """the scene script for a plan"""
    L = ["# CreatorOne 3D Studio scene script. Change any line and draw it again.",
         "import sys; sys.path.insert(0, %s)" % json.dumps(lib_dir),
         "from bscene import *",
         "scene(seconds=%s, fps=%s, width=%s, height=%s, samples=%s, exposure=%s, seed=%s)" % (
             plan.get("seconds", 4), plan.get("fps", 24), plan.get("width", 1280), plan.get("height", 720), plan.get("samples", 16), plan.get("exposure", 0.0), plan.get("seed", 0)),
         "sky(%s)" % _args(plan.get("sky", {}), ()),
         "ground(%s)" % _args(plan.get("ground", {}), ())]
    for l in plan.get("lights", [{"kind": "sun"}]):
        L.append("%s(%s)" % (l["kind"], _args(l)))
    for t in plan.get("things", []):
        L.append("%s(%s)" % (t["kind"], _args(t)))
    L.append("camera(%s)" % _args(plan["camera"], ()))
    for t in plan.get("titles", []):
        L.append("title(%s)" % _args(t, ()))
    L.append("import json, sys as _s; _o = _s.argv[_s.argv.index('--') + 1]; _f = json.loads(_s.argv[_s.argv.index('--') + 2])")
    L.append("report_only(_o) if _f == 'report' else render(_o, frames=_f or None)")
    return "\n".join(L) + "\n"
