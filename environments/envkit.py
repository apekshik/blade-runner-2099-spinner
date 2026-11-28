# envkit.py: part builders, materials and instancing for the spinner's environments (street, towers, field, city).
# Everything is made by script.  A Part collects verts and faces for one mesh; modules are meshes built once and
# placed many times as objects that share the mesh.  Materials are procedural and read the world position, so two
# copies of a module never carry the same stains.
#
# Module space for anything that hangs on a wall:  +X along the wall, +Z up, the wall plane is y = 0 and the street
# is towards -Y (so depth into the wall is +Y).  place() turns a module onto a wall.
import bpy, math, random
import numpy as np
from mathutils import Vector as V, Matrix

MATS = {}


# ------------------------------------------------------------------ noise (numpy, for height fields and scatter)
def _hash(i, j, seed):
    n = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + seed * 1442695041) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0


def vnoise(x, y, seed=0):
    xi = np.floor(x); yi = np.floor(y); xf = x - xi; yf = y - yi
    xi = xi.astype(np.int64); yi = yi.astype(np.int64)
    u = xf * xf * (3 - 2 * xf); v = yf * yf * (3 - 2 * yf)
    a = _hash(xi, yi, seed); b = _hash(xi + 1, yi, seed); c = _hash(xi, yi + 1, seed); d = _hash(xi + 1, yi + 1, seed)
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v


def fbm(x, y, octaves=4, seed=0, gain=.5):
    s = 0; a = 1; t = 0
    for o in range(octaves):
        s = s + a * vnoise(x * 2 ** o, y * 2 ** o, seed + o * 17); t += a; a *= gain
    return s / t


def cells(x, y, seed=0):
    """Voronoi on a jittered unit grid: returns (F1, F2 - F1, id of the nearest cell as 0..1)."""
    xi = np.floor(x).astype(np.int64); yi = np.floor(y).astype(np.int64)
    f1 = np.full(x.shape, 9.0); f2 = np.full(x.shape, 9.0); cid = np.zeros(x.shape)
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            cx = xi + dx; cy = yi + dy
            px = cx + .15 + .7 * _hash(cx, cy, seed); py = cy + .15 + .7 * _hash(cx, cy, seed + 7)
            d = np.hypot(x - px, y - py); h = _hash(cx, cy, seed + 13)
            nearer = d < f1
            f2 = np.where(nearer, f1, np.minimum(f2, d)); cid = np.where(nearer, h, cid); f1 = np.where(nearer, d, f1)
    return f1, f2 - f1, cid


