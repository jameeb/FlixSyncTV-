"""Draws people (person.py) inside a 3D world made from a picture (world.py), with the world's own camera move:
python actors3d.py <world.npz> <move> <frames> <out> <wide> <samples> <first> <cast.json>
Writes actor_####.png: the actors on a clear background, their shadows on the world as see-through dark, and the world hiding them where it stands in front.
Laid over the world's own frames (world3d.py, with or without life), that is the finished picture.

The world's surfaces do three jobs here: seen by the camera they only catch shadows and hide what is behind them; unseen, they glow with the picture so the actors are lit
by the place they stand in; the sky colour comes from the picture's top. A sun gives the shadows. Sizes: the camera is taken to stand at eye height (1.6 m unless the cast says),
which sets how many world units make a metre."""
import sys, os, json, math, tempfile
if os.environ.get('BPY_DIR'): sys.path.insert(0, os.environ['BPY_DIR'])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np
from mathutils import Matrix, Vector
import world as W
import person as Pn


def _mat(name, base, rough=.5, sheen=0., sss=0., bump=0., scale=200., spec=.5, tint=False):
    M = bpy.data.materials.new(name); M.use_nodes = True; T = M.node_tree; b = T.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = tuple(base) + (1,); b.inputs['Roughness'].default_value = rough
    if 'Sheen Weight' in b.inputs: b.inputs['Sheen Weight'].default_value = sheen
    if sss and 'Subsurface Weight' in b.inputs: b.inputs['Subsurface Weight'].default_value = sss; b.inputs['Subsurface Radius'].default_value = (.010, .004, .0025)
    if 'Specular IOR Level' in b.inputs: b.inputs['Specular IOR Level'].default_value = spec
    if bump:                                                                             # cloth weave and wrinkles, skin pores: fine bumps, and a little colour variation
        n = T.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = 8; bp = T.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump
        T.links.new(n.outputs['Fac'], bp.inputs['Height']); T.links.new(bp.outputs['Normal'], b.inputs['Normal'])
        n2 = T.nodes.new('ShaderNodeTexNoise'); n2.inputs['Scale'].default_value = 6; mx = T.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.inputs['Factor'].default_value = .12
        mx.inputs[6].default_value = tuple(base) + (1,); mx.inputs[7].default_value = tuple(np.clip(np.array(base) * .75, 0, 1)) + (1,); T.links.new(n2.outputs['Fac'], mx.inputs['Factor'])
        if tint:
            at = T.nodes.new('ShaderNodeAttribute'); at.attribute_name = 'tint'; mu = T.nodes.new('ShaderNodeMix'); mu.data_type = 'RGBA'; mu.blend_type = 'MULTIPLY'; mu.inputs['Factor'].default_value = 1.
            T.links.new(mx.outputs[2], mu.inputs[6]); T.links.new(at.outputs['Color'], mu.inputs[7]); T.links.new(mu.outputs[2], b.inputs['Base Color'])
        else: T.links.new(mx.outputs[2], b.inputs['Base Color'])
    return M


def _eye_openings(p):
    """The faces of the skin across each eye, in an almond shape: the body is made with its eyelids shut over the eyes. -> mask over faces"""
    v = p.rest; c = v[p.f].mean(1); out = np.zeros(len(p.f), bool)
    for side in ('L', 'R'):
        if f'eye.{side}' not in p.L: continue
        e = p.rest_bones[p.L.index(f'eye.{side}'), :3, 3]; d = c - e; hw, hh = .0125, .0048
        out |= (d[:, 1] < -.006) & (d[:, 1] > -.03) & (np.abs(d[:, 0]) < hw) & (np.abs(d[:, 2] + .0005) < hh * np.clip(1 - (d[:, 0] / hw) ** 2, 0, 1) ** .5)
    return out


