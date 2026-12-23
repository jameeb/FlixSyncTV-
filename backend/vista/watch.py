"""VISTA watches its own film: what it meant to show against what is really on the screen.

intent   what the production planned, shot by shot, written down BEFORE looking (see Intent)
watch()  reads the finished film frame by frame with a tracker that knows nothing of the plan, and measures each skill on its own
findings where the two differ, with the likely cause marked as a guess. Only experience.Experience.learn() can turn a guess into a confirmed cause.

There is no overall score: a weak skill must not hide behind a strong one. What cannot be measured is listed, never counted as fine.
This is self-monitoring of footage. It is not consciousness and nothing here claims so.
"""
import subprocess
from dataclasses import dataclass, field

import cv2
import numpy as np

RIGID = [0, 1, 2, 14, 15, 16, 27, 28, 29, 30, 31, 33, 35, 36, 39, 42, 45]      # face points no expression moves much
AREAS = {'acting': ('lips', 'head_path', 'blinks', 'brows'), 'interaction': ('hand_path', 'hand_area', 'hands_planted', 'ink'), 'motion': ('no_jumps', 'not_frozen', 'face_steady', 'smooth_moves'), 'camera': ('cuts_as_planned', 'framing', 'sharp_faces', 'camera_path'),
         'consistency': ('identity', 'background_kept', 'clean_edges', 'light_same', 'wardrobe_same'), 'sound': ('words_heard', 'loudness_ok'), 'story': ('edit_holds',)}
MARK = dict(lips=.80, head_path=.80, hand_path=.60, blinks=.75, no_jumps=1., not_frozen=1., face_steady=.97, cuts_as_planned=1., framing=1., sharp_faces=.60, identity=.90, background_kept=.90, clean_edges=.95, brows=.50, hand_area=.75, hands_planted=.90, ink=.70, smooth_moves=.70, camera_path=.90, light_same=.85, wardrobe_same=.85, words_heard=.95, loudness_ok=1., edit_holds=1.)
BLIND = {'acting': ['emotional truth', 'whether a performance convinces'], 'interaction': ['picking up and putting down', 'whether a grip looks right'], 'motion': ['walking and moving through space'], 'camera': ['beauty of a composition', 'depth and focus', 'whether the lighting suits the mood'], 'consistency': ['props that change between scenes'], 'story': ['character development', 'whether the scene moves anyone']}
CAUSE = dict(lips=('rig', 'the mouth is drawn too small, or in the wrong place, to be read on this face'), head_path=('rig', 'the head does not follow the plan'), hand_path=('rig', 'the arm does not follow the plan, or something hides the hand'),
             blinks=('rig', 'the lids do not close far enough on this face'), no_jumps=('rendering', 'frames missing or a layer popping'), not_frozen=('scene plan', 'nothing was asked of anyone in this stretch'), face_steady=('rig', 'the face bends instead of turning'),
             cuts_as_planned=('assembly', 'shots joined in the wrong place'), framing=('scene plan', 'the shot is centred on the wrong spot'), sharp_faces=('reference picture', 'the shot goes further into the picture than its detail allows'),
             identity=('rig', 'the head is turned or stretched beyond what one picture can show'), background_kept=('rig', 'the wall behind the person is repainted wider than it needs to be'), clean_edges=('rig', 'scraps of the person are left on the rebuilt wall'), brows=('rig', 'the brow moves too little to be seen'), hand_area=('action instructions', 'the hand travels too far from where the picture shows it, so what was under it has to be invented'),
             hands_planted=('rig', 'a resting hand slides with the body'), ink=('rig', 'the line does not appear where the pen goes'), smooth_moves=('action instructions', 'a move starts or stops too suddenly'), camera_path=('rendering', 'the camera does not follow its plan'), light_same=('rendering', 'the light on the face changes'), wardrobe_same=('reference picture', 'the clothes change'), words_heard=('sound mix', 'a line is masked or cut'), loudness_ok=('sound mix', 'wrong level'), edit_holds=('scene plan', 'the edit breaks a rule'))


