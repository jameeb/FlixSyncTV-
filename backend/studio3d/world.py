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
