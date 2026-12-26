"""3D Studio's working part: a job goes in, Blender draws it on plain processors, a film comes out. VISTA and the website both use this, so there is one engine and not two.

scene = {"actor": "tiger" | None, "act": one of SHOTS or "scene" (all of them in a row, 30 s), "start": first frame of a slice (default 0), "model": path of a .glb/.obj/.stl/.ply file | None, "move": "orbit" | "push_in" | "still" (a model) or "look" | "drift" | "crane" (a world), "world": a picture made into a 3D world by world.py (.npz) | None, "total": frames in the whole film when this is a slice, "frames": n, "width": 640, "samples": 12, "hairs": 200000, "ground": [r, g, b]}"""
import glob, json, os, subprocess, sys, tempfile, threading, time, uuid

HERE = os.path.dirname(os.path.abspath(__file__)); CAST = ("person", "tiger")
DOINGS = ("stand", "look_around", "wait", "warm_up", "sip")              # behave.LIB, what one person can do
PAIRS = ("talk",)
from .live import THINGS
STEPS = ("walk_to", "face", "do", "with", "watch") + DOINGS; LOOK = ("gender", "age", "muscle", "weight", "height", "proportions", "skin", "shirt", "trousers", "shoes", "hair", "hair_red", "sleeves", "hair_length", "seed"); KINDS = (".glb", ".gltf", ".obj", ".stl", ".ply"); MOVES = ("orbit", "push_in", "still"); WORLD_MOVES = ("look", "drift", "crane"); MAX_FRAMES, MAX_WIDTH, MAX_SAMPLES, MAX_HAIRS = 1440, 1920, 128, 1000000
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
    from .shots import SHOTS, SCENE
    if not isinstance(scene, dict): return "no scene for 3D Studio in this shot"
    a, m, w = scene.get("actor"), scene.get("model"), scene.get("world")
    if w and not a and not m:                                                           # a picture made into a 3D world, filmed on its own
        if not (str(w).lower().endswith(".npz") and os.path.isfile(w)): return "the 3D world file is missing (make one from a picture with world.py)"
        if scene.get("move", "drift") not in WORLD_MOVES: return "in a world the camera can: " + ", ".join(WORLD_MOVES)
        for k, lo, hi in (("frames", 1, MAX_FRAMES), ("start", 0, MAX_FRAMES), ("total", 1, MAX_FRAMES), ("width", 160, MAX_WIDTH), ("samples", 1, MAX_SAMPLES)):
            if k in scene and not (isinstance(scene[k], int) and not isinstance(scene[k], bool) and lo <= scene[k] <= hi): return f"{k} must be a whole number from {lo} to {hi}"
        from .live import KINDS as LIFE
        if scene.get("live") and (not isinstance(scene["live"], (list, tuple)) or any(k not in LIFE for k in scene["live"])): return "life in a world can be: " + ", ".join(LIFE)
        if scene.get("start", 0) + scene.get("frames", 48) > scene.get("total", scene.get("start", 0) + scene.get("frames", 48)): return "the slice runs past the end of the film"
        cast = scene.get("cast", [])
        if not isinstance(cast, (list, tuple)) or len(cast) > 6: return "a world's cast is a list of up to 6 people"
        for c in cast:
            if not isinstance(c, dict) or c.get("kind", "person") not in CAST: return "a world's cast can hold: " + ", ".join(CAST)
            if not isinstance(c.get("look", {}), dict) or any(k not in LOOK for k in c.get("look", {})): return "a person's look can set: " + ", ".join(LOOK)
            if c.get("path", "loop") not in ("loop", "line"): return "a person walks a loop or a line"
            if c.get("kind") == "tiger" and c.get("act", "stalk") != "stalk": return "in a world the tiger can: stalk"
            for k, lo, hi in (("speed", .3, 2.), ("size", .08, .8), ("start", 0., 1.), ("side", -1., 1.), ("eye", .3, 30.), ("hairs", 1000, MAX_HAIRS)):
                if k in c and not (isinstance(c[k], (int, float)) and not isinstance(c[k], bool) and lo <= c[k] <= hi): return f"a person's {k} must be from {lo} to {hi}"
        for i, c in enumerate(cast):                                                    # what a person does: steps from behave.py, in order
            pl = c.get("plan")
            if "start_turn" in c and not (isinstance(c["start_turn"], (int, float)) and abs(c["start_turn"]) <= 6.3): return "a person's start_turn is an angle from -6.3 to 6.3"
            if "start_at" in c and not (isinstance(c["start_at"], (list, tuple)) and len(c["start_at"]) == 2 and all(isinstance(x, (int, float)) and abs(x) <= 1 for x in c["start_at"])): return "a person's start_at is [across, deep], each from -1 to 1"
            if "near" in c and c["near"] not in THINGS: return "a person can be put near: " + ", ".join(THINGS)
            if pl is None: continue
            if c.get("kind", "person") != "person" or not isinstance(pl, (list, tuple)) or len(pl) > 40: return "only a person can have a plan, a list of up to 40 steps"
            for st in pl:
                if not isinstance(st, (list, tuple)) or not st or st[0] not in STEPS: return "a plan's steps can be: " + ", ".join(STEPS)
                if st[0] == "with" and (len(st) != 4 or not isinstance(st[1], int) or not 0 <= st[1] < len(cast) or st[1] == i or st[2] not in PAIRS): return "a step done together is [\"with\", other person, " + "/".join(PAIRS) + ", seconds]"
                if st[0] == "watch" and (len(st) != 3 or not (st[1] == "tiger" or isinstance(st[1], int) or (isinstance(st[1], str) and st[1].startswith("anchor:")))): return "watching is [\"watch\", \"tiger\" or a person or \"anchor:<thing>\", seconds]"
                secs = st[2] if st[0] in ("do", "watch") and len(st) > 2 else (st[1] if st[0] in DOINGS and len(st) > 1 else (st[3] if st[0] == "with" else 1))
                if not isinstance(secs, (int, float)) or not 0 < secs <= 600: return "a step lasts from a moment to 10 minutes"
                if st[0] == "do" and (len(st) < 3 or st[1] not in DOINGS): return "a person can do: " + ", ".join(DOINGS)
        return None
    if w: return "a world is filmed on its own for now; the tiger is not put into worlds"
    if bool(a) == bool(m): return "a scene needs either an actor, a 3D model file or a 3D world"
    if a and a != "tiger": return f"3D Studio has no actor called {a}"
    if a and scene.get("act") not in SHOTS and scene.get("act") != "scene": return f"the {a} cannot do that yet; it can: " + ", ".join(SHOTS) + ", scene"
    if m and (not str(m).lower().endswith(KINDS) or not os.path.isfile(m)): return "the 3D model file is missing or not one of " + " ".join(KINDS)
    if m and scene.get("move", "orbit") not in MOVES: return "the camera can: " + ", ".join(MOVES)
    for k, lo, hi in (("frames", 1, MAX_FRAMES), ("start", 0, MAX_FRAMES), ("width", 160, MAX_WIDTH), ("samples", 1, MAX_SAMPLES), ("hairs", 1000, MAX_HAIRS)):
        if k in scene and not (isinstance(scene[k], int) and not isinstance(scene[k], bool) and lo <= scene[k] <= hi): return f"{k} must be a whole number from {lo} to {hi}"
    last = SCENE if scene.get("act") == "scene" else SHOTS.get(scene.get("act"), 0)
    if a and scene.get("start", 0) + scene.get("frames", 1) > last: return f"'{scene['act']}' lasts {last} frames at most"
    return None


