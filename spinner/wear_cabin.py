# wear_cabin.py: the two ends of the cabin's dirt pass (wear.sh runs all of it).  The middle is AnyWreck
# (https://github.com/apekshik/anywreck: pipeline/wreck.py at severity 0, then pipeline/decay.py), which works out where a used object
# gets dirty: grime in hollows and near the floor, staining, paint rubbed off ridges, run marks, tracked-in soil.
#   blender -b spinner.blend --python wear_cabin.py -- prep cabin|doors  -> wear/cabin_clean.blend, wear/doors_clean.blend:
#        those meshes alone, split until no edge is longer than 1.5 cm so there are vertices everywhere to carry a mask
#   (wreck.py and decay.py write wear/<set>_wear.blend and wear/<set>_decay.blend: the same meshes with
#    _wear = (rust, grime, edge wear), _decay = (moss, lichen, streak) and _damp = (soil, wet) on every vertex)
#   blender -b spinner.blend --python wear_cabin.py -- apply    -> textures/cabin_wear_a.png, cabin_wear_b.png, cabin_wear.json,
#                                                                  and spinner.blend saved with its shaders rebuilt on them
# AnyWreck's masks are per vertex of a mesh it has split to centimetre edges.  The spinner's own meshes are not split (the
# export keeps its triangles and UVs), so the masks are stored as a field in space instead: a grid of 1 cm cells over the
# cabin, laid out slice by slice in two images, which materials.py looks up at each surface point's rest position.
# Only vertices tagged `cabin` (everything interior.py builds) are written into the field, and only they read it.
import bpy, sys, os, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = A[0] if A else "prep"
WEAR = os.path.join(HERE, "wear"); os.makedirs(WEAR, exist_ok=True)
CABIN = ["interior", "seats", "cabin_fit", "screens", "lever_L", "lever_R", "pedal_L", "pedal_R"]
DOORS = ["door_L", "door_R"]                 # aged in a run of their own: with the doors shut the cabin is a sealed box, and
                                             # AnyWreck's shell-builder would fill it solid and see only the outside
EDGE = 0.015
VOXEL = 0.01


def attr(me, name, kind="vector", dim=3):
    n = len(me.vertices); a = me.attributes.get(name)
    if a is None: return np.zeros((n, dim) if dim > 1 else n, np.float32)
    v = np.empty(n * dim, np.float32); a.data.foreach_get(kind, v)
    return v.reshape(-1, dim) if dim > 1 else v


