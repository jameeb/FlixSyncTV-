"""Procedural physics scenes with exact ground truth (a stand-in for 3D Studio V3 reference tracks).

Each clip: spheres under gravity on a checkered floor, seen by a pinhole camera that may move (dolly / orbit / static).
Physics: gravity, floor bounce with restitution, sphere-sphere collisions with momentum transfer (unequal masses),
optional elastic squash on impact. Ground truth per frame: RGB, camera-space depth, instance ids, world XYZ point map,
intrinsics K, world->camera extrinsics, 3D object centres, and per-clip phenomenon labels.
Everything is numpy, deterministic from the seed."""
import numpy as np

PALETTE = np.array([[0.95, 0.15, 0.15], [0.15, 0.85, 0.2], [0.2, 0.35, 0.95], [0.95, 0.85, 0.1], [0.9, 0.2, 0.85]], np.float32)
SKY = np.array([0.08, 0.1, 0.18], np.float32)


def look_at(eye, target, up=(0, 1, 0)):
    eye, target, up = map(lambda v: np.asarray(v, np.float64), (eye, target, up))
    f = target - eye; f /= np.linalg.norm(f)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f)
    R = np.stack([r, -u, f])            # camera axes: x right, y down, z forward
    t = -R @ eye
    return R, t


def simulate(rng, n_obj, n_frames, fps=12.0, substeps=8, squash=False, squash_recover=0.25):
    """squash_recover: legacy 0.25 (dataset r1; the squash recovers within ~2 substeps so it is almost never visible in
    rendered frames) vs 0.02 (visible for ~3 frames; use for elastic-motion experiments)."""
    g = 9.81
    pos = np.zeros((n_obj, 3)); vel = np.zeros((n_obj, 3))
    rad = rng.uniform(0.25, 0.45, n_obj); mass = rad ** 3
    for i in range(n_obj):
        for _ in range(100):
            p = np.array([rng.uniform(-1.4, 1.4), rng.uniform(0.6, 2.2), rng.uniform(-0.8, 0.8)])
            if all(np.linalg.norm(p - pos[j]) > rad[i] + rad[j] + 0.05 for j in range(i)):
                break
        pos[i] = p
        vel[i] = [rng.uniform(-1.5, 1.5), rng.uniform(-0.5, 1.5), rng.uniform(-0.4, 0.4)]
    if n_obj >= 2 and rng.random() < 0.7:     # aim two objects at each other -> collision likely
        d = pos[1] - pos[0]; d[1] = 0; d /= (np.linalg.norm(d) + 1e-9)
        sp = rng.uniform(1.5, 2.8); vel[0, [0, 2]] = (d * sp)[[0, 2]]; vel[1, [0, 2]] = (-d * sp)[[0, 2]]
        pos[1, 1] = pos[0, 1] = max(pos[0, 1], pos[1, 1])
    e_floor = rng.uniform(0.55, 0.85)
    dt = 1.0 / fps / substeps
    P, S = [], []
    sq = np.ones(n_obj)                 # vertical scale for elastic squash
    ev = {'floor_bounce': 0, 'collision': 0, 'max_impulse': 0.0}
    for f in range(n_frames):
        P.append(pos.copy()); S.append(sq.copy())
        for _ in range(substeps):
            vel[:, 1] -= g * dt
            pos += vel * dt
            for i in range(n_obj):
                if pos[i, 1] - rad[i] < 0:
                    pos[i, 1] = rad[i]
                    if vel[i, 1] < -0.3:
                        ev['floor_bounce'] += 1
                        if squash: sq[i] = max(0.55, 1 - 0.08 * abs(vel[i, 1]))
                    vel[i, 1] = -vel[i, 1] * e_floor; vel[i, [0, 2]] *= 0.98
                for k in (0, 2):
                    lim = 2.2 if k == 0 else 1.3
                    if abs(pos[i, k]) > lim - rad[i]:
                        pos[i, k] = np.sign(pos[i, k]) * (lim - rad[i]); vel[i, k] *= -0.8
            for i in range(n_obj):
                for j in range(i + 1, n_obj):
                    d = pos[j] - pos[i]; dist = np.linalg.norm(d); mind = rad[i] + rad[j]
                    if dist < mind and dist > 1e-9:
                        nrm = d / dist; rel = np.dot(vel[i] - vel[j], nrm)
                        if rel > 0:
                            J = (1 + 0.9) * rel / (1 / mass[i] + 1 / mass[j])
                            vel[i] -= J / mass[i] * nrm; vel[j] += J / mass[j] * nrm
                            ev['collision'] += 1; ev['max_impulse'] = max(ev['max_impulse'], float(J))
                            if squash: sq[i] = sq[j] = 0.8
                        ov = mind - dist
                        pos[i] -= nrm * ov * mass[j] / (mass[i] + mass[j]); pos[j] += nrm * ov * mass[i] / (mass[i] + mass[j])
            sq = np.minimum(1.0, sq + squash_recover * substeps * dt * 12)
    return np.array(P), np.array(S), rad, mass, e_floor, ev


def camera_path(rng, n_frames, kind):
    target = np.array([0.0, 0.7, 0.0]); base_r = rng.uniform(3.6, 4.4); h = rng.uniform(1.3, 2.0); a0 = rng.uniform(-0.3, 0.3)
    Rs, ts, eyes = [], [], []
    for f in range(n_frames):
        u = f / max(1, n_frames - 1)
        a, r, hh = a0, base_r, h
        if kind == 'orbit': a = a0 + 0.35 * u
        elif kind == 'dolly': r = base_r - 1.0 * u
        elif kind == 'crane': hh = h + 0.8 * u
        eye = target + np.array([r * np.sin(a), hh, -r * np.cos(a)])
        R, t = look_at(eye, target); Rs.append(R); ts.append(t); eyes.append(eye)
    return np.array(Rs), np.array(ts), np.array(eyes)


