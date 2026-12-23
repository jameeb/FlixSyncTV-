"""Couple test, step 2 (runs anywhere on CPU, no downloads): two Actors from one picture in one shot, silent, 8 s.
No voices were given, so nobody speaks: blinks, glances, small head moves, breathing, a nod. The camera pushes in slowly.
Two people share one shot this way: the room is rebuilt with both removed, she is drawn onto it, then he is drawn onto that."""
import os, sys, json, time, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
import cv2, numpy as np
from creatorone_memory.actor import Actor, BONES
from creatorone_memory.acting import perform
from creatorone_memory import story
from creatorone_memory.story import Shot
P = np.load(os.path.join(H, 'prep.npz')); im, d, f = P['im'], P['d'], float(P['f'])
FPS, SEC = 24, float(os.environ.get("SEC", 8.0)); N = int(FPS * SEC); OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, 'couple_take1.mp4')
sc = P['sc']; norm = sc / max(float(np.percentile(sc, 95)), 1e-6) if sc.max() > 1.5 else sc        # some trackers score above 1
people = sorted(range(len(P['kp'])), key=lambda i: P['kp'][i][23:91, 0].mean())
people = [i for i in people if norm[i][23:91].mean() > .3 and np.ptp(P['kp'][i][23:91, 1]) > 40][:2]            # the two at the table, not the bar staff
assert len(people) == 2, f'expected two faces at the table, found {len(people)}'
K = {who: np.c_[P['kp'][i], norm[i]] for who, i in zip(('him', 'her'), people)}
def box(k, pad=.12):
    q = k[k[:, 2] > .3, :2]; x0, y0 = q.min(0); x1, y1 = q.max(0); w, h = x1 - x0, y1 - y0
    return [max(0, (x0 - pad * w) / im.shape[1]), max(0, (y0 - .35 * h) / im.shape[0]), min(1, (x1 + pad * w) / im.shape[1]), min(1, (y1 + pad * h) / im.shape[0])]
t0 = time.time()
HER = Actor(im, d, f, K['her'], box=box(K['her']))
HIM = Actor(im, d, f, K['him'], box=box(K['him']))
EMPTY = Actor(HER.plate.rgb, d, f, K['him'], box=box(K['him'])).plate.rgb                 # the room with both of them taken out
print('rig built', round(time.time() - t0, 1), 's', flush=True)
ACT = dict(
 him=[dict(do='rest', hand='l'), dict(do='rest', hand='r'), dict(do='eyes', at=0, x=.3, y=0),
      dict(do='nod', at=1.6, times=1, deg=4), dict(do='face', at=1.4, to=3.4, brow=.6),
      dict(do='look', at=3.8, yaw=-3, pitch=7), dict(do='eyes', at=3.75, x=0, y=.6),
      dict(do='look', at=5.6, yaw=0, pitch=0), dict(do='eyes', at=5.55, x=.3, y=0), dict(do='lean', at=5.4, to=8.5, deg=2)],
 her=[dict(do='rest', hand='l'), dict(do='rest', hand='r'), dict(do='eyes', at=0, x=-.3, y=0), dict(do='face', at=0, to=8.5, brow=.5),
      dict(do='look', at=2.4, yaw=2, pitch=9), dict(do='eyes', at=2.35, x=0, y=.7),
      dict(do='look', at=4.6, yaw=0, pitch=0), dict(do='eyes', at=4.55, x=-.4, y=0), dict(do='shake', at=6.0, times=1, deg=3)])
F = {'him': perform(HIM, ACT['him'], N, FPS, seed=3), 'her': perform(HER, ACT['her'], N, FPS, seed=5)}
shot = Shot('both', 0, SEC, 'wide', at=(640, 330), grow=1.06)
def project(A, M, pts):
    """Where the plan puts face points on the drawn picture: through the head bone, as draw() does."""
    X = np.array([A.p3(p) for p in pts]); q = X @ M['head'][:, :3].T + M['head'][:, 3]; return q[:, :2] / q[:, 2:] * A.f + [A.w / 2, A.h / 2]
plan = {w: dict(face=[], lid=[], brow=[], room=[]) for w in ('him', 'her')}
ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
t0 = time.time()
for i in range(N):
    Mw, fw = F['her'][i]; Mm, fm = F['him'][i]
    bg = HER.draw(Mw, HER.face(**fw), page=EMPTY)[0]
    pic = HIM.draw(Mm, HIM.face(**fm), page=bg)[0]
    A2 = story.frame(shot, i / (N - 1), (640, 330)); out = story.grade(cv2.warpAffine(pic, A2, (1280, 720), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), i)
    ff.stdin.write(out.tobytes())
    for w, A, M, fc in (('her', HER, Mw, fw), ('him', HIM, Mm, fm)):
        p = project(A, M, A.k[23:91, :2]); plan[w]['face'].append(cv2.transform(p[None], A2)[0]); plan[w]['lid'].append(fc['blink']); plan[w]['brow'].append(fc['brow']); plan[w]['room'].append(A2)
    if i % 24 == 0: print('frame', i, round(time.time() - t0, 1), 's', flush=True)
ff.stdin.close(); ff.wait()
np.savez_compressed(OUT[:-4] + '.plan.npz', **{f'{w}_{k}': np.array(v) for w in plan for k, v in plan[w].items()}, her_mask=HER.mask, him_mask=HIM.mask, her_k=HER.k, him_k=HIM.k)
print(json.dumps(dict(out=OUT, frames=N, seconds_per_frame=round((time.time() - t0) / N, 2))))
