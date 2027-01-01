"""Auto-Rigging Core. Run: python3 tests/test_autorig.py   (needs BPY_DIR; the UniRig part needs UNIRIG_DIR and TEST_RIG_MESH)"""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio3d import autorig
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
if not (os.environ.get("UNIRIG_DIR") or os.environ.get("SKINTOKENS_DIR")) or not os.environ.get("TEST_RIG_MESH"): print("(skipped: set SKINTOKENS_DIR or UNIRIG_DIR, UNIRIG_PYTHONPATH, BPY_DIR and TEST_RIG_MESH)"); sys.exit(0)
mesh = os.environ["TEST_RIG_MESH"]; before = subprocess.check_output(["sha256sum", mesh]).split()[0]
try: autorig.rig("/nonexistent.obj", "/dev/null/x.glb", tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))); check("a missing mesh is an error", False)
except Exception: check("a missing mesh is an error", True)
out = os.path.join(tempfile.mkdtemp(dir=os.environ.get("TMPDIR")), "rigged.glb")
r = autorig.rig(mesh, out); print("engine:", r["engine"])
if os.environ.get("SKINTOKENS_DIR"): check("SkinTokens is preferred when installed", r["engine"] == "skintokens")
check("rig passes its own checks and is exported", r["ok"] and os.path.isfile(out))
check("at least 10 bones", r["bones"] >= 10)
check("every joint lies on or inside the mesh (within 15% of its size)", r["joint_to_surface_max"] <= .15 * r["mesh_size"])
check("a test pose deforms the mesh", r["test_pose_moved_vertices"] > 0)
check("original mesh unchanged", subprocess.check_output(["sha256sum", mesh]).split()[0] == before)
print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
