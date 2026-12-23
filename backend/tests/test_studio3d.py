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
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
