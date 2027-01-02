"""What a renderer must provide. The manager never imports one: it only knows names, so an engine (MoonRay, Blender, ...)
is added by registering it on the workers that have it installed.

  name     used in the job
  check()  '' when it can run on this machine, else the reason it cannot
  render(scene, settings, assets, wanted, emit, stop)
           draw the frame numbers in `wanted`, calling emit(number, rgb uint8 H x W x 3) as each is finished;
           stop() turns true when the job was cancelled or this machine lost the work"""
import os

ENGINES = {}


def register(cls):
    ENGINES[cls.name] = cls()
    return cls


def available():
    return sorted(n for n, e in ENGINES.items() if not e.check())


@register
class MemoryShot:
    """A shot from one start frame with real depth: camera move + small natural movement (creatorone_memory)."""
    name = 'memory_shot'

    def check(self):
        try:
            import cv2, numpy  # noqa: F401
            from creatorone_memory import scene
            scene._lib()
            return ''
        except Exception as e:
            return 'needs OpenCV, NumPy and a C compiler (%s)' % type(e).__name__

    def render(self, scene, settings, assets, wanted, emit, stop):
        import io
        import cv2
        import numpy as np
        from creatorone_memory.moves import Life, fit
        from creatorone_memory.scene import SceneMemory
        W, H, fps, n = settings['width'], settings['height'], settings['fps'], scene['frames']
        ss = settings.get('supersample', 1)
        import json
        key = json.dumps([scene, W, H, fps, ss, settings.get('invent')], sort_keys=True)      # next piece of the same scene: reuse it
        if getattr(self, '_kept', (None,))[0] == key:
            mem, P, zoom, lf, tr = self._kept[1]
            return self._draw(mem, P, zoom, lf, tr, wanted, emit, stop, W, H, ss)
        im = cv2.imdecode(np.frombuffer(assets[scene['image']], np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            raise ValueError('the start frame is not a readable picture')
        im = cv2.cvtColor(im, cv2.COLOR_BGR2RGB); s = max(W * ss / im.shape[1], H * ss / im.shape[0])
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
        y, x = (im.shape[0] - H * ss) // 2, (im.shape[1] - W * ss) // 2
        im = np.ascontiguousarray(im[y:y + H * ss, x:x + W * ss])
        if im.shape[:2] != (H * ss, W * ss):
            im = cv2.resize(im, (W * ss, H * ss))
        z = np.load(io.BytesIO(assets[scene['depth']]), allow_pickle=False)
        mem = SceneMemory(im, z['d'].astype(np.float32), float(z['f']))
        P, zoom, _ = fit(mem, scene.get('move', 'push_in'), n, fps, int(scene.get('seed', 0)), settings.get('invent', 0.02))
        lf = Life(mem, scene['subject'], int(scene.get('seed', 0))) if scene.get('subject') else None
        tr = lf.track(n, fps) if lf else None
        self._kept = (key, (mem, P, zoom, lf, tr))
        self._draw(mem, P, zoom, lf, tr, wanted, emit, stop, W, H, ss)

    @staticmethod
    def _draw(mem, P, zoom, lf, tr, wanted, emit, stop, W, H, ss):
        import cv2
        for i in wanted:
            if stop():
                return
            out, _ = mem.frame(*P[i], zoom, lf.at(i, tr) if lf else None)
            emit(i, cv2.resize(out, (W, H), interpolation=cv2.INTER_AREA) if ss > 1 else out)


@register
class ModelShot:
    """A user's 3D model (.glb) filmed by 3D Studio's own renderer (Blender, CPU): orbit, push_in or still.
    Each render machine draws only its own frames of the same camera move."""
    name = 'model_shot'
    MOVES = ('orbit', 'push_in', 'still', 'set_push', 'set_pan', 'set_drift')

    def _script(self):
        return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'studio3d', 'model3d.py')

    def check(self):
        import subprocess
        import sys
        if not os.path.isfile(self._script()):
            return '3D Studio is not on this machine'
        code = "import os,sys; d=os.environ.get('BPY_DIR'); d and sys.path.insert(0,d); import bpy"
        if subprocess.run([sys.executable, '-c', code], capture_output=True).returncode:
            return 'needs Blender as a Python module (pip install bpy, or BPY_DIR)'
        return ''

    def render(self, scene, settings, assets, wanted, emit, stop):
        import subprocess
        import sys
        import tempfile
        import cv2
        import numpy as np
        W, H, n = settings['width'], settings['height'], scene['frames']
        move = scene.get('move', 'orbit')
        if move not in self.MOVES:
            raise ValueError('model_shot moves: ' + ', '.join(self.MOVES))
        samples = int(settings.get('samples', 8))
        runs, a = [], None                                   # contiguous runs of wanted frames
        for i in sorted(wanted):
            if a is None or i != runs[-1][1] + 1:
                runs.append([i, i])
            else:
                runs[-1][1] = i
            a = i
        with tempfile.TemporaryDirectory() as d:
            src = os.path.join(d, 'model.glb')
            with open(src, 'wb') as f:
                f.write(assets[scene['model']])
            for first, last in runs:
                if stop():
                    return
                p = subprocess.run([sys.executable, self._script(), src, move, str(n), d, str(W), str(samples), '%d:%d' % (first, last), str(float(scene.get('fov', 50)))],
                                   capture_output=True, text=True, timeout=max(600, 120 * (last - first + 1)))
                g = np.array(scene.get('ground', [66, 80, 70]), np.float32)      # same backdrop as 3D Studio's own films
                for i in range(first, last + 1):
                    im = cv2.imread(os.path.join(d, 'model_%04d.png' % i), cv2.IMREAD_UNCHANGED)
                    if im is None:
                        raise RuntimeError('3D Studio did not draw frame %d: %s' % (i, (p.stderr or p.stdout)[-300:]))
                    if im.shape[:2] != (H, W):
                        im = cv2.resize(im, (W, H), interpolation=cv2.INTER_AREA)
                    rgb = cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2RGB).astype(np.float32)
                    a_ = im[..., 3:].astype(np.float32) / 255 if im.shape[2] == 4 else 1.0
                    if move.startswith('set_') and im.shape[2] == 4:
                        # a set from one picture has gaps where the picture never saw: paint them in from around them
                        hole = (im[..., 3] < 128).astype(np.uint8)
                        out = (rgb * a_).clip(0, 255).astype(np.uint8)
                        emit(i, cv2.inpaint(out, cv2.dilate(hole, np.ones((3, 3), np.uint8)), 7, cv2.INPAINT_TELEA) if hole.any() else out)
                    else:
                        import graphics_core   # CreatorOne Graphics Core: card when allowed, else NumPy
                        emit(i, graphics_core.over(np.dstack([rgb, a_[..., 0] * 255]), g) if im.shape[2] == 4 else rgb.clip(0, 255).astype(np.uint8))


def ffmpeg():
    return os.environ.get('CREATORONE_FFMPEG', 'ffmpeg')


@register
class BloodshotFilm:
    """A Bloodshot film (built-in, or a compiled film executable). Frames are deterministic and independent, so each render
    machine draws only its own frames. Runs on the CPU (path tracer falls back to a software adapter); a GPU is used when present."""
    name = 'bloodshot'

    def check(self):
        from studio3d import bloodshot
        return bloodshot.check()

    def render(self, scene, settings, assets, wanted, emit, stop):
        import tempfile
        import cv2
        from studio3d import bloodshot
        W, H = settings['width'], settings['height']; todo = sorted(wanted); chunk = int(settings.get('chunk', 4))
        with tempfile.TemporaryDirectory() as d:
            for k in range(0, len(todo), chunk):
                if stop():
                    return
                got, _ = bloodshot.stills(scene['film'], todo[k:k + chunk], d, size=(W, H), params=scene.get('params'), fps=settings.get('fps'))
                for f, p in got.items():
                    im = cv2.imread(p)
                    emit(f, cv2.cvtColor(im, cv2.COLOR_BGR2RGB)); os.remove(p)