def split(o, L):
    """Give the object a copy of its mesh in which no edge is longer than L: triangles only, positions and the cabin tag,
    nothing else (the copy is only there to carry masks).  Every edge longer than L gets one midpoint, shared by the
    triangles on both sides, and each triangle is cut by the pattern for its one, two or three split edges; repeat.
    (AnyWreck's own --detail splitter, and Blender's subdivide, leave n-gons with a vertex in the middle of a side: the
    cabin shell came out at ten million vertices from the first and crashed the second.)"""
    me = o.data; me.calc_loop_triangles()
    n = len(me.vertices); V = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3).astype(np.float64)
    T = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("vertices", T); T = T.reshape(-1, 3).astype(np.int64)
    C = attr(me, "cabin", "value", 1).astype(np.float64)
    for _ in range(14):
        m = len(T); nv = len(V)
        E = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
        uk, inv = np.unique(E[:, 0] * nv + E[:, 1], return_inverse=True); inv = inv.ravel()
        a, b = uk // nv, uk % nv
        long = np.linalg.norm(V[a] - V[b], axis=1) > L
        if not long.any(): break
        mid = np.full(len(uk), -1, np.int64); mid[long] = nv + np.arange(int(long.sum()))
        V = np.concatenate([V, (V[a[long]] + V[b[long]]) / 2]); C = np.concatenate([C, (C[a[long]] + C[b[long]]) / 2])
        m01, m12, m20 = mid[inv[:m]], mid[inv[m:2 * m]], mid[inv[2 * m:]]
        s = (m01 >= 0) * 1 + (m12 >= 0) * 2 + (m20 >= 0) * 4
        A_, B_, C_ = T[:, 0], T[:, 1], T[:, 2]
        tri = lambda k, *cols: np.stack([c[k] for c in cols], 1)
        out = [T[s == 0]]
        k = s == 1; out += [tri(k, A_, m01, C_), tri(k, m01, B_, C_)]
        k = s == 2; out += [tri(k, A_, B_, m12), tri(k, A_, m12, C_)]
        k = s == 4; out += [tri(k, A_, B_, m20), tri(k, B_, C_, m20)]
        k = s == 3; out += [tri(k, m01, B_, m12), tri(k, A_, m01, m12), tri(k, A_, m12, C_)]
        k = s == 6; out += [tri(k, m12, C_, m20), tri(k, A_, B_, m12), tri(k, A_, m12, m20)]
        k = s == 5; out += [tri(k, m20, A_, m01), tri(k, m01, B_, C_), tri(k, m01, C_, m20)]
        k = s == 7; out += [tri(k, A_, m01, m20), tri(k, m01, B_, m12), tri(k, m20, m12, C_), tri(k, m01, m12, m20)]
        T = np.concatenate(out)
    new = bpy.data.meshes.new(o.name + "_split")
    new.vertices.add(len(V)); new.vertices.foreach_set("co", V.astype(np.float32).ravel())
    new.loops.add(len(T) * 3); new.loops.foreach_set("vertex_index", T.astype(np.int32).ravel())
    new.polygons.add(len(T)); new.polygons.foreach_set("loop_start", np.arange(len(T), dtype=np.int32) * 3)
    new.update(calc_edges=True); new.validate()
    at = new.attributes.new("cabin", "FLOAT", "POINT"); at.data.foreach_set("value", C.astype(np.float32))
    o.data = new


if MODE == "prep":
    SET = A[1] if len(A) > 1 else "cabin"
    keep = set(CABIN) if SET == "cabin" else set(DOORS)
    bpy.context.view_layer.update()
    for o in list(bpy.data.objects):
        if o.name not in keep: continue
        M = o.matrix_world.copy(); o.parent = None; o.matrix_world = M
    for o in list(bpy.data.objects):
        if o.name not in keep: bpy.data.objects.remove(o)
    bpy.context.view_layer.update()
    for o in bpy.data.objects:
        n0 = len(o.data.vertices); split(o, EDGE)
        bb = [o.matrix_world @ v.co for v in o.data.vertices]
        print("PREP", o.name, n0, "->", len(o.data.vertices), "z %.3f..%.3f" % (min(p.z for p in bb), max(p.z for p in bb)), "tagged %.0f%%" % (100 * float((attr(o.data, "cabin", "value", 1) > .5).mean())))
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(WEAR, SET + "_clean.blend"), copy=True)
    print("PREP_DONE")
    sys.exit(0)

# ---------------------------------------------------------------- apply
rest = {o.name: np.array(o.matrix_world) for o in bpy.data.objects if o.type == "MESH"}
own = set(bpy.data.materials) | set(bpy.data.images) | set(bpy.data.node_groups)
got = []
for s_ in ("cabin", "doors"):
    with bpy.data.libraries.load(os.path.join(WEAR, s_ + "_decay.blend")) as (a, b): b.objects = list(a.objects)
    got += [o for o in b.objects if o is not None]
P, Vv = [], []
for o in got:
    if o is None or o.type != "MESH": continue
    nm = o.name.split(".")[0]
    if nm not in rest: print("no rest object for", o.name); continue
    me = o.data; n = len(me.vertices)
    tag = attr(me, "cabin", "value", 1) > .5
    co = np.empty(n * 3, np.float32); me.vertices.foreach_get("co", co)
    M = rest[nm]; w = co.reshape(-1, 3).astype(np.float64) @ M[:3, :3].T + M[:3, 3]
    wear, decay, damp = attr(me, "_wear"), attr(me, "_decay"), attr(me, "_damp")
    vals = np.c_[wear, decay[:, 2], damp[:, 0], damp[:, 1]]            # rust, grime, edge, streak, soil, wet
    P.append(w[tag]); Vv.append(vals[tag])
    print("APPLY %-10s %8d verts, %8d tagged   mean rust %.2f grime %.2f edge %.2f streak %.2f soil %.2f wet %.2f" % ((nm, n, int(tag.sum())) + tuple(vals[tag].mean(0)) if tag.any() else (nm, n, 0, 0, 0, 0, 0, 0, 0)))
