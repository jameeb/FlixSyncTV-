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
    def __init__(self, rgb, depth, focal, joints, box=None, mask=None, front=None, behind='soft', close=.10, melt=.115, side_view=False):
        """mask: the person. front: a hand, with what it holds, that moves in front of them (its own layer).
        behind: what a moving head uncovers: 'soft' (a busy or plain wall) or 'level' (shelves, window bars: lines that run straight on).
        close: gaps in a hand's cut-out up to this many shoulder widths are filled; use little when another hand shows through the gap.
        melt: how much real background around the head may be repainted, in shoulder widths. Light or loose hair needs a wide band to hide its rim; a clean outline keeps more of the real room with a narrow one.
        side_view: shape the head for how far the picture shows it turned. A face seen side-on has its nose on the outline, pointing across the
        picture at the depth of the middle of the head, not out toward the lens as on a face seen from the front; off keeps the front-on head.
        side_view='far' also builds the far half of a side-on face (see _far_face); a number 0..1 shapes the head part way between front-on and side-on."""
        self.k = k = joints; self.side_view = side_view; self.far = None
        base = SceneMemory(rgb, depth, focal); self.h, self.w, self.f = base.h, base.w, base.f
        self.size = float(np.linalg.norm(k[5, :2] - k[6, :2]))                         # shoulder width in pixels: the ruler
        body = self._cut(rgb, base.d, k, box) if mask is None else np.ascontiguousarray(mask.astype(np.uint8))
        E = lambda n: cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (n, n))
        smooth = lambda m: (cv2.GaussianBlur(m.astype(np.float32), (0, 0), max(1.0, .008 * self.size)) > .5).astype(np.uint8)
        body = smooth(body); fronts = []
        for fr in ([] if front is None else front if isinstance(front, (list, tuple)) else [front]):
            m_ = np.ascontiguousarray(fr.astype(np.uint8)); has = lambda i: sum(bool(m_[int(np.clip(y, 0, self.h - 1)), int(np.clip(x, 0, self.w - 1))]) for x, y in k[i:i + 21, :2])
            q = 'l' if has(91) > has(112) else 'r'                                      # by whose fingers are in it; two hands can be side by side
            e_, w_ = k[7 if q == 'l' else 8, :2], k[9 if q == 'l' else 10, :2]; inner = w_ * .45 + e_ * .55
            arm = bool(m_[int(np.clip(inner[1], 0, self.h - 1)), int(np.clip(inner[0], 0, self.w - 1))])
            if arm:                                                                     # forearm is on this layer: so is a watch or cuff
                a_, b_ = w_ * 1.12 - e_ * .12, w_ * .72 + e_ * .28; cv2.line(m_, tuple(a_.astype(int).tolist()), tuple(b_.astype(int).tolist()), 1, int(.22 * self.size))
            fronts.append({'mask': cv2.morphologyEx(m_, cv2.MORPH_CLOSE, E(max(3, int(close * self.size) | 1))), 'side': q, 'arm': arm})
        for i, F in enumerate(fronts):                                                  # later layers lie on top
            for G in fronts[i + 1:]:
                F['over'] = F.get('over', np.zeros_like(body)) | cv2.dilate(G['mask'], E(7))
        hand = np.zeros_like(body)
        for F in fronts: hand |= F['mask']
        self.mask = body | hand
        safe = cv2.dilate(self.mask, E(max(5, int(.035 * self.size) | 1))); tight = cv2.dilate(self.mask, E(max(5, int(min(.035, .6 * melt) * self.size) | 1)))
        f_ = k[23:91, :2]; c_ = f_.mean(0); r_ = 1.5 * np.ptp(f_[:, 1]); yy, xx = np.mgrid[0:self.h, 0:self.w]; by_head = np.clip((1.45 - np.hypot(xx - c_[0], yy - c_[1] + .25 * r_) / r_) / .3, 0, 1)
        hole = np.where(by_head > .5, tight, safe).astype(np.uint8)                      # a coat's edge is easily missed by the cut-out: only around the head, where the wall shows most, does the repair stay narrow
        plate_d = SceneMemory._fill(base.d[..., None].astype(np.float32), hole)[..., 0]
        back = np.where((hole > 0)[..., None], SceneMemory._texture(rgb, safe), rgb)      # copied from clear of the person, so no scrap of coat ends up on the wall
        calm = cv2.medianBlur(cv2.medianBlur(back, 9), 9); far = np.abs(back.astype(int) - calm).max(-1) > 34
        back = np.where((far & (hole > 0))[..., None], calm, back)
        g_ = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32); out_ = (hole == 0).astype(np.float32); bl = lambda v: cv2.GaussianBlur(v, (0, 0), .12 * self.size)
        busy = bl(np.abs(g_ - cv2.GaussianBlur(g_, (0, 0), 2)) * out_) / np.maximum(bl(out_), 1e-3); near = np.clip(bl(out_) * 6, 0, 1)
        flat = (np.clip((2.6 - busy) / 1.2, 0, 1) * near * (hole > 0))[..., None]                         # beside a plain wall the hidden part is plain wall too
        wide = cv2.dilate(self.mask, E(int(.09 * self.size) | 1)); wall = self._near(rgb, wide)          # colours from clear of the hair
        back = (back * (1 - flat) + wall * flat).astype(np.float32)
        # Around a head the join has to be invisible, because the head keeps uncovering it: colours come from level with it (a shelf stays a shelf, a wall a wall),
        # and the fill melts into the real picture over a wide band instead of stopping at the outline, where light hair always leaves a rim.
        far_ = cv2.distanceTransform((1 - self.mask).astype(np.uint8), cv2.DIST_L2, 5) / self.size; rim_ = .478 * melt; melt = np.clip((melt - far_) / (.522 * melt), 0, 1); melt = melt * melt * (3 - 2 * melt)
        side_ = self._near(rgb, (far_ < rim_).astype(np.uint8), level=True).astype(np.float32); deep_ = np.clip((rim_ - far_) / .09, 0, 1); inside = cv2.distanceTransform(self.mask.astype(np.uint8), cv2.DIST_L2, 5) / self.size; deep_ = np.clip(deep_ * .5 + inside / .10, 0, 1)[..., None]
        # sideways colour is only believable near the edge; further in it turns to streaks, so it goes soft like the rest of the room
        if behind == 'level': g3 = cv2.GaussianBlur(side_, (0, 0), 1.2)
        else:
            level_ok = np.clip((3.2 - busy) / 1.2, .25, 1)[..., None]; g3 = cv2.GaussianBlur(side_, (0, 0), 1.2) * level_ok + cv2.GaussianBlur(side_ * .35 + wall * .65, (0, 0), .035 * self.size) * (1 - level_ok); g3 = g3 * (1 - deep_) + cv2.GaussianBlur(side_ * .5 + wall * .5, (0, 0), .05 * self.size) * deep_
        a_ = (by_head * melt)[..., None]; back = np.clip(back * (1 - a_) + g3 * a_, 0, 255).astype(np.uint8)
        if front is not None:                                                          # what a hand rests on is mostly plain: page, desk, screen
            plain = self._near(rgb, hole, level=True); nr = cv2.dilate(fronts[-1]['mask'], E(9)) & (1 - cv2.erode(body & (1 - hand), E(5)))
            hy = np.nonzero(fronts[-1]['mask'])[0]; nr[:int(np.percentile(hy, 45))] = 0           # only where it rests, not what stands behind it
            a_ = cv2.GaussianBlur(nr.astype(np.float32), (0, 0), 3)[..., None]; back = np.where(hole[..., None] > 0, back * (1 - a_) + plain * a_, back).astype(np.uint8)
        for F in fronts: self._flat_page(plate_d, base.d, F['mask'], hole)
        self.plate = SceneMemory(np.ascontiguousarray(back), plate_d, focal)
        self.plate.unit = base.unit; self.unit = base.unit
        self.d = self._own_depth(base.d, self.mask)
        away = cv2.dilate(hand, E(max(9, int(.05 * self.size) | 1))); rest = body & (1 - away)
        n = max(3, int(.62 * self.size) | 1); pad = n
        big = cv2.copyMakeBorder(rest, pad, pad, pad, pad, cv2.BORDER_REPLICATE)
        under = rest | (cv2.morphologyEx(big, cv2.MORPH_CLOSE, E(n))[pad:-pad, pad:-pad] & away)       # the body carries on behind the hand
        if fronts:                                                                     # and wherever the hand is nearer to the person than to the room, what it hides is the person: a sleeve, the other hand
            dt = lambda m: cv2.distanceTransform((1 - m).astype(np.uint8), cv2.DIST_L2, 5); under |= (away & (dt(rest) < dt(((body | away) == 0).astype(np.uint8)))).astype(np.uint8)
        self.layers = [self._layer(rgb, base.d, under, away & under if fronts else None)]
        for F in fronts:
            hid = F['over'] & F['mask'] if 'over' in F else None
            self.layers.append(dict(self._layer(rgb, base.d, F['mask'], hid if hid is not None and hid.any() else None), side=F['side'], arm=F['arm']))
        self.rgb = self.layers[0]['rgb']; self.seen = rgb
        self._bones(); self._face()
        self.layers[0]['wt'] = self.wt
        self.head_front = True
        for H_ in self.layers[1:]:                                                     # hand layers: only their own arm's bones, and stiff past the wrist
            q = H_['side']; e_, w_ = self.at[q + '_fore'], self.at[q + '_hand']; ax = (w_ - e_) / max(np.linalg.norm(w_ - e_), 1)
            yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32); u = (xx - w_[0]) * ax[0] + (yy - w_[1]) * ax[1]; b = .10 * self.size
            sm = lambda v: np.clip(v, 0, 1) ** 2 * (3 - 2 * np.clip(v, 0, 1)); W = np.zeros_like(self.wt)
            hnd = sm((u + b) / (2 * b)) if H_['arm'] else np.ones_like(u); up_ = sm((-(u + np.linalg.norm(w_ - e_)) + b) / (2 * b)) if H_['arm'] else np.zeros_like(u)
            W[..., BONES.index(q + '_hand')] = hnd; W[..., BONES.index(q + '_upper')] = up_; W[..., BONES.index(q + '_fore')] = np.clip(1 - hnd - up_, 0, 1); H_['wt'] = W
            on = (hnd > .5) & (H_['mask'] > 0)
            if on.any():                                                               # a pen is as near as the fingers holding it, not as far as the desk
                z0 = float(np.median(H_['d'][on])); deep = .10 * self.size * z0 / self.f
                if not H_['arm']:                                                        # a held object is stiff: one flat sheet, not a bent one
                    Y, X = np.nonzero(on); z_ = H_['d'][Y, X]; ok = np.abs(z_ - z0) < .12 * z0; Q = np.c_[X, Y, np.ones(len(X))]
                    co = np.linalg.lstsq(Q[ok][::7], 1 / z_[ok][::7], rcond=None)[0]; H_['d'] = (1 / np.clip(co[0] * xx + co[1] * yy + co[2], .5 / z0, 2 / z0)).astype(np.float32); continue
                H_['d'] = (H_['d'] * (1 - hnd) + (z0 + deep * np.tanh((H_['d'] - z0) / deep)) * hnd).astype(np.float32)
        # a head is about as deep as it is wide: depth that says otherwise at the outline is background leaking in
        hw = self.wt[..., BONES.index('head')]; L = self.layers[0]; on = (hw > .5) & (L['mask'] > 0)
        if on.any():
            z0 = float(np.percentile(L['d'][on], 4)); deep = .34 * self.size * z0 / self.f; dz = np.clip(L['d'] - z0, 0, None)
            soft = z0 + deep * np.tanh(dz / deep); L['d'] = (L['d'] * (1 - hw) + soft * hw).astype(np.float32)
            self._round_head(L, on, hw)

    def _near(self, rgb, hole, level=False):
        """Fill with the colour of the nearest visible surface, not an average of the room. level: look sideways, so a page stays below its edge and the shelf above it."""
        n = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5)); out, src = SceneMemory._fill(rgb, hole).astype(np.float32), cv2.erode((hole == 0).astype(np.uint8), n).astype(np.float32)
        for sg in (.16, .08, .04, .02):
            g = lambda v: cv2.GaussianBlur(v, (0, 0), sigmaX=sg * self.size * (3 if level else 1), sigmaY=.012 * self.size if level else sg * self.size); c = g(src); a = np.clip(c * 12, 0, 1)[..., None]
            out = out * (1 - a) + g(rgb.astype(np.float32) * src[..., None]) / np.maximum(c, 1e-4)[..., None] * a
        return np.where(hole[..., None] > 0, out, rgb)

    def _flat_page(self, plate_d, d, hand, hole):
        """What a hand rests on is flat. A bump left in the depth under it makes the words beside the hand bend as the camera moves."""
        ys, xs = np.nonzero(hand); y0 = int(np.percentile(ys, 60)); r = int(.35 * self.size); n = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        low = hand.copy(); low[:y0] = 0; ring = (cv2.dilate(low, n) > 0) & (cv2.dilate(hole, np.ones((9, 9), np.uint8)) == 0); ring[:y0] = False; Y, X = np.nonzero(ring)
        if len(Y) < 500: return
        q = 1 / d[Y, X]; A = np.c_[X, Y, np.ones(len(X))]; ok = np.abs(q - np.median(q)) < .3 * np.median(q)
        for _ in range(6): co = np.linalg.lstsq(A[ok][::5], q[ok][::5], rcond=None)[0]; e = np.abs(A @ co - q) / q; ok = e < max(.015, 1.5 * np.median(e[ok]))
        if ok.mean() < .4: return                                                      # not one flat thing: leave the depth alone
        yy, xx = np.mgrid[0:self.h, 0:self.w]; flat = 1 / np.clip(co[0] * xx + co[1] * yy + co[2], 1e-3, None); on = (cv2.dilate(low, n) > 0) & (yy >= y0); on &= (hole > 0) | (np.abs(flat - d) < .04 * d)
        w = cv2.GaussianBlur(on.astype(np.float32), (0, 0), 4) * np.clip((yy - y0) / (.05 * self.size), 0, 1); plate_d[:] = plate_d * (1 - w) + flat * w

    def rest(self, side, xy):
        """Put a hand layer at the depth of what its pen touches at xy, so pen and page stay together when the camera moves. The start picture does not change."""
        L = next(l for l in self.layers[1:] if l['side'] == side); x, y = int(xy[0]), int(xy[1]); L['d'] = L['d'] * float(self.plate.d[y, x] / L['d'][y, x])

    def _round_head(self, L, on, hw):
        """Depth from one picture often makes a face a flat card, so a turn only slides it. Give the head its shape: as deep as it is wide, with a nose."""
        f = self.k[23:91, :2]; chin = f[8, 1]; rows = np.nonzero(on.any(1))[0]; rows = rows[rows <= chin]
        if len(rows) < 12: return
        half, mid = np.zeros(self.h, np.float32), np.zeros(self.h, np.float32)
        for y in rows:
            x = np.nonzero(on[y])[0]; half[y], mid[y] = (x[-1] - x[0]) / 2, (x[-1] + x[0]) / 2
        wide = float(half[rows].max()); half[rows[-1] + 1:], mid[rows[-1] + 1:] = half[rows[-1]], mid[rows[-1]]; half[:rows[0]], mid[:rows[0]] = half[rows[0]], mid[rows[0]]
        sm = lambda v: cv2.GaussianBlur(v[:, None], (0, 0), .12 * wide)[:, 0]; half, mid = np.maximum(sm(half), 2), sm(mid)
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32); r = np.clip(np.abs(xx - mid[:, None]) / half[:, None], 0, .94)
        up = wide * np.sqrt(1 - r * r) * np.minimum(half[:, None] / wide, 1) ** .5                        # pixels nearer than the middle of the head
        b, tip = f[27], f[30]; ax = tip - b; u = np.clip(((xx - b[0]) * ax[0] + (yy - b[1]) * ax[1]) / max(ax @ ax, 1), 0, 1.0)
        side = 0.0
        if self.side_view:                                                             # how far round the nose sits: 0 in the middle of the head (front-on), 1 on its outline (side-on)
            yt = int(np.clip(round(tip[1]), 0, self.h - 1)); side = float(np.clip(abs(tip[0] - mid[yt]) / max(half[yt], 1), 0, 1)) * (float(self.side_view) if isinstance(self.side_view, float) else 1.0)
            self.view_side = side
        off = np.hypot(xx - b[0] - u * ax[0], yy - b[1] - u * ax[1]); up += (1 - side) * .26 * wide * (.15 + .85 * u) * np.exp(-(off / (.17 * wide)) ** 2)
        face = cv2.fillConvexPoly(np.zeros_like(L['mask']), cv2.convexHull(f[17:].astype(np.int32)), 1) > 0
        z0 = float(np.median(L['d'][face])); zc = z0 + float(np.median(up[face])) * z0 / self.f; z = zc - up * z0 / self.f
        a = hw * np.clip((chin + .10 * wide - yy) / (.30 * wide), 0, 1); L['d'] = cv2.GaussianBlur((L['d'] * (1 - a) + z * a).astype(np.float32), (0, 0), 1.5)
        self.head_z = zc                                                               # a head turns about its middle, not about its face
        if self.side_view == 'far' and side > .5:                                      # side-on, that middle lies in the plane through the nose, which is the middle of the face
            line = [np.round(b + (tip - b) * s_).astype(int) for s_ in np.linspace(0, 1, 12)]
            zn = float(np.median([L['d'][min(max(y_, 0), self.h - 1), min(max(x_, 0), self.w - 1)] for x_, y_ in line])); self.head_z = (1 - side) * zc + side * zn
            self._far_face(L, f, wide, side)

    def _far_face(self, L, f, wide, side):
        """The far half of a face seen side-on. One picture shows only the near half; a face is nearly a mirror image of itself, so the far half
        is the near half reflected across the middle of the face, which side-on runs through the middle of the head.
        It sits behind the near half, hidden while the head stays side-on, and comes into view beyond the nose as the head turns toward the lens.
        It moves with the head and takes the same face texture (blinks, mouth), a little darker because it faces away from the light."""
        hull = cv2.fillConvexPoly(np.zeros_like(L['mask']), cv2.convexHull(f.astype(np.int32)), 1)
        m = (cv2.dilate(hull, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(.08 * wide) | 1,) * 2)) & (L['mask'] > 0)).astype(np.uint8)
        zmid = self.head_z                                                             # side-on, the middle of the face runs through the middle of the head
        dz = np.clip(zmid - L['d'], 0, None); d = (zmid + dz + .004 * zmid).astype(np.float32)     # behind the middle by as much as the near side is in front of it
        matte = cv2.GaussianBlur(m.astype(np.float32), (0, 0), .02 * wide) * m
        feat = np.zeros_like(m)                                                        # eyes and brows do not mirror onto a flat plane in the right place: the far side gets skin there
        for g in (f[17:22], f[22:27], f[36:42], f[42:48]): cv2.fillConvexPoly(feat, cv2.convexHull(g.astype(np.int32)), 1)
        feat = cv2.dilate(feat, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (int(.10 * wide) | 1,) * 2))
        skin = cv2.inpaint(np.ascontiguousarray(L['rgb']), feat, int(.06 * wide) + 3, cv2.INPAINT_TELEA)
        self.far = dict(d=d, mask=m, matte=matte, wt=L['wt'], shade=.88, rgb=cv2.GaussianBlur(skin, (0, 0), 1.0), own=True)

    @staticmethod
    def _own_depth(d, mask):
        """The layer's own depth, kept clear of whatever is behind its outline."""
        core = cv2.erode(mask, np.ones((11, 11), np.uint8))
        z = SceneMemory._fill(cv2.medianBlur(d, 5)[..., None] * core[..., None], 1 - core)[..., 0].astype(np.float32)
        return cv2.GaussianBlur(z, (0, 0), 2)

    def _layer(self, rgb, d, mask, hidden):
        if hidden is not None and hidden.any():                                        # rebuild cloth behind the hand from this person only
            c = rgb.copy(); off = (1 - (mask & (1 - hidden))).astype(np.uint8); c = np.clip(self._near(c, off), 0, 255).astype(np.uint8); rgb = np.where(mask[..., None] > 0, c, rgb)
        inside = cv2.erode(mask, np.ones((5, 5), np.uint8)); edge = cv2.dilate(mask, np.ones((9, 9), np.uint8)) & (1 - inside)
        ext = cv2.inpaint(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), edge, 4, cv2.INPAINT_TELEA)[:, :, ::-1]; m = cv2.GaussianBlur(inside.astype(np.float32), (0, 0), .8)[..., None]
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
        # a head nods and turns where the skull sits on the neck, just under the ears; from the base of the neck it would slide forward and swell
        self.at = {'base': hip, 'torso': hip, 'head': (face[0] + face[16]) / 2 * .7 + chin * .3, 'l_upper': J(5), 'l_fore': J(7), 'l_hand': J(9), 'r_upper': J(6), 'r_fore': J(8), 'r_hand': J(10)}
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
        jaw = cv2.fillConvexPoly(np.zeros((H, W), np.uint8), cv2.convexHull((face / q).astype(np.int32)), 1)     # the whole face goes with the head, beard and all
        D = []
        for b in BONES[1:]:
            seed = np.zeros((H, W), np.uint8)
            for a, e in lines[b]:
                cv2.line(seed, tuple((a / q).astype(int).tolist()), tuple((e / q).astype(int).tolist()), 1, 1)
            seed = cv2.bitwise_or(seed, jaw) if b == 'head' else seed * (1 - cv2.dilate(jaw, np.ones((3, 3), np.uint8)))      # a shoulder line can run behind a lowered chin
            src = idx[(seed > 0) & m]
            D.append(dijkstra(G, directed=False, indices=src, min_only=True) if len(src) else np.full(N, 1e6))
        D = np.stack(D, -1); D = np.minimum(D, 1e6); soft = 0.055 * s / q
        E = np.exp(-(D - D.min(-1, keepdims=True)) / soft); E /= E.sum(-1, keepdims=True)
        Wt = np.zeros((H, W, len(BONES)), np.float32); yx = np.argwhere(m) * q
        axis = (sh - hip) / np.linalg.norm(sh - hip); rise = np.clip(((yx[:, ::-1] - hip) @ axis) / (.8 * s), 0, 1); rise = rise * rise * (3 - 2 * rise)
        Wt[m] = np.c_[E[:, 0] * (1 - rise), E[:, 0] * rise, E[:, 1:]]                    # hips and legs stay planted
        gy, gx = np.mgrid[0:H, 0:W] * q; low = np.clip(((gx - chin[0]) * -up[0] + (gy - chin[1]) * -up[1]) / (.22 * fh) - .25, 0, 1); hb_ = BONES.index('head')       # and nothing far below the chin does
        gone = Wt[..., hb_] * low * (1 - jaw); Wt[..., hb_] -= gone; Wt[..., BONES.index('torso')] += gone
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

    def _refine(self):
        """Trackers land a few pixels off. Put the lip line on the dark crease between the lips and the eyes on the irises."""
        N = 320; L = self.fl; g = cv2.cvtColor(cv2.warpAffine(self.rgb, self.fm, (N, N), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), cv2.COLOR_RGB2GRAY).astype(np.float32)
        g = cv2.GaussianBlur(g, (0, 0), 1.0); xs = np.arange(N)
        px = np.sort(L[[60, 61, 62, 63, 64], 0]); py = [(L[a, 1] + L[b, 1]) / 2 for a, b in ((60, 60), (61, 67), (62, 66), (63, 65), (64, 64))]
        guess = np.interp(xs, px, py); x0, x1 = int(L[48, 0]) + 3, int(L[54, 0]) - 2; off = np.arange(-9, 10)
        C = np.stack([[g[int(np.clip(round(guess[x] + o), 0, N - 1)), x] for o in off] for x in range(x0, x1)]); C = C - cv2.GaussianBlur(C, (0, 0), 6) + .25 * np.abs(off)
        D = C.copy(); B = np.zeros(C.shape, int)                                       # smoothest darkest path from corner to corner
        for i in range(1, len(C)):
            for j in range(len(off)):
                lo, hi = max(0, j - 1), min(len(off), j + 2); q = lo + int(np.argmin(D[i - 1, lo:hi] + 2.0 * np.abs(np.arange(lo, hi) - j))); D[i, j] += D[i - 1, q] + 2.0 * abs(q - j); B[i, j] = q
        j = int(np.argmin(D[-1])); path = np.zeros(len(C))
        for i in range(len(C) - 1, -1, -1): path[i] = off[j]; j = B[i, j]
        path = cv2.GaussianBlur(path[None].astype(np.float32), (0, 0), 4)[0]; line = guess.astype(np.float32); line[x0:x1] += path
        line[:x0], line[x1:] = line[x0], line[x1 - 1]; self.lip = line; dy = float(np.median(path)); self.eyes = []
        for e in (36, 42):
            E = L[e:e + 6] + [0, dy]; c = E.mean(0); w = np.ptp(E[:, 0]); y, x = np.mgrid[0:N, 0:N]
            t = cv2.GaussianBlur(g, (0, 0), 2.2) + 1.2 * np.abs(y - c[1]) + .6 * np.abs(x - c[0]); box = (np.abs(x - c[0]) < .36 * w) & (np.abs(y - c[1]) < .30 * w); t[~box] = 1e9
            iy, ix = np.unravel_index(int(np.argmin(t)), t.shape); E[:, 1] += np.clip(iy - c[1], -4, 4); self.eyes.append({'at': E, 'iris': np.array([ix, iy], float), 'w': w * 1.12})

    def face(self, blink=0.0, open_=0.0, wide=0.0, brow=0.0, smile=0.0, round_=0.0, teeth=0.0, gaze=(0.0, 0.0), part=0.0, tuck=0.0, press=0.0, tongue=0.0):
        """-> the person's picture with eyelids, eyes, mouth and brows moved. Amounts 0..1 (wide, brow, smile, gaze -1..1).
        open_ drops the jaw, part draws the lips off the teeth, tuck lifts the lower lip to the upper teeth (f, v), press rolls both lips in (m, b, p)."""
        if max(map(abs, (blink, open_, wide, brow, smile, round_, part, tuck, press, *gaze))) < 1e-3:
            return self.rgb
        if not hasattr(self, 'lip'):
            self._refine()
        L = self.fl; N = 320; src = cv2.warpAffine(self.rgb, self.fm, (N, N), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); mx, my = xx.copy(), yy.copy(); xs = np.arange(N, dtype=np.float32); line = self.lip
        bump = lambda cx, cy, rx, ry: np.exp(-((xx - cx) / rx) ** 2 - ((yy - cy) / ry) ** 2)
        for e, ey in ((slice(17, 22), slice(36, 42)), (slice(22, 27), slice(42, 48))):
            c = L[e].mean(0); lift_ = brow * getattr(self, 'brow_lift', 6.0); kl = getattr(self, 'brow_keep_lid', False)
            if kl == 'anchor':                                                          # the lid's edge does not move at all: the brow and the skin above the lid do
                top = float(L[ey, 1].min()) - 1; sp = max(top - (c[1] - 3), 4.); keep = np.clip((top - yy) / sp, 0, 1); lift_ = float(np.clip(lift_, -.6 * sp, .6 * sp))      # never steeper than the skin can stretch without folding
            elif kl:
                sp = max(20., 1.8 * abs(lift_)); keep = np.clip((c[1] + 4 + sp - yy) / sp, 0, 1)      # the lid's edge mostly stays; spread wide enough that the skin never folds
            else: keep = 1.0
            my += bump(c[0], c[1] - 3, 34, 18) * lift_ * keep      # face units (brow to chin = 160) a full brow raise lifts
        sz, ins_ = getattr(self, 'mouth_size', 1.0), getattr(self, 'mouth_inset', .97); open_, part = open_ * sz, part * sz      # thin lips and a small mouth open less than a big one
        xl, xr = L[48, 0] + 1, L[54, 0] - 1; cx = (xl + xr) / 2; hw = (xr - xl) / 2; cy = float(line[int(cx)]); chin = L[8, 1]
        jaw = 20.0 * float(np.clip(open_, 0, 1.15)); part = float(np.clip(max(part, .5 * teeth), 0, 1)); Tu = max(cy - float(L[50:53, 1].mean()), 4) + 1; Tl = max(float(L[56:59, 1].mean()) - cy, 6)
        # corners: rounding draws the whole mouth in, a wide sound or a smile pulls it out, a dropping jaw narrows it a little
        pull = .40 * round_ - .13 * wide - .10 * smile + .06 * min(open_, 1); win = np.exp(-((xx - cx) / (hw * 1.6)) ** 4 - ((yy - cy - 4) / 30) ** 2); mx += (xx - cx) * pull * win
        lift = sum(bump(x_, float(line[int(np.clip(x_, 0, N - 1))]), 20, 16) for x_ in (xl, xr)) * (smile * 5 + wide * 1.2); my += lift
        at = np.clip(np.round(line).astype(int), 0, N - 1), np.arange(N); sx = mx[at]; seam = np.interp(sx, xs, line) - lift[at]      # the line between the lips, where this shape puts it
        u = np.clip((sx - cx) / (hw * ins_), -1, 1); arch = np.clip(1 - np.abs(u) ** (2.6 - .7 * round_), 0, 1) ** ((.80 + .15 * round_) * getattr(self, 'mouth_taper', 1.0))
        lean_ = getattr(self, 'mouth_lean', 0.0)                                        # a mouth seen from the side opens towards the near half
        if lean_: arch = arch * np.clip(1 + lean_ * u, 0, 1.15)
        up = (.17 * jaw + 3.2 * part + 2.6 * tuck + .8 * round_ * min(open_ * 4, 1)) * arch; down = (.86 * jaw + 3.4 * part) * arch * (1 - .75 * tuck) - 1.2 * tuck * arch
        fu = 1 + .32 * round_ - .10 * wide - .30 * press - .06 * part; fl = 1 + .24 * round_ - .14 * wide - .30 * press - .34 * tuck - .05 * min(open_, 1); flat = np.exp(-(np.maximum(np.abs(sx - cx) - hw * .75, 0) / 14) ** 2)
        side = np.exp(-(np.maximum(np.abs(xs - cx) - hw * .75, 0) / 30) ** 2); chin_ = jaw * .62 * side
        def low(d):                                                                     # how far a point d below the seam moves down: lip first, then the chin with the jaw
            k_ = np.clip(d / (Tl * 1.7), 0, 1); k_ = k_ * k_ * (3 - 2 * k_); e_ = np.clip((d - (chin - cy) + 8) / 46, 0, 1); lip_ = (fl - 1) * np.minimum(d, Tl) * flat * np.exp(-(np.maximum(d - Tl, 0) / 16) ** 2)
            return (down * (1 - k_) + chin_ * k_) * (1 - e_ * e_ * (3 - 2 * e_)) + lip_
        def high(d):                                                                    # the same above it, dying out under the nose
            return up * np.exp(-(d / 15) ** 2) + (fu - 1) * np.minimum(d, Tu) * flat * np.exp(-(np.maximum(d - Tu, 0) / 9) ** 2)
        below = yy - seam[None]; dl = np.maximum(below, 0); du = np.maximum(-below, 0)
        for _ in range(5): dl = np.clip(below - low(dl), 0, None); du = np.clip(-below - high(du), 0, None)
        split = (down - up) / 2; my = np.where(below > split[None], my - below + dl, my - below - du)
        out = cv2.remap(src, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
        gap = float((up + down).max())
        if gap > .8:
            top, bot = seam - up, seam + down; H = bot - top; cheek = src[int(cy) - 60:int(cy) - 40, int(cx) + 30:int(cx) + 50].reshape(-1, 3).mean(0); lum = float(np.clip(cheek.mean() / 150, .35, 1.1)); v = np.abs(u)[None]
            a = np.clip(yy - top[None] + .5, 0, 1) * np.clip(bot[None] - yy + .5, 0, 1) * np.clip(H / 1.6, 0, 1)[None] * (np.clip(arch * 3 / (getattr(self, 'mouth_taper', 1.0) - .999), 0, 1)[None] if getattr(self, 'mouth_taper', 1.0) > 1 else 1)
            col = np.array([44, 17, 16], np.float32) * lum * (1 - .4 * v ** 2)[..., None] * np.ones((N, 1, 1), np.float32)
            t = (yy - top[None]) / np.maximum(H, 1e-3)[None]; ty = np.where(tongue > .3, .42, .62)
            tg = np.clip((t - ty) / .28, 0, 1) * np.exp(-(v / .6) ** 4) * np.clip((gap - 5) / 7, 0, 1) * (.55 + .3 * tongue); col += (np.array([150, 74, 70]) * lum * (.75 + .25 * np.clip(1 - v, 0, 1))[..., None] - col) * tg[..., None]
            # the upper teeth belong to the skull and stay put, the lower ones go with the jaw; the lips uncover them
            rim = seam + 2.6 * np.sqrt(np.clip(1 - .8 * u ** 2, 0, 1)) - 1.0 * tuck; rim2 = seam + 2.9 + jaw * .92 + .8 * u ** 2; w_ = 7.4
            pos = (sx - cx) * (1 + .22 * np.abs(u)) / w_; f_ = np.abs(pos - np.round(pos)); gapline = (1 - .20 * np.exp(-((.5 - f_) / .09) ** 2))[None]; rag = (.45 * np.exp(-((.5 - f_) / .12) ** 2))[None]; far = np.clip(1.18 - .95 * v ** 1.6, .12, 1)
            for edge, sg, base in ((rim, 1, (186, 169, 150)), (rim2, -1, (146, 128, 112))):
                on = np.clip(((edge[None] - yy) * sg + .8 - rag) / 1.6, 0, 1) * np.clip((1.03 - v) / .10, 0, 1); shadow = .52 + .48 * np.clip((yy - top[None]) / 4.5, 0, 1); shadow = shadow * (1 if sg > 0 else .55 + .45 * np.clip(1 - jaw / 14, 0, 1))
                col += (np.array(base, np.float32) * lum * (shadow * gapline * far)[..., None] - col) * (on * .90 * getattr(self, 'teeth_dim', 1.0) * (1 - .85 * np.clip(round_ * 1.3 - .35 - .5 * part, 0, 1)))[..., None]
            if getattr(self, 'mouth_soft', 0.0) > 0: a = cv2.GaussianBlur(a.astype(np.float32), (0, 0), self.mouth_soft)      # the lips' inner edge is soft and shaded, not cut out
            out = out * (1 - a[..., None]) + col * a[..., None]
        if round_ > .05 or press > .05:                                                 # lips pushed forward catch the light and shade the chin; pressed ones darken along the seam
            y1 = seam + down + Tl * .45; y2 = seam + down + Tl * fl + 4; m1 = np.exp(-((yy - y1[None]) / 5) ** 2) * np.exp(-((xs - cx) / (hw * .5)) ** 2)[None]; m2 = np.exp(-((yy - y2[None]) / 5) ** 2) * np.exp(-((xs - cx) / (hw * .6)) ** 2)[None]; m3 = np.exp(-((yy - seam[None]) / 2.2) ** 2) * (arch > .05)[None]
            out = out * (1 + .10 * round_ * m1 - .12 * round_ * m2 - .16 * press * m3)[..., None]
        gx, gy = float(np.clip(gaze[0], -1, 1)), float(np.clip(gaze[1], -1, 1)); lid = float(np.clip(blink + .22 * max(gy, 0), 0, 1))
        for e in self.eyes:
            E = e['at']; w = e['w']; c = E.mean(0); o = np.argsort(E[:4, 0]); lowx = E[[0, 5, 4, 3]]; q = np.argsort(lowx[:, 0])
            U = np.interp(xs, E[:4, 0][o], E[:4, 1][o]) - 1.0; Lw = np.interp(xs, lowx[q, 0], lowx[q, 1]) + 1.0; x0, x1 = E[:, 0].min() - 2 - getattr(self, 'lid_pad', (0, 0))[0], E[:, 0].max() + 2 + getattr(self, 'lid_pad', (0, 0))[1]
            on = np.clip((xs - x0) / 5, 0, 1) * np.clip((x1 - xs) / 5, 0, 1)
            if abs(gx) + abs(gy) > 1e-2:                                                # the iris slides under still eyelids
                ins = np.clip((yy - U[None] - .4) / 1.6, 0, 1) * np.clip((Lw[None] - .2 - yy) / 1.6, 0, 1) * on[None]
                win = np.exp(-(np.abs(xx - e['iris'][0] - gx * .06 * w) / (.30 * w)) ** 4); sx = xx - gx * .13 * w * win; sy = yy - gy * .05 * w * win
                it = cv2.remap(out, sx.astype(np.float32), sy.astype(np.float32), cv2.INTER_LINEAR); out = out * (1 - ins[..., None]) + it * ins[..., None]
            if lid > 1e-2:
                hh = max(float((Lw - U).max()), 5); Yt = U - 1.35 * hh - 4; Yc = U + (Lw + .8 - U) * lid * on
                sy = np.where((yy < Yc[None]) & (yy >= Yt[None]) & (on[None] > 0), Yt[None] + (yy - Yt[None]) * ((U - Yt) / np.maximum(Yc - Yt, 1e-3))[None], yy).astype(np.float32)
                lidpic = cv2.remap(out, xx, sy, cv2.INTER_LINEAR); reg = cv2.GaussianBlur(((yy >= Yt[None]) & (yy <= Yc[None] + .8)).astype(np.float32) * on[None], (0, 0), .7)[..., None]
                small = out * (1 - reg) + lidpic * (1 - .14 * lid * np.exp(-((yy - Yc[None]) / 2.5) ** 2))[..., None] * reg
                k_ = np.clip((lid - .22) / .25, 0, 1); k_ = k_ * k_ * (3 - 2 * k_)
                if k_ > 0:                                                              # a closing lid is skin with a lash line at its edge, not the brow pulled down
                    cols = np.arange(N); row = lambda b_, r_: np.stack([src[np.clip((b_ + d_).astype(int), 0, N - 1), cols] for d_ in r_]).astype(np.float32).mean(0); skin = .27 * row(U, range(-13, -8)) + .73 * row(Lw, range(6, 13)); skin = cv2.GaussianBlur(skin[None], (0, 0), .22 * w)[0]
                    vv = np.clip((yy - U[None] + 8) / np.maximum(Yc - U + 8, 2)[None], 0, 1); shade = .90 + .14 * np.sin(np.pi * np.clip(vv * .8 + .12, 0, 1)); pic = skin[None] * shade[..., None] * getattr(self, 'lid_bright', 1.0)      # lid_bright: a closed lid that catches the light (default 1.0: as before)
                    m_ = np.clip((yy - U[None] + 9) / 5, 0, 1) * np.clip((Yc[None] + 1 - yy) / 1.5, 0, 1); taper = np.clip((xs - x0 + 1) / 8, 0, 1) * np.clip((x1 + 1 - xs) / 8, 0, 1); m_ = cv2.GaussianBlur((m_ * taper[None]).astype(np.float32), (0, 0), 1.3)[..., None]
                    full = out * (1 - m_) + pic * m_; lash = np.exp(-((yy - Yc[None] - .3) / 1.5) ** 2) * taper[None] * getattr(self, 'lash', .55); full = full * (1 - lash[..., None]) + np.array([34, 22, 18], np.float32) * lash[..., None]; small = small * (1 - k_) + full * k_
                out = small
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
        if getattr(self, 'head_z', None): J['head'] = J['head'] * (self.head_z / J['head'][2])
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

    def tip(self, M, side, xy):
        """Where a point held in the hand (a pen's nib) is now, in start-frame pixels."""
        L = next(l for l in self.layers[1:] if l['side'] == side); z = float(L['d'][int(xy[1]), int(xy[0])]); p = np.array([(xy[0] - self.w / 2) * z / self.f, (xy[1] - self.h / 2) * z / self.f, z])
        q = M[side + '_hand'][:, :3] @ p + M[side + '_hand'][:, 3]; return q[:2] / q[2] * self.f + [self.w / 2, self.h / 2]

    def draw(self, M, tex, R=np.eye(3), t=np.zeros(3), zoom=1.0, step=2, page=None):
        """page: the background with ink on it (see acting.ink)."""
        pl = self.plate; keep = pl.rgb; pl.rgb = keep if page is None else page; bg, info = pl.frame(R, t, zoom); pl.rgb = keep
        out = bg.astype(np.float32); iy, ix = pl.grid(step); B = np.stack([M[b] for b in BONES]).astype(np.float32)
        for n, L in ([(0, self.far)] if self.far is not None else []) + list(enumerate(self.layers)):
            T = np.tensordot(L['wt'][iy, ix], B, 1)
            z = L['d'][iy, ix]; X = np.stack([(ix - self.w / 2) * z / self.f, (iy - self.h / 2) * z / self.f, z], -1)
            P = np.einsum('hwij,hwj->hwi', T[..., :3], X) + T[..., 3]
            if n == 0 and self.head_front:                                               # a chin over a shoulder stays over it: nearer to the lens along the same line of sight, so nothing moves on screen
                C = P @ R.T + t; C *= (1 - .4 * L['wt'][iy, ix, BONES.index('head')])[..., None]; P = (C - t) @ R
            use = cv2.dilate(L['mask'], np.ones((9, 9), np.uint8))[iy, ix].astype(np.uint8)
            mx, my, own = pl._draw(L['d'], None, R, t, zoom, 1e9, step, xyz=(P[..., 0], P[..., 1], P[..., 2]), use=use)
            a = cv2.remap(L['matte'], mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT) * own
            c = cv2.remap(tex if n == 0 and not L.get('own') else L['rgb'], mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
            if 'shade' in L: c = c.astype(np.float32) * L['shade']
            out = c * a[..., None] + out * (1 - a[..., None])
        return np.clip(out, 0, 255).astype(np.uint8), info
