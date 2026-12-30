"""CreatorOne 3D Runtime: queue, worker processes, provenance, and measured adapter quality.

Fast tests build a synthetic scene with a known camera path in NumPy/OpenCV (no model, no
Blender) and check the camera tracker against it through the real runtime and worker process.
The two model adapters run only when their model folders are configured; otherwise they are
reported as skipped with the reason.

Run: python -m pytest -q tests/test_creatorone_3d.py
"""
import json
import math
import os
import sys
import tempfile
import time

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from creatorone_3d_generation.contracts import GenerationRequest  # noqa: E402
from creatorone_3d_generation.runtime import Runtime  # noqa: E402
from creatorone_3d_generation.runtime import geometry  # noqa: E402
from creatorone_3d_generation.runtime.adapters import local_adapters, scene_from_video as sv  # noqa: E402


# ------------------------------------------------------------------ a scene with known answers

def look_at(eye, target):
    """Blender-style camera_to_world (camera looks down -Z, +Y up), scene axes z up."""
    f = np.asarray(target, float) - eye; f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = r, u, -f, eye
    return M


def synthetic_walk(folder, n=36, w=640, h=360, fov=60.0, seed=3):
    """Coloured blobs on three walls and a floor, filmed by a camera walking past them."""
    import cv2
    rng = np.random.default_rng(seed)
    pts = []
    for _ in range(2600):
        k = rng.integers(0, 4)
        a, b = rng.uniform(-4, 4), rng.uniform(-1, 3)
        pts.append([(a, 5, b), (-4, a + 1, b), (4, a + 1, b), (a, rng.uniform(0, 5), -1)][k])
    P = np.array(pts); col = rng.integers(30, 255, (len(P), 3)); rad = rng.uniform(.035, .09, len(P))
    f = w / 2 / math.tan(math.radians(fov) / 2)
    truth = []
    for i in range(n):
        t = i / (n - 1)
        eye = np.array([-1.8 + 3.2 * t, -1.5 + .4 * math.sin(3 * t), .5 + .3 * t])
        M = look_at(eye, (.4 * math.sin(2 * t), 4.0, .6))
        Rc = M[:3, :3].T; tc = -Rc @ eye  # world -> camera (Blender axes)
        Xc = (Rc @ P.T).T + tc
        z = -Xc[:, 2]; vis = z > .2
        u = f * Xc[:, 0] / np.where(vis, z, 1) + w / 2; v = -f * Xc[:, 1] / np.where(vis, z, 1) + h / 2
        img = np.full((h, w, 3), 235, np.uint8)
        for k in np.argsort(-z):
            if vis[k] and -50 < u[k] < w + 50 and -50 < v[k] < h + 50:
                cv2.circle(img, (int(u[k] * 4), int(v[k] * 4)), max(1, int(f * rad[k] / z[k] * 4)), tuple(int(c) for c in col[k]), -1, cv2.LINE_AA, 2)
        p = os.path.join(folder, f"f{i:03d}.png"); cv2.imwrite(p, img)
        truth.append({"frame": i, "camera_to_world": M.tolist()})
    return sorted(os.path.join(folder, x) for x in os.listdir(folder) if x.endswith(".png")), {"focal_px": f, "poses": truth}


def path_errors(cam_path, truth):
    T = {p["frame"]: np.array(p["camera_to_world"]) for p in truth["poses"]}
    ks = [k for k in cam_path["keyframes"] if k["frame"] in T]
    E = np.array([k["camera_to_world"] for k in ks]); G = np.array([T[k["frame"]] for k in ks])
    src, dst = E[:, :3, 3], G[:, :3, 3]
    ms, md = src.mean(0), dst.mean(0); U, s, Vt = np.linalg.svd((dst - md).T @ (src - ms) / len(src))
    D = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))]); R = U @ D @ Vt; sc = (s * np.diag(D)).sum() / ((src - ms) ** 2).sum() * len(src)
    al = (sc * (R @ src.T)).T + (md - sc * R @ ms)
    path = np.linalg.norm(np.diff(dst, axis=0), axis=1).sum()
    ate = math.sqrt(((al - dst) ** 2).sum(1).mean()) / path
    rot = [math.degrees(math.acos(np.clip((np.trace((E[0, :3, :3].T @ E[i, :3, :3]).T @ (G[0, :3, :3].T @ G[i, :3, :3])) - 1) / 2, -1, 1))) for i in range(1, len(ks))]
    return {"keyframes": len(ks), "ate_share_of_path": ate, "rot_err_deg_max": max(rot)}


