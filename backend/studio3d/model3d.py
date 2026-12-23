"""Draws somebody's own 3D model file with a moving camera: python model3d.py <file> <orbit|push_in|still> <frames> <out> <wide> <samples>"""
import sys, os, math
if os.environ.get('BPY_DIR'): sys.path.insert(0, os.environ['BPY_DIR'])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from render3d import stage
src, move, n, out, wide, sp = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
bpy.ops.wm.read_factory_settings(use_empty=True); co, L, g = stage(wide, sp); had = set(bpy.data.objects); k = os.path.splitext(src)[1].lower()
{'.glb': bpy.ops.import_scene.gltf, '.gltf': bpy.ops.import_scene.gltf, '.obj': bpy.ops.wm.obj_import, '.stl': bpy.ops.wm.stl_import, '.ply': bpy.ops.wm.ply_import}[k](filepath=src)
new = [o for o in bpy.data.objects if o not in had]; bpy.context.view_layer.update(); P = [o.matrix_world @ Vector(c) for o in new if o.type == 'MESH' for c in o.bound_box]
if not P: raise SystemExit('there is no surface in this file')
lo, hi = [Vector([f(p[i] for p in P) for i in range(3)]) for f in (min, max)]; s = 1.2 / max((hi - lo).length, 1e-9) * 1.4; c = (lo + hi) / 2; root = bpy.data.objects.new('r', None); bpy.context.scene.collection.objects.link(root)
for o in new:
    if o.parent is None: o.parent = root
root.scale = (s, s, s); root.location = (-c.x * s + .5, -c.y * s, -lo.z * s); to = Vector((.5, 0, (hi.z - lo.z) * s / 2)); co.data.lens = 50; bpy.context.scene.render.use_motion_blur = False
for i in range(n):
    t = i / max(n - 1, 1); a = -1.1 + (t * 2 * math.pi * min(1, n / 240) if move == 'orbit' else 0); r = 3.4 - (1.1 * t if move == 'push_in' else 0); co.location = to + Vector((math.cos(a) * r, math.sin(a) * r, .55)); co.rotation_euler = (to - co.location).to_track_quat('-Z', 'Y').to_euler(); bpy.context.scene.render.filepath = f'{out}/model_{i:04d}.png'; bpy.ops.render.render(write_still=True)
