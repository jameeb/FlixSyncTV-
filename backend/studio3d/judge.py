"""VISTA's running-animal judges (vista/creatures.py) applied to a 3D Studio film. python judge.py <film.mp4> <act> <start> [frames folder with the RGBA pngs] [reference picture] [box x0,y0,x1,y1 of the animal in it]

BODY measures are read from the tiger's own skeleton and skin, re-run without Blender (exact, blind to rendering faults).
FILM measures are read from the finished pictures.
Score = the weakest measured skill x 100 (VISTA does not average, so one weak skill cannot hide behind strong ones). 80 is the pass mark.
Not measured, and said so: danger (no prey in the shot), steps_heard (no sound yet), same_animal (only with Jamee's own picture, never in the public repository)."""
import glob, json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, '..'))
import numpy as np
import tiger, move, acts
from shots import frames_of, SHOTS
from fur import normals
from vista import creatures as Cr

FEET = [(s, F, y) for s, y in (('L', 1), ('R', -1)) for F in 'FH']


def _mesh():
    p = os.path.join(os.environ.get('STUDIO3D_CACHE', '/tmp'), 'tiger_mesh.npz')
    if os.path.exists(p): d = np.load(p); return d['v'].astype(float), d['f'], d['W'].astype(float)
    v, f, L = tiger.build(); W = tiger.weights(v, L); np.savez(p, v=v.astype(np.float32), f=f.astype(np.int32), W=W.astype(np.float32)); return v, f, W


def _flat(P, f):
    """Each triangle laid flat in its own plane, so VISTA's picture-space skin check reads a 3D skin. -> (points (3n, 2), triangles)"""
    a, b, c = P[f[:, 0]], P[f[:, 1]], P[f[:, 2]]; e1, e2 = b - a, c - a; u = e1 / np.linalg.norm(e1, axis=1, keepdims=True); w = np.cross(np.cross(e1, e2), e1); w /= np.maximum(np.linalg.norm(w, axis=1, keepdims=True), 1e-12)
    Q = np.zeros((len(f), 3, 2)); Q[:, 1] = np.c_[(e1 * u).sum(1), (e1 * w).sum(1)]; Q[:, 2] = np.c_[(e2 * u).sum(1), (e2 * w).sum(1)]; return Q.reshape(-1, 2), np.arange(3 * len(f)).reshape(-1, 3)


def _stance(c, s, F):
    g = c.get('run', 0.); u = (c['phase'] - move.W_ph(g, s + F)) % 1; d = move.mix(move.WALK['duty'], move.RUN['duty'], g); return c.get('still', 0.) > .5 or u < d


def _foot(X, s, F, y):
    M = move.A(1, y, 1)
    if F == 'F': R, o, at = X[s + 'fpaw']; q = move.J['knuckle'] * M
    else: R, o, at = X[s + 'hpaw']; q = move.J['ankle'] * M
    return R @ (q - o) + at


