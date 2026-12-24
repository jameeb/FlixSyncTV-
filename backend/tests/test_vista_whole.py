"""The one VISTA: one brain, one memory, one agent, from a request to a finished film and back into the next one. All footage is drawn here; nothing private is needed.
Run: python tests/test_vista_whole.py"""
import json, os, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import cv2, numpy as np
from vista import Vista
from vista.learning import corpus as C, measures as M
from vista.learning.improver import points
from vista.learning.store import Store
from vista.learning.whole import fingerprint
res = []
def check(n, ok, d=''): res.append(bool(ok)); print(('[PASS] ' if ok else '[FAIL] ') + n + ('' if ok else f' - {d}'), flush=True)
def refuses(f, e=Exception):
    try: f()
    except e: return True
    return False
def scene(seed, n=24, fast=1.):
    """A camera passing in front of layers at different distances, with something moving on its own."""
    r = np.random.RandomState(seed); L = []
    for k in range(3): z = sum(cv2.resize(r.rand(h, h * 3, 3).astype(np.float32), (1500, 300), interpolation=cv2.INTER_CUBIC) * a for h, a in ((6, 1.), (24, .6), (90, .45))); L.append(((z - z.min()) / (z.max() - z.min()) * r.uniform(120, 230) + r.uniform(0, 25)).clip(0, 255))
    v = r.uniform(.8, 1.6) * fast * 1.6; a = r.uniform(0, 6); o = []
    for i in range(n):
        f = L[0][20:148, int(60 + v * i * .4):][:, :256].copy()
        for k, (y, s) in ((1, (70, .8)), (2, (100, 1.3))): f[y:] = L[k][y:128, int(60 + v * i * s):][:, :256]
        x, y = int(128 + 60 * np.sin(a + i * .16 * fast)), int(60 + 12 * np.cos(a + i * .23)); cv2.ellipse(f, (x, y), (18, 24), 20 * np.sin(i * .2), 0, 360, (200, 150, 90), -1, cv2.LINE_AA); cv2.circle(f, (x + 6, y - 6), 5, (40, 30, 30), -1, cv2.LINE_AA); o.append(cv2.GaussianBlur(f, (0, 0), .6).astype(np.uint8))
    return o
def film(p, F, size=(256, 128), fps=8):
    q = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '256x128', '-r', '8', '-i', '-', '-vf', f'scale={size[0]}:{size[1]}', '-r', str(fps), '-c:v', 'libx264', '-crf', '14', '-pix_fmt', 'yuv420p', p], stdin=subprocess.PIPE); q.stdin.write(b''.join(f.tobytes() for f in F)); q.stdin.close(); q.wait(); return p
# stand-ins for CLIP: pictures by how bright they are, words by how much happens in them, in the same 512 numbers
rg = np.random.RandomState(9); AX = np.linalg.qr(rg.normal(size=(512, 5)))[0].T
def vec(p, jitter=0., night=.5): v = AX[p] + .5 * AX[3] + (night - .5) * AX[4] + jitter * rg.normal(size=512) / 22; return (v / np.linalg.norm(v)).astype(np.float32)
def eyes(frames): return np.stack([vec(1, .3) for _ in frames])
def words(T): return np.stack([vec(2 if any(w in t.lower() for w in ('run', 'chase', 'fight')) else 0 if any(w in t.lower() for w in ('sit', 'wait', 'sleep')) else 1) for t in T])
D = tempfile.mkdtemp(); P = D + '/private'; s = Store(P)

