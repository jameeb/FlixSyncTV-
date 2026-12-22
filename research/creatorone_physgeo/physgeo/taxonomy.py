"""Physical phenomenon taxonomy (WISA / MMPhysVideo), CPU scoring, and IRBL balanced resampling.

Taxonomy: 3 domains, 17 primitives (paper's list). Jamee's 8 requested categories map onto them (CATEGORY_MAP).
Scoring: the paper scores each primitive 1-5 with Qwen3-VL. That model is far too heavy for CPU-first, so this module
scores from measured signals instead (tracks, flow, colour statistics), plus optional caption keywords (UltraVideo's
10 captions, metadata captions). Scores are 1-5 like the paper so the same thresholds and sampler apply; a VLM scorer
can be dropped in later with the same interface (score_fn(clip) -> {primitive: 1..5}).
Only primitives with a measurable signal are scored from pixels; the rest come from captions or stay at 1."""
import re, numpy as np

DOMAINS = {
    'dynamics': ['rigid_body_motion', 'collision', 'liquid_motion', 'gas_motion', 'elastic_motion', 'deformation'],
    'thermodynamics': ['melting', 'solidification', 'vaporization', 'liquefaction', 'combustion', 'explosion'],
    'optics': ['reflection', 'refraction', 'scattering', 'interference_diffraction', 'unnatural_light_source'],
}
PRIMITIVES = [p for v in DOMAINS.values() for p in v] + ['gravity_falling']   # gravity kept explicit (Jamee's list)
CATEGORY_MAP = {
    'Rigid-body movement': ['rigid_body_motion'],
    'Collisions and momentum transfer': ['collision'],
    'Elastic movement and deformation': ['elastic_motion', 'deformation'],
    'Liquid and gas movement': ['liquid_motion', 'gas_motion'],
    'Gravity and falling objects': ['gravity_falling'],
    'Fire, combustion and explosions': ['combustion', 'explosion'],
    'Melting and solidification': ['melting', 'solidification'],
    'Reflection, refraction and lighting interactions': ['reflection', 'refraction', 'scattering', 'unnatural_light_source'],
}
KEYWORDS = {
    'rigid_body_motion': r'\b(roll|rolling|slid(e|ing)|spin|tumbl|bounc|thrown|throw|toss)', 'collision': r'\b(collid|crash|smash|hit|impact|knock|punch|slam)',
    'liquid_motion': r'\b(water|pour|splash|wave|river|rain|liquid|ocean|flood|drip)', 'gas_motion': r'\b(smoke|steam|fog|mist|vapou?r|dust|cloud)',
    'elastic_motion': r'\b(elastic|rubber|spring|trampoline|stretch|jiggl|wobbl)', 'deformation': r'\b(crush|bend|deform|squash|tear|shatter|crumpl)',
    'melting': r'\b(melt|thaw)', 'solidification': r'\b(freez|frozen|solidif|ice form)', 'vaporization': r'\b(boil|evaporat)',
    'liquefaction': r'\b(condens)', 'combustion': r'\b(fire|flame|burn|candle|torch|blaze)', 'explosion': r'\b(explo|blast|deton|firework)',
    'reflection': r'\b(reflect|mirror|glossy|shiny)', 'refraction': r'\b(refract|lens|prism|glass of|through glass|underwater)',
    'scattering': r'\b(god ?rays|haze|scatter|beam of light)', 'interference_diffraction': r'\b(rainbow|iridescen|soap bubble|diffract)',
    'unnatural_light_source': r'\b(neon|laser|glow|hologram|energy beam|magic light)', 'gravity_falling': r'\b(fall|falling|drop|dropping|plummet|collapse)',
}


def score_caption(text):
    t = (text or '').lower()
    return {p: (4 if re.search(rx, t) else 1) for p, rx in KEYWORDS.items()}


