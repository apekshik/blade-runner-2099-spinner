# megastructures.py: builders for the sets that are seen from far off: the scaffolded process towers of ref_10 and
# the slab towers of ref_12.  Built for those distances: silhouette, structure and the pattern of lights.  A lattice
# member is a plain bar, a lamp is a small faceted ball; nothing here is meant to be walked up to.
import math, random
from mathutils import Vector as V, Matrix
import envkit as K
from envkit import Part


class Lights:
    """Collects lamp positions for a set and turns them into one mesh of small balls per colour."""
    def __init__(s): s.pts = []

    def add(s, p, r=.6, mat="light_warm"): s.pts.append((tuple(p), r, mat))

    def mesh(s, name="lights"):
        p = Part(name)
        for c, r, mat in s.pts:
            x, y, z = c
            p.add([(x + r, y, z), (x - r, y, z), (x, y + r, z), (x, y - r, z), (x, y, z + r), (x, y, z - r)],
                  [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)], mat)
        return p.mesh()


def lattice(p, x0, x1, y0, y1, z0, z1, bay, floor, mat, rnd, col=.5, beam=.34, brace=.22, fill=.75):
    """An open steel frame on the faces of a box: columns, a beam ring at every floor, diagonals in most panels."""
    nx = max(1, round((x1 - x0) / bay)); ny = max(1, round((y1 - y0) / bay)); nz = max(1, round((z1 - z0) / floor))
    xs = [x0 + (x1 - x0) * i / nx for i in range(nx + 1)]; ys = [y0 + (y1 - y0) * i / ny for i in range(ny + 1)]; zs = [z0 + (z1 - z0) * i / nz for i in range(nz + 1)]
    ring = [(x, y0) for x in xs] + [(x1, y) for y in ys[1:]] + [(x, y1) for x in xs[-2::-1]] + [(x0, y) for y in ys[-2:0:-1]]
    for (x, y) in ring: p.box(x - col / 2, x + col / 2, y - col / 2, y + col / 2, z0, z1, mat)
    segs = list(zip(ring, ring[1:] + ring[:1]))
    for z in zs:
        for (a, b) in segs: p.bar((a[0], a[1], z), (b[0], b[1], z), beam, beam, mat)
    for k in range(nz):
        for (a, b) in segs:
            if rnd.random() > fill: continue
            if rnd.random() < .5: a, b = b, a
            p.bar((a[0], a[1], zs[k]), (b[0], b[1], zs[k + 1]), brace, brace, mat)
    return xs, ys, zs


def platform(p, x0, x1, y0, y1, z, mat, rail=True, t=.5):
    p.box(x0, x1, y0, y1, z - t, z, mat)
    if rail:
        for (a, b) in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            p.bar((a[0], a[1], z + 1.3), (b[0], b[1], z + 1.3), .16, .16, mat); n = max(1, int((V(a) - V(b)).length / 3))
            for i in range(n + 1):
                q = V(a).lerp(V(b), i / n); p.box(q.x - .08, q.x + .08, q.y - .08, q.y + .08, z, z + 1.3, mat)