# ------------------------------------------------------------------ Part: one mesh
class Part:
    def __init__(s, name):
        s.name = name; s.v = []; s.f = []; s.fm = []; s.fs = []; s.mats = []; s.M = [Matrix.Identity(4)]

    # -- transform stack: geometry added inside `with p.at(M):` is placed by M
    def at(s, M=None, loc=None, rot=None, axis="Z"):
        if M is None:
            M = Matrix.Translation(loc or (0, 0, 0))
            if rot: M = M @ Matrix.Rotation(rot, 4, axis)
        p = s

        class _C:
            def __enter__(c): p.M.append(p.M[-1] @ M)
            def __exit__(c, *a): p.M.pop()
        return _C()

    def _mi(s, mat):
        if mat not in s.mats: s.mats.append(mat)
        return s.mats.index(mat)

    def add(s, verts, faces, mat, smooth=False):
        b = len(s.v); M = s.M[-1]; m = s._mi(mat)
        s.v.extend([tuple(M @ V(p)) for p in verts])
        flip = M.determinant() < 0
        for f in faces:
            f = tuple(i + b for i in f)
            s.f.append(f[::-1] if flip else f); s.fm.append(m); s.fs.append(smooth)

    # -- boxes
    def box(s, x0, x1, y0, y1, z0, z1, mat, bev=0.0):
        if x1 < x0: x0, x1 = x1, x0
        if y1 < y0: y0, y1 = y1, y0
        if z1 < z0: z0, z1 = z1, z0
        b = min(bev, (x1 - x0) * .45, (y1 - y0) * .45, (z1 - z0) * .45)
        if b <= 1e-5:
            vs = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
            s.add(vs, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], mat); return
        X = (x0, x1); Y = (y0, y1); Z = (z0, z1); vs = []; idx = {}
        for i in (0, 1):
            for j in (0, 1):
                for k in (0, 1):
                    sx = b if i == 0 else -b; sy = b if j == 0 else -b; sz = b if k == 0 else -b
                    idx[(i, j, k)] = len(vs)
                    vs += [(X[i], Y[j] + sy, Z[k] + sz), (X[i] + sx, Y[j], Z[k] + sz), (X[i] + sx, Y[j] + sy, Z[k])]
        c = V(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)); fs = []

        def face(ids):
            p = [V(vs[i]) for i in ids]; n = (p[1] - p[0]).cross(p[2] - p[0])
            fs.append(tuple(ids) if n.dot(p[0] - c) > 0 else tuple(ids[::-1]))
        for a in (0, 1, 2):                                   # main faces
            for side in (0, 1):
                ring = []
                for (p, q) in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    key = [0, 0, 0]; key[a] = side; o = [d for d in (0, 1, 2) if d != a]; key[o[0]] = p; key[o[1]] = q
                    ring.append(idx[tuple(key)] + a)
                face(ring)
        for a in (0, 1, 2):                                   # edge chamfers (edges that run along axis a)
            o = [d for d in (0, 1, 2) if d != a]
            for p in (0, 1):
                for q in (0, 1):
                    k0 = [0, 0, 0]; k1 = [0, 0, 0]; k0[a] = 0; k1[a] = 1; k0[o[0]] = k1[o[0]] = p; k0[o[1]] = k1[o[1]] = q
                    i0 = idx[tuple(k0)]; i1 = idx[tuple(k1)]
                    face([i0 + o[0], i1 + o[0], i1 + o[1], i0 + o[1]])
        for key, i in idx.items(): face([i, i + 1, i + 2])    # corners
        s.add(vs, fs, mat)

    def bar(s, p0, p1, w, h, mat, bev=0.0, up=(0, 0, 1)):
        """A rectangular bar from p0 to p1, w wide and h tall about its axis."""
        p0 = V(p0); p1 = V(p1); d = p1 - p0; L = d.length
        if L < 1e-6: return
        d /= L; u = V(up)
        if abs(d.dot(u)) > .98: u = V((1, 0, 0))
        sx = d.cross(u).normalized(); sz = sx.cross(d).normalized()
        M = Matrix((sx, d, sz)).transposed().to_4x4(); M.translation = p0
        with s.at(M): s.box(-w / 2, w / 2, 0, L, -h / 2, h / 2, mat, bev)

    # -- round things
    def cyl(s, p0, p1, r, mat, seg=12, r1=None, caps=True):
        p0 = V(p0); p1 = V(p1); d = (p1 - p0)
        if d.length < 1e-6: return
        d.normalize(); a = d.orthogonal().normalized(); b = d.cross(a); r1 = r if r1 is None else r1
        ring0 = [p0 + (a * math.cos(t) + b * math.sin(t)) * r for t in (2 * math.pi * i / seg for i in range(seg))]
        ring1 = [p1 + (a * math.cos(t) + b * math.sin(t)) * r1 for t in (2 * math.pi * i / seg for i in range(seg))]
        s.add(ring0 + ring1, [(i, (i + 1) % seg, seg + (i + 1) % seg, seg + i) for i in range(seg)], mat, True)
        if caps:
            s.add(ring0, [tuple(range(seg - 1, -1, -1))], mat); s.add(ring1, [tuple(range(seg))], mat)

    def pipe(s, pts, r, mat, seg=10, bend=None, caps=True, bseg=5):
        """A tube through pts with rounded bends (bend radius defaults to 2.2 r)."""
        P = [V(p) for p in pts]; bend = r * 2.2 if bend is None else bend; path = [P[0]]
        for i in range(1, len(P) - 1):
            a = P[i - 1] - P[i]; b = P[i + 1] - P[i]; la, lb = a.length, b.length
            if la < 1e-6 or lb < 1e-6: continue
            a /= la; b /= lb; ang = a.angle(b)
            if ang > 3.1 or bend <= 0: path.append(P[i]); continue
            t = min(bend / math.tan(ang / 2), la * .49, lb * .49); q0 = P[i] + a * t; q1 = P[i] + b * t
            for k in range(bseg + 1):
                u = k / bseg; path.append(q0 * (1 - u) ** 2 + P[i] * (2 * u * (1 - u)) + q1 * u ** 2)
        path.append(P[-1]); s.sweep(path, r, mat, seg, caps)

    def sweep(s, path, r, mat, seg=10, caps=True):
        path = [V(p) for p in path]; n = len(path); vs = []; t0 = (path[1] - path[0]).normalized(); a = t0.orthogonal().normalized()
        for i, p in enumerate(path):
            t = ((path[min(i + 1, n - 1)] - path[max(i - 1, 0)])).normalized()
            a = (a - t * a.dot(t)); a = a.normalized() if a.length > 1e-6 else t.orthogonal().normalized(); b = t.cross(a)
            rr = r(i / (n - 1)) if callable(r) else r
            vs += [p + (a * math.cos(q) + b * math.sin(q)) * rr for q in (2 * math.pi * k / seg for k in range(seg))]
        fs = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(n - 1) for k in range(seg)]
        s.add(vs, fs, mat, True)
        if caps:
            s.add(vs[:seg], [tuple(range(seg - 1, -1, -1))], mat); s.add(vs[-seg:], [tuple(range(seg))], mat)

    def lathe(s, prof, mat, seg=20, smooth=True):
        """Profile [(r, z), ...] turned about the local Z axis."""
        vs = [(r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), z) for (r, z) in prof for k in range(seg)]
        n = len(prof); fs = [(i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k) for i in range(n - 1) for k in range(seg)]
        s.add(vs, fs, mat, smooth)
        if prof[0][0] > 1e-6: s.add(vs[:seg], [tuple(range(seg - 1, -1, -1))], mat)
        if prof[-1][0] > 1e-6: s.add(vs[-seg:], [tuple(range(seg))], mat)

    def prism(s, poly, a0, a1, mat, axis="X", smooth=False, caps=True):
        """Extrude a 2D polygon along an axis.  axis X: poly is (y, z); Y: (x, z); Z: (x, y).  Counter-clockwise."""
        def p3(p, a):
            return {"X": (a, p[0], p[1]), "Y": (p[0], a, p[1]), "Z": (p[0], p[1], a)}[axis]
        n = len(poly); vs = [p3(p, a0) for p in poly] + [p3(p, a1) for p in poly]
        side = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        c0 = tuple(range(n - 1, -1, -1)); c1 = tuple(range(n, 2 * n))
        if axis == "Y": side = [f[::-1] for f in side]; c0, c1 = c0[::-1], c1[::-1]
        s.add(vs, side, mat, smooth)
        if caps: s.add(vs, [c0, c1], mat)

    def quad(s, a, b, c, d, mat):
        s.add([a, b, c, d], [(0, 1, 2, 3)], mat)

    # -- composite helpers used all over
    def ibeam(s, p0, p1, h, w, mat, t=None):
        t = t or h * .09; p0 = V(p0); p1 = V(p1); d = (p1 - p0); L = d.length; d /= L
        u = V((0, 0, 1)) if abs(d.z) < .95 else V((1, 0, 0)); sx = d.cross(u).normalized(); sz = sx.cross(d).normalized()
        M = Matrix((sx, d, sz)).transposed().to_4x4(); M.translation = p0
        with s.at(M):
            s.box(-w / 2, w / 2, 0, L, h / 2 - t, h / 2, mat); s.box(-w / 2, w / 2, 0, L, -h / 2, -h / 2 + t, mat); s.box(-t / 2, t / 2, 0, L, -h / 2 + t, h / 2 - t, mat)

    def flange(s, p, d, r, mat, t=.03, seg=12, bolts=6):
        p = V(p); d = V(d).normalized(); s.cyl(p - d * t / 2, p + d * t / 2, r, mat, seg)
        a = d.orthogonal().normalized(); b = d.cross(a)
        for k in range(bolts):
            q = p + (a * math.cos(2 * math.pi * k / bolts) + b * math.sin(2 * math.pi * k / bolts)) * r * .82
            s.cyl(q - d * (t / 2 + .012), q + d * (t / 2 + .012), r * .09, mat, 6)

    def insulator(s, p0, p1, r, mat, n=6):
        """A ribbed porcelain post between p0 and p1."""
        p0 = V(p0); p1 = V(p1); d = p1 - p0; L = d.length; prof = [(r * .45, 0)]
        for i in range(n):
            z0 = L * (i + .15) / n; z1 = L * (i + .55) / n; z2 = L * (i + .95) / n
            prof += [(r * .45, z0), (r, z1), (r * .5, z2)]
        prof.append((r * .45, L))
        M = d.to_track_quat("Z", "Y").to_matrix().to_4x4(); M.translation = p0
        with s.at(M): s.lathe(prof, mat, 12)

    # -- finish
    def mesh(s):
        me = bpy.data.meshes.new(s.name); me.from_pydata(s.v, [], s.f)
        for m in s.mats: me.materials.append(MATS[m] if isinstance(m, str) else m)
        me.polygons.foreach_set("material_index", s.fm); me.polygons.foreach_set("use_smooth", s.fs)
        me.update(); return me

    def tris(s):
        return sum(len(f) - 2 for f in s.f)


