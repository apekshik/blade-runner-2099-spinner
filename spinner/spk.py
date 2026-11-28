# spk.py: part builders for the spinner, on top of the hard-surface kit (hardsurface/.../_common/hs.py).
# hs.py gives boxes, cylinders, lathes, prisms and ring plates.  This adds what a faceted vehicle needs:
# lofts through free 3D stations, panels with window openings mapped onto a folded body side, slabs,
# bent tubes, filleted outlines, and a finish step that bevels every part, mirrors the symmetric ones
# and joins them into one object per moving group.
#
# Build axes: +X forward, +Y left, +Z up, metres, ground at z = 0.  finish() turns the car to face -Y.
import bpy, bmesh, math, os, sys
from mathutils import Vector, Matrix
from contextlib import contextmanager

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "hardsurface", "dugout_blender", "props_hand", "_common")]   # hs.py: beside this file in the standalone repository, in hardsurface/ inside AnyMachine
import hs  # noqa: E402

V = Vector


def fillet(pts, r, seg=4, closed=True):
    """Round the corners of a polyline (2D or 3D).  r: one radius or one per point (0 keeps a corner sharp)."""
    out = []; n = len(pts)
    for i in range(n):
        p = V(pts[i]); rr = r[i] if isinstance(r, (list, tuple)) else r
        if (not closed and i in (0, n - 1)) or rr <= 0:
            out.append(p); continue
        a = V(pts[i - 1]) - p; b = V(pts[(i + 1) % n]) - p; la, lb = a.length, b.length
        if la < 1e-9 or lb < 1e-9: out.append(p); continue
        a /= la; b /= lb; ang = a.angle(b)
        if ang > 3.05: out.append(p); continue
        t = min(rr / math.tan(ang / 2), la * 0.48, lb * 0.48)
        p0, p1 = p + a * t, p + b * t
        for k in range(seg + 1):
            u = k / seg; out.append(p0 * (1 - u) ** 2 + p * (2 * u * (1 - u)) + p1 * u ** 2)
    return out


def inset(pts, d):
    """Offset a 2D polygon inwards by d (works for convex and mildly concave outlines)."""
    n = len(pts); P = [V((p[0], p[1])) for p in pts]
    area = sum(P[i].x * P[(i + 1) % n].y - P[(i + 1) % n].x * P[i].y for i in range(n))
    sgn = 1 if area > 0 else -1; out = []
    for i in range(n):
        a, p, b = P[i - 1], P[i], P[(i + 1) % n]
        e0 = (p - a).normalized(); e1 = (b - p).normalized()
        n0 = V((-e0.y, e0.x)) * sgn; n1 = V((-e1.y, e1.x)) * sgn
        m = (n0 + n1); k = m.length
        if k < 1e-6: out.append(p + n0 * d); continue
        m /= k; out.append(p + m * (d / max(0.3, m.dot(n0))))
    return out


def plane(O, eu, ev, out=None):
    """Mapper (u, v, depth) -> point on the plane through O spanned by unit eu, ev; depth goes inwards."""
    O, eu, ev = V(O), V(eu).normalized(), V(ev).normalized(); n = eu.cross(ev).normalized()
    if out is not None and n.dot(V(out)) < 0: n = -n
    f = lambda u, v, d=0.0: O + eu * u + ev * v - n * d
    f.n = n; f.O = O; f.eu = eu; f.ev = ev
    return f


