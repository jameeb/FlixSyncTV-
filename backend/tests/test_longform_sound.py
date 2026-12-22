"""
Dialogue timing, line levels, ambience and caption tests for creatorone_runtime.sound and /api/longform. Ground truth is known:
lines are 1 kHz bursts with silence around them, so what is heard in the finished film can be measured. No voice engine needed.
Run:  python tests/test_longform_sound.py      (needs fastapi, httpx, python-multipart, numpy, ffmpeg)
"""
import json, os, shutil, subprocess, sys, tempfile, time, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["CREATORONE_SHOT_RETRY_WAIT"] = "0"
TMP = tempfile.mkdtemp(prefix="longform-snd-")
import numpy as np
from creatorone_runtime import media, pipeline as PL, project as P, recovery as R, sound as S, subtitles
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)

def make(secs, fps=24, root=None, segs=1):
    pr = P.create(root or tempfile.mkdtemp(dir=TMP) + "/p", "T", "micro_episode" if segs == 1 else "half_hour_episode", None, spec={"width": 160, "height": 90, "fps": fps}, bible={"characters": {"A": {"name": "A"}}})
    for k, seg in enumerate(pr.segments):
        seg["shots"] = seg["shots"][:len(secs)]
        for s, t in zip(seg["shots"], secs): s.update(seconds=t, scene_id="SC1", speaking=[])
    pr.data["segments"] = pr.segments[:segs]; pr.data["target_seconds"] = sum(secs) * len(pr.segments); os.makedirs(pr.root + "/audio", exist_ok=True); pr.save()
    return pr
def line(pr, name, before, secs, after=.3, vol=.5, hz=1000):
    f = f"audio/{name}.wav"; n = lambda s: int(s * 48000); x = np.concatenate([np.zeros(n(before)), vol * np.sin(2 * np.pi * hz * np.arange(n(secs)) / 48000), np.zeros(n(after))])
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", "48000", "-ac", "1", "-i", "-", pr.root + "/" + f], input=x.astype(np.float32).tobytes(), check=True); return f
class Silent:                                             # like v5a: a picture with no sound at all
    name = "silent"
    def __init__(self): self.n = 0
    def generate(self, pk, out):
        self.n += 1; media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=%dx%d:r=%d:d=%s" % (pk["width"], pk["height"], pk["fps"], pk["seconds"]), "-frames:v", str(pk["frames"]), "-c:v", "libx264", "-pix_fmt", "yuv420p", out]); return {}
def pcm(p): return np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
def level(x, hz):                                         # tone level every 10 ms, 40 ms windows
    t = np.arange(320) / 8000; k = np.exp(-2j * np.pi * hz * t) * np.hanning(320) / 160; return np.array([2 * abs((x[i:i + 320] * k).sum()) for i in range(0, len(x) - 320, 80)])
def spans(x, hz):
    e = level(x, hz); on = e > .35 * np.percentile(e, 99); d = np.flatnonzero(np.diff(np.r_[0, on, 0])); return [(a * .01 + .02, b * .01 + .02) for a, b in zip(d[::2], d[1::2]) if b - a > 5]
shots = lambda pr: pr.segments[0]["shots"]

# --- measuring ---
pr = make([4, 6]); f = line(pr, "a", .7, 1.5, 1.0); m = S.measure(pr.root + "/" + f)
check("silence around a recording is not counted: 3.2 s file, 1.5 s of speech", abs(m["seconds"] - 1.5) < .1 and abs(m["in"] - .7) < .05, m)
quiet = S.measure(pr.root + "/" + line(pr, "q", .2, 1.0, vol=.02)); check("a quiet line is still found and its level measured", abs(quiet["seconds"] - 1) < .1 and quiet["lufs"] < m["lufs"] - 25, quiet)

