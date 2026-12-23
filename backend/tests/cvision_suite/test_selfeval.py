"""CVision self-evaluation engine: unit tests on a tiny random C1 model (no trained weights, no MongoDB).

  python -m pytest -q tests/cvision_suite/test_selfeval.py
"""
import json
import os
import sys
import tempfile

import numpy as np
import pytest
import torch
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..", "..")))

from cvision.c1model.autoencoder import C1AutoEncoder  # noqa: E402
from cvision.c1model.model import C1Model  # noqa: E402
from cvision.c1model.styles import STYLES  # noqa: E402
from cvision.c1model.text import TextEncoder, Tokenizer  # noqa: E402
from cvision.c1model.unet import C1UNet  # noqa: E402
from cvision.selfeval import analyzers, calibration, correct, feedback, promote, reward  # noqa: E402
from cvision.selfeval.inspector import ALL_CATEGORIES, Inspector  # noqa: E402
from cvision.selfeval.loop import LocalGenerator, Loop  # noqa: E402
from cvision.selfeval.store import Store  # noqa: E402
from cvision.selfeval.strategy import Strategy, categorize  # noqa: E402

torch.set_num_threads(2)
CAPS = ["photograph, a red car on a street", "painting, landscape with mountains and a river",
        "anime, a girl with blue hair", "photograph, a house by a lake", "cinematic film still, city at night"]


def tiny_model(folder, version="t-v1"):
    torch.manual_seed(0)
    os.makedirs(folder, exist_ok=True)
    tok = Tokenizer.build(CAPS * 3, min_count=1)
    ae = C1AutoEncoder(ch=[8, 16, 32], zc=4)
    text = TextEncoder(tok.size, dim=32, layers=1, heads=2)
    unet = C1UNet(zc=4, ch=(16, 32), blocks=1, attn_levels=(1,), ctx_dim=32, n_styles=len(STYLES), heads=2)
    for p in unet.out.parameters():     # random (non-zero) output so generations differ
        torch.nn.init.normal_(p, std=0.05)
    torch.save(ae.state_dict(), os.path.join(folder, "autoencoder.pt"))
    torch.save({"unet": unet.state_dict(), "text": text.state_dict()}, os.path.join(folder, "denoiser.pt"))
    tok.save(os.path.join(folder, "tokenizer.json"))
    json.dump({"autoencoder": {"ch": [8, 16, 32], "zc": 4}, "text": text.config, "unet": unet.config,
               "styles": STYLES, "resolution": 32, "latent": [4, 8, 8]}, open(os.path.join(folder, "config.json"), "w"))
    json.dump({"version": version, "name": "tiny"}, open(os.path.join(folder, "model_card.json"), "w"))
    return folder


@pytest.fixture(scope="module")
def env():
    d = tempfile.mkdtemp(prefix="selfeval_")
    models = os.path.join(d, "models")
    tiny_model(os.path.join(models, "t-v1"))
    m = C1Model.load(os.path.join(models, "t-v1"), "cpu")
    reals = []
    rng = np.random.default_rng(0)
    for i in range(40):
        a = (rng.random((32, 32, 3)) * 60 + np.linspace(40, 200, 32)[None, :, None]).astype(np.uint8)
        reals.append(Image.fromarray(a))
    cal = calibration.build(reals)
    cal["prompt"] = {"gains": sorted([0.0, 0.01, 0.02, 0.05])}
    insp_dir = os.path.join(d, "inspector")
    os.makedirs(insp_dir)
    json.dump(cal, open(os.path.join(insp_dir, "calibration.json"), "w"))
    rp = {"latents": torch.randn(20, 2, 4, 8, 8).half(), "captions": CAPS * 4, "styles": ["photograph"] * 20,
          "licences": ["synthetic-own"] * 20, "manifest": {}}
    torch.save(rp, os.path.join(d, "replay.pt"))
    return {"dir": d, "models": models, "model": m, "inspector_dir": insp_dir, "cal": cal,
            "replay": os.path.join(d, "replay.pt")}


