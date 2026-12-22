"""Camera moves and small natural movement for a remembered scene.

A move is asked for by name; its size is then reduced until the picture can support it: at most `invent` of any frame
may come from behind-the-edge fill, and nothing outside the start frame may show."""
import numpy as np

MOVES = {  # direction of travel at the end of the move, in scene units: x right, y down, z forward; and how it turns
    'push_in': (0.00, 0.00, 0.30), 'pull_out': (0.00, 0.00, -0.30), 'truck_left': (-0.22, 0, 0.03),
    'truck_right': (0.22, 0, 0.03), 'crane_up': (0, -0.16, 0.08), 'arc_left': (-0.26, 0, 0.06),
    'arc_right': (0.26, 0, 0.06), 'handheld': (0.0, 0.0, 0.05), 'locked': (0, 0, 0)}


def _noise(n, fps, seed, hz, dims=3):
    """Smooth drift: a few slow sines with random phase. Never repeats inside a shot and never jumps."""
    r = np.random.default_rng(seed); t = np.arange(n) / fps
    return np.stack([sum(np.sin(2 * np.pi * hz * m * t + r.uniform(0, 6.28)) / m for m in (0.61, 1.0, 1.73)) / 2.2
                     for _ in range(dims)], 1)


def poses(name, n, fps, seed=0, size=1.0, sway=0.004):
    """-> list of (R, t in scene units). Eased at both ends but always moving in between."""
    end = np.array(MOVES[name], float) * size
    u = np.linspace(0, 1, n); e = 0.5 * u + 0.5 * (u * u * (3 - 2 * u))      # soft start and stop, no dead time
    jit = _noise(n, fps, seed, 0.35) * (sway * (2.5 if name == 'handheld' else 1.0))
    jit -= jit[0]
    out = []
    for i in range(n):
        c = end * e[i] + jit[i] * [1, 1, 0.3]
        yaw = -c[0] * (0.85 if name.startswith('arc') else 0.35) + jit[i][2] * 0.4
        pitch = c[1] * 0.5
        Ry = np.array([[np.cos(yaw), 0, np.sin(yaw)], [0, 1, 0], [-np.sin(yaw), 0, np.cos(yaw)]])
        Rx = np.array([[1, 0, 0], [0, np.cos(pitch), -np.sin(pitch)], [0, np.sin(pitch), np.cos(pitch)]])
        R = (Rx @ Ry).T
        out.append((R, -R @ c))
    return out


def fit(mem, name, n, fps, seed=0, invent=0.02, margin=1.10):
    """Largest version of the move this picture supports. -> poses in depth units, crop zoom, report."""
    size = 1.0
    for _ in range(14):
        P = [(R, t * mem.unit) for R, t in poses(name, n, fps, seed, size)]
        probe = sorted({0, n // 4, n // 2, 3 * n // 4, n - 1})
        inv = max(mem.frame(*P[i], zoom=1.0, step=8, measure=True)[1]['invented'] for i in probe)
        zoom = 1.0
        if inv > invent:
            size *= 0.8
            continue
        while zoom <= margin and max(mem.frame(*P[i], zoom=zoom, step=8, measure=True)[1]['miss'] for i in probe) > 0.0005:
            zoom += 0.02
        if zoom <= margin:
            break
        size *= 0.8
    else:                                                                    # nothing fits: hold the camera still
        size, zoom, inv = 0.0, 1.02, 0.0
        P = [(R, t * mem.unit) for R, t in poses('locked', n, fps, seed, 1.0, sway=0.0008)]
    return P, zoom, {'move': name, 'size': round(size, 3), 'crop': round(zoom, 2), 'worst_invented': round(inv, 4)}


class Life:
    """Small body movement for a person or creature in `box` (x0,y0,x1,y1 as 0-1 of the picture): breathing, weight
    shift, slight head drift. The feet or seat stay planted. It is a warp of the real picture, not new acting."""

    def __init__(self, mem, box, seed=0, amount=1.0):
        import cv2
        h, w = mem.h, mem.w
        x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        near = np.median(mem.d[int((y0 + y1) / 2 - 5):int((y0 + y1) / 2 + 5), int((x0 + x1) / 2 - 5):int((x0 + x1) / 2 + 5)])
        inside = ((xx > x0) & (xx < x1) & (yy > y0) & (yy < y1) & (np.abs(mem.d - near) < 0.45 * near)).astype(np.float32)
        s = max(3, w // 160)
        self.w = cv2.GaussianBlur(inside, (0, 0), s) * inside                 # movement fades out at the body's edge
        self.w = cv2.GaussianBlur(inside, (0, 0), s)
        self.up = np.clip((y1 - yy) / max(1, y1 - y0), 0, 1)                   # 0 at the base, 1 at the head
        chest = np.exp(-((self.up - 0.55) / 0.22) ** 2) * np.exp(-((xx - (x0 + x1) / 2) / (0.35 * (x1 - x0))) ** 2)
        self.chest, self.dx = chest * self.w, (xx - (x0 + x1) / 2) / max(1, x1 - x0)
        self.body, self.amount, self.seed = y1 - y0, amount, seed

    def track(self, n, fps):
        t = np.arange(n) / fps; r = np.random.default_rng(self.seed)
        breath = 0.5 - 0.5 * np.cos(2 * np.pi * t / r.uniform(3.4, 4.2)); drift = _noise(n, fps, self.seed + 1, 0.16)
        return breath, drift - drift[0]

    def at(self, i, tr):
        b, d = tr; k = self.body * self.amount
        mx = self.w * self.up ** 1.5 * d[i, 0] * 0.012 * k + self.chest * self.dx * b[i] * 0.020 * k
        my = -self.w * self.up ** 0.8 * b[i] * 0.006 * k + self.w * np.clip((self.up - 0.6) / 0.4, 0, 1) * d[i, 1] * 0.006 * k
        return np.dstack([mx, my]).astype(np.float32)
