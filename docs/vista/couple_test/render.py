"""Couple test, step 2 (runs anywhere on CPU, no downloads): two Actors from one picture in one shot, silent, 8 s.
No voices were given, so nobody speaks: blinks, glances, small head moves, breathing, a nod. The camera pushes in slowly.
Two people share one shot this way: the room is rebuilt with both removed, she is drawn onto it, then he is drawn onto that."""
import os, sys, json, time, subprocess
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '../../../backend'))
import cv2, numpy as np
from creatorone_memory.actor import Actor, BONES
from creatorone_memory.acting import perform, BEAT
from creatorone_memory import story
from creatorone_memory.story import Shot
P = np.load(os.path.join(H, 'prep.npz')); im, d, f = P['im'], P['d'], float(P['f'])
FPS, SEC = 24, float(os.environ.get("SEC", 8.0)); N = int(FPS * SEC); OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, 'couple_take1.mp4')
S = dict(melt_him=.115, melt_her=.115, behind_him='soft', behind_her='soft', turn=1.0, brow=1.0, grow=1.06, hold=0.02, brow_lift=6.0, brows_apart=False, seed=0, keep_lid=False, talk=False, edit=False, size='medium', grain=2.2, lash=.55, lid_pad_him=0, down_her=1.0, turn_her=1.0, size_him=None, lash_him=None, voices='voices', mouth=1.0, lid_bright_him=None, nod_her=None, cheat_him=0.0, cheat_her=0.0, look=1.7, lid_bright_her=None, keep_return=False, nod_snap=1.0, tilt_her=0.0, skin_her=0.0, skin_him=0.0, wide_grow=None, side_her=False, side_him=False, far_her=False, wide_zoom=1.0, lash_her=None, fit=False, parts=False, body=0.0, seated_side=0.25, hands_up=0.0, glass=0.0, lean_hz=None, head_level=0.6, lean_her=1.0, lean_back=0.3, hands_fwd=0.0, dof=0.0, dof_far=3.2, lean_him=1.0, fwd_him=0.0, fwd_her=0.0, parts_her=True, fwd_wide=1.0, turn_him=1.0, pitch_her=1.0, lean_mouth_him=0.0, lean_mouth_her=0.0, teeth_dim=1.0, mouth_soft=0.0)     # a take's settings; only what a take file names changes
if len(sys.argv) > 2: S.update(json.load(open(sys.argv[2])))
MK = np.load(os.path.join(H, 'masks.npz'))
sc = P['sc']; norm = sc / max(float(np.percentile(sc, 95)), 1e-6) if sc.max() > 1.5 else sc        # some trackers score above 1
people = sorted(range(len(P['kp'])), key=lambda i: P['kp'][i][23:91, 0].mean())
big = lambda i: (P['boxes'][i][2] - P['boxes'][i][0]) * (P['boxes'][i][3] - P['boxes'][i][1]); people = sorted(sorted(people, key=big)[-2:], key=lambda i: P['kp'][i][23:91, 0].mean())      # the two at the table are the two biggest; a guest behind her overlaps her face
assert len(people) == 2, f'expected two faces at the table, found {len(people)}'
K = {who: np.c_[P['kp'][i], norm[i]] for who, i in zip(('him', 'her'), people)}
def box(k, pad=.12):
    q = k[k[:, 2] > .3, :2]; x0, y0 = q.min(0); x1, y1 = q.max(0); w, h = x1 - x0, y1 - y0
    return [max(0, (x0 - pad * w) / im.shape[1]), max(0, (y0 - .35 * h) / im.shape[0]), min(1, (x1 + pad * w) / im.shape[1]), min(1, (y1 + pad * h) / im.shape[0])]
