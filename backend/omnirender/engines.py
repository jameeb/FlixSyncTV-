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


def ffmpeg():
    return os.environ.get('CREATORONE_FFMPEG', 'ffmpeg')