# ---- the private memory
os.makedirs(D + '/repo/.git'); check('it refuses to keep private learning inside a code repository', refuses(lambda: Store(D + '/repo/x'), PermissionError) and not os.path.exists(D + '/repo/x')); m, sg = M.measure(scene(1), True); check('every measurement is a real number', set(m) == set(M.KEYS) and all(np.isfinite(list(m.values()))) and np.isfinite(sg).all())
s.clip('g', 'generated', 'f', 'other', m, engine='v5a'); check('a made clip cannot be stored as real footage', refuses(lambda: s.clip('x', 'reference', 'f', 'learn', m, engine='v5a'), PermissionError)); check('a made clip cannot be stored as a good example', refuses(lambda: s.clip('x', 'approved', 'f', 'learn', m), PermissionError)); check('a made clip cannot be relabelled as real', refuses(lambda: s.clip('g', 'reference', 'f', 'learn', m), PermissionError)); check('only a review in his words can approve a clip', refuses(lambda: s.judge('g', True, 99), PermissionError))
base = [scene(k) for k in range(6)]; rng = np.random.RandomState(0)
for f, k in (('softening', 'detail.drift'), ('flicker', 'light.flicker'), ('shaking', 'camera.shake'), ('melting', 'stay.rough'), ('shimmer', 'stay.boil'), ('stutter', 'motion.jerk')): a = [M.measure(F)[k] for F in base]; b = [M.measure(C.spoil(F, f, .9, rng))[k] for F in base]; check(f'{f} shows in "{M.NAMES[k]}"', sum(y > x for x, y in zip(a, b)) >= 5, (np.round(a, 3), np.round(b, 3)))

# ---- before any learning
V = Vista(D + '/a', private=P, eyes=(eyes, words)); check('nothing is claimed before anything was learned', V.claims()['brain'] is None); check('it will not judge or direct before it is trained', refuses(lambda: V.critique('x.mp4')) and refuses(lambda: V.imagine('a man runs'), RuntimeError))

# ---- one brain, trained once, examined on films kept out
k = 0
def put(i, role, fi, sp, F, eng='', p=1):
    d = int(k) // 3 % 2                                                       # every other group is a dark, blue, flat drawn film: something real to tell apart, and to light accordingly
    if d: F = [(cv2.GaussianBlur(f, (0, 0), 1.) * np.array([.35, .45, .6]) + 8).astype(np.uint8) for f in F]
    m, g = M.measure(F, True); s.clip(i, role, fi, sp, m, 'drawn' if d else 'live', eng, '', '', 3., g, np.stack([vec(p, .4, float(d)) for _ in range(3)]), dict(genre=('calm', 'mixed', 'action')[p], pace=('still', 'medium', 'action')[p], shot=(6., 3.5, 1.8)[p] * float(rng.uniform(.8, 1.2))))
