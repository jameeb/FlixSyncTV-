"""Compare two animations of the same character (.glb): per-joint position error, root-relative, after the best single
rotation about the vertical axis and a time shift (a video capture has no world heading or clock of its own).
argv: truth.glb test.glb out.json [max_shift]"""
import json, math, sys
import bpy, numpy as np
a, b, out = sys.argv[-4:-1] if len(sys.argv) > 4 and sys.argv[-1].isdigit() else sys.argv[-3:]
max_shift = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 30
JOINTS = ["Hips", "Spine2", "Head", "LeftArm", "LeftForeArm", "LeftHand", "RightArm", "RightForeArm", "RightHand", "LeftUpLeg", "LeftLeg", "LeftFoot", "RightUpLeg", "RightLeg", "RightFoot"]


def track(path):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=path)
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); sc = bpy.context.scene
    acts = [x for x in bpy.data.actions if any(fc.data_path.startswith("pose.bones") for fc in getattr(x, "fcurves", []))] or list(bpy.data.actions)
    act = next((x for x in acts if x.name == "mocap"), acts[0])
    ad = arm.animation_data or arm.animation_data_create()
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    ad.action = act
    f0, f1 = [int(round(x)) for x in act.frame_range]
    names = {}
    for j in JOINTS:
        m = [b.name for b in arm.pose.bones if b.name.split(":")[-1].lower().endswith(j.lower())]
        if m: names[j] = min(m, key=len)
    P = []
    for f in range(f0, f1 + 1):
        sc.frame_set(f); bpy.context.view_layer.update(); W = arm.matrix_world
        P.append([list(W @ arm.pose.bones[names[j]].head) for j in JOINTS if j in names])
    return np.array(P), [j for j in JOINTS if j in names]


import os
A, ja = track(a); B, jb = track(b)
if os.environ.get("SWAP_SIDES"): jb = [j.replace("Left", "@").replace("Right", "Left").replace("@", "Right") for j in jb]
common = [j for j in ja if j in jb]
if os.environ.get("DUMP"): np.savez(os.environ["DUMP"], A=A, B=B, ja=np.array(ja), jb=np.array(jb))
A = A[:, [ja.index(j) for j in common]]; B = B[:, [jb.index(j) for j in common]]
A = A - A[:, :1]; B = B - B[:, :1]                                     # root-relative
best = None
for s in range(-max_shift, max_shift + 1):                              # time shift of B against A
    a0, b0 = max(0, s), max(0, -s); n = min(len(A) - a0, len(B) - b0)
    if n < 30: continue
    X, Y = A[a0:a0 + n].reshape(-1, 3), B[b0:b0 + n].reshape(-1, 3)
    H = (Y[:, [0, 1]].T @ X[:, [0, 1]]); U, _, Vt = np.linalg.svd(H); R = (U @ Vt).T     # best turn about Z (Blender up)
    if np.linalg.det(R) < 0: U[:, -1] *= -1; R = (U @ Vt).T
    Y2 = Y.copy(); Y2[:, [0, 1]] = Y[:, [0, 1]] @ R.T
    e = np.linalg.norm(Y2 - X, axis=1).reshape(n, -1)
    if best is None or e.mean() < best[0]: best = (e.mean(), s, n, e, math.degrees(math.atan2(R[1, 0], R[0, 0])))
m, s, n, e, yaw = best
a0, b0 = max(0, s), max(0, -s); pa = []
for X, Y in zip(A[a0:a0 + n], B[b0:b0 + n]):                          # per picture: best rotation, scale, offset (PA-MPJPE)
    Xc, Yc = X - X.mean(0), Y - Y.mean(0); U, S_, Vt = np.linalg.svd(Yc.T @ Xc); R = U @ Vt
    if np.linalg.det(R) < 0: U[:, -1] *= -1; S_[-1] *= -1; R = U @ Vt
    k = S_.sum() / (Yc ** 2).sum(); pa.append(np.linalg.norm(k * Yc @ R - Xc, axis=1).mean())
height = float(np.ptp(A[..., 2]))
json.dump(dict(joints=common, frames_compared=n, shift_frames=s, yaw_deg=round(yaw, 1), mpjpe_mm=round(1000 * m, 1), pa_mpjpe_mm=round(1000 * float(np.mean(pa)), 1),
               per_joint_mm={j: round(1000 * float(e[:, i].mean()), 1) for i, j in enumerate(common)}, p90_mm=round(1000 * float(np.percentile(e, 90)), 1),
               body_height_m=round(height, 3)), open(out, "w"), indent=1)
