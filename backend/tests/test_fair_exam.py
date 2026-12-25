"""The exam itself is on trial here: an honest judge passes, every cheater is stopped or caught."""
import numpy as np
from creatorone_talk.fair_exam import exam


def world(n=40, seed=0, stamp=False, blank=False):
    r = np.random.default_rng(seed); out = []
    for c in range(n):
        T = int(r.integers(60, 110)); v = np.convolve(r.normal(size=T + 8), np.ones(4) / 2, 'same')[4:T + 4]
        m = r.normal(0, .3, (T, 16, 16)); s = r.normal(0, .3, (T * 4, 6))
        if not blank: m[:, 8:12, 4:12] += v[:, None, None]
        s[:, :3] += np.repeat(v, 4)[:, None]
        if stamp: m[:, 0, 0] = np.arange(T); s[:, 5] = np.repeat(np.arange(T), 4)      # a hidden clock left in both files
        out.append(dict(film=f'f{c % 10}', mouth=m.astype(np.float32), sound=s.astype(np.float32)))
    return out


def honest(a, b):
    x = a[:, 8:12, 4:12].mean((1, 2)); y = b[:, :, :3].mean(2).reshape(len(b), len(a), 4).mean(2)
    return [0. if x.std() < 1e-6 else np.corrcoef(x, q)[0, 1] for q in y]


def reads_clock(a, b): return [-abs(float(a[0, 0, 0]) - float(q[0, 5])) for q in b]
def loves_first(a, b): return -np.arange(len(b))
def loves_loud(a, b): return [np.abs(q).mean() for q in b]
def looks_at_edges(a, b): return [float(np.abs(q[0]).sum() * np.abs(a[0]).sum()) for q in b]


def test_honest_judge_passes_and_no_trap_fires():
    r = exam(world(), honest); assert r['real']['score'] > 95 and r['valid'], r


def test_honest_judge_needs_the_lips():
    assert abs(exam(world(), honest)['hidden_lips']['score'] - 50) < 8


def test_hidden_clock_is_caught():
    r = exam(world(stamp=True, blank=True), reads_clock); assert r['real']['score'] > 95 and not r['valid'] and 'wrong_voice' in r['caught'], r


def test_shortcuts_get_nothing():
    for j in (loves_first, loves_loud, looks_at_edges): assert abs(exam(world(), j, traps=False)['real']['score'] - 50) < 8, j.__name__


def test_every_sound_is_cut_the_same():
    seen = set(); exam(world(8), lambda a, b: (seen.add((len(a), b.shape[1])), np.zeros(len(b)))[1], traps=False); assert len(seen) == 1
