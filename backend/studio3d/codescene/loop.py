"""Plan -> write the scene script -> check it -> draw a preview -> look at it -> fix -> draw the shot.

The loop is taken from Code2Video (showlab/Code2Video, MIT licence: plan, write code, render, have a critic look,
fix, render again), moved from 2D Manim to 3D Blender and from paid chat APIs to CreatorOne's own parts:
  * the code is written from the plan by writer.py (no outside service);
  * the looking is done by measuring: where each subject sits in the picture at every moment (from the
    scene itself), and how light, dark or empty the drawn preview frames are;
  * the fixing is done by rules that change only what was found wrong, and say what they changed.
A model of your own that writes plans (CodeBuilder, ADAM, VISTA) can take the fixing step instead: set
CREATORONE_SCENE_WRITER_CMD to a command that reads {"plan", "issues"} as JSON on stdin and prints a new plan.
Everything runs on the processor; set CYCLES_DEVICE / a GPU in Blender only if you have one."""
import copy
import glob
import json
import os
import shlex
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import writer  # noqa: E402


def _env():
    e = dict(os.environ); bp = os.environ.get("BPY_DIR")
    e["PYTHONPATH"] = os.pathsep.join(x for x in (bp, HERE, os.environ.get("PYTHONPATH")) if x)
    e.setdefault("TMPDIR", "/dev/shm" if os.path.isdir("/dev/shm") else "/tmp")
    return e


def run(script_path, out, frames="report", timeout=3600, extra_env=None):
    """draw (or only measure, frames='report') one scene script; returns its report. extra_env: e.g. a render preset"""
    os.makedirs(out, exist_ok=True)
    env = _env(); env.update(extra_env or {})
    p = subprocess.run([sys.executable, script_path, "--", out, json.dumps(frames)], env=env, capture_output=True, text=True, timeout=timeout)
    rp = os.path.join(out, "report.json")
    rep = json.load(open(rp)) if os.path.isfile(rp) else {"errors": []}
    if p.returncode:
        rep.setdefault("errors", []).append({"id": "script", "kind": "script", "error": (p.stderr or p.stdout)[-1500:]})
    return rep


def look(report, out=None, frames=()):
    """what is wrong with a scene: from its own measurements and, when frames were drawn, from the pictures"""
    issues = []
    for e in report.get("errors", []):
        issues.append({"what": "broken", "id": e["id"], "kind": e.get("kind"), "detail": e["error"].splitlines()[-1] if e["error"] else ""})
    ids = report.get("ids", {})
    for row in report.get("in_view", []):
        for name, v in row["subjects"].items():
            who = ids.get(name, name)
            if v["visible"] < .6: issues.append({"what": "out_of_frame", "id": who, "t": row["t"], "visible": v["visible"]})
            elif v.get("fills", 1) < .004: issues.append({"what": "too_small", "id": who, "t": row["t"], "fills": v["fills"]})
            elif v.get("fills", 0) > .95: issues.append({"what": "too_close", "id": who, "t": row["t"], "fills": v["fills"]})
    if out:
        import cv2
        for f in frames:
            im = cv2.imread(os.path.join(out, "%04d.png" % f))
            if im is None: issues.append({"what": "not_drawn", "frame": f}); continue
            g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32); m, s = float(g.mean()), float(g.std())
            if s < 3: issues.append({"what": "empty", "frame": f, "mean": round(m, 1)})
            elif m < 28: issues.append({"what": "too_dark", "frame": f, "mean": round(m, 1)})
            elif m > 220: issues.append({"what": "too_bright", "frame": f, "mean": round(m, 1)})
    # one issue of a kind per subject is enough to act on
    seen, out_ = set(), []
    for i in issues:
        k = (i["what"], i.get("id"))
        if k not in seen: seen.add(k); out_.append(i)
    return out_


