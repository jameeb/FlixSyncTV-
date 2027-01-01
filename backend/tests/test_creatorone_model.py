"""VISTA <-> CreatorOne Video Generation Model contract. Run: python3 tests/test_creatorone_model.py
The real-model part runs only when CREATORONE_MODEL_BUNDLE points at a trained model (weights are never in this repository)."""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from creatorone_model import ContractError, Request, check_reply, generate
from vista.engines import CreatorOneModel

res = []
def check(name, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", name))
def refused(f):
    try: f(); return False
    except ContractError: return True

d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); img = os.path.join(d, "a.png"); open(img, "wb").write(b"x")
check("unknown request field is refused", refused(lambda: Request.from_dict(dict(output="a.mp4", wings=1))))
check("bad task is refused", refused(lambda: Request(output="a.mp4", task="dream").check()))
check("image_to_video without a picture is refused", refused(lambda: Request(output="a.mp4").check()))
check("video_to_video without a guide is refused", refused(lambda: Request(output="a.mp4", task="video_to_video").check()))
check("unknown reference kind is refused", refused(lambda: Request(output="a.mp4", start_image=img, references=[dict(kind="smell")]).check()))
check("strength out of range is refused", refused(lambda: Request(output="a.mp4", start_image=img, guide_strength=2).check()))
check("a guided request may take its length from the 3D scene (seconds=0)", Request(output="a.mp4", task="video_to_video", guide_video=img, seconds=0).check() is not None)
check("good request passes", Request(output="a.mp4", start_image=img, references=[dict(kind="character", path=img)]).check() is not None)
check("error reply must say why", refused(lambda: check_reply(dict(status="error"))))
check("ok reply with a missing video is refused", refused(lambda: check_reply(dict(status="ok", video=os.path.join(d, "none.mp4"), frames=1, fps=8, seconds=0, width=1, height=1, frame_times=[0], timings={}, model={}, used={}, ignored={}))))
check("ok reply needs one time per frame", refused(lambda: check_reply(dict(status="ok", video=img, frames=3, fps=8, seconds=0, width=1, height=1, frame_times=[0], timings={}, model={}, used={}, ignored={}))))
old = os.environ.pop("CREATORONE_MODEL_BUNDLE", None)
r = generate(dict(output=os.path.join(d, "o.mp4"), start_image=img))
check("no model configured: an error reply, not a crash", r["status"] == "error" and "CREATORONE_MODEL_BUNDLE" in r["error"])
check("VISTA engine says why it cannot take a shot", "CREATORONE_MODEL_BUNDLE" in CreatorOneModel().can({}))
if old: os.environ["CREATORONE_MODEL_BUNDLE"] = old

if os.path.isfile(os.environ.get("CREATORONE_MODEL_BUNDLE", "")) and os.environ.get("CREATORONE_MODEL_TEST_VIDEO"):
    bundle = os.environ["CREATORONE_MODEL_BUNDLE"]; h0 = subprocess.check_output(["sha256sum", bundle]).split()[0]
    out = os.path.join(d, "v.mp4")
    r = generate(dict(output=out, task="video_to_video", guide_video=os.environ["CREATORONE_MODEL_TEST_VIDEO"], seconds=1.0, steps=4,
                      dialogue="hello", references=[dict(kind="character", path=img)]))
    check("real model: video made", r["status"] == "ok" and os.path.getsize(out) > 0)
    check("real model: one time per frame", r["status"] == "ok" and len(r["frame_times"]) == r["frames"] == 9)
    check("real model: unusable inputs are reported, not dropped", r["status"] == "ok" and "dialogue" in r["ignored"] and r["ignored"]["references"][0]["kind"] == "character")
    check("real model: weights unchanged", subprocess.check_output(["sha256sum", bundle]).split()[0] == h0 and r["model"]["sha256"] == h0.decode())
    pk = dict(prompt="a forest", seconds=1.0, seed=0, guide_video=os.environ["CREATORONE_MODEL_TEST_VIDEO"], settings=dict(steps=4))
    e = CreatorOneModel(); check("VISTA engine accepts a guided shot", e.can(pk) is None)
    m = e.generate(pk, os.path.join(d, "e.mp4")); check("VISTA engine gets the model's reply back", m["model_reply"]["frames"] == 9 and os.path.isfile(os.path.join(d, "e.mp4")))
else: print("(real-model checks skipped: set CREATORONE_MODEL_BUNDLE, CREATORONE_MODEL_PATHS and CREATORONE_MODEL_TEST_VIDEO)")
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