class Kit(hs.Build):
    def __init__(s, name):
        super().__init__(name); s.grp = "body"; s.sym = False; s.bev = 0.004; s.parts = []; s.pivots = {}

    def _obj(s, bm, name, mat, detail=False, xf=None):
        o = super()._obj(bm, name, mat, detail, xf)
        o["grp"] = s.grp; o["sym"] = s.sym; o["bev"] = s.bev; s.parts.append(o)
        o["cabin"] = getattr(s, "cabin", 0)          # 1 for everything interior.py builds: the cabin wear (wear_cabin.py) reaches only these
        return o

    @contextmanager
    def g(s, grp=None, sym=None, bev=None):
        old = (s.grp, s.sym, s.bev)
        if grp is not None: s.grp = grp
        if sym is not None: s.sym = sym
        if bev is not None: s.bev = bev
        try: yield s
        finally: s.grp, s.sym, s.bev = old

    # ------------------------------------------------------------------ raw
    def mesh(s, name, verts, faces, mat="paint"):
        bm = bmesh.new(); vs = [bm.verts.new(V(v)) for v in verts]
        for f in faces: bm.faces.new([vs[i] for i in f])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return s._obj(bm, name, mat)

    def loft(s, name, secs, mat="paint", closed=True, caps=(False, False), tri=False):
        """Faces between consecutive sections (lists of 3D points, equal count)."""
        bm = bmesh.new(); rings = [[bm.verts.new(V(p)) for p in sec] for sec in secs]; n = len(secs[0])
        for a, b in zip(rings, rings[1:]):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                try: bm.faces.new((a[i], a[j], b[j], b[i]))
                except ValueError: pass
        if caps[0]: bm.faces.new(rings[0])
        if caps[1]: bm.faces.new(list(reversed(rings[-1])))
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
        if tri:
            bad = [f for f in bm.faces if len(f.verts) == 4 and _warp(f) > 0.012]
            if bad: bmesh.ops.triangulate(bm, faces=bad, quad_method="BEAUTY")
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        return s._obj(bm, name, mat)

    def ext(s, name, outline, axis, t0, t1, mat="paint", fn=None):
        """A 2D outline extruded along an axis.  axis 'y': outline is (x, z).  'x': (y, z).  'z': (x, y)."""
        def P(p, t):
            if axis == "y": return V((p[0], t, p[1]))
            if axis == "x": return V((t, p[0], p[1]))
            return V((p[0], p[1], t))
        a = [P(p, t0) for p in outline]; b = [P(p, t1) for p in outline]
        if fn: a = [fn(q) for q in a]; b = [fn(q) for q in b]
        return s.loft(name, [a, b], mat, closed=True, caps=(True, True))

    def slab(s, name, pts, thick, mat="paint", out=None):
        """A flat polygon of 3D points given thickness, grown inwards (away from `out`)."""
        pts = [V(p) for p in pts]; c = sum(pts, V((0, 0, 0))) / len(pts)
        n = V((0, 0, 0))
        for i in range(len(pts)): n += (pts[i] - c).cross(pts[(i + 1) % len(pts)] - c)
        n.normalize()
        if out is not None and n.dot(V(out)) < 0: n = -n
        return s.loft(name, [pts, [p - n * thick for p in pts]], mat, closed=True, caps=(True, True))

    def panel(s, name, outer, holes, fn, thick, mat="paint", folds=()):
        """A sheet with openings.  outer / holes are 2D outlines; fn(u, v, depth) puts them in space;
        folds are 2D lines (point, normal) where the sheet bends, so an edge is cut there first."""
        bm = bmesh.new(); ed = []
        for lp in [outer] + list(holes):
            vs = [bm.verts.new((p[0], p[1], 0)) for p in lp]
            ed += [bm.edges.new((vs[i], vs[(i + 1) % len(vs)])) for i in range(len(vs))]
        bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=ed)
        for co, no in folds:
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                   plane_co=(co[0], co[1], 0), plane_no=(no[0], no[1], 0))
        for f in bm.faces:
            f.normal_update()
            if f.normal.z < 0: f.normal_flip()
        top = bm.faces[:]; uv = {v: (v.co.x, v.co.y) for v in bm.verts}
        if thick > 0:
            rim = [e for e in bm.edges if len(e.link_faces) == 1]
            back = {v: bm.verts.new(fn(u, w, thick)) for v, (u, w) in uv.items()}
            for f in top: bm.faces.new([back[v] for v in reversed(f.verts)])
            for e in rim:
                a, b = e.verts; bm.faces.new((a, b, back[b], back[a]))
        for v, (u, w) in uv.items(): v.co = fn(u, w, 0.0)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        bmesh.ops.dissolve_limit(bm, angle_limit=0.002, verts=bm.verts[:], edges=bm.edges[:], delimit={"NORMAL"})
        return s._obj(bm, name, mat)

    def obox(s, name, c, size, mat="paint", rot=(0, 0, 0), bev=0.0, seg=1, skip=""):
        """A box of `size` centred at c, turned by Euler rot (radians, XYZ)."""
        from mathutils import Euler
        M = Matrix.Translation(V(c)) @ Euler(rot, "XYZ").to_matrix().to_4x4()
        h = V(size) / 2
        return s.box(name, -h, h, mat=mat, bev=bev, seg=seg, skip=skip, xf=M)

    def tube(s, name, pts, r, n=8, mat="steel", caps=True, bend=0.0, seg=4):
        """A round bar along a polyline; bend > 0 rounds the corners."""
        pts = [V(p) for p in pts]
        if bend > 0: pts = fillet(pts, bend, seg, closed=False)
        bm = bmesh.new(); rings = []; t = (pts[1] - pts[0]).normalized(); ex = t.orthogonal().normalized()
        for i, p in enumerate(pts):
            if i == 0: t = (pts[1] - pts[0]).normalized()
            elif i == len(pts) - 1: t = (pts[-1] - pts[-2]).normalized()
            else:
                t = ((pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized())
                t = t.normalized() if t.length > 1e-6 else (pts[i + 1] - pts[i]).normalized()
            ex = ex - t * ex.dot(t)
            ex = ex.normalized() if ex.length > 1e-6 else t.orthogonal().normalized()
            ey = t.cross(ex)
            rings.append([bm.verts.new(p + (ex * math.cos(2 * math.pi * k / n) + ey * math.sin(2 * math.pi * k / n)) * r) for k in range(n)])
        for a, b in zip(rings, rings[1:]):
            for k in range(n):
                j = (k + 1) % n; bm.faces.new((a[k], a[j], b[j], b[k]))
        if caps:
            bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1
        return o

    def rcyl(s, name, p0, p1, r, n=24, mat="steel", bev=0.0, r1=None):
        """A smooth-shaded cylinder (hs.cyl with enough sides, marked smooth)."""
        o = s.cyl(name, p0, p1, r, n=n, mat=mat, r1=r1, bev=bev); o["smooth"] = 1; o["bev"] = 0.0
        return o

    # ------------------------------------------------------------------ assemble
    def finish(s, pivots=None, bevel=True, orient=None):
        """Mirror, bevel, join per group, shade.  Returns {group: object}."""
        # mirror the symmetric parts to the right-hand side
        for o in list(s.parts):
            if not o.get("sym"): continue
            c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c)
            c.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); c.data.flip_normals()
            g = o["grp"]
            if g.endswith("_L"): c["grp"] = g[:-2] + "_R"
            elif "_L_" in g: c["grp"] = g.replace("_L_", "_R_")
            elif g.endswith("_FL"): c["grp"] = g[:-2] + "FR"
            c["sym"] = 0; c.name = o.name + ".R"; s.parts.append(c)
        groups = {}
        for o in s.parts:
            w = o.get("bev", 0.0)
            if o.get("smooth"):
                for p in o.data.polygons: p.use_smooth = True
                o.data.set_sharp_from_angle(angle=math.radians(o.get("sharp", 40)))
            elif bevel and w > 0:
                m = o.modifiers.new("bev", "BEVEL"); m.width = w; m.segments = 3 if w >= .008 else 2; m.limit_method = "ANGLE"
                m.angle_limit = math.radians(28); m.harden_normals = False; m.miter_outer = "MITER_ARC"
                with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                    bpy.ops.object.modifier_apply(modifier=m.name)
                for p in o.data.polygons: p.use_smooth = True
                o.data.set_sharp_from_angle(angle=math.radians(50))
            else:
                for p in o.data.polygons: p.use_smooth = True
                o.data.set_sharp_from_angle(angle=math.radians(40))
            at = o.data.attributes.new("cabin", "FLOAT", "POINT"); at.data.foreach_set("value", [float(o.get("cabin", 0))] * len(o.data.vertices))
            groups.setdefault(o["grp"], []).append(o)
        out = {}
        R = Matrix.Rotation(-math.pi / 2, 4, "Z")
        for g, objs in groups.items():
            o = hs._join(objs, g)
            m = o.modifiers.new("wn", "WEIGHTED_NORMAL"); m.keep_sharp = True; m.weight = 60; m.mode = "FACE_AREA"
            with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
                bpy.ops.object.modifier_apply(modifier=m.name)
            o.data.transform(R)
            piv = (pivots or {}).get(g)
            if piv is not None:
                p = R @ V(piv); o.data.transform(Matrix.Translation(-p)); o.location = p
            ori = (orient or {}).get(g)
            if ori is not None:      # rest rotation that points the object's local X along a tilted hinge
                from mathutils import Euler
                o.data.transform(Euler(ori, "XYZ").to_matrix().to_4x4().inverted()); o.rotation_euler = ori
            out[g] = o
        return out


