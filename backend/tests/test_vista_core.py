"""VISTA without any model files: planning, reasoning, memory, engine choice, corrections. The video models here are tiny test ones and are only used to prove
the logic; real models are proven in docs/vista/TEST_RESULTS.md. Run: python tests/test_vista_core.py"""
import os, subprocess, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2, numpy as np
from vista import Vista
from vista.engines import Router
from vista.memory import ProductionMemory
from vista.reasoning import Unavailable, choose, guard, scatter
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" — {d}"), flush=True)
T = tempfile.mkdtemp()
# ---- reasoning
def say(c, p, wait=0):
    def f(q): time.sleep(wait); return dict(choice=c, confidence=p, reason="r")
    return f
def boom(q): raise ValueError("broken")
def gone(q): raise Unavailable("not here")
a = scatter({}, {"a": say("x", .9), "b": say("y", .6), "c": say("x", .5), "d": boom, "e": gone, "slow": say("y", 1, 3)}, timeout=1, workers=6)
check("a broken, missing or slow model does not stop the others", [r["error"] for r in a] == [None, None, None, "failed", "unavailable", "timeout"], [r["error"] for r in a])
c = choose(a); check("the choice with most weight wins and the split is shown", c["choice"] == "x" and c["disagree"] and c["answered"] == 3, c)
check("a trusted model outweighs a surer one with a bad record", choose(a, lambda m: {"b": .95}.get(m, .2))["choice"] == "y")
P, F = say("pass", .8), say("fail", .9)
g = lambda **k: guard(scatter({}, k))["verdict"]
check("one well-founded objection refuses a take", g(a=P, b=P, c=F) == "fail"); check("an unsure objection asks a person", g(a=P, b=P, c=say("fail", .5)) == "ask"); check("too few answers never count as approval", g(a=P, b=gone, c=boom) == "ask"); check("agreement passes", g(a=P, b=P) == "pass")
# ---- memory
m = ProductionMemory(T + "/m"); e = lambda *v: np.array(v, np.float32) / np.linalg.norm(v)
m.person("ANA", e(1, 0, 0)); m.person("BO", e(0, 1, 0)); check("a known person is recognised, a stranger is not", m.who(e(1, .1, 0))[0] == "ANA" and m.who(e(0, .1, 1))[0] is None)
for _ in range(6): m.record("judge", "j", True)
m2 = ProductionMemory(T + "/m"); check("memory survives a restart", m2.who(e(1, 0, 0))[0] == "ANA" and m2.trust("judge", "j") > .8 and m2.trust("judge", "new") == .5)
# ---- planning
S = "INT. LAB - NIGHT\n\nANA runs to the door.\n\nANA\nWe have to leave now.\n\nBO\nNot without the drive.\n\nEXT. ROOF - DAY\n\nThe city burns below.\n\nINT. LAB - NIGHT\n\nBO finds the drive.\n"
pic = T + "/p.png"; cv2.imwrite(pic, np.full((90, 160, 3), 120, np.uint8))
class Paint:
    """Test model: one colour that drifts."""
    def __init__(self, name, can=None): self.name, self.no, self.made = name, can, []
    def can(self, pk): return self.no
    def generate(self, pk, out):
        self.made.append((pk["shot"], pk["seed"])); subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=0x%02x5070:s=%dx%d:r=%d:d=%f" % (40 + len(self.made), pk["width"], pk["height"], pk["fps"], pk["seconds"]), "-pix_fmt", "yuv420p", out], check=True); return {}
