"""Picture -> 3D world. A picture and its depth (from MoGe, or any depth map) become a real 3D set in metres: the ground is found and laid flat at z = 0,
the picture's own camera is put back where it stood, and the tiger can walk on that ground, behind and in front of what the picture shows.

python world.py <picture> <depth.npy or .npz with d, f> <out.npz>
The set is exact from the picture's own viewpoint, so the camera in a world film turns and zooms but does not travel: that is what one picture can honestly give."""
import io, json, sys
import numpy as np

GRID = 960                      # columns of the 3D surface; rows follow the picture's shape


def _plane(P, it=400, tol=.04, rng=np.random.default_rng(0)):
    """RANSAC: the flat ground under the lower part of the picture. -> unit normal n, offset c with n.p = c on the ground"""
    best, bn, bc = -1, None, None
    for _ in range(it):
        a, b, c = P[rng.choice(len(P), 3, replace=False)]; n = np.cross(b - a, c - a); L = np.linalg.norm(n)
        if L < 1e-9: continue
        n /= L
        if n[1] > 0: n = -n                                                              # camera y points down; the ground faces up
        if n[1] > -.5: continue                                                          # a wall or a tree trunk, not ground
        k = (np.abs(P @ n - n @ a) < tol * np.maximum(np.linalg.norm(P, axis=1) / 10, 1)).sum()
        if k > best: best, bn, bc = k, n, n @ a
    m = np.abs(P @ bn - bc) < tol * np.maximum(np.linalg.norm(P, axis=1) / 10, 1); Q = P[m]; c0 = Q.mean(0); _, _, V = np.linalg.svd(Q - c0, full_matrices=False); n = V[2] * (1 if V[2][1] < 0 else -1)   # refit on the inliers
    return n, float(n @ c0), float(m.mean())


