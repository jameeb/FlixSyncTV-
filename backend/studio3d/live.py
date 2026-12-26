"""Life inside a picture: fire that burns, water and waves that run, clouds that drift, leaves that stir, lights that flicker, rain and snow that fall.
Works on the picture itself (its own pixels move, nothing is pasted in), so the 3D world carries the motion wherever the camera looks.

Each kind of motion lives in a mask of the picture (where = 0..1, picture-sized). Masks come from find() (colour for fire and lights, depth for sky,
open detectors on a bigger machine for water, leaves and streets), or are passed in. Everything loops cleanly so a film can be any length.
What it cannot do: make people or cars walk and drive. That needs a video model."""
import numpy as np
import cv2

KINDS = ("fire", "water", "waves", "sky", "leaves", "lights", "street", "rain", "snow")


def _noise(h, w, scale, seed, octaves=3):
    """smooth random field -1..1"""
    r = np.random.default_rng(seed); o = np.zeros((h, w), np.float32); a = 1.
    for k in range(octaves):
        s = max(2, int(scale / 2 ** k)); g = r.standard_normal((h // s + 2, w // s + 2)).astype(np.float32); o += a * cv2.resize(g, (w, h), interpolation=cv2.INTER_CUBIC)[:h, :w]; a *= .5
    return o / np.abs(o).max()


def _fill(img, m):
    """paints the region's own colours outward, so a pixel pulled from just outside a region still looks like the region"""
    k = (m < .9).astype(np.uint8)                                                       # only the region's solid middle is kept; its soft edge is painted from that middle
    if k.all() or not k.any(): return img
    s = .5 if img.shape[1] > 900 else 1.; sm = cv2.resize(img, None, fx=s, fy=s, interpolation=cv2.INTER_AREA); km = cv2.resize(k, (sm.shape[1], sm.shape[0]), interpolation=cv2.INTER_NEAREST)
    f = cv2.resize(cv2.inpaint(sm, km, 5, cv2.INPAINT_TELEA), (img.shape[1], img.shape[0]), interpolation=cv2.INTER_CUBIC); return np.where(k[..., None] > 0, f, img)


def find(rgb, depth=None, kinds=KINDS):
    """Masks from what can be read on any machine: fire and lights by colour, sky from depth (no surface) or the top of a bright sky. Others are left to detect()."""
    h, w = rgb.shape[:2]; hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV).astype(np.float32); H, S, V = hsv[..., 0], hsv[..., 1] / 255, hsv[..., 2] / 255; M = {}
    if 'fire' in kinds:                                                                 # flames: very bright, hot colours, in a dark place (a firebox, a fire pit, the night)
        f = (((H < 25) | (H > 172)) & (S > .55) & (V > .80)) | ((H < 34) & (V > .95)); f = cv2.morphologyEx(f.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        Vb = cv2.blur(V, (max(3, w // 30) | 1, max(3, w // 30) | 1)); n, lab, st, _ = cv2.connectedComponentsWithStats(f); keep = np.zeros_like(f)
        for i in range(1, n):
            x, y, bw, bh, a = st[i]
            if a < 40 or a > h * w * .02: continue
            pad = max(bw, bh); ring = np.zeros_like(f); ring[max(0, y - pad):y + bh + pad, max(0, x - pad):x + bw + pad] = 1; ring[lab == i] = 0
            if V[ring > 0].mean() < .45: keep[lab == i] = 1
        M['fire'] = cv2.GaussianBlur(cv2.dilate(keep, np.ones((9, 9), np.uint8)).astype(np.float32), (15, 15), 0)
    if 'lights' in kinds:
        L = (V > .9) & (S > .25) | (V > .97); L = cv2.morphologyEx(L.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)); n, lab, st, _ = cv2.connectedComponentsWithStats(L); keep = np.zeros(L.shape, np.float32)
        for i in range(1, n):
            if 8 < st[i, 4] < h * w * .004: keep[lab == i] = 1
        M['lights'] = cv2.GaussianBlur(cv2.dilate(keep, np.ones((7, 7), np.uint8)), (21, 21), 0) * (1 - M.get('fire', 0))     # a flame is fire, not a lamp
    if 'sky' in kinds:
        if depth is not None and (depth <= 0).mean() > .02: s = cv2.resize((depth <= 0).astype(np.float32), (w, h), interpolation=cv2.INTER_LINEAR)
        else: s = np.zeros((h, w), np.float32)
        M['sky'] = cv2.GaussianBlur(s, (31, 31), 0)
    return M


def detect(rgb, kinds):
    """Open detectors (OWLv2 + SAM, both Apache-2.0) for water, waves, leaves and streets. Needs the models from Hugging Face, so it runs on the GitHub machine."""
    import torch
    from transformers import Owlv2Processor, Owlv2ForObjectDetection, SamModel, SamProcessor
    Q = dict(water=['water', 'river', 'stream', 'lake'], waves=['sea', 'ocean water', 'waves', 'surf'], leaves=['tree leaves', 'palm leaves', 'plants', 'bushes', 'foliage'], street=['street', 'road', 'wet pavement', 'sidewalk'], fire=['fire', 'flames', 'fireplace', 'campfire', 'candle flame'])
    want = [k for k in kinds if k in Q]
    if not want: return {}
    from PIL import Image
    im = Image.fromarray(rgb); h, w = rgb.shape[:2]; P = Owlv2Processor.from_pretrained('google/owlv2-base-patch16-ensemble'); D = Owlv2ForObjectDetection.from_pretrained('google/owlv2-base-patch16-ensemble').eval()
    SP = SamProcessor.from_pretrained('facebook/sam-vit-base'); SM = SamModel.from_pretrained('facebook/sam-vit-base').eval(); M = {}
    for k in want:
        try:
            with torch.no_grad(): o = D(**P(text=[Q[k]], images=im, return_tensors='pt'))
            import transformers.models.owlv2.image_processing_owlv2 as _o                   # OWLv2 pads to a square: newer libraries scale for that themselves
            ts = torch.tensor([[h, w]]) if hasattr(_o, '_scale_boxes') else torch.tensor([[max(h, w), max(h, w)]])
            pp = getattr(P, 'post_process_object_detection', None) or P.post_process_grounded_object_detection; r = pp(o, threshold=.12, target_sizes=ts)[0]
        except Exception as e: print('detector failed for', k, repr(e)[:200], flush=True); continue
        B = [b for b, s in zip(r['boxes'].tolist(), r['scores'].tolist()) if s > .12][:8]; m = np.zeros((h, w), np.float32); print('detector', k, len(B), 'boxes', flush=True)
        for b in B:
            b = [max(0, min(w, b[0])), max(0, min(h, b[1])), max(0, min(w, b[2])), max(0, min(h, b[3]))]
            try:
                inp = SP(im, input_boxes=[[b]], return_tensors='pt')
                with torch.no_grad(): so = SM(**inp, multimask_output=False)
                mk = (getattr(SP, 'post_process_masks', None) or SP.image_processor.post_process_masks)(so.pred_masks, inp['original_sizes'], inp['reshaped_input_sizes'])[0][0, 0].numpy()
            except Exception as e: print('cut-out failed for', k, repr(e)[:200], flush=True); continue
            m = np.maximum(m, mk.astype(np.float32))
        if k == 'fire':                                                                 # for fire only the boxes are kept: the colour finds the flames inside them
            m = np.zeros((h, w), np.float32)
            for b in B: m[int(max(0, b[1])):int(b[3]), int(max(0, b[0])):int(b[2])] = 1
            M['fire_where'] = m; continue
        M[k] = cv2.GaussianBlur(m, (15, 15), 0)
    return M


def masks(rgb, depth, kinds, detectors=False):
    """All masks for the kinds asked for. With detectors (the GitHub machine) fire is kept only inside boxes the detector calls fire."""
    M = find(rgb, depth, kinds)
    if detectors:
        D = detect(rgb, [k for k in kinds if k in ('water', 'waves', 'leaves', 'street', 'fire')]); F = D.pop('fire_where', None); M.update(D)
        if F is not None and 'fire' in M and (M['fire'] * F > .3).mean() > .0005: M['fire'] = M['fire'] * F   # if the boxes miss every flame the colour rule alone stands
    return M


THINGS = dict(fireplace=['fireplace'], sofa=['sofa', 'couch'], chair=['armchair', 'chair'], table=['table', 'coffee table'], door=['door', 'doorway', 'entrance'],
              window=['window'], bench=['bench'], shore=['shoreline', 'edge of the sea'], palm=['palm tree trunk'], tree=['tree trunk'], rock=['rock', 'boulder'],
              car=['car'], shop=['shop front', 'store entrance'], stall=['market stall'], lamp=['street lamp', 'lamp post'], fire=['campfire', 'fire'], boat=['boat'], railing=['railing'])


def anchors(rgb, w, names, boxes=None):
    """Where things are in the 3D world, for plans to point at ("walk to the fireplace"): the open detector (OWLv2, Apache-2.0) finds each thing's box in the picture,
    and the point at the foot of the box, read off the world's own surface, is where it stands. boxes ({name: [x0, y0, x1, y1]} in pixels) skips the detector.
    -> {'anchor_<name>': [x, y, z] world units, 'anchor_<name>_box': box}"""
    h, wd = rgb.shape[:2]; want = [n for n in names if n in THINGS]; B = dict(boxes or {})
    if want and boxes is None:
        import torch
        from PIL import Image
        from transformers import Owlv2Processor, Owlv2ForObjectDetection
        P = Owlv2Processor.from_pretrained('google/owlv2-base-patch16-ensemble'); D = Owlv2ForObjectDetection.from_pretrained('google/owlv2-base-patch16-ensemble').eval()
        import transformers.models.owlv2.image_processing_owlv2 as _o
        ts = torch.tensor([[h, wd]]) if hasattr(_o, '_scale_boxes') else torch.tensor([[max(h, wd), max(h, wd)]])
        for n in want:
            try:
                with torch.no_grad(): o = D(**P(text=[THINGS[n]], images=Image.fromarray(rgb), return_tensors='pt'))
                pp = getattr(P, 'post_process_object_detection', None) or P.post_process_grounded_object_detection; r = pp(o, threshold=.1, target_sizes=ts)[0]
            except Exception as e: print('detector failed for', n, repr(e)[:200], flush=True); continue
            S = r['scores'].tolist()
            if S:
                i = int(np.argmax(S)); bx = r['boxes'][i].tolist(); B[n] = [max(0, min(wd, bx[0])), max(0, min(h, bx[1])), max(0, min(wd, bx[2])), max(0, min(h, bx[3]))]
                print('anchor', n, round(S[i], 2), [round(x) for x in B[n]], flush=True)
            else: print('anchor', n, 'not found', flush=True)
    V = np.asarray(w['verts'], np.float32); UV = np.asarray(w['uv']); gw = len(np.unique(UV[:, 0])); gh = len(V) // gw if gw else 0; out = {}
    if not gw or gw * gh != len(V): return out
    G = V.reshape(gh, gw, 3); ch = max(float(w['cam_loc'][2]), 1e-3)
    for n, b in B.items():
        x0, y0, x1, y1 = [float(v) for v in b]; cx = (x0 + x1) / 2
        for f in (.97, .9, .8, .7, .6, .5):                                              # the foot of the thing; if that cell is not ground (a rug edge, a gap), a little higher
            q = G[min(gh - 1, int((y0 + f * (y1 - y0)) / h * gh)), min(gw - 1, int(cx / wd * gw))]
            if abs(q[2]) < .3 * ch: break
        out['anchor_' + n] = [float(q[0]), float(q[1]), 0.]; out['anchor_' + n + '_box'] = [x0, y0, x1, y1]
    return out


class Life:
    """Life(picture, masks, seed) -> frame(t) gives the living picture at time t seconds (RGB uint8, same size)."""
    def __init__(self, rgb, masks, seed=1):
        self.p = rgb.astype(np.float32); h, w = rgb.shape[:2]; self.h, self.w = h, w; self.M = {k: np.clip(v, 0, 1).astype(np.float32) for k, v in masks.items() if v is not None and v.max() > .05}
        self.Y, self.X = np.mgrid[:h, :w].astype(np.float32); u = w / 1344.; self.u = u; r = np.random.default_rng(seed)
        if 'sky' in self.M:                                                             # the sky drifts only inside its own edge, so roof tops and towers never smear with it
            k = max(3, int(9 * u)) | 1; self.M['sky'] = cv2.GaussianBlur(cv2.erode((self.M['sky'] > .5).astype(np.uint8), np.ones((k, k), np.uint8)).astype(np.float32), (k * 2 + 1,) * 2, 0)
        if 'water' in self.M:                                                           # water is not green moss: stones and banks inside the water's outline stay put
            hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV); moss = ((hsv[..., 0] > 25) & (hsv[..., 0] < 90) & (hsv[..., 1] > 115) & (hsv[..., 2] > 40)).astype(np.uint8)
            moss = cv2.morphologyEx(moss, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8)); self.M['water'] = self.M['water'] * (1 - cv2.GaussianBlur(cv2.dilate(moss, np.ones((9, 9), np.uint8)).astype(np.float32), (15, 15), 0))
        self.n1, self.n2 = _noise(h, w, 90 * u, seed), _noise(h, w, 40 * u, seed + 1); self.src = {k: _fill(rgb, m).astype(np.float32) for k, m in self.M.items() if k in ('water', 'waves', 'sky', 'street')}
        if 'fire' in self.M:                                                            # flames rise out of the dark of their firebox, so around them is that dark, not more flame
            m = self.M['fire']; ring = (cv2.dilate((m > .05).astype(np.uint8), np.ones((int(25 * u) | 1,) * 2, np.uint8)) > 0) & (m < .05); dark = self.p[ring].mean(0) if ring.any() else np.zeros(3, np.float32)
            self.src['fire'] = self.p * m[..., None] + dark * (1 - m[..., None])
        if 'fire' in self.M:                                                            # the room glows with the fire
            m = self.M['fire']; ys, xs = np.nonzero(m > .3); self.fire_at = (xs.mean(), ys.mean()) if len(xs) else None
            if self.fire_at: d = np.hypot(self.X - self.fire_at[0], self.Y - self.fire_at[1]); self.glow = np.clip((np.exp(-(d / (w * .18)) ** 2) - .05) / .95, 0, 1)      # the glow fades to nothing before the far side of the room

    def _loop(self, src, vx, vy, t, period):
        """cinemagraph flow: two copies, half a loop apart, carried along (vx, vy) px/s and cross-faded, so it never jumps"""
        a = float(t / period) % 1.
        A = cv2.remap(src, self.X - vx * a * period, self.Y - vy * a * period, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        B = cv2.remap(src, self.X - vx * (a - 1) * period, self.Y - vy * (a - 1) * period, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        k = .5 - .5 * np.cos(2 * np.pi * a); return A * (1 - k)[..., None] + B * k[..., None] if np.ndim(k) else A * (1 - k) + B * k

    def frame(self, t):
        t = float(t); o = self.p.copy(); u = self.u; M = self.M; w, h = self.w, self.h
        if 'sky' in M: s = self._loop(self.src['sky'], 7 * u, 0, t, 24.); o = o * (1 - M['sky'][..., None]) + s * M['sky'][..., None]
        for k, vy, per in (('water', 9, 6.), ('street', 4, 5.)):
            if k in M:
                wob = (1.6 * u * np.sin(self.Y / (9 * u) + t * 2.1 + self.n2 * 3)).astype(np.float32)
                s = self._loop(self.src[k], 0, vy * u, t, per); s = cv2.remap(s, self.X + wob, self.Y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
                if k == 'street': s = s * (1 + .06 * np.sin(self.X / (5 * u) + t * 3 + self.n1 * 6))[..., None]     # wet shine shivers
                o = o * (1 - M[k][..., None]) + s * M[k][..., None]
        if 'waves' in M:                                                                # swells roll toward the shore: the water's own pixels ripple, its foam brightens and fades as each swell passes
            m = M['waves']; ys = np.nonzero(m.max(1) > .3)[0]; top, bot = (ys.min(), ys.max()) if len(ys) else (0, h)
            q = np.clip((self.Y - top) / max(bot - top, 1), 0, 1); near = .35 + .65 * q; ph = (q ** 1.4) * 7 + self.n1 * .8 - t * .45          # nearer swells are bigger and closer together
            sw = np.sin(2 * np.pi * ph); dy = (2.2 * u * near * sw).astype(np.float32); dx = (1.2 * u * near * np.sin(2 * np.pi * ph * 1.7 + self.n2 * 3 + t)).astype(np.float32)
            s = cv2.remap(o, self.X + dx * m, self.Y + dy * m, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            g = cv2.cvtColor(np.clip(s, 0, 255).astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float32); foam = np.clip((g - cv2.blur(g, (int(31 * u) | 1,) * 2) - 6) / 30, 0, 1)
            s = s * (1 + (.05 * sw + .22 * foam * np.clip(sw, 0, 1)) * near * m)[..., None]; o = o * (1 - m[..., None]) + s * m[..., None]
        if 'leaves' in M:                                                               # a breeze: each part of the tree sways on its own
            g = 1 + .6 * np.sin(t * .7)                                                  # gusts come and go
            dx = (2.2 * u * g * np.sin(t * 1.9 + self.n1 * 4) + .9 * u * np.sin(t * 5.3 + self.n2 * 6)).astype(np.float32); dy = (1.1 * u * np.sin(t * 2.4 + self.n2 * 5)).astype(np.float32)
            s = cv2.remap(o, self.X + dx * M['leaves'], self.Y + dy * M['leaves'], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT); o = s
        if 'fire' in M:                                                                 # flames lick upward and flicker: the picture's own flames are bent by heat that rises through them
            m = M['fire']; v = 70 * u; up = lambda n, k: cv2.remap(n, self.X * k, (self.Y * k + v * t * k) % h, cv2.INTER_LINEAR)
            a1, a2 = up(self.n2, 1.), up(self.n1, 2.3); tall = np.clip(m * 1.6, 0, 1)
            dx = (5 * u * a1 + 2.5 * u * a2) * tall; dy = (7 * u * np.abs(a2) + 3 * u * a1) * tall
            s = cv2.remap(self.src['fire'], self.X + dx, self.Y + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
            fl = .9 + .07 * np.sin(t * 13.1) * np.sin(t * 7.3 + 1) + .05 * np.sin(t * 23.7 + 2); s = s * (fl + .12 * a1[..., None] * tall[..., None])
            o = o * (1 - m[..., None]) + s * m[..., None]
            if getattr(self, 'fire_at', None): o = o * (1 + .06 * (fl - .9) / .12 * self.glow)[..., None]
        if 'lights' in M:                                                               # lamps breathe a little; neon now and then stutters
            m = M['lights']; f = 1 + .06 * np.sin(t * 2.3 + self.n1 * 9) + .05 * np.sin(t * 17 + self.n2 * 11) * (np.sin(t * .9 + self.n1 * 7) > .92)
            o = o * (1 + (f - 1) * m)[..., None]
        return np.clip(o, 0, 255).astype(np.uint8)

class Weather:
    """Rain or snow falling in front of the camera, drawn on the finished frame (not on the picture, so it never sticks to walls)."""
    def __init__(self, w, h, rain, seed=1):
        self.w, self.h, self.rain, self.u = w, h, rain, w / 1920.; r = np.random.default_rng(seed); self.P = r.uniform(0, 1, (int((1500 if rain else 1100) * self.u * self.u) + 150, 3))

    def over(self, o, t):
        w, h, u = self.w, self.h, self.u; L = np.zeros((h, w), np.float32)
        for p in self.P:
            z = .3 + .7 * p[2]; sp = h * (1.6 if self.rain else .09) * z; x = (p[0] * w + (-t * .08 * sp if self.rain else np.sin(t * .8 + p[1] * 20) * 14 * u * z)) % w; y = (p[1] * h + t * sp) % h
            if self.rain: cv2.line(L, (int(x), int(y)), (int(x - 3 * u * z), int(y - 26 * u * z)), .35 * z, max(1, int(u * z)), cv2.LINE_AA)
            else: cv2.circle(L, (int(x), int(y)), max(1, int(3 * u * z)), .9 * z, -1, cv2.LINE_AA)
        L = cv2.GaussianBlur(L, (3, 3), 0); return np.clip(o + (235 - o.astype(np.float32)) * L[..., None], 0, 255).astype(np.uint8)


def compose(uv, front, back):
    """uv: the world drawn as 'where on the picture' (16-bit BGRA from world3d.py with STUDIO3D_UVPASS=1, twice the film size);
    front, back: living pictures for the near layer and for what lies behind. -> film frame (BGR uint8, half the size of uv), coverage 0..1"""
    h, w = front.shape[:2]; u = uv[..., 2].astype(np.float32) / 65535 * w - .5; v = (1 - uv[..., 1].astype(np.float32) / 65535) * h - .5; a = uv[..., 3].astype(np.float32) / 65535
    f = cv2.remap(front, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE); b = cv2.remap(back, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    o = np.where((uv[..., 0] > 32768)[..., None], b, f).astype(np.float32) * a[..., None]
    H, W = uv.shape[0] // 2, uv.shape[1] // 2; return cv2.cvtColor(cv2.resize(o, (W, H), interpolation=cv2.INTER_AREA).clip(0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR), cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)


def flat_ground(w, shape):
    """Where the 3D world's surface lies flat (faces up), as a picture-sized 0..1 mask: the street, the pavement, a floor; not walls, doors or shutters."""
    V = np.asarray(w['verts'], np.float32); UV = np.asarray(w['uv']); gw = len(np.unique(UV[:, 0])); gh = len(V) // gw
    if gw * gh != len(V): return np.ones(shape, np.float32)
    P = V.reshape(gh, gw, 3); n = np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)); n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-9
    m = (np.abs(n[..., 2]) > .85).astype(np.uint8); m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(cv2.resize(m.astype(np.float32), (shape[1], shape[0]), interpolation=cv2.INTER_LINEAR), (9, 9), 0)


def for_world(w, kinds, seed=1):
    """Life for both layers of a 3D world, using masks stored with it (live_<kind>) where they exist, colour and depth otherwise."""
    pic = cv2.cvtColor(cv2.imdecode(np.frombuffer(w['picture'], np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB); M = {}
    have = {k[5:]: w[k] for k in w if str(k).startswith('live_')}
    M.update(find(pic, None, [k for k in kinds if k in ('fire', 'lights', 'sky') and k not in have]))
    M.update({k: cv2.resize(v.astype(np.float32), (pic.shape[1], pic.shape[0])) for k, v in have.items() if k in kinds})
    if 'street' in M and 'verts' in w and 'uv' in w: M['street'] = M['street'] * flat_ground(w, pic.shape[:2])    # a wet street shimmers; the shop fronts beside it must not
    bk = cv2.cvtColor(cv2.imdecode(np.frombuffer(w['back_picture'], np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2RGB) if 'back_picture' in w else pic
    return Life(pic, M, seed), Life(bk, M, seed)
