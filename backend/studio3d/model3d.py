"""Draws somebody's own 3D model file with a moving camera: python model3d.py <file> <orbit|push_in|still> <frames> <out> <wide> <samples> [first:last] [fov]
(first:last draws only those frames of the same camera move, for render machines that share one film).
set_push, set_pan and set_drift film a set made from one picture (3D Generation's depth_world) from inside, starting where
the picture's camera stood (origin, looking along +y) with its field of view; the set shows the colours it was made from, unlit."""
import sys, os, math
if os.environ.get('BPY_DIR'): sys.path.insert(0, os.environ['BPY_DIR'])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from render3d import stage
src, move, n, out, wide, sp = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
first, last = (map(int, sys.argv[7].split(':')) if len(sys.argv) > 7 else (0, n - 1))
fov = float(sys.argv[8]) if len(sys.argv) > 8 else 50.0
SET = move.startswith('set_')
bpy.ops.wm.read_factory_settings(use_empty=True); co, L, g = stage(wide, sp)
import render_presets; render_presets.install()   # the job's render preset, if it chose one
# The stage lights are set for the tiger's dark fur; a painted model needs a plain view one stop down.
# Checked Dec 30 against the source picture, with glTF colours stored as linear light (as the format requires).
V = bpy.context.scene.view_settings; V.view_transform, V.look, V.exposure = 'Standard', 'None', -1.0
had = set(bpy.data.objects); k = os.path.splitext(src)[1].lower()
{'.glb': bpy.ops.import_scene.gltf, '.gltf': bpy.ops.import_scene.gltf, '.obj': bpy.ops.wm.obj_import, '.stl': bpy.ops.wm.stl_import, '.ply': bpy.ops.wm.ply_import}[k](filepath=src)
new = [o for o in bpy.data.objects if o not in had]; bpy.context.view_layer.update(); P = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
if not P: raise SystemExit('there is no surface in this file')
for o in new:   # a model painted per vertex (no texture) shows its own colours, not plain white
    me = o.data if o.type == 'MESH' else None
    if not me or not me.color_attributes: continue
    name = me.color_attributes[0].name
    if not me.materials:
        me.materials.append(bpy.data.materials.new('painted'))
    for M in me.materials:
        if M is None: continue
        M.use_nodes = True; b = next((x for x in M.node_tree.nodes if x.type == 'BSDF_PRINCIPLED'), None)
        if b is None or b.inputs['Base Color'].is_linked: continue
        q = M.node_tree.nodes.new('ShaderNodeAttribute'); q.attribute_name = name; M.node_tree.links.new(q.outputs['Color'], b.inputs['Base Color'])
if SET:
    # a set made from one picture: keep its own units and place, show its captured colours without new light
    g.hide_render = True; V.exposure = 0.0       # unlit captured colours: no exposure change
    Sc = bpy.context.scene; Sc.cycles.use_denoising = False; Sc.cycles.samples = 4; Sc.cycles.use_adaptive_sampling = False; Sc.cycles.max_bounces = 0   # unlit: no noise to clean, 4 rays a pixel only smooth the edges
    for l in L: l.hide_render = True
    for o in new:
        if o.type != 'MESH': continue
        for M in o.data.materials:
            if M is None: continue
            nt = M.node_tree; b = next((x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'), None); outn = next((x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL'), None)
            if b is None or outn is None or not b.inputs['Base Color'].is_linked: continue
            em = nt.nodes.new('ShaderNodeEmission'); nt.links.new(b.inputs['Base Color'].links[0].from_socket, em.inputs['Color']); nt.links.new(em.outputs['Emission'], outn.inputs['Surface'])
    zs = sorted(p.y for p in P); depth = max(zs[int(len(zs) * .5)], 1e-3)
    co.data.sensor_fit = 'HORIZONTAL'; co.data.sensor_width = 36; co.data.lens = 18 / math.tan(math.radians(fov) / 2)
    bpy.context.scene.render.use_motion_blur = False; bpy.context.scene.render.film_transparent = True   # what the picture never saw stays see-through
    for i in range(max(0, first), min(n - 1, last) + 1):
        t = i / max(n - 1, 1); yaw = 0.0; pos = Vector((0, 0, 0))
        if move == 'set_push': pos = Vector((0, .05 * depth * t, 0))          # one picture: small moves only, or the unseen sides show
        elif move == 'set_pan': yaw = math.radians(3) * math.sin(math.pi * (t - .5))
        elif move == 'set_drift': pos = Vector((.03 * depth * (t - .5), .02 * depth * t, 0))
        co.location = pos; co.rotation_euler = (math.pi / 2, 0, -yaw)          # Blender camera looks along -z; this turns it to +y
        bpy.context.scene.render.filepath = f'{out}/model_{i:04d}.png'; bpy.ops.render.render(write_still=True)
    raise SystemExit(0)
lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]; s = 1.2 / max((hi - lo).length, 1e-9) * 1.4; c = (lo + hi) / 2; root = bpy.data.objects.new('r', None); bpy.context.scene.collection.objects.link(root)
for o in new:
    if o.parent is None: o.parent = root
root.scale = (s, s, s); root.location = (-c.x * s + .5, -c.y * s, -lo.z * s); to = Vector((.5, 0, (hi.z - lo.z) * s / 2)); co.data.lens = 50; bpy.context.scene.render.use_motion_blur = False
for i in range(max(0, first), min(n - 1, last) + 1):
    t = i / max(n - 1, 1); a = -1.1 + (t * 2 * math.pi * min(1, n / 240) if move == 'orbit' else 0); r = 3.4 - (1.1 * t if move == 'push_in' else 0); co.location = to + Vector((math.cos(a) * r, math.sin(a) * r, .55)); co.rotation_euler = (to - co.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.render.filepath = f'{out}/model_{i:04d}.png'; bpy.ops.render.render(write_still=True)