def build(rgb, depth, focal, grid=GRID):
    """rgb (H, W, 3) uint8; depth (h, w) metres along the view axis, 0 where there is no surface (sky); focal in pixels of depth's width, or in picture widths when < 10.
    -> dict for render3d / Blender: verts, faces, uv in world metres; camera; ground; picture jpeg"""
    import cv2
    H, W = rgb.shape[:2]; h, w = depth.shape; fpx = focal * w if focal < 10 else focal
    gw = min(grid, w); gh = max(2, round(gw * h / w)); d = cv2.resize(depth, (gw, gh), interpolation=cv2.INTER_NEAREST); f = fpx * gw / w
    sky = d <= 0; far = np.percentile(d[~sky], 99.5) * 1.6 if (~sky).any() else 100.; d = np.where(sky, far, d)       # sky becomes a far backdrop
    v, u = np.mgrid[:gh, :gw].astype(np.float64); x = (u + .5 - gw / 2) / f * d; y = (v + .5 - gh / 2) / f * d; P = np.stack([x, y, d], -1).reshape(-1, 3)
    low = (v.ravel() > gh * .55) & ~sky.ravel(); n, c, share = _plane(P[low])
    up = -n if False else n                                                            # in camera coordinates
    fwd = np.array([0, 0, 1.]) - up * up[2]; fwd /= np.linalg.norm(fwd); left = np.cross(up, fwd)
    R = np.stack([fwd, left, up]); o = up * c                                          # camera coords -> world: rows are world x (ahead), y (left), z (up); o = the camera's foot on the ground
    V = (P - o) @ R.T; cam_h = float(-c)                                               # the camera stands cam_h above the ground
    cam = np.array([0., 0., 0.]) - o; cam = R @ cam
    i = np.arange(gh * gw).reshape(gh, gw); a, b, cc, e = i[:-1, :-1], i[:-1, 1:], i[1:, :-1], i[1:, 1:]; F = np.concatenate([np.stack([a, cc, b], -1).reshape(-1, 3), np.stack([b, cc, e], -1).reshape(-1, 3)])
    F0 = F; z = d.ravel(); r = z[F].max(1) / np.maximum(z[F].min(1), 1e-6); F = F[r < 1.12]        # torn edges between near and far things are left open, so nothing false hides the tiger
    UV = np.stack([(u.ravel() + .5) / gw, 1 - (v.ravel() + .5) / gh], 1)
    # what lies behind: far surfaces are carried in behind the edges of near things, and the picture is painted in there, so a moving camera finds background, not a hole
    k = max(3, gw // 40) | 1; db = cv2.dilate(d, np.ones((k, k), np.uint8)); behind = db > d * 1.12
    db = cv2.GaussianBlur(db, (k, k), 0); Pb = np.stack([(u + .5 - gw / 2) / f * db, (v + .5 - gh / 2) / f * db, db], -1).reshape(-1, 3) * 1.01; Vb = (Pb - o) @ R.T
    zb = db.ravel(); rb = zb[F0].max(1) / np.maximum(zb[F0].min(1), 1e-6); Fb = F0[behind.ravel()[F0].any(1)]          # behind, a stretched sheet is fine: the near layer covers it
    hole = cv2.resize(behind.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST); hole = cv2.dilate(hole, np.ones((5, 5), np.uint8))
    small = 960 / W if W > 960 else 1.; pi = cv2.resize(rgb, None, fx=small, fy=small, interpolation=cv2.INTER_AREA); hi = cv2.resize(hole, (pi.shape[1], pi.shape[0]), interpolation=cv2.INTER_NEAREST)
    back = cv2.resize(cv2.inpaint(pi, hi, 9, cv2.INPAINT_TELEA), (W, H), interpolation=cv2.INTER_CUBIC); back = np.where(hole[..., None] > 0, back, rgb)
    ok, jb = cv2.imencode('.jpg', cv2.cvtColor(back, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])
    right, down, ahead = R @ np.array([1., 0, 0]), R @ np.array([0, 1., 0]), R @ np.array([0, 0, 1.])
    g = np.abs(V[:, 2]) < .12; G = V[g & ~sky.ravel()]                                  # where the ground really is, seen in the picture
    ok, jp = cv2.imencode('.jpg', cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    return dict(verts=V.astype(np.float32), faces=F.astype(np.int32), uv=UV.astype(np.float32), picture=jp.tobytes(), back_verts=Vb.astype(np.float32), back_faces=Fb.astype(np.int32), back_picture=jb.tobytes(), cam_loc=cam.astype(np.float64), cam_rot=np.stack([right, -down, -ahead], 1),
                hfov=float(2 * np.arctan(gw / 2 / f)), aspect=float(W / H), ground_share=share, ground=G[:, :2].astype(np.float32) if len(G) else np.zeros((0, 2), np.float32), mean=rgb.reshape(-1, 3).mean(0) / 255)


def save(world, path): np.savez_compressed(path, **{k: (np.frombuffer(v, np.uint8) if isinstance(v, bytes) else np.asarray(v)) for k, v in world.items()})


def load(path):
    z = np.load(path); w = {k: z[k] for k in z.files}
    for k in ('picture', 'back_picture'):
        if k in w: w[k] = w[k].tobytes()
    return w


def _turn(axis, a):
    k = np.asarray(axis, float) / np.linalg.norm(axis); K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


def path(w, move, t):
    """Camera for a world film at time t (0..1) -> location, rotation (columns: right, up, back), zoom. Every move starts exactly where the picture was taken,
    eases in and out, and stays small next to the nearest surface, so the one picture still covers what the camera sees."""
    e = .5 - .5 * np.cos(np.pi * t); R0 = np.asarray(w['cam_rot'], float); loc = np.asarray(w['cam_loc'], float).copy(); G = w['ground']; near = float(np.percentile(G[:, 0], 10)) if len(G) > 200 else 4.
    right, up, back = R0[:, 0], R0[:, 1], R0[:, 2]; near = near * float(w.get('move_scale', 1.))       # a world that showed gaps in its check gets a smaller move (see check in studio.py)
    if move == 'look':                                                                 # turn only as far as the picture reaches past the frame's edge
        zoom = 1.12 + .08 * e; h = float(w['hfov']) / 2; tv = np.tan(h) / float(w['aspect']); rv = np.tan(h) / zoom * min(1, 16 / 9 / float(w['aspect'])) * 9 / 16
        mh = h - np.arctan(np.tan(h) / zoom * min(1, 16 / 9 / float(w['aspect']))); mv = np.arctan(tv) - np.arctan(rv); yaw, pitch = .6 * mh * np.sin(2 * np.pi * t), .5 * mv * np.sin(np.pi * t)
    elif move == 'drift': loc = loc + right * (.06 * near * e); yaw, pitch, zoom = .02 * e, 0., 1.10
    else: loc = loc + up * (.035 * near * e) - back * (.02 * near * e) + right * (.04 * near * e); yaw, pitch, zoom = 0., 0., 1.10      # rises, pushes in and slides a little sideways without turning: turning moves far things as much as near ones and hides the depth
    return loc, _turn((0, 0, 1), yaw) @ _turn(right, pitch) @ R0, zoom


def places(world):
    """Where each act happens on this ground: (start x, y, heading) in world metres, plus the zoom. Broadside acts stand where the tiger fills about a third of the picture;
    the runs come in from deep in the picture toward the camera, so the camera only has to turn."""
    G = world['ground']; t = np.tan(world['hfov'] / 2)
    near, far = (np.percentile(G[:, 0], 15), np.percentile(G[:, 0], 85)) if len(G) > 200 else (6., 25.)
    D = float(np.clip(2.6 / (.36 * 2 * t), max(near, 3.5), max(far, 5.)))                 # distance where a 2.6 m tiger is about 36 % of the frame
    side = -np.pi / 2; c20, s20, c30, s30 = np.cos(.35), np.sin(.35), np.cos(.52), np.sin(.52)
    return dict(D=D, wait=(D, 1.6, side, 1.25), face=(D, 1.6, side, 3.2), stalk=(D, 2.6, side, 1.25), coil=(D, .6, side, 1.25),
                run=(D * .55 + 43 * c20, -1.2 + 43 * s20, np.pi + .35, 1.25), front=(D * .6 + 33.6 * c30, 1.5 - 33.6 * s30, np.pi - .52, 1.25))


if __name__ == '__main__':
    import cv2
    a = sys.argv[1:]; rgb = cv2.cvtColor(cv2.imread(a[0]), cv2.COLOR_BGR2RGB)
    if a[1].endswith('.npz'): z = np.load(a[1]); d, f = z['d'], float(z['f'])
    else: d = np.load(a[1]); f = float(a[3])
    w = build(rgb, d.astype(np.float32), f); save(w, a[2]); print(json.dumps(dict(camera_height=round(float(w['cam_loc'][2]), 2), ground_share=round(w['ground_share'], 2), fov_deg=round(np.degrees(w['hfov']), 1), faces=len(w['faces']), places={k: [round(x, 2) for x in v] if isinstance(v, tuple) else round(v, 2) for k, v in places(w).items()})))


def walkable(w, rows=False):
    """The ground someone can walk on, as world (x, y) points: flat, at ground height, seen in the picture, and not water, sky or fire (from the life masks stored with the world)."""
    import cv2
    V = np.asarray(w['verts'], np.float32); UV = np.asarray(w['uv']); gw = len(np.unique(UV[:, 0])); gh = len(V) // gw if gw else 0
    if not gw or gw * gh != len(V): G = np.asarray(w['ground'], np.float32); return (G, np.full(len(G), .5, np.float32)) if rows else G
    P = V.reshape(gh, gw, 3); Q = cv2.GaussianBlur(P, (0, 0), 3); n = np.cross(np.gradient(Q, axis=1), np.gradient(Q, axis=0)); n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9   # depth is grainy: normals from a smoothed surface
    ok = (np.abs(P[..., 2]) < .12) & (np.abs(n[..., 2]) > .85)
    for kind in ('water', 'sky', 'fire'):
        if 'live_' + kind not in w: continue
        m = cv2.resize(np.asarray(w['live_' + kind], np.float32), (gw, gh), interpolation=cv2.INTER_AREA) > .3
        if kind == 'water' and m.sum() > 50:                                             # the water mask finds the water's middle, not always its edges: grow it over the flat ground
            pic = cv2.resize(cv2.imdecode(np.frombuffer(w['picture'], np.uint8), cv2.IMREAD_COLOR), (gw, gh), interpolation=cv2.INTER_AREA)   # that looks like the same water
            lab = cv2.cvtColor(pic, cv2.COLOR_BGR2LAB).reshape(-1, 3).astype(np.float64); r = lab[m.ravel()]; mu = r.mean(0); C = np.cov(r.T) + np.eye(3) * 4
            d2 = np.einsum('ij,jk,ik->i', lab - mu, np.linalg.inv(C), lab - mu).reshape(gh, gw); cand = ((d2 < 9) & ok) | m
            nl, lb = cv2.connectedComponents(cand.astype(np.uint8)); hit = np.unique(lb[m]); m = np.isin(lb, hit[hit > 0]) | m
            m = cv2.dilate(m.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0                # and a step back from the water's edge
        ok &= ~m
    ok = cv2.morphologyEx(ok.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    G = P[ok][:, :2].astype(np.float32)
    return (G, (np.nonzero(ok)[0].astype(np.float32) + .5) / gh) if rows else G           # rows: how far down the picture each point is (0 top, 1 bottom)


def lane(w, D, y0, rx, ry, k=1., shape='loop', keep_out=(), body=0., move=None, height=1.8):
    """Fit a walk (an oval, or a straight line across) to the ground that is really there: every step on walkable ground (walkable()), the whole walk inside the frame
    with a margin, from head (height, world units) to feet, all through the camera move (body: how far a long animal reaches past its path), and clear of the walks in keep_out ((D, y, half depth, half width) ovals of the others, with the room to spare already added; world units).
    -> D, y0, rx, ry (world units), and the share of the walk that is on ground in view."""
    from scipy.spatial import cKDTree
    G, row = walkable(w, rows=True); t = float(np.tan(float(w["hfov"]) / 2))
    G = G[row < .95]
    hf = float(w['hfov']); pa = float(w['aspect']); cams = []
    for tt in np.linspace(0, 1, 9):                                                      # the camera along its move: a walk must stay in view all the way, not only in the first frame
        loc, R, zoom = path(w, move or 'drift', float(tt)); th_ = np.tan(hf / 2) / zoom * min(1, 16 / 9 / pa); cams.append((loc, R, th_ * .9, th_ * 9 / 16 * .9))
    def seen(Q):
        ok = np.ones(len(Q), bool)
        for z in (0., height):
            P3 = np.c_[Q, np.full(len(Q), z)]
            for loc, R, tx, ty in cams:
                c_ = (P3 - loc) @ R; dz = np.maximum(-c_[:, 2], 1e-6); ok &= (c_[:, 2] < 0) & (np.abs(c_[:, 0] / dz) < tx - body / dz * .5) & (np.abs(c_[:, 1] / dz) < ty)
        return ok
    if len(G) < 200: return D, y0, rx, ry, 0.
    tree = cKDTree(G); sp = float(np.median(tree.query(G[:: max(1, len(G) // 2000)], 2)[0][:, 1])); near = float(np.percentile(G[:, 0], 3)) + body * .5; far = float(np.percentile(G[:, 0], 92))
    th = np.linspace(0, 2 * np.pi, 96, endpoint=False)
    def pts(D, y0, rx, ry): return np.stack([D + rx * np.cos(th), y0 + ry * np.sin(th)], 1) if shape == 'loop' else np.stack([np.full(48, D), np.linspace(y0 - ry, y0 + ry, 48)], 1)
    def good(Q):
        on = tree.query(Q)[0] < max(4 * sp, .05 * Q[:, 0].mean()); view = seen(Q) & (Q[:, 0] > near) & (Q[:, 0] < far)
        clear = np.ones(len(Q), bool)
        for d_, yo, ax, by in keep_out: clear &= ((Q[:, 0] - d_) / ax) ** 2 + ((Q[:, 1] - yo) / by) ** 2 > 1   # outside the others' walks, with room to spare
        return on & view & clear
    best = (D, y0, rx, ry, 0., True, -9.)
    for D_ in sorted({float(np.clip(D * f, near + rx, far - rx)) for f in (1, .8, 1.25, .65, 1.5, 1.8, 2.2, 2.8, 3.5)}, key=lambda d: abs(d - D)):
        band = G[np.abs(G[:, 0] - D_) < max(.15 * D_, 3 * sp)]
        if len(band) < 30: continue
        lo, hi = np.percentile(band[:, 1], [8, 92])
        for c0 in (float(np.clip(y0, lo, hi)), .55 * lo + .45 * hi, .45 * lo + .55 * hi, .8 * lo + .2 * hi, .2 * lo + .8 * hi):   # where asked, else left or right of the others
          for thin in (False, True):                                                       # thin: a back-and-forth along a narrow strip of ground (a far shore, a path)
            c, a, b = c0, (.12 * k if thin else rx * D_ / D), ry * D_ / D
            for _ in range(10):
                s = float(good(pts(D_, c, a, b)).mean()); small = b < .6 * k + body          # a walk under about a metre across (more for a tiger) looks like pacing on the spot
                sc = s - .5 * small - .3 * (s < .9)                                          # a smaller walk on real ground beats a wide one through water
                if sc > best[6]: best = (D_, c, a, b, s, small, sc)
                if s >= .97 and not small: return best[:5]
                a *= .86; b *= .86
    return best[:5]


def heights(w):
    """The ground's own height under any (x, y), from the world's surface where it lies near ground level: the found ground is flat only on average, and feet set on
    the average would float above a dip or sink into a bump. -> f(xy array or one point) -> z (world units)."""
    from scipy.spatial import cKDTree
    import cv2
    V = np.asarray(w['verts'], np.float32); UV = np.asarray(w['uv']); gw = len(np.unique(UV[:, 0])); gh = len(V) // gw if gw else 0
    if not gw or gw * gh != len(V): return lambda q: np.zeros(len(np.atleast_2d(q))) if np.ndim(q) > 1 else 0.
    P = V.reshape(gh, gw, 3); Q = cv2.GaussianBlur(P, (0, 0), 2); ok = np.abs(Q[..., 2]) < .25 * max(float(w['cam_loc'][2]), 1e-3)
    S = Q[ok][:, :3]
    if len(S) < 50: return lambda q: np.zeros(len(np.atleast_2d(q))) if np.ndim(q) > 1 else 0.
    tree = cKDTree(S[:, :2])
    def f(q):
        q2 = np.atleast_2d(np.asarray(q, float)[..., :2]); d, i = tree.query(q2, 12); z = np.median(S[i, 2], 1); z[d.min(1) > .5 * float(w['cam_loc'][2])] = 0.   # far from any seen ground: the flat ground
        return z if np.ndim(q) > 1 else float(z[0])
    return f
