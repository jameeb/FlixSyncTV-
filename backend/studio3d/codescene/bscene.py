"""Runs inside Blender. The building blocks a scene script calls, one line per thing in the scene.
A scene script is plain Python: `from bscene import *`, then calls like ground(...), model(...), camera(...), render(...).
Everything is CPU only (Cycles on the processor). Axes: x right, y forward, z up, metres, seconds.

Each call is checked on its own: if one thing fails, the error names it (by its id) and the rest of the
scene still builds, so the fixing step knows exactly what to change. See loop.py."""
import json
import math
import os
import random
import sys
import traceback

import bpy
from mathutils import Vector

S = None
FPS = 24
REPORT = {"errors": [], "subjects": [], "made": []}
_ids = {}


def _frame(t): return 1 + int(round(t * FPS))


def _step(fn):
    """every building block: on error, record which element failed and carry on"""
    def run(*a, id=None, **k):
        name = id or "%s_%d" % (fn.__name__, len(REPORT["made"]) + len(REPORT["errors"]))
        try:
            o = fn(*a, **k)
            if o is not None:
                _ids[name] = o
                if getattr(o, "name", None) in REPORT["subjects"]: REPORT.setdefault("ids", {})[o.name] = name
            REPORT["made"].append(name)
            return o
        except Exception as e:
            REPORT["errors"].append({"id": name, "kind": fn.__name__, "error": "%s: %s" % (type(e).__name__, e), "trace": traceback.format_exc(limit=3)})
            return None
    run.__name__ = fn.__name__; run.__doc__ = fn.__doc__
    return run


def _mat(name, colour, rough=0.6, emit=0.0, metal=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]
    c = tuple(x / 255 if max(colour) > 1 else x for x in colour[:3]) + (1,)
    b.inputs["Base Color"].default_value = c; b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = c; b.inputs["Emission Strength"].default_value = emit
    return m


def _keys(o, path, what="location"):
    """path: [[t, x, y, z], ...] -> keyframes, smooth in and out"""
    for p in path:
        setattr(o, what, Vector(p[1:4])); o.keyframe_insert(what, frame=_frame(p[0]))


def scene(seconds=4.0, fps=24, width=1280, height=720, samples=16, exposure=0.0, seed=0):
    """start an empty scene"""
    global S, FPS
    bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; FPS = int(fps); random.seed(seed)
    S.render.fps = FPS; S.frame_start = 1; S.frame_end = max(1, int(round(seconds * FPS))); S.render.resolution_x = width; S.render.resolution_y = height
    S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = samples; S.cycles.use_adaptive_sampling = True; S.cycles.adaptive_threshold = .05
    S.cycles.use_denoising = samples >= 8; S.cycles.max_bounces = 3; S.cycles.volume_bounces = 0; S.cycles.volume_step_rate = 4.0
    S.view_settings.view_transform = "AgX"; S.view_settings.exposure = exposure
    S.render.image_settings.file_format = "PNG"; S.world = bpy.data.worlds.new("w"); S.world.use_nodes = True
    S.rigidbody_world is None and bpy.ops.rigidbody.world_add()
    S.rigidbody_world.point_cache.frame_end = S.frame_end
    return S


@_step
def sky(colour=(150, 170, 190), strength=1.0, fog=0.0):
    """the sky's colour and light; fog (0..1) fills the air with haze (slower to draw: keep it low)"""
    T = S.world.node_tree; bg = T.nodes["Background"]; c = [x / 255 for x in colour]
    bg.inputs[0].default_value = (*c, 1); bg.inputs[1].default_value = strength
    if fog:
        v = T.nodes.new("ShaderNodeVolumePrincipled"); v.inputs["Density"].default_value = .004 * fog; v.inputs["Color"].default_value = (*c, 1)
        T.links.new(v.outputs[0], T.nodes["World Output"].inputs["Volume"])


@_step
def ground(colour=(70, 74, 62), size=200, rough=0.9):
    """a flat ground at z=0"""
    bpy.ops.mesh.primitive_plane_add(size=size); g = bpy.context.object; g.name = "ground"; g.data.materials.append(_mat("ground", colour, rough))
    bpy.ops.rigidbody.object_add(); g.rigid_body.type = "PASSIVE"; g.rigid_body.friction = .8
    return g


