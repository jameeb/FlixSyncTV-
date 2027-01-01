"""3D Builder stage for CreatorOne: scene layout, blocking, poses and cameras built as one saved 3D world, then rendered
camera by camera as the guide video for the CreatorOne Video Generation Model.

Uses topview-3d-cli (Topview 3D Builder, Apache-2.0; built-in assets CC BY 4.0, (c) Topview) installed as a package, unmodified,
and driven through its command line. Its own final step (sending renders to a cloud video service) is not used: the renders go
to CreatorOne's own model (creatorone_model). Everything here runs locally on CPU (headless Chromium, software WebGL).

What it gives VISTA:
  build(dir, scene)      characters, props, poses, cameras (with keyframed moves) from one plain scene description
  check(dir)             the builder's own measurements: floating / sinking characters, subjects out of frame, bad numbers
  guide(dir, camera, seconds, fps, out)   that camera's view as an .mp4 whose length IS the scene's timeline
Limits of the builder itself (stated, not hidden): 121 static poses and root keyframes only - limbs never animate. Walking,
drinking and creature motion stay with 3D Studio's rigged Blender animation (studio3d/studio.py).
Environment: TOPVIEW3D_CLI (command, default "topview-3d-cli"); the package's own TOPVIEW3D_CACHE_DIR etc. pass through."""
import glob
import json
import os
import shlex
import subprocess
import tempfile


class BuilderError(RuntimeError):
    pass


def _cli(*args, stdin=None, timeout=1800, report=False):
    cmd = shlex.split(os.environ.get("TOPVIEW3D_CLI", "topview-3d-cli")) + [str(a) for a in args]
    p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
    try: out = json.loads(p.stdout) if p.stdout.strip() else {}
    except json.JSONDecodeError: out = {"raw": p.stdout[-2000:]}
    if p.returncode not in ((0, 1) if report else (0,)) or (out.get("ok") is False and not report) or not isinstance(out, dict) or "raw" in out:
        raise BuilderError("3D Builder %s failed: %s" % (args[0], (out.get("error") or out.get("raw") or p.stderr)[:1500] if isinstance(out, dict) else p.stderr[-1500:]))
    return out


def _seq(d): return _cli("project", "status", d)["project"]["sceneSequence"] if "project" in _cli("project", "status", d) else _cli("document", "get", d, "--summary").get("sceneSequence")


def _json(obj):
    f = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False); json.dump(obj, f); f.close(); return f.name


def character_ids():
    return {a["name"].lower(): a["id"] for a in _cli("asset", "list", "--kind", "character")["assets"]}


def build(d, scene):
    """scene = {"characters": [{"id", "asset" (name or libraryId), "pose"?, "position": {x,y,z}, "rotation": {y}}],
                "props": [{"id", "primitive": {kind, parameters}, "position", "scale"?}],
                "cameras": [{"id", "preset", "position", "target", "fov"?, "move": [[frame, {"position", "target"?}], ...]}],
                "moves": {nodeId: [[frame, {x,y,z}], ...]}}    moves = root keyframes (slides), the only motion the builder has."""
    os.makedirs(d, exist_ok=True); _cli("project", "init", d, "--force"); ids = character_ids(); ch = []
    for c in scene.get("characters", []):
        lib = c["asset"] if c["asset"].startswith("a3d_") else ids.get(c["asset"].lower())
        if not lib: raise BuilderError("no built-in character called %s (have: %s)" % (c["asset"], ", ".join(ids)))
        ch.append(dict(action="add_library", kind="characters", libraryId=lib, nodeId=c["id"], name=c.get("name", c["id"]), position=c.get("position", {}), rotation=c.get("rotation", {})))
    for p in scene.get("props", []):
        ch.append(dict(action="add_primitive", nodeId=p["id"], name=p.get("name", p["id"]), primitive=p["primitive"], position=p.get("position", {}), **({"scale": p["scale"]} if "scale" in p else {})))
    for k in scene.get("cameras", []):
        ch.append(dict(action="add_camera", nodeId=k["id"], name=k.get("name", k["id"]), presetId=k.get("preset", "front-medium"), fov=k.get("fov", 50),
                       view=dict(mode="world", position=k["position"], target=k["target"])))
    if ch: r = _cli("node", "batch", d, _json({"changes": ch}))
    poses = [dict(nodeId=c["id"], poseId=c["pose"]) for c in scene.get("characters", []) if c.get("pose")]
    if poses: _cli("pose", "batch", d, _json({"items": poses}))
    curves = []
    for k in scene.get("cameras", []):
        if k.get("move"): curves.append((k["id"], "transform.position", [(f, v["position"]) for f, v in k["move"]]))
    for n, keys in (scene.get("moves") or {}).items(): curves.append((n, "transform.position", keys))
    if curves:
        ops = []
        for n, path, keys in curves:
            fc = [{"id": "%s-%s-%d" % (n, path.split(".")[-1], i), "t": ["node", n], "p": path, "i": i, "k": [[int(f), float(v["xyz"[i]]), "linear"] for f, v in keys]} for i in range(3)]
            ops.append({"kind": "director.fcurves.set", "entityId": "fcurves__" + n, "payload": {"version": 1, "encoding": "compact-v1", "fcurves": fc}})
        _cli("document", "apply", d, _json({"operations": ops}))
    _cli("document", "validate", d); return status(d)


def status(d): return _cli("project", "status", d)


def check(d, frames=(0,), camera=None):
    a = ["evaluate", d, "--frames", ",".join(str(f) for f in frames)] + (["--camera", camera] if camera else [])
    r = _cli(*a, report=True); issues = list(r.get("evaluation", {}).get("issues", [])) + list(r.get("geometry", {}).get("issues", []))
    return {"ok": not [i for i in issues if i.get("severity") != "warning"], "issues": issues, "frames": r.get("evaluation", {}).get("frames", [])}


def guide(d, camera, seconds, fps, out, width=1280, height=720, chunk=9):
    """Render `camera` for the scene's timeline and join it as `out` (.mp4). The builder's timeline runs at 24 frames a second;
    frames are taken at `fps` and the video plays at `fps`, so its length is exactly `seconds`. The renderer takes at most 9 frames a call."""
    n = int(round(seconds * fps)) + 1; tl = [round(i * 24 / fps) for i in range(n)]; work = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); k = 0
    for s in range(0, n, chunk):
        r = _cli("render", d, _json(dict(frames=tl[s:s + chunk], cameraNodeId=camera, width=width, height=height)))
        run = r.get("outputDir") or r.get("dir") or r.get("render", {}).get("dir")
        if not run:
            runs = sorted(glob.glob(os.path.join(d, ".topview-3d", "renders", "*")), key=os.path.getmtime); run = runs[-1]
        for f in tl[s:s + chunk]:
            src = os.path.join(run, "frame-%d.png" % f)
            if not os.path.isfile(src): raise BuilderError("render gave no frame %d" % f)
            os.replace(src, os.path.join(work, "%06d.png" % k)); k += 1
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", os.path.join(work, "%06d.png"), "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "16", "-pix_fmt", "yuv420p", out], check=True)
    return {"video": os.path.abspath(out), "frames": k, "seconds": (k - 1) / fps, "camera": camera}