def _face_tint(p, sel):
    """A face needs more than one skin colour: redder lips and darker eyelids (MakeHuman's own CC0 masks on the body's UV map), and brows in the hair's colour."""
    import cv2, anny
    base = os.path.join(os.path.dirname(anny.__file__), 'data', 'mpfb2', 'textures'); uv = p.uv[p.fuv[sel]].reshape(-1, 2); t = np.ones((len(uv), 3))
    for name, col in (('lips', (.80, .52, .52)), ('eyelids', (.86, .80, .80))):
        m = cv2.imread(os.path.join(base, f'mpfb_{name}.jpg'), cv2.IMREAD_GRAYSCALE)
        if m is None: continue
        m = cv2.GaussianBlur(m, (0, 0), 6).astype(np.float32) / 255; h, w = m.shape; x = np.clip((uv[:, 0] * (w - 1)).astype(int), 0, w - 1); y = np.clip(((1 - uv[:, 1]) * (h - 1)).astype(int), 0, h - 1)
        k = m[y, x][:, None]; t = t * (1 - k) + t * np.array(col) * k
    v = p.rest; L = p.L; corner = p.f[sel].ravel()
    for side in ('L', 'R'):
        if f'eye.{side}' not in L: continue
        e = p.rest_bones[L.index(f'eye.{side}'), :3, 3]; d = v[corner] - e
        brow = (d[:, 2] > .010) & (d[:, 2] < .026) & (np.abs(d[:, 0]) < .028) & (d[:, 1] < .006)
        hair = .25 + .55 * (1 - float(p.look['hair'] if np.isscalar(p.look['hair']) else .8)); t[brow] *= np.array([hair, hair * .85, hair * .75])
    if p.look.get('hair_length', 0) > 0 and len(getattr(p, 'scalp', [])):                # under the hair the scalp is the hair's colour, so no pale skin shows through as a bald patch
        sw = np.zeros(len(v)); sw[p.scalp] = 1.; F_ = p.f
        for _ in range(3):                                                              # a soft hairline, not the mesh's stair steps
            fm = sw[F_].mean(1); acc = np.zeros(len(v)); cnt = np.zeros(len(v)); np.add.at(acc, F_.ravel(), np.repeat(fm, 3)); np.add.at(cnt, F_.ravel(), 1); sw = np.where(cnt > 0, acc / np.maximum(cnt, 1), sw)
        kk = np.clip(sw[corner] * 1.6 - .3, 0, 1)[:, None]; h = .6 * (.25 + .55 * (1 - float(p.look['hair'] if np.isscalar(p.look['hair']) else .8)))
        t = t * (1 - kk) + t * np.array([h, h * .8, h * .65]) * kk
    return t


def _smooth(v, f, n_iter=6, lam=.5):
    """Cloth hangs over the body, it does not follow every muscle: a few rounds of averaging each point with its neighbours."""
    nb = [[] for _ in range(len(v))]
    for a, b, c in f: nb[a] += (b, c); nb[b] += (a, c); nb[c] += (a, b)
    idx = np.concatenate([np.array(x, int) for x in nb]); own = np.concatenate([[i] * len(x) for i, x in enumerate(nb)]).astype(int); cnt = np.bincount(own, minlength=len(v)).clip(1)
    for _ in range(n_iter):
        m = np.zeros_like(v); np.add.at(m, own, v[idx]); v = v + lam * (m / cnt[:, None] - v)
    return v


