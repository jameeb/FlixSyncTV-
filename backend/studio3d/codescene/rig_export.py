"""A CreatorOne rig (body, skeleton, moves) as one standard .glb: mesh with its bone weights, the skeleton as a
glTF skin, and each move as a named animation. Any tool that reads glTF (Blender, Three.js, game engines, 3D Studio's
model() block, OmniRender's model_shot) then has the same creature with the same moves.

The step follows AssetFurnace (Bingeljell/image-to-3dlab, Apache-2.0): every creature ends as a rigged, animated glb
that the rest of the pipeline shares. Its auto-rigging models need a GPU and are not used; CreatorOne's rigs carry
their own skeleton and weights. No AssetFurnace code is copied.

Runs with Blender as a Python module (BPY_DIR):
  python rig_export.py <rig dir> <out.glb> [--moves sip,stroll] [--faces 60000] [--seconds 4]
The rig folder is like studio3d/drake: rig.py (V, W, J, names, par, end, skin, fF, C) and shots.py (SH, body)."""
import argparse
import os
import sys

import numpy as np

a = argparse.ArgumentParser(); a.add_argument("rig"); a.add_argument("out"); a.add_argument("--moves", default="")
a.add_argument("--faces", type=int, default=60000); a.add_argument("--seconds", type=float, default=0); a.add_argument("--fps", type=int, default=24)
x = a.parse_args()
here = os.getcwd(); os.chdir(x.rig); sys.path.insert(0, x.rig)
import rig, shots  # noqa: E402
os.chdir(here)
import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; S.render.fps = x.fps
V = np.asarray(rig.V, np.float32); F = np.asarray(rig.fF, np.int32); C = np.asarray(rig.C, np.float32); W = np.asarray(rig.W, np.float32)
names = list(rig.names)
# the body
me = bpy.data.meshes.new("body"); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel())
me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32))
me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
lin = np.where(C <= .04045, C / 12.92, ((C + .055) / 1.055) ** 2.4)
ca = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT"); ca.data.foreach_set("color", np.c_[lin, np.ones(len(V))].astype(np.float32).ravel())
M = bpy.data.materials.new("skin"); M.use_nodes = True; T = M.node_tree; b = T.nodes["Principled BSDF"]; q = T.nodes.new("ShaderNodeVertexColor"); q.layer_name = "Col"
T.links.new(q.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .45; me.materials.append(M)
body = bpy.data.objects.new("body", me); S.collection.objects.link(body)
# bone weights: each point keeps its four strongest bones (glTF carries four)
top = np.argsort(-W, 1)[:, :4]; tw = np.take_along_axis(W, top, 1); tw = tw * (tw > .01); tw /= np.maximum(tw.sum(1, keepdims=True), 1e-9)
groups = [body.vertex_groups.new(name=n) for n in names]
for k, n in enumerate(names):
    for col in range(top.shape[1]):
        sel = np.where((top[:, col] == k) & (tw[:, col] > 0))[0]
        for w_ in np.unique(np.round(tw[sel, col], 2)):                        # one call per weight value: fast for big bodies
            ids = sel[np.round(tw[sel, col], 2) == w_]
            if len(ids): groups[k].add(ids.tolist(), float(w_), "REPLACE")
# the skeleton
arm = bpy.data.armatures.new("skeleton"); ao = bpy.data.objects.new("skeleton", arm); S.collection.objects.link(ao)
bpy.context.view_layer.objects.active = ao; bpy.ops.object.mode_set(mode="EDIT")
J = {n: np.asarray(rig.J[n], float) for n in rig.J}
for n in names:
    e = arm.edit_bones.new(n); e.head = J[n]; t = J[rig.end[n]]
    e.tail = t if np.linalg.norm(t - J[n]) > 1e-4 else J[n] + np.array([0, 0, .02]); e.use_deform = True
for n in names:
    if rig.par[n] is not None: arm.edit_bones[n].parent = arm.edit_bones[rig.par[n]]
bpy.ops.object.mode_set(mode="OBJECT")
body.parent = ao; mod = body.modifiers.new("skeleton", "ARMATURE"); mod.object = ao
if x.faces and len(F) > x.faces:                                               # lighter body; weights follow the points
    d = body.modifiers.new("lighter", "DECIMATE"); d.ratio = x.faces / len(F)
    bpy.context.view_layer.objects.active = body; bpy.ops.object.modifier_move_to_index(modifier="lighter", index=0); bpy.ops.object.modifier_apply(modifier="lighter")
# the moves: each frame, bone b's world change is v -> R (v - J_b) + t, exactly the rig's own skinning
moves = [m for m in (x.moves.split(",") if x.moves else []) if m]
for m in moves:
    if m not in shots.SH: raise SystemExit("the rig has no move %s (it has %s)" % (m, ", ".join(sorted(shots.SH))))
ao.animation_data_create(); rest = {n: ao.data.bones[n].matrix_local.copy() for n in names}
order = []; seen = set()
while len(order) < len(names):
    for n in names:
        if n not in seen and (rig.par[n] is None or rig.par[n] in seen): order.append(n); seen.add(n)
for m in moves:
    act = bpy.data.actions.new(m); ao.animation_data.action = act
    nf = int(round(x.seconds * x.fps)) if x.seconds else int(shots.SH[m][0])
    for f in range(nf):
        X = shots.body(m, f * 24 / x.fps)
        for n in order:
            R, t = X[n]; R = np.asarray(R, float); t = np.asarray(t, float)
            G = np.eye(4); G[:3, :3] = R; G[:3, 3] = t - R @ J[n]
            pb = ao.pose.bones[n]; pb.matrix = Matrix(G.tolist()) @ rest[n]; bpy.context.view_layer.update()
            pb.keyframe_insert("location", frame=f + 1); pb.keyframe_insert("rotation_quaternion", frame=f + 1); pb.keyframe_insert("scale", frame=f + 1)
    tr = ao.animation_data.nla_tracks.new(); tr.name = m; tr.strips.new(m, 1, act); ao.animation_data.action = None
bpy.ops.object.select_all(action="SELECT")
bpy.ops.export_scene.gltf(filepath=x.out, export_format="GLB", use_selection=True, export_skins=True, export_animations=bool(moves),
                          export_animation_mode="NLA_TRACKS" if moves else "ACTIONS", export_vertex_color="ACTIVE")
print("EXPORTED", x.out, os.path.getsize(x.out), "faces", len(body.data.polygons), "moves", moves)
