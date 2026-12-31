"""VISTA physics and geometry (MMPhysVideo adaptation, vista/physgeo). CPU only, no model files.
Run: python tests/test_vista_physgeo.py        (EXAM=96 for the full judge exam; default 12 clips)"""
import os, sys, tempfile, subprocess
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np, torch, cv2
from vista.physgeo.scene import make_clip, project, simulate, camera_path, render
from vista.physgeo import perception as P, taxonomy as TX, model as M, evaluate as EV, studio_v3 as SV, judge as J
from vista.physgeo.train import fold_student, MODEL, LINKS
torch.set_num_threads(2); res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" - {d}"), flush=True)
def _x(B=2):
    x = torch.randn(B, 12, 3, 32, 32); m = torch.zeros(B, 12); m[:, :2] = 1; return x, x * m[:, :, None, None, None], m, torch.rand(B)

a, b = make_clip(7, 48, 48, 8), make_clip(7, 48, 48, 8); check("test scenes are exactly repeatable", np.array_equal(a['rgb'], b['rgb']))
c = make_clip(3, 40, 40, 4); v = (c['depth'] > 0) & (c['depth'] < 29); pm = P.pointmap(c['depth'], c['K'], c['R'], c['t'])
check("point maps rebuild the scene's 3D points from depth and camera", np.abs(pm[v] - c['xyz'][v]).max() < 1e-3)
c = make_clip(11, 64, 64, 8); ok = all(P.annotate(c, m_, s_).shape == c['rgb'].shape for m_, s_ in [('seg', 'reference'), ('seg', 'annotator'), ('pointmap', 'reference'), ('tracks', 'annotator'), ('unified', 'reference'), ('unified', 'annotator')])
check("every perception video is a normal 3-channel video, so the existing VAE encodes it unchanged", ok)
u = P.annotate(make_clip(4, 64, 64, 6), 'unified', 'reference'); cols = {tuple(np.round(p, 4)) for f in u for p in f[f.sum(-1) > 0]}
check("each tracked point keeps one colour for the whole clip (identity)", 0 < len(cols) <= 600, len(cols))
torch.manual_seed(0); base = M.VideoDiT(**MODEL); ds = M.DualStream(base, LINKS); x, cond, m, t = _x()
check("the perception branch starts switched off: RGB output identical to the model before it", torch.equal(base(x, cond, m, t), ds(x, torch.randn_like(x), cond, m, t)[0]))
o_r, o_p = ds(x, torch.randn_like(x), cond, m, t); (o_r.pow(2).mean() + o_p.pow(2).mean()).backward()
check("and its links learn from the first step", all(l.weight.grad.abs().sum() > 0 for l in ds.p2r.values()))
with torch.no_grad(): ds.e_rgb.normal_(0, .1); ds.tok_rgb.normal_(0, .1)
st = fold_student(ds); check("the single-stream student matches the teacher exactly at start and is the original size (no extra cost)",
    torch.allclose(st(x, cond, m, t), ds(x, torch.randn_like(x), cond, m, t)[0], atol=1e-5) and sum(p.numel() for p in st.parameters()) == sum(p.numel() for p in ds.base.parameters()))
f = torch.randn(2, 4, 8, 16); check("relation distillation is zero on identical features and ignores scale", M.relation_distill_loss(f, f) < 1e-6 and M.relation_distill_loss(3 * f, f) < 1e-5 and M.relation_distill_loss(torch.randn_like(f), f) > .1)
Y = np.zeros((100, len(TX.PRIMITIVES))); Y[:, 0] = 1; Y[:5, 1] = 1; p_, _ = TX.irbl_weights(Y); check("the balanced sampler gives rare physics more turns", p_[:5].mean() > 10 * p_[5:].mean())
s = TX.score_caption('A glass of water falls and shatters while candle flames flicker'); check("physics asked for by the shot's words is found", s['liquid_motion'] == 4 and s['gravity_falling'] == 4 and s['combustion'] == 4 and s['melting'] == 1)
check("all 8 requested physics categories are covered", len(TX.CATEGORY_MAP) == 8 and all(p in TX.PRIMITIVES for q in TX.CATEGORY_MAP.values() for p in q))
c = make_clip(9, 48, 48, 8, cam='orbit'); d = tempfile.mkdtemp(); sv = SV.from_studio_export(SV.to_studio_export(c, d), rgb=c['rgb'])
check("a 3D Studio reference track gives exact geometry and camera", np.allclose(sv['R'], c['R']) and np.abs(P.pointmap(sv['depth'], sv['K'], sv['R'], sv['t'])[v2 := (c['depth'] > 0) & (c['depth'] < 29)] - c['xyz'][v2]).max() < 1e-3)

# judge exam: real clips must pass, copies with a subject made to vanish or teleport must fail
def scene(seed, kind, res=128, T=12, k=6):
    rng = np.random.default_rng(seed); n = int(rng.integers(1, 4)); cam = rng.choice(['static', 'static', 'orbit', 'dolly', 'crane'])
    Pp, S, rad, mass, e, ev = simulate(rng, n, T); Rs, ts, _ = camera_path(rng, T, cam); Pp = Pp.copy()
    if kind == 'vanish': Pp[k:, 0, 1] = -10
    if kind == 'teleport': Pp[k:, 0, 0] += np.where(Pp[k, 0, 0] > 0, -2.2, 2.2)
    return render(Pp, S, rad, Rs, ts, res, res)[0]
N = int(os.environ.get('EXAM', 12)); fa = det_v = det_t = 0
for sd in range(910000, 910000 + N):
    fa += bool(J.analyse(scene(sd, None))['faults']); det_v += bool(J.analyse(scene(sd, 'vanish'))['faults']); det_t += bool(J.analyse(scene(sd, 'teleport'))['faults'])
print(f"   exam on {N} clips: false alarms {fa}, vanish caught {det_v}, teleport caught {det_t}")
check("the physics judge catches most vanishing subjects", det_v >= .85 * N, det_v)
check("and most teleports", det_t >= .5 * N, det_t)
check("with false alarms on at most a quarter of real clips", fa <= .25 * N, fa)

# wired into VISTA: the judge answers through a real video file
with tempfile.TemporaryDirectory() as d:
    def write(rgb, path):
        w = cv2.VideoWriter(path, cv2.VideoWriter_fourcc(*'mp4v'), 8, (rgb.shape[2], rgb.shape[1]))
        for fr in rgb: w.write(cv2.cvtColor((fr * 255).astype(np.uint8), cv2.COLOR_RGB2BGR))
        w.release()
    write(scene(910003, 'vanish', res=256), d + '/bad.mp4')
    from vista.judges import Judges
    J_ = Judges(cfg=None); check("VISTA's judges include the physics judge", 'physics' in J_.all())
    r = J_.physics({'video': d + '/bad.mp4', 'prompt': 'a red ball falls and bounces'})
    check("it fails a take where a subject vanishes, with the frame and what the words asked for", r['choice'] == 'fail' and r['evidence']['physics_asked'].get('gravity_falling') == 4, r['reason'])
    check("its objection alone sends the take to a person rather than refusing it (confidence x default trust under SURE)", r['confidence'] * .5 < .35)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