t0 = time.time()
PT = np.load(os.path.join(H, 'parts.npz')) if S['parts'] else None          # bodies: each hand with what it holds is its own layer (parts/parts.py), so a hand carries her glass and his clasped hands lift as one
HER = Actor(im, d, f, K['her'], mask=MK['her'], behind=S['behind_her'], melt=S['melt_her'], side_view='far' if S['far_her'] else S['side_her'], front=None if PT is None or not S['parts_her'] else [PT['her_r']])
HIM = Actor(im, d, f, K['him'], mask=MK['him'], behind=S['behind_him'], melt=S['melt_him'], side_view=S['side_him'], front=None if PT is None else [PT['him_hands']])
EMPTY = Actor(HER.plate.rgb, d, f, K['him'], mask=MK['him'], behind=S['behind_him'], melt=S['melt_him']).plate.rgb                 # the room with both of them taken out
if S['dof']:                   # focus on the table: the room behind them (beyond dof_far in depth) goes soft, as a film lens would; the table and both of them stay sharp
    _w = np.clip((cv2.resize(d, EMPTY.shape[1::-1], interpolation=cv2.INTER_LINEAR) - S['dof_far']) / 1.5, 0, 1)[..., None]; EMPTY = (EMPTY * (1 - _w) + cv2.GaussianBlur(EMPTY, (0, 0), S['dof']) * _w).round().clip(0, 255).astype(EMPTY.dtype)
HER.brow_lift = HIM.brow_lift = S['brow_lift']; HER.mouth_size = HIM.mouth_size = S['mouth']; HER.lash = HIM.lash = S['lash']; HIM.lid_pad = (0, S['lid_pad_him']); HIM.lash = S['lash'] if S['lash_him'] is None else S['lash_him']; HER.lash = S['lash'] if S['lash_her'] is None else S['lash_her']; HER.brow_keep_lid = HIM.brow_keep_lid = S['keep_lid']; HIM.lid_bright = S['lid_bright_him'] or 1.0; HER.lid_bright = S['lid_bright_her'] or 1.0
HIM.mouth_lean, HER.mouth_lean = S['lean_mouth_him'], S['lean_mouth_her']; HIM.teeth_dim = HER.teeth_dim = S['teeth_dim']; HIM.mouth_soft = HER.mouth_soft = S['mouth_soft']      # mouths seen from the side: the opening deepens toward the front of the lips, the teeth show less, the inner edge is soft
print('rig built', round(time.time() - t0, 1), 's', flush=True)
ACT = dict(
 him=[dict(do='rest', hand='l'), dict(do='rest', hand='r'), dict(do='eyes', at=0, x=.3, y=0),
      dict(do='nod', at=1.6, times=1, deg=4), dict(do='face', at=1.4, to=3.4, brow=.6),
      dict(do='look', at=3.8, yaw=-3, pitch=7), dict(do='eyes', at=3.75, x=0, y=.6),
      dict(do='look', at=5.6, yaw=0, pitch=0), dict(do='eyes', at=5.55, x=.3, y=0), dict(do='lean', at=5.4, to=8.5, deg=2)],
 her=[dict(do='rest', hand='l'), dict(do='rest', hand='r'), dict(do='eyes', at=0, x=-.3, y=0), dict(do='face', at=0, to=8.5, brow=.5),
      dict(do='look', at=2.4, yaw=2, pitch=9), dict(do='eyes', at=2.35, x=0, y=.7),
      dict(do='look', at=4.6, yaw=0, pitch=0), dict(do='eyes', at=4.55, x=-.4, y=0), dict(do='shake', at=6.0, times=1, deg=3)])
if S['brows_apart']:            # raise brows between blinks, not over them: in takes 4 and 6 a blink inside a raised brow was not seen at all
    ACT['him'] = [a for a in ACT['him'] if a['do'] != 'face'] + [dict(do='face', at=2.2, to=4.4, brow=.6)]
    ACT['her'] = [a for a in ACT['her'] if a['do'] != 'face'] + [dict(do='face', at=0, to=2.1, brow=.5), dict(do='face', at=6.95, to=8.6, brow=.5)]
