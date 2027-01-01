"""3D Studio's working part: a job goes in, Blender draws it on plain processors, a film comes out. VISTA and the website both use this, so there is one engine and not two.

scene = {"actor": "tiger" | None, "act": one of SHOTS, "model": path of a .glb/.obj/.stl/.ply file | None, "move": "orbit" | "push_in" | "still", "frames": n, "width": 640, "samples": 12, "hairs": 200000, "ground": [r, g, b]}"""
import glob, json, os, subprocess, sys, tempfile, threading, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__)); KINDS = (".glb", ".gltf", ".obj", ".stl", ".ply"); MOVES = ("orbit", "push_in", "still"); MAX_FRAMES, MAX_WIDTH, MAX_SAMPLES, MAX_HAIRS = 1440, 1920, 128, 1000000
_env = lambda: dict(os.environ, PYTHONPATH=os.pathsep.join(x for x in (os.environ.get("BPY_DIR"), os.environ.get("PYTHONPATH")) if x)); _ok = None


def check():
    """-> None when Blender really answers on this machine, otherwise the reason it cannot be used"""
    global _ok
    if _ok: return None
    try: p = subprocess.run([sys.executable, "-c", "import bpy; print(bpy.app.version_string)"], env=_env(), capture_output=True, text=True, timeout=120)
    except Exception as e: return f"Blender did not start: {e}"
    if p.returncode: return "Blender is not installed on this machine (pip install bpy==5.2.6, or set BPY_DIR)"
    _ok = True; return None


def problem(scene):
    """-> None or what is wrong with this scene, before anything is spent on it"""
    from .shots import SHOTS
    if not isinstance(scene, dict): return "no scene for 3D Studio in this shot"
    if "plan" in scene: return plan_problem(scene["plan"])
    a, m = scene.get("actor"), scene.get("model")
    if bool(a) == bool(m): return "a scene needs either an actor or a 3D model file"
    if a and a != "tiger": return f"3D Studio has no actor called {a}"
    if a and scene.get("act") not in SHOTS: return f"the {a} cannot do that yet; it can: " + ", ".join(SHOTS)
    if m and (not str(m).lower().endswith(KINDS) or not os.path.isfile(m)): return "the 3D model file is missing or not one of " + " ".join(KINDS)
    if m and scene.get("move", "orbit") not in MOVES: return "the camera can: " + ", ".join(MOVES)
    for k, lo, hi in (("frames", 1, MAX_FRAMES), ("width", 160, MAX_WIDTH), ("samples", 1, MAX_SAMPLES), ("hairs", 1000, MAX_HAIRS)):
        if k in scene and not (isinstance(scene[k], int) and not isinstance(scene[k], bool) and lo <= scene[k] <= hi): return f"{k} must be a whole number from {lo} to {hi}"
    if a and scene.get("frames", 1) > SHOTS[scene["act"]]: return f"'{scene['act']}' lasts {SHOTS[scene['act']]} frames at most"
    if "render" in scene:   # a render preset (render_presets.py): every setting known and in range
        from . import render_presets
        clean, bad = render_presets.check(scene["render"])
        if bad: return "render preset: " + bad
        if set(render_presets.BUILTIN["standard"]) - set(clean): return "render preset: incomplete settings"
    return None


def plan_problem(plan):
    """a scene plan (codescene): the same limits as every other 3D Studio film"""
    from .codescene import writer
    bad = writer.check(plan)
    if bad: return bad[0]
    n = round(plan.get("seconds", 4) * plan.get("fps", 24))
    if n > MAX_FRAMES: return f"a film is {MAX_FRAMES} frames at most"
    if not (160 <= plan.get("width", 1280) <= MAX_WIDTH): return f"width must be from 160 to {MAX_WIDTH}"
    if not (1 <= plan.get("samples", 16) <= MAX_SAMPLES): return f"samples must be from 1 to {MAX_SAMPLES}"
    if "render" in plan:
        from . import render_presets
        clean, bad = render_presets.check(plan["render"])
        if bad: return "render preset: " + bad
    for t in plan.get("things", []):
        f = t.get("file")
        if t.get("kind") == "model" and (not str(f).lower().endswith(KINDS + (".fbx",)) or not os.path.isfile(str(f))): return f"the 3D model file for {t.get('id', 'a model')} is missing"
    return None


def draw_plan(plan, output, progress=lambda done, total: None, stop=lambda: False, say=lambda *_: None):
    """plan -> scene script -> check -> preview -> fix -> film (studio3d/codescene/loop.py)"""
    import shutil
    from .codescene import loop
    w = plan_problem(plan) or check()
    if w: raise RuntimeError(w)
    d = tempfile.mkdtemp(prefix="codescene_")
    try:
        r = loop.make(plan, d, say=say)
        if not r.get("video"): raise RuntimeError("3D Studio could not draw this scene: " + "; ".join(str(i) for i in r.get("issues_left", [])[:3]))
        shutil.copyfile(r["video"], output); script = open(r["script"]).read()
    finally:
        shutil.rmtree(d, ignore_errors=True)
    progress(1, 1)
    return {"engine": "studio3d_codescene", "frames": r.get("frames"), "rounds": r["rounds"], "script": script, "issues_left": r["issues_left"]}