def score_signals(tracks3d, vis, fps, rgb=None, inst_tracks=None, up=np.array([0, 1, 0])):
    """Pixel/geometry evidence -> 1..5 scores. tracks3d: (T,N,3) world points (metres if geometry is metric),
    vis: (T,N), inst_tracks: (N,) subject id per point (rigidity is measured within a subject)."""
    s = {p: 1 for p in PRIMITIVES}
    T = tracks3d.shape[0]; dt = 1.0 / fps
    if T < 4 or tracks3d.shape[1] == 0: return s, {}
    ids = inst_tracks if inst_tracks is not None else np.zeros(tracks3d.shape[1], int)
    ev = {}
    acc_v, imp, rig = [], [], []
    tt = np.arange(T) * dt
    for k in np.unique(ids):
        m = (ids == k) & vis.all(0)
        if m.sum() < 3: continue
        c = np.median(tracks3d[:, m], axis=1)               # robust subject centre trajectory
        h = c @ up
        # gravity: free-flight segments between impacts; quadratic fit of height on the longest smooth run
        v = np.diff(c, axis=0) / dt; dv = np.linalg.norm(np.diff(v, axis=0), axis=1)
        brk = dv > 3 * (np.median(dv) + 1e-3)
        best = []; cur = [0]
        for i in range(1, T):
            if i - 1 < len(brk) and brk[i - 1]: best = max(best, cur, key=len); cur = [i]
            else: cur.append(i)
        best = max(best, cur, key=len)
        if len(best) >= 4: acc_v.append(2 * np.polyfit(tt[best], h[best], 2)[0])
        imp.append(dv.max() / (np.median(dv) + 1e-3))
        P = tracks3d[:, m][:, :min(40, m.sum())]
        D = np.linalg.norm(P[:, :, None] - P[:, None], axis=-1)
        rel = np.abs(D - D[0]) / (D[0] + 1e-3)
        rig.append(float(np.percentile(np.median(rel.reshape(T, -1), axis=1), 90)))
    if not imp: return s, ev
    g = -min(acc_v) if acc_v else 0.0; ev.update(vertical_accel=float(g), impulse_ratio=float(max(imp)), nonrigidity=float(max(rig)))
    s['gravity_falling'] = int(np.clip(1 + 4 * (g / 9.81), 1, 5)) if g > 2.0 else 1
    s['collision'] = 5 if max(imp) > 8 else 4 if max(imp) > 5 else 3 if max(imp) > 3.5 else 1
    moving = max(np.linalg.norm(np.diff(tracks3d.mean(1), axis=0), axis=1)) / dt > 0.2
    s['rigid_body_motion'] = 5 if moving and max(rig) < 0.03 else 3 if moving and max(rig) < 0.08 else 1
    s['elastic_motion'] = s['deformation'] = 5 if max(rig) > 0.12 else 4 if max(rig) > 0.06 else 1
    if rgb is not None:                                     # fire / bright emitters: warm, high-value, flickering pixels
        hsv_v = rgb.max(-1); warm = (rgb[..., 0] > 0.75) & (rgb[..., 0] > 1.3 * rgb[..., 2]) & (hsv_v > 0.8)
        frac = warm.mean((1, 2)); flick = np.abs(np.diff(warm.astype(float), axis=0)).mean()
        ev.update(warm_frac=float(frac.mean()), warm_flicker=float(flick))
        if frac.mean() > 0.01 and flick > 0.003: s['combustion'] = 4
    return s, ev


def combine(*score_dicts):
    out = {p: 1 for p in PRIMITIVES}
    for d in score_dicts:
        for p, v in d.items(): out[p] = max(out[p], v)
    return out


def domain_scores(s):
    d = {k: float(np.mean([s[p] for p in v])) for k, v in DOMAINS.items()}
    d['richness'] = float(np.mean(list(d.values()))); return d


def binarize(scores, tau=4):
    """Paper: y_ij = 1 if s_ij >= tau; a clip with no positive label gets its max-score primitive."""
    Y = np.array([[s[p] >= tau for p in PRIMITIVES] for s in scores], dtype=np.float64)
    for i, s in enumerate(scores):
        if Y[i].sum() == 0: Y[i, PRIMITIVES.index(max(s, key=s.get))] = 1
    return Y


def irbl_weights(Y):
    """Imbalance Ratio per Binary Label: IRLbl(j) = max_k n_k / n_j. Clip probability = normalised sum over its
    positive labels (paper Eq. 7)."""
    n = Y.sum(0); present = n > 0
    irl = np.zeros_like(n); irl[present] = n[present].max() / n[present]
    w = (Y * irl).sum(1); return w / w.sum(), irl


class IRBLSampler:
    def __init__(self, Y, seed=0):
        self.p, self.irl = irbl_weights(Y); self.rng = np.random.default_rng(seed)
    def sample(self, k): return self.rng.choice(len(self.p), size=k, p=self.p)
