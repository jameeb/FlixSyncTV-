"""What people do in a scene, played with real recorded motion (mocap.py, CMU Motion Capture Database).

A plan is a list of steps for each person, for example
    [["walk_to", [3.0, 1.2]], ["do", "warm_up", 8], ["look_around", 4], ["walk_to", [1.0, -2.0]], ["stand", 3], ["watch", "tiger", 6]]
("watch": stand watching something, turning to keep it in view, and backing off if it comes close)
and two people can do something together:
    [["walk_to", [2, 0]], ["with", 1, "talk", 12]]      (person 1 has the same "with" step back to person 0)
Steps run in order; a step done together waits until both people have arrived, the one who is early stands and waits.
Distances are metres on flat ground (the world's own height is added when the body is put into the world).

play(people, plans, seconds, fps, starts) -> for each person a list of frames: v (vertices), B (bones), t, s (distance walked), grip (planted foot)
"""
import os
import numpy as np
from scipy.spatial.transform import Rotation as Rt
import mocap

HERE = os.path.dirname(os.path.abspath(__file__)); MOTION = os.path.join(HERE, 'motion')
# name: (recorded clip, from s, to s, kind[, upright]). travel = moves across the ground; stay = in one place (small shifts of weight kept);
# roam: how far (m) they may wander from where they stand (default ROAM)
# upright: how much of the recorded forward hunch of the upper body is taken out (the cold-arms recording leans about 30 degrees)
LIB = {'walk': ('35_01', .45, 2.9, 'travel'), 'walk_slow': ('08_04', .6, 3.8, 'travel'),
       'stand': ('139_02', .2, 7.6, 'stay'), 'look_around': ('40_10', 1., 50., 'stay', .4), 'wait': ('40_10', 20., 50., 'stay', .4),
       'warm_up': ('79_68', .8, 9.2, 'stay', .65), 'sip': ('79_41', 1.5, 8.8, 'stay'),
       'talk': ('18_08', 2., 17., 'stay', 0., .15), 'talk_b': ('19_08', 2., 17., 'stay', 0., .15),
       'hand_in_hand': ('22_08', .2, 1.8, 'travel'), 'hand_in_hand_b': ('23_08', .2, 1.8, 'travel')}
PAIR = {'talk': ('talk', 'talk_b')}                                                   # the two people's halves of a recording made together
SPINE = ('spine05', 'spine04', 'spine03', 'spine02', 'spine01')
TALK_GAP = 1.3                                                                        # metres between two people talking
ROAM = .5                                                                             # metres someone standing in one place may wander from it
BLEND = 10                                                                            # frames to ease from one motion into the next (0.4 s at 24 fps)


def _yaw(R): f = R @ np.array([0, -1., 0]); return float(np.arctan2(f[1], f[0]))     # where the body faces (Anny faces -y)
def _rz(a): c, s = np.cos(a), np.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
def _wrap(a): return (a + np.pi) % (2 * np.pi) - np.pi


