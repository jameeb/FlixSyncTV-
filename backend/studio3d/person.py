"""People for 3D Studio. The body and its skeleton come from Anny (NAVER LABS, Apache-2.0), which is built on MakeHuman's base mesh (CC0);
everything else is made here: the walk, planted feet, clothes, shoes and hair.

Person(look) -> a body of any build (gender, age, muscle, weight, height), dressed.
person.walk(seconds, fps, speed) -> frames: the posed body in metres on flat ground (z = 0), facing +x, feet planted while they carry weight.
Rotations in Anny's 'local-ref' frame turn about the world axes at rest: +x tips a leg backward (the body faces -y), so the walk is mostly x rotations.
"""
import os, warnings
import numpy as np

warnings.filterwarnings('ignore')
LOOK = dict(gender=1., age=.5, muscle=.55, weight=.5, height=.55, proportions=.5,                # Anny's own body numbers, 0..1
            skin=(.62, .45, .36), shirt=(.16, .22, .34), trousers=(.10, .11, .14), shoes=(.05, .04, .04), hair=.85,
            sleeves='long', hair_length=.07, seed=1)
REGION = dict(shirt=('spine', 'clavicle', 'shoulder', 'upperarm', 'breast'), trousers=('root', 'pelvis', 'upperleg', 'lowerleg'), shoes=('foot', 'toe'))
_M = {}


def model():
    """One Anny body model per process (it takes a few seconds to load)."""
    if 'm' not in _M:
        import anny
        _M['m'] = anny.Anny()
    return _M['m']


def rx(a): c, s_ = np.cos(a), np.sin(a); return np.array([[1, 0, 0], [0, c, -s_], [0, s_, c]])
def ry(a): c, s_ = np.cos(a), np.sin(a); return np.array([[c, 0, s_], [0, 1, 0], [-s_, 0, c]])


def rz(a): c, s_ = np.cos(a), np.sin(a); return np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])


def normals(v, f):
    n = np.zeros_like(v); fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]])
    for k in range(3): np.add.at(n, f[:, k], fn)
    return n / (np.linalg.norm(n, axis=1, keepdims=True) + 1e-12)