for fi in range(36):
    sp = 'test' if fi >= 27 else 'learn'
    for c in range(8):
        p = k % 3; F = scene(1000 + k, fast=(.25, 1., 3.)[p]); put(f'real:{k}', 'reference', f'film{fi}', sp, F, '', p); q = C.FAULTS[(k // 3 + k) % 6]; u = float(rng.uniform(.3, 1)); put(f'spoiled:{k}', 'generated', f'film{fi}', sp, C.spoil(F, q, u, rng), f'spoil:{q}:{u:.2f}', p); k += 1
for fi in range(6):
    for c in range(4): put(f'made:{fi}:{c}', 'generated', f'ref_{fi}', 'test', C.spoil(C.spoil(scene(5000 + fi * 9 + c), 'melting', .5, rng), 'softening', .5, rng), 'v5a'); put(f'realfile:{fi}:{c}', 'reference', f'ref_{fi}', 'test', scene(6000 + fi * 9 + c))
w = D + '/weights.pt'; open(w, 'wb').write(os.urandom(5000)); V.protected = [w]; z = fingerprint([w]); L = V.learn(epochs=60); check('one training run teaches every skill, and all hold on films it never saw', L['accepted'], (L['why'], L['skills'])); check('there is one brain, not several', {r['what'] for r in s.runs(accepted=True)} == {'mind'} and len([f for f in os.listdir(P) if f.startswith('mind')]) == 1); check('the video model\'s file is untouched', fingerprint([w]) == z and L['protected_unchanged'] == ['weights.pt'])
check('films it learned from and films it was examined on are never the same', not {c['film'] for c in s.clips(split='learn')} & {c['film'] for c in s.clips(split='test')}); r1 = s.runs('mind', True)[-1]; bad = json.loads(json.dumps(r1['result'])); bad['skills']['mistakes']['mean_auc'] = 1.2; 
with s.db() as c: c.execute('UPDATE Runs SET result=? WHERE id=?', (json.dumps(bad), r1['id']))
L2 = V.learn(epochs=25); check('a brain that is worse at anything does not replace the one in use', not L2['accepted'] and s.model('mind')[0]['id'] == r1['id'], L2['why']); 
with s.db() as c: c.execute('UPDATE Runs SET result=? WHERE id=?', (json.dumps(r1['result']), r1['id']))
fn = os.path.join(P, r1['file']); t = open(fn, 'rb').read(); open(fn, 'wb').write(t[:-9] + b'123456789'); check('a brain changed after training is refused', refuses(lambda: s.model('mind'), RuntimeError)); open(fn, 'wb').write(t)

# ---- it understands and directs with the same brain
a, b = V.imagine('two men fight and run'), V.imagine('a man sits and waits'); check('from words alone it shoots a fight faster and shorter than waiting', a['pace'] == 'action' and b['pace'] == 'still' and a['movement_widths_per_second'] > b['movement_widths_per_second'] and a['shot_length'] < b['shot_length'], (a, b))
u = V.understand('The tiger waits in the grass. Then it runs at the deer. Make it 30 seconds with sound'); check('it takes a request apart', u['seconds'] == 30 and len(u['beats']) >= 2 and u['wants_sound'] and not u['not_said'], u); check('what was not said is asked, not made up', 'how long it should be' in V.understand('a tiger runs through the forest')['not_said'])

# ---- it watches
p, q = film(D + '/clean.mp4', scene(77, 40)), film(D + '/bad.mp4', C.spoil(scene(77, 40), 'shaking', 1., rng)); x, y = V.critique(p), V.critique(q); check('it finds the mistake in a finished video, and when', y['faults'].get('shaking') == [0.0] and 'shaking' not in x['faults'], (x['faults'], y['faults'])); check('no overall score, and it says what it cannot judge', 'score' not in y and 'acting and emotion' in y['not_judged']); check('it names the real shots it is nearest to', len(y['like']) == 3 and y['like'][0]['clip'].startswith('real'))

# ---- his words
T = "Agree so first werid background knocking  noise sound dont sound right 2nd no lip sync on the tiger 3rd the side view is bad and 4th fhe hairs dont move while running dont look realistic the running movement look good"; q_ = [(x['area'], x['good']) for x in points(T)]; check('five things said become four problems and one thing to keep', q_ == [('sound', 0), ('mouth', 0), ('view', 0), ('hair', 0), ('movement', 1)], q_)
q_ = points('Ite better but still alil morphing'); check('"better but still a little morphing" is praise and a small problem', [(x['good'], x['severity']) for x in q_] == [(1, 2), (0, 1)], q_); check('"not realistic" is a problem, "no morphing" is not', points('it is not realistic')[0]['good'] == 0 and points('no morphing now')[0]['good'] != 0, points('no morphing now')); check('"only issue is mouth movements" is a problem', points('This one is the best one yet only issue is mouth movements')[-1]['good'] == 0); check('what it does not understand it says', points('the hair thing')[0]['unclear'])
I = V.improver; s.clip('made:one', 'generated', 'one.mp4', 'other', m, engine='studio3d'); w_ = I.review('one.mp4', T, 7, clip='made:one'); check('a score under 8 is a fail and the clip becomes a rejected one', w_['verdict'] == 'fail' and [c['role'] for c in s.clips() if c['id'] == 'made:one'] == ['rejected']); check('the same review is not counted twice, and a review needs words', refuses(lambda: I.review('one.mp4', T, 7), ValueError) and refuses(lambda: I.review('one.mp4', ' '), ValueError))
i = I.correction('sound', 'knocking', 'soft paws instead of thuds', 'one.mp4', 'two.mp4', 'sound.thump', .7, .3); check('a measured gain is not called proven', I.pairs()[0]['state'] == 'measured better, not confirmed' and not I.best_fix('sound')['proven']); I.verdict(i, True, 'sound is right now'); check('his word proves it and closes the complaint', I.best_fix('sound')['proven'] and not [x for x in I.open() if x['area'] == 'sound'])
j = I.correction('hair', 'stiff', 'shorter hair', 'one.mp4', 'two.mp4', 'x', .5, .2); I.verdict(j, False, 'still stiff'); check('a fix he turned down is never offered again, whatever was measured', I.best_fix('hair') is None); check('it will not claim to know his taste from one review', not I.taste()['learned']); I.review('two.mp4', 'the hairs still dont move', 7.5); I.review('three.mp4', 'hair is stiff', 7); check('it notices what keeps coming back', I.progress()['keeps_coming_back'] == ['hair'], I.progress()['keeps_coming_back'])

# ---- the whole circle: plan, direct, make, watch, correct, watch again, remember
class Tool:
    """A video tool with three settings that start out wrong. VISTA is told their names and what they can be set to, never which one causes what."""
    name = 'drawing_tool'; knobs = {'grain': [0], 'hold': [1], 'grip': ['tripod'], 'tint': ['cool', 'warm']}
    def __init__(self): self.used = []
    def can(self, packet): return None
    def generate(self, packet, output):
        st = packet.get('settings') or {}; self.used.append(dict(st)); n = int(np.ceil(packet['seconds'] * 8)); F = scene(packet['seed'] % 9999, n)
        if st.get('grip', 'hand') == 'hand': F = C.spoil(F, 'shaking', .9, np.random.RandomState(1))
        film(output, F, (packet['width'], packet['height']), packet['fps']); return {}
S = """INT. HALL - DAY

A man walks to the window.

He opens the letter and reads it.

EXT. GARDEN - DAY

The man walks between the trees.

He stops at the gate.
"""
SP = dict(width=512, height=256, fps=8); first = Tool(); A = Vista(D + '/one', engines=[first], private=P, eyes=(eyes, words), tries=5); A.judges.all = lambda: {'own_eyes': A._as_judge, 'file': lambda q: dict(choice='pass', confidence=.6, reason='opens', evidence={})}
rep = A.plan(S, 'First film', spec=SP); n = len(list(A.project.all_shots())); d = A.direct(); check('every planned shot gets a direction and keeps the script\'s words', len(d) == n and all('shot_length' in x for x in d) and 'opens the letter' in ' '.join(sh['prompt'] for _, sh in A.project.all_shots())); r = A.produce(); f1 = [s_['first_take'] for s_ in r['shots']] if 'shots' in r else []
fx = A.fixes('drawing_tool'); check('it saw its own mistake, found the setting that caused it, and corrected it', r['passed'] == n and any(f['knob'] == 'grip' and f['fault'] == 'shaking' and f['helped'] for f in fx), (r, fx)); check('settings that did nothing are remembered as not helping', any(f['state'] == 'did not help' for f in fx), fx); check('later shots of the same film start with the cure', first.used[-1].get('grip') == 'tripod'); check('the cure is verified once it held on a second shot', any(f['state'] == 'verified' and f['knob'] == 'grip' for f in A.fixes()), fx)
e = A.export(); check('the finished film is joined and exported', os.path.exists(e['path']) and abs(M.read(e['path']).shape[0] / 8 - rep['seconds']) < 1.5, e.get('problems'))
second = Tool(); B = Vista(D + '/two', engines=[second], private=P, eyes=(eyes, words), tries=5); B.judges.all = lambda: {'own_eyes': B._as_judge, 'file': lambda q: dict(choice='pass', confidence=.6, reason='opens', evidence={})}; B.plan(S.replace('letter', 'box'), 'Second film', spec=SP); r2 = B.produce(); f2 = [s_['first_take'] for s_ in r2['shots']]
check('the NEXT production does not repeat the mistake', f1[0] == 'fail' and f2[0] == 'pass' and second.used[0].get('grip') == 'tripod' and r2['takes'] < r['takes'], (f1, f2, r['takes'], r2['takes'])); check('his notes from the last film are rules on this one', any('knocking' in x['rule'] for x in B.lessons.rules('all'))); c = B.claims(); check('every claim has its record', c['brain']['fingerprint'] and any(f['knob'] == 'grip' for f in c['corrections_that_worked_more_than_once']) and 'acting and emotion' in c['not_learned'])
g = B.finished(q, 'drawing_tool'); check('a finished video is stored as made, never as a good example', g['pieces'] == 1 and {c['role'] for c in s.clips() if c['id'].startswith('made:bad.mp4')} == {'generated'} and g['report']['faults']); check('his open complaints come before its own findings', g['next'][0]['from_director']); check('no pictures are kept, only numbers and words', not [f for _, _, F in os.walk(P) for f in F if not f.endswith(('.db', '.json', '.npz'))])
shutil.rmtree(D); print(f'\n{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