def body(act, start, n):
    v, f, W = _mesh(); N = normals(v, f); sk = move.Skin(v, W, N); dt = 1 / 24; L = frames_of(act, start, n)
    skin, ang, slide, reach, lifts, shot_ang, hips = [], {}, [], [], {}, None, {}
    last = {}
    for i, (k, fr) in enumerate(L):
        t = fr * dt; c, X, _, _ = acts.act(k, t); B = move.pose(c); p, _ = sk(B, c, dt)
        if i % 4 == 0:
            r0, T = _flat(v, f); r1, _ = _flat(p, f); ok = np.abs(np.linalg.det(np.stack([r0[T[:, 1]], r0[T[:, 2]]], 2))) > 1e-12; skin.append(Cr.skin(r0, r1, T[ok], np.ones(ok.sum())))
        a = []
        for b in tiger.BONES:
            R = B[b][0]; a += [np.arctan2(R[2, 0], R[0, 0]), np.arctan2(R[1, 0], R[0, 0]), np.arctan2(R[2, 1], R[1, 1])]
        ang.setdefault(k, []).append(a)
        sp = abs(acts.act(k, t + dt)[1] - X)                                           # how far the ground moves under the animal this frame
        for s, F, y in FEET:
            q = _foot(B, s, F, y) + move.A(X, 0, 0); on = _stance(c, s, F); rest = (move.J['knuckle'] if F == 'F' else move.J['ankle'])[2]
            if on: reach.append(abs(q[2] - rest) < .012)
            pq = last.get((k, s, F))
            if on and pq is not None and pq[1]: slide.append(np.hypot(*(q[:2] - pq[0][:2])) / max(sp, .01))
            last[(k, s, F)] = (q, on)
        if c.get('still', 0.) < .5: hips.setdefault(k, []).append((c['phase'], B['hips'][2][2]))
    for k, H in hips.items():                                                           # pelvis lift of each whole stride
        ph = np.array([a for a, _ in H]); z = np.array([b for _, b in H]); cyc = np.floor(ph)
        for q in np.unique(cyc):
            m = cyc == q
            if m.sum() >= 6 and np.ptp(ph[m]) > .8: lifts.setdefault(k, []).append(float(np.ptp(z[m])))
    o = dict(skin_holds=float(np.percentile(skin, 5)), moves_smoothly=float(np.mean([Cr.smooth(np.array(a)) for a in ang.values() if len(a) > 3])))
    if slide: o['feet_grip'] = float(max(0, 1 - np.median(slide)))
    if reach: o['feet_reach'] = float(np.mean(reach))
    sv = [Cr.vary(x) for x in lifts.values() if len(x) >= 3]
    if sv: o['strides_vary'] = float(np.mean(sv))
    return o


def film(path, frames_dir=None, act=None, start=0):
    import cv2
    c = cv2.VideoCapture(path); fps = c.get(cv2.CAP_PROP_FPS); W, H = int(c.get(3)), int(c.get(4)); n = 0; dark = 0
    while True:
        ok, im = c.read()
        if not ok: break
        n += 1; dark += im.std() < 4
    o = dict(_seconds=round(n / fps, 2) if fps else 0, _size=f"{W}x{H}", _frames=n, whole_film=float(n > 0 and dark == 0))
    if frames_dir:                                                                      # light on the animal itself, frame to frame inside each act
        P = sorted(glob.glob(os.path.join(frames_dir, '*.png'))); L = frames_of(act, start, len(P)); lum = []
        for (k, f), p in zip(L, P):
            im = cv2.imread(p, -1); a = im[..., 3] > 200 if im.shape[2] == 4 else np.ones(im.shape[:2], bool)
            if a.sum() > 500: lum.append((k, f, float(cv2.cvtColor(im[..., :3], cv2.COLOR_BGR2GRAY)[a].mean())))
        j = [abs(b[2] - a[2]) for a, b in zip(lum, lum[1:]) if a[0] == b[0] and b[1] == a[1] + 1]
        if j: o['steady_light'] = float(np.clip(1 - np.percentile(j, 95) / 25, 0, 1))
    return o


def score(m):
    k = {a: b for a, b in m.items() if not a.startswith('_') and isinstance(b, (int, float))}; w = min(k, key=k.get); return round(100 * k[w]), w


if __name__ == '__main__':
    a = sys.argv[1:]; path, act, start = a[0], a[1], int(a[2]); fd = a[3] if len(a) > 3 else None
    m = film(path, fd, act, start); m.update(body(act, start, m['_frames'])); s, w = score(m)
    m = {k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}
    print(json.dumps(dict(score=s, weakest=w, passed=s >= 80 and m['_seconds'] >= 30, measures=m, marks={k: Cr.MARKS.get(k) for k in m if k in Cr.MARKS},
                          not_measured=dict(danger='no prey in this film', steps_heard='this film has no sound yet', same_animal="needs Jamee's own picture, which never goes in the public repository")), indent=1))