# ------------------------------------------------------------------ scene helpers
def collection(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    par = parent or bpy.context.scene.collection
    if c.name not in par.children: par.children.link(c)
    return c


def obj(me, coll, loc=(0, 0, 0), rz=0.0, name=None, scale=None, rot=None):
    o = bpy.data.objects.new(name or me.name, me); coll.objects.link(o); o.location = loc
    o.rotation_euler = rot if rot is not None else (0, 0, rz)
    if scale: o.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
    return o


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); MATS.clear()


def stats():
    tri = 0; seen = set(); inst = 0
    for o in bpy.data.objects:
        if o.type != "MESH": continue
        n = sum(len(p.vertices) - 2 for p in o.data.polygons) if o.data.name not in seen else None
        if o.data.name not in seen: seen.add(o.data.name); o.data["tris"] = n
        inst += o.data["tris"]; tri += n or 0
    return dict(objects=len([o for o in bpy.data.objects if o.type == "MESH"]), meshes=len(seen), unique_tris=tri, instanced_tris=inst)


# ------------------------------------------------------------------ materials
def _nt(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); MATS[name] = m
    return m, nt, out


def _o(v):
    """The output socket meant by a node (a Mix node's colour result, otherwise its first) or by (node, output)."""
    if isinstance(v, tuple): return v[0].outputs[v[1]]
    return v.outputs[2] if v.bl_idname == "ShaderNodeMix" else v.outputs[0]


