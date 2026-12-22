"""
Script-guided mouth timing, the character animator, and lossless fast joins.
P, B and M timing is measured against espeak-ng's own report of every sound (when espeak-ng is installed; it is a test tool only).
The drawn mouth is checked by reading it back out of the finished film's pixels.
Run:  python tests/test_longform_acting.py      (needs numpy, opencv, ffmpeg)
"""
import ctypes as C, ctypes.util, json, os, shutil, subprocess, sys, tempfile, wave
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2, numpy as np
from creatorone_runtime import animator as A, continuity, generator as G, media, performance as F, pipeline as PL, project as P, sound as S, speech as Z
TMP = tempfile.mkdtemp(prefix="longform-act-"); results = []
def check(name, ok, detail=""):
    results.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + name + ("" if ok else f" — {detail}"), flush=True)

# --- words to sounds ---
s = lambda t: "".join(x for x, _ in Z.sounds(t))
labials = lambda t: "".join(x for x in s(t) if x in "pbm")
check("P, B and M are read from the words, silent ones left out", labials("Bob climbed the lamp, a phone, a happy lamb, no debt") == "bbmmppm", labials("Bob climbed the lamp, a phone, a happy lamb, no debt"))
check("numbers are spoken", s("42") == s("forty two") and s("1907") == s("one thousand nine hundred seven"))
check("text it cannot read is refused, not guessed", Z.sounds("東京は雨です") == [] and Z.sounds("...") == [])