TALK = None
if S['talk']:                   # they speak the test lines (voices/lines_timed.json): VISTA's own lip sync and delivery, one line after another on the scene's clock
    from creatorone_memory import lips, delivery
    LT = json.load(open(os.path.join(H, S['voices'], 'lines_timed.json'))); t = 1.2; TALK = []
    for l in LT:
        if S['fit'] and TALK and t + l['seconds'] + 1.5 > SEC: break             # a longer script: as many lines, in order, as the take's length holds
        TALK.append(dict(l, start=t, path=os.path.join(H, l['file']))); t += l['seconds'] + (.75 if len(TALK) % 2 else .55)
    SEC = max(SEC, t + 1.5); N = int(FPS * SEC)
if SEC >= 20 or os.environ.get("LONG"):                   # a long take: gestures drawn from a seeded list, so each take acts differently; nobody speaks
    def script(who, sd):
        r = np.random.default_rng(sd); a = [dict(do='rest', hand='l'), dict(do='rest', hand='r')]; x0 = .3 if who == 'him' else -.3; a.append(dict(do='eyes', at=0, x=x0, y=0)); t = r.uniform(1.0, 2.0)
        while t < SEC - 2.5:
            g = r.choice(['away', 'nod', 'shake', 'eyes', 'lean'], p=[.34, .22 if who == 'him' else .12, .08 if who == 'him' else .2, .2, .16 if who == 'him' else .14]); hold_ = r.uniform(1.4, 2.6)
            if g == 'away':
                a += [dict(do='look', at=t, yaw=float(r.uniform(-4, -1) if who == 'him' else r.uniform(1, 4)), pitch=float(r.uniform(5, 10))), dict(do='eyes', at=t - .05, x=0, y=float(r.uniform(.4, .7)) * (S['down_her'] if who == 'her' else 1)),
                      dict(do='look', at=t + hold_, yaw=0, pitch=0), dict(do='eyes', at=t + hold_ - .05, x=x0, y=0)]; t += hold_ + 1
            elif g == 'nod': a.append(dict(do='nod', at=t, times=int(r.integers(1, 3)), deg=float(r.uniform(3, 5)))); t += 2
            elif g == 'shake': a.append(dict(do='shake', at=t, times=1, deg=float(r.uniform(2, 3.5)))); t += 1.6
            elif g == 'eyes': a += [dict(do='eyes', at=t, x=float(-x0 * .8), y=float(r.uniform(-.1, .3))), dict(do='eyes', at=t + hold_ * .6, x=x0, y=0)]; t += hold_ * .6
            else: a.append(dict(do='lean', at=t, to=t + hold_ + 1, deg=float(r.uniform(-2.5, 2.5)))); t += .6
            t += r.uniform(1.2, 3.0)
        return a
    ACT = {'him': script('him', 100 + S['seed']), 'her': script('her', 200 + S['seed'])}
    if S['brow'] > 0:          # brow raises go between that person's blinks: a blink inside a raised brow is not seen (takes 4 and 6)
        for who, A_, sd in (('him', HIM, 3), ('her', HER, 5)):
            lid = np.array([q[1]['blink'] for q in perform(A_, ACT[who], N, FPS, seed=sd + S['seed'], hold=S['hold'])]); bt = [i / FPS for i in range(1, N) if lid[i] > .7 and lid[i - 1] <= .7]
            r = np.random.default_rng(300 + S['seed'] + (who == 'her')); t = 1.0
            while t < SEC - 2.5:
                w_ = r.uniform(1.6, 2.4)
                if all(b < t - .4 or b > t + w_ + .4 for b in bt): ACT[who].append(dict(do='face', at=t, to=t + w_, brow=.6)); t += w_ + r.uniform(2.5, 4.5)
                else: t += .25