def _warp(f):
    a, b, c, d = [v.co for v in f.verts]
    n = (b - a).cross(c - a)
    if n.length < 1e-9: return 0
    return abs(n.normalized().dot(d - a))


# ---------------------------------------------------------------------- added: arrays, mirror copies, boolean cuts
def _multi(s, name, items, mat="paint"):
    """Many boxes in one mesh.  items: (matrix, half_size) or (min, max)."""
    bm = bmesh.new()
    for it in items:
        if isinstance(it[0], Matrix): M, h = it[0], V(it[1])
        else:
            mn, mx = V(it[0]), V(it[1]); M = Matrix.Translation((mn + mx) / 2); h = (mx - mn) / 2
        r = bmesh.ops.create_cube(bm, size=1.0)
        for v in r["verts"]: v.co = M @ V((v.co.x * 2 * h.x, v.co.y * 2 * h.y, v.co.z * 2 * h.z))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return s._obj(bm, name, mat)


def _mir(s, o):
    c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c)
    c.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); c.data.flip_normals()
    for k in ("grp", "sym", "bev", "smooth"):
        if k in o: c[k] = o[k]
    s.parts.append(c); return c


def _cut(s, target, cutters, mat=None):
    """Boolean difference.  Faces made by the cut take the cutter's material."""
    if not isinstance(cutters, (list, tuple)): cutters = [cutters]
    for c in cutters:
        if mat:
            c.data.materials.clear(); c.data.materials.append(s.mat(mat))
        m = target.modifiers.new("cut", "BOOLEAN"); m.operation = "DIFFERENCE"; m.solver = "EXACT"; m.object = c
        try: m.material_mode = "TRANSFER"
        except Exception: pass
        with bpy.context.temp_override(object=target, active_object=target, selected_objects=[target]):
            bpy.ops.object.modifier_apply(modifier=m.name)
    for c in cutters:
        if c in s.parts: s.parts.remove(c)
        if c in s.lo: s.lo.remove(c)
        bpy.data.objects.remove(c)
    return target