# --- timing against a voice that reports its own sounds ---
lib = ctypes.util.find_library("espeak-ng")
def make_say():
    L = C.CDLL(lib)
    class ID(C.Union): _fields_ = [("number", C.c_int), ("string", C.c_char * 8)]
    class EV(C.Structure): _fields_ = [("type", C.c_int), ("uid", C.c_uint), ("tpos", C.c_int), ("length", C.c_int), ("audio", C.c_int), ("sample", C.c_int), ("user", C.c_void_p), ("id", ID)]
    rate = L.espeak_Initialize(1, 0, None, 1); buf, ev = [], []
    @C.CFUNCTYPE(C.c_int, C.POINTER(C.c_short), C.c_int, C.POINTER(EV))
    def cb(w, n, e):
        if w and n > 0: buf.append(np.ctypeslib.as_array(w, (n,)).copy())
        i = 0
        while e[i].type != 0:
            if e[i].type == 7: ev.append((e[i].audio / 1000, e[i].id.string.decode(errors="replace")))
            i += 1
        return 0
    L.espeak_SetSynthCallback(cb); make_say.keep = (L, cb)
    def say(t, voice, path):
        buf.clear(); ev.clear(); L.espeak_SetVoiceByName(voice.encode()); L.espeak_SetParameter(1, 150, 0); b = t.encode()
        L.espeak_Synth(b, len(b) + 1, 0, 0, 0, 1, None, None); L.espeak_Synchronize(); x = np.concatenate(buf)
        with wave.open(path, "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(x.tobytes())
        return [(a, b2, p.strip("',_:;|=%")[:1]) for (a, p), (b2, _) in zip(ev, ev[1:] + [(len(x) / rate, "")])]
    return say
LINES = ["Bob may bring some paper to Mabel before breakfast.", "Pam, bury the map under the maple tree by the old bridge.", "Remember my name when the bombs begin to drop.", "Perhaps Emma keeps the purple umbrella in a wooden box."]
def f1(cues_for):
    tp = fp = fn = 0
    for v in ("en-us", "en-gb", "en-us+f3"):
        for t in LINES:
            p = TMP + "/v.wav"; ph = say(t, v, p); F._CACHE.clear(); S._pcm.cache_clear() if hasattr(S._pcm, "cache_clear") else None
            pred = [(c["start"], c["end"]) for c in cues_for(p, t) if c["value"] == "A"]; used = set()
            for a, b, k in ph:
                if k not in tuple("pbm") or b - a < .02: continue
                m = [i for i, (c, d) in enumerate(pred) if i not in used and c < b + .04 and d > a - .04]
                if m: used.add(min(m, key=lambda i: abs(sum(pred[i]) - a - b))); tp += 1
                else: fn += 1
            fp += len(pred) - len(used)
    return tp / (tp + fn), tp / (tp + fp)
if lib:
    say = make_say(); found, right = f1(lambda p, t: F.scripted(p, t) or F.built_in(p)); f0, r0 = f1(lambda p, t: F.built_in(p))
    check("P, B, M: at least 85% found and 80% of closures correct, both far better than by ear", found >= .85 and right >= .8 and right > r0 + .3 and found > f0 + .15, (found, right, f0, r0))
    p = TMP + "/v.wav"; say(LINES[0], "en-us", p); check("a script that does not match the recording is refused", F.scripted(p, "The storm took the tower and then everything went silent at once.") is None)
    say(LINES[1], "en-us", p); F._CACHE.clear(); check("the method used is recorded: script, then by ear", F.mouth(p, LINES[1])[0] == "script" and F.mouth(p, "")[0] == "built-in")
else:
    print("(espeak-ng not installed: timing against known speech not measured here)")

# --- drawing ---
def packet(acting=None, mouth=(), fps=24, secs=1.0, chars=("A",), framing="close"):
    return {"width": 320, "height": 240, "frames": int(secs * fps), "fps": fps, "seconds": secs, "shot": "S", "framing": framing, "characters": {c: {} for c in chars}, "environment": {"id": "e"},
            "performance": {chars[0]: {"mouth": list(mouth), "acting": dict({"emotion": "neutral", "intensity": 1, "start": 0, "end": secs}, **(acting or {}))}}}
mid = lambda **k: list(A.frames(packet(**k)))[12].astype(int)
base = mid(); diff = lambda a, b: float(np.abs(a - b).mean())
check("the same shot is drawn the same every time", diff(base, mid()) == 0)
for what, options, fr in (("emotion", [e for e in F.EMOTIONS if e != "neutral"], "close"), ("gaze", [g for g in F.GAZES if g != "camera"], "close"), ("gesture", [g for g in F.GESTURES if g != "none"], "medium")):
    im = {o: mid(acting={what: o}, framing=fr) for o in options}; b0 = mid(framing=fr); near = {o: diff(im[o], b0) for o in options}
    pairs = [diff(im[a], im[b]) for i, a in enumerate(options) for b in options[i + 1:] if {a, b} != {"right", "partner"}]
    check(f"every {what} is visible and different from the others", min(near.values()) > .1 and min(pairs) > .1, (near, min(pairs)))
check("intensity shows", diff(base, mid(acting={"emotion": "angry", "intensity": .2})) < diff(base, mid(acting={"emotion": "angry", "intensity": 1})))
check("every emotion, gaze, gesture and mouth shape on the list can be drawn", set(F.EMOTIONS) == set(A.EMOTION) and set(F.GAZES) == set(A.GAZE) | {"partner"} and set(F.GESTURES) == set(A.GESTURE) and set(F.SHAPES) == set(A.MOUTH))
for fps in (8, 12, 24):
    cues, t = [], 0.0
    for k in range(8): cues += [{"start": t, "end": t + .15, "value": "D"}, {"start": t + .15, "end": t + .2, "value": "A"}]; t += .2 if fps > 8 else .3
    m, shut = A.mouth_track(cues, int(2.6 * fps), fps); hit = [any(shut[max(0, int((c["start"] - .5 / fps) * fps)):int((c["end"] + .5 / fps) * fps) + 1]) for c in cues if c["value"] == "A"]
    check(f"at {fps} frames a second no closed-lips sound is skipped", all(hit) and (m[shut, 0] == 0).all(), hit)

# --- through the whole pipeline, then read back from the film ---
def project(n, engine="character", secs=2.0, spec=None, segs=1):
    pr = P.create(tempfile.mkdtemp(dir=TMP) + "/p", "T", "micro_episode", 10, spec=dict({"width": 320, "height": 240, "fps": 24}, **(spec or {})), bible={"characters": {"A": {"name": "Ann"}, "B": {"name": "Ben"}}, "environments": {"e": {}}})
    sh = pr.segments[0]["shots"] = pr.segments[0]["shots"][:n]
    for x in sh: x.update(seconds=secs, scene_id="SC", characters=["A"], environment="e", speaking=[], framing="close", engine=engine)
    pr.data["target_seconds"] = n * secs; os.makedirs(pr.root + "/audio", exist_ok=True); pr.save(); return pr
class Refuse:
    name = "none"
    def generate(self, p, o): raise RuntimeError("wrong engine")
pr = project(2); sh = pr.segments[0]["shots"]
if lib:
    ph = say("Bob may map it.", "en-us", pr.root + "/audio/l.wav"); sh[0]["lines"] = [{"character": "A", "text": "Bob may map it.", "audio": "audio/l.wav"}]
sh[0]["acting"] = {"A": {"emotion": "happy", "gesture": "point", "gaze": "left"}}; pr.save()
PL.generate(pr, Refuse()); PL.render_all(pr); e = PL.export(pr); film = pr.abspath(e["export"])
check("animated shots go through the normal pipeline with their own engine", e["status"] == "PASS" and e["video_frames"] == 96, e["problems"])
if lib:
    raw = subprocess.run([media.FFMPEG, "-v", "error", "-i", film, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout; v = np.frombuffer(raw, np.uint8).reshape(-1, 240, 320, 3).astype(int)
    dark = ((np.abs(v - np.array([74, 22, 30])).sum(3) < 60) | (np.abs(v - np.array([248, 246, 240])).sum(3) < 40))[:, 125:185, 110:220].sum((1, 2))       # inside of the mouth: dark or teeth
    at = S.place(pr, sh[0])[0]["start"]; closed = [min(dark[max(0, int((at + a - .04) * 24)):int((at + b + .04) * 24) + 1]) for a, b, k in ph if k and k in "pbm" and b - a >= .02]
    check("in the finished film the lips are shut on every P, B and M and open in between", max(closed) < 12 and dark[:48].max() > 60, (closed, int(dark[:48].max())))
pk = continuity.packet(pr, pr.segments[0], sh[0]); check("engines that only read text get the acting in words", pk["acting_prompt"] == "Ann: happy, looking left, pointing", pk["acting_prompt"])
c0 = dict(pr.current_take(sh[1])["inputs"]); sh[1]["framing"] = "wide"; from creatorone_runtime import recovery as R
check("changing the framing marks only that shot as changed", [c["shot"] for c in R.changed_shots(pr)["changed"]] == [sh[1]["id"]], R.changed_shots(pr))
open(TMP + "/out.png", "wb").close(); pr.data["bible"]["environments"]["e"]["plate"] = TMP + "/out.png"
try: continuity.packet(pr, pr.segments[0], sh[0]); ok = False
except ValueError: ok = True
check("a background picture outside the project is refused", ok); pr.data["bible"]["environments"]["e"].pop("plate")

# --- joins that copy the picture ---
md5 = lambda f: [l.split(",")[-1].strip() for l in subprocess.run([media.FFMPEG, "-v", "error", "-i", f, "-map", "0:v", "-f", "framemd5", "-"], capture_output=True, text=True).stdout.splitlines() if l and l[0] != "#"]
r = PL.current_render(pr.segments[0]); takes = sum((md5(pr.abspath(pr.current_take(x)["path"])) for x in pr.segments[0]["shots"]), [])
check("matching shots are joined without touching a single pixel, right through to the film", r["picture_copied"] and md5(film) == takes, (r["picture_copied"], len(takes), len(md5(film))))
def pcm(f): return np.frombuffer(subprocess.run([media.FFMPEG, "-v", "error", "-i", f, "-map", "0:a", "-f", "f32le", "-ac", "1", "-ar", "48000", "-"], capture_output=True).stdout, np.float32)
pr = project(5, "standin", 1.0); [x.update(speaking=["A"]) for x in pr.segments[0]["shots"]]; PL.generate(pr, Refuse()); a = pcm(pr.abspath(PL.render_segment(pr, pr.segments[0])["path"])); many, PL.MANY = PL.MANY, 2; b = pcm(pr.abspath(PL.render_segment(pr, pr.segments[0])["path"])); PL.MANY = many
n = min(len(a), len(b)); like = float(np.corrcoef(a[:n], b[:n])[0, 1]); check("long segments, joined another way, sound the same", abs(len(a) - len(b)) <= 1024 and like > .998, (len(a), len(b), like))
heavy, PL.MAX_COPY_BPP = PL.MAX_COPY_BPP, 1e-6; r = PL.render_segment(pr, pr.segments[0], encode=False); r2 = PL._copyable([media.probe(pr.abspath(pr.current_take(x)["path"])) for x in pr.segments[0]["shots"]], [1.0] * 5, pr.spec); PL.MAX_COPY_BPP = heavy
check("shots too heavy to deliver are encoded instead", r2 is False)
# one shot from another encoder: that segment is encoded, and the film still has a single set-up a player can follow
pr = P.create(TMP + "/mix/p", "M", "micro_episode", 10, spec={"width": 160, "height": 90, "fps": 24}, bible={"characters": {"A": {"name": "A"}}}); seg = pr.segments[0]; sh = seg["shots"][:4]; seg["shots"] = sh[:2]; seg2 = json.loads(json.dumps(seg)); seg2.update(id="S02", index=1, shots=sh[2:]); pr.segments.append(seg2)
for x in sh: x.update(seconds=1.0, scene_id="SC", characters=["A"], engine="standin")
pr.data["target_seconds"] = 4.0; pr.save(); PL.generate(pr, Refuse()); t = pr.abspath(pr.current_take(seg2["shots"][0])["path"]); subprocess.run([media.FFMPEG, "-v", "error", "-y", "-i", t, "-c:v", "libx264", "-profile:v", "main", "-preset", "slow", "-c:a", "copy", t + ".mp4"], check=True); os.replace(t + ".mp4", t)
PL.render_all(pr); kinds = [PL.current_render(x)["picture_copied"] for x in pr.segments]; e = PL.export(pr); film = pr.abspath(e["export"])
check("mixed encoders: only the matching segment is copied, and the film still plays to the last frame", kinds == [True, False] and e["status"] == "PASS" and len(md5(film)) == 96 and len({media.probe(pr.abspath(PL.current_render(x)["path"]))["video"]["setup"] for x in pr.segments}) == 1, (kinds, e["problems"], len(md5(film))))
shutil.rmtree(TMP, ignore_errors=True)
print(f"\n{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