def clutter(p, x0, x1, y0, y1, z, h, rnd, lamp, dark, rust, amount=1.0):
    """What makes the frame's towers ragged: small scaffold cages hung off the faces, decks jutting out at odd
    heights, pipe runs, ladders, jibs and poles, with small lamps among them.  On the camera side (-Y) and both flanks."""
    def face():                                              # a point on a face, and the outward direction there
        f = rnd.choice(("y", "y", "x0", "x1"))
        if f == "y": return V((rnd.uniform(x0, x1), y0, 0)), V((0, -1, 0)), V((1, 0, 0))
        return V((x0 if f == "x0" else x1, rnd.uniform(y0, (y0 + y1) / 2), 0)), V((-1 if f == "x0" else 1, 0, 0)), V((0, 1, 0))
    for i in range(int(rnd.randint(4, 7) * amount)):         # hung cages
        q, n, t = face(); cw = rnd.uniform(4, 9); cd = rnd.uniform(2.5, 5); chh = rnd.uniform(6, min(18, h * .6)); zz = z + rnd.uniform(0, max(.1, h - chh))
        a = q + n * (cd + rnd.uniform(.5, 2.5)) - t * cw / 2; b = q + n * .5 + t * cw / 2
        lattice(p, min(a.x, b.x), max(a.x, b.x), min(a.y, b.y), max(a.y, b.y), zz, zz + chh, 2.6, 2.9, dark, rnd, col=.2, beam=.15, brace=.11, fill=.6)
        if rnd.random() < .7: lamp(a.x, a.y, zz + chh * rnd.uniform(.2, 1))
    for i in range(int(rnd.randint(3, 6) * amount)):         # decks jutting out, each with a rail and a lamp at its end
        q, n, t = face(); o = rnd.uniform(4, 10); dw = rnd.uniform(2, 5); zz = z + rnd.uniform(.05, .95) * h
        a = q - t * dw / 2; b = q + n * o + t * dw / 2
        platform(p, min(a.x, b.x), max(a.x, b.x), min(a.y, b.y), max(a.y, b.y), zz, dark, t=.25)
        e = q + n * o; p.bar((q.x, q.y, zz - o * .5), (e.x, e.y, zz - .2), .16, .16, dark); lamp(e.x, e.y, zz + 1.6)
    for i in range(int(rnd.randint(5, 9) * amount)):         # pipe runs: up, across, up again
        q, n, t = face(); r = rnd.uniform(.18, .5); q = q + n * (r + .5); za = z + rnd.uniform(0, .5) * h; zb = z + rnd.uniform(.5, 1) * h; zm = rnd.uniform(za, zb); j = t * rnd.uniform(-6, 6)
        p.pipe([(q.x, q.y, za), (q.x, q.y, zm), (q.x + j.x, q.y + j.y, zm), (q.x + j.x, q.y + j.y, zb)], r, rust if rnd.random() < .5 else dark, 6, bend=r * 2)
    for i in range(int(rnd.randint(3, 5) * amount)):         # ladders
        q, n, t = face(); q = q + n * .7; za = z + rnd.uniform(0, .6) * h; zb = min(z + h, za + rnd.uniform(8, 30))
        for sgn in (-.35, .35): p.box(q.x + t.x * sgn - .06, q.x + t.x * sgn + .06, q.y + t.y * sgn - .06, q.y + t.y * sgn + .06, za, zb, dark)
        for k in range(int((zb - za) / 1.2)): p.bar((q.x - t.x * .35, q.y - t.y * .35, za + k * 1.2), (q.x + t.x * .35, q.y + t.y * .35, za + k * 1.2), .07, .07, dark)
    for i in range(int(rnd.randint(1, 3) * amount)):         # jibs: a boom leaning out from the top of the section
        q, n, t = face(); Lb = rnd.uniform(9, 18); e = q + n * Lb * .7 + t * rnd.uniform(-3, 3); zt = z + h + Lb * .6
        p.bar((q.x, q.y, z + h - 1), (e.x, e.y, zt), .22, .22, dark); p.bar((q.x, q.y, z + h + 5), (e.x, e.y, zt), .12, .12, dark); p.bar((q.x, q.y, z + h - 1), (q.x, q.y, z + h + 5), .22, .22, dark)
        p.bar((e.x, e.y, zt), (e.x, e.y, zt - rnd.uniform(4, 12)), .06, .06, dark); lamp(e.x, e.y, zt + .5)
    for i in range(int(rnd.randint(2, 5) * amount)):         # poles on the top edge
        q, n, t = face(); hh = rnd.uniform(3, 9); p.box(q.x - .1, q.x + .1, q.y - .1, q.y + .1, z + h, z + h + hh, dark)
        if rnd.random() < .4: lamp(q.x, q.y, z + h + hh + .4, "light_red" if rnd.random() < .3 else "light_warm")
    for i in range(int(rnd.randint(8, 16) * amount)): q, n, t = face(); lamp(q.x + n.x * 1.5, q.y + n.y * 1.5, z + rnd.uniform(0, h))


