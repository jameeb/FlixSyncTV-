"""One of many GitHub machines drawing part of a 3D Studio film THROUGH VISTA's own link (vista.bridges.Studio3D). python part.py <which> <how many> <out folder>"""
import json, os, sys
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
for k, v in dict(MONGO_URL='mongodb://localhost:1', DB_NAME='t', JWT_SECRET='x' * 40, SECRET_KEY='x' * 40).items(): os.environ.setdefault(k, v)
from vista.bridges import Studio3D
from studio3d.shots import SCENE, SHOTS
k, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]; J = json.load(open(os.path.join(H, 'JOB.json'))); S = J['scene']
total = S.get('frames', SCENE if S['act'] == 'scene' else SHOTS[S['act']]); a, b = total * k // n, total * (k + 1) // n
scene = dict(S, start=S.get('start', 0) + a, frames=b - a); os.makedirs(out, exist_ok=True); os.environ['STUDIO3D_KEEP'] = os.path.join(out, 'png')
e = Studio3D(); why = e.can({'scene3d': scene})
if why: sys.exit(f"VISTA refused the shot: {why}")
print(json.dumps(e.generate({'scene3d': scene}, os.path.join(out, f'part{k:02d}.mp4'))))