@pytest.fixture(scope="module")
def walk(tmp_path_factory):
    d = tmp_path_factory.mktemp("walk")
    return synthetic_walk(str(d))


# ------------------------------------------------------------------ contract

def test_contract_refuses_paths_and_unknown_tasks():
    with pytest.raises(ValueError):
        GenerationRequest(project_id="p", task="magic", reference_ids=["r"]).validate()
    with pytest.raises(ValueError):
        GenerationRequest(project_id="p", task="image_to_asset").validate()  # needs a reference
    with pytest.raises(ValueError):
        GenerationRequest(project_id="p", task="image_to_asset", reference_ids=["r"], options={"input_path": "/etc"}).validate()
    GenerationRequest(project_id="p", task="image_to_asset", reference_ids=["r"], options={"resolution": 192}).validate()


def test_catalog_never_calls_unconfigured_models_ready(monkeypatch):
    for k in ("CREATORONE_TRIPOSR_CODE", "CREATORONE_TRIPOSR_WEIGHTS", "CREATORONE_MOGE_SRC", "CREATORONE_MOGE_WEIGHTS"):
        monkeypatch.delenv(k, raising=False)
    rows = {a.id: a.describe() for a in local_adapters()}
    assert rows["object_from_picture"]["ready"] is False and rows["object_from_picture"]["missing"]
    assert rows["depth_world"]["ready"] is False
    assert rows["scene_from_video"]["ready"] is True  # own code, no model
    from creatorone_3d_generation.catalog import EXTERNAL, BUILT_OWN
    no_licence = [e for e in EXTERNAL if e.code_license.startswith("none") or "Noncommercial" in e.code_license or "NC" in e.code_license or "AGPL" in e.code_license]
    assert no_licence and all(e.decision == BUILT_OWN for e in no_licence)


# ------------------------------------------------------------------ geometry

def test_depth_to_mesh_keeps_objects_apart_from_walls():
    d = np.full((60, 80), 4.0, np.float32); d[20:40, 30:50] = 2.0  # a box in front of a wall
    m = geometry.depth_to_mesh(d, None, 60, 60, 40, 30, step=1, max_jump=.06)
    parts = m.split(only_watertight=False)
    assert len(parts) >= 2  # no triangles bridge the jump from 2 m to 4 m
    rep = geometry.validate_mesh(m)
    assert rep["usable"] and rep["degenerate_faces"] == 0


def test_points_to_mesh_closes_a_sphere():
    rng = np.random.default_rng(0); p = rng.normal(size=(6000, 3)); p /= np.linalg.norm(p, axis=1, keepdims=True)
    m, _ = geometry.clean_mesh(geometry.points_to_mesh(p, voxels=64), keep_largest=True)
    rep = geometry.validate_mesh(m)
    assert rep["watertight"] and rep["components"] == 1
    r = np.linalg.norm(m.vertices - m.vertices.mean(0), axis=1)
    assert abs(np.median(r) - 1.0) < .12



def test_glb_files_are_stored_y_up_and_other_files_keep_scene_axes(tmp_path):
    import trimesh
    tall = trimesh.creation.box(extents=(0.2, 0.4, 2.0))        # scene axes: 2 m tall along z
    geometry.export(tall, str(tmp_path / "t.glb")); geometry.export(tall, str(tmp_path / "t.ply"))
    glb = trimesh.load(str(tmp_path / "t.glb"), force="mesh"); ply = trimesh.load(str(tmp_path / "t.ply"))
    assert np.allclose(glb.extents, (0.2, 2.0, 0.4), atol=1e-6)   # glTF: up is y
    assert np.allclose(ply.extents, (0.2, 0.4, 2.0), atol=1e-6)
    assert np.allclose(tall.extents, (0.2, 0.4, 2.0))              # the caller's mesh is untouched


def test_glb_colours_are_linear_light_and_come_back_exactly(tmp_path):
    import trimesh
    ball = trimesh.creation.icosphere(subdivisions=3)
    ball.visual.vertex_colors = np.tile([200, 40, 40, 255], (len(ball.vertices), 1)).astype(np.uint8)
    geometry.export(ball, str(tmp_path / "b.glb"))
    back = trimesh.load(str(tmp_path / "b.glb"), force="mesh").visual.vertex_colors[:, :3].astype(float)
    assert np.allclose(back.mean(0), [145, 5, 5], atol=2)                      # stored as linear light (glTF COLOR_0)
    assert np.allclose(255 * geometry.linear_to_srgb(back / 255).mean(0), [200, 40, 40], atol=3)


