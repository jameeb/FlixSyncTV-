"""Test-bed training / evaluation for the physics-and-geometry branch (CPU).
  python -m physgeo.train pretrain  --data D --out R            -> R/champion.pt (RGB-only stand-in champion)
  python -m physgeo.train arm NAME  --data D --out R            -> R/NAME.pt
  python -m physgeo.train eval NAME --data D --out R            -> R/eval_NAME.json
Arms are defined in ARMS; every arm starts from the same champion and sees the same data order (except the IRBL arm)."""
import sys, os, json, time, argparse, hashlib, resource, numpy as np, torch, torch.nn.functional as F
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from physgeo.model import VideoDiT, DualStream, Projector, relation_distill_loss, add_noise, sample
from physgeo import taxonomy as TX, evaluate as EV

NCOND = 2; S = 1200
MODEL = dict(d=96, depth=6, heads=4, patch=4)
LINKS = (1, 3, 5)
ARMS = {
    'F0_rgb_continue':      dict(mode='rgb', steps=S),
    'F0x2_rgb_continue':    dict(mode='rgb', steps=2 * S),
    'F7_rgb_irbl':          dict(mode='rgb', steps=S, sampler='irbl'),
    'F1_dual_seg':          dict(mode='dual', steps=S, percep='seg_reference'),
    'F2_dual_pointmap':     dict(mode='dual', steps=S, percep='pointmap_reference'),
    'F3_dual_tracks':       dict(mode='dual', steps=S, percep='tracks_annotator'),
    'F4_dual_unified_ref':  dict(mode='dual', steps=S, percep='unified_reference'),
    'F5_dual_unified_cpu':  dict(mode='dual', steps=S, percep='unified_annotator'),
    'F6_student_from_F4':   dict(mode='student', steps=S // 3, teacher='F4_dual_unified_ref'),
    # added after F4/F5/F6 results were seen (post-hoc, labelled as such in the report); gates unchanged
    'F6b_student_from_F5':  dict(mode='student', steps=S // 3, teacher='F5_dual_unified_cpu', teacher_percep='unified_annotator'),
}


def load(path, keys):
    z = np.load(path)
    return {k: torch.from_numpy(z[k]).permute(0, 1, 4, 2, 3).float().div(127.5).sub(1) for k in keys}


def sha(p):
    h = hashlib.sha256(); h.update(open(p, 'rb').read()); return h.hexdigest()


def rss_gb(): return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6


def cond_of(x):
    m = torch.zeros(x.shape[0], x.shape[1]); m[:, :NCOND] = 1
    return x * m[:, :, None, None, None], m


def lr_at(step, base, warm=100): return base * min(1.0, (step + 1) / warm)


def fold_student(dual: DualStream):
    """Single-stream student initialised from the teacher: shared blocks copied, RGB modality embeddings folded
    exactly into the timestep-MLP bias and spatial position embedding, links dropped."""
    b = VideoDiT(**MODEL); b.load_state_dict(dual.base.state_dict())
    with torch.no_grad():
        b.temb[2].bias += dual.e_rgb; b.pos_s += dual.tok_rgb
    return b


def train(name, cfg, data, out, base_ckpt, log):
    torch.manual_seed(1234); rng = np.random.default_rng(0)
    keys = ['rgb'] + ([cfg['percep']] if cfg['mode'] == 'dual' else [])
    D = load(f'{data}/train.npz', keys); N = D['rgb'].shape[0]
    if cfg.get('sampler') == 'irbl':
        meta = json.load(open(f'{data}/train.json'))['meta']
        Y = TX.binarize([m['scores_annot'] for m in meta]); smp = TX.IRBLSampler(Y, seed=0)
        draw = lambda: smp.sample(8)
    else:
        draw = lambda: rng.integers(0, N, 8)
    base = VideoDiT(**MODEL)
    if base_ckpt: base.load_state_dict(torch.load(base_ckpt)['model'])
    teacher = proj = None
    if cfg['mode'] == 'rgb': model = base; params = list(base.parameters())
    elif cfg['mode'] == 'dual': model = DualStream(base, LINKS); params = list(model.parameters())
    else:
        tk = torch.load(f"{out}/{cfg['teacher']}.pt"); teacher = DualStream(VideoDiT(**MODEL), LINKS); teacher.load_state_dict(tk['model']); teacher.eval()
        for p in teacher.parameters(): p.requires_grad_(False)
        model = fold_student(teacher)
        proj = torch.nn.ModuleDict({str(l): Projector(MODEL['d']) for l in LINKS})
        params = list(model.parameters()) + list(proj.parameters())
        tpk = cfg.get('teacher_percep', 'unified_reference'); D.update(load(f'{data}/train.npz', [tpk]))
    lr = cfg.get('lr', 3e-4 if base_ckpt is None else (5e-5 if cfg['mode'] == 'student' else 1e-4))
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.01)
    t0 = time.time(); hist = []
    for step in range(cfg['steps']):
        idx = torch.as_tensor(draw()); x = D['rgb'][idx]; cond, m = cond_of(x)
        t = torch.rand(x.shape[0]) * 0.999 + 0.001; eps = torch.randn_like(x)
        xt, v = add_noise(x, t, eps)
        fm = (1 - m)[:, :, None, None, None]
        for g in opt.param_groups: g['lr'] = lr_at(step, lr)
        if cfg['mode'] == 'rgb':
            loss = (((model(xt, cond, m, t) - v) ** 2) * fm).sum() / (fm.sum() * x[0, 0].numel()); parts = {}
        elif cfg['mode'] == 'dual':
            p0 = D[cfg['percep']][idx]; ep = torch.randn_like(p0); pt, vp = add_noise(p0, t, ep)
            o_r, o_p = model(xt, pt, cond, m, t)
            lr_ = (((o_r - v) ** 2) * fm).sum() / (fm.sum() * x[0, 0].numel()); lp = F.mse_loss(o_p, vp)
            loss = lr_ + lp; parts = {'l_rgb': float(lr_), 'l_per': float(lp)}
        else:
            p0 = D[cfg.get('teacher_percep', 'unified_reference')][idx]; pt, _ = add_noise(p0, t, torch.randn_like(p0))
            with torch.no_grad(): _, tf = teacher(xt, pt, cond, m, t, return_feats=True)
            o, sf = model(xt, cond, m, t, return_feats=LINKS)
            lr_ = (((o - v) ** 2) * fm).sum() / (fm.sum() * x[0, 0].numel())
            ld = sum(relation_distill_loss(proj[str(l)](sf[l]), tf[l]) for l in LINKS) / len(LINKS)
            loss = lr_ + ld; parts = {'l_rgb': float(lr_), 'l_distill': float(ld)}
        opt.zero_grad(); loss.backward(); torch.nn.utils.clip_grad_norm_(params, 1.0); opt.step()
        if not torch.isfinite(loss): raise SystemExit(f'non-finite loss at {step}')
        if step % 100 == 0 or step == cfg['steps'] - 1:
            rec = {'step': step, 'loss': float(loss), **parts, 'sec': round(time.time() - t0, 1), 'rss_gb': round(rss_gb(), 2)}
            hist.append(rec); print(name, rec, file=log, flush=True)
    path = f'{out}/{name}.pt'
    torch.save({'model': model.state_dict(), 'cfg': cfg, 'model_cfg': MODEL, 'links': LINKS, 'hist': hist}, path)
    meta = {'name': name, 'cfg': cfg, 'sha256': sha(path), 'train_sec': time.time() - t0, 'params_total': sum(p.numel() for p in model.parameters()),
            'params_inference': sum(p.numel() for p in (model.base if cfg['mode'] == 'dual' else model).parameters()), 'rss_gb': rss_gb(), 'hist': hist,
            'init': base_ckpt, 'init_sha256': sha(base_ckpt) if base_ckpt else None}
    json.dump(meta, open(f'{out}/{name}.train.json', 'w'), indent=1)
    return meta


@torch.no_grad()
def evaluate(name, data, out, seeds=(0, 1, 2), bs=32):
    ck = torch.load(f'{out}/{name}.pt'); mode = ck['cfg']['mode'] if name != 'champion' else 'rgb'
    if mode == 'dual':
        model = DualStream(VideoDiT(**MODEL), LINKS); model.load_state_dict(ck['model'])
    else:
        model = VideoDiT(**MODEL); model.load_state_dict(ck['model'])
    model.eval(); D = load(f'{data}/test.npz', ['rgb']); x = D['rgb']; N = x.shape[0]
    rows = []; t0 = time.time()
    for sd in seeds:
        for i in range(0, N, bs):
            xb = x[i:i + bs]; cond, m = cond_of(xb)
            if mode == 'dual':
                fn = lambda xs, t: list(model(xs[0], xs[1], cond, m, t)); n_out = 2
            else:
                fn = lambda xs, t: [model(xs[0], cond, m, t)]; n_out = 1
            gen = sample(fn, xb.shape, cond, m, steps=20, seed=sd * 1000 + i, n_out=n_out)[0]
            g = ((gen.clamp(-1, 1) + 1) / 2).permute(0, 1, 3, 4, 2).numpy(); gt = ((xb + 1) / 2).permute(0, 1, 3, 4, 2).numpy()
            for j in range(len(xb)):
                rows.append({'clip': i + j, 'seed': sd, **EV.clip_metrics(g[j], gt[j], NCOND)})
            if sd == 0 and i == 0: np.save(f'{out}/samples_{name}.npy', (g[:8] * 255).astype(np.uint8))
    res = {'name': name, 'aggregate': EV.aggregate([{k: v for k, v in r.items() if k not in ('clip', 'seed')} for r in rows]), 'rows': rows,
           'eval_sec': time.time() - t0}
    json.dump(res, open(f'{out}/eval_{name}.json', 'w'))
    return res


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('cmd'); ap.add_argument('name', nargs='?'); ap.add_argument('--data'); ap.add_argument('--out')
    ap.add_argument('--steps', type=int, default=3000); ap.add_argument('--threads', type=int, default=4)
    a = ap.parse_args(); torch.set_num_threads(a.threads); os.makedirs(a.out, exist_ok=True)
    log = open(f'{a.out}/train.log', 'a')
    if a.cmd == 'pretrain':
        train('champion', dict(mode='rgb', steps=a.steps), a.data, a.out, None, log)
    elif a.cmd == 'pretrain_more':          # continue the champion stand-in (keeps the earlier file as champion_3k.pt)
        train('champion', dict(mode='rgb', steps=a.steps, lr=2e-4, continued_from='champion_3k.pt'), a.data, a.out, f'{a.out}/champion_3k.pt', log)
    elif a.cmd == 'arm':
        train(a.name, ARMS[a.name], a.data, a.out, f'{a.out}/champion.pt', log)
    elif a.cmd == 'eval':
        r = evaluate(a.name, a.data, a.out); print(a.name, json.dumps(r['aggregate']))
