"""VISTA connected to S.A.C.A.R.R., OmniRender and Cinema Studios. Run: python tests/test_vista_bridges.py  (CREATORONE_MAGNUS_DIR = the ViMax package, for the real S.A.C.A.R.R.)"""
import io, os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import cv2, numpy as np
from vista import bridges as B
from vista.agent import Vista
res = []; P = 'the_pitch'; HERE = os.path.join(os.path.dirname(__file__), '..', 'vista', 'experience_the_pitch.json')
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
class T:
    def __init__(self, type, **p): self.type, self.params, self.episode, self.status, self.result, self.error = type, p, 'ep1', 'pending', None, None
with tempfile.TemporaryDirectory() as d:
    v = Vista(d + '/v'); v.experience.load(HERE); last = v.experience.videos(P)[-1]; a = B.SacarrAgent(v, P)
    r = a.run(T('vista_review'), None); check("VISTA answers S.A.C.A.R.R. with a verdict and never with 'approved'", r['verdict'] in ('needs_correction', 'waiting_for_director'), r)
    a.run(T('vista_feedback', video=last['video'], take=last['take'], words='This acting looks fake', shot=1), None); r = a.run(T('vista_review'), None); check("the director's objection sends the shot back", r['verdict'] == 'needs_correction' and 1 in r['shots'], r)
    M = os.environ.get('CREATORONE_MAGNUS_DIR')
    if M and os.path.isdir(M):
        sys.path.append(M); from creatorone.sacarr import SACARR, Task
        class Prod:
            def __init__(self): self.state = {'episodes': {}}
            def log(self, *a): pass
            def save(self): pass
        s = B.for_sacarr(SACARR(Prod(), settings=object()), v, P); t = s.run_task(Task(type='vista_review', episode='ep1')); check("the real S.A.C.A.R.R. routes a task to VISTA and gets its answer", t.status == 'done' and t.result['verdict'] == 'needs_correction', (t.status, t.error)); t = s.run_task(Task(type='vista_report', episode='ep1')); check("and gets the full report", t.status == 'done' and '## 12.' in t.result['report'], t.error)
    else: print("[SKIP] the real S.A.C.A.R.R. is not on this machine")
    rng = np.random.default_rng(0); im = cv2.resize(rng.integers(0, 255, (18, 32, 3), np.uint8), (320, 180), interpolation=cv2.INTER_CUBIC); z = np.full((180, 320), 4., np.float32); z[60:150, 120:200] = 2.; b = io.BytesIO(); np.savez(b, d=z, f=300.); as_ = {'i': cv2.imencode('.png', im)[1].tobytes(), 'z': b.getvalue()}
    o = B.OmniRender(settings=dict(width=320, height=180)); pk = dict(omni_scene=dict(image='i', depth='z', frames=12, move='push_in', seed=1), omni_assets=as_); check("OmniRender's own engine is offered as a video model", o.can(pk) is None and o.can({}), o.can(pk)); out = d + '/o.mp4'; o.generate(pk, out); c = cv2.VideoCapture(out); check("and draws a shot VISTA can read", int(c.get(7)) == 12, c.get(7)); check("an engine that is not installed is not offered", 'no engine' in B.OmniRender('moonray').can(pk))
    S = last['observed']; e, n = B.for_cinema(v.experience, P, [f"{i:02d}.mp4" for i in range(len(S))], d + '/cut'); tx = open(e).read(); check("Cinema Studios gets every shot in order", tx.count('FROM CLIP NAME') == len(S) and tx.index('00.mp4') < tx.index('01.mp4')); check("with the director's note on the right shot", 'This acting looks fake' in open(n).read().splitlines()[1])
ok, rows = B.readiness({'story': (True, 'x')}); check("without proof VISTA is not ready", not ok and sum(q['ready'] for q in rows) == 1)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