def _blender_ok():
    import subprocess, sys
    env = dict(os.environ)
    return subprocess.run([sys.executable, "-c", "import os,sys; d=os.environ.get('BPY_DIR'); d and sys.path.insert(0,d); import bpy"],
                          capture_output=True, env=env).returncode == 0


@pytest.mark.skipif(not _blender_ok(), reason="needs Blender (bpy, or BPY_DIR)")
def test_textured_light_copy_keeps_colour_and_shape(tmp_path):
    import trimesh
    from creatorone_3d_generation.runtime import texture
    ball = trimesh.creation.icosphere(subdivisions=5)                           # 20,480 faces
    v = ball.vertices
    rgb = np.where(v[:, 2:3] > 0, [220, 40, 30], [30, 60, 210]).astype(np.uint8)  # red top, blue bottom
    ball.visual.vertex_colors = np.c_[rgb, np.full(len(v), 255)].astype(np.uint8)
    geometry.export(ball, str(tmp_path / "dense.glb"))
    r = texture.bake(str(tmp_path / "dense.glb"), str(tmp_path / "light.glb"), faces=3000, size=512)
    assert r["faces_after"] <= 3000 < r["faces_before"]
    assert r["colour_error_rgb"] < 8, r            # out of 255, over 20,000 surface points
    assert r["shape_error_pct"] < 1, r
    light = trimesh.load(str(tmp_path / "light.glb"), force="mesh"); light.merge_vertices(merge_tex=True, merge_norm=True)
    assert light.is_watertight


def test_bundle_adjustment_pulls_shaken_cameras_back():
    import cv2
    from creatorone_3d_generation.runtime import dense
    rng = np.random.default_rng(3)
    K = np.array([[500., 0, 320], [0, 500, 180], [0, 0, 1]])
    X = rng.uniform([-3, -2, 5], [3, 2, 9], (300, 3))
    Rt = [np.c_[cv2.Rodrigues(np.array([0, .03 * k, 0]))[0], [-0.4 * k, 0, 0]] for k in range(6)]
    obs = []
    for k, P in enumerate(Rt):
        q = (P[:, :3] @ X.T).T + P[:, 3]; uv = q[:, :2] / q[:, 2:] * 500 + [320, 180]
        obs += [(k, i, *uv[i]) for i in range(len(X))]
    bad = [Rt[0]] + [np.c_[cv2.Rodrigues(cv2.Rodrigues(P[:, :3])[0] + rng.normal(0, .01, (3, 1)))[0], P[:, 3] + rng.normal(0, .03, 3)] for P in Rt[1:]]
    Rt2, X2, rep = dense.bundle_adjust(K, bad, X + rng.normal(0, .05, X.shape), obs)
    assert rep["median_px_before"] > 2 and rep["median_px_after"] < 0.05, rep
    # a scene seen only through cameras has no scale of its own: compare camera centres after matching scale
    c2 = np.array([-P[:, :3].T @ P[:, 3] for P in Rt2]); c1 = np.array([-P[:, :3].T @ P[:, 3] for P in Rt])
    s_ = (c2 * c1).sum() / (c2 * c2).sum()
    assert np.abs(s_ * c2 - c1).max() < 0.01

# ------------------------------------------------------------------ the runtime, end to end

def test_runtime_runs_a_video_job_in_a_worker_process(walk, tmp_path):
    frames, truth = walk
    rt = Runtime(str(tmp_path / "rt"))
    h = rt.health()
    assert h["runtime"] == "creatorone-3d-runtime" and "scene_from_video" in h["providers"]
    job = rt.submit("alice", "video_to_scene", frames, options={}, project_id="p1")
    assert rt.view("bob", job["job_id"]) is None  # other people never see it
    done = rt.wait(job["job_id"], 600)
    assert done["status"] == "completed", done
    names = {a["name"] for a in done["artifacts"]}
    assert {"camera_path.json", "points.ply", "set_points.ply"} <= names
    meta = done["result"]["metadata"] if "result" in done else done.get("metadata", {})
    if meta.get("bundle_adjustment"):
        assert meta["bundle_adjustment"]["median_px_after"] < 1.0
    if meta.get("dense"):
        assert meta["dense"]["points"] > 0
    prov = done["metadata"]["provenance"]
    assert prov["adapter"] == "scene_from_video" and len(prov["inputs"]) == len(frames)
    cam = json.load(open(rt.artifact_path("alice", job["job_id"], "camera_path.json")))
    err = path_errors(cam, truth)
    print("synthetic walk:", err, "focal", cam["focal_px"], "true", truth["focal_px"])
    assert err["keyframes"] >= 4
    assert err["ate_share_of_path"] < 0.03        # within 3% of the distance walked
    assert err["rot_err_deg_max"] < 3.0
    assert abs(cam["focal_px"] / truth["focal_px"] - 1) < 0.2
    assert rt.artifact_path("bob", job["job_id"], "camera_path.json") is None


