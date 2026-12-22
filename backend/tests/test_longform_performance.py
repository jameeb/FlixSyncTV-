"""
Mouth timing, acting, sound effects, scene redo, picture reuse and Studios final cut tests. Ground truth is known: "speech" is
made from a buzz through two resonances, so the vowel (and so the mouth shape) at every moment is known.
Run:  python tests/test_longform_performance.py      (needs numpy, ffmpeg)
"""
import json, os, shutil, stat, subprocess, sys, tempfile, time
BACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, BACK)
src = open(os.path.join(BACK, "tests", "test_longform_sound.py")).read().split("# --- measuring ---")[0]
exec(src)                                                # the same helpers: make, line, Silent, pcm, level, spans, check
from creatorone_runtime import continuity, generator as G, performance as F
import importlib.util
sp = importlib.util.spec_from_file_location("studio_media", BACK + "/ecosystem/media.py"); M = importlib.util.module_from_spec(sp); sys.modules["studio_media"] = M; sp.loader.exec_module(M)

# --- mouth ---
def vowel(f1, f2, secs, f0=120, r=16000):
    n = int(secs * r); x = np.zeros(n); x[::r // f0] = 1
    for f, b in ((f1, 80), (f2, 110)):
        a = -2 * np.exp(-np.pi * b / r) * np.cos(2 * np.pi * f / r); c = np.exp(-2 * np.pi * b / r); y = np.zeros(n)
        for i in range(n): y[i] = x[i] - a * y[i - 1] - c * y[i - 2] if i > 1 else x[i]
        x = y
    return x / np.abs(x).max() * .5
def speech(pr, name, parts):
    x = np.concatenate([np.zeros(int(s * 16000)) if v is None else vowel(*v, s) for v, s in parts]); f = f"audio/{name}.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "16000", "-ac", "1", "-i", "-", "-ar", "48000", pr.root + "/" + f], input=x.astype(np.float32).tobytes(), check=True); return f
AH, EE, OO = (750, 1300), (290, 2250), (310, 850)
pr = make([4, 4]); f = speech(pr, "v", [(None, .5), (AH, .5), (None, .3), (EE, .5), (OO, .5), (None, .06), (AH, .5), (None, .4)])
q = F.built_in(pr.root + "/" + f); at = lambda t: next((c["value"] for c in q if c["start"] <= t < c["end"]), "X")
check("mouth: 'ah' opens wide, 'ee' shows teeth, 'oo' purses, pauses rest", [at(t) for t in (.2, .75, 1.15, 1.55, 2.05, 2.6, 3.1)] == ["X", "D", "X", "B", "F", "D", "X"], [at(t) for t in (.2, .75, 1.15, 1.55, 2.05, 2.6, 3.1)])
check("mouth: lips close in a 60 ms gap inside speech", any(c["value"] == "A" and 2.25 < c["start"] < 2.4 for c in q), q)
check("mouth: shapes join up with no gaps or overlaps, none shorter than 20 ms", all(abs(a["end"] - b["start"]) < 1e-6 for a, b in zip(q, q[1:])) and min(c["end"] - c["start"] for c in q) >= .0199, q)
sh = shots(pr); sh[1].update(lines=[{"character": "A", "text": "ah ee oo ah", "audio": f, "start": .5}], characters=["A"], acting={"A": {"emotion": "worried", "intensity": .8, "gaze": "left", "gesture": "point"}})
p = F.shot_performance(pr, sh[1])["A"]; ah = [c for c in p["mouth"] if c["value"] == "D"][0]
check("mouth and voice share one clock: silence at the start of the recording is not added twice", abs(ah["start"] - .52) < .04, ah)
check("the expression comes just before the first word and leaves just after the last", abs(p["acting"]["start"] - .2) < .02 and abs(p["acting"]["end"] - (p["speaking"][0][1] + .3)) < .02 and p["acting"]["emotion"] == "worried", p["acting"])
check("the video generator receives it with the shot", continuity.packet(pr, pr.segments[0], sh[1])["performance"]["A"]["mouth"] == p["mouth"])
PL.generate(pr, Silent()); PL.render_all(pr); e = PL.export(pr); d = json.load(open(pr.abspath(e["performance"]["file"])))["characters"]["A"]; hum = pcm(pr.abspath(e["export"])); w = 160
env_ = np.array([np.sqrt((hum[i:i + w] ** 2).mean()) for i in range(0, len(hum) - w, w)]); on = np.flatnonzero(env_ > .1 * env_.max())[0] * .02; m0 = next(c["start"] for c in d["mouth"] if c["value"] not in "XA")
check("in the finished film the mouth opens within 0.06 s of the voice", abs(m0 - on) < .06 and e["status"] == "PASS", (m0, on, e["problems"]))
sh[1]["acting"]["A"]["emotion"] = "angry"; check("a changed emotion marks that shot for remaking, and only that shot", [c["shot"] for c in R.changed_shots(pr)["changed"]] == ["S01-SH002"], R.changed_shots(pr))
sh[1]["acting"] = {"A": {"emotion": "blorp"}, "Z": {}}; check("unknown emotions and characters who are not in the shot are reported", len([i for i in S.check(pr)["issues"] if i["problem"] == "acting"]) == 2, S.check(pr))
fake = TMP + "/rhubarb"; open(fake, "w").write('#!/bin/sh\necho \'{"mouthCues":[{"start":0,"end":0.5,"value":"X"},{"start":0.5,"end":1.0,"value":"G"}]}\'\n'); os.chmod(fake, 0o755); os.environ["CREATORONE_RHUBARB"] = fake
m, c = F.mouth(pr.root + "/" + f, "x"); check("Rhubarb is used when it is set up (tested with a stand-in program, not the real one)", m == "rhubarb" and c[1]["value"] == "G"); os.environ["CREATORONE_RHUBARB"] = "/nope"
check("and without it the built-in method takes over", F.mouth(pr.root + "/" + f, "x")[0] == "built-in"); del os.environ["CREATORONE_RHUBARB"]

class Key:                                               # a stand-in for Blender's shape keys; the script has not been run in Blender itself
    def __init__(self, n): self.n, self.value = n, 0
    def keyframe_insert(self, what, frame): seen_keys.append((self.n, frame, self.value))
seen_keys, marks = [], []; ns = types.SimpleNamespace
kb = {k: Key(k) for k in ["Mouth_" + c for c in F.SHAPES if c != "F"] + ["Emotion_worried", "Look_left"]}
class Rig:                                                                    # an armature that records which arm movement was laid on it
    type = "ARMATURE"
    def animation_data_create(self): self.animation_data = ns(nla_tracks=ns(new=lambda: ns(name="", strips=ns(new=lambda n, f, a: marks.append((n, f)) or ns()))))
rig = Rig()
sys.modules["bpy"] = ns(context=ns(scene=ns(render=ns(fps=24, fps_base=1), timeline_markers=ns(new=lambda n, frame: marks.append((n, frame))))), data=ns(actions={"Gesture_point": ns(name="Gesture_point")}, objects={"A": ns(type="MESH", find_armature=lambda: rig, data=ns(shape_keys=ns(key_blocks=kb)))}))
import io, contextlib
said = io.StringIO()
with contextlib.redirect_stdout(said): exec(compile(F.blender_script(pr.abspath(e["performance"]["file"])), "b", "exec"), {})
d_on = [f for n, f, v in seen_keys if n == "Mouth_D" and v == 1][0]; d0 = [c for c in d["mouth"] if c["value"] == "D"][0]
check("Blender script: mouth, expression, gaze and gesture drive the model on the right frames; a missing shape is named, not fatal (stand-in Blender)", abs(d_on - (d0["start"] * 24 + 1.75)) < .01 and any(n == "Emotion_worried" and v == .8 for n, f, v in seen_keys) and any(n == "Look_left" and v == 1 for n, f, v in seen_keys) and [m[0] for m in marks] == ["Gesture_point"] and "A/Mouth_F" in said.getvalue(), (d_on, d0, marks, said.getvalue()))

# --- effects ---
pr = make([2, 2, 2]); shots(pr)[1]["effects"] = [{"src": line(pr, "bang", 0, .5, 0, hz=1000), "at": 1.8}]; PL.generate(pr, Silent()); r = PL.render_segment(pr, pr.segments[0]); g = spans(pcm(pr.abspath(r["path"])), 1000)
check("a sound effect plays on time and rings on over the cut", len(g) == 1 and abs(g[0][0] - 3.8) < .06 and abs(g[0][1] - 4.3) < .08, g)

# --- redo one scene ---
pr = make([2, 2, 2], segs=2); al = [s for _, s in pr.all_shots()]
for s, k in zip(al, "AABBCC"): s["scene_id"] = k
PL.generate(pr, Silent()); PL.render_all(pr); v = [s["version"] for s in al]; g = Silent(); PL.generate(pr, g, scene="B"); done = PL.render_all(pr)["segments_rendered"]
check("redoing scene B remakes its 2 shots across 2 segments and nothing else", g.n == 2 and [b["version"] - a for a, b in zip(v, al)] == [0, 0, 1, 1, 0, 0] and done == ["S01", "S02"], (g.n, done))
try: PL.generate(pr, g, scene="nope"); bad = False
except KeyError: bad = True
check("an unknown scene is refused", bad)

# --- picture reuse ---
pr = make([5, 5, 5]); PL.generate(pr, G.StandInGenerator()); a = PL.render_segment(pr, pr.segments[0]); shots(pr)[0]["effects"] = [{"src": line(pr, "x", 0, .3, 0), "at": 1}]; b = PL.render_segment(pr, pr.segments[0])
md5 = lambda r: subprocess.run(["ffmpeg", "-v", "error", "-i", pr.abspath(r["path"]), "-map", "0:v", "-f", "md5", "-"], capture_output=True, text=True).stdout
check("only sound changed: the picture is copied, frame for frame the same", not a["picture_reused"] and b["picture_reused"] and md5(a) == md5(b) and len(md5(a)) > 10)
PL.generate(pr, G.StandInGenerator(), scene="SC1"); check("a remade shot is never served from the old picture", not PL.render_segment(pr, pr.segments[0])["picture_reused"])
pr.spec["crf"] = 28; check("nor when the quality setting changes", not PL.render_segment(pr, pr.segments[0])["picture_reused"])

# --- Studios final cut ---
def clip(n, secs, aud, hz=300, fps=24):
    p = f"{TMP}/{n}.mp4"; a = [] if aud is None else ["-f", "lavfi", "-i", f"sine=f={hz}:r=48000:d={aud},volume=4"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc=s=320x180:r={fps}:d={secs}"] + a + ["-map", "0:v"] + (["-map", "1:a", "-c:a", "aac"] if a else []) + ["-pix_fmt", "yuv420p", p], check=True); return p
o = TMP + "/cut.mp4"; b = clip("b", 2, 2, 1000)
r = M.final_cut([{"path": clip("a", 3, .5), "shot_id": 1}, {"path": b, "shot_id": 2}], o); g = spans(pcm(o), 1000)
check("Studios cut: short sound no longer shortens the picture", abs(r["runtime_s"] - 5) < .03 and abs(g[0][0] - 3) < .05 and r["timeline"][1]["start"] == 3, (r, g))
r = M.final_cut([{"path": clip("c", 3, None)}, {"path": b}], o); check("Studios cut: a silent clip (v5a) keeps later sound on time", abs(spans(pcm(o), 1000)[0][0] - 3) < .05 and abs(r["runtime_s"] - 5) < .03, r)
r = M.final_cut([{"path": clip("d", 1.25, 1.25)}] * 24 + [{"path": b}], o); check("Studios cut: after 24 cuts sound and picture still agree", abs(spans(pcm(o), 1000)[-1][0] - 30) < .05 and abs(r["runtime_s"] - 32) < .03, (spans(pcm(o), 1000), r["runtime_s"]))
seen = []; r = M.final_cut([{"path": b, "shot_id": "s"}], o, subtitles=lambda tl: seen.append(tl) or [{"start": .5, "end": 1.5, "text": "Hi"}], burn_subtitles=True, music=clip("m", 1, 1))
check("Studios cut: subtitles and music in a single pass", len(seen) == 1 and seen[0][0]["end"] == 2 and "00:00:00,500 --> 00:00:01,500" in open(r["subtitles"]).read() and abs(r["runtime_s"] - 2) < .05, r)
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