# --- checking and fitting ---
pr = make([3, 10, 8, 2.5]); sh = shots(pr); sh[0]["lines"] = [{"character": "A", "text": "one", "audio": line(pr, "1", .5, 2.0)}, {"text": "two", "audio": line(pr, "2", .1, 2.5)}]; sh[3]["lines"] = [{"text": "three", "audio": line(pr, "3", 0, 1.0)}]
c = S.check(pr); check("a shot too short for its two lines is found before anything is made", [(i["shot"], i["problem"]) for i in c["issues"]] == [("S01-SH001", "too_short")], c)
total = pr.planned_seconds(); r = S.fit(pr); need = .2 + 2.0 + .25 + 2.5 + .2
check("fit lengthens only that shot, by just enough", len(r["changed"]) == 1 and need - .05 < sh[0]["seconds"] < need + .3 and sh[3]["seconds"] == 2.5 and S.check(pr)["status"] == "PASS", (r, sh[0]["seconds"]))
check("the film keeps its exact length, in whole frames", round(pr.planned_seconds() * 24) == round(total * 24) == sum(round(s["seconds"] * 24) for s in sh) and all(abs(s["seconds"] * 24 - round(s["seconds"] * 24)) < 1e-3 for s in sh), [s["seconds"] for s in sh])
check("the time comes evenly from the longest shots without dialogue", abs(sh[1]["seconds"] - sh[2]["seconds"]) < .05 and sh[1]["seconds"] < 8 and min(s["seconds"] for s in sh) >= 2, [s["seconds"] for s in sh])
g = Silent(); PL.generate(pr, g); PL.render_all(pr); e = PL.export(pr); x = pcm(pr.abspath(e["export"])); got = spans(x, 1000); d = sh[0]["seconds"] + sh[1]["seconds"] + sh[2]["seconds"]
pl = [e for t, s in ((0, sh[0]), (d, sh[3])) for e in [dict(e, start=e["start"] + t) for e in S.place(pr, s)]]; want = [(e["start"] + .02, e["start"] + .02 + n) for e, n in zip(pl, (2.0, 2.5, 1.0))]
check("a silent picture model gets its dialogue: all 3 lines are whole and on time in the finished film", e["status"] == "PASS" and len(got) == 3 and all(abs(a - c) < .06 and abs(b - z) < .06 for (a, b), (c, z) in zip(got, want)), (got, want, e["problems"]))
from services.subtitle_service import SubtitleService
sec = lambda s: int(s[:2]) * 3600 + int(s[3:5]) * 60 + float(s[6:].replace(",", "."))
cap = SubtitleService().parse_srt(open(pr.abspath(e["subtitles"]["srt"])).read())
check("captions follow the measured speech within 0.1 s, without being typed in", len(cap) == 3 and all(abs(sec(k["start"]) - a) < .1 and abs(sec(k["end"]) - b) < .1 for k, (a, b) in zip(cap, got)), (cap, got))

pr = make([3, 2]); sh = shots(pr); sh[0]["lines"] = [{"text": "x", "audio": line(pr, "1", 0, 4.0)}]
r = S.fit(pr); check("no spare time: nothing is changed and the reason is given", r["changed"] == [] and "enough time" in r["unresolved"][0]["reason"] and sh[0]["seconds"] == 3, r)
pr = make([3, 10, 10]); sh = shots(pr); sh[0]["lines"] = [{"text": "x", "audio": line(pr, "1", 0, 11.0)}]
r = S.fit(pr); check("a line longer than the generator's longest shot: told to split it", "split" in r["unresolved"][0]["reason"], r)
pr = make([3, 10]); PL.generate(pr, Silent()); sh = shots(pr); sh[0]["lines"] = [{"text": "x", "audio": line(pr, "1", 0, 4.0)}]
r = S.fit(pr); check("a finished shot is never resized", r["changed"] == [] and "already made" in r["unresolved"][0]["reason"], r)
c = S.check(pr); PL.render_all(pr); got = spans(pcm(pr.abspath(PL.current_render(pr.segments[0])["path"])), 1000)
check("its line then runs on over the cut instead of being cut off", len(got) == 1 and abs(got[0][1] - 4.2) < .1, got)
sh[1]["lines"] = [{"text": "y", "audio": sh[0]["lines"][0]["audio"], "start": 8.0}]; p = {i["problem"] for i in S.check(pr)["issues"]}; check("a line that would be cut at the end of a segment is found", "cut_off_at_segment_end" in p, p)
sh[1]["lines"][0]["start"] = .1; p = {i["problem"] for i in S.check(pr)["issues"]}; check("two shots talking over each other is found", "overlaps_previous" in p, p)
pr = make([3]); shots(pr)[0]["lines"] = [{"text": "one two three four five six seven eight nine ten"}]; c = S.check(pr)
check("a line with no recording yet is estimated, and says so", c["lines_estimated"] == 1 and c["issues"][0]["estimated"] is True and subtitles.film_cues(pr)[0] == [], c)