def draw(scene, output, progress=lambda done, total: None, stop=lambda: False):
    """Draws every frame or raises; a film with missing frames is never handed over."""
    import cv2, numpy as np
    w = problem(scene) or check()
    if w: raise RuntimeError(w)
    n, W = scene.get("frames", 48), scene.get("width", 640) // 2 * 2; H = W * 9 // 16 // 2 * 2
    with tempfile.TemporaryDirectory() as d:
        if scene.get("actor"):
            from .shots import frames_of
            L = frames_of(scene["act"], scene.get("start", 0), n); runs = []                    # one Blender run per act; neighbouring frames stay together so loose skin carries on
            for k, f in L:
                if runs and runs[-1][0] == k and runs[-1][2] == f: runs[-1][2] = f + 1
                else: runs.append([k, f, f + 1])
            cmds = [[os.path.join(HERE, "render3d.py"), k, str(a), str(b), "1", d, str(W), str(scene.get("samples", 12)), str(scene.get("hairs", 200000))] for k, a, b in runs]; F = [d + f"/{k}_{f:04d}.png" for k, f in L]
        elif scene.get("world"):
            s0 = scene.get("start", 0); cmds = [[os.path.join(HERE, "world3d.py"), os.path.abspath(scene["world"]), scene.get("move", "drift"), str(n), d, str(W), str(1 if scene.get("live") else scene.get("samples", 16)), str(s0)]]; F = [d + f"/world_{s0 + i:04d}.png" for i in range(n)]
        else: cmds = [[os.path.join(HERE, "model3d.py"), os.path.abspath(scene["model"]), scene.get("move", "orbit"), str(n), d, str(W), str(scene.get("samples", 12))]]; F = [d + f"/model_{i:04d}.png" for i in range(n)]
        rc = 0
        with open(os.path.join(d, "log"), "w+") as log:
            for cmd in cmds:
                p = subprocess.Popen([sys.executable] + cmd, env=dict(_env(), STUDIO3D_TOTAL=str(scene.get("total", scene.get("start", 0) + n)), STUDIO3D_UVPASS="1" if scene.get("world") and scene.get("live") else "0"), cwd=d, stdout=log, stderr=log)
                while p.poll() is None:
                    if stop(): p.kill(); p.wait(); raise RuntimeError("stopped")
                    k = sum(os.path.exists(f) for f in F); progress(k, n); time.sleep(.5)
                    if os.environ.get("STUDIO3D_VERBOSE") and k and k % 24 == 0 and k != getattr(draw, "_said", 0): draw._said = k; print(f"3D Studio drew {k} of {n} frames", flush=True)
                rc = rc or p.returncode
            log.seek(0); tail = log.read()[-600:]
        if rc or not all(os.path.exists(f) for f in F): raise RuntimeError(f"3D Studio drew {sum(os.path.exists(f) for f in F)} of {n} frames: {tail}")
        if scene.get("world") and scene.get("live"):                                   # life inside the picture: the drawn frames say where on the picture each pixel looks; the living picture is laid on
            from . import live, world as Wd
            Lf, Lb = live.for_world(Wd.load(scene["world"]), list(scene["live"]), scene.get("seed", 1)); s0 = scene.get("start", 0)
            wx = [live.Weather(W, H, k == "rain", scene.get("seed", 1)) for k in ("rain", "snow") if k in scene["live"]]
            for i, f in enumerate(F):
                t = (s0 + i) / 24; img, a = live.compose(cv2.imread(f, -1), Lf.frame(t), Lb.frame(t))
                for x in wx: img = x.over(img, t)
                cv2.imwrite(f, np.dstack([img, (a * 255).round().astype(np.uint8)]))
        if scene.get("world") and scene.get("cast"):                                    # people inside the world: drawn with the same camera, then laid over it with their shadows
            ad = os.path.join(d, "act"); cj = os.path.join(d, "cast.json"); json.dump(list(scene["cast"]), open(cj, "w")); s0 = scene.get("start", 0)
            with open(os.path.join(d, "alog"), "w+") as log:
                p = subprocess.Popen([sys.executable, os.path.join(HERE, "actors3d.py"), os.path.abspath(scene["world"]), scene.get("move", "drift"), str(n), ad, str(W), str(scene.get("cast_samples", 24)), str(s0), cj], env=dict(_env(), STUDIO3D_TOTAL=str(scene.get("total", s0 + n))), cwd=d, stdout=log, stderr=log)
                while p.poll() is None:
                    if stop(): p.kill(); p.wait(); raise RuntimeError("stopped")
                    k = sum(os.path.exists(os.path.join(ad, f"shadow_{s0 + i:04d}.png")) for i in range(n)); time.sleep(1)
                    if os.environ.get("STUDIO3D_VERBOSE") and k and k % 24 == 0 and k != getattr(draw, "_cast", 0): draw._cast = k; print(f"3D Studio drew the people in {k} of {n} frames", flush=True)
                log.seek(0); atail = log.read()[-600:]
            if p.returncode or not all(os.path.exists(os.path.join(ad, f"{x}_{s0 + i:04d}.png")) for i in range(n) for x in ("actor", "shadow")): raise RuntimeError(f"3D Studio could not draw the people: {atail}")
            for i, f in enumerate(F):
                im = cv2.imread(f, -1).astype(np.float32); ac = cv2.imread(os.path.join(ad, f"actor_{s0 + i:04d}.png"), -1).astype(np.float32); sh = cv2.imread(os.path.join(ad, f"shadow_{s0 + i:04d}.png"), -1).astype(np.float32)
                ac, sh = [cv2.resize(x, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_AREA) if x.shape[:2] != im.shape[:2] else x for x in (ac, sh)]
                aa = ac[..., 3:] / 255; rgb = im[..., :3] * (1 - sh[..., 3:] / 255); rgb = rgb * (1 - aa) + blend_in(rgb, ac, s0 + i) * aa; al = np.maximum(im[..., 3:], ac[..., 3:])
                cv2.imwrite(f, np.dstack([rgb, al]).clip(0, 255).astype(np.uint8))
            if os.environ.get("STUDIO3D_KEEP"):
                import shutil; k = os.path.join(os.environ["STUDIO3D_KEEP"], "actors"); os.makedirs(k, exist_ok=True)
                for x in os.listdir(ad): shutil.copy(os.path.join(ad, x), k)
                shutil.copy(os.path.join(d, "alog"), os.path.join(k, "alog.txt"))
        g = np.array(scene.get("ground", [66, 80, 70])[::-1], np.float32); q = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", output], stdin=subprocess.PIPE)
        for f in F: im = cv2.imread(f, -1).astype(np.float32); im = cv2.resize(im, (W, H)) if im.shape[:2] != (H, W) else im; a = im[..., 3:] / 255; q.stdin.write((im[..., :3] * a + g * (1 - a)).clip(0, 255).astype(np.uint8).tobytes())
        q.stdin.close()
        if q.wait(): raise RuntimeError("the frames could not be written as a film")
        if os.environ.get("STUDIO3D_KEEP"):                                             # the drawn frames, with their see-through edges, for VISTA's light check
            import shutil; k = os.environ["STUDIO3D_KEEP"]; os.makedirs(k, exist_ok=True); [shutil.copy(f, os.path.join(k, f"{scene.get('start', 0) + i:04d}.png")) for i, f in enumerate(F)]
    progress(n, n); return {"engine": "studio3d", "frames": n}