def _fixn(s, o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); bm.to_mesh(o.data); bm.free()
    return o


def _tf(s, o, M):
    o.data.transform(M); return o


Kit.multi = _multi; Kit.mir = _mir; Kit.cut = _cut; Kit.fixn = _fixn; Kit.tf = _tf


def _bevnow(s, o, w=None, seg=2):
    """Bevel a part now (before boolean cuts, so the cuts stay crisp); finish() then leaves it alone."""
    w = o.get("bev", 0.0) if w is None else w
    if w > 0:
        m = o.modifiers.new("bev", "BEVEL"); m.width = w; m.segments = seg; m.limit_method = "ANGLE"
        m.angle_limit = math.radians(28); m.miter_outer = "MITER_ARC"
        with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
            bpy.ops.object.modifier_apply(modifier=m.name)
    o["bev"] = 0.0
    return o


Kit.bevnow = _bevnow


def _quad_uv(s, name, pts, uv, mat="screens"):
    """One quad (corners bottom-left, bottom-right, top-right, top-left) with UVs from an atlas rectangle (u0, v0, u1, v1)."""
    bm = bmesh.new(); vs = [bm.verts.new(V(p)) for p in pts]; f = bm.faces.new(vs)
    L = bm.loops.layers.uv.new("atlas"); u0, v0, u1, v1 = uv
    for lp, c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))): lp[L].uv = c
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["flat"] = 1
    if s.grp in ("interior", "seats", "cabin_fit"): o["grp"] = "screens"      # cabin displays stay their own mesh, on the atlas, so they stay sharp and can be swapped
    if mat == "lights": o["grp"] = "lights"           # so do the lamps: one mesh, one emissive material, one brightness
    return o