def _is(v):
    return hasattr(v, "outputs") or (isinstance(v, tuple) and len(v) == 2 and hasattr(v[0], "outputs"))


class NT:
    """Tiny node-tree writer: N.n(type, in0=..., prop=...) returns the node; sockets are given as (node, output)."""
    def __init__(s, nt): s.nt = nt

    def n(s, t, out=0, **kw):
        nd = s.nt.nodes.new(t)
        for k, v in list(kw.items()):
            if hasattr(nd, k) and not k.startswith("i_"):
                setattr(nd, k, v); kw.pop(k)
        for k, v in kw.items():
            key = k[2:] if k.startswith("i_") else k
            key = int(key) if key.isdigit() else key.replace("_", " ")
            sock = nd.inputs[key]
            if _is(v): s.nt.links.new(_o(v), sock)
            else: sock.default_value = v
        return nd

    def math(s, op, a, b=None, c=None, clamp=False):
        nd = s.nt.nodes.new("ShaderNodeMath"); nd.operation = op; nd.use_clamp = clamp
        for i, v in enumerate((a, b, c)):
            if v is None: continue
            if _is(v): s.nt.links.new(_o(v), nd.inputs[i])
            else: nd.inputs[i].default_value = v
        return nd

    def mix(s, fac, a, b, blend="MIX"):
        nd = s.nt.nodes.new("ShaderNodeMix"); nd.data_type = "RGBA"; nd.blend_type = blend
        for sock, v in ((nd.inputs[0], fac), (nd.inputs[6], a), (nd.inputs[7], b)):
            if _is(v): s.nt.links.new(_o(v), sock)
            elif isinstance(v, (int, float)): sock.default_value = v if sock.type == "VALUE" else (v, v, v, 1)
            else: sock.default_value = (*v, 1) if len(v) == 3 else v
        return nd

    def ramp(s, fac, stops):
        nd = s.nt.nodes.new("ShaderNodeValToRGB"); e = nd.color_ramp.elements
        while len(e) < len(stops): e.new(.5)
        for el, (p, c) in zip(e, stops):
            el.position = p; el.color = (c, c, c, 1) if isinstance(c, (int, float)) else (*c, 1)
        s.nt.links.new(_o(fac), nd.inputs[0])
        return nd


