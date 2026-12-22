"""Exports: CreatorOne camera path JSON, Three.js AnimationClip (3D Studio / Previz Recorder), Blender camera
script, camera conditioning for the video model, EDL for Cinema Studios."""
from __future__ import annotations

import json
import math
from typing import Dict, List

import numpy as np

from . import lens as L
from .moves import CameraPath


def _vfov(p: CameraPath) -> np.ndarray:
    s = L.SENSORS[p.sensor]
    return np.degrees(2 * np.arctan(s.height_mm / (2 * p.focal_mm)))


def path_to_json(p: CameraPath, shot_id: str = "") -> Dict:
    """creatorone.camera_path/1: one record per frame. Y-up, metres; quaternion x,y,z,w (camera looks down -Z)."""
    q = p.quaternions()
    s = L.SENSORS[p.sensor]
    return {
        "schema": "creatorone.camera_path/1", "shot_id": shot_id, "fps": p.fps, "frames": p.n,
        "sensor": {"name": s.name, "width_mm": s.width_mm, "height_mm": s.height_mm},
        "physical": bool(p.physical), "moves": p.moves, "events": p.events, "cuts_inside": p.cuts_inside,
        "position": p.pos.round(5).tolist(), "quaternion": q.round(6).tolist(),
        "target": p.target.round(5).tolist(), "focal_mm": p.focal_mm.round(4).tolist(),
        "vfov_deg": _vfov(p).round(5).tolist(), "roll_deg": p.roll_deg.round(4).tolist(),
    }


def threejs_clip(p: CameraPath, name: str = "camera") -> Dict:
    """THREE.AnimationClip JSON for a PerspectiveCamera. Load with THREE.AnimationClip.parse(json) and an
    AnimationMixer on the camera; call camera.updateProjectionMatrix() each frame so the fov track applies."""
    t = (np.arange(p.n) / p.fps).round(6).tolist()
    q = p.quaternions()
    return {"name": name, "duration": p.n / p.fps, "uuid": name, "blendMode": 2500,
            "tracks": [
                {"name": ".position", "type": "vector", "times": t, "values": p.pos.reshape(-1).round(5).tolist()},
                {"name": ".quaternion", "type": "quaternion", "times": t, "values": q.reshape(-1).round(6).tolist()},
                {"name": ".fov", "type": "number", "times": t, "values": _vfov(p).round(5).tolist()},
            ]}


def blender_camera_path(p: CameraPath) -> Dict:
    """Dict for FlixSyncTV blender_service (camera_path field). Blender is Z-up: (x, y, z)_threejs -> (x, -z, y)."""
    pos = np.stack([p.pos[:, 0], -p.pos[:, 2], p.pos[:, 1]], -1)
    tgt = np.stack([p.target[:, 0], -p.target[:, 2], p.target[:, 1]], -1)
    s = L.SENSORS[p.sensor]
    return {"fps": p.fps, "frames": p.n, "sensor_width_mm": s.width_mm, "sensor_fit": "HORIZONTAL",
            "keyframes": [{"frame": i + 1, "location": pos[i].round(4).tolist(), "look_at": tgt[i].round(4).tolist(),
                           "lens_mm": round(float(p.focal_mm[i]), 3), "roll_deg": round(float(p.roll_deg[i]), 3)}
                          for i in range(p.n)]}


def blender_script(p: CameraPath, name: str = "CreatorOneCam") -> str:
    """Python for Blender (bpy) that builds the camera and keys every frame. UNVERIFIED: not run in Blender here."""
    data = blender_camera_path(p)
    return f'''import bpy, mathutils, json
D = json.loads({json.dumps(json.dumps(data))})
cam_data = bpy.data.cameras.new("{name}")
cam_data.sensor_width = D["sensor_width_mm"]; cam_data.sensor_fit = D["sensor_fit"]
cam = bpy.data.objects.new("{name}", cam_data); bpy.context.scene.collection.objects.link(cam)
scn = bpy.context.scene; scn.render.fps = int(round(D["fps"])); scn.frame_start = 1; scn.frame_end = D["frames"]
for k in D["keyframes"]:
    loc = mathutils.Vector(k["location"]); tgt = mathutils.Vector(k["look_at"])
    q = (tgt - loc).to_track_quat("-Z", "Y")
    q = q @ mathutils.Quaternion((0, 0, 1), __import__("math").radians(k["roll_deg"]))
    cam.location = loc; cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = q; cam_data.lens = k["lens_mm"]
    cam.keyframe_insert("location", frame=k["frame"]); cam.keyframe_insert("rotation_quaternion", frame=k["frame"])
    cam_data.keyframe_insert("lens", frame=k["frame"])
'''


def conditioning(p: CameraPath, width: int = 256, height: int = 144) -> Dict:
    """Per-frame camera conditioning in the form camera-controlled video models use (CameraCtrl / MotionCtrl style):
    world->camera extrinsics relative to frame 0 and pinhole intrinsics in pixels. Does not touch the production model."""
    W = p.world_to_camera()
    rel = np.einsum("nij,jk->nik", W, np.linalg.inv(W[0]))
    s = L.SENSORS[p.sensor]
    fx = p.focal_mm / s.width_mm * width
    fy = p.focal_mm / s.height_mm * height
    return {"schema": "creatorone.camera_conditioning/1", "fps": p.fps, "width": width, "height": height,
            "convention": "OpenGL camera (x right, y up, looks -Z); extrinsics are world->camera relative to frame 0",
            "extrinsics_rel": rel.round(6).tolist(),
            "intrinsics": [[float(a), float(b), width / 2, height / 2] for a, b in zip(fx, fy)]}


def _tc(frames: int, fps: int) -> str:
    h, rem = divmod(frames, fps * 3600)
    m, rem = divmod(rem, fps * 60)
    s, f = divmod(rem, fps)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def edl(shots: List[Dict], clip_names: List[str], title: str = "CreatorOne", fps: int = 24) -> str:
    """CMX3600 EDL (cuts only) of the planned shots, one source clip per shot. For Cinema Studios (OpenShot) import."""
    lines = [f"TITLE: {title}", "FCM: NON-DROP FRAME", ""]
    rec = 0
    for i, (s, clip) in enumerate(zip(shots, clip_names), 1):
        n = int(s["frames"])
        lines.append(f"{i:03d}  AX       V     C        {_tc(0, fps)} {_tc(n, fps)} {_tc(rec, fps)} {_tc(rec + n, fps)}")
        lines.append(f"* FROM CLIP NAME: {clip}")
        lines.append(f"* SOURCE FILE: {clip}")
        lines.append(f"* COMMENT: shot {s['shot_id']} | {s['beat_kind']} | {s['move']['name']} | lens {s['lens']['focal_mm']:g}mm")
        lines.append("")
        rec += n
    return "\n".join(lines)