def gantry(name, spec, seed, L, origin=(0, 0, 0), dark="mega_dark", rust="mega_rust", light_r=.38, detail=1.0):
    """A process tower in scaffolding.  spec: sections from the base up, each (kind, width, depth, height):
       cage   an open frame, drums and tanks inside, platforms sticking out
       block  a clad body with a frame on its faces and lit openings
       drum   a fat column with ring platforms
       cap    a faceted truncated cone
       mast   a pole with crossbars and a beacon
    L collects the lamps (world positions)."""
    p = Part(name); rnd = random.Random(seed); z = 0.0; ox, oy, oz = origin
    def lamp(x, y, zz, mat="light_warm", r=None): L.add((ox + x, oy + y, oz + zz), r or light_r * rnd.uniform(.7, 1.3), mat)
    for kind, w, d, h in spec:
        x0, x1, y0, y1 = -w / 2, w / 2, -d / 2, d / 2
        if kind == "cage":
            xs, ys, zs = lattice(p, x0, x1, y0, y1, z, z + h, 4.6, 3.8, dark, rnd, col=.42, beam=.28, brace=.18)
            n = rnd.randint(1, 3)
            for i in range(n):                                # drums and tanks inside
                r = rnd.uniform(.16, .3) * min(w, d); cx = rnd.uniform(x0 + r + 1, x1 - r - 1); cy = rnd.uniform(y0 + r + 1, y1 - r - 1); hh = h * rnd.uniform(.6, 1.0)
                with p.at(loc=(cx, cy, z)): p.lathe([(r * .7, 0), (r, h * .03), (r, hh * .9), (r * .6, hh * .97), (.5, hh)], rust if rnd.random() < .4 else dark, 14)
            for k in range(1, len(zs)):
                if k % 3 == 0 or k == len(zs) - 1:
                    o = rnd.uniform(1.5, 4.5); oa = rnd.uniform(0, 6); platform(p, x0 - o - oa, x1 + o, y0 - o, y1 + o, zs[k], dark)
                    for (cx, cy) in ((x0 - o, y0 - o), (x1 + o, y0 - o), (x0 - o, y1 + o), (x1 + o, y1 + o)):
                        if rnd.random() < .7: lamp(cx, cy, zs[k] + 2)
                    for i in range(rnd.randint(0, 3)): lamp(rnd.uniform(x0, x1), y0 - o, zs[k] + 2)
            for i in range(rnd.randint(1, 3)):                # a lit ladder of lamps up one column
                cx = rnd.choice(xs); k0 = rnd.randint(0, max(0, len(zs) - 4))
                for k in range(k0, len(zs), 1):
                    if rnd.random() < .7: lamp(cx, y0 - .8, zs[k] + 1.5, r=light_r * .7)
            for i in range(rnd.randint(0, 2)):                # a small red panel on the camera side
                pw = rnd.uniform(1.8, 3.2); ph = rnd.uniform(2.5, 4.5); cx = rnd.uniform(x0 + pw, x1 - pw); cz = z + rnd.uniform(.2, .8) * h
                p.quad((cx - pw / 2, y0 - .6, cz), (cx + pw / 2, y0 - .6, cz), (cx + pw / 2, y0 - .6, cz + ph), (cx - pw / 2, y0 - .6, cz + ph), "panel_red")
            for i in range(rnd.randint(2, 5)):                # pipes up the outside
                cx = rnd.uniform(x0, x1); r = rnd.uniform(.4, 1.1); p.cyl((cx, y0 - r - .6, z), (cx, y0 - r - .6, z + h * rnd.uniform(.5, 1)), r, rust, 8)
            if detail > 0: clutter(p, x0, x1, y0, y1, z, h, rnd, lamp, dark, rust, detail)
        elif kind == "block":
            ins = min(w, d) * .14 if detail > 0 else 1.5      # the clad body stands well inside the frame, so the edges are open scaffold
            p.box(x0 + ins, x1 - ins, y0 + ins, y1 - ins, z, z + h, dark)
            xs, ys, zs = lattice(p, x0, x1, y0, y1, z, z + h, 9.0, 7.0, dark, rnd, fill=.5)
            for i in range(rnd.randint(3, 6)):                # annexes, tanks and housings hung on the faces
                aw = w * rnd.uniform(.12, .35); ah = h * rnd.uniform(.15, .5); ad = rnd.uniform(3, 9); cx = rnd.uniform(x0, x1 - aw); cz = z + rnd.uniform(0, h - ah)
                if rnd.random() < .6: p.box(cx, cx + aw, y0 - ad, y0 + 1.5, cz, cz + ah, rust if rnd.random() < .3 else dark)
                else:
                    sx = rnd.choice((-1, 1)); ya = rnd.uniform(y0, y1 - aw); xa, xb = sorted((sx * (w / 2 - 1.5), sx * (w / 2 + ad))); p.box(xa, xb, ya, ya + aw, cz, cz + ah, dark)
            a = rnd.uniform(0, .25); b = rnd.uniform(.8, 1.0)           # a wrap of fine scaffolding over most of the height
            lattice(p, x0 - 2.5, x1 + 2.5, y0 - 2.5, y1 + 2.5, z + h * a, z + h * b, 3.8, 3.3, dark, rnd, col=.24, beam=.18, brace=.13, fill=.5)
            for k in range(1, int(h * (b - a) / 9.9)):                  # its decks
                p.box(x0 - 2.6, x1 + 2.6, y0 - 2.6, y0 - 1.0, z + h * a + k * 9.9 - .15, z + h * a + k * 9.9, dark)
            for i in range(rnd.randint(1, 3)):                # lit openings in the body
                pw = rnd.uniform(1.2, 2.4); ph = rnd.uniform(2.5, 6); cx = rnd.uniform(x0 + ins + pw, x1 - ins - pw); cz = z + rnd.uniform(.15, .7) * h
                p.quad((cx - pw / 2, y0 + ins - .1, cz), (cx + pw / 2, y0 + ins - .1, cz), (cx + pw / 2, y0 + ins - .1, cz + ph), (cx - pw / 2, y0 + ins - .1, cz + ph), "panel_warm")
            for k in range(2, len(zs), 3):
                o = rnd.uniform(1, 3); platform(p, x0 - o, x1 + o, y0 - o, y1 + o, zs[k], dark)
                for cx in (x0 - o, x1 + o):
                    if rnd.random() < .6: lamp(cx, y0 - o, zs[k] + 2)
            for i in range(rnd.randint(5, 12)): lamp(rnd.uniform(x0 - 2, x1 + 2), y0 - 2.6, z + rnd.uniform(0, h))
            if rnd.random() < .7:
                pw = rnd.uniform(2, 3.5); ph = rnd.uniform(2.5, 4.5); cx = rnd.uniform(x0 + pw, x1 - pw); cz = z + rnd.uniform(.2, .8) * h
                p.quad((cx - pw / 2, y0 - .7, cz), (cx + pw / 2, y0 - .7, cz), (cx + pw / 2, y0 - .7, cz + ph), (cx - pw / 2, y0 - .7, cz + ph), "panel_red")
            if detail > 0: clutter(p, x0, x1, y0, y1, z, h, rnd, lamp, dark, rust, detail)
        elif kind == "drum":
            r = min(w, d) / 2; n = max(2, int(h / 12))
            with p.at(loc=(0, 0, z)): p.lathe([(r, 0), (r, h * .9), (r * .8, h * .96), (r * .55, h)], rust if rnd.random() < .5 else dark, 18)
            for k in range(1, n + 1):
                zz = z + h * k / (n + .5);
                with p.at(loc=(0, 0, zz)): p.lathe([(r, -.5), (r + 3.0, -.5), (r + 3.0, 0), (r, 0)], dark, 18)
                for a in range(18):
                    q = 2 * math.pi * a / 18; p.box((r + 2.9) * math.cos(q) - .1, (r + 2.9) * math.cos(q) + .1, (r + 2.9) * math.sin(q) - .1, (r + 2.9) * math.sin(q) + .1, zz, zz + 1.3, dark)
                if rnd.random() < .7: lamp(-(r + 3) * rnd.uniform(.3, 1), -(r + 3) * .7, zz + 2)
            for a in range(6):                                # outer stanchions
                q = 2 * math.pi * (a + .5) / 6; p.box((r + 2.6) * math.cos(q) - .35, (r + 2.6) * math.cos(q) + .35, (r + 2.6) * math.sin(q) - .35, (r + 2.6) * math.sin(q) + .35, z, z + h * .9, dark)
        elif kind == "cap":
            r = min(w, d) / 2
            with p.at(loc=(0, 0, z)): p.lathe([(r * 1.08, 0), (r * 1.08, h * .12), (r, h * .14), (r * .62, h * .92), (r * .58, h), (.01, h * 1.02)], rust, 10, smooth=False)
            lamp(-r * .5, -r * .5, z + h + 1)
        elif kind == "mast":
            p.cyl((0, 0, z), (0, 0, z + h), w / 2, dark, 6, r1=w / 6)
            for k in range(3):
                zz = z + h * (.25 + .25 * k); ww = d * (1 - k * .25); p.bar((-ww, 0, zz), (ww, 0, zz), .3, .3, dark); p.bar((0, -ww * .6, zz + 1), (0, ww * .6, zz + 1), .3, .3, dark)
            lamp(0, 0, z + h + .8, r=light_r * 1.2); lamp(0, 0, z + h * .5, "light_red", light_r * .8)
        z += h
    return p, z