MOUTH = {}
if TALK:
    ACT_ALL = {w: list(ACT[w]) for w in ACT}
    for who in ('him', 'her'):
        mine = [l for l in TALK if l['who'] == who]; busy = [(l['start'] - .5, l['start'] + l['seconds'] + .3) for l in mine]
        ACT[who] = [a for a in ACT[who] if a['do'] in ('rest', 'face') or not any(p <= a.get('at', -9) <= q for p, q in busy)]      # no scripted glance away in the middle of a line
        if S['keep_return']:                    # a glance that started before the line must still come back: its return is moved to just before the line, or the head stays turned away (and darker) through the whole line
            for a in ACT_ALL[who]:
                if a['do'] in ('look', 'eyes') and a not in ACT[who] and a.get('yaw', 0) == 0 and a.get('pitch', 0) == 0 and a.get('y', 0) == 0:
                    p_ = max(p for p, q in busy if p <= a['at'] <= q); ACT[who].append(dict(a, at=max(p_ - .05, 0)))
        tr = np.zeros((N, 7)); op = np.full(N, np.nan)
        for l in mine:
            sp = lips.said(l['path'], l['text'], sure=True)
            if not sp: raise RuntimeError('the aligner could not place: ' + l['text'])
            tr += lips.track(sp, N, FPS, start=l['start']); W_ = delivery.listen(l['path'], l['text'], sure=True)
            ACT[who] += delivery.act(W_, l['start'], weight=.9 if who == 'him' else .75, to=(.3, 0) if who == 'him' else (-.3, 0), away=(.1, .5) if who == 'him' else (-.1, .6 * S['down_her']))
            i0, i1 = int(l['start'] * FPS), min(int((l['start'] + l['seconds']) * FPS) + 1, N); op[i0:i1] = tr[i0:i1, 0]
        MOUTH[who] = (tr, op)
if S['body'] and TALK:          # bodies: the speaker leans in over the table for their line and the other sits back a little; both are seen side-on, so leaning in is the sideways roll (him +, her -)
    r_ = np.random.default_rng(400 + S['seed'])
    for li_, l in enumerate(TALK):
        who = l['who']; oth = 'her' if who == 'him' else 'him'; sg = 1 if who == 'him' else -1; s_, e_ = l['start'], l['start'] + l['seconds']
        u_ = float(r_.uniform(.8, 1.2)); ACT[who].append(dict(do='lean', at=s_ - .25, to=e_ + .35, deg=S['fwd_' + who] * S['body'] * u_ * (S['fwd_wide'] if S['edit'] and li_ % 4 == 0 else 1), side=sg * S['body'] * u_ * (S['lean_her'] if who == 'her' else S['lean_him']), fade=.7))      # fwd: lean toward the lens instead of across the room, so the face stays over the same part of the room
        if S['lean_back']: ACT[oth].append(dict(do='lean', at=s_ + .2, to=e_ + .2, deg=0, side=sg * S['body'] * S['lean_back'] * (S['lean_her'] if oth == 'her' else 1), fade=.8))
        if who == 'him' and (S['hands_up'] or S['hands_fwd']):      # his clasped hands come up off the table and toward her as he presses his point, and go back down (kept low: up at his face they hide his mouth)
            for q in ('l', 'r'): ACT['him'].append(dict(do='reach', at=s_, to=e_, hand=q, by=(S['hands_fwd'], -S['hands_up'], .02 if S['hands_up'] else 0), fade=.6))
        if who == 'him' and S['glass'] and r_.uniform() < .6:      # she holds her glass closer while she listens
            ACT['her'].append(dict(do='reach', at=s_ + .4, to=e_, hand='r', by=(.02, -S['glass'], .02), fade=.7))
t_, b_ = S['turn'], S['brow']
for a in ACT['him'] + ACT['her']:
    for q in ('yaw', 'pitch', 'deg'):
        if q in a and a['do'] in ('look', 'nod', 'shake'): a[q] *= t_ * ((S['nod_her'] if a['do'] == 'nod' and S['nod_her'] is not None else S['turn_her']) if any(a is b_ for b_ in ACT['her']) else (S['turn_him'] if a['do'] == 'look' else 1))      # her nods can be kept small on their own: a deep nod drops her cheek into shadow and reads as a blink      # her moves are small: a bigger turn reads above the tracker's own wobble
    if a['do'] == 'look' and 'pitch' in a and any(a is b_ for b_ in ACT['her']): a['pitch'] *= S['pitch_her']      # how far she looks down: looking down moves her chest out of the place the picture had it
    if a['do'] == 'face': a['brow'] = a.get('brow', 0) * b_