@dataclass
class Intent:
    """One shot as planned. Arrays have one row per film frame of the shot, in screen pixels."""
    who: str; start: int; end: int; size: str
    face: np.ndarray = None         # (n, 68, 2)
    hands: dict = field(default_factory=dict)      # {'l' or 'r': (n, 2)}
    mouth: np.ndarray = None        # how far open, or None while silent
    lid: np.ndarray = None          # 0 open .. 1 shut
    room: np.ndarray = None         # (n, 2, 3) start picture -> screen
    picture: np.ndarray = None      # start picture, RGB
    person: np.ndarray = None       # where the person is in it
    face0: np.ndarray = None        # (68, 2) the face in the start picture
    now: dict = field(default_factory=dict)        # {frame: 180 x 320 mask of where the person has moved to}
    cover: dict = field(default_factory=dict)      # {frame: mask of the working hands alone}: cloth painted in behind a hand is made up too
    hand0: np.ndarray = None        # where the working hands are in the start picture
    rests: list = field(default_factory=list)      # [(x, y)] in the start picture: hands that must stay put
    pen: np.ndarray = None          # (n, 2) the nib on screen, nan while it is off the paper
    brow: np.ndarray = None         # -1 .. 1
    moves: list = field(default_factory=list)      # [(part 'head' | 'l' | 'r', first frame, last frame)] single deliberate moves


def frames(path):
    c = cv2.VideoCapture(path)
    while True:
        ok, f = c.read()
        if not ok: return
        yield f[:, :, ::-1]


def _flecks(im, sh, j):
    """Share of the band just outside the person that is clearly darker than both the real room there and its surroundings: scraps left on the wall."""
    M = sh.room[j]; h, w = im.shape[:2]; g = lambda q: cv2.GaussianBlur(cv2.cvtColor(q, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), .8); want = g(cv2.warpAffine(sh.picture, M, (w, h))); m = cv2.warpAffine(sh.person.astype(np.uint8), M, (w, h), flags=cv2.INTER_NEAREST)
    z = float(np.sqrt(abs(np.linalg.det(M[:, :2])))); far = cv2.distanceTransform(1 - m, cv2.DIST_L2, 3); band = (far > 2.5 * z) & (far < 16 * z); band[int(sh.face[j][:, 1].max() + 70 * z):] = False
    a = g(im); want[cv2.dilate(m, np.ones((5, 5), np.uint8)) > 0] = 255; near = cv2.erode(want, np.ones((int(9 * z) | 1,) * 2, np.uint8)); 
    if j in sh.now: band &= cv2.dilate(cv2.resize(sh.now[j].astype(np.uint8), (w, h), interpolation=cv2.INTER_NEAREST), np.ones((9, 9), np.uint8)) == 0      # a head that moved is a head, not litter
    return float(((near - a) > 28)[band].mean()) if band.sum() > 400 else None


def _uncovered(sh, j):
    """Share of the working hand's own place that it has left, so that the picture there is made up."""
    at = sh.cover or sh.now
    if sh.hand0 is None or j not in at: return None
    h, w = 180, 320; M = sh.room[j] * .25; hand = cv2.warpAffine(sh.hand0.astype(np.uint8), M, (w, h), flags=cv2.INTER_NEAREST) > 0; return float((hand & ~at[j].astype(bool)).sum() / hand.sum()) if hand.sum() > 60 else None


def _tint(im, p):
    """Colour of cheeks and of the chest: (Lab, Lab). The chest is read a face height below the chin."""
    w = np.linalg.norm(p[0] - p[16]); up = p[27] - p[8]; out = []
    for c, r in (((p[31] + p[2]) / 2, .07), ((p[35] + p[14]) / 2, .07), (p[8] - up * 1.0 + (p[0] - p[16]) * .55, .16), (p[8] - up * 1.0 + (p[16] - p[0]) * .55, .16)):
        q = im[int(max(c[1] - r * w, 0)):int(max(c[1] + r * w, 0)), int(max(c[0] - r * w, 0)):int(max(c[0] + r * w, 0))]; out.append(cv2.cvtColor(q.reshape(-1, 1, 3), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32).mean(0) if q.size > 60 else np.full(3, np.nan))
    return np.array(out)