def blend_in(bg, ac, seed=0):
    """The drawn people made to sit in the picture rather than on it: the place's colour cast and brightness taken on in part, the background's light wrapping round their edges,
    the picture's own softness and grain. bg: the frame under them (BGR float 0..255); ac: their layer (BGRA). -> their colour (BGR float), to be laid over with their alpha."""
    import cv2, numpy as np
    a = ac[..., 3] / 255.; c = ac[..., :3].copy(); on = a > .5
    if on.sum() < 30: return c
    u = bg.shape[1] / 1920.; ys, xs = np.nonzero(on); y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1; m = int(max(12, .6 * (x1 - x0), .3 * (y1 - y0)))
    Y0, Y1, X0, X1 = max(0, y0 - m), min(bg.shape[0], y1 + m), max(0, x0 - m), min(bg.shape[1], x1 + m)
    B, A, Cc = bg[Y0:Y1, X0:X1], a[Y0:Y1, X0:X1], c[Y0:Y1, X0:X1]; ring = A < .02
    if ring.sum() < 30: return c
    mb, mc = B[ring].mean(0) + 1, Cc[A > .5].mean(0) + 1
    gain = ((mb / mb.mean()) / (mc / mc.mean())) ** .25 * float(np.clip((mb.mean() / mc.mean()) ** .15, .8, 1.25))   # the place's tint, and some of its brightness
    Cc = Cc * gain
    s = max(1., 10 * u); bb = cv2.GaussianBlur(B, (0, 0), s); dist = cv2.distanceTransform((A > .5).astype(np.uint8), cv2.DIST_L2, 3)   # light from behind wraps a thin rim of the outline only,
    edge = (.3 * np.exp(-dist / max(.8, 1.5 * u)))[..., None]                                                                       # so a small far figure never turns see-through
    Cc = Cc * (1 - edge) + bb * edge
    sg = .6 * max(u, .5); Cc = cv2.GaussianBlur(Cc * A[..., None], (0, 0), sg) / np.maximum(cv2.GaussianBlur(A, (0, 0), sg)[..., None], 1e-3)   # as soft as the picture
    L = cv2.cvtColor(B.clip(0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32); n = float(np.clip(np.median(np.abs(L - cv2.medianBlur(L.astype(np.uint8), 3))) * 1.4, .5, 6))
    Cc = Cc + np.random.default_rng(seed).normal(0, n, Cc.shape[:2])[..., None]           # the picture's grain on them too
    out = c; out[Y0:Y1, X0:X1] = Cc; return out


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


def check_world(world_npz, moves, frames=8, width=480, limit=.004):
    """Is this 3D world solid enough to film? A quick test pass (small, one sample) along each camera move before any real frame is drawn.
    -> (ok, worst empty share, holes per move). A frame with more than `limit` of the picture empty means the move runs past what the picture covers."""
    out = {}
    for mv in moves:
        with tempfile.TemporaryDirectory() as d:
            p = subprocess.run([sys.executable, os.path.join(HERE, "world3d.py"), os.path.abspath(world_npz), mv, str(frames), d, str(width), "1", "0"], env=dict(_env(), STUDIO3D_TOTAL=str(frames), STUDIO3D_UVPASS="0"), capture_output=True, text=True, timeout=1800)
            import cv2
            H = [float((cv2.imread(f, -1)[..., 3] < 128).mean()) for f in sorted(glob.glob(d + "/world_*.png"))]
            if p.returncode or len(H) < frames: raise RuntimeError(f"world check drew {len(H)} of {frames} frames: {p.stderr[-400:]}")
            out[mv] = [round(h, 4) for h in H]
    worst = max(max(v) for v in out.values()); return worst <= limit, worst, out


def steady_world(world_npz, moves, scales=(1., .75, .55, .4), **kw):
    """Check the world; where a move shows gaps, make the move smaller and check again. The scale that holds is kept in the world file."""
    import numpy as np
    from . import world as W
    log = []
    for sc in scales:
        w = W.load(world_npz); w["move_scale"] = np.float64(sc); W.save(w, world_npz); ok, worst, per = check_world(world_npz, moves, **kw); log.append(dict(scale=sc, worst_empty=round(worst, 4), each=per))
        if ok: return dict(ok=True, move_scale=sc, tries=log)
    return dict(ok=False, move_scale=sc, tries=log)