def fix(plan, issues):
    """change only what was found wrong; returns (new plan, what was changed)"""
    cmd = os.environ.get("CREATORONE_SCENE_WRITER_CMD")
    if cmd:
        try:
            p = subprocess.run(shlex.split(cmd), input=json.dumps({"plan": plan, "issues": issues}), capture_output=True, text=True, timeout=600)
            new = json.loads(p.stdout)
            if isinstance(new, dict) and not writer.check(new): return new, ["the plan writer (%s) changed the plan" % cmd.split()[0]]
        except Exception as e:  # fall back to the rules
            pass
    P = copy.deepcopy(plan); done = []; cam = P["camera"]
    for i in issues:
        w = i["what"]
        if w == "broken":
            if i["id"] in ("script", "physics", "camera"):
                if i["id"] == "physics":
                    for t in P.get("things", []):
                        if t.get("kind") == "tower": t["floors"] = max(3, int(t.get("floors", 8)) // 2)
                    done.append("physics failed: towers made lower")
                continue
            before = len(P.get("things", [])); P["things"] = [t for t in P.get("things", []) if t.get("id") != i["id"]]
            if len(P["things"]) < before: done.append("left out %s (%s)" % (i["id"], i["detail"]))
        elif w == "out_of_frame":
            subj = [x for x in issues if x["what"] == "out_of_frame"]
            if cam.get("look") != i["id"] and len({x["id"] for x in subj}) == 1:
                cam["look"] = i["id"]; done.append("camera now follows %s" % i["id"])
            else:
                cam["lens"] = max(14.0, round(cam.get("lens", 35.0) * .78, 1)); cam.pop("lens_keys", None); done.append("wider lens (%smm) to keep %s in the picture" % (cam["lens"], i["id"]))
        elif w == "too_small":
            cam["lens"] = min(135.0, round(cam.get("lens", 35.0) * 1.3, 1)); done.append("longer lens (%smm): %s was too small" % (cam["lens"], i["id"]))
        elif w == "too_close":
            cam["lens"] = max(14.0, round(cam.get("lens", 35.0) * .8, 1)); done.append("wider lens (%smm): %s filled the picture" % (cam["lens"], i["id"]))
        elif w in ("too_dark", "empty"):
            P["exposure"] = round(P.get("exposure", 0.0) + 1.0, 2); done.append("one stop brighter")
        elif w == "too_bright":
            P["exposure"] = round(P.get("exposure", 0.0) - 1.0, 2); done.append("one stop darker")
    # several of the same change in one round: keep the list short
    return P, list(dict.fromkeys(done))


def _script(plan, d, name):
    s = writer.write(plan, HERE); p = os.path.join(d, name); open(p, "w").write(s); return p


def make(plan, out_dir, tries=3, preview=4, preview_scale=.25, preview_samples=4, final=True, say=print, script=None):
    """the whole loop for one shot. Returns {"video", "script", "rounds", "issues_left"}.
    script: a scene script written by a person (or a model) instead of a plan; it is checked and drawn the same way."""
    os.makedirs(out_dir, exist_ok=True); rounds = []; t0 = time.time()
    if script is None:
        plan = copy.deepcopy(plan); dropped = [t.get("id", t.get("kind")) for t in plan.get("things", []) if t.get("kind") not in writer.KINDS]
        plan["things"] = [t for t in plan.get("things", []) if t.get("kind") in writer.KINDS]; plan["lights"] = [l for l in plan.get("lights", [{"kind": "sun"}]) if l.get("kind") in writer.LIGHTS]
        if dropped: say("left out things of a kind 3D Studio does not know: " + ", ".join(map(str, dropped)))
        bad = writer.check(plan)
        geo = __import__("threejs").problems(plan)
        if geo: say("geometry to look at: " + "; ".join("%s %s" % (g["what"], g.get("id", "")) for g in geo))
        if bad: return {"video": None, "script": None, "rounds": [], "issues_left": [{"what": "plan", "detail": b} for b in bad], "seconds_taken": 0}
    for r in range(1, tries + 1):
        p = script if script is not None else _script(plan, out_dir, "scene_r%d.py" % r)
        rep = run(p, os.path.join(out_dir, "check_r%d" % r), "report"); issues = look(rep)
        if not issues and preview:
            P = copy.deepcopy(plan) if plan else None
            n = rep.get("frames", 1); fr = sorted({1 + int(round(k * (n - 1) / max(preview - 1, 1))) for k in range(preview)})
            pp = p
            if P is not None:
                P["width"] = int(P.get("width", 1280) * preview_scale) // 2 * 2; P["height"] = int(P.get("height", 720) * preview_scale) // 2 * 2; P["samples"] = preview_samples
                pp = _script(P, out_dir, "preview_r%d.py" % r)
            pv = os.path.join(out_dir, "preview_r%d" % r); rep2 = run(pp, pv, fr); issues = look(rep2, pv, fr)
        rounds.append({"round": r, "issues": issues})
        say("round %d: %s" % (r, "no problems found" if not issues else "; ".join("%s %s" % (i["what"], i.get("id", i.get("frame", ""))) for i in issues)))
        if not issues or script is not None: break
        plan, changed = fix(plan, issues); rounds[-1]["changed"] = changed
        say("  fixed: " + ("; ".join(changed) if changed else "nothing the rules can change"))
        if not changed: break
    left = rounds[-1]["issues"] if rounds else []
    res = {"video": None, "script": p, "plan": plan, "rounds": rounds, "issues_left": left}
    if final:
        fd = os.path.join(out_dir, "frames")
        pre = None
        if isinstance(plan.get("render"), dict):   # a render preset chosen for the film (studio3d/render_presets.py)
            sys.path.insert(0, os.path.dirname(HERE)); import render_presets; pre = render_presets.env_for(plan["render"])
        rep = run(p, fd, None, timeout=6 * 3600, extra_env=pre)
        files = sorted(glob.glob(os.path.join(fd, "[0-9][0-9][0-9][0-9].png")))
        if files:
            v = os.path.join(out_dir, "shot.mp4"); fps = rep.get("fps", 24)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", os.path.join(fd, "%04d.png"), "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", "-pix_fmt", "yuv420p", v], check=True)
            res["video"] = v; res["frames"] = len(files)
        res["final_errors"] = rep.get("errors", [])
    res["seconds_taken"] = round(time.time() - t0, 1)
    json.dump({k: v for k, v in res.items()}, open(os.path.join(out_dir, "result.json"), "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    import argparse
    a = argparse.ArgumentParser(description="draw a scene plan (JSON) or a scene script (.py)")
    a.add_argument("plan"); a.add_argument("out"); a.add_argument("--tries", type=int, default=3); a.add_argument("--no-final", action="store_true")
    x = a.parse_args()
    if x.plan.endswith(".py"): r = make(None, x.out, script=x.plan, final=not x.no_final)
    else: r = make(json.load(open(x.plan)), x.out, tries=x.tries, final=not x.no_final)
    print(json.dumps({k: r[k] for k in ("video", "script", "issues_left", "seconds_taken")}, indent=1, default=str))