class Dressed:
    """One person as Blender objects: skin, shirt, trousers, shoes (each a shell over the body), eyes, hair."""
    def __init__(s, p, k, C):
        s.p, s.k = p, k; L = p.look; f = p.f; r = p.face_region
        s.parts = {}
        for name, base, kw, off in (('skin', L['skin'], dict(rough=.45, sss=.25, bump=.04, scale=900, spec=.4, tint=True), 0.), ('shirt', L['shirt'], dict(rough=.85, sheen=.6, bump=.25, scale=400), .016),
                                    ('trousers', L['trousers'], dict(rough=.8, sheen=.3, bump=.3, scale=500), .011), ('shoes', L['shoes'], dict(rough=.35, spec=.7, bump=.05, scale=300), .012)):
            g = p.garment.get(name); sel = np.where(g[f].all(1))[0] if g is not None else np.arange(len(f))   # the skin is the whole body; clothes are shells over it
            if name == 'skin': sel = sel[~_eye_openings(p)[sel]]                         # the eyelids part, so the eyes show
            if not len(sel): continue
            used = np.unique(f[sel]); remap = -np.ones(len(p.rest), int); remap[used] = np.arange(len(used)); ff = remap[f[sel]]
            me = bpy.data.meshes.new(name); me.from_pydata((p.rest[used] * k).tolist(), [], ff.tolist()); me.polygons.foreach_set('use_smooth', [True] * len(ff))
            if name == 'skin':
                uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', p.uv[p.fuv[sel]].astype(np.float32).ravel())
                tint = _face_tint(p, sel); a_ = me.color_attributes.new('tint', 'FLOAT_COLOR', 'CORNER'); a_.data.foreach_set('color', np.c_[tint, np.ones(len(tint))].astype(np.float32).ravel())
            o = bpy.data.objects.new(f'{name}', me); C.objects.link(o); me.materials.append(_mat(name, base, **kw)); s.parts[name] = (o, used, ff, off)
        s.eyes = []
        for side in ('L', 'R'):                                                         # eyes: a white ball with a dark iris, carried by the head
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.0115 * k, segments=24, ring_count=12); e = bpy.context.object; e.data.materials.append(_mat('eye', (.85, .84, .80), rough=.15, spec=1.))
            bpy.ops.mesh.primitive_uv_sphere_add(radius=.0062 * k, segments=16, ring_count=8); ir = bpy.context.object; ir.data.materials.append(_mat('iris', (.07, .045, .03), rough=.1, spec=1.))
            for ob in (e, ir):
                for c_ in list(ob.users_collection): c_.objects.unlink(ob)
                C.objects.link(ob)
            s.eyes.append((side, e, ir))
        s.hair_obj = s._hair(C)

    def _hair(s, C):
        p, k = s.p, s.k; L = p.look; v = p.rest; f = p.f; sc = np.zeros(len(v), bool); sc[p.scalp] = True; fs = f[sc[f].all(1)]
        if not len(fs) or L.get('hair_length', 0) <= 0: return None
        rng = np.random.default_rng(L.get('seed', 1)); ar = np.linalg.norm(np.cross(v[fs[:, 1]] - v[fs[:, 0]], v[fs[:, 2]] - v[fs[:, 0]]), axis=1); N = Pn.normals(v, f)
        def roots(n):
            i = rng.choice(len(fs), n, p=ar / ar.sum()); b = rng.dirichlet((1, 1, 1), n); P = (v[fs[i]] * b[:, :, None]).sum(1); Nr = (N[fs[i]] * b[:, :, None]).sum(1); return P, Nr / np.linalg.norm(Nr, axis=1, keepdims=True)
        sv = v[p.scalp]; c = sv.mean(0) - np.array([0, 0, .02]); r = float(np.percentile(np.linalg.norm(sv - c, axis=1), 70)); crown = c + np.array([0, -.30, .02])                 # hair is combed back from the face, then falls behind and beside it
        ln = float(L['hair_length']); seg = 6 if ln < .09 else 10
        def grow(P0, Nr, lens):                                                         # away from the crown over the skull, then down as the hair gets longer; never inside the head
            pts = [P0 + Nr * .002]; p_ = pts[0].copy()
            for j in range(1, seg):
                t = j / (seg - 1); away = p_ - crown; away -= Nr * np.sum(away * Nr, 1)[:, None]; away /= np.linalg.norm(away, axis=1, keepdims=True) + 1e-9
                g = np.clip(t * (.25 + 4. * ln), 0, .95); d = away * (1 - g) + np.array([0, .25, -1.]) * g; d /= np.linalg.norm(d, axis=1, keepdims=True)
                p_ = p_ + d * (lens / (seg - 1))[:, None]; q = p_ - c; dist = np.linalg.norm(q, axis=1); lift = r + .004 + .004 * t
                p_ = np.where((dist < lift)[:, None], c + q / dist[:, None] * lift, p_); pts.append(p_.copy())
            return np.stack(pts, 1)
        G0, Gn = roots(500); G = grow(G0, Gn, ln * rng.uniform(.85, 1.1, 500))       # guides: hair falls in locks
        n = 42000; P0, Nr = roots(n); g = np.argmin(((P0[:, None] - G0[None]) ** 2).sum(-1), 1); tt = np.linspace(0, 1, seg)[None, :, None]
        pts = G[g] + (P0 - G0[g])[:, None] * (1 - .75 * tt) + rng.normal(0, .0015, (n, 1, 3)) * tt
        pts = [pts[:, j] for j in range(seg)]
        s.hair_rest = np.stack(pts, 1)
        hc = bpy.data.hair_curves.new('hair'); hc.add_curves([seg] * n); hc.position_data.foreach_set('vector', (s.hair_rest * k).reshape(-1).astype(np.float32))
        R = hc.attributes['radius'] if 'radius' in hc.attributes else hc.attributes.new('radius', 'FLOAT', 'POINT'); R.data.foreach_set('value', np.tile(np.linspace(.00055, .00018, seg) * k, n).astype(np.float32))
        M = bpy.data.materials.new('hair'); M.use_nodes = True; T = M.node_tree; T.nodes.clear(); out = T.nodes.new('ShaderNodeOutputMaterial'); hbsdf = T.nodes.new('ShaderNodeBsdfHairPrincipled')
        hbsdf.parametrization = 'MELANIN'; mel = L['hair'] if np.isscalar(L['hair']) else float(np.clip(1 - np.mean(L['hair']) * 3, .05, 1)); hbsdf.inputs['Melanin'].default_value = mel
        hbsdf.inputs['Melanin Redness'].default_value = float(L.get('hair_red', .45)); hbsdf.inputs['Roughness'].default_value = .4; T.links.new(hbsdf.outputs[0], out.inputs[0]); hc.materials.append(M)
        o = bpy.data.objects.new('hair', hc); C.objects.link(o); return o

    def set(s, fr):
        """Put the body of one frame (person.walk / walk_path output, metres) into the world (world units)."""
        p, k = s.p, s.k; v = fr['v']; B = fr['B']; N = Pn.normals(v, p.f)
        zg = s.ground(B[0, :3, 3] * k) if getattr(s, 'ground', None) else 0.; s.z = zg if getattr(s, 'z', None) is None else .85 * s.z + .15 * zg   # stand on the ground's own height, eased
        for name, (o, used, ff, off) in s.parts.items():
            x = v[used]
            if off:
                n = N[used]; y = _smooth(x, ff, 12 if name == 'shoes' else 5, .5) + n * off; d = np.sum((y - x) * n, 1); y = y + n * np.clip(off * .6 - d, 0, None)[:, None]   # never closer to the skin than 60 % of the cloth's thickness
                x = y
            o.data.vertices.foreach_set('co', (x * k + np.array([0, 0, s.z])).ravel().astype(np.float32)); o.data.update()
        H = B[p.L.index('head')] @ np.linalg.inv(p.rest_bones[p.L.index('head')]); H[:3, 3] *= k; H[2, 3] += s.z                  # the head's move since rest, in world units (the hair was made at rest)
        for side, e, ir in s.eyes:
            j = p.L.index(f'eye.{side}'); c = B[j, :3, 3]; fwd = B[j, :3, :3] @ np.array([0, 0, 1.]); hd = B[p.L.index('head'), :3, :3] @ np.array([0, -1., 0])
            fwd = hd / np.linalg.norm(hd); e.location = Vector((c + fwd * .004) * k + np.array([0, 0, s.z])); ir.location = Vector((c + fwd * .0102) * k + np.array([0, 0, s.z]))
        if s.hair_obj is not None:
            s.hair_obj.matrix_world = Matrix(H.tolist())


