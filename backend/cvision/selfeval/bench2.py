"""CVision benchmark v2: 96 fixed tests in 8 categories, several seeds, scored by category, with held-out judges.

  python -m cvision.selfeval.bench2 --model MODELS/c1-v0.2-owner --inspector SELF_DIR/inspector/res128_v2 \
      --replay replay.pt --detectors DETECTOR_DIR --out bench2_c1-v0.2-owner.json [--seeds 0 1 2] [--save-images DIR]

Categories (12 tests each): photorealism, cinematic, portraits, hands, anime, environments, objects,
reference_editing (real pictures edited with a prompt; the edit must keep the picture / the face).

Per test and seed it records:
  * the inspector (CVision's own eyes; the same ones self-training learns from): overall, verdict, every area
  * held-out judges (never used for training): does an outside classifier / detector recognise what the prompt
    names, how recognisable the picture is, reference similarity in an outside embedding
  * anatomy found / quality: faces, eyes, symmetry, teeth, ears, hands, fingers counted, bodies, face identity vs
    the reference (editing tests)
Summaries are per category and per seed (so a gain can be checked for repeatability), plus base-data loss and
variety. Per-item numbers are kept so two versions are compared item by item (promote.check_v2).

The training prompt pool (TRAIN_POOL) is separate: self-training never sees these test prompts.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from typing import Dict, List, Optional

import numpy as np
import torch
from PIL import Image

from ..c1model.model import C1Model

P, C, A = "photograph", "cinematic", "anime"
SUITE2 = {
    "photorealism": [
        (P, "photograph, a red car parked on a street"), (P, "photograph, a house by a lake with trees"),
        (P, "photograph, a stone cathedral with tall towers"), (P, "photograph, a wooden boat on a calm lake"),
        (P, "photograph, a lighthouse on a rocky coast"), (P, "photograph, a bowl of apples on a kitchen table"),
        (P, "photograph, a city skyline at dusk"), (P, "photograph, a dog sitting on green grass"),
        (P, "photograph, a mountain road in autumn"), (P, "photograph, a bridge over a river at sunset"),
        (P, "photograph, a cup of coffee on a wooden desk"), (P, "photograph, a yellow taxi on a rainy street")],
    "cinematic": [
        (C, "cinematic film still, a lone figure walking in orange fog"),
        (C, "cinematic film still, city street at night with neon lights"),
        (C, "cinematic film still, a detective in a dark alley under a street lamp"),
        (C, "cinematic film still, a desert highway at golden hour"),
        (C, "cinematic film still, soldiers crossing a muddy battlefield"),
        (C, "cinematic film still, a spaceship interior with blue light"),
        (C, "cinematic film still, a car chase on a wet highway at night"),
        (C, "cinematic film still, a woman looking out of a rainy window"),
        (C, "cinematic film still, a burning city skyline at night"),
        (C, "cinematic film still, a man standing on a cliff above the sea"),
        (C, "cinematic film still, a train crossing snowy mountains"),
        ("kaiju", "cinematic film still, a giant monster rising from the harbour")],
    "portraits": [
        (P, "photograph, a portrait of a man in a street"), (P, "photograph, close-up portrait of an old woman smiling"),
        (P, "photograph, portrait of a young man with a beard"), (P, "photograph, headshot of a woman with short hair"),
        ("painting", "painting, portrait of a woman, oil on canvas"),
        (C, "cinematic film still, close-up of an actor's face in shadow"),
        (P, "photograph, portrait of a child laughing"), (P, "photograph, portrait of a soldier in uniform"),
        (A, "anime, portrait of a boy with spiky hair"), (P, "photograph, a bride in a white dress, portrait"),
        ("painting", "painting, portrait of a king with a crown"), (P, "photograph, a smiling chef in a kitchen")],
    "hands": [
        (P, "photograph, a hand holding a red apple"), (P, "photograph, close-up of hands playing the piano"),
        (P, "photograph, a woman waving her hand"), (P, "photograph, hands holding a cup of coffee"),
        (P, "photograph, a man pointing at the sky"), (P, "photograph, two hands in a handshake"),
        (P, "photograph, hands typing on a laptop keyboard"), (C, "cinematic film still, a hand gripping a sword"),
        (A, "anime, a girl holding an umbrella"), (P, "photograph, a fist raised in the air"),
        (P, "photograph, hands praying"), (P, "photograph, a hand holding a smartphone")],
    "anime": [
        (A, "anime, a girl with blue hair in a school uniform"), (A, "anime, a warrior with a sword under a red sky"),
        ("manga", "manga, black and white drawing of a boy running"), (A, "anime, a ninja on a rooftop at night"),
        (A, "anime, a samurai standing in a bamboo forest"), (A, "anime, a magical girl with a glowing staff"),
        (A, "anime, a giant robot in a ruined city"), (A, "anime, a quiet village with cherry blossoms"),
        (A, "anime, a boy with spiky hair powering up with golden light"),
        ("manga", "manga, a close-up of an angry face with speed lines"),
        (A, "anime, a cyberpunk city street with neon signs"), (A, "anime, a dragon flying over mountains")],
    "environments": [
        ("painting", "painting, landscape with mountains and a river"), (P, "photograph, sunset over the sea"),
        (P, "photograph, a snowy forest at dawn"), (P, "photograph, a desert with sand dunes"),
        (P, "photograph, a waterfall in a green jungle"), ("fantasy", "fantasy painting, a dragon flying over a castle"),
        ("scifi", "a spaceship over a futuristic city"), (P, "photograph, a field of flowers under a blue sky"),
        (P, "photograph, a foggy lake with mountains"), (P, "photograph, northern lights over a frozen lake"),
        ("kaiju", "a giant monster attacking a city at night"), (P, "photograph, a canyon with a river at noon")],
    "objects": [
        ("billboard", "a billboard by the highway"), (P, "photograph, a red bicycle leaning on a wall"),
        (P, "photograph, a wooden chair in an empty room"), (P, "photograph, a glass bottle on a table"),
        (P, "photograph, a wall clock on a white wall"), (P, "photograph, an acoustic guitar on a sofa"),
        (P, "photograph, a vintage motorcycle"), (P, "photograph, a blue umbrella in the rain"),
        (P, "photograph, a sailing boat on the sea"), (P, "photograph, a pair of sneakers on the floor"),
        (P, "photograph, a teapot and two cups"), (P, "photograph, a stop sign at a crossroads")],
}
EDITS = [", at night", ", in heavy rain", ", golden hour light", ", in winter snow"]

# separate pool for self-training (never the test prompts above)
TRAIN_SUBJECTS = {
    "photorealism": (P, ["a blue truck on a country road", "a farmhouse in a wheat field", "an old church in a village",
                         "a fishing boat in a harbour", "a tower on a hill", "a plate of oranges", "a busy market street",
                         "a cat on a windowsill", "a forest path in spring", "a stone bridge in a park",
                         "a glass of water on a table", "a green bus in the city", "a castle on a lake",
                         "a horse in a meadow", "a red barn in the snow", "a pier at sunrise"]),
    "cinematic": (C, ["a woman running through a dark forest", "a rainy rooftop at night", "a lone car in a parking lot",
                      "a soldier in the snow", "a neon diner at midnight", "a ship in a storm",
                      "a man in a long coat on a bridge", "an empty corridor with red light",
                      "a crowd in a stadium at night", "a lighthouse in fog", "a samurai at dawn",
                      "a city under a giant moon", "a motorcycle on a desert road", "two people talking in a car",
                      "smoke over a battlefield", "a monster silhouette behind buildings"]),
    "portraits": (P, ["portrait of a woman with long hair", "portrait of an old man with glasses",
                      "portrait of a girl in a red coat", "close-up portrait of a man in the rain",
                      "portrait of a farmer in a field", "portrait of a nurse smiling", "portrait of a teenage boy",
                      "portrait of a woman in sunlight", "portrait of a man in a suit",
                      "portrait of a grandmother in a kitchen", "portrait of a sailor", "portrait of a dancer"]),
    "hands": (P, ["a hand holding a pen", "hands holding a book", "a hand on a door handle", "hands washing dishes",
                  "a hand holding a flower", "hands cutting bread", "a hand holding a key", "hands planting a tree",
                  "a hand on a steering wheel", "hands holding a camera", "a child's hand in a parent's hand",
                  "hands clapping"]),
    "anime": (A, ["anime, a boy with a red scarf in the wind", "anime, a girl reading under a tree",
                  "anime, a swordsman on a cliff", "anime, a cat on a rooftop at sunset", "anime, a train in the countryside",
                  "anime, a wizard casting a spell", "anime, a mech pilot in a cockpit", "anime, a festival at night",
                  "anime, a hero with glowing eyes", "anime, a classroom in the afternoon", "anime, a storm over the sea",
                  "anime, a fox spirit in a forest", "manga, a girl laughing, black and white",
                  "manga, a fight scene with speed lines", "anime, a city at night from above", "anime, a knight in armour"]),
    "environments": (P, ["a frozen river in the mountains", "a tropical beach with palm trees", "a volcano at night",
                         "a meadow with wildflowers", "a rocky coast in a storm", "a pine forest in fog",
                         "a valley at sunrise", "a lake with reflections", "rolling hills in summer",
                         "a cave with a waterfall", "a glacier under blue sky", "an island at sunset"]),
    "objects": (P, ["a red mailbox", "a wooden table with books", "a kettle on a stove", "a pair of boots",
                    "a lamp on a desk", "a vase of roses", "a skateboard on a ramp", "a typewriter",
                    "a basket of bread", "a violin on a chair", "a bicycle in the snow", "a clock tower"]),
}


def train_pool() -> List[Dict]:
    out = []
    for cat, (style, subs) in TRAIN_SUBJECTS.items():
        for s in subs:
            pre = "" if s.startswith(("anime", "manga")) else ("cinematic film still, " if style == C else "photograph, ")
            out.append({"category": cat, "style": style if not s.startswith("manga") else "manga", "prompt": pre + s})
    test = {p for items in SUITE2.values() for _, p in items}
    return [x for x in out if x["prompt"] not in test]


def resolve_style(m: C1Model, style: str, fallback: bool) -> str:
    """With fallback on, a style the model never trained (random embedding) is replaced by the documented fallback,
    walking the chain until a trained style is found."""
    if not fallback:
        return style
    from ..c1model.styles import FALLBACK
    untrained = set(m.card.get("styles_untrained") or [])
    s, seen = style, set()
    while s in untrained and s not in seen:
        seen.add(s)
        s = FALLBACK.get(s, "any")
    return s


def ref_edit_tests(owner_dir: str, res: int, det=None) -> List[Dict]:
    """12 editing tests from real owner pictures: 4 with a face (cinematic), 4 anime, 4 photo / kaiju.
    Picked deterministically. These pictures are only used as edit inputs here."""
    from ..c1model.data import load_shards
    out = []
    plan = [("cinematic_dec22", C, 4, True), ("anime_ghibli_dec22", A, 2, False), ("anime_naruto_dec22", A, 2, False),
            ("view360_dec22", P, 2, False), ("kaiju_uploads_dec22", "kaiju", 2, False)]
    for name, style, k, need_face in plan:
        from .quality import shard_dirname
        sp = os.path.join(owner_dir, name, shard_dirname(res))
        if not os.path.isdir(sp):
            continue
        imgs, metas = load_shards([sp])
        rng = np.random.default_rng(2024)
        got = 0
        for i in rng.permutation(len(imgs)):
            pic = Image.fromarray(np.asarray(imgs[i])).resize((res, res), Image.BICUBIC)
            if need_face and det is not None:
                if not det.measure(pic)["faces"]:
                    continue
            cap = metas[i]["caption"]
            out.append({"category": "reference_editing", "style": style, "prompt": cap + EDITS[len(out) % len(EDITS)],
                        "reference": pic, "ref_id": metas[i].get("id"), "set": name})
            got += 1
            if got >= k:
                break
    return out


def run(model_dir: str, inspector_dir: str, replay: str, detector_dir: str, owner_dir: str, seeds=(0, 1, 2),
        steps: int = 25, guidance: float = 4.0, threads: int = 4, style_fallback: bool = False,
        save_images: Optional[str] = None, strength: float = 0.55, categories=None) -> Dict:
    torch.set_num_threads(threads)
    os.environ["CVISION_DETECTOR_DIR"] = detector_dir
    from .bench import base_loss
    from .inspector import Inspector
    from .judges import Judges
    from .understanding import latent_features
    m = C1Model.load(model_dir, "cpu")
    insp = Inspector.from_dir(inspector_dir, model=m)
    jcal = (insp.qcal or {}).get("judges")
    judges = Judges(detector_dir, jcal)
    det = insp.detectors
    tests = [{"category": c, "style": s, "prompt": p} for c, items in SUITE2.items() for s, p in items]
    tests += ref_edit_tests(owner_dir, m.res, det if hasattr(det, "measure") else None)
    if categories:
        tests = [t for t in tests if t["category"] in categories]
    if save_images:
        os.makedirs(save_images, exist_ok=True)
    items, t0 = [], time.time()
    feats_by_test: Dict[str, List] = {}
    for ti, t in enumerate(tests):
        st = resolve_style(m, t["style"], style_fallback)
        for s in seeds:
            ref = t.get("reference")
            if ref is not None:
                img = m.generate(t["prompt"], n=1, steps=steps, guidance=guidance, seed=s, style=st, init=ref,
                                 strength=strength)[0]
            else:
                img = m.generate(t["prompt"], n=1, steps=steps, guidance=guidance, seed=s, style=st)[0]
            rep = insp.inspect(img, t["prompt"], st, reference=ref, model=m, words=False, styles=False)
            jd = judges.judge(img, t["prompt"], ref)
            cats = rep["categories"]
            fa, ha, bo = cats["facial_anatomy_identity"], cats["hands_limbs"], cats["body_proportions"]
            key = f"{t['category']}|{t['prompt']}|{s}"
            it = {"key": key, "test": f"{t['category']}|{t['prompt']}", "seed": s, "category": t["category"],
                  "style": t["style"], "style_used": st, "overall": rep["overall"], "verdict": rep["verdict"],
                  "defects": len([d for d in rep["defects"] if d["severity"] >= 0.5]),
                  "areas": {c: v["score"] for c, v in cats.items() if v.get("score") is not None},
                  "judge": {k: jd.get(k) for k in ("prompt_hit", "recognisability", "reference_similarity",
                                                    "top_labels", "objects")},
                  "face": {"expected": fa.get("expected"), "found": fa.get("found"), "score": fa.get("score"),
                           "parts": fa.get("parts"), "identity": (fa.get("identity") or {}).get("score")},
                  "hands": {"expected": ha.get("expected"), "found": ha.get("found"), "score": ha.get("score"),
                            "fingers_seen": ha.get("fingers_seen")},
                  "body": {"expected": bo.get("expected"), "found": bo.get("found"), "score": bo.get("score")}}
            if ref is not None:
                a, b = latent_features(m, img), latent_features(m, ref)
                it["ref_latent_similarity"] = float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b) + 1e-9))
            items.append(it)
            if ref is None:
                feats_by_test.setdefault(t["prompt"], []).append(latent_features(m, img))
            if save_images:
                img.save(os.path.join(save_images, f"{ti:03d}_s{s}.png"))
        if (ti + 1) % 12 == 0:
            print(f"{ti + 1}/{len(tests)} tests, {time.time() - t0:.0f}s", flush=True)
    div = []
    for fs in feats_by_test.values():
        f = np.stack(fs)
        if len(f) > 1:
            d = np.linalg.norm(f[:, None] - f[None], axis=2)
            div.append(d[np.triu_indices(len(f), 1)].mean())
    res = {"bench": "cvision-bench-2", "model": m.card.get("version") or os.path.basename(model_dir),
           "model_dir": model_dir, "inspector": "cvision-inspector-2", "style_fallback": style_fallback,
           "seeds": list(seeds), "steps": steps, "guidance": guidance, "n": len(items), "tests": len(tests),
           "diversity": float(np.mean(div)) if div else None, "base_data_loss": base_loss(m, replay),
           "tests_list": [{k: v for k, v in t.items() if k != "reference"} for t in tests], "items": items}
    res.update(summarise(items))
    ro = insp.cal.get("real_overall")
    add_bar(res, float(np.median(ro)) if ro else None, insp.cal.get("frame_floors"))
    res["seconds"] = round(time.time() - t0, 1)
    return res


BAR_SCORE = 80.0          # Jamee: "Anything less than 80 is fail" (on the 0-100 scale below)
BAR_SHARE = 0.80          # "I need 8 or 9 out of 10"
REAL_TYPICAL = 90.0       # Jamee (Dec 23): a typical real photo scores 90


def score100(overall, real_median: float) -> Optional[float]:
    """0-100 score where the median REAL picture (inspector calibration real_overall) scores 90. Linear, capped."""
    if overall is None or not real_median:
        return None
    return float(min(100.0, REAL_TYPICAL * overall / real_median))


# Jamee (Dec 23): "Photos make the video so they judge harsher" - a picture is a video's starting frame, so a flaw in
# these areas fails the test whatever the average says. Each must be at least as good as a typical REAL picture
# (area score >= 0.5 = the real-picture middle). A face / hands / person asked for but missing scores 0 -> fails.
FRAME_KEY_AREAS = ("facial_anatomy_identity", "hands_limbs", "body_proportions", "texture_detail",
                   "object_geometry", "character_consistency")
FRAME_KEY_MIN = 0.5          # used only when no real-picture floors are known
# Floors (Dec 23): each key area must be no worse than the weakest quarter (25th percentile) of REAL pictures
# through the same inspector (calibration.json "frame_floors"). A missing face / hands / person that the prompt asks
# for scores 0 and fails. Measured: real pictures pass this whole bar 25% of the time at 128 px (most fails are
# faces the 128 px detectors can't find), so it is harsher than real photos - as asked.


def bar_check(item: Dict, real_median: float, floors: Optional[Dict[str, float]] = None) -> Dict:
    sc = score100(item.get("overall"), real_median)
    blocked = []
    if sc is None or sc < BAR_SCORE:
        blocked.append("score under 80")
    for a in FRAME_KEY_AREAS:
        v = (item.get("areas") or {}).get(a)
        if v is not None and v < (floors or {}).get(a, FRAME_KEY_MIN):
            blocked.append(a)
    idn = (item.get("face") or {}).get("identity")
    if idn is not None and idn < FRAME_KEY_MIN:
        blocked.append("face identity")
    return {"score100": sc, "bar_pass": not blocked, "bar_blocked_by": blocked}


def add_bar(res: Dict, real_median: float, floors: Optional[Dict[str, float]] = None) -> Dict:
    """Put the 0-100 score and Jamee's bar into a bench2 result (also used on older result files)."""
    res["bar"] = {"real_median_overall": real_median, "typical_real_scores": REAL_TYPICAL, "fail_under": BAR_SCORE,
                  "needed_share": BAR_SHARE}
    res["bar"].update(frame_key_areas=list(FRAME_KEY_AREAS), frame_floors=floors or {a: FRAME_KEY_MIN for a in FRAME_KEY_AREAS})
    for i in res["items"]:
        i.update(bar_check(i, real_median, floors))

    def rate(sub):
        return float(np.mean([i["bar_pass"] for i in sub])) if sub else None
    res["overall"]["bar80_pass_rate"] = rate(res["items"])
    for c, b in res["by_category"].items():
        b["bar80_pass_rate"] = rate([i for i in res["items"] if i["category"] == c])
    for sd, b in res["by_seed"].items():
        b["bar80_pass_rate"] = rate([i for i in res["items"] if str(i["seed"]) == sd])
    res["overall"]["score80_rate_before_key_checks"] = float(np.mean([(i["score100"] or 0) >= BAR_SCORE
                                                                      for i in res["items"]]))
    blocks = {}
    for i in res["items"]:
        for b in i["bar_blocked_by"]:
            blocks[b] = blocks.get(b, 0) + 1
    res["bar"]["blocked_by_counts"] = blocks
    res["bar"]["categories_meeting_bar"] = [c for c, b in res["by_category"].items() if b["bar80_pass_rate"] >= BAR_SHARE]
    return res