@_step
def sun(angle=(50, 0, 30), strength=3.0, colour=(255, 244, 228), softness=2.0, keys=None):
    """a sun; angle = (elevation from overhead, -, heading) in degrees; keys = [[t, strength], ...] animates it"""
    L = bpy.data.lights.new("sun", "SUN"); L.energy = strength; L.angle = math.radians(softness); L.color = [x / 255 for x in colour]
    o = bpy.data.objects.new("sun", L); S.collection.objects.link(o); o.rotation_euler = [math.radians(a) for a in angle]
    for t, e in (keys or []): L.energy = e; L.keyframe_insert("energy", frame=_frame(t))
    return o


@_step
def lamp(at, strength=500.0, colour=(255, 180, 110), size=0.5, keys=None, flicker=0.0):
    """a point of light (fire glow, street light); flicker 0..1 makes it waver"""
    L = bpy.data.lights.new("lamp", "POINT"); L.energy = strength; L.shadow_soft_size = size; L.color = [x / 255 for x in colour]
    o = bpy.data.objects.new("lamp", L); S.collection.objects.link(o); o.location = at
    for t, e in (keys or []): L.energy = e; L.keyframe_insert("energy", frame=_frame(t))
    if flicker:
        for f in range(S.frame_start, S.frame_end + 1, 2):
            L.energy = strength * (1 - flicker * random.random()); L.keyframe_insert("energy", frame=f)
    return o


@_step
def model(file, at=(0, 0, 0), height=None, turn=0.0, path=None, face_path=True, play=True, colour=None, subject=True):
    """somebody's own 3D model (.glb/.gltf/.obj/.fbx/.ply/.stl); height in metres scales it; path = [[t, x, y, z], ...] moves it;
    a model with its own animation (a rig with a walk) plays it"""
    had = set(bpy.data.objects); k = os.path.splitext(file)[1].lower()
    imp = {".glb": bpy.ops.import_scene.gltf, ".gltf": bpy.ops.import_scene.gltf, ".obj": bpy.ops.wm.obj_import, ".fbx": bpy.ops.import_scene.fbx, ".ply": bpy.ops.wm.ply_import, ".stl": bpy.ops.wm.stl_import}[k]
    imp(filepath=file); new = [o for o in bpy.data.objects if o not in had]
    if not new: raise ValueError("there is nothing in " + os.path.basename(file))
    root = bpy.data.objects.new("model_root", None); S.collection.objects.link(root)
    for o in new:
        if o.parent is None: o.parent = root
    bpy.context.view_layer.update(); P = [o.matrix_world @ Vector(c) for o in new if o.type == "MESH" for c in o.bound_box]
    if P and height:
        h = max(p.z for p in P) - min(p.z for p in P); s = height / max(h, 1e-6); root.scale = (s, s, s)
    if P:
        z0 = min(p.z for p in P) * root.scale.z; root.location = Vector(at) - Vector((0, 0, z0))
    root.rotation_euler.z = math.radians(turn)
    if colour:
        m = _mat("model", colour, .5)
        for o in new:
            if o.type == "MESH": o.data.materials.clear(); o.data.materials.append(m)
    if path:
        lift = root.location.z - at[2]
        _keys(root, [[p[0], p[1], p[2], p[3] + lift] for p in path])
        if face_path and len(path) > 1:
            for a, b in zip(path, path[1:]):
                d = Vector(b[1:3]) - Vector(a[1:3])
                if d.length > 1e-6:
                    root.rotation_euler.z = math.atan2(d.y, d.x) - math.pi / 2 + math.radians(turn); root.keyframe_insert("rotation_euler", frame=_frame(a[0]))
    if play:
        for o in new:
            ad = o.animation_data
            if ad and ad.action:
                fr = ad.action.frame_range; span = max(1, fr[1] - fr[0])
                for c in getattr(ad.action, "fcurves", []):     # loop the clip for the whole shot
                    c.modifiers.new("CYCLES")
    if subject: REPORT["subjects"].append(root.name)
    return root


_creatures = []