class Beast:
    """The tiger (render3d.Tiger: our own body, skeleton and fur) walking inside a world. Its own scene gives the body at each moment; here it is set down on the
    world's ground and carried along a path by as much as its own stride moves it."""
    def __init__(s, k, C, path, act='stalk', hairs=120000, s0=0.):
        import render3d, acts
        s.k, s.path, s.act, s.s0, s.acts = k, path, act, s0, acts; before = set(bpy.data.objects)
        render3d.ride = lambda shot, t: (lambda c, X, y, cam: (c, 0., y, cam))(*acts.act(shot, t))     # the body stays in place; the path carries it
        s.T = render3d.Tiger(hairs); s.objs = [o for o in bpy.data.objects if o not in before]
        s.root = bpy.data.objects.new('tiger', None); C.objects.link(s.root)
        for o in s.objs:
            for c_ in list(o.users_collection): c_.objects.unlink(o)
            C.objects.link(o)
            if o.parent is None: o.parent = s.root
        s.pts = None

    def set(s, f):
        s.T.set(s.act, f); X = s.acts.act(s.act, f / 24)[1]; q, h = s.path(s.s0 + X); c, sn = np.cos(h), np.sin(h)
        zg = s.ground(np.array([q[0], q[1]]) * s.k) if getattr(s, 'ground', None) else 0.; s.z = zg if getattr(s, 'z', None) is None else .85 * s.z + .15 * zg
        M = np.array([[c * s.k, -sn * s.k, 0, q[0] * s.k], [sn * s.k, c * s.k, 0, q[1] * s.k], [0, 0, s.k, s.z], [0, 0, 0, 1.]]); s.root.matrix_world = Matrix(M.tolist())
        v = np.array([x.co[:] for x in s.T.me.vertices])[::40]; s.pts = v @ M[:3, :3].T + M[:3, 3]; return X


