"""3D Studio motion capture from video: one person, full body, fixed camera.

  observe(video, out_json)          MediaPipe Pose Landmarker (Apache-2.0, CPU) -> Bloodshot observation file
                                    (33 landmarks per picture: image x, y in pixels; hip-relative x, y, z in metres, Y up,
                                    +X the person's left, +Z the person's forward; visibility). A picture with no person is null.
  solve(obs_json, out_dir)          Bloodshot `performance mocap` (MIT): fits one body over the whole take ->
                                    capture.bvh, capture.glb, fit.json
  from_video(video, character, out) observe -> solve -> studio3d.mocap.retarget (proportions kept, foot lock)

POSE_MODEL: path of pose_landmarker_full.task (or heavy/lite)."""
import json
import os
import subprocess
import time

import cv2

from studio3d import bloodshot as B


def _model(model=None):
    m = model or os.environ.get("POSE_MODEL")
    if not m or not os.path.isfile(m):
        raise RuntimeError("set POSE_MODEL to a MediaPipe pose_landmarker .task file")
    return m


def observe(video, out_json, model=None, every=1, min_visible=0.5):
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import PoseLandmarker, PoseLandmarkerOptions, RunningMode
    cap = cv2.VideoCapture(video); fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    W, H = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    opt = PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=_model(model)), running_mode=RunningMode.VIDEO, num_poses=1,
                                min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
    frames, i, seen, t0 = [], 0, 0, time.time()
    with PoseLandmarker.create_from_options(opt) as lm:
        while True:
            ok, bgr = cap.read()
            if not ok: break
            if i % every:
                i += 1; continue
            r = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)), int(1000 * i / fps))
            if r.pose_landmarks and r.pose_world_landmarks:
                im, wo = r.pose_landmarks[0], r.pose_world_landmarks[0]
                # MediaPipe world: x image-right (the person's left when facing us), y down, z away from camera
                frames.append([[round(a.x * W, 3), round(a.y * H, 3), round(b.x, 5), round(-b.y, 5), round(-b.z, 5), round(float(min(a.visibility or 0, 1)), 3)]
                               for a, b in zip(im, wo)]); seen += 1
            else:
                frames.append(None)
            i += 1
    out = {"version": 1, "fps": int(round(fps / every)), "size": [W, H],
           "metadata": {"source": os.path.basename(video), "tracker": "mediapipe-pose-landmarker", "model": os.path.basename(_model(model)),
                        "frame": {"up": "Y", "left": "+X", "forward": "+Z", "units": "m"}, "mirrored": False,
                        "landmarks": "MediaPipe pose 33", "duration": round(len(frames) * every / fps, 3)},
           "frames": frames}                                        # no root_m: a fixed-camera movie
    json.dump(out, open(out_json, "w"))
    return {"pictures": len(frames), "found": seen, "found_share": round(seen / max(len(frames), 1), 3), "fps": out["fps"], "seconds": round(time.time() - t0, 1)}


def trim(obs_json, out_json=None):
    """Keep the longest stretch where the person is never lost for more than half a second (Bloodshot's own limit),
    cut to start and end on a found picture. Returns (start, stop) in pictures."""
    d = json.load(open(obs_json)); f = d["frames"]; lim = d["fps"] // 2 + 1; best = (0, 0); a = None; last = None
    for i, x in enumerate(f + [None] * (lim + 1)):
        if x is not None:
            if a is None or i - last > lim:
                a = i
            last = i
            if last + 1 - a > best[1] - best[0]: best = (a, last + 1)
    d["frames"] = f[best[0]:best[1]]; d["metadata"]["trim_pictures"] = list(best)
    json.dump(d, open(out_json or obs_json, "w")); return best


def solve(obs_json, out_dir, ground=False, steady=False, extra=()):
    """Defaults measured on a film of known motion: plain fit 109 mm joint error, --ground 117, --ground --steady 114."""
    a = ["performance", "mocap", obs_json, "-o", out_dir] + (["--ground"] if ground else []) + (["--steady"] if steady else []) + list(extra)
    o, s = B.run(*a)
    fit = {}
    p = os.path.join(out_dir, "fit.json")
    if os.path.isfile(p):
        fit = json.load(open(p))
    r = {"bvh": os.path.join(out_dir, "capture.bvh"), "glb": os.path.join(out_dir, "capture.glb"), "seconds": s, "fit": fit}
    if not os.path.isfile(r["bvh"]): raise RuntimeError("Bloodshot mocap wrote no capture.bvh: " + o[-800:])
    return r


def from_video(video, character, out_glb, work, model=None, **kw):
    os.makedirs(work, exist_ok=True); obs = os.path.join(work, "observations.json")
    seen = observe(video, obs, model=model); seen["kept_pictures"] = trim(obs)
    k = seen["kept_pictures"]
    if k[1] - k[0] < seen["fps"]: raise RuntimeError("the person was not visible for one whole second (found in %d of %d pictures)" % (seen["found"], seen["pictures"]))
    fit = solve(obs, os.path.join(work, "capture"))
    from studio3d.mocap import retarget
    r = retarget(fit["bvh"], character, out_glb, skeleton="bloodshot", **kw)
    r.update(observe=seen, solve_seconds=fit["seconds"]); return r