def _ribbed(s, name, path, width, n_ribs, rib_h, thick, yc, mat="leather", edge=0.02):
    """A pleated cushion: a strip `width` wide following a side profile (x, z) at y = yc, pleats running along it."""
    path = [V((p[0], p[1])) for p in path]; secs = []; m = n_ribs * 6
    for i, p in enumerate(path):
        t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized(); n = V((t.y, -t.x))
        top = []
        for j in range(m + 1):
            u = j / m; yy = (u - .5) * width
            h = rib_h * abs(math.sin(math.pi * n_ribs * u)) ** 0.55
            e = min(u, 1 - u) * width; h *= min(1.0, e / edge) ; drop = thick * 0.5 * (1 - min(1.0, e / edge)) ** 2
            q = p + n * (h - drop); top.append(V((q.x, yc + yy, q.y)))
        qb = p - n * thick
        secs.append(top + [V((qb.x, yc + width / 2, qb.y)), V((qb.x, yc - width / 2, qb.y))])
    o = s.loft(name, secs, mat, closed=True, caps=(True, True)); o["smooth"] = 1; o["bev"] = 0.0
    return o


Kit.quad_uv = _quad_uv; Kit.ribbed = _ribbed


# ---------------------------------------------------------------------- added: what fittings need
# Lathes about any axis, sections swept along a path, fluted and knurled cylinders, and real fasteners (hex, socket
# cap, cross-recess pan and flat heads) as one mesh per call.  K.at(M) builds everything inside it in the frame M.
TAU = 2 * math.pi


def axes(ax, up=None):
    """Right-handed frame (ex, ey, az) with az along ax and ex as near `up` as it can be."""
    az = V(ax).normalized(); ex = None
    if up is not None:
        u = V(up); ex = u - az * u.dot(az)
        if ex.length < 1e-6: ex = None
    if ex is None: ex = az.orthogonal()
    ex = ex.normalized(); return ex, az.cross(ex), az


def frame(p, z=(0, 0, 1), x=None):
    """Matrix of a frame at p whose local z is `z` and whose local x is as near `x` as it can be."""
    ex, ey, ez = axes(z, x); M = Matrix.Identity(4)
    for i, c in enumerate((ex, ey, ez, V(p))):
        for k in range(3): M[k][i] = c[k]
    return M


