"""CPU perception annotators and MMPhysVideo-style perceptual video encoding.

Replacements for the paper's GPU annotators (SAM3 / VGGT / SpatialTrackerV2), all CPU and weight-free by default:
  - tracks:      DIS optical flow (OpenCV) chained frame to frame, forward-backward consistency -> visibility.
  - segmentation: dominant-motion (camera) compensation by RANSAC homography on the tracks; points that move
                 independently are grouped into instances by connected components + motion-similarity merging.
                 Studio V3 instance ids are used instead whenever a reference track supplies them (exact).
  - geometry:    point maps from depth + intrinsics (+ extrinsics -> world frame). Depth comes from Studio V3
                 reference tracks when present; for live footage an optional ONNX depth model can be plugged in
                 (depth_fn), nothing is downloaded by this module.
  - 3D tracks:   2D tracks lifted with depth at each frame (camera -> world with extrinsics when known).
Encodings (all produce a 3-channel video in [0,1], same shape as the RGB clip, so the existing VAE encodes them unchanged):
  unified (paper): tracked 3D points sampled inside subject masks, coloured by normalised (x, y, 1/z) in frame-1
                   camera coordinates, colour fixed per point, re-projected into every frame with a z-buffer.
  seg / pointmap / tracks: single-modality encodings used for the per-technique ablations."""
import numpy as np, cv2


def _gray(f):
    return cv2.cvtColor((np.clip(f, 0, 1) * 255).astype(np.uint8), cv2.COLOR_RGB2GRAY)


def flows(rgb, preset=cv2.DISOPTICAL_FLOW_PRESET_MEDIUM):
    dis = cv2.DISOpticalFlow_create(preset)
    g = [_gray(f) for f in rgb]
    fw = [dis.calc(g[i], g[i + 1], None) for i in range(len(g) - 1)]
    bw = [dis.calc(g[i + 1], g[i], None) for i in range(len(g) - 1)]
    return fw, bw


def _bilinear(field, pts):
    H, W = field.shape[:2]
    x = np.clip(pts[:, 0] - 0.5, 0, W - 1.001); y = np.clip(pts[:, 1] - 0.5, 0, H - 1.001)
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int); ax = (x - x0)[:, None]; ay = (y - y0)[:, None]
    return (field[y0, x0] * (1 - ax) * (1 - ay) + field[y0, x0 + 1] * ax * (1 - ay) +
            field[y0 + 1, x0] * (1 - ax) * ay + field[y0 + 1, x0 + 1] * ax * ay)


def track_points(rgb, pts0, fb_thresh=1.0, fl=None):
    """Chain flow from frame 0. Returns tracks (T,N,2) pixel coords and visibility (T,N)."""
    fw, bw = fl or flows(rgb)
    T = len(rgb); H, W = rgb.shape[1:3]
    tr = np.zeros((T, len(pts0), 2), np.float32); vis = np.ones((T, len(pts0)), bool)
    tr[0] = pts0; alive = np.ones(len(pts0), bool)
    for i in range(T - 1):
        p = tr[i]; q = p + _bilinear(fw[i], p)
        back = q + _bilinear(bw[i], q)
        err = np.linalg.norm(back - p, axis=1)
        inside = (q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H)
        alive &= inside & (err < fb_thresh * max(1.0, 0.02 * max(H, W)))
        tr[i + 1] = np.where(alive[:, None], q, p); vis[i + 1] = alive
    return tr, vis


def track_points_lk(rgb, pts0, fb_thresh=1.0, win=9, levels=4, k_nn=8):
    """Pyramidal Lucas-Kanade per point, chained frame to frame, forward-backward check. Points that fail the check
    (textureless interiors, blur) are carried by the median motion of their k nearest reliable neighbours, and are
    only dropped when no reliable neighbour remains or they leave the frame."""
    T, H, W = rgb.shape[:3]; g = [_gray(f) for f in rgb]
    tr = np.zeros((T, len(pts0), 2), np.float32); vis = np.ones((T, len(pts0)), bool)
    tr[0] = pts0; alive = np.ones(len(pts0), bool)
    kw = dict(winSize=(win, win), maxLevel=levels, criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01))
    for i in range(T - 1):
        p = tr[i].reshape(-1, 1, 2) - 0.5
        q, st, _ = cv2.calcOpticalFlowPyrLK(g[i], g[i + 1], p, None, **kw)
        b, st2, _ = cv2.calcOpticalFlowPyrLK(g[i + 1], g[i], q, None, **kw)
        err = np.linalg.norm((b - p)[:, 0], axis=1); q = q[:, 0] + 0.5
        good = (st[:, 0] == 1) & (st2[:, 0] == 1) & (err < fb_thresh * max(1.0, 0.01 * max(H, W))) & alive
        if good.sum() >= 3:
            gp = tr[i][good]; gd = (q - tr[i])[good]
            bad = np.nonzero(alive & ~good)[0]
            if len(bad):
                d2 = ((tr[i][bad, None] - gp[None]) ** 2).sum(-1)
                nn = np.argsort(d2, 1)[:, :k_nn]
                near = np.take_along_axis(d2, nn, 1).min(1) < (0.08 * max(H, W)) ** 2
                q[bad] = tr[i][bad] + np.median(gd[nn], axis=1)
                alive[bad[~near]] = False
        else:
            alive &= good
        inside = (q[:, 0] >= 0) & (q[:, 0] < W) & (q[:, 1] >= 0) & (q[:, 1] < H)
        alive &= inside
        tr[i + 1] = np.where(alive[:, None], q, tr[i]); vis[i + 1] = alive
    return tr, vis