def _pose_creatures(scene, *_):
    import numpy as np
    for c in _creatures:
        f = scene.frame_current; t = (f - 1) / FPS
        v = c["skin"](c["body"](c["motion"], t * 24 * c["speed"]))                   # the rig's own frame clock is 24 a second
        v = (v - c["origin"]) * c["scale"]
        ca, sa = math.cos(c["yaw"]), math.sin(c["yaw"]); x, y = v[:, 0] * ca - v[:, 1] * sa, v[:, 0] * sa + v[:, 1] * ca
        o = c["obj"]; o.data.vertices.foreach_set("co", np.stack([x, y, v[:, 2]], 1).astype(np.float32).ravel()); o.data.update()


@_step
def creature(rig, motion="stroll", at=(0, 0, 0), height=None, turn=0.0, path=None, speed=1.0, subject=True):
    """a creature with its own skeleton and moves (CreatorOne's rigs, e.g. the drakehorse in studio3d/drake):
    motion is one of the rig's moves (stroll, come, sip, hark, track, charge, ...); height in metres to the top of its head;
    path = [[t, x, y, z], ...] carries it through the scene (it turns to face the way it goes)"""
    import importlib
    import numpy as np
    here = os.getcwd(); os.chdir(rig); sys.path.insert(0, rig)
    try:
        for m in ("rig", "shots", "gait", "calm", "neck"): sys.modules.pop(m, None)
        R = importlib.import_module("rig"); SH = importlib.import_module("shots")
    finally:
        os.chdir(here)
    if motion not in SH.SH: raise ValueError("the rig has no move called %s (it has: %s)" % (motion, ", ".join(sorted(SH.SH))))
    n = len(R.V); me = bpy.data.meshes.new("creature"); me.vertices.add(n); me.vertices.foreach_set("co", R.V.astype(np.float32).ravel())
    f = R.fF; me.loops.add(f.size); me.loops.foreach_set("vertex_index", f.ravel()); me.polygons.add(len(f)); me.polygons.foreach_set("loop_start", np.arange(0, f.size, 3, dtype=np.int32))
    me.update(calc_edges=True); me.polygons.foreach_set("use_smooth", np.ones(len(f), bool))
    C = R.C; lin = np.where(C <= .04045, C / 12.92, ((C + .055) / 1.055) ** 2.4); a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[lin, np.ones(n)].astype(np.float32).ravel())
    M = bpy.data.materials.new("creature"); M.use_nodes = True; T = M.node_tree; b = T.nodes["Principled BSDF"]; q = T.nodes.new("ShaderNodeAttribute"); q.attribute_name = "col"
    T.links.new(q.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .4; b.inputs["Specular IOR Level"].default_value = .55; me.materials.append(M)
    o = bpy.data.objects.new("creature", me); S.collection.objects.link(o)
    h0 = float(R.V[:, 2].max() - R.V[:, 2].min()); sc = (height / h0) if height else 1.0
    origin = np.array([R.V[:, 0].mean(), R.V[:, 1].mean(), R.V[:, 2].min()])
    c = {"obj": o, "skin": R.skin, "body": SH.body, "motion": motion, "speed": speed, "scale": sc, "origin": origin, "yaw": math.radians(turn)}
    _creatures.append(c); o.location = at
    if path:
        _keys(o, path)
        for a_, b_ in zip(path, path[1:]):
            d = Vector(b_[1:3]) - Vector(a_[1:3])
            if d.length > 1e-6: o.rotation_euler.z = math.atan2(d.y, d.x) - math.pi / 2 + math.radians(turn); o.keyframe_insert("rotation_euler", frame=_frame(a_[0]))
    if _pose_creatures not in bpy.app.handlers.frame_change_pre: bpy.app.handlers.frame_change_pre.append(_pose_creatures)
    _pose_creatures(S)
    if subject: REPORT["subjects"].append(o.name)
    return o


@_step
def block(at=(0, 0, 0), size=(1, 1, 1), colour=(150, 150, 150), turn=0.0, path=None, subject=False, emit=0.0):
    """a box (a crate, a wall, a stand-in)"""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(at[0], at[1], at[2] + size[2] / 2)); o = bpy.context.object; o.scale = size; o.rotation_euler.z = math.radians(turn)
    o.data.materials.append(_mat("block", colour, .7, emit))
    if path: _keys(o, [[p[0], p[1], p[2], p[3] + size[2] / 2] for p in path])
    if subject: REPORT["subjects"].append(o.name)
    return o


