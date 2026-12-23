"""VISTA's self-review: seeing, remembering, learning. Run: python tests/test_experience.py"""
import os, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np, cv2
from vista import watch as V
from vista.experience import Experience
from vista.memory import ProductionMemory
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
t = np.linspace(0, 6, 60); a = np.c_[300 + 20 * np.sin(t), 200 + 8 * np.cos(t)]
check("a path that follows the plan scores 1", V._path(a, a)[0] > .999); check("half the movement is seen as half", abs(V._path(a, a.mean(0) + (a - a.mean(0)) * .5)[1] - .5) < .01)
check("a still picture does not follow a plan", V._path(a, a[:1].repeat(60, 0) + np.random.default_rng(0).normal(0, .1, a.shape))[0] < .3); check("nothing planned: nothing claimed", V._path(a[:1].repeat(60, 0), a) is None)
r = np.random.default_rng(1); pic = cv2.resize(r.integers(0, 255, (60, 107, 3), np.uint8), (1280, 720), interpolation=cv2.INTER_CUBIC); man = np.zeros((720, 1280), np.uint8); cv2.ellipse(man, (640, 400), (120, 260), 0, 0, 360, 1, -1)
face = np.tile(np.c_[np.linspace(580, 700, 68), np.linspace(250, 350, 68)][None], (1, 1, 1)); I = V.Intent('x', 0, 1, 'wide', face, room=np.float32([[[1, 0, 0], [0, 1, 0]]]), picture=pic, person=man)
sm = np.where(cv2.dilate(man, np.ones((61, 61), np.uint8))[..., None] > 0, cv2.GaussianBlur(pic, (0, 0), 14), pic); check("an untouched room scores 1", V._room(pic, I, 0) > .99, V._room(pic, I, 0)); check("a smeared wall is caught", V._room(sm, I, 0) < .5, V._room(sm, I, 0))
k = pic.copy(); cv2.ellipse(k, (640, 400), (127, 267), 0, 300, 330, (0, 0, 0), 4); check("a scrap of coat left on the wall is caught", V._flecks(np.full_like(pic, 200), V.Intent('x', 0, 1, 'wide', face, room=I.room, picture=np.full_like(pic, 200), person=man), 0) == 0 and V._flecks(np.where(k == 0, 0, 200).astype(np.uint8), V.Intent('x', 0, 1, 'wide', face, room=I.room, picture=np.full_like(pic, 200), person=man), 0) > .01)
f = V.findings({'lips:marcus': .56, 'blinks': 1.}, [dict(shot=1, who='marcus', lips=.5)]); check("only what falls short is a finding, and its cause is a guess", len(f) == 1 and f[0]['status'] == 'hypothesis' and f[0]['shots'] == [1], f)
S = lambda **m: dict(measures=m, by_shot=[dict(shot=0, who='marcus')], findings=V.findings(m), not_measured=['acting: emotional truth'])
with tempfile.TemporaryDirectory() as d:
    E = Experience(ProductionMemory(d)); E.record('pitch', 'v1', S(**{'lips:marcus': .56, 'blinks': 1.}), settings={'mouth': 1}); check("a generation is on record with what was seen and what cannot be", E.videos('pitch')[0]['measures']['lips:marcus'] == .56 and E.videos('pitch')[0]['not_measured'])
    try: E.record('pitch', 'v1', S(blinks=1.)); check("history is not rewritten", False)
    except ValueError: check("history is not rewritten", True)
    calls = []
    def test(v, split): calls.append((v, split)); return {'lips:marcus': {1: .56, 2: .85, 3: .70}[v], 'steady': .99}
    q = E.learn('pitch', 'lips:marcus', 'marcus.mouth', 1, [2, 3], test); check("a fix that works on both sets is kept", q['kept'] and E.settings('pitch') == {'marcus.mouth': 2}, q); check("only the best option ever sees the held-out shots", [c for c in calls if c[1] == 'held'] == [(1, 'held'), (2, 'held')])
    check("the cause is now confirmed", E.unresolved('pitch')[0]['status'] == 'confirmed'); check("the losing options are on record too", len(E.trials('pitch')) == 2)
    q = E.learn('pitch', 'blinks', 'marcus.lid', 1, [2], lambda v, s: {'blinks': {('tune', 1): .5, ('tune', 2): .9, ('held', 1): .6, ('held', 2): .55}[(s, v)]}); check("a gain that does not carry over is dropped", not q['kept'] and 'marcus.lid' not in E.settings('pitch'), q)
    q = E.learn('pitch', 'blinks', 'marcus.lid', 1, [2], lambda v, s: {'blinks': .5 + .2 * (v == 2), 'steady': 1 - .1 * (v == 2)}); check("a gain that costs something else is dropped", not q['kept'] and q['slipped'] == ['steady'], q)
    for bad in ('v5a.weights', 'gate_17', 'lips mark'):
        try: E.learn('pitch', 'blinks', bad, 1, [2], test); ok = False
        except PermissionError: ok = True
        check(f"'{bad}' cannot be changed by learning", ok)
    E.record('pitch', 'v2', S(**{'lips:marcus': .85, 'blinks': .5})); E.record('pitch', 'v3', S(**{'lips:marcus': .86, 'blinks': .5})); check("a skill has its own history", [x[2] for x in E.history('pitch', 'lips:marcus')] == [.56, .85, .86]); check("what keeps failing is named", [x['measure'] for x in E.recurring('pitch')] == ['blinks'], E.recurring('pitch'))
    E.person('pitch', 'Marcus', coat='navy bomber jacket', voice='marcus.wav'); check("a known person is known in the next video", E.recall('pitch', 'marcus')['coat'] and len(E.recall('pitch', 'marcus')['videos']) == 3); check("projects do not mix", E.recall('other', 'marcus') is None and E.settings('other') == {} and E.videos('other') == [])
    E.save(d + '/e.json'); N = Experience(ProductionMemory(d + '/n')).load(d + '/e.json'); check("the experience travels", N.settings('pitch') == E.settings('pitch') and N.history('pitch', 'lips:marcus') == E.history('pitch', 'lips:marcus'))
    from vista.dashboard import page
    h = page(E, 'pitch', 'The Pitch'); check("the page shows gains, dropped fixes, weak spots and what it cannot judge", all(x in h for x in ('Fixes proven by a test', 'did not carry over', 'Keeps coming back', 'cannot judge')) and 'overall' not in h.lower()); check("an empty project has an honest page", 'Nothing on record' in page(E, 'other', 'x'))
