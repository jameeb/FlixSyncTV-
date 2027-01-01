"""3D Builder stage (studio3d/builder3d.py). Run: python3 tests/test_builder3d.py
Needs topview-3d-cli installed (TOPVIEW3D_CLI may name the command); skipped otherwise."""
import json, os, shlex, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from studio3d import builder3d as B
res = []
def check(n, ok): res.append(bool(ok)); print("[%s] %s" % ("PASS" if ok else "FAIL", n))
try: subprocess.run(shlex.split(os.environ.get("TOPVIEW3D_CLI", "topview-3d-cli")) + ["--version"], capture_output=True, check=True)
except Exception: print("(skipped: topview-3d-cli not installed)"); sys.exit(0)
d = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
scene = {"characters": [{"id": "a", "asset": "Female", "pose": "a3d_pose_stand-arms-down", "position": {"x": -.8, "y": 0, "z": 0}, "rotation": {"y": 90}},
                        {"id": "b", "asset": "Man", "position": {"x": .8, "y": 0, "z": 0}, "rotation": {"y": -90}}],
         "cameras": [{"id": "cam", "position": {"x": 0, "y": 1.6, "z": 6}, "target": {"x": 0, "y": 1.2, "z": 0}, "move": [[0, {"position": {"x": 0, "y": 1.6, "z": 6}}], [48, {"position": {"x": 0, "y": 1.5, "z": 3}}]]}]}
try: B.build(d, {"characters": [{"id": "x", "asset": "Dragon"}]}); check("unknown character is refused", False)
except B.BuilderError as e: check("unknown character is refused", "no built-in character" in str(e))
B.build(d, scene); check("scene built and valid", True)
c = B.check(d, frames=(0, 48), camera="cam"); check("both people are in frame at start and end", c["ok"] and all(n["inFrustum"] for f in c["frames"] for n in f["nodes"] if n["nodeId"] in ("a", "b")))
g = B.guide(d, "cam", 2, 8, os.path.join(d, "g.mp4"), width=320, height=180); check("guide video is exactly the scene's length", g["frames"] == 17 and g["seconds"] == 2)
import cv2; cap = cv2.VideoCapture(g["video"]); ok, f0 = cap.read(); cap.set(1, 16); ok2, f1 = cap.read()
check("the camera really moves (first and last frames differ)", ok and ok2 and abs(f0.astype(int) - f1.astype(int)).mean() > 3)
shutil.rmtree(d, ignore_errors=True); print("\n%d/%d passed" % (sum(res), len(res))); sys.exit(0 if all(res) else 1)