for w_, c_, d_ in (('him', S['cheat_him'], 0.0), ('her', S['cheat_her'], S['tilt_her'])):       # cheat to camera: each actor's resting head is turned a little toward the lens, as in a film single; every look keeps that offset. tilt: her head rests a little lower, as in the picture (measured: keeps the light on her face as it was)
    if c_ or d_:
        for a in ACT[w_]:
            if a['do'] == 'look': a['yaw'] = a.get('yaw', 0) + c_; a['pitch'] = a.get('pitch', 0) + d_
        ACT[w_].insert(0, dict(do='look', at=0, yaw=c_, pitch=d_))      # first, so later looks build on it
if os.environ.get('PROBE_HER'):            # tuning only: hold her in one pose for the whole clip
    _pz = json.loads(os.environ['PROBE_HER']); ACT['her'] = [dict(do='rest', hand='l'), dict(do='rest', hand='r'), dict(do='eyes', at=0, x=-.3, y=0), dict(do='look', at=0, yaw=_pz['yaw'], pitch=_pz['pitch'])]
MOVES = {w: [('head', int(a['at'] * FPS), int((a['at'] + (BEAT * a.get('times', 1) if a['do'] in ('nod', 'shake') else 1.0)) * FPS)) for a in ACT[w] if a['do'] in ('look', 'nod', 'shake') and a['at'] > 0] for w in ACT}
json.dump(MOVES, open(OUT[:-4] + '.moves.json', 'w')); json.dump(S, open(OUT[:-4] + '.settings.json', 'w'))
F = {w: perform(A_, ACT[w], N, FPS, seed=sd + (S['seed'] if (SEC >= 20 or os.environ.get('LONG')) else 0), hold=S['hold'], lips=MOUTH[w][0] if w in MOUTH else None, look=S['look'], nod_snap=S['nod_snap'], seated_side=S['seated_side'], lean_hz=S['lean_hz'], head_level=S['head_level']) for w, A_, sd in (('him', HIM, 3), ('her', HER, 5))}
shot = Shot('both', 0, SEC, 'wide', at=(640, 330), grow=S['grow'])
CEN = {w: (float(A_.k[23:91, 0].mean()), float(A_.k[23:91, 1].mean()) + 40) for w, A_ in (('him', HIM), ('her', HER))}
if os.environ.get('PROBE_HER'): shot = Shot('her', 0, SEC, 'medium', at=CEN['her'], grow=1.0)      # a still medium of her, for measuring how a pose reads (tuning only)
ev = lambda x: round(x * FPS / 2) * 2 / FPS                                     # cuts on even frames, where the tracker reads
if S['edit'] and TALK:          # cut like a film: open wide on the first line, then each speaker in a closer shot for their line, and a reaction to finish
    T_ = TALK; SH = [Shot(T_[0]['who'], 0, ev(T_[1]['start'] - .2), 'wide', at=(640, 330), grow=S['wide_grow'] or 1.03, zoom=S['wide_zoom'], why='both of them, his first line')]
    for i, l in enumerate(T_[1:], 1):
        end = ev(T_[i + 1]['start'] - .2) if i + 1 < len(T_) else ev(l['start'] + l['seconds'] + .6)
        SH.append(Shot(l['who'], SH[-1].end, end, ((S['size_him'] or S['size']) if l['who'] == 'him' else S['size']) if i % 4 else 'wide', at=None if i % 4 else (640, 330), grow=1.04 if i % 4 else (S['wide_grow'] or 1.04), zoom=1.0 if i % 4 else S['wide_zoom'], why='the speaker'))
    left = SEC - SH[-1].end; other = 'him' if T_[-1]['who'] == 'her' else 'her'
    if left > 6.4: SH.append(Shot(other, SH[-1].end, ev(SH[-1].end + left / 2), S['size'], grow=1.03, why='his reaction')); SH.append(Shot(T_[-1]['who'], SH[-1].end, SEC, 'wide', at=(640, 330), grow=S['wide_grow'] or 1.02, zoom=S['wide_zoom'], why='the table'))
    else: SH.append(Shot(other, SH[-1].end, SEC, S['size'], grow=1.03, why='his reaction'))
    bad = story.check(SH, [dict(who=l['who'], start=l['start'], words=[(l['start'], l['start'] + l['seconds'], 'line')]) for l in T_], SEC); print('edit:', bad or 'holds', flush=True)