def rrect(w, h, r, seg=3):
    """Rounded rectangle outline, counter-clockwise, centred."""
    return fillet([(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], r, seg)


def oval(w, h, n=16):
    return [V((w / 2 * math.cos(TAU * i / n), h / 2 * math.sin(TAU * i / n))) for i in range(n)]


@contextmanager
def _at(s, M):
    old = getattr(s, "xf", None); s.xf = (old @ M) if old is not None else M
    try: yield s
    finally: s.xf = old


def _lathe_ax(s, name, prof, p0=(0, 0, 0), ax=(0, 0, 1), n=24, mat="steel", up=None):
    """Profile [(r, t), ...] spun round the axis `ax` through p0, t measured along it.  Chamfer the profile yourself."""
    p0 = V(p0); ex, ey, az = axes(ax, up); bm = bmesh.new(); rings = []
    for r, t in prof:
        if r <= 1e-6: rings.append([bm.verts.new(p0 + az * t)])
        else: rings.append([bm.verts.new(p0 + az * t + (ex * math.cos(TAU * i / n) + ey * math.sin(TAU * i / n)) * r) for i in range(n)])
    for a, b in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1 and len(b) == 1: continue
            if len(a) == 1: bm.faces.new((a[0], b[i], b[j]))
            elif len(b) == 1: bm.faces.new((a[i], a[j], b[0]))
            else: bm.faces.new((a[i], a[j], b[j], b[i]))
    if len(rings[0]) > 1: bm.faces.new(list(reversed(rings[0])))
    if len(rings[-1]) > 1: bm.faces.new(rings[-1])
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1
    return o


def _flute(s, name, p0, p1, r, n=24, mat="dark", depth=.0012, r1=None):
    """A cylinder with n straight flutes along it (knob grips, foot rollers)."""
    p0, p1 = V(p0), V(p1); ex, ey, az = axes(p1 - p0); r1 = r if r1 is None else r1; bm = bmesh.new()

    def ring(p, rr):
        out = []
        for i in range(n):
            for k, d in ((0.0, 0.0), (.46, 0.0), (.60, depth), (.86, depth)):
                a = TAU * (i + k) / n; out.append(bm.verts.new(p + (ex * math.cos(a) + ey * math.sin(a)) * (rr - d)))
        return out
    a, b = ring(p0, r), ring(p1, r1); m = len(a)
    for i in range(m): bm.faces.new((a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]))
    bm.faces.new(list(reversed(a))); bm.faces.new(b)
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1
    return o


def _knurl(s, name, p0, p1, r, n=28, mat="steel", depth=.0009):
    """A diamond-knurled cylinder: a staggered grid of small pyramids, depth proud of the root."""
    p0, p1 = V(p0), V(p1); L = (p1 - p0).length; ex, ey, az = axes(p1 - p0); m = max(1, round(L / (TAU * r / n))); bm = bmesh.new()
    rings = [[bm.verts.new(p0 + az * (L * j / m) + (ex * math.cos(TAU * (i + .5 * (j % 2)) / n) + ey * math.sin(TAU * (i + .5 * (j % 2)) / n)) * (r - depth)) for i in range(n)] for j in range(m + 1)]
    side = []
    for a, b in zip(rings, rings[1:]):
        for i in range(n): side.append(bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.poke(bm, faces=side, offset=depth)
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1; o["sharp"] = 10        # every facet of the knurl stays crisp
    return o


def _sweep(s, name, path, sec, mat="steel", bend=0.0, seg=5, up=(0, 0, 1), scale=None, closed=False):
    """A closed 2D section (a, b) carried along a path: a runs along `up` (kept square to the path), b across it."""
    pts = [V(p) for p in path]
    if bend > 0: pts = fillet(pts, bend, seg, closed=closed)
    n = len(pts); m = len(sec); bm = bmesh.new(); rings = []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        ex, ey, _ = axes(t, up); k = scale(i / max(1, n - 1)) if scale else 1.0
        rings.append([bm.verts.new(p + (ex * q[0] + ey * q[1]) * k) for q in sec])
    for a, b in zip(rings, rings[1:] + ([rings[0]] if closed else [])):
        for i in range(m): bm.faces.new((a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]))
    if not closed:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1
    return o


