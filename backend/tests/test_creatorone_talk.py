"""Does counting the mouth extra, and joining voice and picture, make a mouth follow a voice? Tested on a drawn face, where the right answer is known. Does not open any CreatorOne model.
Run: python tests/test_creatorone_talk.py [--train]"""
import json, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import cv2, numpy as np, torch, torch.nn as nn
from creatorone_talk import JointBlock, clock, latent_mask, mouth_box, talk_loss
from creatorone_talk.joint import _turn
torch.set_num_threads(2); res = []
def check(n, ok, d=''): res.append(bool(ok)); print(('[PASS] ' if ok else '[FAIL] ') + n + ('' if ok else f' - {d}'), flush=True)
S, T = 48, 12
def scene(r):
    """a face with its own colours, size and place; a mouth that opens with the voice; a background that moves on its own"""
    n = T * 4; e = np.zeros(n + 40); k = 0
    while k < n: l = int(r.integers(5, 13)); e[k:k + l] = np.sin(np.linspace(0, np.pi, l)) * (r.random() < .75) * r.uniform(.5, 1); k += l + int(r.integers(0, 5))
    e = e[:n].astype(np.float32); op = e.reshape(T, 4).mean(1); f = int(r.integers(9, 12)); x, y = r.uniform(16, 32), r.uniform(16, 27); skin, bg, vx = r.uniform(.5, .9), r.uniform(.1, .5), r.uniform(-1.5, 1.5); V = np.zeros((T, S, S), np.float32); B = []; g = r.random((5, 9)).astype(np.float32); G = cv2.resize(g, (96, S), interpolation=cv2.INTER_CUBIC)
    for i in range(T):
        im = bg + .5 * G[:, int(24 + vx * i * 1.5):][:, :S]; im = np.ascontiguousarray(im); cx, cy = x + np.sin(i * .5) * .8, y; q = lambda a: int(round(a * 16)); cv2.ellipse(im, (q(cx), q(cy)), (q(f), q(f * 1.25)), 0, 0, 360, float(skin), -1, cv2.LINE_AA, 4)
        for s in (-1, 1): cv2.circle(im, (q(cx + s * f * .4), q(cy - f * .25)), q(1.3), .05, -1, cv2.LINE_AA, 4)
        cv2.ellipse(im, (q(cx), q(cy + f * .62)), (q(f * .38), q(.5 + 2.8 * op[i])), 0, 0, 360, .02, -1, cv2.LINE_AA, 4); V[i] = im; B.append(mouth_box((cx - f, cy - f * 1.25, 2 * f, 2.5 * f)))
    a = np.stack([e, np.r_[0, np.diff(e)], e ** 2, np.ones(n)], 1) + r.normal(0, .03, (n, 4)); return V * 2 - 1, a.astype(np.float32), B, op
# ---- the pieces
m = latent_mask([(32, 16, 64, 32)] * 4 + [None] * 4, 8, (128, 256), (2, 16, 32)); check('the mouth lands on the right cells of the small picture', m.shape == (2, 1, 16, 32) and m[0].sum() == 32 and m[0, 0, 2:6, 4:12].min() == 1 and m[1].sum() == 0)
check('a mouth smaller than one cell is still counted', 0 < latent_mask([(100, 60, 5, 3)], 1, (128, 256), (1, 8, 16)).sum() < 1); p, q = torch.randn(2, 8, 1, 16, 32), torch.randn(2, 8, 1, 16, 32); mk = latent_mask([(32, 16, 64, 32)] * 8, 8, (128, 256), (8, 16, 32))[None]
check('with extra 0, or no mouth in view, it is exactly the ordinary loss', talk_loss(p, q, mk, 0) == ((p - q) ** 2).mean() == talk_loss(p, q, mk * 0, 5.)); w = p.clone(); w[..., 3, 6] += 3; w2 = p.clone(); w2[..., 12, 20] += 3; check('the same mistake costs more at the mouth than on the wall', talk_loss(w, p, mk) > 5 * talk_loss(w2, p, mk))
c = clock(torch.tensor([0., .5, 1.]), 16); u = torch.randn(1, 16); d = lambda i, j: float((_turn(u, c[i:i + 1]) * _turn(u, c[j:j + 1])).sum()); check('the clock sees time differences, not positions', abs(d(0, 1) - d(1, 2)) < 1e-4); b = JointBlock(32, gated=True); v, a = torch.randn(1, 6, 32), torch.randn(1, 9, 32); cv, ca = clock(torch.arange(6) / 24, 8), clock(torch.arange(9) / 96, 8); z = b(v, a, cv, ca); check('added to a trained model it changes nothing at first', torch.equal(z[0], v) and torch.equal(z[1], a))
# ---- does it work: a small model learns to draw the talking face from noise
class Small(nn.Module):
    def __init__(s, joint=True, d=96, L=3, P=6):
        super().__init__(); s.P, s.g, s.j = P, S // P, joint; s.i = nn.Linear(P * P * 2, d); s.a = nn.Linear(4, d); s.pos = nn.Parameter(torch.randn(1, 1, s.g ** 2, d) * .02); s.t = nn.Sequential(nn.Linear(16, d), nn.GELU(), nn.Linear(d, d)); s.b = nn.ModuleList(JointBlock(d) for _ in range(L)); s.o = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, P * P)); s.cv = clock(torch.arange(T).float().repeat_interleave(s.g ** 2) / 24, d // 4); s.ca = clock((torch.arange(T * 4).float() - 1.5) / 96, d // 4)
    def cut(s, x): B = x.shape[0]; return x.view(B, T, s.g, s.P, s.g, s.P).permute(0, 1, 2, 4, 3, 5).reshape(B, T, s.g ** 2, -1)
    def forward(s, x, t, first, a):
        B = len(x); r = first[:, None].expand(-1, T, -1, -1); v = s.i(torch.cat([s.cut(x), s.cut(r)], -1)) + s.pos; e = s.t(torch.cat([(t[:, None] * 2. ** torch.arange(8)).cos(), (t[:, None] * 2. ** torch.arange(8)).sin()], 1))[:, None]; v = v.flatten(1, 2) + e; y = s.a(a if s.j else a * 0) + e
        for b in s.b: v, y = b(v, y, s.cv, s.ca)
        return s.o(v).view(B, T, s.g, s.g, s.P, s.P).permute(0, 1, 2, 4, 3, 5).reshape(B, T, S, S)
