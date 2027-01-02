"""3D Studio motion capture. Run: python3 tests/test_mocap.py   (needs BPY_DIR, TEST_BVH, TEST_CHARACTERS=glb[:glb...])"""
import os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio3d import mocap
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
try: mocap.bvh_info("/etc/hostname"); check("a non-BVH file is refused", False)
except ValueError: check("a non-BVH file is refused", True)
bvh, chars = os.environ.get("TEST_BVH"), [c for c in os.environ.get("TEST_CHARACTERS", "").split(":") if c]
if not (bvh and chars and os.environ.get("BPY_DIR")): print("(retarget checks skipped: set BPY_DIR, TEST_BVH, TEST_CHARACTERS)"); sys.exit(0 if all(res) else 1)
d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); rs = []
for c in chars:
    r = mocap.retarget(bvh, c, os.path.join(d, os.path.basename(c)), fps=30); rs.append(r); n = os.path.basename(c)[:16]
    check("%s: all 22 body bones mapped" % n, r["mapped_bones"] == 22 and not r["missing"])
    check("%s: proportions kept (bone length change < 0.1%%)" % n, r["bone_length_change_max"] < 1e-3)
    check("%s: no NaN, animated .glb written" % n, not r["has_nan"] and os.path.getsize(os.path.join(d, os.path.basename(c))) > 100000)
    check("%s: foot lock engaged (%d frames)" % (n, r.get("foot_lock_frames", 0)), r.get("foot_lock_frames", 0) > 0)
    check("%s: planted feet slide under 4 mm per frame with foot lock (got %.2f)" % (n, r["planted_foot_slide_mm_per_frame"]), r["planted_foot_slide_mm_per_frame"] < 4)
if len(rs) > 1:
    hs = sorted(rs, key=lambda r: r["scale_ratio"]); check("smaller characters travel less (path scaled to body size)", hs[0]["hips_travel_m"] < hs[-1]["hips_travel_m"])
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
