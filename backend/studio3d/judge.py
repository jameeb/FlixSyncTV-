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


def holes_of(frames_dir):
    """Share of empty picture in every third kept frame (the clear background of world3d.py)."""
    import cv2; return [float((cv2.imread(p, -1)[..., 3] < 128).mean()) for p in sorted(glob.glob(os.path.join(frames_dir, '*.png')))[::3]]


def pack_people(actors_dir, frames):
    """The people's masks (240x135) and their marks for the judge, from actors3d's output: actor / shadow alpha, and for each figure its feet and middle in the picture
    (0..1; NaN where there is none). -> dict for np.savez_compressed."""
    import cv2
    A = [cv2.resize(cv2.imread(os.path.join(actors_dir, f'actor_{i:04d}.png'), -1)[..., 3], (240, 135), interpolation=cv2.INTER_AREA) for i in frames]
    S = [cv2.resize(cv2.imread(os.path.join(actors_dir, f'shadow_{i:04d}.png'), -1)[..., 3], (240, 135), interpolation=cv2.INTER_AREA) for i in frames]
    meta = {}
    for f in glob.glob(os.path.join(actors_dir, 'actors_*.json')):
        for m in json.load(open(f)): meta[m['frame']] = m.get('marks', [])
    nf = max([len(meta.get(i, [])) for i in frames] + [0]); M = np.full((len(frames), nf, 5, 2), np.nan, np.float32)
    for a, i in enumerate(frames):
        for b, mk in enumerate(meta.get(i, [])):
            for c, p in enumerate((mk.get('feet') or [])[:4]): M[a, b, c] = p
            if mk.get('root'): M[a, b, 4] = mk['root']
    return dict(actor=np.array(A, np.uint8), shadow=np.array(S, np.uint8), marks=M)