def learn(extra, joint, seed, steps):
    torch.manual_seed(seed); r = np.random.default_rng(seed); N = Small(joint); o = torch.optim.AdamW(N.parameters(), 2e-3, weight_decay=.01)
    for k in range(steps):
        for g in o.param_groups: g['lr'] = 2e-3 * min(1, k / 100) * (.05 + .95 * (.5 + .5 * np.cos(np.pi * k / steps)))
        D = [scene(r) for _ in range(12)]; x = torch.from_numpy(np.stack([d[0] for d in D])); a = torch.from_numpy(np.stack([d[1] for d in D])); M = torch.stack([latent_mask(d[2], T, (S, S), (T, S, S))[:, 0] for d in D]); n = torch.randn_like(x); t = torch.sigmoid(torch.randn(12)); z = (1 - t)[:, None, None, None] * n + t[:, None, None, None] * x; loss = talk_loss(N(z, t, x[:, 0], a), x - n, M, extra); o.zero_grad(); loss.backward(); nn.utils.clip_grad_norm_(N.parameters(), 1.); o.step()
    return N.eval()
@torch.no_grad()
def judge(N, count=48, steps=12):
    """new faces and new voices: does the drawn mouth open when the voice does, and is the rest of the picture still right?"""
    r = np.random.default_rng(999); D = [scene(r) for _ in range(count)]; x = torch.from_numpy(np.stack([d[0] for d in D])); a = torch.from_numpy(np.stack([d[1] for d in D])); torch.manual_seed(5); z = torch.randn_like(x)
    for i in range(steps): z = z + N(z, torch.full((count,), i / steps), x[:, 0], a) / steps
    C, E = [], []
    for g, d in zip(z.numpy(), D):
        W = latent_mask(d[2], T, (S, S), (T, S, S))[:, 0].numpy(); mo = [(np.clip(-g[i], 0, 1) * W[i]).sum() for i in range(1, T)]; op = d[3][1:]
        if op.std() > .1: C.append(np.corrcoef(mo, op)[0, 1] if np.std(mo) > 1e-4 else 0)
        E.append((((g - d[0]) ** 2) * (1 - W)).sum() / (1 - W).sum())
    return round(float(np.mean(C)), 3), round(float(np.mean(E)), 4)
if '--train' in sys.argv:
    st = int(os.environ.get('STEPS', 900)); out = {}
    for name, ex, jo in (('no voice', 5., False), ('voice, mouth counted normally', 0., True), ('voice, mouth counted 2 extra', 2., True), ('voice, mouth counted 5 extra', 5., True)):
        q = []; t0 = time.time()
        for seed in (0, 1): q.append(judge(learn(ex, jo, seed, st)))
        out[name] = q; print(name, 'mouth follows voice:', [x[0] for x in q], ' error in the rest:', [x[1] for x in q], f'{time.time() - t0:.0f} s', flush=True)
    me = lambda n, i: np.mean([x[i] for x in out[n]]); check('without the voice the mouth does not follow it', abs(me('no voice', 0)) < .25, out); check('with the voice joined in, it does', me('voice, mouth counted 5 extra', 0) > .7, out); check('counting the mouth extra beats counting it normally', me('voice, mouth counted 5 extra', 0) > me('voice, mouth counted normally', 0) + .03, out); check('the rest of the picture is not much worse for it', me('voice, mouth counted 5 extra', 1) < 1.25 * me('voice, mouth counted normally', 1), out)
print(f'\n{sum(res)}/{len(res)} passed'); sys.exit(0 if all(res) else 1)