def surface(name, base, rough=.7, metal=0.0, tint2=None, grime=.5, rust=0.0, scale=1.0, bump=.3, splash=1.0, streak=1.0,
            rust_col=(.23, .08, .03), panel=None):
    """A weathered wall or metal surface.  Reads world position: large blotches of a second tint, grime that runs
    down, a dirty band near the ground, rust in patches, fine bump.  panel=(w, h): joints of a panel or block grid."""
    m, nt, out = _nt(name); N = NT(nt)
    geo = N.n("ShaderNodeNewGeometry"); pos = (geo, "Position")
    big = N.n("ShaderNodeTexNoise", Vector=pos, Scale=.11 * scale, Detail=3.0, Roughness=.6)
    col = N.mix(N.ramp(big, [(.35, 0), (.7, 1)]), base, tint2 or tuple(c * .72 for c in base))
    # grime runs: noise squeezed along Z, stronger under things (uses the big noise to break it up)
    mp = N.n("ShaderNodeMapping", Vector=pos); mp.inputs["Scale"].default_value = (3.0 * scale, 3.0 * scale, .12 * scale)
    run = N.n("ShaderNodeTexNoise", Vector=mp, Scale=1.0, Detail=4.0, Roughness=.65)
    runm = N.ramp(run, [(.42, 0), (.72, 1)])
    col = N.mix(N.math("MULTIPLY", runm, grime * streak), col, tuple(c * .28 for c in base))
    fine = N.n("ShaderNodeTexNoise", Vector=pos, Scale=6.0 * scale, Detail=5.0, Roughness=.7)
    col = N.mix(N.math("MULTIPLY", N.ramp(fine, [(.3, 1), (.75, 0)]), grime * .45), col, tuple(c * .5 for c in base))
    # ground splash: dark and dusty to about 1.2 m
    sep = N.n("ShaderNodeSeparateXYZ", Vector=pos)
    zs = N.math("MULTIPLY", (sep, 2), 1 / 1.4, clamp=True)
    low = N.math("MULTIPLY", N.ramp(zs, [(0.0, 1), (1.0, 0)]), splash)
    col = N.mix(N.math("MULTIPLY", low, .6), col, (.05, .04, .03))
    rgh = N.math("ADD", rough, N.math("MULTIPLY", runm, .15))
    if rust > 0:
        rn = N.n("ShaderNodeTexNoise", Vector=pos, Scale=.9 * scale, Detail=6.0, Roughness=.7)
        rm = N.ramp(rn, [(1 - rust * .62, 0), (1 - rust * .62 + .08, 1)])
        col = N.mix(rm, col, rust_col); metal_s = N.math("MULTIPLY", N.math("SUBTRACT", 1.0, rm), metal); rgh = N.mix(rm, rgh, .85)
    else:
        metal_s = metal
    b = N.n("ShaderNodeBsdfPrincipled")
    nt.links.new(col.outputs[2], b.inputs["Base Color"])
    for sock, v in (("Roughness", rgh), ("Metallic", metal_s)):
        if _is(v): nt.links.new(_o(v), b.inputs[sock])
        else: b.inputs[sock].default_value = v
    h = fine
    if panel:
        uv = N.n("ShaderNodeCombineXYZ", X=N.math("ADD", (sep, 0), (sep, 1)), Y=(sep, 2))
        br = N.n("ShaderNodeTexBrick", Vector=uv, Scale=1.0)
        br.inputs["Brick Width"].default_value = panel[0]; br.inputs["Row Height"].default_value = panel[1]
        br.inputs["Mortar Size"].default_value = .012; br.offset = .5
        h = N.math("SUBTRACT", N.math("MULTIPLY", fine, .25), N.math("MULTIPLY", (br, "Fac"), 1.0))
        nt.links.new(N.mix((br, "Fac"), col, tuple(c * .35 for c in base)).outputs[2], b.inputs["Base Color"])
    bp = N.n("ShaderNodeBump", Height=h, Strength=bump, Distance=.02)
    nt.links.new(bp.outputs[0], b.inputs["Normal"]); nt.links.new(b.outputs[0], out.inputs[0])
    return m