else: SH = [shot]
def framing(i):
    t = i / FPS; s_ = next((q for q in SH if q.start <= t < q.end), SH[-1]); return SH.index(s_), story.frame(s_, (t - s_.start) / max(s_.end - s_.start, 1e-6), CEN.get(s_.who, (640, 330)))
def skin_match(img, A, now, mask, k):
    """Skin-tone continuity, as a colourist matches a face across shots: the same parts of the face (cheeks, nose, forehead, chin)
    keep the colour they have in the start picture when the head turns, so a turn does not read as a change of light.
    Offsets are measured on small patches tied to the face points, spread smoothly over the face and applied with strength k (0..1)."""
    ref = A.k[23:91, :2]; w = float(np.linalg.norm(now[0] - now[16])); up = now[27] - now[8]; up0 = ref[27] - ref[8]
    spots = lambda q, u: [(q[31] + q[2]) / 2, (q[35] + q[14]) / 2, (q[27] + q[30]) / 2, (q[19] + q[24]) / 2 + u * .12, q[8] + u * .12, (q[48] + q[2]) / 2, (q[54] + q[14]) / 2]
    H, W_ = img.shape[:2]; r = max(int(.06 * w), 3); L0 = cv2.cvtColor(A.rgb, cv2.COLOR_RGB2LAB).astype(np.float32); L1 = cv2.cvtColor(img, cv2.COLOR_RGB2LAB).astype(np.float32); cs, ds = [], []
    for a, b in zip(spots(now, up), spots(ref, up0)):
        xa, ya, xb, yb = int(a[0]), int(a[1]), int(b[0]), int(b[1])
        if not (r <= xa < W_ - r and r <= ya < H - r and r <= xb < W_ - r and r <= yb < H - r): continue
        if mask[ya, xa] < .5 or mask[yb, xb] < .5: continue                                 # both patches must be on the person, never the room
        d = L0[yb - r:yb + r, xb - r:xb + r].reshape(-1, 3).mean(0) - L1[ya - r:ya + r, xa - r:xa + r].reshape(-1, 3).mean(0); cs.append(a); ds.append(np.clip(d, [-25, -8, -8], [25, 8, 8]))
    if not cs: return img
    x0, y0 = np.clip(now.min(0) - .3 * w, 0, [W_ - 1, H - 1]).astype(int); x1, y1 = np.clip(now.max(0) + .3 * w, 0, [W_ - 1, H - 1]).astype(int)
    yy, xx = np.mgrid[y0:y1 + 1, x0:x1 + 1].astype(np.float32); g = np.stack([np.exp(-((xx - c[0]) ** 2 + (yy - c[1]) ** 2) / (2 * (.28 * w) ** 2)) for c in cs]); fld = np.tensordot(np.array(ds), g / np.maximum(g.sum(0), 1e-6), (0, 0)).transpose(1, 2, 0)
    hull = np.zeros((H, W_), np.uint8); cv2.fillConvexPoly(hull, cv2.convexHull(now.astype(np.int32)), 1); hull = cv2.GaussianBlur(hull.astype(np.float32), (0, 0), .06 * w) * (mask > .5)
    m = (hull[y0:y1 + 1, x0:x1 + 1] * k)[..., None]; L1[y0:y1 + 1, x0:x1 + 1] += fld * m
    return cv2.cvtColor(np.clip(L1, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
def project(A, M, pts):
    """Where the plan puts face points on the drawn picture: through the head bone, as draw() does."""
    X = np.array([A.p3(p) for p in pts]); q = X @ M['head'][:, :3].T + M['head'][:, 3]; return q[:, :2] / q[:, 2:] * A.f + [A.w / 2, A.h / 2]
plan = {w: dict(face=[], lid=[], brow=[], room=[]) for w in ('him', 'her')}
ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '1280x720', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'slow', '-crf', '15' if SEC < 20 else '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], stdin=subprocess.PIPE)
t0 = time.time()
for i in range(N):
    Mw, fw = F['her'][i]; Mm, fm = F['him'][i]
    bg = HER.draw(Mw, HER.face(**fw), page=EMPTY)[0]
    pic = HIM.draw(Mm, HIM.face(**fm), page=bg)[0]
    for w_, A_, M_ in (('her', HER, Mw), ('him', HIM, Mm)):
        if S['skin_' + w_]: pic = skin_match(pic, A_, project(A_, M_, A_.k[23:91, :2]), MK[w_], S['skin_' + w_])
    si, A2 = framing(i) if S['edit'] else (0, story.frame(shot, i / (N - 1), (640, 330))); out = story.grade(cv2.warpAffine(pic, A2, (1280, 720), flags=cv2.INTER_LANCZOS4 if SH[si].size != 'wide' else cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), i, S['grain'])
    ff.stdin.write(out.tobytes())
    for w, A, M, fc in (('her', HER, Mw, fw), ('him', HIM, Mm, fm)):
        p = project(A, M, A.k[23:91, :2]); plan[w]['face'].append(cv2.transform(p[None], A2)[0]); plan[w]['lid'].append(fc['blink']); plan[w]['brow'].append(fc['brow']); plan[w]['room'].append(A2)
    if i % 24 == 0: print('frame', i, round(time.time() - t0, 1), 's', flush=True)
ff.stdin.close(); ff.wait()
if TALK:                        # one room tone under both voices; the voices sit where they were spoken on the scene's clock
    import wave
    pcm = lambda f: np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', f, '-ac', '1', '-ar', '48000', '-f', 'f32le', '-'], capture_output=True).stdout, np.float32)
    y = story.mix([dict(who=l['who'], start=l['start'], pcm=pcm(l['path'])) for l in TALK], SH, SEC); wv = OUT[:-4] + '.wav'
    h = wave.open(wv, 'wb'); h.setnchannels(1); h.setsampwidth(2); h.setframerate(48000); h.writeframes((np.clip(y, -1, 1) * 32000).astype(np.int16).tobytes()); h.close()
    tmp = OUT[:-4] + '.av.mp4'; subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', OUT, '-i', wv, '-c:v', 'copy', '-af', 'loudnorm=I=-16:TP=-1.5', '-ar', '48000', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', tmp], check=True); os.replace(tmp, OUT); os.remove(wv)
    json.dump([dict(who=l['who'], start=l['start'], seconds=l['seconds'], text=l['text']) for l in TALK], open(OUT[:-4] + '.lines.json', 'w'), indent=1)
np.savez_compressed(OUT[:-4] + '.plan.npz', **{f'{w}_{k}': np.array(v) for w in plan for k, v in plan[w].items()}, her_mask=MK['her'], him_mask=MK['him'], **{w + '_mouth': MOUTH[w][1] for w in MOUTH}, her_k=HER.k, him_k=HIM.k, shots=np.array([[s_.start, s_.end] for s_ in SH]), shot_who=np.array([s_.who for s_ in SH]), shot_size=np.array([s_.size for s_ in SH]))
print(json.dumps(dict(out=OUT, frames=N, seconds_per_frame=round((time.time() - t0) / N, 2))))