def world_film(path, frames_dir, world_npz, move, seg=None):
    """A film made inside a 3D world from one picture: one move, or several one after another (move = list, seg = frames in each), cut together. FILM measures, all read from the finished pictures:
    no_holes: share of frames where under 0.5 % of the picture is empty;  same_picture: the first frame of each piece against the picture it came from (structural similarity, the lowest counts);
    steady_light: no flicker;  moves_smoothly: no jerks in how the whole picture moves (cuts left out);  depth_shows: near things move more than far things (real 3D, not a flat photo slide; the lowest moving piece counts).
    frames_dir may instead be a .json list of hole shares measured where the frames were drawn."""
    import cv2; from skimage.metrics import structural_similarity as ssim
    import world as Wd
    o = film(path); w = Wd.load(world_npz); holes = json.load(open(frames_dir)) if str(frames_dir).endswith('.json') else holes_of(frames_dir)
    o['no_holes'] = float(np.mean(np.array(holes) < .005)); o['_worst_holes'] = round(max(holes), 4)
    c = cv2.VideoCapture(path); G = []
    while True:
        ok, im = c.read()
        if not ok: break
        G.append(cv2.cvtColor(cv2.resize(im, (480, 270), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY))
    moves = [move] if isinstance(move, str) else list(move); seg = seg or len(G); cuts = set(range(seg, len(G), seg))
    pp = os.environ.get('JUDGE_PEOPLE'); PA = PS = None                                  # people in the world: where they are in each frame (see-through masks at 240x135)
    MK = None
    if pp and os.path.exists(pp): z_ = np.load(pp); PA, PS = z_['actor'].astype(np.float32) / 255, z_['shadow'].astype(np.float32) / 255; MK = z_['marks'] if 'marks' in z_ and z_['marks'].size else None
    def apart(i):
        if PA is None or i >= len(PA): return np.ones((270, 480), bool)
        return cv2.resize(cv2.dilate((PA[i] > .05).astype(np.uint8), np.ones((5, 5), np.uint8)), (480, 270), interpolation=cv2.INTER_NEAREST) == 0
    pic = cv2.imdecode(np.frombuffer(w['picture'], np.uint8), cv2.IMREAD_GRAYSCALE); H, Wp = pic.shape; same, par = [], []
    for k, mv in enumerate(moves):
        g0, g1 = G[min(k * seg, len(G) - 1)], G[min((k + 1) * seg, len(G)) - 1]; z = Wd.path(w, mv, 0)[2]
        t = 1 / z * min(1, (16 / 9) / (Wp / H)); cw, ch = Wp * t, Wp * t * 9 / 16; x0, y0 = (Wp - cw) / 2, (H - ch) / 2
        _, smap = ssim(cv2.resize(pic[int(y0):int(y0 + ch), int(x0):int(x0 + cw)], (480, 270), interpolation=cv2.INTER_AREA), g0, data_range=255, full=True); keep0 = apart(min(k * seg, len(G) - 1))
        same.append(float(smap[keep0].mean()))                                          # the people are not in the picture, so they are left out of this comparison
        f0 = cv2.goodFeaturesToTrack(g0, 400, .01, 8, mask=(keep0 & apart(min((k + 1) * seg, len(G)) - 1)).astype(np.uint8)); f1, st, _ = cv2.calcOpticalFlowPyrLK(g0, g1, f0, None); m = st.ravel() == 1; d = np.linalg.norm((f1 - f0).reshape(-1, 2)[m], axis=1)
        r = float(np.percentile(d, 90) / max(np.percentile(d, 10), .3)) if m.sum() > 20 else None
        if mv != 'look': par.append(r)
        if k == 0: o['_parallax_ratio'] = round(r, 2) if r else None
    o['same_picture'] = min(same)
    keep = [i for i in range(1, len(G)) if i not in cuts]; lum = np.array([g.mean() for g in G]); o['steady_light'] = float(np.clip(1 - np.percentile(np.abs([lum[i] - lum[i - 1] for i in keep]), 95) / 25, 0, 1))
    sh = {i: np.array(cv2.phaseCorrelate(np.float32(G[i - 1]), np.float32(G[i]))[0]) for i in keep}; j = [np.linalg.norm(sh[i] - sh[i - 1]) for i in keep if i - 1 in sh]; o['moves_smoothly'] = float((np.array(j) < .5).mean())
    if par: o['depth_shows'] = min(float(np.clip((r - 1) / 1.0, 0, 1)) if r else 0. for r in par)
    if len(moves) > 1: o['_pieces'] = len(moves); o['_same_picture_each'] = [round(x, 3) for x in same]
    if PA is not None:                                                                  # BODY measures for the people, read from where they were drawn
        n_ = min(len(PA), len(G)); area = PA[:n_].reshape(n_, -1).mean(1); seen = (PA[:n_] > .5).reshape(n_, -1).sum(1) >= 4; o['people_seen'] = float(seen.mean())   # in view: at least a few solid pixels at 240x135 (a walker far off on a shore is still in the film)
        cen, ok_g = [], []
        for i in range(n_):
            m = PA[i] > .5
            if not m.any(): cen.append(None); continue
            ys, xs = np.nonzero(m); cen.append((xs.mean(), ys.mean()))
            nl, lb = cv2.connectedComponents(m.astype(np.uint8))
            for j in range(1, nl):                                                      # each one in view (a person, the tiger) on its own: a shadow must touch its feet, or it floats
                ys, xs = np.nonzero(lb == j); y1 = ys.max()
                if len(ys) < 6 or y1 >= m.shape[0] - 2: continue
                xs_f = xs[ys > y1 - 3]; box = PS[i][max(0, y1 - 3):y1 + 5, max(0, xs_f.min() - 6):xs_f.max() + 7]; ok_g.append(float(box.mean() > .04))
        if MK is not None:                                                              # with the figures' own marks: each foot that is in view (not behind a table or a rock) must touch a
            ok_g = []                                                                   # shadow, or the figure floats; a figure counts as grounded in a frame if one of its visible feet does
            for i in range(min(n_, len(MK))):
                for fig in MK[i]:
                    vis = []
                    for u, v in fig[:4]:
                        if not np.isfinite(u): continue
                        x, y = int(u * 240), int(v * 135)
                        if not (6 <= x < 234 and 3 <= y < 132) or PA[i][max(0, y - 2):y + 1, max(0, x - 1):x + 2].max() < .5: continue   # off the frame, or hidden
                        vis.append(float(PS[i][y - 1:y + 3, x - 3:x + 4].max() > .12))   # a shadow touches the foot: a far, small figure has a small shadow, so look right at the foot
                    if vis: ok_g.append(max(vis))
        o['people_grounded'] = float(np.mean(ok_g)) if ok_g else 0.
        c_ = [(i, c) for i, c in enumerate(cen) if c is not None]; jerk = [np.linalg.norm(np.array(c_[j + 1][1]) - 2 * np.array(c_[j][1]) + np.array(c_[j - 1][1])) for j in range(1, len(c_) - 1) if c_[j + 1][0] - c_[j - 1][0] == 2 and c_[j][0] not in cuts]
        if MK is not None:                                                              # the motion of each figure itself (its middle), not of the patch of it that is in view
            R = MK[:n_, :, 4] * np.array([240, 135]); jerk = []
            for b in range(R.shape[1]):
                for j in range(1, len(R) - 1):
                    if j in cuts or j + 1 in cuts: continue
                    q = R[j - 1:j + 2, b]
                    if np.isfinite(q).all() and ((q >= 0) & (q <= [240, 135])).all(): jerk.append(float(np.linalg.norm(q[2] - 2 * q[1] + q[0])))
        o['people_move_smoothly'] = float((np.array(jerk) < 1.5).mean()) if jerk else 0.; o['_people_area'] = round(float(area[seen].mean()) if seen.any() else 0., 4)
    kinds = [k for k in os.environ.get('JUDGE_LIVE', '').split(',') if k and k not in ('rain', 'snow')]
    if kinds:                                                                           # BODY: read from the living picture itself. Each kind asked for must be found in the picture and must move;
        import live                                                                     # everything else must stay still (no swimming walls)
        Lf, _ = live.for_world(w, kinds); T = np.linspace(0, len(G) / 24, 25); P = [Lf.frame(t).astype(np.float32) for t in T]; ch = np.mean([np.abs(a - P[0]).mean(2) for a in P[1:]], 0)
        found = {k: float((Lf.M.get(k, np.zeros(1)) > .3).mean()) for k in kinds}; moves_ = {k: float(ch[Lf.M[k] > .3].mean()) if found[k] > .0005 else 0. for k in kinds}
        must = [k for k in os.environ.get('JUDGE_MUST', '').split(',') if k in kinds] or kinds[:1]     # what the film is about must be found and move; a kind the picture simply hasn't got (no sky under a canopy) is listed, not counted
        judged = [k for k in kinds if k in must or found[k] > .002]; o['_not_in_picture'] = [k for k in kinds if k not in judged]
        o['alive'] = float(np.mean([min(1., moves_[k] / 2.) for k in judged])); o['_alive_each'] = {k: round(moves_[k], 2) for k in kinds}; o['_found_share'] = {k: round(v, 4) for k, v in found.items()}
        rest = np.ones(ch.shape, bool)
        for k in kinds: rest &= ~(cv2.dilate((Lf.M.get(k, np.zeros(ch.shape)) > .02).astype(np.uint8), np.ones((15, 15), np.uint8)) > 0)
        if 'fire' in kinds and getattr(Lf, 'fire_at', None): rest &= Lf.glow < 1e-3
        o['still_where_still'] = float(np.clip(1 - ch[rest].mean() / 2, 0, 1)) if rest.any() else 1.
    return o


def score(m):
    k = {a: b for a, b in m.items() if not a.startswith('_') and isinstance(b, (int, float))}; w = min(k, key=k.get); return round(100 * k[w]), w


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'world':                                                                  # judge.py world <film> <frames folder> <world.npz> <move>
        mv = a[4].split(',') if ',' in a[4] else a[4]; m = world_film(a[1], a[2], a[3], mv, int(a[5]) if len(a) > 5 else None); s, w = score(m); m = {k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}
        print(json.dumps(dict(score=s, weakest=w, passed=s >= 80 and m['_seconds'] >= float(os.environ.get('JUDGE_MIN_SECONDS', 30)) and m['_size'] == '1920x1080', measures=m), indent=1)); sys.exit()
    path, act, start = a[0], a[1], int(a[2]); fd = a[3] if len(a) > 3 else None
    m = film(path, fd, act, start); m.update(body(act, start, m['_frames'])); s, w = score(m)
    m = {k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}
    print(json.dumps(dict(score=s, weakest=w, passed=s >= 80 and m['_seconds'] >= 30, measures=m, marks={k: Cr.MARKS.get(k) for k in m if k in Cr.MARKS},
                          not_measured=dict(danger='no prey in this film', steps_heard='this film has no sound yet', same_animal="needs Jamee's own picture, which never goes in the public repository")), indent=1))