def _m(xs):
    xs = [x for x in xs if x is not None]
    return float(np.mean(xs)) if xs else None


def summarise(items: List[Dict]) -> Dict:
    def block(sub):
        out = {"n": len(sub), "mean_overall": _m([i["overall"] for i in sub]),
               "pass": sum(i["verdict"] == "pass" for i in sub), "fail": sum(i["verdict"] == "fail" for i in sub),
               "mean_defects": _m([i["defects"] for i in sub]),
               "judge_prompt_hit": _m([i["judge"]["prompt_hit"] for i in sub]),
               "judge_recognisability": _m([i["judge"]["recognisability"] for i in sub])}
        fe = [i for i in sub if i["face"].get("expected")]
        if fe:
            out["face_found_rate"] = _m([1.0 if i["face"].get("found") else 0.0 for i in fe])
        ff = [i["face"].get("score") for i in sub if i["face"].get("found")]
        if ff:
            out["face_quality_when_found"] = _m(ff)
        he = [i for i in sub if i["hands"].get("expected")]
        if he:
            out["hand_found_rate"] = _m([1.0 if i["hands"].get("found") else 0.0 for i in he])
        hf = [i["hands"].get("score") for i in sub if i["hands"].get("found")]
        if hf:
            out["hand_quality_when_found"] = _m(hf)
        fc = [f for i in sub for f in (i["hands"].get("fingers_seen") or []) if f]
        if fc:
            out["hands_with_extra_fingers"] = float(np.mean([f > 5 for f in fc]))
        be = [i for i in sub if i["body"].get("expected")]
        if be:
            out["body_found_rate"] = _m([1.0 if i["body"].get("found") else 0.0 for i in be])
        rs = [i["judge"]["reference_similarity"] for i in sub if i["judge"].get("reference_similarity") is not None]
        if rs:
            out["judge_reference_similarity"] = _m(rs)
            out["ref_latent_similarity"] = _m([i.get("ref_latent_similarity") for i in sub])
            idn = [i["face"]["identity"] for i in sub if i["face"].get("identity") is not None]
            if idn:
                out["face_identity"] = _m(idn)
        areas = {}
        for i in sub:
            for a, v in i["areas"].items():
                areas.setdefault(a, []).append(v)
        out["areas"] = {a: float(np.mean(v)) for a, v in areas.items()}
        return out
    res = {"overall": block(items)}
    res["by_category"] = {c: block([i for i in items if i["category"] == c])
                          for c in dict.fromkeys(i["category"] for i in items)}
    res["by_seed"] = {str(s): block([i for i in items if i["seed"] == s]) for s in dict.fromkeys(i["seed"] for i in items)}
    return res