@_step
def city(centre=(0, 30, 0), rows=5, cols=7, spacing=14.0, low=8.0, high=45.0, colour=(120, 124, 130), windows=0.6):
    """a block of city: towers on a grid, lit windows at night (windows 0..1)"""
    made = []; base = _mat("tower", colour, .8); lit = base
    if windows:
        # windows a few metres apart in the world, each lit or dark at random (a brick pattern over the walls)
        lit = _mat("windows", colour, .8); T = lit.node_tree; b = T.nodes["Principled BSDF"]; geo = T.nodes.new("ShaderNodeNewGeometry")
        br = T.nodes.new("ShaderNodeTexBrick"); br.offset = 0.0; br.inputs["Scale"].default_value = .3; br.inputs["Brick Width"].default_value = 1.0; br.inputs["Row Height"].default_value = 1.0
        br.inputs["Mortar Size"].default_value = .12; br.inputs["Color1"].default_value = (1, 1, 1, 1); br.inputs["Color2"].default_value = (0, 0, 0, 1); br.inputs["Mortar"].default_value = (0, 0, 0, 1)
        sp = T.nodes.new("ShaderNodeSeparateXYZ"); T.links.new(geo.outputs["Position"], sp.inputs[0]); ad = T.nodes.new("ShaderNodeMath"); ad.operation = "ADD"
        T.links.new(sp.outputs[0], ad.inputs[0]); T.links.new(sp.outputs[1], ad.inputs[1]); cx = T.nodes.new("ShaderNodeCombineXYZ")
        T.links.new(ad.outputs[0], cx.inputs[0]); T.links.new(sp.outputs[2], cx.inputs[1]); T.links.new(cx.outputs[0], br.inputs["Vector"])   # along the wall, and up it
        sep = T.nodes.new("ShaderNodeSeparateColor"); T.links.new(br.outputs["Color"], sep.inputs[0])
        gt = T.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .55; T.links.new(sep.outputs[0], gt.inputs[0])
        mm = T.nodes.new("ShaderNodeMath"); mm.operation = "MULTIPLY"; mm.inputs[1].default_value = 6.0 * windows; T.links.new(gt.outputs[0], mm.inputs[0])
        b.inputs["Emission Color"].default_value = (1.0, .78, .5, 1); T.links.new(mm.outputs[0], b.inputs["Emission Strength"])
    for r in range(rows):
        for c in range(cols):
            if random.random() < .12: continue
            h = low + (high - low) * random.random() ** 1.5; w = spacing * random.uniform(.55, .8)
            x = centre[0] + (c - (cols - 1) / 2) * spacing; y = centre[1] + r * spacing
            bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, h / 2)); o = bpy.context.object; o.scale = (w, w, h); o.name = "tower"
            o.data.materials.append(lit)
            made.append(o)
    return made[0] if made else None


@_step
def tower(at=(0, 20, 0), floors=8, width=6.0, floor_h=3.0, colour=(150, 140, 128), falls_at=None, push=(0, -1, 0), strength=6.0):
    """a building made of loose pieces; falls_at = t seconds: it is knocked down then (real rigid-body physics, CPU)"""
    m = _mat("tower_piece", colour, .85); n = 3; piece = width / n; made = []; f0 = _frame(falls_at) if falls_at is not None else None
    for fl in range(floors):
        for i in range(n):
            for j in range(n):
                if 0 < i < n - 1 and 0 < j < n - 1 and fl % 3: continue       # hollow inside, solid floors every third
                x = at[0] + (i - (n - 1) / 2) * piece; y = at[1] + (j - (n - 1) / 2) * piece; z = at[2] + floor_h * (fl + .5)
                bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z)); o = bpy.context.object; o.scale = (piece * .98, piece * .98, floor_h * .98); o.data.materials.append(m)
                bpy.ops.rigidbody.object_add(); rb = o.rigid_body; rb.mass = 2.0; rb.friction = .6; rb.collision_margin = .02
                rb.kinematic = True; rb.keyframe_insert("kinematic", frame=1)
                if f0 is not None:
                    # held still until the hit, then free; the floors above the hit are thrown by the push
                    rb.keyframe_insert("kinematic", frame=f0 - 1); rb.kinematic = False; rb.keyframe_insert("kinematic", frame=f0)
                    if fl >= floors // 3:
                        o.location = Vector((x, y, z)); o.keyframe_insert("location", frame=f0 - 1)
                        k = strength * (fl / floors) * .12; o.location = Vector((x + push[0] * k, y + push[1] * k, z + push[2] * k + .05)); o.keyframe_insert("location", frame=f0)
                made.append(o)
    REPORT.setdefault("physics", []).append({"pieces": len(made), "falls_at": falls_at})
    return made[0] if made else None


