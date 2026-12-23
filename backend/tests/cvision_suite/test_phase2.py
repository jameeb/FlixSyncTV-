"""Phase-2 unit tests: anatomy geometry, quality measures, gates v2, self-training pair building.
No model files needed (MediaPipe judges / detectors are exercised by the bench on real files, not here)."""
import numpy as np
import pytest
import torch
from PIL import Image

from cvision.selfeval import detectors as D
from cvision.selfeval import quality as Q
from cvision.selfeval.promote import check_v2, cluster_bootstrap
from cvision.selfeval.selftrain import build


def sym_face(seed=0, jitter=0.0):
    rng = np.random.default_rng(seed)
    f = np.zeros((478, 3))
    f[:, 0] = 0.5
    for r, l in zip(D.MIRROR_R, D.MIRROR_L):
        p = rng.uniform([0.05, 0.1, -0.05], [0.25, 0.9, 0.05])
        f[r] = [0.5 - p[0], p[1], p[2]]
        f[l] = [0.5 + p[0], p[1], p[2]]
    for k in D.MIDLINE:
        f[k] = [0.5, rng.uniform(0.1, 0.9), rng.uniform(-0.05, 0.05)]
    # sensible eyes / nose / mouth layout
    f[33], f[133], f[362], f[263] = [0.30, 0.40, 0], [0.42, 0.40, 0], [0.58, 0.40, 0], [0.70, 0.40, 0]
    f[159], f[145], f[386], f[374] = [0.36, 0.38, 0], [0.36, 0.42, 0], [0.64, 0.38, 0], [0.64, 0.42, 0]
    f[1], f[61], f[291], f[13], f[14] = [0.5, 0.55, 0], [0.42, 0.68, 0], [0.58, 0.68, 0], [0.5, 0.67, 0], [0.5, 0.69, 0]
    f[234], f[454] = [0.15, 0.5, 0], [0.85, 0.5, 0]
    f[468], f[473] = [0.36, 0.40, 0], [0.64, 0.40, 0]
    for i, (dx, dy) in enumerate(((0.02, 0), (0, 0.02), (-0.02, 0), (0, -0.02))):
        f[469 + i] = f[468] + [dx, dy, 0]
        f[474 + i] = f[473] + [dx, dy, 0]
    return f + np.random.default_rng(seed + 1).normal(0, jitter, f.shape)


def test_face_symmetry_and_order():
    good = D.face_measures(sym_face())
    assert good["mirror_residual"] < 0.05 and good["feature_order"] == 1.0 and good["eyes_score"] > 0.9
    bad = sym_face()
    bad[D.MIRROR_L, 1] += 0.08          # one half of the face slides down
    bad[468:473, :2] *= 1.0
    b = D.face_measures(bad)
    assert b["mirror_residual"] > good["mirror_residual"] + 0.1 and b["quality"] < good["quality"]


def test_identity_signature():
    a = sym_face(0)
    moved = a * 1.3 + 0.1               # same face, bigger and shifted
    other = sym_face(5)
    sa = D.face_signature(a)
    assert D.signature_distance(sa, D.face_signature(moved)) < 1e-6
    assert D.signature_distance(sa, D.face_signature(other)) > 0.1


def hand(prop=(0.65, 0.45)):
    h = np.zeros((21, 3))
    for fi, (a, b, c, d) in enumerate(D.FINGERS):
        x = fi * 0.1
        h[a] = [x, 0.5, 0]
        h[b] = [x, 0.4, 0]
        h[c] = [x, 0.4 - 0.1 * prop[0], 0]
        h[d] = [x, 0.4 - 0.1 * prop[0] - 0.1 * prop[1], 0]
    return h


def test_hand_proportions():
    good = D.hand_measures(hand(), 0.9)
    bad = D.hand_measures(hand((2.0, 2.0)), 0.9)
    assert good["bone_ratio"] > 0.85 > bad["bone_ratio"] and good["quality"] > bad["quality"]
    bent = hand()
    bent[4] = bent[3] + (bent[3] - bent[2]) * -1.0        # tip folded back on itself
    assert D.hand_measures(bent, 0.9)["impossible_bends"] >= 1


def test_count_fingers_on_a_drawn_hand():
    import cv2
    skin = np.zeros((256, 256), np.uint8)
    cv2.circle(skin, (128, 170), 40, 1, -1)
    for k in range(7):                      # seven fingers drawn
        x = 70 + k * 19
        cv2.rectangle(skin, (x, 60), (x + 10, 150), 1, -1)
    h = np.zeros((21, 3))
    h[:, :2] = [128 / 256, 120 / 256]
    h[0, :2] = [128 / 256, 205 / 256]                                   # wrist below the palm
    for k, x in zip((5, 9, 13, 17), (100, 118, 138, 156)):
        h[k, :2] = [x / 256, 155 / 256]
    r = D.count_fingers(skin.astype(bool), h)
    assert r and r["fingers_seen"] and r["fingers_seen"] > 5, r
    five = np.zeros((256, 256), np.uint8)
    cv2.circle(five, (128, 170), 40, 1, -1)
    for k in range(5):
        x = 90 + k * 19
        cv2.rectangle(five, (x, 60), (x + 10, 150), 1, -1)
    r5 = D.count_fingers(five.astype(bool), h)
    assert r5 and r5["fingers_seen"] <= 5, r5