def acting(w, cast, planned, paths, seconds, fps):
    """The plans of the people who have one, worked out in this world (behave.play). Places in a plan:
    [u, v]: inside that person's own walk area (u -1 left .. 1 right, v -1 near .. 1 far), which is ground that is really there and in view all through the shot;
    "anchor:<name>": the spot in that area nearest a thing found in the picture (the fireplace, the sofa, the shore); "camera"; a person's number; "tiger".
    -> {cast index: (person, frames)}"""
    import behave
    k = paths[planned[0]][0]; cam = np.asarray(w['cam_loc'], float)[:2] / k
    def oval(j): return cast[j]['_oval']
    def place_of(j, q):
        D, y0, rx, ry = oval(j)
        if isinstance(q, str) and q.startswith('anchor:') and 'anchor_' + q[7:] in w:
            A = np.asarray(w['anchor_' + q[7:]], float)[:2] / k; d = A - np.array([D, y0]); e = np.hypot(d[0] / rx, d[1] / ry)
            return (np.array([D, y0]) + d / max(e, 1.) * .85).tolist()                    # as close to it as the walk area allows
        if isinstance(q, str) and q.startswith('anchor:'): return [D + .6 * rx, y0]        # the thing wasn't found in the picture: the far middle of the walk area
        if isinstance(q, (list, tuple)) and len(q) == 2: return [D + float(q[1]) * rx, y0 - float(q[0]) * ry]   # +y is to the camera's left
        raise ValueError(f'unknown place {q}')
    def look_of(j, q):
        if q is None: return None
        if q == 'camera': return cam.tolist()
        if isinstance(q, int): return list(cast[q].get('_now', oval(q)[:2]))
        if q == 'tiger' and 'tiger' in movers: return movers['tiger']                   # follows it as it walks
        if q == 'tiger':
            t = [i for i, c in enumerate(cast) if c.get('kind') == 'tiger']; return list(oval(t[0])[:2]) if t else None
        if isinstance(q, str) and q.startswith('anchor:') and 'anchor_' + q[7:] in w: return (np.asarray(w['anchor_' + q[7:]], float)[:2] / k).tolist()
        return place_of(j, q)
    movers = {}
    for t_, c_ in enumerate(cast):                                                     # the tiger walks its own path: where it is at any moment, for people who watch it
        if c_.get('kind') == 'tiger':
            import acts; pth = paths[t_][1]; s0 = c_.get('start', 0.) * pth.length; act_ = c_.get('act', 'stalk')
            movers['tiger'] = lambda t, pth=pth, s0=s0, act_=act_: np.asarray(pth(s0 + acts.act(act_, t)[1])[0], float)[:2]; break
    plans, starts, heads, people = [], [], [], []
    for j in planned:
        c = cast[j]; pl = []
        for st in c['plan']:
            st = list(st)
            if st[0] == 'walk_to': st[1] = place_of(j, st[1])
            if st[0] == 'face': st[1] = look_of(j, st[1])
            if st[0] == 'with': st[1] = planned.index(int(st[1]))
            if st[0] == 'watch' and not (isinstance(st[1], str) and st[1] == 'tiger'): st[1] = planned.index(int(st[1])) if isinstance(st[1], int) else look_of(j, st[1])
            if st[0] == 'do' and len(st) > 3: st[3] = look_of(j, st[3])
            if st[0] in behave.LIB and len(st) > 2: st[2] = look_of(j, st[2])
            pl.append(st)
        plans.append(pl); starts.append(place_of(j, c.get('start_at', [0, 0]))); s0 = np.array(starts[-1])
        heads.append(float(np.arctan2(*(cam - s0)[::-1])) + float(c.get('start_turn', 1.57)))       # by default they start side-on to the camera
        people.append(Pn.Person(c.get('look')))
    def keeper(j):
        D, y0, rx, ry = oval(j)
        def keep(q):
            d = np.asarray(q, float) - np.array([D, y0]); e = np.hypot(d[0] / rx, d[1] / ry); return (np.array([D, y0]) + d / max(e / 1.3, 1.)).tolist()
        return keep
    F = behave.play(people, plans, seconds, fps, starts, heads, movers=movers, keep=[keeper(j) for j in planned], camera=cam.tolist())
    return {j: (people[i], F[i]) for i, j in enumerate(planned)}