def truss(p, a, b, w, h, mat, rnd, bay=8.0):
    """A boxed truss bridge from a to b (centres of its ends)."""
    a = V(a); b = V(b); d = b - a; L = d.length; d /= L; s = d.cross(V((0, 0, 1))).normalized(); n = max(2, round(L / bay))
    for sx in (-w / 2, w / 2):
        for sz in (-h / 2, h / 2): p.bar(a + s * sx + V((0, 0, sz)), b + s * sx + V((0, 0, sz)), .7, .7, mat)
        for i in range(n):
            q0 = a + d * (L * i / n) + s * sx; q1 = a + d * (L * (i + 1) / n) + s * sx
            p.bar(q0 + V((0, 0, -h / 2)), q0 + V((0, 0, h / 2)), .4, .4, mat)
            p.bar(q0 + V((0, 0, -h / 2 if i % 2 else h / 2)), q1 + V((0, 0, h / 2 if i % 2 else -h / 2)), .35, .35, mat)
    for i in range(n + 1):
        q = a + d * (L * i / n)
        for sz in (-h / 2, h / 2): p.bar(q - s * w / 2 + V((0, 0, sz)), q + s * w / 2 + V((0, 0, sz)), .4, .4, mat)
    p.bar(a + V((0, 0, -h / 2 + .3)), b + V((0, 0, -h / 2 + .3)), w * .8, .3, mat)


