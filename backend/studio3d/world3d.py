"""Draws a 3D world made from a picture (world.py): python world3d.py <world.npz> <look|drift|crane> <frames> <out> <wide> <samples> [first]
The camera starts exactly where the picture was taken. look = turn and zoom only (exact, no holes); drift = a slow sideways move that shows real depth;
crane = a slow rise and push. Frames are written with a clear background wherever the picture holds no surface, so empty places can be counted."""
import sys, os, math
if os.environ.get('BPY_DIR'): sys.path.insert(0, os.environ['BPY_DIR'])
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, numpy as np, tempfile
from mathutils import Matrix, Vector
import world as W


def scene(w, wide, samples, uvpass=False):
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; C = S.collection
    for name, V, F, pic in (('world', w['verts'], w['faces'], w['picture']), ('behind', w.get('back_verts'), w.get('back_faces'), w.get('back_picture'))):
        if V is None or not len(F): continue
        me = bpy.data.meshes.new(name); me.from_pydata(V.astype(float).tolist(), [], F.tolist()); uv = me.uv_layers.new(name='uv'); uv.data.foreach_set('uv', w['uv'][F.ravel()].astype(np.float32).ravel())
        C.objects.link(bpy.data.objects.new(name, me))
        f = tempfile.NamedTemporaryFile(suffix='.jpg', delete=False); f.write(pic); f.close(); img = bpy.data.images.load(f.name)
        M = bpy.data.materials.new(name); M.use_nodes = True; T = M.node_tree; T.nodes.clear(); out = T.nodes.new('ShaderNodeOutputMaterial'); em = T.nodes.new('ShaderNodeEmission')
        if uvpass:                                                                       # where on the picture each pixel looks (and which layer), so a living picture can be laid on afterwards
            tc = T.nodes.new('ShaderNodeTexCoord'); sp = T.nodes.new('ShaderNodeSeparateXYZ'); cb = T.nodes.new('ShaderNodeCombineXYZ'); T.links.new(tc.outputs['UV'], sp.inputs[0]); T.links.new(sp.outputs[0], cb.inputs[0]); T.links.new(sp.outputs[1], cb.inputs[1]); cb.inputs[2].default_value = .25 if name == 'world' else .75; T.links.new(cb.outputs[0], em.inputs[0])
        else:
            tx = T.nodes.new('ShaderNodeTexImage'); tx.image = img; tx.interpolation = 'Cubic'; T.links.new(tx.outputs[0], em.inputs[0])
        T.links.new(em.outputs[0], out.inputs[0]); me.materials.append(M)
    cd = bpy.data.cameras.new('c'); cam = bpy.data.objects.new('c', cd); C.objects.link(cam); S.camera = cam; cd.sensor_fit = 'HORIZONTAL'
    S.render.engine = 'CYCLES'; S.cycles.samples = samples; S.cycles.use_denoising = False; S.cycles.max_bounces = 0; S.render.film_transparent = True; S.render.resolution_x = wide; S.render.resolution_y = wide * 9 // 16
    S.view_settings.view_transform = 'Standard'; S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGBA'; S.render.fps = 24
    S.world = bpy.data.worlds.new('w'); S.render.use_persistent_data = True
    if uvpass: S.cycles.samples = 1; S.cycles.pixel_filter_type = 'BOX'; S.cycles.filter_width = .01; S.view_settings.view_transform = 'Raw'; S.render.image_settings.color_depth = '16'; S.cycles.use_adaptive_sampling = False
    return cam          # the set never moves, so it is prepared once, not every frame


if __name__ == '__main__':
    a = sys.argv[1:]; w = W.load(a[0]); move, n, out, wide, sp = a[1], int(a[2]), a[3], int(a[4]), int(a[5]); first = int(a[6]) if len(a) > 6 else 0; total = int(os.environ.get('STUDIO3D_TOTAL', n + first))
    uvp = os.environ.get('STUDIO3D_UVPASS') == '1'; cam = scene(w, wide * (2 if uvp else 1), sp, uvp); os.makedirs(out, exist_ok=True); hf = w['hfov']; asp = 16 / 9; pa = float(w['aspect'])
    for i in range(first, first + n):
        loc, R, zoom = W.path(w, move, i / max(total - 1, 1))
        hfov = 2 * math.atan(math.tan(hf / 2) / zoom * min(1, asp / pa))        # the 16:9 frame always fits inside the picture
        cam.data.angle = hfov; cam.matrix_world = Matrix.Translation(Vector(loc)) @ Matrix(R.tolist()).to_4x4()
        bpy.context.scene.render.filepath = f'{out}/world_{i:04d}.png'; bpy.ops.render.render(write_still=True)
