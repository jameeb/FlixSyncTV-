"""Motion capture from video, checked against known motion: a Builder character is filmed doing a real CMU capture
(fixed camera), the film goes through MediaPipe pose -> Bloodshot's body fit -> our retarget, and the result is compared
joint by joint with the motion that made the film.
Needs BPY_DIR, BLOODSHOT_BIN, POSE_MODEL, TEST_VIDEO (the film), TEST_TRUTH (the .glb that made it), TEST_CHARACTER.
Run: python3 tests/test_video_mocap.py"""
import json, os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
res = []
def check(n, ok, d=""): res.append(bool(ok)); print(("[PASS] " if ok else "[FAIL] ") + n + ("" if ok else f" — {str(d)[:300]}"), flush=True)
need = ("BPY_DIR", "BLOODSHOT_BIN", "POSE_MODEL", "TEST_VIDEO", "TEST_TRUTH", "TEST_CHARACTER")
if not all(os.environ.get(k) for k in need): print("[SKIP] set " + ", ".join(need)); sys.exit(0)
from studio3d import video_mocap as V
from vista.agent import Vista
with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
    v = Vista(os.path.join(d, "v")); out = os.path.join(d, "rec.glb")
    r = v.perform_from_video(os.environ["TEST_VIDEO"], os.environ["TEST_CHARACTER"], out, os.path.join(d, "work"))
    o = r["observe"]
    check("the person is found in most pictures (%.0f%%)" % (100 * o["found_share"]), o["found_share"] > 0.8)
    check("the kept stretch has no gap over half a second (%d..%d)" % tuple(o["kept_pictures"]), o["kept_pictures"][1] - o["kept_pictures"][0] > 5 * o["fps"])
    check("all 22 body bones mapped from Bloodshot's skeleton", r["mapped_bones"] == 22 and not r["missing"], r.get("missing"))
    check("proportions kept, no NaN", r["bone_length_change_max"] < 1e-3 and not r["has_nan"])
    check("foot lock found contacts (%d)" % r.get("foot_contacts", 0), r.get("foot_contacts", 0) > 0)
    cmp = os.path.join(d, "cmp.json")
    subprocess.run([sys.executable, os.path.join(os.path.dirname(V.__file__), "mocap_compare_blender.py"), os.environ["TEST_TRUTH"], out, cmp, "40"],
                   env=dict(os.environ, PYTHONPATH=os.environ["BPY_DIR"]), capture_output=True, timeout=1800)
    c = json.load(open(cmp)); print("  ", json.dumps({k: c[k] for k in ("mpjpe_mm", "pa_mpjpe_mm", "p90_mm", "shift_frames", "yaw_deg", "frames_compared")}))
    check("recovered clock matches the film (shift %d pictures = the trimmed start %d)" % (c["shift_frames"], o["kept_pictures"][0]), abs(c["shift_frames"] - o["kept_pictures"][0]) <= 2)
    check("joint error against the true motion under 120 mm (root-relative %.0f mm, per-picture aligned %.0f mm)" % (c["mpjpe_mm"], c["pa_mpjpe_mm"]), c["mpjpe_mm"] < 120)
    check("VISTA remembers the capture", any(e["kind"] == "video_mocap" for e in v.memory.events()))
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
