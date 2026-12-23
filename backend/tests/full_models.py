"""VISTA with its full-size free models on a plain CPU machine. Downloads about 2 GB, so it runs only when asked: python tests/full_models.py out.json
Measures, on a small film made of public pictures: does it see the cuts, know who is who, describe what is there, answer questions, and does a small language model judge sensibly?"""
import json, os, resource, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import cv2, numpy as np, torch
from vista.agent import Vista
from vista.understanding.configuration.config import Config
from vista.understanding.embeddings import models
R = {}; T0 = time.time()
# Free pictures that come with scikit-image, so the right answers are known and nothing private is in this public repository.
from skimage import data
P = {k: (lambda a: np.dstack([a] * 3) if a.ndim == 2 else a[..., :3])(getattr(data, k)()) for k in ('astronaut', 'camera', 'coffee', 'chelsea', 'rocket')}
def fit(a, z=1.0, dx=0.):
    h, w = a.shape[:2]; s = max(640 / w, 360 / h) * z; b = cv2.resize(a, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC); y = int((b.shape[0] - 360) * .25); x = int((b.shape[1] - 640) / 2 * (1 + dx)); return np.ascontiguousarray(b[y:y + 360, x:x + 640])
SHOTS = [(k, 3. * n, 3. * n + 3) for n, k in enumerate(('astronaut', 'camera', 'coffee', 'astronaut', 'chelsea', 'camera', 'rocket'))]; F = [fit(P[k], 1 + .06 * i / 72 + .04 * (n > 2), .1 * (n > 2)) for n, (k, _, _) in enumerate(SHOTS) for i in range(72)]
FILM = os.path.join(tempfile.mkdtemp(), 'film.mp4'); import subprocess
_p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '640x360', '-r', '24', '-i', '-', '-pix_fmt', 'yuv420p', FILM], stdin=subprocess.PIPE); [_p.stdin.write(f.tobytes()) for f in F]; _p.stdin.close(); _p.wait()
def part(name, f):
    t = time.time()
    try: v = f(); R[name] = dict(ok=True, seconds=round(time.time() - t, 1), **v)
    except Exception as e: R[name] = dict(ok=False, seconds=round(time.time() - t, 1), error=f"{type(e).__name__}: {str(e)[:300]}")
    R[name]['peak_GB'] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2); print(name, json.dumps(R[name], default=str)[:1500], flush=True)
assert not torch.cuda.is_available(); d = tempfile.mkdtemp(); cfg = Config.for_mode('balanced', data_dir=d + '/u', allow_download=True, llm_backend='local'); v = Vista(d + '/v', config=cfg)
mid = lambda s, a=.5: F[min(int((s[1] + a * (s[2] - s[1])) * 24), len(F) - 1)]
def who():
    def look(im):
        x = v._person_in(im); return x
    ref = {w: look(fit(P[w])) for w in ('astronaut', 'camera')}; right, tot, same, other, rows = 0, 0, [], [], []
    for s in [q for q in SHOTS if q[0] in ref]:
        for a in (.2, .5, .8):
            x = look(mid(s, a)); tot += 1
            if x is None: rows.append((s[0], None)); continue
            q = {w: float(x @ r) for w, r in ref.items() if r is not None}; b = max(q, key=q.get); right += b == s[0]; same.append(q.get(s[0], 0)); other += [y for w, y in q.items() if w != s[0]]; rows.append((s[0], b))
    return dict(right=right, of=tot, own_mean=round(float(np.mean(same)), 3), own_lowest=round(min(same), 3), others_highest=round(max(other), 3), wrong=[r for r in rows if r[0] != r[1]])
def describe(): return dict(captions=[models.caption([mid(s)], cfg)[0] for s in SHOTS])
def ask():
    Q = [(0, 'what is the person wearing?', ('suit', 'uniform', 'space', 'orange', 'jumpsuit')), (0, 'is the person smiling?', ('yes',)), (0, 'is this a man or a woman?', ('woman',)), (1, 'what is the man holding?', ('camera', 'tripod')), (1, 'is the man indoors or outdoors?', ('outdoor', 'outside')), (2, 'what is in the cup?', ('coffee', 'espresso', 'tea')), (2, 'is there a person in the picture?', ('no',)), (4, 'what animal is this?', ('cat', 'kitten')), (6, 'what is in the picture?', ('rocket', 'tower', 'light', 'launch', 'shuttle'))]
    a = [(q, models.vqa([mid(SHOTS[i])], q, cfg)[0], want) for i, q, want in Q]; return dict(right=sum(any(w in x.lower() for w in want) for _, x, want in a), of=len(Q), answers=a)
def people(): n = [len(b[0]) for b in models.detect([mid(s) for s in SHOTS], cfg)]; return dict(found_per_shot=n, wrong=sum((x == 0) == (s[0] in ('astronaut', 'camera')) for x, s in zip(n, SHOTS)), of=len(n))
def judge():
    from vista.reasoning import LanguageModel
    J = LanguageModel(cfg); good = dict(asked='a man writes at a desk, then looks up', measured={'writing seen': True, 'head turn seen': True, 'lips match': .90, 'lips needed': .80, 'frozen': False}); bad = dict(asked='a man writes at a desk, then looks up', measured={'writing seen': False, 'head turn seen': False, 'lips match': .20, 'lips needed': .80, 'frozen': True}); out = []
    for q, want in ((good, 'pass'), (bad, 'fail')):
        for _ in range(3):
            try: out.append((want, J(q)['choice']))
            except Exception as e: out.append((want, type(e).__name__))
    return dict(right=sum(a == b for a, b in out), of=len(out), answers=out)
def memory(): v.watch(FILM, 'test film'); n = v.memory.rows("SELECT start, end, words FROM Moments"); return dict(moments=len(n), cuts_found=sum(any(abs(x['start'] - s[1]) < .1 for x in n) for s in SHOTS[1:]), of=len(SHOTS) - 1, words=[x['words'] for x in n][:12])
R['machine'] = dict(cores=os.cpu_count(), torch=torch.__version__); R['parts'] = models.status(cfg)
for n, f in (('people', people), ('who_is_who', who), ('describe', describe), ('ask', ask), ('watch_whole_film', memory), ('language_model_judge', judge)): part(n, f)
R['total_seconds'] = round(time.time() - T0); json.dump(R, open(sys.argv[1] if len(sys.argv) > 1 else 'full_models.json', 'w'), indent=1, default=str); print('done', R['total_seconds'])