def _screws(s, name, items, kind="pan", r=.004, mat="zinc", h=None, washer=True):
    """Fasteners in one mesh.  items: (point on the surface, outward normal[, turn]).  kind: hex (bolt head on a washer),
    socket (cap screw with a hex recess), pan and flat (cross-recess heads), dome (rivet).  r is the head radius."""
    bm = bmesh.new(); s.fasteners = getattr(s, "fasteners", {}); k_ = s.grp + (" (each side)" if s.sym else "")
    s.fasteners[k_] = s.fasteners.get(k_, 0) + len(items)          # counted per group, printed by the build

    def poly(m, rad, z, ph=0.0):
        return [(rad * math.cos(TAU * (i + ph) / m), rad * math.sin(TAU * (i + ph) / m), z) for i in range(m)]
    for it in items:
        p, nz = V(it[0]), V(it[1]).normalized(); sp = it[2] if len(it) > 2 else s.rng.random() * TAU
        ex, ey, _ = axes(nz); ex, ey = ex * math.cos(sp) + ey * math.sin(sp), ey * math.cos(sp) - ex * math.sin(sp)
        R = lambda pts: [bm.verts.new(p + ex * a + ey * b + nz * c) for a, b, c in pts]

        def skin(rs):
            for a, b in zip(rs, rs[1:]):
                m = len(a)
                for i in range(m): bm.faces.new((a[i], a[(i + 1) % m], b[(i + 1) % m], b[i]))
            bm.faces.new(rs[-1])
        if kind == "hex":
            hh = h or r * .7; z0 = -.0004
            if washer:
                skin([R(poly(14, r * 1.5, -.0004)), R(poly(14, r * 1.5, r * .16)), R(poly(14, r * 1.38, r * .2))]); z0 = r * .2
            skin([R(poly(6, r, z0)), R(poly(6, r, z0 + hh * .8)), R(poly(6, r * .84, z0 + hh))])
        elif kind == "socket":
            hh = h or r * 1.1; rh = r * .58; c30 = math.cos(math.pi / 6)
            hx = lambda z, k=1.0: [(q[0] * (1.0 if i % 2 == 0 else c30), q[1] * (1.0 if i % 2 == 0 else c30), z) for i, q in enumerate(poly(12, rh * k, z))]
            skin([R(poly(12, r, -.0004)), R(poly(12, r, hh * .86)), R(poly(12, r * .9, hh)), R(hx(hh)), R(hx(hh * .4, .92))])
        elif kind in ("pan", "flat"):
            hh = h or (r * .55 if kind == "pan" else .0008); a_, L_ = r * .09, r * .46

            def cross(z, k=1.0):
                a, L = a_ * k, L_ * k
                return [(L, -a, z), (L, a, z), (a, a, z), (a, L, z), (-a, L, z), (-a, a, z), (-L, a, z), (-L, -a, z), (-a, -a, z), (-a, -L, z), (a, -L, z), (a, -a, z)]
            if kind == "pan": rs = [R(poly(12, r, -.0004, -.5)), R(poly(12, r, hh * .35, -.5)), R(poly(12, r * .8, hh * .82, -.5)), R(poly(12, r * .56, hh, -.5))]
            else: rs = [R(poly(12, r, -.0004, -.5)), R(poly(12, r * .97, hh, -.5)), R(poly(12, r * .56, hh, -.5))]
            skin(rs + [R(cross(hh)), R(cross(hh * .35, .75))])
        else:
            skin([R(poly(10, r, -.0004)), R(poly(10, r * .93, r * .28)), R(poly(10, r * .66, r * .5)), R(poly(10, r * .3, r * .58))])
    o = s._obj(bm, name, mat); o["bev"] = 0.0; o["smooth"] = 1
    return o


Kit.at = _at; Kit.lathe_ax = _lathe_ax; Kit.flute = _flute; Kit.knurl = _knurl; Kit.sweep = _sweep; Kit.screws = _screws
