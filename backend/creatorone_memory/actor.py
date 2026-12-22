"""A person in the start frame, given a skeleton so they can act.

The person is cut out onto their own layer, the picture behind them is rebuilt, and bones are fitted to the tracked joints.
Bones turn in 3D on the picture's real depth, so a head turn or a reaching hand has correct perspective. Eyelids and mouth are
edited in the face's own straight-on frame before the body is drawn. Every pixel of the person is still their own pixel.

joints: 133 x (x, y, confidence), COCO whole-body order: 0-16 body, 17-22 feet, 23-90 face, 91-111 left hand, 112-132 right."""
import cv2
import numpy as np

from .scene import SceneMemory

BONES = ('base', 'torso', 'head', 'l_upper', 'l_fore', 'l_hand', 'r_upper', 'r_fore', 'r_hand')
PARENT = {'base': None, 'torso': 'base', 'head': 'torso', 'l_upper': 'torso', 'l_fore': 'l_upper', 'l_hand': 'l_fore',
          'r_upper': 'torso', 'r_fore': 'r_upper', 'r_hand': 'r_fore'}


def rot(rx=0.0, ry=0.0, rz=0.0):
    """Degrees. rx: nod down, ry: turn to picture right, rz: tilt clockwise."""
    a, b, c = np.radians([rx, ry, rz])
    X = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    Y = np.array([[np.cos(b), 0, -np.sin(b)], [0, 1, 0], [np.sin(b), 0, np.cos(b)]])
    Z = np.array([[np.cos(c), -np.sin(c), 0], [np.sin(c), np.cos(c), 0], [0, 0, 1]])
    return Y @ X @ Z


def aim(a, b):
    """Smallest rotation that takes direction a to direction b."""
    a, b = a / np.linalg.norm(a), b / np.linalg.norm(b); v, c = np.cross(a, b), float(a @ b)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K / max(1 + c, 1e-6)