bad, good, never = Paint("bad"), Paint("good"), Paint("never", "no picture")
v = Vista(T + "/f", [bad, never, good]); v.learn_person = lambda *a: {}
r = v.plan(S, "T", {"characters": {"Ana": pic, "Cy": pic}, "places": {"LAB": pic}}, spec=dict(width=160, height=90, fps=8), target_minutes=15); pr = v.project; sh = [s for _, s in pr.all_shots()]
words = " ".join(S.split()); check("every prompt is the script's own words", all(s["source"] == "heading" or s["prompt"].split(": ", 1)[-1] in words or "in conversation" in s["prompt"] for s in sh), [s["prompt"] for s in sh])
check("missing and unused pictures are reported", r["references"]["characters_without_picture"] == ["BO"] and r["references"]["pictures_nobody_uses"] == ["CY"] and r["references"]["places_without_picture"] == ["roof"], r["references"])
check("a short script is not padded to the asked length", r["seconds"] < 60 and any("Nothing was added" in n for n in r["notes"]), r["notes"])
long_ = "\n".join("INT. ROOM %d - DAY\n\nANA crosses the room, checks the window, then sits and reads the letter again while the rain keeps on outside.\n\nANA\n%s\n" % (i, "This is the line she says about the letter and the rain. " * 5) for i in range(36))
v15 = Vista(T + "/long"); r15 = v15.plan(long_, "L", spec=dict(width=160, height=90, fps=24), target_minutes=15); p15 = v15.project; s15 = [s for _, s in p15.all_shots()]
check("a 15-minute script becomes a full plan: every scene, in order, frame-exact, in segments", r15["seconds"] > 840 and [x["id"] for x in r15["scenes"]] == list(dict.fromkeys(s["scene_id"] for s in s15)) and len(r15["scenes"]) == 36 and all(abs(s["seconds"] * 24 - round(s["seconds"] * 24)) < 1e-3 and s["seconds"] <= 11.5 for s in s15) and r15["segments"] >= 3, (r15["seconds"], r15["segments"], r15["shots"]))
# ---- producing and correcting
v.judges.all = lambda: {"size": P, "eye": lambda q: dict(choice="fail" if bad.made and q["video"].count("v1") and good.made == [] or v.project.current_take(v.project.shot(cur[0])[1])["generator"] == "bad" else "pass", confidence=.9, reason="painted by bad")}
cur = [None]; make = v.make_shot
def tracked(p, s, h): cur[0] = h["id"]; h["source"] = "heading"; return make(p, s, h)
v.make_shot = tracked; out = v.produce(); first, rest = out["shots"][0], out["shots"][1:]
check("a refused take goes to the next model, and that one is approved", first["engine"] == "good" and first["take"] == 2 and out["passed"] == out["made"] == len(sh), out)
check("a model that cannot take a shot is never sent one", not never.made); check("after refusals the better model goes first", len(bad.made) < len(sh), len(bad.made))
check("refused takes are kept, not deleted", os.path.isfile(v.project.abspath(v.project.shot(first["shot"])[1]["takes"][0]["path"])))
n = len(good.made); check("running again redoes nothing", v.produce()["made"] == 0 and len(good.made) == n)
s0 = sh[-1]["id"]; seeds = [x for i, x in good.made if i == s0]; v.correct({"issues": [{"where": s0, "problems": ["colour shift"]}]}); check("a continuity problem sends only that shot back, with a new seed", len(good.made) == n + 1 and good.made[-1][0] == s0 and good.made[-1][1] not in seeds, good.made[-1])
e = v.export(); check("the film is joined at the planned length", os.path.isfile(e["path"]) and abs(e["duration"] - r["seconds"]) < .3, (e["duration"], r["seconds"]))
v.judges.all = lambda: {"a": P, "b": say("fail", 1)}; x = v.produce(only=[s0]); refused = False
try: v.export()
except RuntimeError: refused = True
check("when no take passes, a person is called and the film is not exported", x["needs_person"] == [s0] and refused and len([t for t in v.project.shot(s0)[1]["takes"]]) == 5, x)
v.judges.all = lambda: {"a": P, "b": P, "acting": gone}; q = v.review("x.mp4", must_act=True, shot="z"); check("an action nobody checked is never approved", q["verdict"] == "ask" and "not_checked" in q)
v.decide("z", False); check("the director's word changes how much a judge is trusted", v.memory.trust("judge", "a") < .5)
w = Vista(T + "/empty"); check("with nothing watched it says so instead of guessing", w.ask("where is Ana?")["answer"] is None)
with w.memory.db() as c: c.execute("INSERT INTO Footage VALUES('v','p','film',NULL,NULL,1,0)")
w.memory.person("ANA", np.array([1, 0], np.float32)); x = w.ask("Where is Marcus?"); check("a name nobody knows is not answered with somebody else", x["answer"] is None and "Marcus" in x["why"], x)
from vista.reasoning import LanguageModel
class Yes(LanguageModel):
    def _judge(self, q): return dict(choice="pass", confidence=1., reason="looks great")
class Fair(LanguageModel):
    def _judge(self, q): return dict(choice="fail" if q.get("measured", {}).get("frozen") else "pass", confidence=.9, reason="")
check("a language model that passes everything may not judge", not Yes(None)._can_tell()); check("one that can say no may", Fair(None)._can_tell())
from vista.understanding.segmentation.segments import fixed_segments, split_at
g = split_at(fixed_segments(7.), [3., 4., 6.5]); check("no described moment crosses a cut, and none is lost", [(x.start, x.end) for x in g] == [(0, 2), (2, 3), (3, 4), (4, 6), (6, 6.5), (6.5, 7)] and [x.segment_id for x in g] == list(range(6)), g)
print(f"\n{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