def window_glass(name, lit=.22, warm=(1.0, .5, .16), pale=(1.0, .78, .45), strength=14.0, seed=0.0):
    """Dark dirty glass; a share of the objects that carry it are lit from inside (decided per object)."""
    m, nt, out = _nt(name); N = NT(nt)
    oi = N.n("ShaderNodeObjectInfo"); geo = N.n("ShaderNodeNewGeometry")
    wn = N.n("ShaderNodeTexWhiteNoise", noise_dimensions="1D", W=N.math("ADD", (oi, "Random"), seed))
    on = N.math("LESS_THAN", (wn, "Value"), lit)
    wn2 = N.n("ShaderNodeTexWhiteNoise", noise_dimensions="1D", W=N.math("ADD", (oi, "Random"), seed + 3.3))
    colr = N.mix((wn2, "Value"), warm, pale)
    dirt = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=1.3, Detail=5.0, Roughness=.7)
    lev = N.math("MULTIPLY", N.math("MULTIPLY", on, strength), N.math("ADD", .35, N.math("MULTIPLY", dirt, 1.1)))
    lev = N.math("MULTIPLY", lev, N.math("ADD", .4, N.math("MULTIPLY", (wn2, "Value"), 1.2)))
    b = N.n("ShaderNodeBsdfPrincipled", Roughness=N.ramp(dirt, [(.3, .08), (.75, .55)]), Emission_Strength=lev)
    b.inputs["Base Color"].default_value = (.02, .025, .025, 1)
    nt.links.new(colr.outputs[2], b.inputs["Emission Color"]); nt.links.new(b.outputs[0], out.inputs[0])
    return m


def emitter(name, col, strength):
    m, nt, out = _nt(name); N = NT(nt)
    e = N.n("ShaderNodeEmission", Strength=strength); e.inputs[0].default_value = (*col, 1)
    nt.links.new(e.outputs[0], out.inputs[0]); return m


def plain(name, col, rough=.6, metal=0.0):
    m, nt, out = _nt(name); N = NT(nt)
    b = N.n("ShaderNodeBsdfPrincipled", Roughness=rough, Metallic=metal); b.inputs["Base Color"].default_value = (*col, 1)
    nt.links.new(b.outputs[0], out.inputs[0]); return m


def water(name, col=(.02, .018, .014), rough=.015, ripple=.02, scale=3.0):
    m, nt, out = _nt(name); N = NT(nt)
    geo = N.n("ShaderNodeNewGeometry")
    n1 = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=scale, Detail=3.0, Roughness=.55)
    bp = N.n("ShaderNodeBump", Height=n1, Strength=ripple, Distance=.02)
    b = N.n("ShaderNodeBsdfPrincipled", Roughness=rough, Normal=bp); b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["IOR"].default_value = 1.33
    nt.links.new(b.outputs[0], out.inputs[0]); return m