with tempfile.TemporaryDirectory() as d:                                             # the whole self-review on a small film: a face that moves as planned, then one that was told to move and did not
    from vista.agent import Vista
    import subprocess
    base = np.zeros((68, 2)); base[:17] = np.c_[np.linspace(560, 720, 17), 330 + 70 * np.sin(np.linspace(0, np.pi, 17))]; base[17:] = np.random.default_rng(4).uniform([600, 270], [680, 360], (51, 2)); base[36:42], base[42:48] = [600, 290], [680, 290]; base[36], base[45] = [590, 290], [690, 290]
    def film(moves, name):
        p = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', '24', '-i', '-', '-f', 'lavfi', '-i', 'sine=300:duration=2', '-shortest', '-pix_fmt', 'yuv420p', d + name], stdin=subprocess.PIPE)
        for i in range(48): p.stdin.write(np.roll(pic, int(moves * 25 * np.sin(i / 6)), 1).tobytes())
        p.stdin.close(); p.wait(); return d + name
    want = np.array([base + [25 * np.sin(i / 6), 0] for i in range(48)]); plan = [V.Intent('marcus', 0, 48, 'wide', want, lid=np.zeros(48), room=np.tile(np.float32([[1, 0, 0], [0, 1, 0]]), (48, 1, 1)), picture=pic, person=man)]
    def tracker(moves):
        n = iter(range(0, 48, 2)); return lambda f, b: np.r_[np.zeros((23, 3)), np.c_[base + [moves * 25 * np.sin(next(n) / 6), 0], np.ones(68)], np.zeros((42, 3))]
    A = Vista(d + '/v'); good = A.self_review('p', 'x', film(1, 'a.mp4'), plan, tracker(1), take=1); poor = A.self_review('p', 'x', film(0, 'b.mp4'), plan, tracker(0), take=2)
    check("a head that did as it was told passes", good['measures']['head_path'] > .99, good['measures']); check("a head that was told to move and did not is a finding", any(f['measure'] == 'head_path' for f in poor['findings']), poor['measures']); check("both takes are on record and the page is written", len(A.experience.videos('p')) == 2 and os.path.exists(d + '/v/progress.html'))
g = np.full((200, 300, 3), 190, np.uint8); p = np.zeros((68, 2)); p[36], p[39], p[42], p[45], p[31] = (80, 80), (120, 80), (180, 80), (220, 80), (130, 130); shut = g.copy()
for c in ((100, 80), (200, 80)): cv2.circle(g, c, 7, (40, 30, 30), -1)
check("open eyes read darker than shut ones", V._eye(g, p) < .5 < V._eye(shut, p), (V._eye(g, p), V._eye(shut, p)))
a = cv2.resize(r.integers(0, 255, (12, 12), np.uint8), (96, 96)).astype(np.float32); b = cv2.resize(r.integers(0, 255, (12, 12), np.uint8), (96, 96)).astype(np.float32); check("the same face a few pixels off is the same face, another is not", V._same(np.roll(a, 3, 1), a) > .95 and V._same(b, a) < .5, (V._same(np.roll(a, 3, 1), a), V._same(b, a)))
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
