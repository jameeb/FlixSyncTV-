"""3D Studio connected to VISTA and to the website. Run: python tests/test_studio3d.py  (BPY_DIR = a folder holding bpy, when it is not installed)"""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..')); os.environ.setdefault('MONGO_URL', 'mongodb://localhost:1'); os.environ.setdefault('DB_NAME', 't'); os.environ.setdefault('JWT_SECRET', 'x' * 40); os.environ.setdefault('SECRET_KEY', 'x' * 40)
import cv2, numpy as np
from vista.bridges import Studio3D
from vista.engines import Router
from studio3d import studio
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
def film(p):
    c = cv2.VideoCapture(p); F = []
    while True:
        o, f = c.read()
        if not o: return F
        F.append(f)
S = dict(actor='tiger', act='run', frames=3, width=192, samples=2, hairs=4000); e = Studio3D()
check("a shot without a 3D scene is refused", e.can({})); check("an actor it does not have is refused", 'no actor' in studio.problem(dict(actor='horse', act='run'))); check("an act it cannot do is refused and it says what it can do", 'stalk' in studio.problem(dict(actor='tiger', act='fly'))); check("silly sizes are refused", studio.problem(dict(S, width=99999)) and studio.problem(dict(S, frames=True)))
why = studio.check(); check("Blender answers on this machine", why is None, why)
with tempfile.TemporaryDirectory() as d:
    class M:
        def trust(self, *a): return .5
    ok, no = Router([e], M()).order({'scene3d': S}); check("VISTA's own router picks 3D Studio for a 3D shot", [x.name for x in ok] == ['studio3d'], no); out = d + '/v.mp4'; r = ok[0].generate({'scene3d': S}, out) if ok else {}; F = film(out)
    check("VISTA gets a finished film back with every frame", r.get('frames') == 3 and len(F) == 3, (r, len(F))); check("there is something in it and it moves", F and F[0].std() > 5 and np.abs(F[0].astype(int) - F[-1]).mean() > .5)
    open(d + '/m.obj', 'w').write("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nf 1 3 2\nf 1 2 4\nf 2 3 4\nf 1 4 3\n"); out = d + '/m.mp4'; e.generate({'scene3d': dict(model=d + '/m.obj', move='orbit', frames=2, width=192, samples=2)}, out); F = film(out); check("somebody's own 3D model file is drawn too", len(F) == 2 and F[0].std() > 3, len(F))
    from fastapi import FastAPI; from fastapi.testclient import TestClient; from routes import blender_routes as R; from ecosystem.common import current_user
    app = FastAPI(); app.include_router(R.router); c = TestClient(app); os.environ.pop('STUDIO3D_ENABLED', None); u = '/api/blender/render'; body = {k: S[k] for k in ('actor', 'act', 'frames', 'width', 'samples')}
    check("strangers cannot use it", c.post(u, json=body).status_code in (401, 403)); who = {'id': 'a'}; app.dependency_overrides[current_user] = lambda: who; check("it is off until it is switched on", c.post(u, json=body).status_code == 503); os.environ.update(STUDIO3D_ENABLED='1', STUDIO3D_DIR=d + '/q')
    check("a bad act is turned away", c.post(u, json=dict(body, act='fly')).status_code == 400); r = c.post(u, json=body); check("a signed-in person can order a film", r.status_code == 200, r.text); i = r.json().get('id')
    who['id'] = 'b'; check("nobody else can see it", c.get(f'{u}/{i}').status_code == 404); who['id'] = 'a'; t = time.time()
    while c.get(f'{u}/{i}').json()['status'] in ('waiting', 'drawing') and time.time() - t < 400: time.sleep(1)
    j = c.get(f'{u}/{i}').json(); check("it finishes", j['status'] == 'done' and j['progress'] == 1, j); v = c.get(f'{u}/{i}/video'); open(d + '/w.mp4', 'wb').write(v.content); check("and can be downloaded and played", v.status_code == 200 and len(film(d + '/w.mp4')) == 3, v.status_code)
    who['id'] = 'b'; check("but not by anybody else", c.get(f'{u}/{i}/video').status_code == 404)