def render(P, S, rad, Rs, ts, H, W, fov_deg=50.0):
    """Analytic ray casting: spheres (vertical squash = ellipsoid) + floor plane y=0."""
    T, N = P.shape[:2]
    fpx = 0.5 * W / np.tan(np.deg2rad(fov_deg) / 2)
    K = np.array([[fpx, 0, W / 2], [0, fpx, H / 2], [0, 0, 1.0]])
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    dirs_c = np.stack([(xs - W / 2) / fpx, (ys - H / 2) / fpx, np.ones_like(xs)], -1)
    rgb = np.zeros((T, H, W, 3), np.float32); depth = np.zeros((T, H, W), np.float32)
    inst = np.full((T, H, W), -1, np.int16); xyz = np.zeros((T, H, W, 3), np.float32)
    light = np.array([0.4, 1.0, -0.3]); light /= np.linalg.norm(light)
    for f in range(T):
        R, t = Rs[f], ts[f]; eye = -R.T @ t
        d = dirs_c @ R; d /= np.linalg.norm(d, axis=-1, keepdims=True)    # world ray dirs
        best = np.full((H, W), np.inf); hit = np.full((H, W), -1, int); nrm = np.zeros((H, W, 3))
        with np.errstate(invalid='ignore', divide='ignore'):
            tf = -eye[1] / d[..., 1]
        okf = (tf > 0) & np.isfinite(tf)
        best = np.where(okf, tf, best); hit = np.where(okf, 0, hit); nrm[okf] = [0, 1, 0]
        for i in range(N):
            sc = np.array([1.0, S[f, i], 1.0])
            o = (eye - P[f, i]) / sc; dd = d / sc
            a = (dd ** 2).sum(-1); b = 2 * (o * dd).sum(-1); c = (o ** 2).sum() - rad[i] ** 2
            disc = b * b - 4 * a * c
            ok = disc > 0
            tt = np.where(ok, (-b - np.sqrt(np.maximum(disc, 0))) / (2 * a), np.inf)
            closer = ok & (tt > 0) & (tt < best)
            best = np.where(closer, tt, best); hit = np.where(closer, i + 1, hit)
            pw = eye + d * tt[..., None]
            with np.errstate(invalid='ignore'):
                nn = (pw - P[f, i]) / (sc ** 2); nn /= (np.linalg.norm(nn, axis=-1, keepdims=True) + 1e-9)
            nrm[closer] = nn[closer]
        pw = eye + d * np.where(np.isfinite(best), best, 0)[..., None]
        nrm = np.nan_to_num(nrm)
        shade = np.clip((nrm * light).sum(-1), 0, 1) * 0.75 + 0.25
        img = np.tile(SKY, (H, W, 1))
        fl = hit == 0
        chk = ((np.floor(pw[..., 0] * 2) + np.floor(pw[..., 2] * 2)) % 2 == 0)
        fcol = np.where(chk[..., None], 0.62, 0.38) * np.ones(3)
        # contact shadows
        sh = np.ones((H, W))
        for i in range(N):
            dxz = np.hypot(pw[..., 0] - P[f, i, 0], pw[..., 2] - P[f, i, 2])
            sh = np.minimum(sh, np.clip(dxz / (rad[i] * (1 + 0.4 * P[f, i, 1])), 0.45, 1.0))
        img[fl] = (fcol * sh[..., None])[fl]
        for i in range(N):
            m = hit == i + 1
            img[m] = PALETTE[i % len(PALETTE)] * shade[m][:, None]
        rgb[f] = img
        pc = (pw - eye) @ R.T                   # camera coords
        dep = np.where(hit >= 0, np.minimum(pc[..., 2], 30.0), 0)
        depth[f] = dep; inst[f] = hit; xyz[f] = np.where((hit >= 0)[..., None], pw, 0)
    return rgb, depth, inst, xyz, K


def make_clip(seed, H=32, W=32, T=12, n_obj=None, cam=None, squash=None, squash_recover=0.25):
    rng = np.random.default_rng(seed)
    n_obj = n_obj or int(rng.integers(1, 4))
    cam = cam or rng.choice(['static', 'static', 'orbit', 'dolly', 'crane'])
    squash = bool(rng.random() < 0.4) if squash is None else squash
    P, S, rad, mass, e, ev = simulate(rng, n_obj, T, squash=squash, squash_recover=squash_recover)
    Rs, ts, eyes = camera_path(rng, T, cam)
    rgb, depth, inst, xyz, K = render(P, S, rad, Rs, ts, H, W)
    labels = {'gravity_falling': 1, 'rigid_body_motion': 1, 'collision': int(ev['collision'] > 0),
              'elastic_motion': int(squash and (ev['floor_bounce'] + ev['collision']) > 0), 'floor_bounce': int(ev['floor_bounce'] > 0)}
    return {'rgb': rgb, 'depth': depth, 'inst': inst, 'xyz': xyz, 'K': K, 'R': Rs, 't': ts, 'centres': P, 'squash': S,
            'radius': rad, 'mass': mass, 'restitution': e, 'events': ev, 'camera': str(cam), 'labels': labels, 'seed': seed}


def project(K, R, t, X):
    pc = X @ R.T + t
    uv = pc[..., :2] / pc[..., 2:3] * np.array([K[0, 0], K[1, 1]]) + K[:2, 2]
    return uv, pc[..., 2]