def _still(first, im, sh, j0, j, pts):
    """How far things that must stay put have slid against the room, in face widths. Read from the picture itself, not from a hand tracker, which mixes up two hands that touch."""
    f0 = sh.face0 if sh.face0 is not None else sh.face[j0]; wide = np.linalg.norm(f0[0] - f0[16]); v = []
    A = cv2.warpAffine(first, cv2.invertAffineTransform(sh.room[j0]), (im.shape[1], im.shape[0])); B = cv2.warpAffine(im, cv2.invertAffineTransform(sh.room[j]), (im.shape[1], im.shape[0]))
    for x, y in pts:
        r = int(.16 * wide); g = int(.14 * wide); x, y = int(x), int(y); a, b = A[y - r:y + r, x - r:x + r], B[y - r - g:y + r + g, x - r - g:x + r + g]
        if a.shape[:2] == (2 * r, 2 * r) and b.shape[:2] == (2 * (r + g), 2 * (r + g)) and a.std() > 6: q = cv2.matchTemplate(b, a, cv2.TM_CCOEFF_NORMED); _, m, _, at = cv2.minMaxLoc(q); v.append(np.hypot(at[0] - g, at[1] - g) / wide if m > .5 else .14)
    return max(v) if v else None


def _camera(prev, cur, sh, j0, j):
    """Where the camera went between two looks, from points on the room alone: the picture's corners, (seen, planned)."""
    h, w = prev.shape; off = cv2.warpAffine(sh.person.astype(np.uint8), sh.room[j0], (w, h), flags=cv2.INTER_NEAREST); off = (cv2.dilate(off, np.ones((41, 41), np.uint8)) == 0).astype(np.uint8); p = cv2.goodFeaturesToTrack(prev, 300, .01, 9, mask=off)
    if p is None or len(p) < 20: return None
    q, ok, _ = cv2.calcOpticalFlowPyrLK(prev, cur, p, None, winSize=(21, 21), maxLevel=3); ok = ok[:, 0] > 0; M, _ = cv2.estimateAffinePartial2D(p[ok], q[ok], ransacReprojThreshold=1.0) if ok.sum() > 15 else (None, None)
    if M is None: return None
    c = np.float32([[0, 0], [w, 0], [w, h], [0, h]]); inv = cv2.invertAffineTransform(sh.room[j0]); return cv2.transform(c[None], M)[0] - c, cv2.transform(cv2.transform(c[None], inv), sh.room[j])[0] - c


def _ease(path, fps):
    """How a single move is shaped: top speed / mean speed. A machine sliding at one speed gives 1; people speed up and slow down, about 1.9 for a free reach; a snap gives far more."""
    p = np.array(path, float); k = np.array([1, 2, 3, 2, 1.]) / 9; p = np.stack([np.convolve(np.pad(p[:, i], 2, mode='edge'), k, 'valid') for i in range(2)], 1); v = np.linalg.norm(np.diff(p, axis=0), axis=1)
    if len(v) < 5 or np.linalg.norm(p - p[0], axis=1).max() < 5: return None
    on = np.nonzero(v > .12 * v.max())[0]; v = v[on[0]:on[-1] + 1]; return float(v.max() / v.mean()) if len(v) >= 4 else None


def _path(want, got, least=1.5):
    """How well a seen path follows a planned one: (agreement -1..1, size of the movement seen / planned). None when hardly anything was planned."""
    a, b = want - want.mean(0), got - got.mean(0); s = float((a ** 2).sum())
    if np.sqrt(s / len(a)) < least: return None
    return float((a * b).sum() / np.sqrt(max(s * (b ** 2).sum(), 1e-9))), float((a * b).sum() / s)


def _fit(a, b):
    """Similarity transform a -> b, least squares."""
    x, y = a - a.mean(0), b - b.mean(0); u, s, vt = np.linalg.svd(x.T @ y); d = np.sign(np.linalg.det(u @ vt)); R = (u * [1, d]) @ vt; k = (s * [1, d]).sum() / (x ** 2).sum(); return k * R, b.mean(0) - k * a.mean(0) @ R


def _aligned(im, pts, n=96):
    c = np.float32([[.30, .34], [.70, .34], [.5, .66]]) * n; q = np.float32([pts[36:42].mean(0), pts[42:48].mean(0), pts[30:36].mean(0)]); g = cv2.warpAffine(im, cv2.getAffineTransform(q, c), (n, n), flags=cv2.INTER_AREA); return cv2.cvtColor(g, cv2.COLOR_RGB2GRAY).astype(np.float32)[int(.12 * n):int(.70 * n)]