def _volume(name, at, size, colour, density, emit=0.0, rise=0.0, grow=0.0, start=0.0, end=None, scale=2.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=at); o = bpy.context.object; o.name = name; o.scale = size
    m = bpy.data.materials.new(name); m.use_nodes = True; T = m.node_tree; T.nodes.remove(T.nodes["Principled BSDF"])
    out = T.nodes["Material Output"]; v = T.nodes.new("ShaderNodeVolumePrincipled"); T.links.new(v.outputs[0], out.inputs["Volume"])
    tc = T.nodes.new("ShaderNodeTexCoord"); mp = T.nodes.new("ShaderNodeMapping"); nz = T.nodes.new("ShaderNodeTexNoise"); nz.noise_dimensions = "4D"
    nz.inputs["Scale"].default_value = scale; nz.inputs["Detail"].default_value = 6; T.links.new(tc.outputs["Object"], mp.inputs[0]); T.links.new(mp.outputs[0], nz.inputs["Vector"])
    # soft edges: density fades toward the box's sides (a sphere-shaped falloff)
    g = T.nodes.new("ShaderNodeTexGradient"); g.gradient_type = "SPHERICAL"; gm = T.nodes.new("ShaderNodeMapping"); gm.inputs["Scale"].default_value = (2.0, 2.0, 2.0)
    T.links.new(tc.outputs["Object"], gm.inputs[0]); T.links.new(gm.outputs[0], g.inputs[0])          # the box's object space is -0.5..0.5: doubled, the fade reaches zero at its sides
    mul = T.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; T.links.new(nz.outputs["Fac"], mul.inputs[0]); T.links.new(g.outputs["Fac"], mul.inputs[1])
    ramp = T.nodes.new("ShaderNodeMapRange"); ramp.inputs["From Min"].default_value = .18; ramp.inputs["From Max"].default_value = .5; T.links.new(mul.outputs[0], ramp.inputs["Value"])
    dm = T.nodes.new("ShaderNodeMath"); dm.operation = "MULTIPLY"; dm.inputs[1].default_value = density; T.links.new(ramp.outputs[0], dm.inputs[0]); T.links.new(dm.outputs[0], v.inputs["Density"])
    v.inputs["Color"].default_value = (*[x / 255 for x in colour], 1)
    if emit:
        T.links.new(ramp.outputs[0], v.inputs["Blackbody Intensity"]); v.inputs["Temperature"].default_value = 1500; v.inputs["Blackbody Intensity"].default_value = emit
        bm = T.nodes.new("ShaderNodeMath"); bm.operation = "MULTIPLY"; bm.inputs[1].default_value = emit; T.links.new(ramp.outputs[0], bm.inputs[0]); T.links.new(bm.outputs[0], v.inputs["Blackbody Intensity"])
    o.data.materials.append(m)
    # motion: the noise drifts upward and churns over time (4D noise W), the cloud grows
    e = S.frame_end if end is None else _frame(end); f0 = _frame(start)
    for f, w in ((f0, 0.0), (e, (e - f0) / FPS)):
        nz.inputs["W"].default_value = w * 0.6; nz.inputs["W"].keyframe_insert("default_value", frame=f)
        mp.inputs["Location"].default_value = (0, 0, -rise * w / max(size[2], 1e-3)); mp.inputs["Location"].keyframe_insert("default_value", frame=f)
    if grow:
        o.scale = [s * .35 for s in size]; o.keyframe_insert("scale", frame=f0); o.scale = [s * (1 + grow) for s in size]; o.keyframe_insert("scale", frame=e)
    if start > 0:
        dm.inputs[1].default_value = 0.0; dm.inputs[1].keyframe_insert("default_value", frame=max(1, f0 - 1)); dm.inputs[1].default_value = density; dm.inputs[1].keyframe_insert("default_value", frame=f0 + 6)
    for fc in (T.animation_data.action.fcurves if T.animation_data and T.animation_data.action and hasattr(T.animation_data.action, "fcurves") else []):
        for kp in fc.keyframe_points: kp.interpolation = "LINEAR"
    return o


