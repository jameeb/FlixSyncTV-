"""Editing, delivery, sound and the learning loop. Run: python tests/test_story.py"""
import os, sys, tempfile, wave
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np
from creatorone_memory import delivery, lips, story
from creatorone_memory.story import Shot
from vista.lessons import Lessons
from vista.memory import ProductionMemory
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
L = [dict(who='a', start=0, words=[(.5, 1., 'one'), (1.2, 2., 'two')]), dict(who='b', start=3, words=[(3., 3.6, 'three')])]
ok = [Shot('a', 0, 2.5, 'wide'), Shot('b', 2.5, 5, 'close')]
check("a sound edit holds", story.check(ok, L, 5) == [], story.check(ok, L, 5))
check("a cut inside a word is caught", any('inside' in x for x in story.check([Shot('a', 0, 1.6), Shot('b', 1.6, 5)], L, 5)))
check("hiding the speaker is caught", any('on screen' in x for x in story.check([Shot('b', 0, 2.5), Shot('b', 2.5, 5, 'close')], L, 5)))
check("a jump cut is caught", any('jump' in x for x in story.check([Shot('a', 0, 2.5), Shot('a', 2.5, 5)], L[:1], 5)))
for sz in story.SIZES:
    for u in (0, .5, 1):
        M = story.frame(Shot('a', 0, 2, sz, at=(5, 5), to=(1275, 715), grow=1.1), u, (0, 0)); c = (np.array([[0, 0], [1280, 720]]) - M[:, 2]) / M[0, 0]
        if c[0].min() < -.01 or c[1][0] > 1280.01 or c[1][1] > 720.01: check("the frame never leaves the picture", False, (sz, u, c)); break
    else: continue
    break
else: check("the frame never leaves the picture", True)
r = 48000; t = np.arange(r) / r; tone = np.convolve(np.random.default_rng(0).normal(0, .1, r), np.ones(8) / 8, 'same'); y = story.mix([dict(who='a', start=.5, pcm=tone * .1), dict(who='b', start=3, pcm=tone)], ok, 5); rms = lambda a, b: np.sqrt((y[int(a * r):int(b * r)] ** 2).mean())
check("a quiet recording is brought level with a loud one", .75 < rms(.6, 1.4) / rms(3.1, 3.9) < 1.05, rms(.6, 1.4) / rms(3.1, 3.9)); check("the room is still there between lines", rms(2, 2.8) > 1e-3 and np.abs(y).max() < 1, rms(2, 2.8))
sr = 16000; tt = np.arange(sr * 2) / sr; f0 = np.where(tt < 1, 110., 150.); x = sum(np.sin(2 * np.pi * k * np.cumsum(f0) / sr) / k for k in range(1, 8)); p = delivery.pitch(x)
check("pitch is read without octave slips", abs(np.median(p[10:90]) - 110) < 4 and abs(np.median(p[110:190]) - 150) < 5, (np.median(p[10:90]), np.median(p[110:190])))
W = [dict(word='we', start=0, end=.2, stress=.1, rise=0, phrase=0, last=False), dict(word='solved', start=.2, end=.7, stress=.9, rise=3, phrase=0, last=True), dict(word='it', start=1.2, end=1.4, stress=.1, rise=0, phrase=1, last=True)]
A = delivery.act(W, 10, away=(-.4, .4)); nods = [a for a in A if a['do'] == 'nod'];
for f in (90, 130, 170, 210, 240):
    p = delivery.pitch(sum(np.sin(2 * np.pi * k * f * tt) / k for k in range(1, 8))); check(f"a steady {f} Hz voice reads as {f}", abs(np.median(p[10:180]) - f) < 5, np.median(p[10:180]))
check("the nod falls on the stressed word only", len(nods) == 1 and 9.9 < nods[0]["at"] < 10.5, nods)
check("he blinks in the pause, not on a word", all(10.7 < a['at'] < 11.2 for a in A if a['do'] == 'blink') and any(a['do'] == 'blink' for a in A)); check("a flat reading is not acted up", not [a for a in delivery.act([dict(w, stress=.1) for w in W]) if a['do'] in ('nod', 'face')])
db = np.full(300, -60.); db[20:100] = -5; db[140:260] = -5; h, a, b = lips._pauses(db, .01); check("silences are found", h == [(100, 140)] and (a, b) == (20, 260), (h, a, b))
q = lips._pieces("Stop. We need the whole scene again.", dict(db=np.r_[np.full(10, -60.), np.full(30, -5.), np.full(40, -60.), np.full(170, -5.), np.full(10, -60.)]), .01); check("a full stop is tied to the silence", len(q) == 2 and q[0][2] == 40 and q[1][1] == 80, q)
with tempfile.TemporaryDirectory() as d:
    S = Lessons(ProductionMemory(d)); check("nothing approved: no floor", S.best('scene') is None and S.start('scene')['settings'] == {})
    S.tried('v1', 'scene', dict(jaw=1.0, nod=5), dict(actions=1.0, lips=.90)); check("an unapproved video is not a floor", S.best('scene') is None)
    S.approve('v1', "this is a pass"); S.note('scene', 'heads do not swell', 'v1', 'steady', least=.95); S.note('scene', 'eyes look alive', 'v1')
    n = S.start('scene', nod=4); check("the next video starts from the approved one, with its rules", n['from'] == 'v1' and n['settings'] == dict(jaw=1.0, nod=4) and len(n['rules']) == 2, n)
    c = S.compare('scene', dict(actions=1.0, lips=.97, steady=.99)); check("better is seen, and what needs an eye is listed", c['holds'] and c['better'][0]['measure'] == 'lips' and c['check_by_eye'] == ['eyes look alive'], c)
    c = S.compare('scene', dict(actions=.8, lips=.97, steady=.99)); check("a slip is caught even when something else improved", not c['holds'] and c['slipped'][0]['measure'] == 'actions', c); check("an unmeasured mark does not count as fine", not S.compare('scene', dict(actions=1.0))['holds'])
    S.tried('v2', 'scene', dict(jaw=2), dict(actions=1.0)); S.reject('v2', "no"); check("a rejected video changes nothing", S.best('scene')['name'] == 'v1')
    try: S.approve('v2', " "); check("no approval without the director's words", False)
    except ValueError: check("no approval without the director's words", True)
with tempfile.TemporaryDirectory() as d:
    S = Lessons(ProductionMemory(d + "/a")); S.tried('v1', 'scene', dict(jaw=1), dict(lips=.9)); S.approve('v1', "pass"); S.note('scene', 'heads do not swell', 'v1'); S.save(d + "/l.json"); N = Lessons(ProductionMemory(d + "/b")).load(d + "/l.json")
    check("another machine starts from the same floor and rules", N.best('scene')['name'] == 'v1' and N.start('scene') == S.start('scene'), N.start('scene'))
F_ = os.path.join(os.path.dirname(__file__), '..', 'vista', 'learned.json')
with tempfile.TemporaryDirectory() as d:
    N = Lessons(ProductionMemory(d)).load(F_); check("the project's own floor loads, and it has the director's words", N.best('acting') and N.best('acting')['said'] and len(N.rules('acting')) >= 10)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