# ---------------------------------------------------------------------------------------------- analyzers
def test_analyzers_flag_known_problems():
    white = Image.new("RGB", (128, 128), (255, 255, 255))
    d = ImageDraw.Draw(white)
    d.rectangle([0, 100, 128, 128], fill=(90, 90, 90))
    kinds = {x.kind for x in analyzers.measure_all(white).defects}
    assert "overexposed" in kinds
    cb = np.indices((128, 128)).sum(0) % 2 * 255
    m = analyzers.measure_all(Image.fromarray(np.stack([cb] * 3, -1).astype(np.uint8)))
    assert m.features["grid_peak_ratio"] > 12 and "grid_pattern" in {x.kind for x in m.defects}
    red = Image.new("RGB", (64, 64), (200, 20, 20))
    assert analyzers.measure_all(red, "a red car").features["prompt_colour_red"] > 0.9
    assert "off_prompt_colour" in {x.kind for x in analyzers.measure_all(red, "a blue sky").defects}


def test_score_directions():
    r = list(range(100))
    assert calibration.score_feature(5, r, "lower") > 0.9
    assert calibration.score_feature(95, r, "lower") < 0.1
    assert calibration.score_feature(95, r, "higher") > 0.9
    assert calibration.score_feature(50, r, "two") > 0.95 and calibration.score_feature(1, r, "two") < 0.1


# ----------------------------------------------------------------------------------------------- inspector
def test_inspector_reports_every_area_honestly(env):
    from cvision.selfeval.understanding import C1Eye
    insp = Inspector(env["cal"], None, C1Eye(env["model"], k=4))
    img = env["model"].generate("photograph, a red car on a street", steps=4, seed=1, style="photograph")[0]
    rep = insp.inspect(img, "photograph, a red car on a street", "photograph", model=env["model"])
    assert set(rep["categories"]) == set(ALL_CATEGORIES)
    for c in ("facial_anatomy_identity", "hands_limbs", "body_proportions"):
        assert rep["categories"][c]["measured"] is False and rep["categories"][c]["reason"]
    assert rep["categories"]["cinematic_realism"]["measured"] is False      # no critic loaded: not guessed
    assert rep["categories"]["prompt_accuracy"]["measured"] is True
    assert 0 <= rep["overall"] <= 1 and rep["verdict"] in ("pass", "needs_fix", "fail", "uncertain")
    ref = env["model"].generate("anime, a girl with blue hair", steps=4, seed=2, style="anime")[0]
    rep2 = insp.inspect(img, "photograph, a red car", "photograph", reference=ref, model=env["model"])
    assert rep2["categories"]["character_consistency"]["measured"] is True


def test_critic_trains_and_marks_regions(env):
    from cvision.selfeval.critic import C1Critic
    c = C1Critic(ch=(8, 16, 16, 16), res=32)
    out = c.judge([Image.new("RGB", (32, 32))])
    assert out["map"].shape == (1, 2, 2) and out["embedding"].shape == (1, 128)


# -------------------------------------------------------------------------------------- store and buckets
def test_buckets_follow_user_word(env):
    st = Store(os.path.join(env["dir"], "s_buckets"))
    img = Image.new("RGB", (32, 32), (10, 20, 30))
    a = st.add_generation(img, prompt="x", settings={"arm": "balanced"}, category="general")
    b = st.add_generation(img, prompt="x", settings={"arm": "balanced"}, category="general")
    assert st.get(a)["bucket"] == "uncertain"           # nothing is "good" by default
    feedback.apply_feedback(st, a, approve=True, owner="u1")
    feedback.apply_feedback(st, b, text="this looks artificial", owner="u1")
    assert st.get(a)["bucket"] == "user_approved" and st.get(b)["bucket"] == "failed"
    w = st.weights("u1")
    assert w["texture_detail"] > 1.0 and w["cinematic_realism"] > 1.0 * 1.29
    assert any(r["user_n"] > 0 for r in st.memory("general"))


def test_feedback_explains_artificial(env):
    from cvision.selfeval.understanding import C1Eye
    st = Store(os.path.join(env["dir"], "s_explain"))
    insp = Inspector(env["cal"], None, C1Eye(env["model"], k=4))
    img = Image.new("RGB", (32, 32), (128, 128, 128))          # perfectly flat = no texture at all
    g = st.add_generation(img, prompt="photograph, a house", settings={"arm": "balanced"})
    st.add_inspection(g, insp.inspect(img, "photograph, a house", "photograph", model=env["model"]))
    r = feedback.apply_feedback(st, g, text="looks artificial and plastic", owner="u2")
    assert r["label"] == "correction" and r["explanation"]["responsible"]
    assert r["explanation"]["responsible"][0]["category"] in ("texture_detail", "reflections_materials",
                                                              "lighting_shadows", "cinematic_realism")