class Person:
    def __init__(s, look=None):
        import torch
        s.look = dict(LOOK, **(look or {})); m = model(); s.m = m; s.L = list(m.bone_labels); s.J = m.bone_count
        s.ph = {k: torch.tensor([float(s.look[k])]) for k in ('gender', 'age', 'muscle', 'weight', 'height', 'proportions')}
        s.f = m.faces.numpy().astype(np.int64); s.uv = m.texture_coordinates.numpy(); s.fuv = m.face_texture_coordinate_indices.numpy()
        o = m(phenotype_kwargs=s.ph); s.rest = o['vertices'][0].detach().numpy().astype(np.float64); s.rest_bones = o['bone_poses'][0].detach().numpy()
        w = m.vertex_bone_weights.numpy(); bi = m.vertex_bone_indices.numpy(); dom = [s.L[i] for i in bi[np.arange(len(bi)), w.argmax(1)]]
        reg = np.array(['skin'] * len(dom), dtype=object)
        for r, keys in REGION.items():
            for k, d in enumerate(dom):
                if d.startswith(keys): reg[k] = r
        if s.look['sleeves'] == 'long':
            for k, d in enumerate(dom):
                if d.startswith('lowerarm'): reg[k] = 'shirt'
        z = s.rest[:, 2]; head = np.array([d in ('head', 'neck03') or d.startswith('eye') or d == 'jaw' for d in dom])
        top = z[head].max(); eye = s.rest_bones[s.L.index('eye.L'), 2, 3] if 'eye.L' in s.L else top - .12
        front = s.rest[:, 1] < (s.rest_bones[s.L.index('head'), 1, 3] - .035)                        # the body faces -y: the face is the front of the head
        hy = s.rest_bones[s.L.index('head'), 1, 3]; back = s.rest[:, 1] > hy + .015                   # the hairline: over the top, down the sides and the back of the head, never the face
        s.scalp = np.where(head & (((z > eye + .022) & ~(front & (z < eye + .065))) | (back & (z > eye - .045))))[0]
        wz = s.rest_bones[s.L.index('spine05'), 2, 3] + .05; torso = np.array([d.startswith(('spine', 'clavicle', 'shoulder', 'breast', 'root', 'pelvis')) for d in dom])
        arms = np.array([d.startswith(('upperarm',) + (('lowerarm',) if s.look['sleeves'] == 'long' else ())) for d in dom]); legs = np.array([d.startswith(('root', 'pelvis', 'upperleg', 'lowerleg')) for d in dom])
        s.garment = dict(shirt=(torso & (z > wz - .09)) | arms, trousers=legs | (torso & (z < wz + .03)), shoes=reg == 'shoes')   # the shirt hangs over the top of the trousers
        s.region = reg; s.face_region = np.array([reg[t[0]] if reg[t[0]] == reg[t[1]] == reg[t[2]] else ('skin' if 'skin' in (reg[t[0]], reg[t[1]], reg[t[2]]) and False else reg[t[0]]) for t in s.f])
        s.sole = np.where(reg == 'shoes')[0]; side = np.array([d.endswith('.L') for d in dom]); s.soles = (np.where((reg == 'shoes') & side)[0], np.where((reg == 'shoes') & ~side)[0])

    def pose(s, rot, root=None):
        """rot: {bone: rotation vector (3)}; root: 4x4 placing the body. -> vertices (V,3), bones (J,4,4)"""
        import torch, roma
        P = torch.eye(4).repeat(1, s.J, 1, 1)
        for b, r in rot.items():
            if b in s.L: P[0, s.L.index(b), :3, :3] = torch.tensor(np.asarray(r, np.float32)) if np.shape(r) == (3, 3) else roma.rotvec_to_rotmat(torch.tensor(r, dtype=torch.float32))
        o = s.m(pose_parameters=P, phenotype_kwargs=s.ph); v = o['vertices'][0].detach().numpy().astype(np.float64); B = o['bone_poses'][0].detach().numpy().astype(np.float64)
        if root is not None: v = v @ root[:3, :3].T + root[:3, 3]; B = root[None] @ B
        return v, B

    def gait(s, ph, speed):
        """Joint rotations at walk phase ph (radians, one full stride per 2 pi). Each leg spends 60 % of the stride on the ground:
        on the ground the thigh sweeps steadily from forward to back (that sweep is what carries the body), then it swings forward with the knee bent to clear the ground."""
        a = min(1.2, speed / 1.3); A = .50 * a; S, C = np.sin, np.cos; R = {}
        for side, o in (('L', 0.), ('R', .5)):
            u = (ph / (2 * np.pi) + o) % 1.
            if u < .6: e = u / .6; hip = -A * C(np.pi * e); knee = .06 + .16 * a * S(np.pi * min(1., e * 2.5)) * (e < .4) + .14 * a * max(0., e - .75) / .25; ank = .18 * a * max(0., e - .7) / .3
            else: e = (u - .6) / .4; hip = A * C(np.pi * e); knee = .30 * a + .85 * a * S(np.pi * min(1., e * 1.25)); ank = .10 * a * S(np.pi * e)
            R[f'upperleg01.{side}'] = (hip - .04, 0., 0.); R[f'lowerleg01.{side}'] = (knee, 0., 0.); R[f'foot.{side}'] = (ank - .02, 0., 0.)
            arm = .32 * a * C(2 * np.pi * u) * -1                                             # each arm swings with the opposite leg
            down = .72 if side == 'L' else -.72                                               # arms come down from the model's A-pose to the sides (rotations are about the world axes)
            R[f'upperarm01.{side}'] = rx(arm) @ ry(down - (.06 if side == 'L' else -.06)) @ rz(.10 if side == 'L' else -.10); R[f'lowerarm01.{side}'] = rx(.62 - .30 * a * max(0., -arm / max(.32 * a, 1e-6)))   # the model's forearm is bent forward at rest
        R['spine05'] = (0., 0., -.06 * a * S(ph)); R['spine03'] = (-.04 * a, 0., .10 * a * S(ph)); R['neck01'] = (.03 * a, 0., -.04 * a * S(ph))
        return R

    def step(s, speed):
        """Length of one step (m) for this body at this walking effort: how far the planted foot sweeps."""
        key = round(speed, 2)
        if key not in s.__dict__.setdefault('_step', {}):
            d = 0.; prev = None
            for ph in np.linspace(0, 2 * np.pi, 97)[:-1]:
                v, _ = s.pose(s.gait(ph, speed)); zs = [v[k][:, 2].min() for k in s.soles]; st = int(zs[1] < zs[0]); so = v[s.soles[st]]; f = so[so[:, 2] < zs[st] + .015][:, 1].mean()
                if prev is not None and prev[1] == st: d += abs(f - prev[0])
                prev = (f, st)
            s._step[key] = d / 2
        return s._step[key]

    def walk(s, seconds, fps=24, speed=1.3, heading=0., start=(0., 0.), stand=0.):
        """Frames of a walk on flat ground: a list of dicts (v = vertices in metres, B = bones, t = seconds, grip = planted foot positions).
        The body moves only as far as the planted foot pushes it: the foot that carries the weight stays where it is on the ground."""
        n = int(round(seconds * fps)); out = []; X = np.zeros(2); prev = None; vel = np.zeros(2)
        cad = float(np.clip(speed / max(s.step(speed), .2), 1.3, 2.3))                         # steps per second that give this speed with this body's step
        c, sn = np.cos(heading), np.sin(heading); face = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])     # the body faces -y; turn it to face +x, then to the heading
        H = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.]]) @ face
        for i in range(n):
            t = i / fps; go = 0. if t < stand else min(1., (t - stand) / .6)
            ph = 2 * np.pi * cad / 2 * max(0., t - stand) * min(1., .5 + .5 * go)
            rot = s.gait(ph, speed * go) if go > 0 else s.gait(0., 0.)
            v, B = s.pose(rot); v = v @ H.T; B = np.einsum('ij,njk->nik', np.block([[H, np.zeros((3, 1))], [np.zeros((1, 3)), np.ones((1, 1))]]), B)
            zs = [v[k][:, 2].min() for k in s.soles]; st = int(zs[1] < zs[0]); lo = zs[st]; sole = v[s.soles[st]]
            foot = sole[sole[:, 2] < lo + .015][:, :2].mean(0)                                        # the part of the lower shoe touching the ground now
            if prev is not None and go > 0 and prev[1] == st: vel = -(foot - prev[0]); X = X + vel    # planted: the body moves, the foot does not
            elif prev is not None and go > 0: X = X + vel                                              # the frame the weight changes feet: keep going
            prev = (foot, st)
            off = np.array([start[0] + X[0], start[1] + X[1], -lo]); v = v + off; B[:, :3, 3] += off
            out.append(dict(v=v, B=B, t=t, grip=foot + off[:2]))
        return out