def slab_tower(name, w, d, h, seed, L, origin=(0, 0, 0), body="slab_dark", fin="slab_fin", lit=.5, lamp_mats=("light_warm", "light_warm", "light_pale")):
    """A megatower as in ref_12: a dark slab built of offset volumes, its faces divided into fields; some fields
    carry banks of horizontal fins, some rows of small lit windows.  Faces towards -Y and both X sides are dressed."""
    p = Part(name); rnd = random.Random(seed); ox, oy, oz = origin
    p.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, body)
    vols = [(-w / 2, w / 2, -d / 2, d / 2, 0, h)]
    for i in range(rnd.randint(3, 6)):                         # offset volumes: buttresses, shoulders, a crown
        ww = w * rnd.uniform(.2, .5); cx = rnd.uniform(-w / 2, w / 2 - ww); z0 = h * rnd.uniform(0, .5); z1 = h * rnd.uniform(.6, 1.08); o = rnd.uniform(4, 14)
        v = (cx, cx + ww, -d / 2 - o, d / 2 + o, z0, z1); p.box(*v, body); vols.append(v)
    for (x0, x1, y0, y1, z0, z1) in vols:
        faces = [("y", x0, x1, y0), ("x", y0, y1, x0), ("x", y0, y1, x1)]
        for (ax, a0, a1, c) in faces:
            fw = rnd.uniform(22, 40); fh = rnd.uniform(30, 55); na = max(1, int((a1 - a0) / fw)); nz = max(1, int((z1 - z0) / fh))
            for i in range(na):
                for k in range(nz):
                    u0 = a0 + (a1 - a0) * i / na + 2; u1 = a0 + (a1 - a0) * (i + 1) / na - 2; v0 = z0 + (z1 - z0) * k / nz + 2; v1 = z0 + (z1 - z0) * (k + 1) / nz - 2
                    r = rnd.random(); sgn = -1 if (ax == "y" or c == x0 and ax == "x" and c < 0) else 1
                    if ax == "x": sgn = -1 if c <= (x0 + x1) / 2 else 1
                    if r < .34:                               # a bank of fins
                        n = int((v1 - v0) / 3.6); fd = rnd.uniform(1.2, 2.6)
                        for j in range(n):
                            zz = v0 + j * 3.6
                            if ax == "y": p.box(u0, u1, c - fd, c, zz, zz + .7, fin)
                            else: p.box(min(c, c + sgn * fd), max(c, c + sgn * fd), u0, u1, zz, zz + .7, fin)
                    elif r < .34 + lit * .5:                  # rows of small windows, a few of them lit
                        n = int((v1 - v0) / 3.6)
                        for j in range(n):
                            if rnd.random() < .55: continue
                            zz = v0 + j * 3.6 + 1.2; m = int((u1 - u0) / 3.0)
                            for q in range(m):
                                if rnd.random() < .22:
                                    uu = u0 + q * 3.0 + 1.5; pos = (uu, c - .6, zz) if ax == "y" else (c + sgn * .6, uu, zz)
                                    L.add((ox + pos[0], oy + pos[1], oz + pos[2]), rnd.uniform(.5, 1.1), rnd.choice(lamp_mats))
                    elif r < .34 + lit * .5 + .12:            # a sunk field
                        if ax == "y": p.box(u0, u1, c - .8, c, v0, v0 + 1.2, fin); p.box(u0, u1, c - .8, c, v1 - 1.2, v1, fin)
                        else: p.box(min(c, c + sgn * .8), max(c, c + sgn * .8), u0, u1, v0, v0 + 1.2, fin)
    return p