def draw(scene, output, progress=lambda done, total: None, stop=lambda: False):
    """Draws every frame or raises; a film with missing frames is never handed over."""
    import cv2, numpy as np
    if "plan" in scene: return draw_plan(scene["plan"], output, progress, stop)
    w = problem(scene) or check()
    if w: raise RuntimeError(w)
    n, W = scene.get("frames", 48), scene.get("width", 640) // 2 * 2; H = W * 9 // 16 // 2 * 2
    with tempfile.TemporaryDirectory() as d:
        if scene.get("actor"): cmd = [os.path.join(HERE, "render3d.py"), scene["act"], "0", str(n), "1", d, str(W), str(scene.get("samples", 12)), str(scene.get("hairs", 200000))]; name = scene["act"]
        else: cmd = [os.path.join(HERE, "model3d.py"), os.path.abspath(scene["model"]), scene.get("move", "orbit"), str(n), d, str(W), str(scene.get("samples", 12))]; name = "model"
        with open(os.path.join(d, "log"), "w+") as log:
            env = _env()
            if isinstance(scene.get("render"), dict):   # render preset (render_presets.py), already checked by the route
                from . import render_presets; env.update(render_presets.env_for(scene["render"]))
            p = subprocess.Popen([sys.executable] + cmd, env=env, cwd=d, stdout=log, stderr=log)
            while p.poll() is None:
                if stop(): p.kill(); p.wait(); raise RuntimeError("stopped")
                progress(len(glob.glob(d + f"/{name}_*.png")), n); time.sleep(.5)
            log.seek(0); tail = log.read()[-600:]
        F = [d + f"/{name}_{i:04d}.png" for i in range(n)]
        if p.returncode or not all(os.path.exists(f) for f in F): raise RuntimeError(f"3D Studio drew {sum(os.path.exists(f) for f in F)} of {n} frames: {tail}")
        g = np.array(scene.get("ground", [66, 80, 70])[::-1], np.float32); q = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", output], stdin=subprocess.PIPE)
        import graphics_core   # compositing on a graphics card when the server allows it, else NumPy (same picture)
        for f in F: im = cv2.imread(f, -1).astype(np.float32); im = cv2.resize(im, (W, H)) if im.shape[:2] != (H, W) else im; q.stdin.write(graphics_core.over(im, g).tobytes())
        q.stdin.close()
        if q.wait(): raise RuntimeError("the frames could not be written as a film")
    progress(n, n); return {"engine": "studio3d", "frames": n}


class Queue:
    """One film at a time, so a small machine is never asked to draw two. Each person sees only their own jobs."""
    def __init__(self, folder, per_person=2): self.folder, self.per, self.jobs, self.lock = folder, per_person, {}, threading.RLock(); self.wake = threading.Condition(self.lock); self.t = None; os.makedirs(folder, exist_ok=True)

    def add(self, who, scene):
        w = problem(scene) or check()
        if w: raise ValueError(w)
        with self.lock:
            if sum(j["who"] == who and j["status"] in ("waiting", "drawing") for j in self.jobs.values()) >= self.per: raise ValueError(f"only {self.per} films at a time")
            i = uuid.uuid4().hex; self.jobs[i] = dict(id=i, who=who, scene=json.loads(json.dumps(scene)), status="waiting", progress=0., error=None, stop=False, output=os.path.join(self.folder, i + ".mp4"))
            if self.t is None: self.t = threading.Thread(target=self._run, daemon=True); self.t.start()
            self.wake.notify(); return self.seen(who, i)

    def seen(self, who, i):
        j = self.jobs.get(i); return None if not j or j["who"] != who else {k: j[k] for k in ("id", "status", "progress", "error")}

    def film(self, who, i): j = self.jobs.get(i); return j["output"] if j and j["who"] == who and j["status"] == "done" else None

    def cancel(self, who, i):
        with self.lock:
            if not self.seen(who, i): return None
            j = self.jobs[i]; j["stop"] = True; j["status"] = "stopped" if j["status"] == "waiting" else j["status"]; return self.seen(who, i)

    def _run(self):
        while True:
            with self.lock:
                j = next((q for q in self.jobs.values() if q["status"] == "waiting"), None)
                if not j: self.wake.wait(); continue
                j["status"] = "drawing"
            try: draw(j["scene"], j["output"], lambda a, b: j.__setitem__("progress", round(a / b, 3)), lambda: j["stop"]); j["status"] = "done"
            except Exception as e: j["status"], j["error"] = ("stopped", None) if j["stop"] else ("failed", str(e)[:400])
