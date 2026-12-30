"""Textured, lighter copy of a painted (vertex-coloured) model, made with Blender on the CPU.

The dense mesh from picture-to-3D carries its colour on its corners (vertex colours): fine to look at,
but heavy (about 100,000 faces) and most tools and game engines want a texture image instead.
This makes a second file next to it:

  1. copy the mesh and reduce it to `faces` faces (Blender's Decimate, shape kept)
  2. unwrap the light copy (Smart UV Project)
  3. bake the dense mesh's colours onto the light copy's texture (Cycles, CPU, "selected to active")
  4. write a .glb with the texture inside

Runs Blender in its own process (BPY_DIR or an installed `bpy`), so it never shares memory with torch.
The result is checked by measure() rather than assumed: colour error against the dense mesh, face count.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))

_BLENDER_STEP = r'''
import json, sys, os
bpy_dir = os.environ.get("BPY_DIR")
if bpy_dir: sys.path.insert(0, bpy_dir)
import bpy
a = json.loads(sys.argv[1])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=a["src"])
dense = next(o for o in bpy.context.scene.objects if o.type == "MESH")
bpy.context.view_layer.objects.active = dense
light = dense.copy(); light.data = dense.data.copy(); bpy.context.collection.objects.link(light); light.name = "asset"
for o in bpy.context.scene.objects: o.select_set(False)
bpy.context.view_layer.objects.active = light; light.select_set(True)
n0 = len(light.data.polygons)
if n0 > a["faces"]:
    m = light.modifiers.new("lighter", "DECIMATE"); m.ratio = a["faces"] / n0
    bpy.ops.object.modifier_apply(modifier=m.name)
for c in list(light.data.color_attributes): light.data.color_attributes.remove(c)
for poly in light.data.polygons: poly.use_smooth = True      # flat faces would split every corner in the file
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.004)
bpy.ops.object.mode_set(mode="OBJECT")
img = bpy.data.images.new("asset_colour", a["size"], a["size"], alpha=False)
mat = bpy.data.materials.new("asset"); mat.use_nodes = True; nt = mat.node_tree
bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image = img; nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
light.data.materials.clear(); light.data.materials.append(mat); nt.nodes.active = tex
# the dense mesh shows its vertex colour as plain emission, so the bake copies colour without light or shade
src = dense.data.color_attributes[0].name
dm = bpy.data.materials.new("dense"); dm.use_nodes = True; dn = dm.node_tree; dn.nodes.clear()
at = dn.nodes.new("ShaderNodeAttribute"); at.attribute_name = src
em = dn.nodes.new("ShaderNodeEmission"); out = dn.nodes.new("ShaderNodeOutputMaterial")
dn.links.new(at.outputs["Color"], em.inputs["Color"]); dn.links.new(em.outputs["Emission"], out.inputs["Surface"])
dense.data.materials.clear(); dense.data.materials.append(dm)
S = bpy.context.scene; S.render.engine = "CYCLES"; S.cycles.device = "CPU"; S.cycles.samples = 1
S.render.bake.use_selected_to_active = True; S.render.bake.use_cage = False
S.render.bake.cage_extrusion = a["reach"]; S.render.bake.max_ray_distance = a["reach"] * 4; S.render.bake.margin = 8
for o in S.objects: o.select_set(False)
dense.select_set(True); light.select_set(True); bpy.context.view_layer.objects.active = light
bpy.ops.object.bake(type="EMIT")
img.filepath_raw = a["png"]; img.file_format = "PNG"; img.save()
for o in S.objects: o.select_set(False)
light.select_set(True)
bpy.ops.export_scene.gltf(filepath=a["dst"], export_format="GLB", use_selection=True, export_materials="EXPORT", export_image_format="AUTO")
print("BAKED", json.dumps({"faces_before": n0, "faces_after": len(light.data.polygons)}))
'''


def bake(src_glb: str, dst_glb: str, faces: int = 20000, size: int = 1024, timeout: int = 900) -> dict:
    """Lighter, textured copy of `src_glb` at `dst_glb` (and the texture as PNG next to it)."""
    faces = int(max(500, min(faces, 500000))); size = int(max(256, min(size, 4096)))
    png = os.path.splitext(dst_glb)[0] + "_colour.png"
    import trimesh
    ext = float(max(trimesh.load(src_glb, force="mesh").extents))
    args = dict(src=os.path.abspath(src_glb), dst=os.path.abspath(dst_glb), png=os.path.abspath(png),
                faces=faces, size=size, reach=0.02 * ext)
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, dir=os.environ.get("TMPDIR")) as f:
        f.write(_BLENDER_STEP); script = f.name
    try:
        p = subprocess.run([sys.executable, script, json.dumps(args)], capture_output=True, text=True, timeout=timeout)
    finally:
        os.unlink(script)
    line = next((l for l in p.stdout.splitlines() if l.startswith("BAKED ")), None)
    if p.returncode != 0 or line is None or not os.path.exists(dst_glb):
        raise RuntimeError("texture bake failed: " + (p.stderr or p.stdout)[-800:])
    out = json.loads(line[6:]); out.update(measure(src_glb, dst_glb)); out["texture"] = png; out["size"] = size
    return out


def measure(src_glb: str, dst_glb: str, n: int = 20000, seed: int = 0) -> dict:
    """How faithful the light textured copy is: colour error (0-255 RGB, mean over surface points)
    against the dense mesh's own colours at the nearest point, and shape error in % of size."""
    import numpy as np
    import trimesh
    a = trimesh.load(src_glb, force="mesh"); b = trimesh.load(dst_glb, force="mesh")
    pts, fi = trimesh.sample.sample_surface(b, n, seed=seed)
    col_b = _colour_at(b, pts, fi)
    from scipy.spatial import cKDTree
    dist, vi = cKDTree(a.vertices).query(pts)          # dense mesh: ~0.5% spacing, so nearest corner is close enough
    from .geometry import linear_to_srgb
    col_a = 255 * linear_to_srgb(a.visual.vertex_colors[vi, :3] / 255.0)   # .glb vertex colours are linear; the texture is sRGB
    ext = float(max(a.extents))
    return {"colour_error_rgb": round(float(np.abs(col_a - col_b).mean()), 2),
            "shape_error_pct": round(100 * float(dist.mean()) / ext, 3),
            "watertight": bool(b.is_watertight), "faces_checked": int(len(b.faces))}


def _colour_at(mesh, pts, fi):
    import numpy as np
    import trimesh
    uv = mesh.visual.uv; img = np.asarray(mesh.visual.material.baseColorTexture.convert("RGB"), float)
    bary = trimesh.triangles.points_to_barycentric(mesh.triangles[fi], pts)
    t = (uv[mesh.faces[fi]] * bary[:, :, None]).sum(1)
    h, w = img.shape[:2]
    x = np.clip((t[:, 0] % 1) * (w - 1), 0, w - 1).round().astype(int); y = np.clip((1 - t[:, 1] % 1) * (h - 1), 0, h - 1).round().astype(int)
    return img[y, x]
