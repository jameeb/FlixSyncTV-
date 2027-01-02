"""Motion capture for CreatorOne 3D Studio: BVH motion onto any humanoid rig, keeping the character's own proportions.

  retarget(bvh, character, out_glb, fps=30, start=0, end=None, preview_dir=None)  -> report
     character: a rigged .glb (Mixamo-style names, or common synonyms: pelvis/spine_01/l_/_l ...). Draco-compressed .glb must
     be decompressed first (Blender's Python module here lacks the Draco library).
  The report is measured, not assumed: bones mapped / missing, scale ratio, worst bone-length change (proportions kept),
  planted-foot slide (mm per frame), hip travel, NaN check.
Motion data: the CMU Motion Capture Database BVH conversion (CMU and the converter place no restrictions on use).
Not supported yet: facial performance (the CreatorOne characters have no face bones or shape keys), finger motion
(CMU has almost none), foot locking (feet still slide a few mm per frame), non-humanoid bodies."""
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))


def bvh_info(path):
    fr = ft = None
    with open(path) as f:
        for line in f:
            if line.startswith("Frames:"): fr = int(line.split()[1])
            elif line.startswith("Frame Time:"): ft = float(line.split()[2]); break
    if not fr or not ft: raise ValueError("%s is not a BVH motion file" % path)
    return {"frames": fr, "frame_time": ft, "seconds": round(fr * ft, 2)}


def retarget(bvh, character, out_glb, fps=30, start=0, end=None, preview_dir=None, size=(640, 360), timeout=3600, foot_lock=True, skeleton=None):
    info = bvh_info(bvh); job = dict(bvh=bvh, bvh_frame_time=info["frame_time"], character=character, fps=fps, start=start, glb=out_glb, size=list(size), foot_lock=bool(foot_lock), skeleton=skeleton)
    if end: job["end"] = end
    if preview_dir: job["preview"] = preview_dir
    with tempfile.TemporaryDirectory(dir=os.environ.get("TMPDIR")) as d:
        a, b = os.path.join(d, "job.json"), os.path.join(d, "rep.json"); json.dump(job, open(a, "w"))
        env = dict(os.environ); env["PYTHONPATH"] = ":".join(p for p in (os.environ.get("BPY_DIR", ""), env.get("PYTHONPATH", "")) if p)
        p = subprocess.run([sys.executable, os.path.join(HERE, "mocap_blender.py"), a, b], env=env, capture_output=True, text=True, timeout=timeout)
        if not os.path.exists(b): raise RuntimeError("retarget failed: " + (p.stderr or p.stdout)[-1500:])
        r = json.load(open(b))
    r["source"] = dict(bvh=os.path.basename(bvh), **info); return r
