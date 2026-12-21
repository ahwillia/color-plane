"""Reads the paper's blob (blobby1.blend, from https://osf.io/k27js, "Unity game objects") and saves its mesh with
the displacement modifier applied: vertices, vertex normals and triangles, in Blender coordinates.

    pip install bpy==4.2.0          # Blender as a Python module; needs Python 3.11
    python render/extract_mesh.py blobby1.blend render/cache/blob_mesh.npz

The mesh is the paper's and is not stored in this repository.
"""
import sys, numpy as np, bpy
bpy.ops.wm.open_mainfile(filepath=sys.argv[1], use_scripts=False)
ob = bpy.data.objects["Sphere"]
print("modifiers", [(m.name, m.type) for m in ob.modifiers], "scale", tuple(ob.scale), "shade smooth?", ob.data.polygons[0].use_smooth)
for m in ob.modifiers:
    if m.type == "DISPLACE":
        t = m.texture
        print("displace", m.strength, m.mid_level, m.direction, m.texture_coords, "| texture", t.type, getattr(t, "noise_depth", None), getattr(t, "turbulence", None))
    if m.type == "SUBSURF":
        print("subsurf", m.levels, m.render_levels)
dg = bpy.context.evaluated_depsgraph_get()
me = ob.evaluated_get(dg).to_mesh()
me.calc_loop_triangles()
v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v)
n = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", n)
t = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", t)
v, n, t = v.reshape(-1, 3), n.reshape(-1, 3), t.reshape(-1, 3)
r = np.linalg.norm(v, axis=1)
print("verts", len(v), "tris", len(t), "extent", v.min(0), v.max(0), "radius", r.min(), r.max())
np.savez(sys.argv[2], v=v, n=n, t=t)