for o in got:
    me = o.data; bpy.data.objects.remove(o)
    if me and me.users == 0: bpy.data.meshes.remove(me)
for coll in (bpy.data.materials, bpy.data.node_groups, bpy.data.images):          # what came in with the aged copies goes out again
    for d in [d for d in coll if d not in own]: coll.remove(d)
P = np.concatenate(P); Vv = np.concatenate(Vv)
PAD = 5
lo = P.min(0) - PAD * VOXEL
dims = np.ceil((P.max(0) - lo) / VOXEL).astype(int) + PAD
nx, ny, nz = [int(d) for d in dims]
idx = np.clip(((P - lo) / VOXEL).astype(np.int64), 0, dims - 1)
flat = (idx[:, 2] * ny + idx[:, 1]) * nx + idx[:, 0]
N = nx * ny * nz
cnt = np.bincount(flat, minlength=N).astype(np.float32)
grid = np.stack([np.bincount(flat, weights=Vv[:, c], minlength=N) for c in range(6)], 1).astype(np.float32)
filled = cnt > 0
grid[filled] /= cnt[filled, None]
grid = grid.reshape(nz, ny, nx, 6); filled = filled.reshape(nz, ny, nx)
print("GRID", nx, ny, nz, "cells with samples: %.1f%%" % (100 * filled.mean()), "samples", len(P))
# spread the values a few cells into the empty space around every surface, so a lookup beside a sample finds its value
for _ in range(4):
    s = np.zeros_like(grid); c = np.zeros(filled.shape, np.float32)
    for ax in (0, 1, 2):
        for sh in (1, -1):
            f = np.roll(filled, sh, ax); g = np.roll(grid, sh, ax)
            sl = [slice(None)] * 3; sl[ax] = 0 if sh == 1 else -1; f[tuple(sl)] = False      # nothing wraps round the box
            s += g * f[..., None]; c += f
    new = (~filled) & (c > 0)
    grid[new] = s[new] / c[new, None]; filled |= new
T = max(1, int(round(math.sqrt(nz * ny / nx)))); R = int(math.ceil(nz / T))
W, H = T * nx, R * ny
for tag_, ch in (("a", (0, 1, 2)), ("b", (3, 4, 5))):
    px = np.zeros((H, W, 4), np.float32); px[..., 3] = 1
    for z in range(nz):
        c, r = z % T, z // T
        px[r * ny:(r + 1) * ny, c * nx:(c + 1) * nx, :3] = np.clip(grid[z][..., ch], 0, 1)
    nm = "cabin_wear_%s.png" % tag_
    old = bpy.data.images.get(nm)
    if old: bpy.data.images.remove(old)
    im = bpy.data.images.new(nm, W, H, alpha=False, is_data=True); im.pixels.foreach_set(px.ravel())
    im.filepath_raw = os.path.join(HERE, "textures", nm); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im)
    print("WROTE", nm, W, H)
json.dump({"lo": [round(float(v), 5) for v in lo], "voxel": VOXEL, "nx": nx, "ny": ny, "nz": nz, "cols": T, "rows": R,
           "channels": {"cabin_wear_a.png": ["rust", "grime", "edge"], "cabin_wear_b.png": ["streak", "soil", "wet"]},
           "source": "AnyWreck wreck.py (severity 0) + decay.py, profile wear_cabin.json; rebuilt by wear.sh after every build"},
          open(os.path.join(HERE, "textures", "cabin_wear.json"), "w"), indent=1)
# rebuild the shaders on the new field and save
ng = bpy.data.node_groups.get("cabin_wear")
if ng: bpy.data.node_groups.remove(ng)
sys.path.insert(0, HERE)
import materials
materials.apply({m.name[len("spinner_"):]: m for m in bpy.data.materials if m.name.startswith("spinner_") and "." not in m.name})
bpy.ops.wm.save_mainfile()
print("APPLY_DONE")
