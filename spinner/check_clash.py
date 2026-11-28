# check_clash.py: sweep each moving group through its range and report where it starts cutting into anything else.
#   blender -b spinner.blend --python check_clash.py
# Counts intersecting triangle pairs against every other mesh, at each step, minus the count in the rest pose
# and ignoring contacts within 10 cm of the pivot (the knuckle on its pin).  Writes clash.json.
import bpy, os, json, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
HERE = os.path.dirname(os.path.abspath(__file__))
info = json.load(open(os.path.join(HERE, "spinner_info.json")))


def tree(o):
    mw = o.matrix_world; me = o.data
    return BVHTree.FromPolygons([mw @ v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons], epsilon=0.0)


meshes = {o.name: o for o in bpy.data.objects if o.type == "MESH"}
static = {n: tree(o) for n, o in meshes.items()}
report = {}; bad = False
for g, d in info["groups"].items():
    if d.get("max_deg") is None or g not in meshes: continue
    o = meshes[g]; ax = "XYZ".index(d["axis"]); rest = o.rotation_euler[ax]
    kids = [c.name for c in o.children]; others = [n for n in meshes if n != g and n not in kids]
    rows = []; steps = 16
    for i in range(steps + 1):
        a = d["min_deg"] + (d["max_deg"] - d["min_deg"]) * i / steps
        o.rotation_euler[ax] = rest + math.radians(a); bpy.context.view_layer.update()
        t = tree(o); mw = o.matrix_world; piv = mw.translation
        hit = {n: sum(1 for a_, b_ in t.overlap(static[n]) if (mw @ o.data.polygons[a_].center - piv).length > 0.10) for n in others}
        rows.append((round(a, 1), {n: c for n, c in hit.items() if c}))
    o.rotation_euler[ax] = rest; bpy.context.view_layer.update()
    base = next((h for a, h in rows if abs(a) < 1e-6), rows[0][1])
    worst = {}
    for a, h in rows:
        for n, c in h.items():
            extra = c - base.get(n, 0)
            if extra > 0 and extra > worst.get(n, (0, 0))[0]: worst[n] = (extra, a)
    report[g] = {"rest_contacts": base, "new_contacts": {n: {"pairs": c, "at_deg": a} for n, (c, a) in worst.items()}}
    print(g, "rest", base, "NEW", report[g]["new_contacts"], flush=True)
    bad = bad or bool(worst)
json.dump(report, open(os.path.join(HERE, "clash.json"), "w"), indent=1)
print("CLASH" if bad else "CLEAR")
