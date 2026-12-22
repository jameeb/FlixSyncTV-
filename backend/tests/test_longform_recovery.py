"""
Crash, retry, cancel, change-tracking, sound-sync and subtitle tests for creatorone_runtime, /api/longform and the video
job queue. Uses the TEST-ONLY stand-in generator (ffmpeg placeholder footage, not the CreatorOne Video Model).
Run:  python tests/test_longform_recovery.py      (needs fastapi, httpx, python-multipart, numpy, ffmpeg)
"""
import asyncio, json, os, re, shutil, signal, subprocess, sys, tempfile, threading, time, types, urllib.error
BACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BACK)
os.environ["CREATORONE_SHOT_RETRY_WAIT"] = "0"
TMP = tempfile.mkdtemp(prefix="longform-rec-")
import numpy as np
from creatorone_runtime import generator as G, media, pipeline as PL, project as P, recovery as R
results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)

def make(n=6, secs=1.0, scenes=1, root=None):
    pr = P.create(root or tempfile.mkdtemp(dir=TMP) + "/p", "T", "micro_episode", 10, spec={"width": 160, "height": 90, "fps": 24},
                  bible={"characters": {"A": {"name": "A"}, "B": {"name": "B"}}})
    sh = pr.segments[0]["shots"] = pr.segments[0]["shots"][:n]
    for i, s in enumerate(sh):
        s.update(seconds=secs, scene_id="SC%d" % (i * scenes // n), characters=["B" if i == n - 1 else "A"], speaking=[])
    pr.data["target_seconds"] = n * secs; pr.save()
    return pr
shots = lambda pr: pr.segments[0]["shots"]
have = lambda pr: [bool(pr.current_take(s)) for s in shots(pr)]

class Gen(G.StandInGenerator):
    def __init__(self, err=None, on=(), always=()): self.calls, self.err, self.on, self.always, self.seeds = [], err, on, always, []
    def generate(self, pk, out):
        self.calls.append(pk["shot"][-3:]); self.seeds.append(pk["seed"])
        if len(self.calls) in self.on or pk["shot"][-3:] in self.always: raise self.err
        return super().generate(pk, out)

# --- killed process ---
pr = make(8); code = ("import sys,time;sys.path.insert(0,%r)\nfrom creatorone_runtime import generator as G,pipeline as PL,project as P\n"
  "class S(G.StandInGenerator):\n def generate(s,p,o):\n  r=super().generate(p,o)\n  if p['shot'].endswith('006'): print('READY',flush=True); time.sleep(60)\n  return r\n"
  "PL.generate(P.Project.load(%r),S())") % (BACK, pr.root)
p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True); p.stdout.readline(); p.send_signal(signal.SIGKILL); p.wait()
pr = P.Project.load(pr.root); check("killed during shot 6: shots 1-5 are remembered, 6 is not", have(pr) == [True] * 5 + [False] * 3, have(pr))
before = [pr.current_take(s)["sha256"] for s in shots(pr)[:5]]; g = Gen(); PL.generate(pr, g)
check("resume makes only 6, 7 and 8", g.calls == ["006", "007", "008"], g.calls)
check("the 5 finished shots are byte-identical after resume", before == [media.sha256(pr.abspath(pr.current_take(s)["path"])) for s in shots(pr)[:5]])
check("no half-written files left", not [f for _, _, fs in os.walk(pr.root) for f in fs if ".part." in f])

# --- retries ---
pr = make(3); g = Gen(TimeoutError("busy"), on=(2,)); r = PL.generate(pr, g)
check("a passing fault is retried and the job completes", r["shots_generated"] == 3 and pr.current_take(shots(pr)[1])["attempts"] == 2, r)
for name, e, want in (("HTTP 503", urllib.error.HTTPError("u", 503, "", {}, None), 2), ("HTTP 429", urllib.error.HTTPError("u", 429, "", {}, None), 2),
                      ("HTTP 401", urllib.error.HTTPError("u", 401, "", {}, None), 0), ("missing program", FileNotFoundError("x"), 0),
                      ("bad arguments", subprocess.CalledProcessError(2, "x"), 0), ("killed by the system", subprocess.CalledProcessError(-9, "x"), 2),
                      ("disk full", OSError(28, "No space"), 0), ("6-hour timeout", subprocess.TimeoutExpired("x", 1), 1), ("unknown", RuntimeError("?"), 2)):
    check(f"retry rule: {name} -> {want} extra", R.retry_limit(e, 2) == want, R.retry_limit(e, 2))
pr = make(6, scenes=3); g = Gen(RuntimeError("bad shot"), always=("003",))
try: PL.generate(pr, g); x = None
except R.GenerationIncomplete as e: x = e
check("one bad shot: other scenes are finished, only its own scene waits", x and have(pr) == [True, True, False, False, True, True] and x.result["waiting"] == ["S01-SH004"], have(pr))
check("the reason is saved with the shot", "bad shot" in P.Project.load(pr.root).segments[0]["shots"][2]["last_error"]["error"])
PL.generate(pr, Gen()); check("next run fills the gap and clears the error", all(have(pr)) and "last_error" not in shots(pr)[2])
pr = make(6, scenes=6); g = Gen(FileNotFoundError("no such program"), always=("001",))
try: PL.generate(pr, g)
except R.GenerationIncomplete: pass
check("a setup error stops at once instead of failing every shot", g.calls == ["001"], g.calls)
class Short(Gen):
    def generate(self, pk, out):
        self.seeds.append(pk["seed"]); return G.StandInGenerator.generate(self, dict(pk, seconds=0.4) if len(self.seeds) == 1 else pk, out)
pr = make(1); g = Short(); PL.generate(pr, g)
check("a too-short clip is refused and remade with another seed", len(set(g.seeds)) == 2 and abs(media.probe(pr.abspath(pr.current_take(shots(pr)[0])["path"]))["duration"] - 1) < .1, g.seeds)

# --- what changed ---
pr = make(4); ref = os.path.join(pr.root, "face.png"); open(ref, "wb").write(b"one")
pr.data["bible"]["characters"]["B"]["identity_refs"] = ["face.png"]; PL.generate(pr, Gen())
check("nothing changed -> nothing listed", R.changed_shots(pr)["changed"] == [])
shots(pr)[1]["prompt"] = "new"; open(ref, "wb").write(b"two!")
c = {d["shot"][-3:]: d["changed"] for d in R.changed_shots(pr)["changed"]}
check("edited prompt and swapped reference picture are both found, nothing else", c == {"002": ["prompt"], "004": ["references"]}, c)
g = Gen(); PL.generate(pr, g); check("plain generate still leaves finished shots alone", g.calls == [], g.calls)
g = Gen(); PL.generate(pr, g, include_changed=True); check("include_changed remakes exactly those two", g.calls == ["002", "004"] and not R.changed_shots(pr)["changed"], g.calls)
for t in shots(pr)[0]["takes"]: t.pop("inputs")
check("older projects: unknown takes are counted, never remade", R.changed_shots(pr)["takes_without_fingerprint"] == 1 and not R.changed_shots(pr)["changed"])

# --- sound stays in sync ---
class Beep:
    name = "beep"
    def __init__(self, mode): self.mode = mode
    def generate(self, pk, out):
        i = int(pk["shot"][-3:]); a = ["-f", "lavfi", "-i", "anoisesrc=r=48000:a=0.01:d=%s" % (0.3 if i == 1 and self.mode == "short" else 1)]
        if i == 3: a = ["-f", "lavfi", "-i", "sine=f=1000:r=48000:d=1,volume=4"]
        if i == 1 and self.mode == "none": a = []
        media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=160x90:r=24:d=1"] + a + ["-map", "0:v"] + (["-map", "1:a", "-ac", "2", "-c:a", "aac"] if a else [])
                  + ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-frames:v", "24", out]); return {}
def onset(path):
    x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"], capture_output=True).stdout, np.float32)
    w = 160; t = np.arange(w) / 8000; e = np.array([abs((x[k:k + w] * np.exp(-2j * np.pi * 1000 * t)).mean()) for k in range(0, len(x) - w, 80)])
    return (int(np.argmax(e > .5 * e.max())) * 80 / 8000) if e.size else -1
for mode in ("full", "short", "none"):
    pr = make(4); PL.generate(pr, Beep(mode)); r = PL.render_segment(pr, pr.segments[0]); t = onset(pr.abspath(r["path"]))
    check(f"first shot with {mode} sound: the tone of shot 3 is at 2.0 s", abs(t - 2) < .05 and r["frames"] == 96, (t, r["frames"]))

# --- the frame handed to the next shot ---
for fps, secs in ((8, 2), (12, 1), (24, 2), (30, .5)):
    f = TMP + "/n%d.mp4" % fps; n = int(fps * secs)     # brightness steps up every frame, so the last frame is the brightest
    media.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=%d:d=%s" % (fps, secs), "-vf", "geq=lum='16+N*%d':cb=128:cr=128" % (200 // n), "-frames:v", str(n), "-crf", "4", "-pix_fmt", "yuv420p", f])
    want = 200 // n * (n - 1) / 219; got = float(media.frame_at(f, .05, from_end=True).mean()); ok = os.path.isfile(media.save_frame_png(f, .05, TMP + "/l.png", from_end=True))
    png = float(media.frame_at(TMP + "/l.png", 0).mean()); check(f"last frame of a {fps} fps, {secs} s shot is the true last frame", ok and abs(got - want) < .02 and abs(png - want) < .02, (want, got, png))

# --- subtitles ---
from services.subtitle_service import SubtitleService
pr = make(4); long = "This line is long enough that it cannot fit on two rows of forty two characters, so it has to be split into parts for the viewer."
shots(pr)[1]["cues"] = [{"start": .25, "end": .75, "text": "Hello <there>"}]; shots(pr)[2]["cues"] = [{"text": long}]; shots(pr)[3]["cues"] = [{"start": .5, "end": 9, "text": "End"}, {"start": 3, "end": 4, "text": "outside"}]
PL.generate(pr, Gen()); PL.render_all(pr); e = PL.export(pr); s = e["subtitles"]; srt = open(pr.abspath(s["srt"])).read(); subs = SubtitleService().parse_srt(srt)
check("export still passes and writes both subtitle files", e["status"] == "PASS" and open(pr.abspath(s["vtt"])).read().startswith("WEBVTT\n\n"), e["problems"])
check("lines sit at film time and never outlast their shot", (subs[0]["start"], subs[0]["end"]) == ("00:00:01,250", "00:00:01,750") and (subs[-1]["start"], subs[-1]["end"]) == ("00:00:03,500", "00:00:04,000"), subs)
check("no block over 2 rows x 42 characters, no words lost", all(len(r) <= 42 for x in subs for r in x["text"].split("\n")) and all(x["text"].count("\n") < 2 for x in subs) and " ".join(" ".join(x["text"].split()) for x in subs[1:-1]) == long)
check("a line outside its shot is dropped and counted", s["cues_dropped"] == 1)
check("a project without lines gets no subtitle file", PL.subtitles.write(make(2), TMP + "/none") is None)

# --- API ---
from fastapi import FastAPI, Header
from fastapi.testclient import TestClient
from pydantic import BaseModel
class User(BaseModel): id: str
def get_current_user(x_test_user: str = Header("alice")): return User(id=x_test_user)
sys.modules["auth"] = types.SimpleNamespace(User=User, get_current_user=get_current_user)
os.environ["LONGFORM_DIR"] = TMP + "/api"
import routes.longform_routes as LF
app = FastAPI(); app.include_router(LF.router); c = TestClient(app); A = "/api/longform"
gate = threading.Event()
class Slow(Gen):
    def generate(self, pk, out):
        if pk["shot"].endswith("003"): gate.wait(20)
        return super().generate(pk, out)
LF._generator = lambda: Slow()
pr = make(5, root=TMP + "/api/alice/abc"); jid = c.post(A + "/projects/abc/generate").json()["job_id"]
def until(f, t=60):
    end = time.time() + t
    while time.time() < end:
        j = c.get(f"{A}/jobs/{jid}").json()
        if f(j): return j
        time.sleep(.1)
    return j
j = until(lambda j: (j.get("progress") or {}).get("done") == 2)
check("progress: 2 of 5 done, with time left", j["progress"]["total"] == 5 and j["progress"]["eta_seconds"] is not None, j)
check("another user cannot see or cancel the job", c.get(f"{A}/jobs/{jid}", headers={"x-test-user": "bob"}).status_code == 404 and c.post(f"{A}/jobs/{jid}/cancel", headers={"x-test-user": "bob"}).status_code == 404)
rec = os.path.join(pr.root, "jobs", jid + ".json"); saved = open(rec).read()
c.post(f"{A}/jobs/{jid}/cancel"); gate.set(); j = until(lambda j: j["state"] != "running")
check("cancel stops after the current shot and keeps 3", j["state"] == "cancelled" and sum(have(P.Project.load(pr.root))) == 3, j)
open(rec, "w").write(saved); LF.JOBS.clear(); LF._STOP.clear()
j = c.get(f"{A}/jobs/{jid}").json(); check("after a restart the job is 'interrupted' and resumable, not lost", j["state"] == "interrupted" and j["resumable"] and j["progress"]["done"] == 2, j)
jid = c.post(A + "/projects/abc/generate").json()["job_id"]; j = until(lambda j: j["state"] != "running")
check("starting it again makes only the last 2 shots", j["state"] == "completed" and j["result"]["generate"]["shots_generated"] == 2, j)
check("job history is listed", len(c.get(A + "/projects/abc/jobs").json()["jobs"]) == 2)
d = P.Project.load(pr.root); d.data["bible"]["characters"]["A"]["identity_refs"] = ["gone.png"]; d.save()
r = c.post(A + "/projects/abc/generate"); check("a missing character picture is refused before work starts, without showing the path", r.status_code == 400 and r.json()["detail"]["missing"][0]["character"] == "A" and "gone" not in r.text, r.text)
check("bad job ids are refused", c.get(A + "/jobs/..%2F..%2Fproject").status_code == 404)

# --- which picture a shot starts from ---
class Seen(Gen):
    def generate(self, pk, out): self.anchors = getattr(self, "anchors", []) + [os.path.basename(pk["first_frame_anchor"] or "-")]; return super().generate(pk, out)
def starts(mode, scenes=1, env=None):
    pr = make(4, scenes=scenes); g = Seen()
    if mode: pr.data["generator"]["shot_start"] = mode
    if env: os.environ["CREATORONE_SHOT_START"] = env
    try: PL.generate(pr, g)
    finally: os.environ.pop("CREATORONE_SHOT_START", None)
    return [a.split("SH")[-1] for a in g.anchors]
chain = ["-", "001.v1.last.png", "002.v1.last.png", "003.v1.last.png"]; fresh = ["-"] + ["001.v1.first.png"] * 3
check("by default each shot starts from the last frame before it", starts(None) == chain, starts(None))
check("scene_start: every shot starts from the scene's opening frame", starts("scene_start") == fresh and starts(None, env="scene_start") == fresh, starts("scene_start"))
check("scene_start keeps scenes apart", starts("scene_start", 2) == ["-", "001.v1.first.png", "-", "003.v1.first.png"], starts("scene_start", 2))
check("a project's own choice beats the engine's", starts("last_frame", env="scene_start") == chain)
try: starts("nonsense"); ok = False
except ValueError: ok = True
check("an unknown start setting is refused", ok)

# --- video job queue ---
from services.video_gen_queue import JobStatus, VideoGenQueue
async def queue():
    d = TMP + "/q"; q = VideoGenQueue(d); a = await q.create_job("M", {}); b = await q.create_job("M", {}); k = await q.create_job("M", {}); await q.update_job_status(b, JobStatus.PROCESSING); await q.cancel_job(k)
    q = VideoGenQueue(d); check("restart: waiting job is back in line, the running one is failed with a reason", q.get_queue_size() == 1 and await q.get_next_job() == a and q.get_job(b).status == JobStatus.FAILED and "restarted" in q.get_job(b).error_message)
    a = await q.create_job("M", {}); await q.cancel_job(a); check("a job cancelled while waiting is never started", await q.get_next_job() is None)
    await q.update_job_status(a, JobStatus.COMPLETED, output_path="x"); check("a late result cannot un-cancel a job", q.get_job(a).status == JobStatus.CANCELLED)
    class Svc:
        is_loaded = True
        def get_service_info(self): return {"gpu_available": True, "gpu_message": "", "model_installed": True, "model_path": ""}
        def generate(self): time.sleep(.6); return "out.mp4", {}
    for m in ("ltx_studio:LTXStudio", "wan:WAN", "skyreels:SkyReels", "framepack:FramePack", "lucy_edit:LucyEdit", "unianimate:UniAnimate", "holocine:HoloCine", "ovi_video:OVIVideo", "stable_video_infinite:StableVideoInfinite", "mocha:MoCha", "lynx:Lynx"):
        f, n = m.split(":"); sys.modules[f"services.{f}_service"] = types.SimpleNamespace(**{n + "Service": Svc})
    try: import torch                                     # the worker's base module needs it; the web image does not carry it
    except ImportError: sys.modules["torch"] = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False), dtype=object, Tensor=object, float16=None)
    import services.video_gen_worker as W
    w = W.VideoGenWorker.__new__(W.VideoGenWorker); w.queue, w.model_services = q, {"M": Svc()}
    j = await q.create_job("M", {}); ticks = 0; t = asyncio.create_task(w.process_job(j))
    while not t.done(): await asyncio.sleep(.05); ticks += 1
    check("the site keeps answering while a video is made", ticks >= 8 and q.get_job(j).status == JobStatus.COMPLETED, ticks)
asyncio.run(queue())
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
