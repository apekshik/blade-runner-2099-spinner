# check_inside.py: is everything in the cabin actually inside the shell?
#   blender -b spinner.blend --python check_inside.py
# For each cabin group (interior, seats, cabin_fit, screens, levers, pedals) finds triangles that cut through any glass pane, and
# vertices that lie outside the glass (on the far side of the pane from the cabin centre).  Prints where, in build
# axes (x forward, y left, z up), so the offending part can be found in interior.py.  Prints INSIDE or OUTSIDE.
import bpy, json, os
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
CAB = Vector((0.0, 0.1, 0.95))        # a point in the cabin, file axes (x = car's left, -y = forward)


def tree(o):
    mw = o.matrix_world; me = o.data
    return BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons], epsilon=0.0)


def build(p):       # file axes -> build axes
    return (round(-p.y, 3), round(p.x, 3), round(p.z, 3))


M = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
glass = [n for n in M if n.endswith("glass")]
cabin = [n for n in ("interior", "seats", "cabin_fit", "screens", "lever_L", "lever_R", "pedal_L", "pedal_R") if n in M]
rep = {}; bad = False
for g in glass:
    tg = tree(M[g])
    for c in cabin:
        o = M[c]; mw = o.matrix_world; pairs = tree(o).overlap(tg)
        cut = sorted({a for a, b in pairs})
        # vertices beyond the pane: a ray from the cabin centre to the vertex crosses the glass before reaching it
        out = []
        for v in o.data.vertices:
            p = mw @ v.co; d = p - CAB; L = d.length
            if L < 1e-6: continue
            hit = tg.ray_cast(CAB, d / L, L - .002)
            if hit[0] is not None: out.append(p)
        if not cut and not out: continue
        bad = True
        mats = sorted({o.data.materials[o.data.polygons[a].material_index].name for a in cut})
        cs = [mw @ o.data.polygons[a].center for a in cut]
        lo = Vector((min(p.x for p in out), min(p.y for p in out), min(p.z for p in out))) if out else None
        hi = Vector((max(p.x for p in out), max(p.y for p in out), max(p.z for p in out))) if out else None
        rep[f"{c} x {g}"] = {"triangles_cutting_glass": len(cut), "materials": mats, "vertices_outside": len(out),
                             "outside_box_build_axes": [build(lo), build(hi)] if out else None,
                             "cut_centres_build_axes": [build(p) for p in cs[:: max(1, len(cs) // 12)]]}
        print(c, "x", g, "cut", len(cut), "outside verts", len(out), mats, [build(lo), build(hi)] if out else "", flush=True)
json.dump(rep, open(os.path.join(HERE, "inside.json"), "w"), indent=1)
print("OUTSIDE" if bad else "INSIDE")