def gait_check(frames):
    """How well the feet hold the ground in a walk: (worst slide of a planted foot in cm per frame, share of frames with a foot on the ground)."""
    g = np.array([f['grip'] for f in frames]); d = np.linalg.norm(np.diff(g, axis=0), axis=1)
    planted = d < .05; return float(np.percentile(d[planted], 95) * 100) if planted.any() else 99., float(planted.mean())


def loop(center, rx_, ry_):
    """A walk around an oval on the ground: f(s) -> (point, heading) at distance s along it."""
    th = np.linspace(0, 2 * np.pi, 721); P = np.stack([center[0] + rx_ * np.cos(th), center[1] + ry_ * np.sin(th)], 1); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    def at(s):
        s = s % d[-1]; i = min(int(np.searchsorted(d, s)), len(d) - 1); i = max(i, 1); q = (s - d[i - 1]) / max(d[i] - d[i - 1], 1e-9); p = P[i - 1] + q * (P[i] - P[i - 1]); t = P[i] - P[i - 1]
        return p, float(np.arctan2(t[1], t[0]))
    at.length = d[-1]; return at


def line(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float); L = np.linalg.norm(b - a); h = float(np.arctan2(*(b - a)[::-1]))
    def at(s): return a + (b - a) * min(1., max(0., s) / L), h
    at.length = L; return at


def walk_path(p, path, seconds, fps=24, speed=1.2, s0=0.):
    """A walk that follows a path on flat ground (loop() or line()): the planted foot pushes the body along the path, so it moves as far as its steps carry it.
    -> frames like Person.walk, with s (distance along the path) and heading."""
    n = int(round(seconds * fps)); cad = float(np.clip(speed / max(p.step(speed), .2), 1.3, 2.3)); s = s0; prev = None; vel = 0.; out = []
    face = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.]])
    for i in range(n):
        t = i / fps; go = min(1., t / .6); ph = 2 * np.pi * cad / 2 * t * (.5 + .5 * go); v, B = p.pose(p.gait(ph, speed * go))
        zs = [v[k][:, 2].min() for k in p.soles]; st = int(zs[1] < zs[0]); lo = zs[st]; so = v[p.soles[st]]; fwd = -so[so[:, 2] < lo + .015][:, 1].mean()   # the body faces -y
        if prev is not None and prev[1] == st: vel = max(0., -(fwd - prev[0]))
        s = s + vel; prev = (fwd, st)
        if s >= path.length and not hasattr(path, 'loop'): s = path.length
        q, h = path(s); c, sn = np.cos(h), np.sin(h); H = np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.]]) @ face
        v = v @ H.T + np.array([q[0], q[1], -lo]); T = np.eye(4); T[:3, :3] = H; T[:3, 3] = (q[0], q[1], -lo); B = T[None] @ B
        out.append(dict(v=v, B=B, t=t, s=s, heading=h, grip=None))
    return out
