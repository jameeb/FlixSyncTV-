"""CreatorOne character animator: draws 2D animated characters that act the shot. CPU only, own code, no model, no download.

A drop-in generator, so it runs through the same planning, takes, continuity, joining and export as any other shot. Use it for a
whole project (CREATORONE_RUNTIME_GENERATOR=character) or for single shots (shot["engine"] = "character").
It follows the shot packet's "performance" on the sound's own clock:
  mouth    the timed mouth shapes of each line; every closed-lips sound is closed on at least one drawn frame, at any frame rate
  emotion  brows, eyelids, mouth corners, held for the time the packet gives, eased in and out, scaled by intensity
  gaze     iris and head turn (camera, left, right, up, down, partner = the other character)
  gesture  arms (explain, point, reach, recoil, clutch), eased in with the line
Left and right are the viewer's. Looks: bible character "rig" = {"skin", "hair", "outfit", "eyes": "#rrggbb", "hair_style": "short|long|bald"};
missing colours are derived from the character's id and stay the same in every shot. Background: environment "plate" (a picture inside
the project) or a plain backdrop. shot["framing"]: close, medium (default) or wide.
This is cartoon animation. It is not lip-sync for photographed or photoreal faces.
"""
import colorsys
import hashlib
import subprocess

import cv2
import numpy as np

from . import media

#         open  width round teeth tongue
MOUTH = {'A': (0.0, .92, 0, 0, 0), 'B': (.30, 1.0, 0, 1, 0), 'C': (.42, .95, 0, .5, 0), 'D': (.92, .95, .1, .3, .3), 'E': (.55, .68, .7, 0, 0),
         'F': (.26, .42, 1, 0, 0), 'G': (.26, .85, 0, 1, 0), 'H': (.42, .88, 0, .4, 1), 'X': (0.0, .88, 0, 0, 0)}
#           inner brow, outer brow (up +), eye open, corners (up +), jaw
EMOTION = {'neutral': (0, 0, 1, .1, 0), 'calm': (.1, .05, .85, .2, 0), 'happy': (.25, .3, .8, 1, .05), 'worried': (.8, -.25, 1.05, -.45, 0),
           'scared': (1, .5, 1.35, -.6, .12), 'shock': (1.1, 1.1, 1.5, -.1, .35), 'angry': (-1, .45, .75, -.6, 0), 'sad': (.9, -.5, .65, -.9, 0),
           'sly': (-.35, .7, .6, .65, 0)}
GAZE = {'camera': (0, 0), 'left': (-1, 0), 'right': (1, 0), 'up': (0, -1), 'down': (0, 1)}
# hand positions (x outward from the middle, y down from the shoulders, in head heights): resting side, acting side
REST = ((.95, 1.75), (.95, 1.75))
GESTURE = {'none': REST, 'explain': ((1.05, .75), (1.05, .75)), 'point': (REST[0], (1.5, -.1)), 'reach': ((.55, .55), (.95, .35)),
           'recoil': ((.62, .02), (.62, .02)), 'clutch': ((.12, .55), (.22, .62))}
SH = 4                          # sub-pixel bits for smooth drawing


def _hex(v, fallback):
    try:
        v = str(v).lstrip('#')
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4)) if len(v) == 6 else fallback
    except ValueError:
        return fallback


def look(cid, c):
    h = hashlib.sha256(str(cid).encode()).digest()
    pick = lambda opts, k: opts[h[k] % len(opts)]
    rig, costume = c.get('rig') or {}, c.get('costume') or {}
    hsv = tuple(int(255 * x) for x in colorsys.hsv_to_rgb(h[3] / 255, .55, .62))
    return {'skin': _hex(rig.get('skin'), pick(((244, 208, 178), (224, 172, 132), (178, 122, 84), (122, 80, 56)), 0)),
            'hair': _hex(rig.get('hair'), pick(((38, 30, 30), (92, 58, 36), (168, 120, 60), (70, 70, 84)), 1)),
            'eyes': _hex(rig.get('eyes'), pick(((70, 44, 28), (50, 92, 120), (60, 104, 66)), 2)),
            'outfit': _hex(costume.get('color') or rig.get('outfit'), hsv), 'hair_style': rig.get('hair_style') or pick(('short', 'long'), 4)}