@_step
def smoke(at=(0, 20, 0), size=(12, 12, 18), colour=(70, 68, 66), density=1.2, rise=1.5, grow=0.6, start=0.0):
    """a column of smoke that churns, rises and spreads"""
    return _volume("smoke", (at[0], at[1], at[2] + size[2] / 2), size, colour, density, 0.0, rise, grow, start)


@_step
def fire(at=(0, 20, 0), size=(6, 6, 8), heat=6.0, start=0.0, glow=1500.0):
    """flames (glowing gas) with a flickering orange light on everything near"""
    o = _volume("fire", (at[0], at[1], at[2] + size[2] / 2), size, (255, 120, 40), 3.0, heat, 2.5, .3, start, scale=3.5)
    lamp((at[0], at[1], at[2] + size[2] * .4), strength=glow, colour=(255, 140, 60), size=size[0] * .4, flicker=.35)
    return o


@_step
def debris(at=(0, 20, 5), count=120, start=1.0, speed=12.0, size=0.4, colour=(110, 104, 96), life=3.0):
    """pieces thrown out by an explosion or a fall (a particle system with gravity)"""
    bpy.ops.mesh.primitive_ico_sphere_add(radius=.5, location=at); src = bpy.context.object; src.name = "debris_source"
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, -100)); bit = bpy.context.object; bit.name = "debris_piece"; bit.data.materials.append(_mat("debris", colour, .9))
    ps = src.modifiers.new("debris", "PARTICLE_SYSTEM").particle_system.settings
    ps.count = count; ps.frame_start = _frame(start); ps.frame_end = _frame(start) + 3; ps.lifetime = int(life * FPS); ps.normal_factor = speed; ps.factor_random = speed * .5
    ps.render_type = "OBJECT"; ps.instance_object = bit; ps.particle_size = size; ps.size_random = .7; ps.use_rotations = True; ps.angular_velocity_mode = "RAND"; ps.angular_velocity_factor = 4
    src.show_instancer_for_render = False
    return src


@_step
def title(text, at_time=0.0, hold=2.0, colour=(240, 236, 228), size=1.0, depth=0.15, glow=0.0):
    """words in front of the camera, coming in and going out (call after camera())"""
    cam = S.camera
    if cam is None: raise ValueError("title() needs a camera first")
    c = bpy.data.curves.new("title", "FONT"); c.body = text; c.align_x = "CENTER"; c.align_y = "CENTER"; c.extrude = depth * .1; c.size = size * .25
    o = bpy.data.objects.new("title", c); S.collection.objects.link(o); o.data.materials.append(_mat("title", colour, .3, glow)); o.parent = cam; o.location = (0, 0, -3); o.rotation_euler = (0, 0, 0)
    a, b = _frame(at_time), _frame(at_time + hold)
    for f, s in ((a - 1, 0.0), (a, .001), (a + 10, 1.0), (b - 10, 1.0), (b, .001)):
        o.scale = (s, s, s); o.keyframe_insert("scale", frame=max(1, f))
    return o


@_step
def camera(path, look=None, lens=35.0, lens_keys=None, shake=0.0, cuts=None):
    """the camera: path = [[t, x, y, z], ...]; look = a point (x, y, z) or the id of something to follow;
    lens_keys = [[t, mm], ...] zooms; shake (metres) adds a hand-held tremble; cuts = [t, ...] jump straight to the next key"""
    C = bpy.data.cameras.new("cam"); C.lens = lens; C.clip_end = 2000; o = bpy.data.objects.new("cam", C); S.collection.objects.link(o); S.camera = o
    _keys(o, path)
    if cuts and o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, "fcurves"):
        cf = {_frame(t) for t in cuts}
        for fc in o.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                if int(kp.co.x) + 1 in cf or int(kp.co.x) in cf: kp.interpolation = "CONSTANT"
    for t, mm in (lens_keys or []): C.lens = mm; C.keyframe_insert("lens", frame=_frame(t))
    tgt = None
    if isinstance(look, str):
        obj = _ids.get(look) or bpy.data.objects.get(look)
        if obj is not None:
            # aim at the middle of the thing, not at its feet: an empty riding along at the centre of its box
            bpy.context.view_layer.update(); P = []
            for q in [obj] + list(obj.children_recursive):
                if q.type == "MESH": P += [q.matrix_world @ Vector(c) for c in q.bound_box]
            tgt = bpy.data.objects.new("look_at", None); S.collection.objects.link(tgt)
            if P:
                c = sum(P, Vector()) / len(P); tgt.parent = obj; tgt.matrix_parent_inverse = obj.matrix_world.inverted(); tgt.location = c
            else:
                tgt.parent = obj
    if tgt is None and look is not None and not isinstance(look, str):
        tgt = bpy.data.objects.new("look_at", None); S.collection.objects.link(tgt); tgt.location = look
    if tgt is not None:
        k = o.constraints.new("TRACK_TO"); k.target = tgt; k.track_axis = "TRACK_NEGATIVE_Z"; k.up_axis = "UP_Y"
    if shake:
        nm = o.animation_data.action.fcurves if o.animation_data and o.animation_data.action and hasattr(o.animation_data.action, "fcurves") else []
        for fc in nm:
            if fc.data_path == "location":
                m = fc.modifiers.new("NOISE"); m.scale = 6; m.strength = shake * 2; m.phase = random.uniform(0, 100)
    return o


