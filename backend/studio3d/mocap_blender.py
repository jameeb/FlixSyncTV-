"""Blender half of mocap.py. python3 mocap_blender.py job.json report.json
Retargets a BVH motion onto any humanoid skeleton, keeping the TARGET's proportions:
  each mapped bone is turned so it points the way the source bone points (direction retargeting, parent before child),
  the hips take the source's whole-body rotation, and the root path is scaled by the ratio of hip heights.
Then bakes an action, exports .glb (skin + animation), optionally renders a preview, and measures the result."""
import json, math, sys
import bpy
import numpy as np
from mathutils import Matrix, Vector, Quaternion

job = json.load(open(sys.argv[1])); rep = {}
# ---------- which source joint drives which target bone, and which joint it points at
CHAINS = [("Hips", None), ("Spine", ("LowerBack", "Spine")), ("Spine1", ("Spine", "Spine1")), ("Spine2", ("Spine1", "Neck")), ("Neck", ("Neck", "Head")), ("Head", ("Head", "@tail")),
          ("LeftShoulder", ("LeftShoulder", "LeftArm")), ("LeftArm", ("LeftArm", "LeftForeArm")), ("LeftForeArm", ("LeftForeArm", "LeftHand")), ("LeftHand", ("LeftHand", "@tail")),
          ("RightShoulder", ("RightShoulder", "RightArm")), ("RightArm", ("RightArm", "RightForeArm")), ("RightForeArm", ("RightForeArm", "RightHand")), ("RightHand", ("RightHand", "@tail")),
          ("LeftUpLeg", ("LeftUpLeg", "LeftLeg")), ("LeftLeg", ("LeftLeg", "LeftFoot")), ("LeftFoot", ("LeftFoot", "LeftToeBase")), ("LeftToeBase", ("LeftToeBase", "@tail")),
          ("RightUpLeg", ("RightUpLeg", "RightLeg")), ("RightLeg", ("RightLeg", "RightFoot")), ("RightFoot", ("RightFoot", "RightToeBase")), ("RightToeBase", ("RightToeBase", "@tail"))]
SYN = {"hips": ["hips", "pelvis", "root"], "spine": ["spine", "spine_01", "lowerback"], "spine1": ["spine1", "spine_02", "chest"], "spine2": ["spine2", "spine_03", "upperchest"],
       "neck": ["neck", "neck_01"], "head": ["head"]}


def find(arm, name):
    """Target bone for a canonical name: exact (with any 'prefix:'), then common synonyms, then side words (l/left, r/right)."""
    bn = {b.name.split(":")[-1].lower(): b.name for b in arm.data.bones}
    n = name.lower()
    if n in bn: return bn[n]
    for s in SYN.get(n, []):
        if s in bn: return bn[s]
    for side, alts in (("left", ["l_", "_l", ".l", "left_"]), ("right", ["r_", "_r", ".r", "right_"])):
        if n.startswith(side):
            core = n[len(side):]
            for k, v in bn.items():
                if core in k and any(a in k for a in alts): return v
    return None


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_anim.bvh(filepath=job["bvh"], global_scale=1.0, frame_start=1, use_fps_scale=False, rotate_mode="NATIVE", axis_forward="-Z", axis_up="Y")
src = bpy.context.selected_objects[0]; src.name = "SRC"; sfps = round(1 / float(job.get("bvh_frame_time", 1 / 120)))
bpy.ops.import_scene.gltf(filepath=job["character"])
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE" and o is not src); meshes = [o for o in bpy.data.objects if o.type == "MESH" and o.parent is arm or (o.type == "MESH" and any(m.type == "ARMATURE" for m in o.modifiers))]
for a in list(bpy.data.actions):
    if arm.animation_data and arm.animation_data.action == a: arm.animation_data.action = None
sc = bpy.context.scene
mapping = {}
for t, s in CHAINS:
    tb = find(arm, t)
    if tb: mapping[t] = (tb, s)
rep["mapped_bones"] = len(mapping); rep["missing"] = [t for t, _ in CHAINS if t not in mapping]
if "Hips" not in mapping: raise SystemExit("target has no hips bone")
# ---------- source joint positions per frame (world)
act = src.animation_data.action; f0, f1 = [int(x) for x in act.frame_range]
step = max(1, round(sfps / job.get("fps", 30))); a0 = f0 + int(job.get("start", 0) * sfps); a1 = min(f1, f0 + int(job.get("end", 1e9) * sfps)) if job.get("end") else f1
frames = list(range(max(a0, f0 + 1), a1 + 1, step))        # frame 1 of the CMU conversions is a T-pose
def joints(f):
    sc.frame_set(f); W = src.matrix_world; out = {}
    for pb in src.pose.bones: out[pb.name] = (W @ pb.head, W @ pb.tail, (W @ pb.matrix).to_quaternion())
    return out
