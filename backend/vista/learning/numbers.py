"""Small shared arithmetic for VISTA's learning: measurements to numbers, plain logistic regression (used for the director's taste and as the yardstick the one brain has to match), and scoring."""
import numpy as np

from .measures import AREA, KEYS, NAMES

CONTEXT = ("motion.amount", "camera.speed", "detail.sharp", "light.contrast", "light.level")
JUDGED = ("motion.jerk", "motion.still", "motion.repeat", "camera.shake", "light.flicker", "light.black", "light.colour", "light.palette", "detail.sharp", "detail.fine", "detail.drift", "detail.grid", "stay.warp", "stay.boil", "stay.points", "stay.rough", "stay.drift")
WORSE_HIGH = {"motion.jerk", "motion.still", "motion.repeat", "camera.shake", "light.flicker", "detail.drift", "detail.grid", "stay.warp", "stay.boil", "stay.points", "stay.rough", "stay.drift", "light.black"}


def _x(ms):
    X = np.array([[m[k] for k in KEYS] for m in ms], float); pos = [i for i, k in enumerate(KEYS) if k not in ("light.warmth", "detail.fine", "detail.drift", "light.level", "light.palette")]; X[:, pos] = np.log(np.maximum(X[:, pos], 0) + .02); return X


def _wide(Z): i, j = np.triu_indices(Z.shape[1]); return np.concatenate([Z, (Z[:, i] * Z[:, j]).clip(-9, 9)], 1)


def fit(X, y, reg=3., wide=True, steps=60):
    """Ridge logistic regression by Newton steps; both sides count the same however many clips each has."""
    mu, sd = np.median(X, 0), X.std(0) + 1e-6; Z = ((X - mu) / sd).clip(-5, 5); Z = _wide(Z) if wide else Z; s2 = Z.std(0) + 1e-6; Z = np.c_[Z / s2, np.ones(len(Z))]; w = np.where(y, .5 / max(y.sum(), 1), .5 / max((~y).sum(), 1)) * len(y); b = np.zeros(Z.shape[1]); R = np.full(len(b), reg * (4 if wide else 1)); R[-1] = 1e-6
    for _ in range(steps):
        p = 1 / (1 + np.exp(-(Z @ b).clip(-30, 30))); g = Z.T @ (w * (p - y)) + R * b; h = w * p * (1 - p); d = np.linalg.solve((Z.T * h) @ Z + np.diag(R), g); b -= d
        if np.abs(d).max() < 1e-5: break
    return dict(mu=mu.tolist(), sd=sd.tolist(), s2=s2.tolist(), b=b.tolist(), wide=wide)


def say(m, X):
    Z = ((X - m["mu"]) / m["sd"]).clip(-5, 5); Z = _wide(Z) if m["wide"] else Z; return np.c_[Z / m["s2"], np.ones(len(Z))] @ np.array(m["b"])


def auc(s, y):
    s, y = np.asarray(s, float), np.asarray(y, bool)
    if y.all() or not y.any(): return float("nan")
    a, b = s[y][:, None], s[~y][None]; return float((a > b).mean() + .5 * (a == b).mean())


def folds(films, k=5): u = sorted(set(films)); return {f: i % k for i, f in enumerate(np.random.RandomState(0).permutation(u))}


def out_of_fold(X, y, films, **kw):
    """Every film is scored by a model that never saw it."""
    f = folds(films); s = np.full(len(y), np.nan)
    for k in range(5):
        te = np.array([f[q] == k for q in films])
        if te.any() and y[~te].any() and (~y[~te]).any(): s[te] = say(fit(X[~te], y[~te], **kw), X[te])
    return s


def norms(ms):
    """What real footage measures like, once how much it moves and how detailed it is are allowed for."""
    X = _x(ms); ci = [KEYS.index(k) for k in CONTEXT]; out = dict(measures={}, clips=len(ms)); A0 = X[:, ci]; mu, sd = A0.mean(0), A0.std(0) + 1e-6; Z = (A0 - mu) / sd
    for k in JUDGED:
        j = [i for i, q in enumerate(CONTEXT) if q != k]; B = np.c_[Z[:, j], Z[:, j] ** 2, np.ones(len(Z))]; y = X[:, KEYS.index(k)]; w = np.linalg.solve(B.T @ B + 2 * np.eye(B.shape[1]), B.T @ y); r = y - B @ w; q = np.quantile(r, [.02, .16, .5, .84, .98]); out["measures"][k] = dict(j=j, w=w.tolist(), q=q.tolist())
    return dict(out, mu=mu.tolist(), sd=sd.tolist())


def outside(model, m, steps=2.6):
    """-> [{measure, name, area, steps}]: what lies outside real footage, furthest first"""
    x = _x([m])[0]; z = (x[[KEYS.index(k) for k in CONTEXT]] - model["mu"]) / model["sd"]; L = []
    for k, v in model["measures"].items():
        a = z[v["j"]]; r = x[KEYS.index(k)] - np.r_[a, a ** 2, 1.] @ np.array(v["w"]); q = v["q"]; up = max(q[3] - q[2], (q[4] - q[2]) / 2.05, 1e-3); dn = max(q[2] - q[1], (q[2] - q[0]) / 2.05, 1e-3); d = float((r - q[2]) / (up if r > q[2] else dn))
        if abs(d) > steps and (d > 0 or k not in WORSE_HIGH): L.append(dict(measure=k, name=NAMES[k], area=AREA[k.split(".")[0]], steps=round(d, 1)))
    return sorted(L, key=lambda q: -abs(q["steps"]))