def _in_view():
    """where each subject sits in the picture at every few frames (from the scene itself, no render needed)"""
    from bpy_extras.object_utils import world_to_camera_view
    out = []
    if not S.camera: return out
    for f in range(S.frame_start, S.frame_end + 1, max(1, FPS // 4)):
        S.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); row = {"t": round((f - 1) / FPS, 3), "subjects": {}}
        for name in REPORT["subjects"]:
            r = bpy.data.objects.get(name)
            if r is None: continue
            P = []
            for o in [r] + list(r.children_recursive):
                if o.type != "MESH": continue
                e = o.evaluated_get(dg); P += [e.matrix_world @ Vector(c) for c in e.bound_box]
            if not P: continue
            uv = [world_to_camera_view(S, S.camera, p) for p in P]; front = [p for p in uv if p.z > 0]
            if not front: row["subjects"][name] = {"visible": 0.0, "box": None}; continue
            x0, x1 = min(p.x for p in front), max(p.x for p in front); y0, y1 = min(p.y for p in front), max(p.y for p in front)
            cx0, cx1, cy0, cy1 = max(x0, 0), min(x1, 1), max(y0, 0), min(y1, 1); area = max(0, x1 - x0) * max(0, y1 - y0)
            vis = (max(0, cx1 - cx0) * max(0, cy1 - cy0) / area) if area > 0 else 0.0
            row["subjects"][name] = {"visible": round(vis, 3), "box": [round(x0, 3), round(1 - y1, 3), round(x1, 3), round(1 - y0, 3)], "fills": round(min(area, 1.0), 3)}
        out.append(row)
    return out


def render(out, frames=None, preview=False):
    """draw the scene to out/####.png; frames = [f, ...] draws only those (a preview); writes out/report.json"""
    os.makedirs(out, exist_ok=True)
    if not preview and os.environ.get("CREATORONE_RENDER_PRESET"):   # render preset from the job (studio3d/render_presets.py)
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import render_presets; render_presets.install()
    if S.rigidbody_world:
        S.rigidbody_world.point_cache.frame_end = S.frame_end
        try: bpy.ops.ptcache.bake_all(bake=True)
        except Exception as e: REPORT["errors"].append({"id": "physics", "kind": "bake", "error": str(e)})
    REPORT["in_view"] = _in_view(); REPORT["frames"] = S.frame_end; REPORT["fps"] = FPS
    REPORT["size"] = [S.render.resolution_x, S.render.resolution_y]
    todo = frames or list(range(S.frame_start, S.frame_end + 1))
    for f in todo:
        S.frame_set(f); S.render.filepath = os.path.join(out, "%04d.png" % f); bpy.ops.render.render(write_still=True)
    json.dump(REPORT, open(os.path.join(out, "report.json"), "w"), indent=1)
    return REPORT


def report_only(out):
    """build, bake and measure without drawing (the quick first check of a new script)"""
    os.makedirs(out, exist_ok=True); REPORT["in_view"] = _in_view(); REPORT["frames"] = S.frame_end; REPORT["fps"] = FPS
    json.dump(REPORT, open(os.path.join(out, "report.json"), "w"), indent=1); return REPORT