def place(w, cast, keep_out=(), move='drift'):
    """Where a walker goes in this world: an oval (or a line across) at the distance where a grown-up is about a third of the frame tall (the tiger by its length),
    fitted to the ground that is really there (world.lane): not on water, not behind the sofa, not off the edge of the frame, clear of the others' lanes.
    -> k (world units per metre), the path (metres), and the lane it took (D, half depth) in world units."""
    hf = float(w['hfov']); vf = 2 * math.atan(math.tan(hf / 2) * 9 / 16); k = float(w['cam_loc'][2]) / float(cast.get('eye', 1.6))   # world units per metre
    frac = float(cast.get('size', .34)); D = (1.75 / (frac * 2 * math.tan(vf / 2)) if cast.get('kind', 'person') == 'person' else 2.6 / (frac * 2 * math.tan(hf / 2))) * k
    G = w['ground']; near = w.get('anchor_' + str(cast.get('near', ''))) if cast.get('near') else None
    if near is not None: D = float(np.asarray(near)[0]) - .25 * D * .22 * 4                # beside the thing their plan is about (the fireplace, the shore), a step in front of it
    if len(G) > 200: D = float(np.clip(D, np.percentile(G[:, 0], 5), np.percentile(G[:, 0], 90)))   # the size asked for, unless the ground isn't there
    wide = D * math.tan(hf / 2); y0 = float(cast.get('side', 0.)) * wide if near is None else float(np.clip(np.asarray(near)[1], -.6 * wide, .6 * wide)); line = cast.get('path', 'loop') != 'loop'
    D, y0, rx, ry, on = W.lane(w, D, y0, (.1 if cast.get('kind') == 'tiger' else .22) * D, (.7 if line else .42) * wide, k, 'line' if line else 'loop', keep_out, (1.6 * k if cast.get('kind') == 'tiger' else 0.), move, (1.1 if cast.get('kind') == 'tiger' else 1.85) * k)
    cast['_lane'] = dict(D=round(D / k, 2), side=round(y0 / k, 2), on_ground=round(on, 2)); cast['_oval'] = (D / k, y0 / k, rx / k, ry / k)   # metres
    room = (1.6 if cast.get('kind') == 'tiger' else .8) * k                               # a tiger is long: more room around its walk
    if line: return k, Pn.line((D / k, (y0 + ry) / k), (D / k, (y0 - ry) / k)), (D, y0, room, ry + room)
    return k, Pn.loop((D / k, y0 / k), rx / k, ry / k), (D, y0, rx + room, ry + room)


def border(cam, pts):
    """Only the part of the frame where the people (and their shadows) are is drawn: everything else stays clear, which is the same picture far sooner."""
    from bpy_extras.object_utils import world_to_camera_view
    S = bpy.context.scene; P = np.concatenate(pts); q = np.array([world_to_camera_view(S, cam, Vector(x))[:2] for x in P])
    if not len(q): S.render.use_border = False; return
    x0, y0 = q.min(0); x1, y1 = q.max(0); wd, ht = x1 - x0, y1 - y0
    S.render.use_border = True; S.render.use_crop_to_border = False
    b = [np.clip(x0 - .6 * wd - .02, 0, 1), np.clip(x1 + .6 * wd + .02, 0, 1), np.clip(y0 - .25 * ht - .02, 0, 1), np.clip(y1 + .05 * ht + .02, 0, 1)]
    for lo, hi in ((0, 1), (2, 3)):                                                     # never a border too small to draw (the people out of view, or nearly): at least a tenth of the frame
        if b[hi] - b[lo] < .1: c_ = float(np.clip((b[lo] + b[hi]) / 2, .05, .95)); b[lo], b[hi] = c_ - .05, c_ + .05
    S.render.border_min_x, S.render.border_max_x, S.render.border_min_y, S.render.border_max_y = (float(x) for x in b)