class Actor:
    def __init__(self, rgb, depth, focal, joints, box=None, mask=None, front=None):
        """mask: the person. front: a hand, with what it holds, that moves in front of them (its own layer)."""
        self.k = k = joints
        base = SceneMemory(rgb, depth, focal); self.h, self.w, self.f = base.h, base.w, base.f
        self.size = float(np.linalg.norm(k[5, :2] - k[6, :2]))                         # shoulder width in pixels: the ruler
        body = self._cut(rgb, base.d, k, box) if mask is None else np.ascontiguousarray(mask.astype(np.uint8))
        hand = np.zeros_like(body) if front is None else np.ascontiguousarray(front.astype(np.uint8))
        E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
        smooth = lambda m: (cv2.GaussianBlur(m.astype(np.float32), (0, 0), max(1.0, .008 * self.size)) > .5).astype(np.uint8)
        body = smooth(body); self.side, self.arm = None, False
        if front is not None:
            yy, xx = np.nonzero(hand); c = np.array([xx.mean(), yy.mean()])
            self.side = 'l' if np.linalg.norm(k[91:112, :2].mean(0) - c) < np.linalg.norm(k[112:133, :2].mean(0) - c) else 'r'
            e_, w_ = k[7 if self.side == 'l' else 8, :2], k[9 if self.side == 'l' else 10, :2]
            inner = w_ * .45 + e_ * .55
            if hand[int(np.clip(inner[1], 0, self.h - 1)), int(np.clip(inner[0], 0, self.w - 1))]:       # forearm is on this layer: so is a watch or cuff
                self.arm = True; a_, b_ = w_ * 1.12 - e_ * .12, w_ * .72 + e_ * .28
                cv2.line(hand, tuple(a_.astype(int).tolist()), tuple(b_.astype(int).tolist()), 1, int(.22 * self.size))
            hand = cv2.morphologyEx(hand, cv2.MORPH_CLOSE, E(max(3, int(.10 * self.size) | 1)))
        self.mask = body | hand
        hole = cv2.dilate(self.mask, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (19, 19)))
        plate_d = SceneMemory._fill(base.d[..., None].astype(np.float32), hole)[..., 0]
        back = SceneMemory._texture(rgb, hole); calm = cv2.medianBlur(cv2.medianBlur(back, 9), 9); far = np.abs(back.astype(int) - calm).max(-1) > 34
        back = np.where((far & (hole > 0))[..., None], calm, back)
        if front is not None:                                                          # what a hand rests on is mostly plain: page, desk, screen
            plain = SceneMemory._fill(rgb, hole).astype(np.float32); nr = cv2.dilate(hand, E(9)) & (1 - cv2.erode(body & (1 - hand), E(5)))
            a_ = cv2.GaussianBlur(nr.astype(np.float32), (0, 0), 3)[..., None]; back = np.where(hole[..., None] > 0, back * (1 - a_) + plain * a_, back).astype(np.uint8)
        self.plate = SceneMemory(np.ascontiguousarray(back), plate_d, focal)
        self.plate.unit = base.unit; self.unit = base.unit
        self.d = self._own_depth(base.d, self.mask)
        away = cv2.dilate(hand, E(9)); rest = body & (1 - away)
        n = max(3, int(.62 * self.size) | 1); pad = n
        big = cv2.copyMakeBorder(rest, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        under = rest | (cv2.morphologyEx(big, cv2.MORPH_CLOSE, E(n))[pad:-pad, pad:-pad] & away)       # the body carries on behind the hand
        self.layers = [self._layer(rgb, base.d, under, away & under if front is not None else None)]
        if front is not None:
            self.layers.append(self._layer(rgb, base.d, hand, None))
        self.rgb = self.layers[0]['rgb']; self.seen = rgb
        self._bones(); self._face()
        self.layers[0]['wt'] = self.wt
        if self.side:                                                                  # hand layer: only its own arm's bones, and stiff past the wrist
            q = self.side; e_, w_ = self.at[q + '_fore'], self.at[q + '_hand']; ax = (w_ - e_) / max(np.linalg.norm(w_ - e_), 1)
            yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32); u = (xx - w_[0]) * ax[0] + (yy - w_[1]) * ax[1]; b = .10 * self.size
            sm = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1))
            hnd = sm((u + b) / (2 * b)) if self.arm else np.ones_like(u); up_ = np.zeros_like(u) if not self.arm else sm((-(u + np.linalg.norm(w_ - e_)) + b) / (2 * b)); W = np.zeros_like(self.wt)
            W[..., BONES.index(q + '_hand')] = hnd; W[..., BONES.index(q + '_upper')] = up_; W[..., BONES.index(q + '_fore')] = np.clip(1 - hnd - up_, 0, 1)
            self.layers[1]['wt'] = W; H_ = self.layers[1]; on = (hnd > .5) & (H_['mask'] > 0)
            if on.any():                                                               # a pen is as near as the fingers holding it, not as far as the desk
                z0 = float(np.median(H_['d'][on])); deep = .10 * self.size * z0 / self.f
                H_['d'] = (H_['d'] * (1 - hnd) + (z0 + deep * np.tanh((H_['d'] - z0) / deep)) * hnd).astype(np.float32)
        # a head is about as deep as it is wide: depth that says otherwise at the outline is background leaking in
        hw = self.wt[..., BONES.index('head')]; L = self.layers[0]; on = (hw > .5) & (L['mask'] > 0)
        if on.any():
            z0 = float(np.percentile(L['d'][on], 4)); deep = .34 * self.size * z0 / self.f; dz = np.clip(L['d'] - z0, 0, None)
            soft = z0 + deep * np.tanh(dz / deep); L['d'] = (L['d'] * (1 - hw) + soft * hw).astype(np.float32)

    @staticmethod
    def _own_depth(d, mask):
        """The layer's own depth, kept clear of whatever is behind its outline."""
        core = cv2.erode(mask, np.ones((11, 11), np.uint8))
        z = SceneMemory._fill(cv2.medianBlur(d, 5)[..., None] * core[..., None], 1 - core)[..., 0].astype(np.float32)
        return cv2.GaussianBlur(z, (0, 0), 2)

    def _layer(self, rgb, d, mask, hidden):
        if hidden is not None and hidden.any():                                        # rebuild cloth behind the hand from this person only
            c = rgb.copy(); off = (1 - (mask & (1 - hidden))).astype(np.uint8); c = SceneMemory._texture(c, off); rgb = np.where(mask[..., None] > 0, c, rgb)
        inside = cv2.erode(mask, np.ones((5, 5), np.uint8)); edge = cv2.dilate(mask, np.ones((9, 9), np.uint8)) & (1 - inside)
        ext = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), edge, 4, cv2.INPAINT_TELEA)[:, :, ::-1]; m = mask[..., None]
        vis = mask if hidden is None else mask & (1 - hidden)
        return {'mask': mask, 'd': self._own_depth(d, vis), 'rgb': np.ascontiguousarray((rgb * m + ext * (1 - m)).astype(np.uint8)),
                'matte': cv2.GaussianBlur(cv2.erode(mask, np.ones((3, 3), np.uint8)).astype(np.float32), (0, 0), 0.9)}

    # ------------------------------------------------------------------ cut-out
    def _limbs(self):
        k, s = self.k, self.size
        P = lambda i: k[i, :2]; C = lambda i: k[i, 2] > 0.3
        L = [(5, 6, .20), (5, 7, .15), (7, 9, .11), (6, 8, .15), (8, 10, .11)]
        if C(11) and C(12):
            L += [(5, 11, .16), (6, 12, .16), (11, 12, .14)]
        for a, b, r in ((11, 13, .17), (13, 15, .12), (12, 14, .17), (14, 16, .12)):
            if C(a) and C(b): L.append((a, b, r))
        return [(P(a), P(b), max(3, int(r * s))) for a, b, r in L if C(a) and C(b)]

    def _cut(self, rgb, d, k, box):
        h, w = d.shape; s = self.size
        g = np.full((h, w), cv2.GC_BGD, np.uint8)
        x0, y0, x1, y1 = [int(v) for v in (box[0] * w, box[1] * h, box[2] * w, box[3] * h)]
        g[y0:y1, x0:x1] = cv2.GC_PR_BGD
        for a, b, r in self._limbs():
            cv2.line(g, tuple(a.astype(int).tolist()), tuple(b.astype(int).tolist()), cv2.GC_PR_FGD, 3 * r)
        sure = np.zeros_like(g)
        for a, b, r in self._limbs():
            cv2.line(sure, tuple(a.astype(int).tolist()), tuple(b.astype(int).tolist()), 1, max(2, int(r * 0.9)))
        if k[11, 2] > .3 and k[12, 2] > .3:
            cv2.fillConvexPoly(sure, k[[5, 6, 12, 11], :2].astype(np.int32), 1)
        face = k[23:91, :2]; c, top = face.mean(0), face[:, 1].min(); fh = np.ptp(face[:, 1])
        cv2.fillConvexPoly(sure, cv2.convexHull(face.astype(np.int32)), 1)
        e = (int(c[0]), int(c[1] - 0.30 * fh)); cv2.ellipse(g, e, (int(.80 * fh), int(1.10 * fh)), 0, 0, 360, cv2.GC_PR_FGD, -1)
        cv2.line(sure, tuple(c.astype(int).tolist()), tuple(((k[5, :2] + k[6, :2]) / 2).astype(int).tolist()), 1, int(.35 * fh))
        for a in (91, 112):
            q = k[a:a + 21]; q = q[q[:, 2] > .3, :2]
            if len(q) > 8:
                hull = cv2.convexHull(q.astype(np.int32)); t = np.zeros_like(g); cv2.fillConvexPoly(t, hull, 1); sure |= t
                g[(cv2.dilate(t, np.ones((int(.25 * s) | 1,) * 2, np.uint8)) > 0) & (g == cv2.GC_PR_BGD)] = cv2.GC_PR_FGD
        g[y0:y1, x0:x1][sure[y0:y1, x0:x1] > 0] = cv2.GC_FGD
        body = float(np.median(d[sure > 0])); far = d > 1.6 * body
        g[far & (g != cv2.GC_FGD)] = cv2.GC_BGD
        # colour alone confuses a dark jacket with a dark chair, so depth is given to the cutter as part of the picture
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32); z = np.clip(np.log(d / body) * 160 + 128, 0, 255)
        img = np.dstack([lab[..., 0], (lab[..., 1] + lab[..., 2]) - 128, z]).clip(0, 255).astype(np.uint8)
        cv2.grabCut(img, g, None, np.zeros((1, 65)), np.zeros((1, 65)), 6, cv2.GC_INIT_WITH_MASK)
        m = ((g == cv2.GC_FGD) | (g == cv2.GC_PR_FGD)).astype(np.uint8)
        m = cv2.morphologyEx(cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
        n, lab_, st, _ = cv2.connectedComponentsWithStats(m)
        keep = [i for i in range(1, n) if (sure[lab_ == i] > 0).any()]
        m = np.isin(lab_, keep).astype(np.uint8)
        inv = 1 - m; n, lab_, st, _ = cv2.connectedComponentsWithStats(inv)            # small pinholes inside the body
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] < (0.12 * s) ** 2: m[lab_ == i] = 1
        return m

    # ------------------------------------------------------------------ skeleton
    def p3(self, xy):
        x, y = float(np.clip(xy[0], 0, self.w - 1)), float(np.clip(xy[1], 0, self.h - 1)); z = float(self.d[int(y), int(x)])
        return np.array([(xy[0] - self.w / 2) * z / self.f, (xy[1] - self.h / 2) * z / self.f, z])

    def _bones(self):
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import dijkstra
        k, s = self.k, self.size; J = lambda i: k[i, :2]
        sh = (J(5) + J(6)) / 2; face = k[23:91, :2]; chin = J(23 + 8); fc = face.mean(0)
        neck = sh * .45 + chin * .55; hip = (J(11) + J(12)) / 2 if min(k[11, 2], k[12, 2]) > .3 else sh + [0, 1.3 * s]
        self.at = {'base': hip, 'torso': hip, 'head': neck, 'l_upper': J(5), 'l_fore': J(7), 'l_hand': J(9), 'r_upper': J(6), 'r_fore': J(8), 'r_hand': J(10)}
        fh = np.ptp(face[:, 1]); up = fc - neck; up = up / np.linalg.norm(up)
        lines = {'torso': [(sh, hip), (J(5), J(11)), (J(6), J(12)), (J(5), J(6))], 'head': [(chin, fc + up * fh), (J(3), J(4))]}
        for q, a in (('l', 5), ('r', 6)):
            lines[q + '_upper'] = [(J(a) * .75 + J(a + 2) * .25, J(a + 2))]; lines[q + '_fore'] = [(J(a + 2), J(a + 4))]
            hb = 91 if q == 'l' else 112
            lines[q + '_hand'] = [(J(a + 4) if i == 0 else k[hb + 4 * i - 3, :2], k[hb + 4 * i + 4 - (4 if i else 0), :2]) for i in range(1, 6)] if k[hb:hb + 21, 2].mean() > .3 else [(J(a + 4), J(a + 4))]
        # distance from every body pixel to each bone, measured along the body, with colour and depth edges costing extra
        q = 4; H, W = self.h // q, self.w // q
        m = cv2.resize(cv2.dilate(self.mask, np.ones((9, 9), np.uint8)), (W, H), interpolation=cv2.INTER_NEAREST) > 0
        im = cv2.resize(self.seen, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32); z = cv2.resize(self.d, (W, H))
        idx = -np.ones((H, W), int); idx[m] = np.arange(m.sum()); r, c, v = [], [], []
        for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
            A = (slice(0, H - dy), slice(max(0, -dx), W - max(0, dx))); B = (slice(dy, H), slice(max(0, dx), W + min(0, dx)))
            ok = m[A] & m[B]
            cost = np.hypot(dx, dy) * (1 + np.abs(im[A] - im[B]).sum(-1) / 60 + np.abs(z[A] - z[B]) / z[A] * 40)
            r.append(idx[A][ok]); c.append(idx[B][ok]); v.append(cost[ok])
        N = int(m.sum()); G = coo_matrix((np.concatenate(v), (np.concatenate(r), np.concatenate(c))), shape=(N, N)).tocsr()
        D = []
        for b in BONES[1:]:
            seed = np.zeros((H, W), np.uint8)
            for a, e in lines[b]:
                cv2.line(seed, tuple((a / q).astype(int).tolist()), tuple((e / q).astype(int).tolist()), 1, 1)
            src = idx[(seed > 0) & m]
            D.append(dijkstra(G, directed=False, indices=src, min_only=True) if len(src) else np.full(N, 1e6))
        D = np.stack(D, -1); D = np.minimum(D, 1e6); soft = 0.055 * s / q
        E = np.exp(-(D - D.min(-1, keepdims=True)) / soft); E /= E.sum(-1, keepdims=True)
        Wt = np.zeros((H, W, len(BONES)), np.float32); yx = np.argwhere(m) * q
        axis = (sh - hip) / np.linalg.norm(sh - hip); rise = np.clip(((yx[:, ::-1] - hip) @ axis) / (.8 * s), 0, 1); rise = rise * rise * (3 - 2 * rise)
        Wt[m] = np.c_[E[:, 0] * (1 - rise), E[:, 0] * rise, E[:, 1:]]                    # hips and legs stay planted
        filled = np.stack([SceneMemory._fill(Wt[..., i:i + 1], (~m).astype(np.uint8))[..., 0] for i in range(len(BONES))], -1)
        filled = cv2.GaussianBlur(filled, (0, 0), max(1.0, .02 * s / q))
        self.wt = cv2.resize(filled, (self.w, self.h), interpolation=cv2.INTER_LINEAR); self.wt /= np.maximum(self.wt.sum(-1, keepdims=True), 1e-6)

    # ------------------------------------------------------------------ face
    def _face(self):
        f = self.k[23:91, :2]; a, b = f[36:42].mean(0), f[42:48].mean(0); v = b - a
        self.fs = 160.0 / max(np.linalg.norm(f[27] - f[8]), 1)                         # brow bridge to chin = 160 units
        ang = np.degrees(np.arctan2(v[1], v[0])); c = f[27] * .5 + f[8] * .5
        self.fm = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), ang, self.fs); self.fm[:, 2] += 160 - c
        self.fl = np.c_[f, np.ones(68)] @ self.fm.T
        self.inv = cv2.invertAffineTransform(self.fm)

    def face(self, blink=0.0, open_=0.0, wide=0.0, brow=0.0, smile=0.0):
        """-> the person's picture with the eyelids, mouth and brows moved. Amounts 0..1 (wide, brow, smile -1..1)."""
        if max(abs(blink), abs(open_), abs(wide), abs(brow), abs(smile)) < 1e-3:
            return self.rgb
        L = self.fl; N = 320; src = cv2.warpAffine(self.rgb, self.fm, (N, N), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); mx, my = xx.copy(), yy.copy()
        bump = lambda cx, cy, rx, ry: np.exp(-((xx - cx) / rx) ** 2 - ((yy - cy) / ry) ** 2)
        for e in (slice(17, 22), slice(22, 27)):
            c = L[e].mean(0); my += bump(c[0], c[1] - 6, 34, 20) * brow * 7
        # mouth: the jaw side slides down from the lip line, fading out below the chin and towards the cheeks
        cx, cy = L[60:68].mean(0); hw = abs(L[54, 0] - L[48, 0]) / 2 + 2; chin = L[8, 1]; gap = 26.0 * open_
        for i, sg in ((48, -1), (54, 1)):
            b = bump(L[i, 0], L[i, 1], 22, 18); mx -= b * sg * (wide * 5 + smile * 5); my += b * smile * 6
        xs = np.arange(N, dtype=np.float32)
        order = np.argsort(L[[60, 61, 62, 63, 64], 0]); px = L[[60, 61, 62, 63, 64], 0][order]
        up_, lo_ = L[[60, 61, 62, 63, 64], 1][order], L[[60, 67, 66, 65, 64], 1][order]
        line = np.interp(xs, px, (up_ + lo_) / 2).astype(np.float32)
        arch = np.sqrt(np.clip(1 - ((xs - cx) / (hw * (0.92 + .12 * wide))) ** 2, 0, 1)); g = gap * arch
        side = np.exp(-(np.maximum(np.abs(xs - cx) - hw * .6, 0) / 30) ** 2)
        lip = line + g * .82; below = yy - line[None]                                   # upper lip lifts a little, jaw does the rest
        fade = np.clip(1 - np.clip((yy - (chin - 6)) / 46, 0, 1), 0, 1); fade = fade * fade * (3 - 2 * fade)
        drop = gap * .82 * side[None] * fade * np.clip(below / np.maximum(.82 * g[None], 3), 0, 1)
        my = np.where(below > 0, my - drop, my + g[None] * .18 * np.exp(-(below / 16) ** 2))
        out = cv2.remap(src, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        if gap > .8:
            top, bot = line - g * .18, lip
            t = (yy - top[None]) / np.maximum((bot - top)[None], 1e-3)
            a = np.clip((yy - top[None]) / 1.6, 0, 1) * np.clip((bot[None] - yy) / 1.6, 0, 1) * np.clip(arch[None] * 4, 0, 1)
            skin = src[int(cy) + 14:int(cy) + 30, int(cx) - 12:int(cx) + 12].reshape(-1, 3).mean(0); lum = skin.mean()
            dark = np.array([46, 18, 18]) * np.clip(lum / 120, .45, 1.25); tongue = np.array([120, 58, 56]) * np.clip(lum / 130, .4, 1.2)
            teeth = np.array([214, 206, 194]) * np.clip(lum / 135, .4, 1.0)
            col = dark + (tongue - dark) * (np.clip((t - .55) / .4, 0, 1) * .6 * np.exp(-((xx - cx) / (hw * .55)) ** 2))[..., None]
            tw = np.clip((g[None] * .34 + 1.5 - (yy - top[None] - 1.0)) / 1.5, 0, 1) * np.clip(1 - np.abs(xx - cx) / (hw * .72), 0, .25) * 4 * np.clip(gap / 9, 0, 1)
            col = col + (teeth * (1 - .35 * (np.abs(xx - cx) / hw) ** 2)[..., None] - col) * (tw * .85)[..., None]
            out = out * (1 - a[..., None]) + col * a[..., None]
        if blink > 1e-3:
            base = out.copy()
            for e in (36, 42):
                E = L[e:e + 6]; o = np.argsort(E[:4, 0]); U = np.interp(xs, E[:4, 0][o], E[:4, 1][o]); lowx = E[[0, 5, 4, 3]]
                o = np.argsort(lowx[:, 0]); Lw = np.interp(xs, lowx[o, 0], lowx[o, 1]); x0, x1 = E[:, 0].min() - 3, E[:, 0].max() + 3
                on = np.clip((xs - x0) / 5, 0, 1) * np.clip((x1 - xs) / 5, 0, 1); hh = max(float((Lw - U).max()), 4)
                Yt = U - 1.5 * hh - 5; Yc = U + (Lw + 1 - U) * blink * on
                sy = np.where(yy < Yc[None], Yt[None] + (yy - Yt[None]) * ((U - Yt) / np.maximum(Yc - Yt, 1e-3))[None], yy)
                sy = np.where((yy < Yt[None]) | (on[None] <= 0), yy, sy).astype(np.float32)
                c = cv2.remap(base.astype(np.float32), xx, sy, cv2.INTER_LINEAR)
                reg = ((yy >= Yt[None]) & (yy <= Yc[None] + 1)).astype(np.float32) * on[None]
                shade = 1 - .16 * blink * np.exp(-((yy - Yc[None]) / 3.0) ** 2)
                reg = cv2.GaussianBlur(reg, (0, 0), .8)[..., None]; out = out * (1 - reg) + c * shade[..., None] * reg
        back = cv2.warpAffine(np.clip(out, 0, 255).astype(np.uint8), self.inv, (self.w, self.h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        ed = np.zeros((N, N), np.float32); cv2.ellipse(ed, (160, 175), (128, 138), 0, 0, 360, 1, -1); ed = cv2.GaussianBlur(ed, (0, 0), 8)
        a = cv2.warpAffine(ed, self.inv, (self.w, self.h))[..., None]
        return np.clip(back * a + self.rgb * (1 - a), 0, 255).astype(np.uint8)

    # ------------------------------------------------------------------ pose and drawing
    def solve(self, turns=None, hands=None):
        """turns: {bone: 3x3 rotation about its joint, relative to its parent}. hands: {'l' or 'r': 3D offset the wrist must
        reach}; elbow and shoulder are solved for it (two-bone reach, arm lengths kept). -> {bone: 3x4 matrix}"""
        turns, M = dict(turns or {}), {}
        J = {b: self.p3(self.at[b]) for b in BONES}
        for b in BONES:
            up = M.get(PARENT[b], np.eye(3, 4)); q = b[0]
            if b.endswith('_upper') and hands and q in hands:
                S, El, Wr = [up[:, :3] @ J[x] + up[:, 3] for x in (b, q + '_fore', q + '_hand')]
                T = J[q + '_hand'] + np.asarray(hands[q], float); a, c = np.linalg.norm(El - S), np.linalg.norm(Wr - El)
                v = T - S; L = float(np.clip(np.linalg.norm(v), abs(a - c) * 1.02 + 1e-4, (a + c) * .999)); v = v / np.linalg.norm(v)
                side = (El - S) - ((El - S) @ v) * v; side = side / max(np.linalg.norm(side), 1e-6)       # elbow keeps pointing where it did
                ca = np.clip((a * a + L * L - c * c) / (2 * a * L), -1, 1); E2 = S + a * (ca * v + np.sqrt(1 - ca * ca) * side)
                R1 = aim(El - S, E2 - S); R2 = aim(R1 @ (Wr - El), S + v * L - E2)
                A = R1 @ up[:, :3]; M[b] = np.c_[A, S - A @ J[b]]
                B = R2 @ A; M[q + '_fore'] = np.c_[B, E2 - B @ J[q + '_fore']]
                continue
            if b in M:
                continue
            Rr = turns.get(b, np.eye(3))
            if b.endswith('_hand') and hands and q in hands:                              # the hand keeps its own angle, not the arm's
                pos = up[:, :3] @ J[b] + up[:, 3]; u_, _, vt = np.linalg.svd(np.eye(3) * .5 + up[:, :3] * .5); A = Rr @ (u_ @ vt); M[b] = np.c_[A, pos - A @ J[b]]
                continue
            A = up[:, :3] @ Rr; pos = up[:, :3] @ J[b] + up[:, 3]; M[b] = np.c_[A, pos - A @ J[b]]
        return M

    def draw(self, M, tex, R=np.eye(3), t=np.zeros(3), zoom=1.0, step=2):
        pl = self.plate; bg, info = pl.frame(R, t, zoom)
        out = bg.astype(np.float32); iy, ix = pl.grid(step); B = np.stack([M[b] for b in BONES]).astype(np.float32)
        for n, L in enumerate(self.layers):
            T = np.tensordot(L['wt'][iy, ix], B, 1)
            z = L['d'][iy, ix]; X = np.stack([(ix - self.w / 2) * z / self.f, (iy - self.h / 2) * z / self.f, z], -1)
            P = np.einsum('hwij,hwj->hwi', T[..., :3], X) + T[..., 3]
            use = cv2.dilate(L['mask'], np.ones((9, 9), np.uint8))[iy, ix].astype(np.uint8)
            mx, my, own = pl._draw(L['d'], None, R, t, zoom, 1e9, step, xyz=(P[..., 0], P[..., 1], P[..., 2]), use=use)
            a = cv2.remap(L['matte'], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * own
            c = cv2.remap(tex if n == 0 else L['rgb'], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            out = c * a[..., None] + out * (1 - a[..., None])
        return np.clip(out, 0, 255).astype(np.uint8), info
