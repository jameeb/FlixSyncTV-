"""VISTA's footage reading on real files. Runs what this machine has: the parts that need no model always, the CLIP parts when CLIP is on disk
(or VISTA_DOWNLOAD=1), and a film with people when VISTA_TEST_FILM points to one. A part that could not run says SKIP, never PASS.
Run: python tests/test_vista_footage.py"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import cv2, numpy as np
from vista.understanding.configuration.config import Config
from vista.understanding.decoding.decode import iter_frames
from vista.understanding.embeddings import models
from vista.understanding.segmentation.segments import exact_cuts
res = []; skipped = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" — {d}"), flush=True)
def skip(n, why): skipped.append(n); print("[SKIP] %s — %s" % (n, why))
T = tempfile.mkdtemp(); ff = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)
# frame n is n*2 bright: which moment does a sampled frame really show?
W, H, N = 64, 36, 96; raw = np.repeat(np.arange(N, dtype=np.uint8) * 2 + 30, W * H * 3).tobytes()
subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "64x36", "-r", "24", "-i", "-", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p", T + "/ramp.mp4"], input=raw, check=True)
off = [abs((f.mean() - 30) / 2 / 24 - t) for t, f in iter_frames(T + "/ramp.mp4", 2, 0)]; check("a frame stamped t shows the film at t", max(off) < .06, off)
# two rooms with the same colours in different places: a colour histogram cannot see this cut
r = np.random.default_rng(0); a = cv2.resize(r.integers(60, 200, (9, 16, 3), np.uint8), (320, 180), interpolation=cv2.INTER_CUBIC); b = np.ascontiguousarray(a[::-1, ::-1])
def film(path, parts, fps=24):
    p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-r", str(fps), "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE); k = 0
    for im, n in parts:
        for i in range(n): p.stdin.write(np.roll(im, k // 3, 1).tobytes()); k += 1
    p.stdin.close(); p.wait()
film(T + "/cuts.mp4", [(a, 50), (b, 70), (a, 60)]); c = exact_cuts(T + "/cuts.mp4"); check("cuts between rooms with the same colours are found to the frame", len(c) == 2 and abs(c[0] - 50 / 24) < .05 and abs(c[1] - 120 / 24) < .05, c)
film(T + "/pan.mp4", [(a, 120)]); check("a moving camera is not called a cut", exact_cuts(T + "/pan.mp4") == [], exact_cuts(T + "/pan.mp4"))
cfg = Config.for_mode("fast", data_dir=T + "/m", llm_backend="none", allow_download=os.environ.get("VISTA_DOWNLOAD") == "1"); print("parts:", models.status(cfg))
if not models.on_disk("clip", cfg): skip("reading a film", "CLIP is not on this machine")
else:
    from vista.understanding.pipeline import build_memory
    m = build_memory(T + "/cuts.mp4", cfg); s = m.stages(); m2 = build_memory(T + "/cuts.mp4", cfg); check("a film is read into memory once; asking again redoes nothing", s["temporal"]["shots"] == 3 and m2.stages()["temporal"] == s["temporal"], s)
    F = os.environ.get("VISTA_TEST_FILM")
    if not F: skip("people through cuts", "set VISTA_TEST_FILM to a film of A, B, A, C, B with VISTA_TEST_CUTS")
    else:
        cuts = [float(x) for x in os.environ["VISTA_TEST_CUTS"].split(",")]; m = build_memory(F, cfg); st = m.stages(); check("every cut in the real film", st["temporal"]["shots"] == len(cuts) + 1, st["temporal"])
        with m.conn() as q: tr = q.execute("SELECT b.object_id, b.track_id, MIN(b.t), MAX(b.t), COUNT(*) FROM Boxes b GROUP BY b.track_id").fetchall()
        shot = lambda t: sum(t >= c - .005 for c in cuts); check("nobody is followed through a cut", all(shot(x[2]) == shot(x[3]) for x in tr), tr)
        big = {i: {x[0] for x in tr if shot(x[2]) == i and x[4] >= 5} for i in range(len(cuts) + 1)}; check("the man who comes back is recognised (first and third shot, second and fifth)", big[0] & big[2] and big[1] & big[4], big)
        check("different men are never joined", not (big[0] & big[1]) and not (big[2] & big[4]), big)
print(f"\n{sum(res)}/{len(res)} passed, {len(skipped)} skipped"); sys.exit(0 if all(res) else 1)
