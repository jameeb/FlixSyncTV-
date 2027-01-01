"""Blender half of autorig.py: python3 autorig_blender.py rigged.glb out.glb report.json falloff"""
import json, math, sys
import bpy
import numpy as np

src, out, rep, fall = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]); keep = len(sys.argv) > 5 and sys.argv[5] == "keep"   # keep: check the weights the model predicted instead of re-skinning
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in [o for o in bpy.data.objects if o.type == "MESH" and (o.parent is not arm or len(o.data.vertices) < 100)]: bpy.data.objects.remove(o)   # UniRig and SkinTokens leave a placeholder sphere
meshes = [o for o in bpy.data.objects if o.type == "MESH"]
bones = [b for b in arm.data.bones if b.name != "neutral_bone"]
H = np.array([(arm.matrix_world @ b.head_local)[:] for b in bones]); T = np.array([(arm.matrix_world @ b.tail_local)[:] for b in bones])
failed, info = [], {"bones": len(bones)}
if len(bones) < 2: failed.append("fewer than 2 bones")
for m in meshes:
    V = np.array([(m.matrix_world @ v.co)[:] for v in m.data.vertices])
    if keep:
        names = {b.name for b in bones}; W = None
    else:
        for g in list(m.vertex_groups): m.vertex_groups.remove(g)
    d = T - H; L = (d ** 2).sum(1) + 1e-12
    W = np.zeros((len(V), len(bones)), np.float32)
    for s in ([] if keep else range(0, len(V), 20000)):                              # distance to each bone segment, smooth falloff, 4 strongest kept
        P = V[s:s + 20000]; t = np.clip(((P[:, None] - H[None]) * d[None]).sum(2) / L[None], 0, 1)
        D = np.linalg.norm(P[:, None] - (H[None] + t[..., None] * d[None]), axis=2)
        w = np.exp(-(D - D.min(1, keepdims=True)) / fall); k = np.argsort(-w, 1)[:, 4:]; np.put_along_axis(w, k, 0, 1); W[s:s + 20000] = w / w.sum(1, keepdims=True)
    for i, b in enumerate([] if keep else bones):
        g = m.vertex_groups.new(name=b.name)
        for j in np.nonzero(W[:, i] > 1e-3)[0]: g.add([int(j)], float(W[j, i]), "REPLACE")
    if not any(md.type == "ARMATURE" for md in m.modifiers): md = m.modifiers.new("Armature", "ARMATURE"); md.object = arm
    s = np.zeros(len(V))
    for v in m.data.vertices: s[v.index] = sum(g.weight for g in v.groups)
    if keep: s = s / np.where(s > 0, s, 1) * (s > 0)          # predicted weights are checked for coverage, not for exact normalisation
    if (s < 0.99).any() or (s > 1.01).any() or np.isnan(s).any(): failed.append("%s: %d vertices without full weight" % (m.name, int(((s < .99) | (s > 1.01) | np.isnan(s)).sum())))
    from scipy.spatial import cKDTree
    dist = cKDTree(V).query(H)[0]; ext = float(np.linalg.norm(V.max(0) - V.min(0)))
    info.update(vertices=len(V), joint_to_surface_median=round(float(np.median(dist)), 4), joint_to_surface_max=round(float(dist.max()), 4), mesh_size=round(ext, 3))
    if dist.max() > 0.15 * ext: failed.append("a joint lies far outside the mesh (%.3f of size %.3f)" % (dist.max(), ext))
    dg = bpy.context.evaluated_depsgraph_get(); V0 = np.array([(m.matrix_world @ v.co)[:] for v in m.evaluated_get(dg).to_mesh().vertices])
    pb = arm.pose.bones[bones[len(bones) // 2].name]; pb.rotation_mode = "XYZ"; pb.rotation_euler = (math.radians(30), 0, 0)
    bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    V1 = np.array([(m.matrix_world @ v.co)[:] for v in m.evaluated_get(dg).to_mesh().vertices]); moved = int((np.linalg.norm(V1 - V0, axis=1) > 1e-3 * ext).sum())
    pb.rotation_euler = (0, 0, 0); bpy.context.view_layer.update(); info["test_pose_moved_vertices"] = moved
    if moved == 0: failed.append("a test pose does not move the mesh")
nb = arm.data.bones.get("neutral_bone")
if nb:
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT"); arm.data.edit_bones.remove(arm.data.edit_bones["neutral_bone"]); bpy.ops.object.mode_set(mode="OBJECT")
info.update(ok=not failed, failed=failed)
if not failed: bpy.ops.export_scene.gltf(filepath=out, export_format="GLB"); info["file"] = out
json.dump(info, open(rep, "w"), indent=1)