def road(name, base=(.007, .01, .016), dust=(.06, .055, .05)):
    """Wet asphalt.  What the camera sees at a low angle is mostly reflection, so the picture is made by roughness.
    Most of it is rough and stays dark; in streaks along the street (Y), where tyres run and water lies, it is slick
    and takes the sky as a pale sheen and lamps as long smears.  The asphalt is near black and blue-grey, patched in
    another mix, with drag marks and hairline cracks; a little of it has dried pale.  Where the mesh's "mud"
    attribute is 1 there is dirt washed against the kerbs."""
    m, nt, out = _nt(name); N = NT(nt)
    geo = N.n("ShaderNodeNewGeometry"); pos = (geo, "Position")

    def stretched(sx, sy, detail=5.0, rough=.7):
        mp = N.n("ShaderNodeMapping", Vector=pos); mp.inputs["Scale"].default_value = (sx, sy, 1.0)
        return N.n("ShaderNodeTexNoise", Vector=mp, Scale=1.0, Detail=detail, Roughness=rough)
    big = N.n("ShaderNodeTexNoise", Vector=pos, Scale=.3, Detail=6.0, Roughness=.7)
    trk = stretched(1.8, .06)                                                               # tyre lanes: half a metre wide, tens of metres long
    scr = stretched(11.0, .4)                                                               # drag marks: a hand wide, metres long
    hair = stretched(46.0, 1.6, 3.0)                                                        # scratches
    fine = N.n("ShaderNodeTexNoise", Vector=pos, Scale=55.0, Detail=4.0, Roughness=.75)     # aggregate
    med = N.n("ShaderNodeTexNoise", Vector=pos, Scale=1.4, Detail=5.0, Roughness=.65)       # patches
    vor = N.n("ShaderNodeTexVoronoi", Vector=pos, Scale=2.6, feature="DISTANCE_TO_EDGE")
    crack = N.math("MULTIPLY", N.ramp((vor, "Distance"), [(0.0, 1), (.006, 0)]), N.ramp(med, [(.5, 0), (.6, 1)]))     # hairline cracks, in some patches only
    at = N.n("ShaderNodeAttribute", attribute_name="mud")
    w = N.math("ADD", N.math("ADD", N.math("MULTIPLY", big, .4), N.math("MULTIPLY", med, .35)), N.math("MULTIPLY", trk, .25))
    slick = N.ramp(w, [(.44, 0), (.5, 1)])                                                 # where water stands: most of it, in blotches drawn out along the street
    dry = N.ramp(N.math("ADD", N.math("ADD", N.math("MULTIPLY", hair, .45), N.math("MULTIPLY", med, .55)), N.math("MULTIPLY", (at, "Fac"), .5)), [(.66, 0), (.74, 1)])
    col = N.mix(N.ramp(fine, [(.3, 0), (.8, 1)]), tuple(c * .55 for c in base), tuple(c * 1.9 for c in base))
    col = N.mix(N.ramp(med, [(.42, 0), (.5, .6)]), col, (.028, .024, .022))                 # patches of an older, browner mix
    col = N.mix(N.math("MULTIPLY", N.ramp(hair, [(.5, 0), (.68, 1)]), .6), col, (.003, .003, .004))       # drag marks, darker
    col = N.mix(N.math("MULTIPLY", dry, .2), col, dust)                                     # wet: hardly any of it has dried pale
    col = N.mix(crack, col, (.003, .003, .003))
    col = N.mix(N.math("MULTIPLY", slick, .6), col, (.002, .003, .004))                     # under water the asphalt is darker still
    # (fifth pass: the ground should be wet.  Wet all over: glossy between the puddles too, so the
    # road mirrors the walls, the spinners and their lamps; the relief breaks the mirror up into smears.)
    # (The first try at this was glossy all over, .14 to .28: a pale sheen with no mirror image in it.  The frame's road
    # has mirror images: the spinners dark, their lamps as long orange smears.  So the water is a mirror, .012 to
    # .045, and what stands out of it is rough and dark.)
    rgh = N.mix(slick, N.ramp(fine, [(.2, .32), (.8, .5)]), N.ramp(hair, [(.3, .012), (.8, .045)]))
    rgh = N.mix(N.math("MULTIPLY", dry, .3), rgh, .6)
    hgt = N.math("SUBTRACT", N.math("ADD", N.math("MULTIPLY", fine, .5), N.math("MULTIPLY", hair, .4)), N.math("MULTIPLY", crack, 1.0))
    bp = N.n("ShaderNodeBump", Height=hgt, Strength=N.math("SUBTRACT", .9, N.math("MULTIPLY", slick, .86)), Distance=.01)
    b = N.n("ShaderNodeBsdfPrincipled", Normal=bp)
    nt.links.new(col.outputs[2], b.inputs["Base Color"]); nt.links.new(rgh.outputs[2], b.inputs["Roughness"])
    nt.links.new(b.outputs[0], out.inputs[0]); return m


def haze(name, density, col=(1, .78, .5), aniso=.6, emission=0.0, ecol=(1, .6, .3)):
    m, nt, out = _nt(name); N = NT(nt)
    v = N.n("ShaderNodeVolumePrincipled", Density=density, Anisotropy=aniso)
    v.inputs["Color"].default_value = (*col, 1); v.inputs["Emission Strength"].default_value = emission; v.inputs["Emission Color"].default_value = (*ecol, 1)
    nt.links.new(v.outputs[0], out.inputs["Volume"]); return m


# ------------------------------------------------------------------ cables
def catenary(a, b, sag, n=14):
    a = V(a); b = V(b)
    return [a.lerp(b, i / n) + V((0, 0, -sag * 4 * (i / n) * (1 - i / n))) for i in range(n + 1)]