def grid_points(H, W, step):
    ys, xs = np.mgrid[step / 2:H:step, step / 2:W:step]
    return np.stack([xs.ravel(), ys.ravel()], 1).astype(np.float32)


def _refine_grabcut(img8, comp):
    H, W = comp.shape
    ys, xs = np.nonzero(comp)
    pad = max(2, int(0.15 * max(np.ptp(xs), np.ptp(ys)) + 2))
    x0, x1, y0, y1 = max(0, xs.min() - pad), min(W, xs.max() + pad + 1), max(0, ys.min() - pad), min(H, ys.max() + pad + 1)
    m = np.full((H, W), cv2.GC_BGD, np.uint8); m[y0:y1, x0:x1] = cv2.GC_PR_BGD
    m[comp] = cv2.GC_PR_FGD
    core = cv2.erode(comp.astype(np.uint8), np.ones((3, 3), np.uint8)).astype(bool)
    m[core] = cv2.GC_FGD
    try:
        bg, fg = np.zeros((1, 65)), np.zeros((1, 65))
        cv2.grabCut(img8, m, None, bg, fg, 2, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return comp
    out = (m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)
    return out if out.sum() <= 2.5 * comp.sum() else comp


def _fill_holes(m):
    f = m.astype(np.uint8).copy(); h, w = f.shape
    pad = np.zeros((h + 2, w + 2), np.uint8); pad[1:-1, 1:-1] = f
    ff = pad.copy(); cv2.floodFill(ff, None, (0, 0), 1)
    return (pad | (1 - ff))[1:-1, 1:-1].astype(bool)


def _homography(a8, b8):
    """Dominant (camera / background) motion a->b from sparse LK features + RANSAC."""
    ga, gb = cv2.cvtColor(a8, cv2.COLOR_BGR2GRAY), cv2.cvtColor(b8, cv2.COLOR_BGR2GRAY)
    p = cv2.goodFeaturesToTrack(ga, 400, 0.01, 3)
    if p is None or len(p) < 8: return np.eye(3)
    q, st, _ = cv2.calcOpticalFlowPyrLK(ga, gb, p, None, winSize=(9, 9), maxLevel=2)
    ok = st[:, 0] == 1
    if ok.sum() < 8: return np.eye(3)
    Hm, _ = cv2.findHomography(p[ok], q[ok], cv2.RANSAC, 1.0)
    return Hm if Hm is not None else np.eye(3)


def motion_segment(rgb, fl=None, min_px=None, thresh=None, refine=True):
    """Instance masks for independently moving subjects, frame by frame, CPU only, no weights.
    1) background/camera motion = homography from sparse LK features + RANSAC;
    2) three-frame compensated differencing (min of |I_t - warp(I_t-1)| and |I_t - warp(I_t+1)|) marks movers at t
       without ghosts;
    3) each mover component is refined to its silhouette with GrabCut (colour model);
    4) identities carried across frames by dense-flow-warped overlap.
    Returns inst (T,H,W) int16, 0 = background, k>0 = subject k."""
    T, H, W = rgb.shape[:3]
    fw, bw = fl or flows(rgb)
    min_px = min_px or max(4, int(H * W * 0.0015))
    im8 = [(np.clip(f, 0, 1) * 255).astype(np.uint8)[..., ::-1].copy() for f in rgb]
    def cdiff(t, s):
        Hm = _homography(im8[s], im8[t])
        w = cv2.warpPerspective(rgb[s], Hm, (W, H), borderMode=cv2.BORDER_REPLICATE)
        return np.abs(rgb[t] - w).max(-1)
    ys, xs = np.mgrid[0:H, 0:W].astype(np.float32) + 0.5
    inst = np.zeros((T, H, W), np.int16); next_id = 1
    for i in range(T):
        a, b = (i - 1, i + 1) if 0 < i < T - 1 else ((i + 1, i + 2) if i == 0 else (i - 1, i - 2))
        d = np.minimum(cdiff(i, a), cdiff(i, b))
        thr = thresh or max(0.06, float(np.median(d) + 6 * np.median(np.abs(d - np.median(d)))))
        m = cv2.morphologyEx((d > thr).astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8))
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8)).astype(bool)
        n, lab = cv2.connectedComponents(m.astype(np.uint8), connectivity=8)
        if i > 0:
            prev = inst[i - 1]
            mx = np.clip((xs + fw[i - 1][..., 0]).astype(int), 0, W - 1); my = np.clip((ys + fw[i - 1][..., 1]).astype(int), 0, H - 1)
            warped = np.zeros_like(prev); warped[my, mx] = prev
            warped = cv2.dilate(warped.astype(np.uint16), np.ones((3, 3), np.uint8)).astype(np.int16)
        for c in range(1, n):
            comp = _fill_holes(lab == c)
            if comp.sum() < min_px: continue
            full = _refine_grabcut(im8[i], comp) if refine else comp
            full &= inst[i] == 0
            if full.sum() < min_px: continue
            if i > 0:
                ids, cnt = np.unique(warped[full], return_counts=True); ok = ids > 0
                if ok.any():
                    inst[i][full] = ids[ok][np.argmax(cnt[ok])]; continue
            inst[i][full] = next_id; next_id += 1
    return inst