# --- levels ---
pr = make([4, 4, 4]); sh = shots(pr)
for s, (n, v) in zip(sh, (("loud", .9), ("mid", .2), ("soft", .01))): s["lines"] = [{"text": n, "audio": line(pr, n, .1, 3.0, vol=v)}]
PL.generate(pr, Silent()); r = PL.render_segment(pr, pr.segments[0]); lv = 20 * np.log10(level(pcm(pr.abspath(r["path"])), 1000) + 1e-9); a = [np.median(lv[int(t * 100):int((t + 2) * 100)]) for t in (.7, 4.7, 8.7)]
check("three recordings 39 dB apart come out within 1.5 dB of each other", max(a) - min(a) < 1.5, a)

# --- ambience ---
pr = make([3, 4, 3], segs=2); env = pr.data["bible"]["environments"]; line(pr, "hum", 0, 2.37, 0, vol=.3, hz=440); env["lab"] = {"ambience": "audio/hum.wav"}
for _, s in pr.all_shots(): s["environment"] = "lab"
shots(pr)[1]["lines"] = [{"text": "t", "audio": line(pr, "l", 0, 2.0)}]
g = Silent(); PL.generate(pr, g); PL.render_all(pr); e = PL.export(pr); x = pcm(pr.abspath(e["export"])); lv = 20 * np.log10(level(x, 440) + 1e-9); mid = lv[60:-60]
check("background sound never drops out: across 5 cuts, a segment join and 8 loops it stays within 3 dB", e["status"] == "PASS" and mid.max() - np.percentile(mid, .5) < 3 and mid.max() - mid.min() < 6, (mid.min(), np.median(mid), mid.max(), e["problems"]))
sp = spans(x, 1000); noise = np.random.default_rng(1).normal(0, .1, (48000 * 4, 2)).astype(np.float32); y = np.tile(S._loop(noise, 48000), (3, 1)); q = np.sqrt((y[:len(y) // 4800 * 4800, 0].reshape(-1, 4800) ** 2).mean(1)); check("a noisy background (rain, wind) also loops without a dip or a bump", 20 * np.log10(q.max() / q.min()) < 1.5, 20 * np.log10(q.max() / q.min()))
check("the line sits well above it", len(sp) == 1 and np.median(20 * np.log10(level(x, 1000)[int(sp[0][0] * 100) + 20:int(sp[0][1] * 100) - 20])) - np.median(mid) > 15, sp)
check("it fades in and out at the ends of the film", lv[2] < np.median(mid) - 8 and lv[-1] < np.median(mid) - 8, (lv[2], lv[-1]))
n = g.n; stale = [s["id"] for s in pr.segments if PL.segment_is_stale(pr, s)]; env["lab"]["ambience"] = {"src": "audio/hum.wav", "lufs": -30}
after = [s["id"] for s in pr.segments if PL.segment_is_stale(pr, s)]; PL.generate(pr, g, include_changed=True)
check("new background sound: segments are re-joined, no shot is made again", stale == [] and len(after) == 2 and g.n == n and R.changed_shots(pr)["changed"] == [], (stale, after, g.n, n))
v = [s["version"] for s in pr.segments]; PL.render_all(pr); shots(pr)[1]["lines"][0]["start"] = 1.0; done = PL.render_all(pr)["segments_rendered"]; check("moving one line re-joins only its own segment", done == ["S01"], done)
pr = make([2, 2]); PL.generate(pr, Silent()); r = PL.render_segment(pr, pr.segments[0]); from creatorone_runtime import generator as G
q = make([3, 4, 3, 5, 2]); PL.generate(q, G.StandInGenerator()); f = q.abspath(PL.render_segment(q, q.segments[0])["path"])
t = [float(v.strip(",")) for v in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "packet=pts_time", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.split()]
check("no hole in the sound after a cut", max(b - a for a, b in zip(t, t[1:])) < .022 and abs(len(pcm(f)) / 8000 - 17) < .03, (max(b - a for a, b in zip(t, t[1:])), len(pcm(f)) / 8000))
q = make([3, 2.5], segs=3); q.data["segments"] = q.segments * 1; PL.generate(q, G.StandInGenerator()); PL.render_all(q); e = PL.export(q); f = q.abspath(e["export"]); n = sum(int(s["seconds"] * 24) for _, s in q.all_shots())
t = sorted(float(v.split(",")[0]) for v in subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "packet=pts_time", "-of", "csv=p=0", f], capture_output=True, text=True).stdout.split())
check("every picture of the finished film sits exactly on its frame, across segment joins", e["status"] == "PASS" and len(t) == n and max(abs(x - i / 24) for i, x in enumerate(t)) < .001 and e["duration"] == round(n / 24, 3), (t[:2], len(t), n, e["duration"]))
check("a project with no lines or ambience needs no extra sound files", r["sound"] is None and not PL.segment_is_stale(pr, pr.segments[0]) and not [f for f in os.listdir(pr.root + "/segments") if not f.endswith((".mp4", ".list"))])
r.pop("sound"); check("projects joined before this update are not re-joined for nothing", not PL.segment_is_stale(pr, pr.segments[0]))

pr = make([2, 2]); PL.generate(pr, Silent()); shots(pr)[0]["lines"] = [{"text": "x", "audio": line(pr, "1", 0, 1.0)}]; real = media.run
def full(*a, **k): raise OSError(28, "No space left on device")
media.run = full
try: PL.render_segment(pr, pr.segments[0]); hit = False
except OSError: hit = True
media.run = real; left = [f for f in os.listdir(pr.root + "/segments") if not f.endswith(".list")]
check("a join that fails (disk full) leaves no working files, and works again afterwards", hit and left == [] and PL.render_segment(pr, pr.segments[0])["version"] == 1, left)

# --- API ---
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient
from pydantic import BaseModel
class User(BaseModel): id: str
def get_current_user(x_test_user: str = Header("alice")): return User(id=x_test_user)
sys.modules["auth"] = types.SimpleNamespace(User=User, get_current_user=get_current_user); os.environ["LONGFORM_DIR"] = TMP + "/api"
import routes.longform_routes as LF
app = FastAPI(); app.include_router(LF.router); c = TestClient(app); A = "/api/longform/projects/abc"; LF._generator = lambda: Silent()
pr = make([3, 8], root=TMP + "/api/alice/abc"); src = open(pr.root + "/" + line(pr, "up", .4, 4.0), "rb").read()
u = c.post(A + "/audio", files={"file": ("../../evil.mp3", src)}).json(); check("a recording can be uploaded and is measured", abs(u["speech_seconds"] - 4) < .1 and u["audio"].startswith("audio/") and "evil" not in u["audio"], u)
check("a file that is not sound is refused, nothing left behind", c.post(A + "/audio", files={"file": ("x.wav", b"#EXTM3U\nfile:///etc/passwd")}).status_code == 400 and len(os.listdir(pr.root + "/audio")) == 2, os.listdir(pr.root + "/audio"))
bad = [c.put(A + "/shots/S01-SH001/sound", json={"lines": [{"text": "x", "audio": p}]}).status_code for p in ("/etc/passwd", "../../bob/x.wav", "audio/none.wav")]; check("sound paths outside the project are refused", bad == [400] * 3, bad)
q = c.put(A + "/shots/S01-SH001/sound", json={"lines": [{"character": "A", "text": "Hello", "audio": u["audio"]}]}).json(); check("setting a line answers at once that the shot is too short", q["issues"][0]["problem"] == "too_short", q)
check("generate refuses to start while a line does not fit", c.post(A + "/generate").status_code == 400)
check("another user cannot upload, edit or fit", {c.post(A + "/audio", files={"file": ("a", src)}, headers={"x-test-user": "bob"}).status_code, c.post(A + "/dialogue/fit", headers={"x-test-user": "bob"}).status_code} == {404})
q = c.post(A + "/dialogue/fit").json(); check("fit fixes it through the site", q["check"]["status"] == "PASS" and len(q["fit"]["changed"]) == 1, q)
j = c.post(A + "/generate").json()["job_id"]; busy = c.post(A + "/dialogue/fit").status_code
while (s := c.get("/api/longform/jobs/" + j).json())["state"] == "running": time.sleep(.1)
check("then it generates, and edits are refused while the job runs", s["state"] == "completed" and busy == 409, (s, busy))
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