def test_lock_keeps_a_look(env):
    st = Store(os.path.join(env["dir"], "s_lock"))
    g = st.add_generation(Image.new("RGB", (32, 32)), prompt="anime, a girl with blue hair", style="anime")
    r = feedback.apply_feedback(st, g, approve=True, lock={"name": "Aya", "prompt_fragment": "blue hair"}, owner="u3")
    lk = st.get_lock(r["lock_id"])
    assert lk["name"] == "Aya" and lk["gen_ids"] == [g] and lk["style"] == "anime"


# ---------------------------------------------------------------------------------------------- strategy
def test_strategy_learns_best_arm(env):
    st = Store(os.path.join(env["dir"], "s_strategy"))
    s = Strategy(st)
    for _ in range(10):
        s.record("anime", "strong_text", 0.9)
        s.record("anime", "gentle", 0.1)
    assert s.best("anime") == "strong_text"
    assert categorize("a red car parked") == "vehicles" and categorize("x", "anime") == "anime"


# ------------------------------------------------------------------------------------------ loop / fixes
def test_loop_never_returns_worse(env):
    from cvision.selfeval.understanding import C1Eye
    st = Store(os.path.join(env["dir"], "s_loop"))
    insp = Inspector(env["cal"], None, C1Eye(env["model"], k=4))
    lp = Loop(gen=LocalGenerator(env["model"]), inspector=insp, store=st, model=env["model"], model_version="t-v1")
    r = lp.run("photograph, a red car on a street", style="photograph", seed=3, candidates=2, rounds=2)
    assert r["score"] >= r["first_score"]
    assert len(st.history(limit=100)) >= 2 and st.comparisons(["loop"])
    lin = st.lineage(r["best_id"])
    assert lin[0]["parent_id"] is None


def test_inpaint_keeps_unflagged_pixels(env):
    img = env["model"].generate("photograph, a house by a lake", steps=4, seed=5, style="photograph")[0]
    p = {"action": "inpaint_region", "boxes": [(0.0, 0.0, 0.4, 0.4)], "hint": "detail", "why": "test"}
    c = correct.apply(p, gen=LocalGenerator(env["model"]), img=img, prompt="photograph, a house", style="photograph",
                      settings={"guidance": 4, "steps": 4}, seed=1, cal=env["cal"])[0]["image"]
    a, b = np.asarray(img), np.asarray(c)
    assert (a[25:, 25:] == b[25:, 25:]).all()           # outside the (grown) box nothing changed
    assert correct.tone_fix(Image.new("RGB", (32, 32), (250, 250, 250)), env["cal"]).getpixel((0, 0))[0] < 250


# ------------------------------------------------------------------------------------- reward and learning
def test_reward_learns_user_preference(env):
    st = Store(os.path.join(env["dir"], "s_reward"))
    rng = np.random.default_rng(0)
    ids = []
    for i in range(24):
        a = (rng.random((32, 32, 3)) * (40 + 8 * i)).astype(np.uint8)
        g = st.add_generation(Image.fromarray(a), prompt="p", category="general")
        st.add_inspection(g, Inspector(env["cal"]).inspect(Image.fromarray(a), "", None))
        ids.append(g)
    for i in range(0, 22, 2):          # the user always prefers the noisier (later) picture
        st.add_comparison(ids[i + 1], ids[i], ids[i + 1], "user", 1.0)
        st.add_comparison(ids[i + 2] if i + 2 < 24 else ids[i + 1], ids[i], ids[i + 2] if i + 2 < 24 else ids[i + 1],
                          "user", 1.0)
    m, met = reward.train(st)
    assert met["user_validated"] and met["train_acc"] >= 0.8