def test_cancel_and_restart_are_honest(walk, tmp_path):
    frames, _ = walk
    rt = Runtime(str(tmp_path / "rt2"), per_person=5)
    a = rt.submit("alice", "video_to_scene", frames)
    b = rt.submit("alice", "video_to_scene", frames)
    said = rt.cancel("alice", b["job_id"])["status"]
    assert said in ("cancelled", "running")
    rt.cancel("alice", a["job_id"])
    rt.wait(a["job_id"], 120); rt.wait(b["job_id"], 120)
    assert rt.view("alice", a["job_id"])["status"] in ("cancelled", "completed")
    # a queued job never runs once cancelled; a running one is stopped unless it finished first
    assert rt.view("alice", b["job_id"])["status"] in (("cancelled",) if said == "cancelled" else ("cancelled", "completed"))
    # a job left queued when the runtime stops is marked interrupted on restart, never re-run silently
    rec = rt._record(a["job_id"]); j = json.load(open(rec)); j["status"] = "running"; json.dump(j, open(rec, "w"))
    again = Runtime(str(tmp_path / "rt2"))
    assert again.view("alice", a["job_id"])["status"] == "interrupted"


def test_per_person_limit(walk, tmp_path):
    frames, _ = walk
    rt = Runtime(str(tmp_path / "rt3"), per_person=1)
    j = rt.submit("alice", "video_to_scene", frames)
    with pytest.raises(ValueError):
        rt.submit("alice", "video_to_scene", frames)
    rt.cancel("alice", j["job_id"]); rt.wait(j["job_id"], 120)


def test_unready_adapter_is_refused_with_the_reason(tmp_path, monkeypatch):
    monkeypatch.delenv("CREATORONE_TRIPOSR_WEIGHTS", raising=False)
    rt = Runtime(str(tmp_path / "rt4"))
    with pytest.raises(RuntimeError) as e:
        rt.submit("alice", "image_to_asset", [__file__])
    assert "CREATORONE_TRIPOSR" in str(e.value)


# ------------------------------------------------------------------ model adapters (need their files)

def _fixture_object(folder):
    """A plain object on white, drawn with OpenCV (no private pictures in tests)."""
    import cv2
    im = np.full((512, 512, 3), 255, np.uint8)
    cv2.ellipse(im, (256, 300), (150, 120), 0, 0, 360, (40, 110, 210), -1)
    cv2.circle(im, (256, 170), 80, (60, 140, 230), -1)
    p = os.path.join(folder, "object.png"); cv2.imwrite(p, im); return p


@pytest.mark.skipif(not (os.environ.get("CREATORONE_TRIPOSR_CODE") and os.environ.get("CREATORONE_TRIPOSR_WEIGHTS")),
                    reason="TripoSR folders not configured (CREATORONE_TRIPOSR_CODE / CREATORONE_TRIPOSR_WEIGHTS)")
def test_object_from_picture_makes_a_clean_mesh(tmp_path):
    rt = Runtime(str(tmp_path / "rt5"))
    j = rt.submit("alice", "image_to_asset", [_fixture_object(str(tmp_path))], options={"resolution": 128})
    done = rt.wait(j["job_id"], 1800)
    assert done["status"] == "completed", done
    mesh = done["metadata"]["mesh"]
    assert mesh["usable"] and mesh["components"] == 1 and mesh["has_colors"]
    assert mesh["front_silhouette_iou"] > 0.7


@pytest.mark.skipif(not (os.environ.get("CREATORONE_MOGE_SRC") and os.environ.get("CREATORONE_MOGE_WEIGHTS")),
                    reason="MoGe folders not configured (CREATORONE_MOGE_SRC / CREATORONE_MOGE_WEIGHTS)")
def test_depth_world_makes_a_set(walk, tmp_path):
    frames, _ = walk
    rt = Runtime(str(tmp_path / "rt6"))
    j = rt.submit("alice", "image_to_world", [frames[0]], options={"detail": 2, "max_side": 480})
    done = rt.wait(j["job_id"], 1800)
    assert done["status"] == "completed", done
    assert done["metadata"]["mesh"]["usable"] and {"world.glb", "camera.json"} <= {a["name"] for a in done["artifacts"]}
