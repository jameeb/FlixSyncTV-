"""Unit tests: python -m pytest -q tests/test_physgeo.py  (or python tests/test_physgeo.py)"""
import sys, os, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physgeo.scene import make_clip, project
from physgeo import perception as P, taxonomy as TX, model as M, evaluate as EV
from physgeo.train import fold_student, MODEL, LINKS

torch.set_num_threads(2)


def _x(B=2):
    x = torch.randn(B, 12, 3, 32, 32); m = torch.zeros(B, 12); m[:, :2] = 1
    return x, x * m[:, :, None, None, None], m, torch.rand(B)


def test_scene_deterministic_and_consistent():
    a, b = make_clip(7, 48, 48, 8), make_clip(7, 48, 48, 8)
    assert np.array_equal(a['rgb'], b['rgb'])
    uv, z = project(a['K'], a['R'][3], a['t'][3], a['centres'][3])     # object centres project inside their masks
    for k, (u, v) in enumerate(uv):
        if 0 <= u < 48 and 0 <= v < 48:
            assert a['inst'][3][int(v), int(u)] > 0          # each centre lands on an object (itself or an occluder)


def test_pointmap_roundtrip():
    c = make_clip(3, 40, 40, 4)
    pm = P.pointmap(c['depth'], c['K'], c['R'], c['t']); valid = (c['depth'] > 0) & (c['depth'] < 29.0)
    assert np.abs(pm[valid] - c['xyz'][valid]).max() < 1e-3


def test_encodings_shapes_range():
    c = make_clip(11, 64, 64, 8)
    for mod, src in [('seg', 'reference'), ('seg', 'annotator'), ('pointmap', 'reference'), ('tracks', 'annotator'), ('unified', 'reference'), ('unified', 'annotator')]:
        v = P.annotate(c, mod, src); assert v.shape == c['rgb'].shape and v.min() >= 0 and v.max() <= 1


def test_unified_colour_fixed_per_point():
    c = make_clip(4, 64, 64, 6); v = P.annotate(c, 'unified', 'reference')
    allc = {tuple(np.round(p, 4)) for f in v for p in f[f.sum(-1) > 0]}
    assert 0 < len(allc) <= 600              # colours come from the fixed per-point palette (600 points), never recomputed


def test_dual_zero_init_preserves_rgb_exactly():
    torch.manual_seed(0); b = M.VideoDiT(**MODEL); ds = M.DualStream(b, LINKS)
    x, cond, m, t = _x(); o = b(x, cond, m, t); orgb, _ = ds(x, torch.randn_like(x), cond, m, t)
    assert torch.equal(o, orgb)


def test_links_receive_gradient():
    torch.manual_seed(0); ds = M.DualStream(M.VideoDiT(**MODEL), LINKS); x, cond, m, t = _x()
    o_r, o_p = ds(x, torch.randn_like(x), cond, m, t); (o_r.pow(2).mean() + o_p.pow(2).mean()).backward()
    assert all(l.weight.grad.abs().sum() > 0 for l in ds.p2r.values())


def test_student_fold_exact_when_links_zero():
    torch.manual_seed(0); ds = M.DualStream(M.VideoDiT(**MODEL), LINKS)
    with torch.no_grad(): ds.e_rgb.normal_(0, 0.1); ds.tok_rgb.normal_(0, 0.1)
    st = fold_student(ds); x, cond, m, t = _x()
    assert torch.allclose(st(x, cond, m, t), ds(x, torch.randn_like(x), cond, m, t)[0], atol=1e-5)
    assert sum(p.numel() for p in st.parameters()) == sum(p.numel() for p in ds.base.parameters())


def test_relation_loss():
    f = torch.randn(2, 4, 8, 16); assert M.relation_distill_loss(f, f).item() < 1e-6
    assert M.relation_distill_loss(torch.randn_like(f), f).item() > 0.1
    assert M.relation_distill_loss(f * 3.0, f).item() < 1e-5          # scale invariant (cosine relations)


def test_irbl_upweights_rare():
    Y = np.zeros((100, len(TX.PRIMITIVES))); Y[:, 0] = 1; Y[:5, 1] = 1
    p, irl = TX.irbl_weights(Y)
    assert p[:5].mean() > 10 * p[5:].mean() and abs(p.sum() - 1) < 1e-9


def test_caption_scores():
    s = TX.score_caption('A glass of water falls and shatters while candle flames flicker')
    assert s['liquid_motion'] == 4 and s['gravity_falling'] == 4 and s['combustion'] == 4 and s['melting'] == 1


def test_category_map_covers_request():
    assert len(TX.CATEGORY_MAP) == 8 and all(p in TX.PRIMITIVES for v in TX.CATEGORY_MAP.values() for p in v)


def test_eval_perfect_is_zero():
    c = make_clip(5, 32, 32, 12); r = EV.clip_metrics(c['rgb'], c['rgb'])
    assert r['traj_err_px'] in (0.0,) or np.isnan(r['traj_err_px']); assert r['vanish_rate'] == 0 and r['psnr'] > 90


def test_studio_v3_roundtrip(tmp_path=None):
    import tempfile
    from physgeo import studio_v3 as SV
    c = make_clip(9, 48, 48, 8, cam='orbit'); d = tempfile.mkdtemp()
    s = SV.from_studio_export(SV.to_studio_export(c, d), rgb=c['rgb'])
    assert np.allclose(s['R'], c['R']) and np.allclose(s['t'], c['t']) and np.array_equal(s['inst'], np.clip(c['inst'], 0, None))
    pm = P.pointmap(s['depth'], s['K'], s['R'], s['t']); v = (c['depth'] > 0) & (c['depth'] < 29)
    assert np.abs(pm[v] - c['xyz'][v]).max() < 1e-3
    assert SV.camera_motion_strength(s)['mean_rotation'] > 0


if __name__ == '__main__':
    fs = [v for k, v in dict(globals()).items() if k.startswith('test_')]
    for f in fs: f(); print('PASS', f.__name__)
    print(f'{len(fs)}/{len(fs)} passed')