def _ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def _hold(t, a, b, fade=.25):
    """0..1: rises just after a, falls just before b."""
    fade = min(fade, max((b - a) / 2, 1e-3))
    return min(_ease((t - a) / fade), _ease((b - t) / fade)) if a <= t <= b else 0.0


def mouth_track(cues, frames, fps):
    """Mouth parameters per drawn frame. Shapes flow into each other, but a closed-lips sound always gets its own shut frame."""
    fine = 8                                           # samples per frame
    n = frames * fine
    y = np.tile(np.array(MOUTH['X'], np.float32), (n, 1))
    for c in cues:
        a, b = int(round(c['start'] * fps * fine)), int(round(c['end'] * fps * fine))
        y[max(a, 0):max(b, 0)] = MOUTH[c['value']]
    k = max(1, int(.05 * fps * fine)) | 1
    pad = np.pad(y, ((k // 2, k // 2), (0, 0)), mode='edge')
    cs = np.cumsum(np.vstack([np.zeros((1, y.shape[1])), pad]), 0)
    soft = (cs[k:] - cs[:-k]) / k
    out = soft[fine // 2::fine][:frames].copy()        # what the camera sees in the middle of each frame
    shut = np.zeros(frames, bool)
    for c in cues:
        if c['value'] == 'A' and c['end'] > c['start']:
            i = int((c['start'] + c['end']) / 2 * fps)
            for j in range(int(np.ceil(c['start'] * fps - .5)), int(np.floor(c['end'] * fps - .5)) + 1):
                if 0 <= j < frames:
                    shut[j] = True
            if 0 <= i < frames:
                shut[i] = True
    out[shut, 0] = 0
    return out, shut


def pose(perf, frames, fps, seed, partner):
    """Everything that moves, per frame, for one character."""
    perf = perf or {}
    m, shut = mouth_track(perf.get('mouth') or [], frames, fps)
    a = perf.get('acting') or {}
    a0, a1 = a.get('start', 0.0), a.get('end', frames / fps)
    emo, k = np.array(EMOTION.get(a.get('emotion'), EMOTION['neutral'])), float(a.get('intensity', .5))
    base = np.array(EMOTION['neutral'])
    gz = np.array(GAZE.get(a.get('gaze'), (partner, 0) if a.get('gaze') == 'partner' else (0, 0)), float)
    ges = GESTURE.get(a.get('gesture'), REST)
    rng = np.random.default_rng(seed)
    blinks, t = [], float(rng.uniform(.6, 2.2))
    while t < frames / fps:
        blinks.append(t)
        t += float(rng.uniform(2.0, 4.5))
    out = []
    for i in range(frames):
        t = (i + .5) / fps
        w = _hold(t, a0, a1)
        g = _hold(t, a0 + .05, a1, .35)
        face = base + (emo - base) * w * (.35 + .65 * k)
        lid = 1 - max([max(0.0, 1 - abs(t - b) / max(.09, .55 / fps)) for b in blinks] or [0])
        out.append({'mouth': m[i], 'shut': bool(shut[i]), 'face': face, 'lid': lid, 'gaze': gz * w, 'arms': [[(1 - g) * r + g * q for r, q in zip(R, Q)] for R, Q in zip(REST, ges)],
                    'lean': (-.10 if a.get('gesture') == 'recoil' else .04 if a.get('gesture') == 'reach' else 0) * g, 'point': g if a.get('gesture') == 'point' else 0,
                    'sway': .012 * np.sin(2 * np.pi * (t * .23 + (seed % 97) / 97)), 'nod': .012 * float(m[i][0])})
    return out


class _Pen:
    def __init__(self, img):
        self.img = img

    def _p(self, pts):
        return np.round(np.asarray(pts, float) * (1 << SH)).astype(np.int32)

    def poly(self, pts, col):
        cv2.fillPoly(self.img, [self._p(pts)], col, cv2.LINE_AA, SH)

    def line(self, pts, col, w):
        cv2.polylines(self.img, [self._p(pts)], False, col, max(1, int(round(w))), cv2.LINE_AA, SH)

    def oval(self, c, r, col, rot=0, a0=0, a1=360):
        t = np.radians(np.linspace(a0, a1, 48))
        x, y = r[0] * np.cos(t), r[1] * np.sin(t)
        s, k = np.sin(np.radians(rot)), np.cos(np.radians(rot))
        self.poly(np.stack([c[0] + x * k - y * s, c[1] + x * s + y * k], 1), col)


def _shade(c, k):
    return tuple(int(min(255, max(0, v * k))) for v in c)


def _limb(pen, a, b, w0, w1, col):
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    n = np.array([-d[1], d[0]]) / (np.hypot(*d) + 1e-6)
    pen.poly([a + n * w0, b + n * w1, b - n * w1, a - n * w0], col)
    pen.oval(a, (w0, w0), col)
    pen.oval(b, (w1, w1), col)


def draw(img, cx, top, h, L, p, act_side):
    """One character. cx, top: middle and top of the head. h: head height in pixels. act_side: which way the acting arm goes (-1 left, 1 right)."""
    pen, ink = _Pen(img), _shade(L['skin'], .32)
    cx += (p['lean'] * -act_side + p['sway']) * h
    gx, gy = p['gaze']
    top += p['nod'] * h
    neck = top + h * 1.0
    sh_y, sh_w = top + h * 1.32, h * .78
    # far things first: long hair, body, neck
    if L['hair_style'] == 'long':
        pen.oval((cx, top + h * .72), (h * .5, h * .74), _shade(L['hair'], .85))
    body = L['outfit']
    pen.poly([(cx - sh_w, sh_y + h * .12), (cx - sh_w * .55, sh_y - h * .1), (cx + sh_w * .55, sh_y - h * .1), (cx + sh_w, sh_y + h * .12), (cx + sh_w * .82, sh_y + h * 3), (cx - sh_w * .82, sh_y + h * 3)], body)
    pen.poly([(cx - h * .17, neck - h * .15), (cx + h * .17, neck - h * .15), (cx + h * .2, sh_y - h * .02), (cx, sh_y + h * .16), (cx - h * .2, sh_y - h * .02)], _shade(L['skin'], .86))
    # head
    hx, hy = cx + gx * h * .035, top + h * .52 + gy * h * .02
    for s in (-1, 1):
        pen.oval((cx + s * h * .37 - gx * h * .02, hy + h * .03), (h * .06, h * .09), _shade(L['skin'], .92))
    pen.oval((hx, hy + p['face'][4] * h * .05), (h * .37, h * .49), L['skin'])
    if L['hair_style'] != 'bald':
        t = np.radians(np.linspace(180, 360, 30))
        cap = np.stack([hx + h * .41 * np.cos(t), hy - h * .06 + h * .47 * np.sin(t)], 1)
        fringe = [(hx + h * .41, hy + h * .02), (hx + h * .3, hy - h * .2), (hx + h * .05, hy - h * .26), (hx - h * .2, hy - h * .2), (hx - h * .34, hy - h * .12), (hx - h * .41, hy + h * .02)]
        pen.poly(list(cap) + fringe, L['hair'])
    fx = hx + gx * h * .05
    inner, outer, eye, corner, jaw = p['face']
    ey = hy + h * .0 + gy * h * .015
    for s in (-1, 1):
        ex, lid = fx + s * h * .155, max(0.0, min(eye, 1.5) * p['lid'])
        if lid < .12:
            pen.line([(ex - h * .075, ey + h * .01), (ex, ey + h * .025), (ex + h * .075, ey + h * .01)], ink, h * .018)
        else:
            rx, ry = h * .078, h * .055 * lid
            pen.oval((ex, ey), (rx, ry), (252, 252, 250))
            ir = min(h * .042, ry * 1.05)
            c = (ex + gx * h * .034, ey + gy * h * .02)
            pen.oval(c, (min(ir, h * .042), ir), L['eyes'])
            pen.oval(c, (ir * .5, ir * .5), (16, 14, 16))
            pen.oval((c[0] - ir * .35, c[1] - ir * .35), (ir * .22, ir * .22), (255, 255, 255))
            t = np.radians(np.linspace(185, 355, 14))
            pen.line(np.stack([ex + rx * 1.04 * np.cos(t), ey + ry * 1.05 * np.sin(t)], 1), ink, h * .018)
        by = ey - h * .125 - max(0, eye - 1) * h * .04
        pen.line([(ex - s * h * .075, by - inner * h * .038), (ex, by - h * .016 - (inner + outer) * h * .015), (ex + s * h * .085, by - outer * h * .034 + h * .008)], _shade(L['hair'], .8) if L['hair_style'] != 'bald' else ink, h * .028)
    pen.line([(fx + gx * h * .02, ey + h * .06), (fx + h * .022 + gx * h * .03, ey + h * .15), (fx - h * .012 + gx * h * .02, ey + h * .162)], _shade(L['skin'], .7), h * .013)
    # mouth
    o, w, rnd, teeth, tongue = p['mouth']
    mx, my = fx + gx * h * .012, hy + h * .285 + jaw * h * .03
    if not p['shut'] and o < .05 and jaw > .08:
        o = jaw * .8                                  # a silent gasp
    half, gap, lift = h * .135 * w, h * .19 * o, corner * h * .036
    t = np.linspace(-1, 1, 21)
    arch = (1 - t ** 2) ** (.5 if rnd > .4 or o > .5 else .8)
    bend = -lift * (t ** 2) + lift * .3
    up = np.stack([mx + half * t, my + bend - gap * .42 * arch], 1)
    lo = np.stack([mx + half * t, my + bend + gap * .58 * arch], 1)
    lip = tuple(int(.55 * a + .45 * b) for a, b in zip(L['skin'], (170, 60, 66)))
    if o < .05:
        pen.line(up, _shade(lip, .62), h * .022)
        if p['shut']:                                  # pressed lips read as a closed P, B, M and not as a pause
            pen.line(up + [0, h * .02], lip, h * .02)
    else:
        pen.poly(np.vstack([up, lo[::-1]]), (74, 22, 30))
        if teeth > .2:
            deep = min(gap * (.75 if teeth > .8 else .42), h * .034)
            pen.poly(np.vstack([up[3:-3], (up[3:-3] + [0, deep])[::-1]]), (248, 246, 240))
        if tongue > .15 or o > .6:
            pen.oval((mx, my + bend[10] + gap * .42), (half * .5, gap * .16), (206, 98, 104))
        pen.line(np.vstack([up, lo[::-1], up[:1]]), lip, h * .022 + (h * .008 if rnd > .5 else 0))
    # arms last: hands can come in front of the chest
    for k, s in ((0, -act_side), (1, act_side)):
        ax, ay = p['arms'][k]
        sh, hand = np.array([cx + s * sh_w * .86, sh_y + h * .2]), np.array([cx + s * ax * h, sh_y + ay * h])
        d = hand - sh
        dist, seg = float(np.hypot(*d)), h * .84
        out = np.sqrt(max(0.0, seg ** 2 - (min(dist, 2 * seg) / 2) ** 2))
        n = np.array([-d[1], d[0]]) / (dist + 1e-6)
        hanging = dist > 1.35 * h and d[1] > .8 * dist
        n = n if (n[0] * s if hanging else n[1]) > 0 else -n            # a raised arm keeps its elbow low
        elbow = sh + d / 2 + n * out
        _limb(pen, sh, elbow, h * .15, h * .125, _shade(body, .9))
        _limb(pen, elbow, hand, h * .125, h * .095, _shade(body, .96))
        u = (hand - elbow) / (np.hypot(*(hand - elbow)) + 1e-6)
        palm = hand + u * h * .08
        pen.oval(palm, (h * .105, h * .1), L['skin'])
        v = np.array([-u[1], u[0]])
        pointing = p['point'] if k == 1 else 0
        for j, f in enumerate((-.06, -.02, .025, .065)):
            reach = (.24 if j == 0 else .1) * pointing + .17 * (1 - pointing)
            _limb(pen, palm + v * f * h, palm + v * f * h + u * h * reach, h * .026, h * .022, L['skin'])


def _backdrop(pk):
    W, H = pk['width'], pk['height']
    env, light = pk.get('environment') or {}, pk.get('lighting') or {}
    img = cv2.imread(env['plate'], cv2.IMREAD_COLOR) if env.get('plate') else None
    if img is not None:
        s = max(W / img.shape[1], H / img.shape[0])
        img = cv2.resize(img, (max(W, int(round(img.shape[1] * s))), max(H, int(round(img.shape[0] * s)))), interpolation=cv2.INTER_AREA)
        y, x = (img.shape[0] - H) // 2, (img.shape[1] - W) // 2
        img = cv2.GaussianBlur(cv2.cvtColor(img[y:y + H, x:x + W], cv2.COLOR_BGR2RGB), (0, 0), max(.5, H / 400))
    else:
        h = hashlib.sha256(str(env.get('id', 'none')).encode()).digest()
        a, b = (np.array([int(255 * v) for v in colorsys.hsv_to_rgb(h[0] / 255, .28, val)], np.float32) for val in (.80, .52))
        img = np.broadcast_to((a + (b - a) * np.linspace(0, 1, H, dtype=np.float32)[:, None])[:, None], (H, W, 3)).astype(np.uint8).copy()
    return img, 1 + float(light.get('brightness', 0)), float(light.get('warmth', 0))


def frames(pk):
    """Draw every frame of a shot packet as RGB."""
    W, H, n, fps = pk['width'], pk['height'], pk['frames'], pk['fps']
    back, bright, warm = _backdrop(pk)
    who = [c for c in pk.get('characters', {})][:4]
    h = H * {'close': .62, 'wide': .2}.get(pk.get('framing'), .36)
    h = min(h, W / max(len(who), 1) / 1.9)
    top = {'close': .12, 'wide': .3}.get(pk.get('framing'), .17) * H
    perf = pk.get('performance') or {}
    cast = []
    for i, c in enumerate(who):
        side = 0 if len(who) == 1 else (1 if i < len(who) / 2 else -1)              # which way the others are
        seed = int(hashlib.sha256((str(c) + str(pk.get('shot'))).encode()).hexdigest()[:8], 16)
        cast.append((W * (i + .5) / len(who) + (h * .1 if len(who) == 1 else 0), look(c, pk['characters'][c]), pose(perf.get(c), n, fps, seed, side or 1), side or 1))
    gain = np.array([bright * (1 + .12 * warm), bright, bright * (1 - .12 * warm)])
    lut = np.clip(np.arange(256)[:, None] * gain, 0, 255).astype(np.uint8)[:, None]
    for f in range(n):
        img = back.copy()
        for cx, L, p, side in cast:
            draw(img, cx, top, h, L, p[f], side)
        yield cv2.LUT(img, lut.reshape(1, 256, 3)) if bright != 1 or warm else img


class CharacterGenerator:
    name = 'character'

    def generate(self, packet, output):
        cmd = [media.FFMPEG, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (packet['width'], packet['height']), '-r', str(packet['fps']), '-i', '-',
               '-f', 'lavfi', '-i', 'anullsrc=r=%d:cl=stereo' % packet.get('sample_rate', 48000), '-t', '%.6f' % packet['seconds'], '-frames:v', str(packet['frames']), '-c:v', 'libx264',
               '-preset', 'veryfast', '-crf', '16', '-g', str(packet['fps'] * 2), '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
               '-c:a', 'aac', '-b:a', '128k', output]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            for img in frames(packet):
                p.stdin.write(img.tobytes())
        except BrokenPipeError:
            pass
        err = p.communicate()[1]
        if p.returncode != 0:
            raise RuntimeError('character animator could not write the shot: %s' % err[-400:].decode(errors='replace'))
        return {}