def unproject(depth, K):
    H, W = depth.shape
    ys, xs = np.mgrid[0:H, 0:W] + 0.5
    x = (xs - K[0, 2]) / K[0, 0] * depth; y = (ys - K[1, 2]) / K[1, 1] * depth
    return np.stack([x, y, depth], -1)


def pointmap(depth, K, R=None, t=None):
    """(T,H,W,3) point map; world frame when extrinsics are given (world->camera X_c = R X_w + t)."""
    out = np.stack([unproject(d, K) for d in depth])
    if R is not None:
        out = np.stack([(pm - t[i]) @ R[i] for i, pm in enumerate(out)])
    return out.astype(np.float32)


def lift_tracks(tr, vis, depth, K, R=None, t=None):
    T, N = tr.shape[:2]; X = np.zeros((T, N, 3), np.float32)
    for i in range(T):
        d = _bilinear(depth[i][..., None], tr[i])[:, 0]
        xc = np.stack([(tr[i, :, 0] - K[0, 2]) / K[0, 0] * d, (tr[i, :, 1] - K[1, 2]) / K[1, 1] * d, d], 1)
        X[i] = (xc - t[i]) @ R[i] if R is not None else xc
    return X


def _splat(H, W, uv, z, col, r):
    img = np.zeros((H, W, 3), np.float32); zb = np.full((H, W), np.inf)
    order = np.argsort(-z)
    for k in order:
        u, v = uv[k]
        x0, x1 = int(max(0, np.floor(u - r))), int(min(W, np.ceil(u + r))); y0, y1 = int(max(0, np.floor(v - r))), int(min(H, np.ceil(v + r)))
        if x1 <= x0 or y1 <= y0: continue
        sub = zb[y0:y1, x0:x1]; closer = z[k] <= sub
        img[y0:y1, x0:x1][closer] = col[k]; sub[closer] = z[k]
    return img


def encode_unified(tr, vis, X_world, K, R, t, H, W, inst0=None, n_points=None, rng=None):
    """Paper encoding. tr/vis/X_world: tracks of points sampled inside subject masks."""
    T, N = tr.shape[:2]
    Xc0 = X_world[0] @ R[0].T + t[0]
    feat = np.stack([Xc0[:, 0], Xc0[:, 1], 1.0 / np.maximum(Xc0[:, 2], 1e-3)], 1)
    lo, hi = feat.min(0), feat.max(0); col = (feat - lo) / np.maximum(hi - lo, 1e-6)
    col = 0.15 + 0.85 * col                      # keep subjects away from the black background
    area = H * W; r = max(0.6, 0.5 * np.sqrt(area / max(N, 1)))
    out = np.zeros((T, H, W, 3), np.float32)
    for i in range(T):
        m = vis[i]
        Xc = X_world[i, m] @ R[i].T + t[i]
        uv = Xc[:, :2] / np.maximum(Xc[:, 2:3], 1e-3) * np.array([K[0, 0], K[1, 1]]) + K[:2, 2]
        out[i] = _splat(H, W, uv, Xc[:, 2], col[m], r)
    return out


ID_COLORS = np.array([[0, 0, 0], [1, .2, .2], [.2, 1, .2], [.2, .4, 1], [1, 1, .2], [1, .2, 1], [.2, 1, 1], [1, .6, .2]], np.float32)