class Motion:
    """One recorded motion fitted to one person, cut to its useful part, resampled to fps."""
    def __init__(s, person, name, fps=24):
        cid, a, b, s.kind = LIB[name][:4]; up = LIB[name][4] if len(LIB[name]) > 4 else 0.; roam = LIB[name][5] if len(LIB[name]) > 5 else ROAM; c = mocap.load(os.path.join(MOTION, f'cmu_{cid}.npz')); fr = mocap.fit(person, c)
        dt = c.dt; i0, i1 = int(a / dt), min(len(fr), int(b / dt)) if b else len(fr); fr = fr[i0:i1]
        idx = np.clip(np.round(np.arange(0, len(fr) * dt, 1 / fps) / dt).astype(int), 0, len(fr) - 1); fr = [fr[i] for i in idx]
        s.rot = [f['rot'] for f in fr]; s.R = np.array([f['root'][:3, :3] for f in fr]); s.p = np.array([f['root'][:3, 3] for f in fr]); s.n = len(fr)
        s.face = np.array([_yaw(r) for r in s.R])
        if up:                                                                          # straighten the back: the upper body turns as one piece at the lowest spine bone
            for f in range(s.n):
                D = s.R[f]; ch = D.copy()
                for b_ in SPINE: ch = ch @ s.rot[f].get(b_, np.eye(3))
                t = ch[:, 2]; ax = np.cross(t, [0, 0, 1.]); sn = np.linalg.norm(ax)
                if sn < 1e-6: continue
                C = Rt.from_rotvec(ax / sn * np.arctan2(sn, t[2]) * up).as_matrix(); s.rot[f] = dict(s.rot[f]); s.rot[f][SPINE[0]] = D.T @ C @ D @ s.rot[f].get(SPINE[0], np.eye(3))
        if s.kind == 'stay':                                                            # someone waiting may wander a few steps, not across the scene
            d = s.p[:, :2] - s.p[0, :2]; r = np.linalg.norm(d, axis=1, keepdims=True); s.p[:, :2] = s.p[0, :2] + d * np.where(r > 1e-6, roam * np.tanh(r / roam) / np.maximum(r, 1e-6), 1)
        if s.kind == 'travel':                                                          # one clean stride cycle to repeat: the pair of frames, about a stride apart, whose poses match best
            d = s.p[-1, :2] - s.p[0, :2]; s.dir = float(np.arctan2(d[1], d[0])); best = (9e9, 0, s.n - 1)
            for i in range(0, s.n // 3):
                for j in range(i + int(.8 * fps), min(s.n, i + int(1.6 * fps))):
                    e = sum(np.abs(Rt.from_matrix(s.rot[i][b] @ s.rot[j][b].T).magnitude()) for b in s.rot[i] if b in s.rot[j]) + 3 * abs(s.p[i, 2] - s.p[j, 2])
                    if e < best[0]: best = (e, i, j)
            s.cycle = best[1:]
            u = np.array([np.cos(s.dir), np.sin(s.dir)]); s.ds = np.r_[np.diff(s.p[:, :2], axis=0) @ u, 0.]   # how far each frame carries the body forward
            s.speed = float(np.mean(s.ds[s.cycle[0]:s.cycle[1]]))


def _blend_rot(a, b, w):
    out = {}
    for k in set(a) | set(b):
        ra, rb = a.get(k, np.eye(3)), b.get(k, np.eye(3))
        out[k] = (Rt.from_matrix(ra) * Rt.from_rotvec(w * (Rt.from_matrix(ra).inv() * Rt.from_matrix(rb)).as_rotvec())).as_matrix()
    return out


class Actor:
    """One person's frames as they are built: local rotations, root turn, position (x, y), hip height."""
    def __init__(s, person, pos, heading, fps):
        s.p, s.fps, s.pos, s.h = person, fps, np.array(pos, float), heading; s.out = []; s.cache = {}; s.walked = 0.; s.left = {}; s.last = None

    def m(s, name):
        if name not in s.cache: s.cache[name] = Motion(s.p, name, s.fps)
        return s.cache[name]

    def _emit(s, rot, R, z):
        if s.out and len(s.out) and s._fresh > 0:                                       # ease out of the last motion into this one
            w = 1 - s._fresh / BLEND; last = s._last
            rot = _blend_rot(last[0], rot, w); R = (Rt.from_matrix(last[1]) * Rt.from_rotvec(w * (Rt.from_matrix(last[1]).inv() * Rt.from_matrix(R)).as_rotvec())).as_matrix(); z = last[2] + w * (z - last[2]); s._fresh -= 1
        s.out.append(dict(rot=rot, R=R, x=s.pos.copy(), z=z, s=s.walked))

    def begin(s):
        s._fresh = BLEND if s.out else 0
        if s.out: o = s.out[-1]; s._last = (o['rot'], o['R'], o['z'])

    def stay(s, name, seconds, face=None, look=None, resume=False):
        """Do a motion in place, facing 'face' (radians) at its start; small shifts of weight are kept. look: a point, or a function of time giving one (something that moves).
        resume: carry on the same motion from where it was left, rather than from its start."""
        M = s.m(name); n = int(round(seconds * s.fps)); i = s.left.get(name, 0) if resume and s.last == name else 0; i = 0 if i >= M.n else i
        face = s.h if face is None else face; s.begin(); base = s.pos.copy(); k = 0; off = _wrap(face - M.face[i]); p0 = M.p[i, :2]
        while k < n:
            if i >= M.n: i = 0; base = s.pos.copy(); p0 = M.p[0, :2]; off = _wrap(s.h - M.face[0]); s.begin()    # the motion ran out: play it again from here, eased in
            d = _rz(off)[:2, :2] @ (M.p[i, :2] - p0); s.pos = base + d
            rot = dict(M.rot[i]); q = look(s.t) if callable(look) else look
            if q is not None: rot = _look(rot, _wrap(np.arctan2(q[1] - s.pos[1], q[0] - s.pos[0]) - (off + M.face[i])))
            s._emit(rot, _rz(off) @ M.R[i], M.p[i, 2]); s.h = _wrap(off + M.face[i]); i += 1; k += 1
        s.left[name] = i; s.last = name

    def watch(s, where, seconds, safe=4., keep=None):
        """Stand watching something that moves (where(t) -> x, y), turning to keep it in view; if it comes closer than 'safe' metres, back off away from it
        (keep(x, y) -> the nearest spot in their own area) and watch on."""
        end = s.t + seconds; tries = 0
        while s.t < end - .5 / s.fps:
            q = np.asarray(where(s.t), float); d = s.pos - q; dist = float(np.linalg.norm(d))
            if dist < safe and tries < 6:
                tgt = s.pos + d / max(dist, 1e-6) * (safe + 1.5 - dist); tgt = np.asarray(keep(tgt) if keep else tgt, float); tries += 1
                if np.linalg.norm(tgt - s.pos) > .5: s.walk_to(tgt, 'walk'); continue
            ang = float(np.arctan2(q[1] - s.pos[1], q[0] - s.pos[0]))
            if abs(_wrap(ang - s.h)) > 1.0: s.turn(ang)
            s.stay('stand', min(1., end - s.t), look=where, resume=True)

    def walk_to(s, target, name='walk', arrive_face=None):
        """Walk to a point along a straight line, turning smoothly, stepping as recorded."""
        M = s.m(name); a, b = M.cycle; i = a; s.begin(); target = np.array(target, float); s.last = name
        while True:
            d = target - s.pos; dist = float(np.linalg.norm(d))
            if dist < max(M.speed * 1.5, .05) or len(s.out) > 24 * 600: break
            want = float(np.arctan2(d[1], d[0])); s.h = s.h + float(np.clip(_wrap(want - s.h), -2.4 / s.fps, 2.4 / s.fps))   # turning at most about 140 degrees a second
            off = _wrap(s.h - M.dir); step = max(M.ds[i], 0.); s.pos = s.pos + step * np.array([np.cos(s.h), np.sin(s.h)]); s.walked += step
            s._emit(dict(M.rot[i]), _rz(off) @ M.R[i], M.p[i, 2]); i += 1
            if i >= b: i = a
        if arrive_face is not None: s.turn(arrive_face)

    def turn(s, face):
        """Turn on the spot to face a direction, stepping (a slow walk cycle, barely moving)."""
        if abs(_wrap(face - s.h)) < .35: s.h = face; return
        M = s.m('walk_slow'); a, b = M.cycle; i = a; s.begin(); s.last = 'turn'
        while abs(_wrap(face - s.h)) > .05:
            s.h += float(np.clip(_wrap(face - s.h), -1.6 / s.fps, 1.6 / s.fps)); s._emit(dict(M.rot[i]), _rz(_wrap(s.h - M.dir)) @ M.R[i], M.p[i, 2]); i = i + 1 if i + 1 < b else a

    @property
    def t(s): return len(s.out) / s.fps


def _look(rot, ang):
    """Turn the head and neck toward something, as far as a neck turns."""
    ang = float(np.clip(_wrap(ang), -1.2, 1.2)); out = dict(rot)
    for b, w in (('neck01', .4), ('head', .6)): out[b] = _rz(w * ang) @ out.get(b, np.eye(3))
    return out


def play(people, plans, seconds, fps=24, starts=None, headings=None, movers=None, keep=None, camera=None):
    """people: person.Person each; plans: list of steps each (see the top of this file); movers: {name: function of time -> x, y} for things that move (the tiger);
    keep: a function per person that brings a point into their own area; camera: where the camera stands (x, y), so two people talking stand side-on to it. -> frames per person."""
    A = [Actor(p, (starts or [(0., 0.)] * len(people))[i], (headings or [0.] * len(people))[i], fps) for i, p in enumerate(people)]
    todo = [list(pl) for pl in plans]; total = int(round(seconds * fps))
    def lk(q): return (movers or {}).get(q) if isinstance(q, str) else (np.asarray(A[q].pos, float) if isinstance(q, int) else q)   # a name of something moving, a person, or a point
    def run(i, st):
        a = A[i]; kind = st[0]
        if kind == 'walk_to': a.walk_to(st[1], st[2] if len(st) > 2 else 'walk')
        elif kind == 'face':
            q = st[1](a.t) if callable(st[1]) else st[1]; a.turn(float(np.arctan2(q[1] - a.pos[1], q[0] - a.pos[0])) if isinstance(q, (list, tuple, np.ndarray)) else float(q))
        elif kind in LIB and LIB[kind][3] == 'stay': a.stay(kind, float(st[1]), look=lk(st[2]) if len(st) > 2 else None)
        elif kind == 'do': a.stay(st[1], float(st[2]), look=lk(st[3]) if len(st) > 3 else None)
        elif kind == 'watch':
            tg = st[1]; f = (movers or {}).get(tg) if isinstance(tg, str) else None
            if f is None and isinstance(tg, str): a.stay('stand', float(st[2])); return      # nothing of that name here: they just stand
            if f is None: f = (lambda t, q=np.asarray(A[tg].pos if isinstance(tg, int) else tg, float): q)
            a.watch(f, float(st[2]), keep=(keep or [None] * len(A))[i])
        else: raise ValueError(f'unknown step {st}')
    while any(todo):
        for i in range(len(A)):                                                         # everyone runs up to their next step done together
            while todo[i] and todo[i][0][0] != 'with': run(i, todo[i].pop(0))
        pend = [i for i in range(len(A)) if todo[i]]
        if not pend: break
        i = pend[0]; j, what, secs = int(todo[i][0][1]), todo[i][0][2], float(todo[i][0][3])
        if not todo[j] or todo[j][0][0] != 'with' or int(todo[j][0][1]) != i: raise ValueError(f'person {i} waits to {what} with person {j}, who has no matching step')
        todo[i].pop(0); todo[j].pop(0)
        a, b = PAIR[what]
        # each recording is centred on its own speaker, so the two are stood at talking distance, facing each other, between where they were; each walks over
        now = A[j].pos - A[i].pos; u = now / max(np.linalg.norm(now), 1e-6); mid = (A[i].pos + A[j].pos) / 2
        if camera is not None:                                                          # side-on to the camera, so neither hides the other
            c = mid - np.asarray(camera, float); pp = np.array([-c[1], c[0]]) / max(np.linalg.norm(c), 1e-6); u = pp if pp @ u >= 0 else -pp
        spot = {i: mid - u * TALK_GAP / 2, j: mid + u * TALK_GAP / 2}
        fc = {i: float(np.arctan2(u[1], u[0])), j: float(np.arctan2(-u[1], -u[0]))}
        for k in (i, j):
            if np.linalg.norm(spot[k] - A[k].pos) > .25: A[k].walk_to(spot[k], 'walk_slow' if np.linalg.norm(spot[k] - A[k].pos) < 1.5 else 'walk')
        for k in (i, j):                                                                # the one who is early waits, standing, facing the other
            A[k].turn(fc[k])
        for k in (i, j):
            if A[k].t < max(A[i].t, A[j].t) - .05: A[k].stay('stand', max(A[i].t, A[j].t) - A[k].t, face=fc[k])
        for k in (i, j): A[k].turn(fc[k]); A[k].stay(a if k == i else b, secs, face=fc[k])
    for a in A:                                                                          # anyone done early stands until the end
        if a.t < seconds: a.stay('stand', seconds - a.t + .1)
    return [_settle(a, total) for a in A]


def _settle(a, n):
    """Pose the body for each frame, keep the foot that carries the weight where it is on the ground, and stand on the ground."""
    p = a.p; out = []; fix = np.zeros(2); prev = None; zoff = None
    for k in range(n):
        f = a.out[min(k, len(a.out) - 1)]; T = np.eye(4); T[:3, :3] = f['R']; T[:3, 3] = (f['x'][0] + fix[0], f['x'][1] + fix[1], f['z'])
        v, B = p.pose(f['rot'], T)
        zs = [v[s][:, 2].min() for s in p.soles]; st = int(zs[1] < zs[0]); lo = zs[st]; so = v[p.soles[st]]; foot = so[so[:, 2] < lo + .015][:, :2].mean(0)
        if prev is not None and prev[1] == st and np.linalg.norm(foot - prev[0]) < .06:   # planted: whatever moved it is undone
            d = foot - prev[0]; fix -= d; v[:, :2] -= d; B[:, :2, 3] -= d; foot = foot - d
        zoff = -lo if zoff is None else zoff + .5 * (-lo - zoff); v[:, 2] += zoff; B[:, 2, 3] += zoff
        prev = (foot, st); out.append(dict(v=v, B=B, t=k / 24, s=f['s'], grip=foot))
    return out