def _same(a, b, slack=6):
    """Likeness of two aligned faces; a tracker lands a few pixels off, so the better of small shifts counts."""
    return float(cv2.matchTemplate(a, b[slack:-slack, slack:-slack], cv2.TM_CCOEFF_NORMED).max())


def _ncc(a, b): a, b = a - a.mean(), b - b.mean(); return float((a * b).sum() / np.sqrt(max((a * a).sum() * (b * b).sum(), 1e-9)))


def _eye(im, p):
    """How dark the darkest part of the eyes is against the cheek. A lid is skin, so this jumps when the eyes shut, also on a lowered face where points on the lids say nothing."""
    g = cv2.cvtColor(im, cv2.COLOR_RGB2GRAY).astype(np.float32); w = np.linalg.norm(p[36] - p[45]); v = []
    for a, b in ((36, 39), (42, 45)):
        c = (p[a] + p[b]) / 2; q = g[int(max(c[1] - .09 * w, 0)):int(c[1] + .11 * w), int(max(c[0] - .15 * w, 0)):int(c[0] + .15 * w)]
        if q.size > 30: q = np.sort(q.ravel()); v.append(q[:max(len(q) // 8, 4)].mean())
    c = (p[31] + p[36]) / 2; r = max(int(.05 * w), 2); k = g[int(max(c[1] - r, 0)):int(c[1] + r), int(max(c[0] - r, 0)):int(c[0] + r)]
    return float(np.mean(v) / max(k.mean(), 1)) if v and k.size else np.nan


def _room(im, sh, j):
    """Share of the real room just outside the person that is still the real room."""
    M = sh.room[j]; h, w = im.shape[:2]; want = cv2.warpAffine(sh.picture, M, (w, h), flags=cv2.INTER_LINEAR); m = cv2.warpAffine(sh.person.astype(np.uint8), M, (w, h), flags=cv2.INTER_NEAREST)
    z = float(np.sqrt(abs(np.linalg.det(M[:, :2])))); far = cv2.distanceTransform(1 - m, cv2.DIST_L2, 3); ring = (far > 9 * z) & (far < 34 * z); ring[int(sh.face[j][:, 1].max() + 40 * z):] = False; ring[:4] = False
    g = lambda q: cv2.GaussianBlur(cv2.cvtColor(q, cv2.COLOR_RGB2GRAY).astype(np.float32), (0, 0), 2.0); a, b = g(want), g(im); hi = lambda q: q - cv2.GaussianBlur(q, (0, 0), 9); a, b = hi(a)[ring], hi(b)[ring]
    return None if len(a) < 400 or a.std() < 2 else max(0., _ncc(a, b) * min(1., float(b.std() / a.std())))


def _ink(sh, first, last):
    """Is there a line now where the pen went, and was it not there before? Only points no longer under the hand count."""
    if sh.pen is None or not first or not last: return None
    j0, a = first; j1, b = last; g = lambda im, j: cv2.warpAffine(cv2.cvtColor(im, cv2.COLOR_RGB2GRAY), cv2.invertAffineTransform(sh.room[j]), (im.shape[1], im.shape[0])).astype(np.float32); A, B = g(a, j0), g(b, j1); now = cv2.warpAffine(cv2.resize(sh.now[max(sh.now)].astype(np.uint8), (1280, 720), interpolation=cv2.INTER_NEAREST), cv2.invertAffineTransform(sh.room[max(sh.now)]), (1280, 720)) if sh.now else np.zeros(A.shape, np.uint8)
    now = cv2.dilate(now, np.ones((9, 9), np.uint8)); hit = []
    for j in range(j0 + 1, j1):
        if np.isnan(sh.pen[j, 0]): continue
        x, y = (int(round(v)) for v in cv2.transform(sh.pen[j][None, None].astype(np.float64), cv2.invertAffineTransform(sh.room[j]))[0, 0])
        if 6 < x < 1273 and 6 < y < 713 and not now[y, x]: hit.append(B[y - 2:y + 3, x - 2:x + 3].min() < np.median(B[y - 6:y + 7, x - 6:x + 7]) - 10)
    return float(np.mean(hit)) if len(hit) > 8 else None


def watch(film, plan, track, script='', hear=None, fps=24, step=2, edit_problems=()):
    """track(rgb, box or None) -> 133 x (x, y, confidence). hear(film) -> the words an independent listener makes out.
    -> dict(measures={name: value 0..1}, by_shot=[...], findings=[...], not_measured=[...])"""
    seen, diff, last, sharp = {}, [], None, {}; keep, eyes, fl = {}, {}, {}
    want = {}
    for s, sh in enumerate(plan):
        for i in range(sh.start, sh.end, step): want[i] = s
    N = 0; ident, room, un, tint, ref0, gray0, slide, cam, end_ = ({} for _ in range(9)); want_last = {s: i for i, s in want.items()}
    for i, f in enumerate(frames(film)):
        N += 1; g = cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (320, 180), interpolation=cv2.INTER_AREA).astype(np.float32); diff.append(0. if last is None else float(np.abs(g - last).mean())); last = g
        if i not in want: continue
        s = want[i]; sh = plan[s]; j = i - sh.start; q = sh.face[j]; x0, y0 = q.min(0); x1, y1 = q.max(0); m = .55 * (y1 - y0)
        k = np.array(track(f, None)) if sh.hands else np.zeros((133, 3)); k[23:91] = track(f, (x0 - m, y0 - m, x1 + m, y1 + m))[23:91]; seen.setdefault(s, []).append((j, k)); eyes.setdefault(s, []).append(_eye(f, k[23:91, :2]))
        if sh.pen is not None and i == want_last[s]: end_[s] = (j, f.copy())
        if (j // step) % 4 == 0:
            a = _aligned(f, k[23:91, :2]); r = _aligned(sh.picture, sh.face0 if sh.face0 is not None else cv2.transform(q[None], cv2.invertAffineTransform(sh.room[j]))[0]) if s not in keep else keep[s]; keep[s] = r; ident.setdefault(s, []).append(_same(a, r)); v = _room(f, sh, j)
            if v is not None: room.setdefault(s, []).append(v)
            v = _uncovered(sh, j)
            if v is not None: un.setdefault(s, []).append(v)
            tint.setdefault(s, []).append(_tint(f, k[23:91, :2]))
            if s not in ref0: ref0[s] = (j, f.copy()); gray0[s] = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
            elif j != ref0[s][0]:
                v = _still(ref0[s][1], f, sh, ref0[s][0], j, sh.rests)
                if v is not None: slide.setdefault(s, []).append(v)
                v = _camera(gray0[s], cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), sh, ref0[s][0], j)
                if v: cam.setdefault(s, []).append(v)
            v = _flecks(f, sh, j)
            if v is not None: fl.setdefault(s, []).append(v)
            d = lambda p: cv2.Laplacian(cv2.GaussianBlur(p, (0, 0), .8), cv2.CV_32F).std(); sharp.setdefault(s, []).append(float(d(a) / max(d(r), 1e-6)))
    by, lips, pic0 = [], {}, {}
    for sh in plan:                                                                  # the start picture is read by the same tracker as the film, or its small habits look like a change of light
        if sh.face0 is not None and sh.who not in pic0:
            x0, y0 = sh.face0.min(0); x1, y1 = sh.face0.max(0); q = .55 * (y1 - y0); pic0[sh.who] = _tint(sh.picture, np.array(track(sh.picture, (x0 - q, y0 - q, x1 + q, y1 + q)))[23:91, :2])
    for s, sh in enumerate(plan):
        J = np.array([j for j, _ in seen[s]]); K = np.array([k for _, k in seen[s]]); F = K[:, 23:91, :2]; W = sh.face[J]; wide = float(np.linalg.norm(W[:, 0] - W[:, 16], axis=1).mean()); r = dict(shot=s, who=sh.who, size=sh.size, start=sh.start / fps, end=sh.end / fps)
        p = _path(W[:, RIGID].mean(1), F[:, RIGID].mean(1)); r['head_path'], r['head_size'] = p or (None, None); hp = []
        for h, H in sh.hands.items():
            c = K[:, 91:112] if h == 'l' else K[:, 112:133]; ok = (c[..., 2].mean(1) > .3) & (H[J] > 8).all(1) & (H[J] < [1272, 712]).all(1)
            if ok.mean() > .7: hp.append(_path(H[J][ok], c[ok][..., :2].mean(1), 4.))      # a hand is read to about 1 px; less than 4 px of planned movement proves nothing
        hp = [q for q in hp if q]; r['hands_each'] = [round(q[0], 2) for q in hp]; r['hand_path'] = min(q[0] for q in hp) if hp else None; r['hand_size'] = hp[0][1] if hp else None
        base = np.median(F[:, RIGID], 0); e = []
        for x in F[:, RIGID]: A, b = _fit(x, base); e.append(np.sqrt((((x @ A + b) - base) ** 2).sum(1).mean()) / wide)
        r['face_steady'] = 1 - float(np.percentile(e, 90)); ev = np.array(eyes[s]); open_ = ev[sh.lid[J] < .3]; shut = [t for t in range(1, len(J)) if sh.lid[J[t]] > .7 and sh.lid[J[t - 1]] <= .7]
        o_, sp = (float(np.median(open_)), float(np.percentile(open_, 90) - np.percentile(open_, 10))) if len(open_) > 4 else (1., 1.)
        r['blinks_planned'], r['blinks_seen'] = len(shut), sum(bool(ev[t:t + 4].max() > o_ + max(.6 * sp, .10 * o_)) for t in shut); wide_ = [t for t in range(len(J)) if (sh.lid[J[max(t - 1, 0):t + 5]] < .3).all()]; r['blinks_false'] = float(np.mean([ev[t:t + 4].max() > o_ + max(.6 * sp, .10 * o_) for t in wide_])) if wide_ else 0.
        on = ~np.isnan(sh.mouth[J]) if sh.mouth is not None else np.zeros(len(J), bool)
        if on.sum() > 6:
            o = (np.linalg.norm(F[on, 62] - F[on, 66], axis=1)) / np.linalg.norm(F[on, 36] - F[on, 45], axis=1); w = sh.mouth[J][on]; lips.setdefault(sh.who, []).append((o - o.mean(), w - w.mean())); r['lips'] = float(np.corrcoef(o, w)[0, 1])
        hd = F.min(1)[:, 1] - .45 * np.ptp(F[..., 1], 1); r['framing'] = bool((F.min(1)[:, 0] > 20).all() and (F.max(1)[:, 0] < 1260).all() and (hd > -12).all() and (F.max(1)[:, 1] < 700).all())
        if sh.brow is not None and np.ptp(sh.brow[J]) > .5:                 # less than that is under a third of a pixel: nobody can see it, so nothing is claimed
            b = np.mean([np.linalg.norm(F[:, 17:22].mean(1) - F[:, 36:42].mean(1), axis=1), np.linalg.norm(F[:, 22:27].mean(1) - F[:, 42:48].mean(1), axis=1)], 0) / wide; still_ = sh.lid[J] < .4; r['brows'] = float(np.corrcoef(b[still_], sh.brow[J][still_])[0, 1])
        z = [_ease((F[:, RIGID].mean(1) if part == 'head' else K[:, 91:112, :2].mean(1) if part == 'l' else K[:, 112:133, :2].mean(1))[(J >= a) & (J <= b)], fps) for part, a, b in sh.moves if part == 'head' or part in sh.hands]; z = [q for q in z if q]; r['moves_shape'] = [round(q, 2) for q in z]
        r['smooth_moves'] = float(np.mean([1.25 <= q <= 3.6 for q in z])) if z else None; r['hand_area'] = 1 - float(max(un[s])) if s in un else None; r['hands_planted'] = 1 - float(max(slide[s])) if s in slide else None
        if s in cam: q = _path(np.concatenate([c[1] for c in cam[s]]) + 0., np.concatenate([c[0] for c in cam[s]]) + 0., .8); r['camera_path'] = q[0] if q else None
        r['ink'] = _ink(sh, ref0.get(s), end_.get(s)); t0 = pic0.get(sh.who)
        if t0 is not None: q = np.nanmean(np.array(tint[s]), 0) - t0; r['light_same'] = 1 - float(np.linalg.norm(np.nanmean(q[:2], 0))) / 40; v = q[2:][~np.isnan(q[2:, 0])]; r['wardrobe_same'] = 1 - float(np.linalg.norm(v, axis=1).min()) / 40 if len(v) else None
        r['identity'] = float(np.mean(ident[s])); r['background_kept'] = float(np.mean(room[s])) if s in room else None; r['clean_edges'] = 1 - 10 * float(np.mean(fl[s])) if s in fl else None; r['sharp_faces'] = float(np.mean(sharp[s])); D = np.array(diff[sh.start + 1:sh.end]); r['jump'] = float(D.max() / max(np.median(D), .4)); r['frozen'] = bool(D.max() < .12); by.append(r)
    m = {}; low = lambda k: [r[k] for r in by if r.get(k) is not None]
    for who, v in lips.items(): a, b = (np.concatenate(q) for q in zip(*v)); m[f'lips:{who}'] = float(np.corrcoef(a, b)[0, 1])
    for k in ('head_path', 'hand_path', 'face_steady', 'identity', 'sharp_faces', 'clean_edges', 'brows', 'hand_area', 'hands_planted', 'ink', 'camera_path', 'light_same', 'wardrobe_same'):
        if low(k): m[k] = float(min(low(k)))                                         # the weakest shot is the film's result
    if low('smooth_moves'): m['smooth_moves'] = float(np.mean(low('smooth_moves')))
    for who in dict.fromkeys(r['who'] for r in by):
        v = [r['background_kept'] for r in by if r['who'] == who and r['background_kept'] is not None]
        if v: m[f'background_kept:{who}'] = float(np.mean(v))
    n = sum(r['blinks_planned'] for r in by)
    if n: m['blinks'] = sum(r['blinks_seen'] for r in by) / n * (1 - float(np.mean([r['blinks_false'] for r in by])))      # a meter that sees blinks everywhere proves nothing
    m['framing'] = float(np.mean([r['framing'] for r in by])); m['no_jumps'] = float(np.mean([r['jump'] < 9 for r in by])); m['not_frozen'] = float(np.mean([not r['frozen'] for r in by])); D = np.array(diff); at = {sh.start for sh in plan[1:]}
    m['cuts_as_planned'] = float(np.mean([D[i] > 8 for i in at])) * float(not [i for i in range(1, N) if D[i] > 12 and i not in at]) if at else 1.; m['edit_holds'] = float(not edit_problems)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', film, '-af', 'ebur128=peak=true', '-f', 'null', '-'], capture_output=True, text=True).stderr; pick = lambda key: float(r.rsplit(key, 1)[1].split()[0]) if key in r else None
    I, P = pick('I:'), pick('Peak:'); m['loudness_ok'] = float(I is not None and -19 <= I <= -13 and P <= -.5)
    if hear and script:
        import difflib, re
        t = lambda s_: re.findall(r"[a-z0-9]+", s_.lower().replace("'", '')); a, b = t(script), t(hear(film)); m['words_heard'] = sum(q.size for q in difflib.SequenceMatcher(None, a, b, False).get_matching_blocks()) / max(len(a), 1)
    return dict(measures={k: round(v, 3) for k, v in m.items()}, by_shot=by, findings=findings(m, by), not_measured=[f'{a}: {x}' for a, q in BLIND.items() for x in q] + [k for q in AREAS.values() for k in q if k not in {x.split(':')[0] for x in m}])


def area(measure): return next((a for a, q in AREAS.items() if measure.split(':')[0] in q), 'other')


def findings(m, by=()):
    """Everything under its mark. The cause is a guess until a test changes only that and the measurement moves."""
    out = []
    for k, v in m.items():
        b, _, who = k.partition(':')
        if v < MARK[b]:
            shots = [r['shot'] for r in by if (not who or r['who'] == who) and r.get(b) is not None and not isinstance(r[b], bool) and r[b] < MARK[b]]
            out.append(dict(measure=k, area=area(k), value=round(float(v), 3), mark=MARK[b], shots=shots, where=CAUSE[b][0], cause=CAUSE[b][1], status='hypothesis'))
    return sorted(out, key=lambda f: f['value'] / f['mark'])