# picture -> 3D world: a made-up picture of flat ground and one box, with exact depth, taken from 1.6 m up
from studio3d import world as Wd
with tempfile.TemporaryDirectory() as d:
    Hh, Ww, f, h = 180, 320, 250., 1.6; v, u = np.mgrid[:Hh, :Ww].astype(float); ry = (v + .5 - Hh / 2) / f; dep = np.where(ry > .02, h / np.maximum(ry, 1e-6), 0.)       # level camera: ground at depth h / ray slope, sky above
    box = (np.abs(u - 200) < 30) & (v > 70) & (v < 120); dep[box] = 9.; dep = np.minimum(np.where(dep > 0, dep, 0), 80).astype(np.float32)
    pic = np.zeros((Hh, Ww, 3), np.uint8); pic[..., 1] = 90; pic[dep == 0] = (140, 170, 220); pic[box] = (200, 60, 40); pic = cv2.resize(pic, (1280, 720), interpolation=cv2.INTER_NEAREST)
    w = Wd.build(pic, dep, f); check("a picture becomes a 3D world with its ground found", abs(w['cam_loc'][2] - h) < .05 and w['ground_share'] > .5, (w['cam_loc'], w['ground_share']))
    from studio3d import live as Lv; fm = Lv.flat_ground(w, (720, 1280)); Bx = cv2.resize(box.astype(np.uint8), (1280, 720), interpolation=cv2.INTER_NEAREST) > 0
    check("a wet street shimmers only on flat ground, not on the walls beside it", fm[Bx].mean() < .1 and fm[cv2.resize(((dep > 0) & ~box).astype(np.uint8), (1280, 720), interpolation=cv2.INTER_NEAREST) > 0].mean() > .9, (fm[Bx].mean(),))
    check("what hides behind near things is filled in", len(w['back_faces']) > 0); Wd.save(w, d + '/w.npz');
    from studio3d.studio import steady_world; sw = steady_world(d + '/w.npz', ['drift', 'crane']); tight = steady_world(d + '/w.npz', ['drift'], limit=0.)
    check("each 3D world is checked along its camera moves before filming, and a move that opens gaps is made smaller", sw['ok'] and len(tight['tries']) > 1 and tight['tries'][-1]['worst_empty'] < tight['tries'][0]['worst_empty'], (sw, [t['worst_empty'] for t in tight['tries']]))
    W1 = Wd.load(d + '/w.npz'); W1['move_scale'] = np.float64(1.); Wd.save(W1, d + '/w.npz'); os.environ['STUDIO3D_KEEP'] = d + '/k'; out = d + '/w.mp4'
    for mv in ('drift', 'look', 'crane'): check(f"VISTA accepts a world shot ({mv})", e.can({'scene3d': dict(world=d + '/w.npz', move=mv, frames=2, width=192, samples=2)}) is None)
    check("a world it cannot find is refused", e.can({'scene3d': dict(world=d + '/none.npz', move='drift')})); r = e.generate({'scene3d': dict(world=d + '/w.npz', move='drift', frames=4, total=48, width=320, samples=2)}, out); F = film(out)
    K = [cv2.imread(p, -1) for p in sorted(__import__('glob').glob(d + '/k/*.png'))]; os.environ.pop('STUDIO3D_KEEP')
    check("VISTA gets the world film back, every frame, with no empty places", len(F) == 4 and len(K) == 4 and max((k[..., 3] < 128).mean() for k in K) < .005, (len(F), len(K)))
    check("life it does not know is refused", e.can({'scene3d': dict(world=d + '/w.npz', move='drift', live=['dragons'])}))
    out = d + '/l.mp4'; e.generate({'scene3d': dict(world=d + '/w.npz', move='drift', frames=6, total=48, width=320, live=['lights', 'rain'])}, out); F = film(out)
    check("a world film with life (rain falling) comes back whole and changes frame to frame", len(F) == 6 and np.abs(F[1].astype(int) - F[0]).mean() > .3, len(F))
    check("a cast that is not a person, or a look it does not know, is refused", e.can({'scene3d': dict(world=d + '/w.npz', move='drift', cast=[dict(kind='dragon')])}) and e.can({'scene3d': dict(world=d + '/w.npz', move='drift', cast=[dict(look=dict(wings=1))])}))
    from studio3d import person as Pn; pw = Pn.Person(); wk = pw.walk(4, 24, 1.3); slide, held = Pn.gait_check(wk); rt = np.array([f['B'][0, :3, 3] for f in wk])
    check("a person walks with the planted foot holding the ground (under 1 cm slide) and covers ground at walking speed", slide < 1. and held > .8 and .7 < np.linalg.norm(rt[-1, :2] - rt[48, :2]) / 2 < 1.8, (slide, held, np.linalg.norm(rt[-1, :2] - rt[48, :2]) / 2))
    os.environ['STUDIO3D_KEEP'] = d + '/kp'; out = d + '/p.mp4'; e.generate({'scene3d': dict(world=d + '/w.npz', move='drift', frames=3, total=48, width=320, cast=[dict(look=dict(gender=0.), size=.5)], cast_samples=4)}, out); F = film(out); os.environ.pop('STUDIO3D_KEEP')
    A = [cv2.imread(p, -1) for p in sorted(__import__('glob').glob(d + '/kp/actors/actor_*.png'))]; Sd = [cv2.imread(p, -1) for p in sorted(__import__('glob').glob(d + '/kp/actors/shadow_*.png'))]
    os.environ['STUDIO3D_KEEP'] = d + '/kt'; out = d + '/t.mp4'; e.generate({'scene3d': dict(world=d + '/w.npz', move='drift', frames=2, total=48, width=320, cast=[dict(kind='tiger', hairs=2000, size=.5)], cast_samples=4)}, out); Ft = film(out); os.environ.pop('STUDIO3D_KEEP')
    At = [cv2.imread(p, -1) for p in sorted(__import__('glob').glob(d + '/kt/actors/actor_*.png'))]
    check("the tiger walks inside a world film too", len(Ft) == 2 and len(At) == 2 and all((a[..., 3] > 128).mean() > .005 for a in At), (len(Ft), [round((a[..., 3] > 128).mean(), 4) for a in At]))
    check("a person walks inside the world film, standing on its ground with a shadow", len(F) == 3 and len(A) == 3 and all((a[..., 3] > 128).mean() > .005 for a in A) and all((x[..., 3] > 20).mean() > .0005 for x in Sd), (len(F), [round((a[..., 3] > 128).mean(), 4) for a in A]))
    pic_path = d + '/pic.png'; cv2.imwrite(pic_path, pic[..., ::-1]); wz = d + '/scene.npz'; lg = e.make_scene(pic_path, wz, ('drift',), ['sky'], dep, f)
    check("VISTA makes a whole scene from a picture: world, life found, world checked", os.path.exists(wz) and lg['world_check']['ok'] and 'sky' in lg['live_found'], lg.get('world_check'))
    sc = e.film_scene(wz, d + '/scene.mp4', ('drift',), .25, ['sky'], ['sky'], [dict(look=dict(gender=1.), size=.5), dict(kind='tiger', hairs=2000, size=.4, start=.5)], 320, cast_samples=4)
    check("and films it with a person and the tiger in it, judged by VISTA's measures (people seen, on the ground)", sc['measures'].get('people_seen', 0) > .5 and 'people_grounded' in sc['measures'] and 'alive' in sc['measures'], sc)
    import importlib; sys.path.insert(0, os.path.join(os.path.dirname(studio.__file__))); behave = importlib.import_module('behave'); mocap = importlib.import_module('mocap')
    clip = mocap.load(os.path.join(os.path.dirname(studio.__file__), 'motion', 'cmu_35_01.npz')); fr = mocap.fit(Pn.Person(), clip); vv = [Pn.Person().pose(f['rot'], f['root'])[0] for f in fr[::12]]
    check("recorded human motion (CMU) fits our people: a real walk poses the body with no broken frames", len(fr) > 40 and all(np.isfinite(x).all() for x in vv) and max(np.ptp(x[:, 2]) for x in vv) < 2.2, len(fr))
    pa, pb = Pn.Person(dict(gender=1.)), Pn.Person(dict(gender=0., seed=2))
    FP = behave.play([pa, pb], [[['walk_to', [3, 0]], ['do', 'warm_up', 3], ['look_around', 2], ['with', 1, 'talk', 4]], [['stand', 2], ['walk_to', [4, 2]], ['with', 0, 'talk', 4]]], 14, 24, starts=[(0, 0), (6, 4)], headings=[0, 3.1])
    sl = [np.linalg.norm(np.diff(np.array([f['grip'] for f in F_]), axis=0), axis=1) for F_ in FP]; end = [F_[-1]['B'][0, :2, 3] for F_ in FP]; gap = float(np.linalg.norm(end[0] - end[1]))
    check("people follow a plan (walk over, warm up, look around, then talk together): every frame there, feet do not slide, the two end up face to face", len(FP[0]) == len(FP[1]) == 14 * 24 and all(np.percentile(x[x < .05], 95) < .02 for x in sl) and .5 < gap < 2.2, (len(FP[0]), gap))
    tg = lambda t: np.array([8 - .62 * t, 1.]); FW = behave.play([pa], [[['walk_to', [1, 0]], ['watch', 'tiger', 12]]], 16, 24, starts=[(-2, 0)], headings=[0], movers={'tiger': tg}, keep=[lambda q: list(np.clip(q, [-3, -3], [3, 6]))])[0]
    dmin = min(np.linalg.norm(f['B'][0, :2, 3] - tg(i / 24)) for i, f in enumerate(FW)); back = np.linalg.norm(FW[-1]['B'][0, :2, 3] - FW[24 * 4]['B'][0, :2, 3])
    check("someone watching the tiger keeps it in view and backs off as it comes close", dmin > 2. and back > .8, (round(float(dmin), 2), round(float(back), 2)))
    check("a plan with a step it does not know, or talking with nobody, is refused", e.can({'scene3d': dict(world=d + '/w.npz', move='drift', cast=[dict(plan=[['dance', 3]])])}) and e.can({'scene3d': dict(world=d + '/w.npz', move='drift', cast=[dict(plan=[['with', 0, 'talk', 3]])])}) and e.can({'scene3d': dict(world=d + '/w.npz', move='drift', cast=[dict(start_at=[0, 3])])}))
    from studio3d import live as Lv; W2 = Wd.load(d + '/w.npz'); An = Lv.anchors(pic, W2, ['rock'], boxes={'rock': [100, 120, 160, 200]})
    check("a thing found in the picture gets its place on the 3D ground, ahead of the camera", 'anchor_rock' in An and An['anchor_rock'][0] > 0, An)
    os.environ['STUDIO3D_KEEP'] = d + '/kq'; out = d + '/q.mp4'; e.generate({'scene3d': dict(world=d + '/w.npz', move='drift', frames=2, start=40, total=48, width=320, cast=[dict(look=dict(gender=1.), size=.5, plan=[['walk_to', [.5, 0]], ['do', 'warm_up', 1]]), dict(look=dict(gender=0.), size=.5, side=.5, plan=[['look_around', 2]])], cast_samples=4)}, out)
    Aq = [cv2.imread(p, -1) for p in sorted(__import__('glob').glob(d + '/kq/actors/actor_*.png'))]; os.environ.pop('STUDIO3D_KEEP')
    check("people with plans act inside a world film", len(film(out)) == 2 and len(Aq) == 2 and all((a[..., 3] > 128).mean() > .003 for a in Aq), len(Aq))
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