sc.frame_set(0); src.data.pose_position = "REST"; bpy.context.view_layer.update(); R = joints(0); src.data.pose_position = "POSE"
src_hip_h = R["Hips"][0].z - min(R[k][0].z for k in ("LeftToeBase", "RightToeBase") if k in R)
arm_W = arm.matrix_world; rest_tar = {b.name: (arm_W @ b.head_local, arm_W @ b.tail_local) for b in arm.data.bones}
tar_hip_h = rest_tar[mapping["Hips"][0]][0].z - min(rest_tar[mapping[k][0]][0].z for k in ("LeftToeBase", "RightToeBase") if k in mapping)
ratio = tar_hip_h / src_hip_h; rep["scale_ratio"] = round(ratio, 4)
S = [joints(f) for f in frames]; start_xy = S[0]["Hips"][0].copy(); start_xy.z = 0
src_ground = min(J[k][0].z for J in S for k in ("LeftToeBase", "RightToeBase") if k in J)
tar_ground = min(rest_tar[mapping[k][0]][0].z for k in ("LeftToeBase", "RightToeBase") if k in mapping)
# ---------- pose the target frame by frame
sc.frame_start, sc.frame_end = 1, len(frames); sc.render.fps = int(job.get("fps", 30))
arm.animation_data_create(); act_t = bpy.data.actions.new("mocap"); arm.animation_data.action = act_t
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="POSE")
for pb in arm.pose.bones: pb.rotation_mode = "QUATERNION"
inv = arm_W.inverted(); hips = arm.pose.bones[mapping["Hips"][0]]; q_src_rest = R["Hips"][2]
order = [t for t, _ in CHAINS if t in mapping]
for i, J in enumerate(S):
    sc.frame_set(i + 1)
    for pb in arm.pose.bones: pb.rotation_quaternion = Quaternion(); pb.location = Vector()
    bpy.context.view_layer.update()
    dq = J["Hips"][2] @ q_src_rest.inverted()                                        # whole-body rotation, world
    hm = hips.matrix.copy(); rot = (inv.to_3x3() @ dq.to_matrix() @ arm_W.to_3x3()) @ hm.to_3x3()
    p = J["Hips"][0] - start_xy; p = Vector((p.x * ratio, p.y * ratio, (J["Hips"][0].z - src_ground) * ratio + tar_ground)) + Vector((rest_tar[hips.name][0].x, rest_tar[hips.name][0].y, 0))
    hips.matrix = Matrix.Translation(inv @ p) @ rot.to_quaternion().to_matrix().to_4x4(); bpy.context.view_layer.update()
    for t in order[1:]:
        tb, (a, b) = mapping[t]
        if a not in J or (b != "@tail" and b not in J): continue
        d_w = (J[a][1] if b == "@tail" else J[b][0]) - J[a][0]
        if d_w.length < 1e-6: continue
        pb = arm.pose.bones[tb]; m = pb.matrix.copy(); c = (m.to_3x3() @ Vector((0, 1, 0))).normalized(); d = (inv.to_3x3() @ d_w).normalized()
        q = c.rotation_difference(d); pb.matrix = Matrix.Translation(m.translation) @ (q @ m.to_quaternion()).to_matrix().to_4x4(); bpy.context.view_layer.update()
    for pb in arm.pose.bones:
        pb.keyframe_insert("rotation_quaternion", frame=i + 1)
        if pb == hips: pb.keyframe_insert("location", frame=i + 1)
bpy.ops.object.mode_set(mode="OBJECT")
# ---------- measurements
def tw(n): return arm_W @ arm.pose.bones[n].head
feet = [mapping[k][0] for k in ("LeftToeBase", "RightToeBase") if k in mapping]; slide = []; lens_ok = []; hips_path = []
low = min((tw(f).z for i in range(len(frames)) for f in feet if sc.frame_set(i + 1) is None), default=tar_ground)
rest_len = {b.name: b.length for b in arm.data.bones}; prev = None
for i in range(len(frames)):
    sc.frame_set(i + 1); bpy.context.view_layer.update()
    P = {f: tw(f) for f in feet}; hips_path.append(tuple(tw(hips.name)))
    lens_ok.append(max(abs((arm.pose.bones[n].tail - arm.pose.bones[n].head).length - rest_len[n]) / max(rest_len[n], 1e-6) for n in rest_len if rest_len[n] > 0.01))
    if prev:
        for f in feet:
            if P[f].z < low + 0.02 and prev[f].z < low + 0.02:                          # foot on the ground in both frames
                slide.append(math.hypot(P[f].x - prev[f].x, P[f].y - prev[f].y))
    prev = P
rep.update(frames=len(frames), fps=int(job.get("fps", 30)), seconds=round((len(frames) - 1) / job.get("fps", 30), 2),
           bone_length_change_max=round(float(max(lens_ok)), 6), planted_foot_slide_mm_per_frame=round(1000 * float(np.mean(slide)) if slide else 0.0, 2), planted_samples=len(slide),
           hips_travel_m=round(float(np.linalg.norm(np.array(hips_path[-1][:2]) - np.array(hips_path[0][:2]))), 3), has_nan=bool(np.isnan(np.array(hips_path)).any()))
# ---------- export, preview
bpy.data.objects.remove(src)
if job.get("glb"): bpy.ops.export_scene.gltf(filepath=job["glb"], export_format="GLB", export_animations=True, export_force_sampling=True); rep["glb"] = job["glb"]
if job.get("preview"):
    for o in meshes: o.hide_render = False
    lo = Vector(np.array(hips_path).min(0)); hi = Vector(np.array(hips_path).max(0)); c = (lo + hi) / 2; span = max((hi - lo).length, 1.0) + 2 * tar_hip_h
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); cam.data.lens = 35
    cam.data.lens = 28; dist = max(span * 0.62, tar_hip_h * 4.2)
    cam.location = c + Vector((dist * 0.55, -dist * 0.83, tar_hip_h * 1.2)); d = (c + Vector((0, 0, tar_hip_h * 0.9))) - cam.location
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); sc.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 3; sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(30)); sc.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(c.x, c.y, tar_ground - 0.045))
    w = bpy.data.worlds.new("w"); w.color = (.55, .6, .68); sc.world = w
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"; sc.display.shading.show_shadows = True
    sc.render.resolution_x, sc.render.resolution_y = job.get("size", [640, 360]); sc.render.image_settings.file_format = "PNG"; sc.render.filepath = job["preview"] + "/f_"
    bpy.ops.render.render(animation=True); rep["preview"] = job["preview"]
json.dump(rep, open(sys.argv[2], "w"), indent=1)
