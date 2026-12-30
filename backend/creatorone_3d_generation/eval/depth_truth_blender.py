"""python depth_truth_blender.py <fixtures folder>: true depth of the room's first frame by ray casting.

Test scenes with known answers, drawn by Blender: an object on white (for picture->object),
and a textured room seen by a moving camera (for video->camera path and picture->depth)."""
import sys, os, json, math
if os.environ.get('BPY_DIR'): sys.path.insert(0, os.environ['BPY_DIR'])
import bpy, numpy as np
from mathutils import Vector
out = sys.argv[1]; os.makedirs(out, exist_ok=True)

def cam(loc, look, lens=35):
    c = bpy.data.objects.get('cam') or bpy.data.objects.new('cam', bpy.data.cameras.new('cam'))
    if c.name not in bpy.context.scene.collection.objects: bpy.context.scene.collection.objects.link(c)
    c.location = loc; c.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler(); c.data.lens = lens; c.data.sensor_width = 36
    bpy.context.scene.camera = c; return c

def setup(w, h, samples=8):
    S = bpy.context.scene; S.render.engine = 'CYCLES'; S.cycles.samples = samples; S.cycles.device = 'CPU'; S.render.resolution_x, S.render.resolution_y = w, h; S.view_settings.view_transform = 'Standard'
    S.render.image_settings.file_format = 'PNG'; return S

# 2) a textured room and a moving camera with known poses (and exact depth for frame 0)
bpy.ops.wm.read_factory_settings(use_empty=True); S = setup(640, 360, 6)
img = bpy.data.images.new('tex', 1024, 1024); rng = np.random.default_rng(7)
px = np.ones((1024, 1024, 4), np.float32)
for _ in range(900):
    x, y, r = rng.integers(0, 1024, 2).tolist() + [int(rng.integers(6, 40))]; c = rng.random(3)
    px[max(0, y - r):y + r, max(0, x - r):x + r, :3] = c
img.pixels = px.ravel(); 
def tex_mat():
    mt = bpy.data.materials.new('t'); mt.use_nodes = True; nt = mt.node_tree; ti = nt.nodes.new('ShaderNodeTexImage'); ti.image = img; ti.interpolation = 'Closest'
    nt.links.new(ti.outputs[0], nt.nodes['Principled BSDF'].inputs['Base Color']); return mt
tm = tex_mat()
for loc, size in (((0, 0, -1), (6, 6, .1)), ((0, 3, 1), (6, .1, 4)), ((-3, 0, 1), (.1, 6, 4)), ((3, 0, 1), (.1, 6, 4)), ((0.8, 0.6, -.4), (.8, .8, 1.2)), ((-1, 1.2, -.2), (.6, .6, 1.6)), ((1.6, 1.8, .3), (.5, .5, 2.6))):
    bpy.ops.mesh.primitive_cube_add(location=loc); o = bpy.context.object; o.scale = (size[0] / 2, size[1] / 2, size[2] / 2)
    bpy.ops.object.transform_apply(scale=True); bpy.ops.object.editmode_toggle(); bpy.ops.uv.cube_project(cube_size=1.0); bpy.ops.object.editmode_toggle(); o.data.materials.append(tm)
w = bpy.data.worlds.new('w'); S.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[1].default_value = 1.5
L = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); L.data.energy = 2.5; L.rotation_euler = (.6, .3, .4); S.collection.objects.link(L)

import json
T = json.load(open(out + '/room_truth.json')); M = np.array(T['poses'][0]['cam_to_world']); W, H, f = 160, 90, T['focal_px'] * 160 / 640
dg = bpy.context.evaluated_depsgraph_get(); D = np.zeros((H, W), np.float32)
o = Vector(M[:3, 3]); R = M[:3, :3]
for v in range(H):
    for u in range(W):
        d_cam = Vector(((u + .5 - W / 2) / f, -(v + .5 - H / 2) / f, -1.0)); d = Vector(R @ np.array(d_cam)); 
        hit, loc, *_ = bpy.context.scene.ray_cast(dg, o, d.normalized())
        if hit: D[v, u] = (loc - o).length * (1 / d.length) * 1.0  # distance along the ray -> depth along the axis
np.save(out + '/room0_depth_truth.npy', D); print('depth truth', D[D > 0].min(), D.max())
