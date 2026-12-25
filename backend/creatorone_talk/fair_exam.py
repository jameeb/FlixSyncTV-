"""An exam a lip judge cannot pass by cheating.

One mouth window, several sound windows. Every sound window, the right one and all the wrong ones, is cut to the same
length and handed to the judge on its own, the same way. So where a clip starts or ends, how long it is, and how it was
cut are the same for right and wrong and give nothing away. The only thing that differs is whether the sound fits the mouth.

Then the traps. In each one the lips or the sound carry no answer, so an honest judge must land on guessing (50).
If any trap scores clearly away from 50 the judge knows something it should not, and the score is void."""
import numpy as np

TRAPS = ('wrong_voice', 'frozen_mouth', 'other_mouth', 'noise_sound')


def windows(n, W, lo, hi, rng, per_clip):
    """mouth starts and, for each, the starts of wrong sounds at least lo and at most hi frames away"""
    out = []
    for m in rng.permutation(max(n - W + 1, 0)):
        w = [s for s in range(max(0, m - hi), min(n - W, m + hi) + 1) if abs(s - m) >= lo]
        if len(w) >= 3:
            out.append((int(m), w))
        if len(out) == per_clip:
            break
    return out


def exam(clips, judge, W=34, lo=5, hi=15, per_clip=3, seed=0, traps=True, sound_per_frame=4, limit=3.):
    """clips: dicts with film, mouth (T,H,W), sound (T*sound_per_frame, bands).
    judge(mouth[W], sounds[k,W*sound_per_frame,bands]) -> k numbers, higher = fits better."""
    k = sound_per_frame

    def run(kind, draws=1):
        rng = np.random.default_rng(seed); per = []
        for c in [c for _ in range(draws) for c in clips]:
            n = min(len(c['mouth']), len(c['sound']) // k); r = []; M, S = c['mouth'], c['sound']
            if kind in ('wrong_voice', 'other_mouth'):
                o = [d for d in clips if d['film'] != c['film'] and min(len(d['mouth']), len(d['sound']) // k) >= n]
                if not o:
                    continue
                d = o[int(rng.integers(len(o)))]
                if kind == 'wrong_voice': S = d['sound']
                else: M = d['mouth']
            for m, wrong in windows(n, W, lo, hi, rng, per_clip):
                a = M[m:m + W]
                if kind == 'frozen_mouth': a = np.repeat(a[W // 2:W // 2 + 1], W, 0)
                if kind == 'hidden_lips': a = a.copy(); H = a.shape[1]; a[:, int(H * .28):int(H * .95), int(H * .12):int(H * .88)] = a.mean()
                order = rng.permutation(len(wrong) + 1); st = np.array([m] + wrong)[order]      # the right one is never in a fixed place
                b = np.stack([S[s * k:(s + W) * k] for s in st])
                if kind == 'noise_sound': b = rng.normal(b.mean(), b.std(), b.shape).astype(b.dtype)
                v = np.asarray(judge(a, b), float); right = v[order == 0][0]; w = v[order != 0]
                r.append(np.mean((right > w) + .5 * (right == w)))
            if r: per.append((c['film'], float(np.mean(r))))
        x = np.array([p for _, p in per]); g = np.random.default_rng(1); b = [x[g.integers(0, len(x), len(x) // draws)].mean() for _ in range(1000)]
        return dict(score=round(100 * float(x.mean()), 1), low=round(100 * float(np.percentile(b, 2.5)), 1), high=round(100 * float(np.percentile(b, 97.5)), 1), clips=len(x) // draws)
    out = dict(real=run('real'))
    if traps:
        out['hidden_lips'] = run('hidden_lips'); out['traps'] = {t: run(t, 3) for t in TRAPS}   # three draws each, so one unlucky draw is not taken for cheating
        out['caught'] = [t for t, r in out['traps'].items() if abs(r['score'] - 50) > limit and not r['low'] <= 50 <= r['high']]
        out['valid'] = not out['caught']
    return out