def test_learn_exports_candidate_without_moving_latest(env):
    st_dir = os.path.join(env["dir"], "s_learn")
    st = Store(st_dir)
    m = env["model"]
    for k in range(3):
        a, b = (m.generate("photograph, a red car on a street", steps=4, seed=10 + 2 * k + j, style="photograph")[0]
                for j in range(2))
        ga = st.add_generation(a, prompt="photograph, a red car on a street", style="photograph", category="vehicles")
        gb = st.add_generation(b, prompt="photograph, a red car on a street", style="photograph", category="vehicles")
        for g in (ga, gb):
            st.add_inspection(g, Inspector(env["cal"]).inspect(st.image(g), "", None))
        feedback.apply_feedback(st, ga, approve=True, prefer_over=gb, owner="u")
    json.dump({"versions": [{"version": "t-v1"}], "latest": "t-v1"}, open(os.path.join(env["models"], "registry.json"), "w"))
    import subprocess
    cmd = [sys.executable, "-m", "cvision.selfeval.learn", "--base", os.path.join(env["models"], "t-v1"),
           "--store", st_dir, "--replay", env["replay"], "--version", "t-v1-pref", "--out", env["models"],
           "--minutes", "0.05", "--batch", "4", "--threads", "2"]
    r = subprocess.run(cmd, cwd=os.path.abspath(os.path.join(HERE, "..", "..")), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    card = json.load(open(os.path.join(env["models"], "t-v1-pref", "model_card.json")))
    assert card["parent"] == "t-v1" and card["self_improvement"]["user_validated_only"]
    reg = json.load(open(os.path.join(env["models"], "registry.json")))
    assert reg["latest"] == "t-v1"                      # a candidate never serves by itself
    C1Model.load(os.path.join(env["models"], "t-v1-pref"), "cpu").generate("x", steps=2)
    r2 = subprocess.run(cmd, cwd=os.path.abspath(os.path.join(HERE, "..", "..")), capture_output=True, text=True)
    assert r2.returncode != 0 and "never overwritten" in (r2.stderr + r2.stdout)


# ------------------------------------------------------------------------------------- promotion / rollback
def _bench(name, scores, defects=1.0, prompt=0.5, loss=0.4, div=1.0):
    return {"model": name, "items": [{"key": str(i), "overall": s} for i, s in enumerate(scores)],
            "mean_overall": float(np.mean(scores)), "mean_defects": defects, "mean_prompt": prompt,
            "base_data_loss": loss, "diversity": div}


def test_gates_and_rollback(env):
    cur = _bench("t-v1", [0.4] * 20)
    better = _bench("t-v1-pref", [0.45] * 20)
    assert promote.check(better, cur)["promote"]
    forgot = _bench("t-v1-pref", [0.45] * 20, loss=0.45)
    assert not promote.check(forgot, cur)["promote"]
    noisy = _bench("t-v1-pref", [0.4 + (0.2 if i % 2 else -0.19) for i in range(20)])
    assert not promote.check(noisy, cur)["promote"]          # gain not clear of noise
    collapsed = _bench("t-v1-pref", [0.45] * 20, div=0.5)
    assert not promote.check(collapsed, cur)["promote"]
    os.makedirs(os.path.join(env["models"], "t-v1-pref"), exist_ok=True)
    promote.set_champion(env["models"], "t-v1", "start")
    promote.set_champion(env["models"], "t-v1-pref", "test promote")
    assert promote.load_champion(env["models"])["champion"] == "t-v1-pref"
    promote.rollback(env["models"])
    assert promote.load_champion(env["models"])["champion"] == "t-v1"
    assert os.path.isdir(os.path.join(env["models"], "t-v1-pref"))   # nothing deleted


def test_c1_service_self_api(env):
    os.environ["C1_MODELS_DIR"] = env["models"]
    os.environ["C1_SELF_DIR"] = os.path.join(env["dir"], "svc")
    os.environ["C1_INSPECTOR_DIR"] = env["inspector_dir"]
    from fastapi.testclient import TestClient
    from cvision.c1model import server
    server.MODELS_DIR = env["models"]
    json.dump({"versions": [{"version": "t-v1"}], "latest": "t-v1"}, open(os.path.join(env["models"], "registry.json"), "w"))
    promote.save_champion(env["models"], {"champion": "t-v1", "history": []})
    c = TestClient(server.app)
    assert c.get("/c1/health").json()["champion"] == "t-v1"
    r = c.post("/c1/self/improve", json={"prompt": "photograph, a red car on a street", "style": "photograph",
                                         "candidates": 2, "rounds": 1, "owner": "u9"}).json()
    assert r["score"] >= r["first_score"] and r["trace"]
    f = c.post("/c1/self/feedback", json={"gen_id": r["best_id"], "owner": "u9", "text": "too dark"}).json()
    assert f["label"] == "correction"
    h = c.get("/c1/self/generations", params={"owner": "u9"}).json()
    assert h["items"] and "failed" in h["buckets"]
    g = c.get(f"/c1/self/generations/{r['best_id']}").json()
    assert g["lineage"] and g["inspection"]
    assert c.get(f"/c1/self/image/{r['best_id']}").status_code == 200
    assert "rows" in c.get("/c1/self/memory").json()
    st = c.get("/c1/self/status").json()
    assert st["champion"] == "t-v1"