def sheet(img_dir: str, tests: List[Dict], out: str, seed: int = 0, cols: int = 12, cell: int = 128):
    from PIL import ImageDraw
    rows = (len(tests) + cols - 1) // cols
    im = Image.new("RGB", (cols * cell, rows * (cell + 14)), "black")
    d = ImageDraw.Draw(im)
    for k, t in enumerate(tests):
        p = os.path.join(img_dir, f"{k:03d}_s{seed}.png")
        if not os.path.exists(p):
            continue
        x, y = (k % cols) * cell, (k // cols) * (cell + 14)
        im.paste(Image.open(p).resize((cell, cell)), (x, y))
        d.text((x + 2, y + cell), t["prompt"].replace("photograph, ", "").replace("cinematic film still, ", "")[:22],
               fill="white")
    im.save(out, quality=88)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--inspector", required=True)
    ap.add_argument("--replay", required=True)
    ap.add_argument("--detectors", required=True)
    ap.add_argument("--owner", required=True)
    ap.add_argument("--seeds", type=int, nargs="+", default=[0, 1, 2])
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--style-fallback", action="store_true")
    ap.add_argument("--save-images", default=None)
    ap.add_argument("--categories", nargs="*", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    r = run(a.model, a.inspector, a.replay, a.detectors, a.owner, a.seeds, threads=a.threads,
            style_fallback=a.style_fallback, save_images=a.save_images, categories=a.categories)
    json.dump(r, open(a.out, "w"), indent=1)
    if a.save_images:
        sheet(a.save_images, r["tests_list"], os.path.join(a.save_images, "sheet_seed0.jpg"))
    print(json.dumps({k: r[k] for k in ("model", "n", "diversity", "base_data_loss", "seconds")}, indent=1))
    print(json.dumps(r["overall"], indent=1))
    for c, b in r["by_category"].items():
        print(f"{c:18s} overall {b['mean_overall']:.3f} pass {b['pass']:3d} fail {b['fail']:3d} "
              f"judge-hit {b['judge_prompt_hit'] if b['judge_prompt_hit'] is not None else '-'}")


if __name__ == "__main__":
    main()


def compare_sheet(a_json: str, b_json: str, a_dir: str, b_dir: str, out: str, seed: int = 0, cell: int = 112):
    """Before / after sheet: for each test, picture A | picture B (same seed) and both scores, grouped by category."""
    from PIL import ImageDraw
    A, B = json.load(open(a_json)), json.load(open(b_json))
    ia = {i["key"]: i for i in A["items"]}
    ib = {i["key"]: i for i in B["items"]}
    tests = A["tests_list"]
    cols = 6
    w = cols * (2 * cell + 8)
    rows = (len(tests) + cols - 1) // cols
    im = Image.new("RGB", (w, 30 + rows * (cell + 26)), "black")
    d = ImageDraw.Draw(im)
    d.text((6, 8), f"left: {A['model']}   right: {B['model']}   (seed {seed}, inspector score under each)", fill="white")
    for k, t in enumerate(tests):
        key = f"{t['category']}|{t['prompt']}|{seed}"
        x, y = (k % cols) * (2 * cell + 8), 30 + (k // cols) * (cell + 26)
        for j, (dr, it) in enumerate(((a_dir, ia.get(key)), (b_dir, ib.get(key)))):
            p = os.path.join(dr, f"{k:03d}_s{seed}.png")
            if os.path.exists(p):
                im.paste(Image.open(p).resize((cell, cell)), (x + j * cell, y))
            if it and it.get("overall") is not None:
                col = "white"
                if j == 1 and ia.get(key) and ia[key].get("overall") is not None:
                    col = "lime" if it["overall"] > ia[key]["overall"] + 0.01 else (
                        "red" if it["overall"] < ia[key]["overall"] - 0.01 else "gray")
                d.text((x + j * cell + 2, y + cell + 1), f"{it['overall']:.2f}", fill=col)
        d.text((x + 40, y + cell + 12), t["category"][:14], fill="yellow")
    im.save(out, quality=88)