def encode_seg(inst):
    return ID_COLORS[np.clip(inst, 0, len(ID_COLORS) - 1)]


def encode_pointmap(pm, valid):
    lo = np.percentile(pm[valid], 2, axis=0); hi = np.percentile(pm[valid], 98, axis=0)
    out = np.clip((pm - lo) / np.maximum(hi - lo, 1e-6), 0, 1).astype(np.float32)
    out[~valid] = 0
    return out


def encode_tracks2d(tr, vis, H, W):
    col = np.stack([tr[0, :, 0] / W, tr[0, :, 1] / H, np.full(tr.shape[1], 0.6)], 1).astype(np.float32)
    r = max(0.6, 0.5 * np.sqrt(H * W / max(tr.shape[1], 1)))
    return np.stack([_splat(H, W, tr[i, vis[i]], np.zeros(vis[i].sum()), col[vis[i]], r) for i in range(len(tr))])


def sample_in_masks(inst0, n, rng):
    ys, xs = np.nonzero(inst0 > 0)
    if len(xs) == 0: return np.zeros((0, 2), np.float32)
    k = rng.choice(len(xs), size=min(n, len(xs)), replace=False)
    return np.stack([xs[k] + rng.uniform(0.1, 0.9, len(k)), ys[k] + rng.uniform(0.1, 0.9, len(k))], 1).astype(np.float32)


def annotate(clip, modality='unified', source='annotator', n_points=600, seed=0, depth_fn=None):
    """Build the perceptual video for one clip.
    source='annotator': CPU tracking + motion segmentation from pixels; geometry from clip depth/camera (Studio V3 style)
                        or depth_fn(rgb)->depth for live footage.
    source='reference': exact Studio V3 reference-track ids/geometry (no estimation)."""
    rng = np.random.default_rng(seed)
    rgb = clip['rgb']; T, H, W = rgb.shape[:3]; K = clip['K']
    R, t = clip.get('R'), clip.get('t')
    depth = clip['depth'] if clip.get('depth') is not None else depth_fn(rgb)
    if modality == 'pointmap':
        pm = pointmap(depth, K, R, t); return encode_pointmap(pm, depth > 0)
    fl = flows(rgb) if source == 'annotator' else None
    if modality == 'seg':
        inst = clip['inst'] if source == 'reference' else motion_segment(rgb, fl=fl)
        return encode_seg(np.clip(inst, 0, None) if source == 'reference' else inst)
    if modality == 'tracks':
        p0 = grid_points(H, W, max(1.0, np.sqrt(H * W / n_points)))
        tr, vis = track_points_lk(rgb, p0)
        return encode_tracks2d(tr, vis, H, W)
    # unified
    if source == 'reference':
        inst0 = np.where(clip['inst'][0] > 0, clip['inst'][0], 0)
        p0 = sample_in_masks(inst0, n_points, rng)
        # exact 3D tracks: object-rigid motion of the sampled surface points
        X0 = clip['xyz'][0][p0[:, 1].astype(int), p0[:, 0].astype(int)]
        ids = inst0[p0[:, 1].astype(int), p0[:, 0].astype(int)] - 1
        C = clip['centres']; sq = clip['squash']
        rel = X0 - C[0, ids]
        X = np.stack([C[i, ids] + rel * np.stack([np.ones(len(ids)), sq[i, ids] / sq[0, ids], np.ones(len(ids))], 1) for i in range(T)])
        vis = np.ones((T, len(p0)), bool)
        for i in range(T):        # self-occlusion visibility via z-buffer test against reference depth
            Xc = X[i] @ R[i].T + t[i]
            uv = Xc[:, :2] / Xc[:, 2:3] * np.array([K[0, 0], K[1, 1]]) + K[:2, 2]
            u = np.clip(uv[:, 0].astype(int), 0, W - 1); v = np.clip(uv[:, 1].astype(int), 0, H - 1)
            vis[i] = Xc[:, 2] <= clip['depth'][i][v, u] + 0.15
        return encode_unified(None or np.zeros((T, len(p0), 2)), vis, X.astype(np.float32), K, R, t, H, W)
    inst = motion_segment(rgb, fl=fl)
    p0 = sample_in_masks(inst[0], n_points, rng)
    if len(p0) == 0:
        return np.zeros_like(rgb)
    tr, vis = track_points_lk(rgb, p0)
    X = lift_tracks(tr, vis, depth, K, R, t)
    Rr = R if R is not None else np.repeat(np.eye(3)[None], T, 0); tt = t if t is not None else np.zeros((T, 3))
    return encode_unified(tr, vis, X, K, Rr, tt, H, W)