def stage(w, wide, samples):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection
    f = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False); f.write(w['picture']); f.close(); img = bpy.data.images.load(f.name)
    V, F = w['verts'].astype(float), w['faces']; cols = {}
    for name in ('set', 'glow', 'actors'): cols[name] = bpy.data.collections.new(name); C.children.link(cols[name])
    for name in ('catch', 'glow'):                                                       # seen: catches shadows and hides; unseen: lights the actors with the picture
        me = bpy.data.meshes.new(name); me.from_pydata(V.tolist(), [], F.tolist()); uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', w['uv'][F.ravel()].astype(np.float32).ravel())
        o = bpy.data.objects.new(name, me); cols['set' if name == 'catch' else 'glow'].objects.link(o)
        if name == 'catch':
            o.is_shadow_catcher = True; o.visible_diffuse = o.visible_glossy = o.visible_transmission = o.visible_volume_scatter = False; me.materials.append(_mat('ground', (.5, .5, .5), rough=.9))
        else:
            o.visible_camera = o.visible_shadow = False; M = bpy.data.materials.new('glow'); M.use_nodes = True; T = M.node_tree; T.nodes.clear(); out = T.nodes.new('ShaderNodeOutputMaterial'); em = T.nodes.new('ShaderNodeEmission')
            tx = T.nodes.new('ShaderNodeTexImage'); tx.image = img; T.links.new(tx.outputs[0], em.inputs[0]); em.inputs['Strength'].default_value = 1.; T.links.new(em.outputs[0], out.inputs[0]); me.materials.append(M)
    import cv2
    pic = cv2.imdecode(np.frombuffer(w['picture'], np.uint8), cv2.IMREAD_COLOR)[..., ::-1] / 255.; sky = pic[: pic.shape[0] // 6].reshape(-1, 3).mean(0); lum = float(pic.mean())
    S.world = bpy.data.worlds.new('w'); S.world.use_nodes = True; bg = S.world.node_tree.nodes['Background']; bg.inputs[0].default_value = tuple((sky ** 2.2).tolist()) + (1,); bg.inputs[1].default_value = 1.
    R0 = np.asarray(w['cam_rot'], float); light = -R0[:, 2] * .5 + R0[:, 0] * -.6 + np.array([0, 0, 1.2]); light /= np.linalg.norm(light)        # from behind the camera's left shoulder, high
    E = 5. * lum ** 2; amb = math.pi * float(np.mean(sky ** 2.2)); cos_ = max(float(light[2]), .3)
    for name, energy in (('sun', E), ('sun_shadow', max(E, 2. * amb / cos_))):          # a dim picture (dusk, a room) gets a weak sun on the actors; their own glow does the rest.
        cols[name] = bpy.data.collections.new(name); C.children.link(cols[name])          # The shadows get a sun strong enough against the sky's light to read as shadows at all
        sun = bpy.data.lights.new(name, 'SUN'); sun.energy = energy; sun.angle = .05; so = bpy.data.objects.new(name, sun); cols[name].objects.link(so); so.rotation_euler = Vector(light).to_track_quat('Z', 'Y').to_euler()
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); C.objects.link(cam); S.camera = cam; cd.sensor_fit = 'HORIZONTAL'
    S.render.engine = 'CYCLES'; S.cycles.samples = samples; S.cycles.use_denoising = True; S.cycles.max_bounces = 4; S.render.film_transparent = True; S.render.resolution_x = wide; S.render.resolution_y = wide * 9 // 16
    S.view_settings.view_transform = 'Standard'; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.fps = 24
    S.render.use_persistent_data = True                                                  # the world's surfaces are prepared once; only the people change from frame to frame
    A = S.view_layers[0]; A.name = 'actors'; A.layer_collection.children['set'].holdout = True                     # the actors, lit by the place; the world in front of them cuts them out
    A.layer_collection.children['sun_shadow'].exclude = True
    B = S.view_layers.new('shadow'); B.layer_collection.children['glow'].exclude = True; B.layer_collection.children['sun'].exclude = True; B.layer_collection.children['actors'].indirect_only = True; B.samples = max(4, samples // 4)   # only their shadows on the world
    return cam, cols['actors']


if __name__ == '__main__':
    a = sys.argv[1:]; w = W.load(a[0]); move, n, out, wide, sp, first = a[1], int(a[2]), a[3], int(a[4]), int(a[5]), int(a[6]); cast = json.load(open(a[7]))
    total = int(os.environ.get('STUDIO3D_TOTAL', n + first)); fps = 24; os.makedirs(out, exist_ok=True)
    cam, C = stage(w, wide, sp); people = []
    beasts = []
    lanes, paths, tig = [], {}, []
    for j in sorted(range(len(cast)), key=lambda j: cast[j].get('kind', 'person') != 'tiger'):   # the tiger's lane first; the people keep clear of it and of each other
        wary = 'tiger' in json.dumps(cast[j].get('plan', []))                           # someone who watches the tiger stands well clear of its walk: 3 m more room
        kk = float(w['cam_loc'][2]) / float(cast[j].get('eye', 1.6)); ko = [(d_, y_, ax + 3 * kk, by + 3 * kk) if t_ else (d_, y_, ax, by) for (d_, y_, ax, by), t_ in zip(lanes, tig)] if wary else lanes
        k, path, ln = place(w, cast[j], ko, move); lanes.append(ln); tig.append(cast[j].get('kind') == 'tiger'); paths[j] = (k, path)
    print('lanes', json.dumps([c.get('_lane') for c in cast]), flush=True); gz = W.heights(w)
    planned = [j for j, c in enumerate(cast) if c.get('kind', 'person') == 'person' and c.get('plan')]
    acted = acting(w, cast, planned, paths, (first + n) / fps + .05, fps) if planned else {}   # people with a plan: real recorded motion, doing what the plan says
    for j, c in enumerate(cast):
        k, path = paths[j]
        if c.get('kind', 'person') == 'tiger': beasts.append(Beast(k, C, path, c.get('act', 'stalk'), c.get('hairs', 120000), c.get('start', 0.) * path.length)); beasts[-1].ground = gz; continue
        if j in acted: p, fr = acted[j]
        else: p = Pn.Person(c.get('look')); fr = Pn.walk_path(p, path, (first + n) / fps + .05, fps, c.get('speed', 1.2), c.get('start', 0.) * path.length)
        people.append((Dressed(p, k, C), fr, c)); people[-1][0].ground = gz
    hf = w['hfov']; asp = 16 / 9; pa = float(w['aspect']); meta = []
    for i in range(first, first + n):
        loc, R, zoom = W.path(w, move, i / max(total - 1, 1)); cam.data.angle = 2 * math.atan(math.tan(hf / 2) / zoom * min(1, asp / pa)); cam.matrix_world = Matrix.Translation(Vector(loc)) @ Matrix(R.tolist()).to_4x4()
        for d, fr, c in people: d.set(fr[i])
        for b in beasts: b.set(i)
        border(cam, [fr[i]['v'][::7] * d.k for d, fr, c in people] + [b.pts for b in beasts])
        for layer, name in (('actors', 'actor'), ('shadow', 'shadow')): bpy.context.scene.render.filepath = f'{out}/{name}_{i:04d}.png'; bpy.ops.render.render(write_still=True, layer=layer)
        from bpy_extras.object_utils import world_to_camera_view
        S_ = bpy.context.scene; uv = lambda P: [[round(float(q.x), 4), round(1 - float(q.y), 4)] for q in (world_to_camera_view(S_, cam, Vector(x)) for x in P)]   # picture coords, 0..1 from the top left
        marks = []                                                                       # where each figure's feet and middle are in the picture: the judge checks shadows at the feet, and the motion
        for d, fr, c in people:
            v = fr[i]['v']; feet = [v[k][np.argsort(v[k][:, 2])[:8]].mean(0) * d.k + np.array([0, 0, d.z]) for k in d.p.soles]
            marks.append(dict(feet=uv(feet), root=uv([fr[i]['B'][0, :3, 3] * d.k + np.array([0, 0, d.z])])[0]))
        for b in beasts:
            P = b.pts; lo = P[P[:, 2] < P[:, 2].min() + .04 * b.k]; ctr = P.mean(0)
            paws = [lo[(lo[:, :2] - ctr[:2]) @ ax > 0].mean(0) if ((lo[:, :2] - ctr[:2]) @ ax > 0).any() else lo.mean(0) for ax in (np.linalg.svd(P[:, :2] - ctr[:2], full_matrices=False)[2][0] * sg for sg in (1., -1.))] if len(lo) else []   # front and back paws, along the body
            marks.append(dict(feet=uv(paws), root=uv([ctr])[0]))
        meta.append(dict(frame=i, marks=marks, beasts=[[round(float(x), 4) for x in b.root.matrix_world.translation] for b in beasts], people=[dict(s=round(fr[i]['s'], 4), root=[round(x, 4) for x in (fr[i]['B'][0, :3, 3] * d.k).tolist()], feet_z=round(float(fr[i]['v'][d.p.sole][:, 2].min()), 4)) for d, fr, c in people]))
    json.dump(meta, open(f'{out}/actors_{first:04d}.json', 'w'))