def test_expectations():
    e = D.expectations("photograph, close-up portrait of an old woman smiling")
    assert e["face"] and not e["hands"]
    assert D.expectations("a hand holding a red apple")["hands"]


def test_quality_measures_and_scores():
    rng = np.random.default_rng(0)
    noise = Image.fromarray((rng.random((128, 128, 3)) * 255).astype(np.uint8))
    yy, xx = np.indices((128, 128))
    smooth = Image.fromarray(np.stack([xx * 2, yy * 2, (xx + yy)], -1).astype(np.uint8))
    fn, fs = Q.measure(noise), Q.measure(smooth)
    assert set(Q.DIRECTION_Q) <= set(fn)
    assert fn["band_fine"] > fs["band_fine"] and fs["flat_region_share"] > fn["flat_region_share"]
    cal = {"domains": {d: {k: sorted([fs[k]] * 5 + [fs[k] * 1.01] * 5) for k in fs} for d in ("photo", "cinematic", "anime")}}
    a_s, a_n = Q.area_scores(fs, cal), Q.area_scores(fn, cal)
    assert a_s["photorealism"]["score"] > a_n["photorealism"]["score"]
    assert not Q.area_scores(fs, None)["anime_quality"]["measured"]


def bench(gain, seeds=(0, 1, 2), cats=("a", "b"), base=0.4, fail_cat=None):
    items = []
    for c in cats:
        for t in range(10):
            for s in seeds:
                g = gain if c != fail_cat else -0.1
                v = base + 0.01 * t + 0.003 * s + g
                items.append({"key": f"{c}|{t}|{s}", "test": f"{c}|{t}", "seed": s, "category": c,
                              "overall": v, "verdict": "pass" if v > base + 0.05 else "fail", "defects": 1})
    from cvision.selfeval.bench2 import summarise
    r = {"model": f"m{gain}", "seeds": list(seeds), "items": items, "base_data_loss": 0.35, "diversity": 3.0}
    for i in items:
        i.update(judge={"prompt_hit": None, "recognisability": 0.5}, face={"expected": False},
                 hands={"expected": False}, body={"expected": False}, areas={})
    r.update(summarise(items))
    from cvision.selfeval.bench2 import add_bar
    return add_bar(r, 0.45)          # a typical real picture at 0.45 scores 90; 0.40 -> 80


def test_gates_v2():
    cur = bench(0.0, base=0.42)
    assert check_v2(bench(0.02, base=0.42), cur)["promote"]
    low = check_v2(bench(0.02, base=0.30), bench(0.0, base=0.30))     # better, but under Jamee's 80 bar
    assert not low["promote"] and any(g["gate"].startswith("Jamee's bar") and not g["pass"] for g in low["gates"])
    cur = bench(0.0, base=0.42)
    assert not check_v2(bench(0.0, base=0.42), cur)["promote"]          # newer but not better
    r = check_v2(bench(0.03, base=0.42, fail_cat="b"), cur)
    assert not r["promote"] and any(g["gate"] == "no category gets measurably worse" and not g["pass"] for g in r["gates"])
    m, lo, hi = cluster_bootstrap([(x, y) for x, y in zip(bench(0.02, base=0.42)["items"], cur["items"])])
    assert lo > 0 and abs(m - 0.02) < 1e-9


def test_selftrain_pairs_respect_margin_and_holdout():
    S = torch.tensor([[0.5, 0.40, 0.45, 0.30, 0.49, 0.41]] * 20) + torch.arange(20)[:, None] * 0.001
    data = {"scores": S, "verdicts": [["needs_fix"] * 6] * 20}
    pairs, val, sft, vp = build(data, 0.05, 0.2, 0)
    assert pairs and val and all(m >= 0.05 for *_, m in pairs + val)
    assert not ({p for p, *_ in pairs} & set(vp)) and not ({p for p, _ in sft} & set(vp))


def test_frame_bar_is_harsher_on_faces_and_hands():
    from cvision.selfeval.bench2 import bar_check
    good = {"overall": 0.45, "areas": {"texture_detail": 0.6, "facial_anatomy_identity": 0.7}, "face": {}}
    assert bar_check(good, 0.45)["bar_pass"]                         # 90 and key areas real-typical
    bad_face = dict(good, areas={"texture_detail": 0.6, "facial_anatomy_identity": 0.2})
    r = bar_check(bad_face, 0.45)
    assert not r["bar_pass"] and "facial_anatomy_identity" in r["bar_blocked_by"]   # high average can't hide a bad face
    assert not bar_check(dict(good, overall=0.35), 0.45)["bar_pass"]                  # 70 < 80
