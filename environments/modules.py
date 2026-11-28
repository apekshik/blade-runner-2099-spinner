# modules.py: the reusable pieces of the street: wall bays, piers, cornices, things that hang on walls, roof gear,
# ground props.  Each function builds one mesh (cached by its arguments) in module space: +X along the wall, +Z up,
# wall plane at y = 0, the street towards -Y.  build_street.py places them.
import math, random
from mathutils import Vector as V, Matrix
import envkit as K
from envkit import Part

_cache = {}
WT = .40            # wall thickness: a bay's panel runs from y = 0 back to y = WT, the building mass starts there


def cached(fn):
    def w(*a, **k):
        key = (fn.__name__, a, tuple(sorted(k.items())))
        if key not in _cache: _cache[key] = fn(*a, **k)
        return _cache[key]
    return w


# ------------------------------------------------------------------ wall bays
def _panel_with_opening(p, W, H, x0, x1, z0, z1, wall):
    """The wall of one bay as four pieces round an opening."""
    if x0 > 0: p.box(0, x0, 0, WT, 0, H, wall)
    if x1 < W: p.box(x1, W, 0, WT, 0, H, wall)
    if z0 > 0: p.box(x0, x1, 0, WT, 0, z0, wall)
    if z1 < H: p.box(x0, x1, 0, WT, z1, H, wall)


def _window(p, x0, x1, z0, z1, nx, nz, frame="frame", glass="glass", depth=.24, bar=.045):
    """Steel window: frame, glazing bars, one glass sheet behind, a sill and a head."""
    p.box(x0, x1, depth - .03, depth + .03, z0, z0 + .06, frame); p.box(x0, x1, depth - .03, depth + .03, z1 - .06, z1, frame)
    p.box(x0, x0 + .06, depth - .03, depth + .03, z0, z1, frame); p.box(x1 - .06, x1, depth - .03, depth + .03, z0, z1, frame)
    for i in range(1, nx):
        x = x0 + (x1 - x0) * i / nx; p.box(x - bar / 2, x + bar / 2, depth - .02, depth + .02, z0, z1, frame)
    for j in range(1, nz):
        z = z0 + (z1 - z0) * j / nz; p.box(x0, x1, depth - .02, depth + .02, z - bar / 2, z + bar / 2, frame)
    p.quad((x0, depth + .015, z0), (x1, depth + .015, z0), (x1, depth + .015, z1), (x0, depth + .015, z1), glass)


@cached
def bay(W, H, kind, wall):
    p = Part(f"bay_{kind}_{W:.1f}x{H:.1f}_{wall}")
    if kind == "grid":                                    # one large industrial window
        x0, x1, z0, z1 = .45, W - .45, .95, H - .5
        _panel_with_opening(p, W, H, x0, x1, z0, z1, wall)
        _window(p, x0, x1, z0, z1, max(2, round((x1 - x0) / .55)), max(2, round((z1 - z0) / .6)))
        p.box(x0 - .08, x1 + .08, -.09, .12, z0 - .11, z0, wall, .015); p.box(x0 - .05, x1 + .05, -.04, .1, z1, z1 + .16, wall, .012)
    elif kind == "twin":                                  # two sash windows with a pier between
        ww = (W - 1.5) / 2; z0, z1 = .9, H - .55
        for xa in (.5, .5 + ww + .5):
            _window(p, xa, xa + ww, z0, z1, 2, 2, depth=.2)
            p.box(xa - .07, xa + ww + .07, -.08, .1, z0 - .1, z0, wall, .015); p.box(xa - .1, xa + ww + .1, -.06, .08, z1, z1 + .22, wall, .015)
        p.box(0, .5, 0, WT, 0, H, wall); p.box(.5 + ww, 1.0 + ww, 0, WT, 0, H, wall); p.box(W - .5, W, 0, WT, 0, H, wall)
        for xa in (.5, 1.0 + ww):
            p.box(xa, xa + ww, 0, WT, 0, z0, wall); p.box(xa, xa + ww, 0, WT, z1, H, wall)
    elif kind == "strip":                                 # a ribbon of small panes
        x0, x1, z0, z1 = .2, W - .2, 1.05, min(H - .7, 2.3)
        _panel_with_opening(p, W, H, x0, x1, z0, z1, wall); _window(p, x0, x1, z0, z1, max(2, round((x1 - x0) / .8)), 1, depth=.18)
        p.box(0, W, -.06, .1, z0 - .12, z0, wall, .015); p.box(0, W, -.1, .1, z1, z1 + .14, wall, .015)
    elif kind == "slot":                                  # a narrow upright window
        x0, x1, z0, z1 = W / 2 - .32, W / 2 + .32, .7, H - .45
        _panel_with_opening(p, W, H, x0, x1, z0, z1, wall); _window(p, x0, x1, z0, z1, 1, 3, depth=.26)
        p.box(x0 - .06, x1 + .06, -.05, .1, z0 - .09, z0, wall, .012)
    elif kind == "louvre":                                # a ventilation opening full of slats
        x0, x1, z0, z1 = .5, W - .5, .8, H - .6
        _panel_with_opening(p, W, H, x0, x1, z0, z1, wall)
        p.box(x0 - .07, x1 + .07, -.05, .06, z0 - .07, z0, "frame"); p.box(x0 - .07, x1 + .07, -.05, .06, z1, z1 + .07, "frame")
        p.box(x0 - .07, x0, -.05, .06, z0, z1, "frame"); p.box(x1, x1 + .07, -.05, .06, z0, z1, "frame")
        n = int((z1 - z0) / .16)
        for i in range(n):
            z = z0 + (z1 - z0) * (i + .5) / n
            with p.at(Matrix.Translation((0, .1, z)) @ Matrix.Rotation(math.radians(-38), 4, "X")): p.box(x0, x1, -.1, .1, -.008, .008, "frame")
        p.quad((x0, .3, z0), (x1, .3, z0), (x1, .3, z1), (x0, .3, z1), "black")
    elif kind == "blind":                                 # no opening: a sunk field with a rim
        p.box(0, W, .06, WT, 0, H, wall)
        p.box(0, .4, 0, .06, 0, H, wall); p.box(W - .4, W, 0, .06, 0, H, wall); p.box(.4, W - .4, 0, .06, 0, .5, wall); p.box(.4, W - .4, 0, .06, H - .5, H, wall)
    elif kind == "plain":
        p.box(0, W, 0, WT, 0, H, wall)
    elif kind == "vent":                                  # blank wall with a small grille and a stub duct
        p.box(0, W, 0, WT, 0, H, wall)
        p.box(W / 2 - .45, W / 2 + .45, -.05, .02, H * .5 - .35, H * .5 + .35, "frame", .01)
        for i in range(6): p.box(W / 2 - .4, W / 2 + .4, -.07, -.04, H * .5 - .3 + i * .1, H * .5 - .26 + i * .1, "frame")
    elif kind == "arch":                                  # a tall arched opening (ground storeys of the stone building)
        r = W / 2 - .55; zs = H - r - .9; cx = W / 2; n = 14
        arc = [(cx + r * math.cos(math.pi * i / n), zs + r * math.sin(math.pi * i / n)) for i in range(n + 1)]     # right to left
        poly = [(0, 0), (cx - r, 0)] + arc[::-1] + [(cx + r, 0), (W, 0), (W, H), (0, H)]
        p.prism(poly, 0, WT, wall, axis="Y")
        for i in range(n):                                # raised arch ring
            a0 = math.pi * i / n; a1 = math.pi * (i + 1) / n; ro = r + .32
            q = [(cx + r * math.cos(a0), zs + r * math.sin(a0)), (cx + ro * math.cos(a0), zs + ro * math.sin(a0)),
                 (cx + ro * math.cos(a1), zs + ro * math.sin(a1)), (cx + r * math.cos(a1), zs + r * math.sin(a1))]
            p.prism(q, -.1, .02, "trim", axis="Y")
        p.box(cx - .22, cx + .22, -.16, .02, zs + r - .05, zs + r + .5, "trim", .02)                     # keystone
        for xs in (cx - r - .32, cx + r):
            p.box(xs, xs + .32, -.1, .02, 0, zs, "trim", .015); p.box(xs - .05, xs + .37, -.14, .02, zs - .22, zs, "trim", .015)
        p.box(cx - r, cx + r, WT + .5, WT + .56, 0, zs + r, "frame")                                      # the gate, set well back
        for i in range(int(2 * r / .28)):
            x = cx - r + .14 + i * .28; p.box(x - .025, x + .025, WT + .4, WT + .5, 0, zs + r * .9, "frame")
        p.box(cx - r, cx + r, WT + .38, WT + .5, zs - .1, zs + .02, "frame")
        p.box(cx - r, cx - r + .02, 0, WT + .5, 0, zs, wall); p.box(cx + r - .02, cx + r, 0, WT + .5, 0, zs, wall)
    elif kind == "shutter":                               # a roller door in a steel frame
        x0, x1, z1 = .35, W - .35, min(H - .6, 4.2)
        _panel_with_opening(p, W, H, x0, x1, 0, z1, wall)
        p.box(x0 - .1, x0, -.04, .12, 0, z1 + .1, "frame", .01); p.box(x1, x1 + .1, -.04, .12, 0, z1 + .1, "frame", .01)
        p.box(x0 - .1, x1 + .1, -.12, .25, z1, z1 + .38, "frame", .02)
        n = int(z1 / .11)
        for i in range(n): p.box(x0, x1, .14, .19 if i % 2 else .17, i * z1 / n, (i + 1) * z1 / n, "steel")
        p.box(x0 + .3, x0 + .7, .08, .14, .9, 1.0, "frame", .01)
    elif kind == "shop":                                  # a recessed front with a doorway and a lit transom
        x0, x1, z1 = .3, W - .3, min(H - .9, 3.3)
        _panel_with_opening(p, W, H, x0, x1, 0, z1, wall)
        _window(p, x0, x1 - 1.1, .7, z1, 2, 1, depth=.3); p.box(x0, x1 - 1.1, .22, .4, 0, .7, "frame")
        p.box(x1 - 1.1, x1 - 1.0, .2, .4, 0, z1, "frame"); p.box(x1 - 1.0, x1, .5, .56, 0, 2.2, "steel"); _window(p, x1 - 1.0, x1, 2.2, z1, 1, 1, depth=.5)
        p.box(x0 - .1, x1 + .1, -.3, .1, z1, z1 + .4, "frame", .02)
    return p.mesh()


@cached
def pier(H, w, d, kind, wall):
    """The upright between two bays, over one tier's height."""
    p = Part(f"pier_{kind}_{H:.1f}_{wall}")
    if kind == "steel":
        p.ibeam((0, -d / 2, 0), (0, -d / 2, H), d, w, "steel")
        for z in (.0, H - .03): p.box(-w * .8, w * .8, -d - .05, .02, z, z + .03, "steel")
        return p.mesh()
    p.box(-w / 2, w / 2, -d, .05, 0, H, wall, .02)
    if kind == "stone":
        p.box(-w / 2 - .08, w / 2 + .08, -d - .08, .05, 0, .8, wall, .03); p.box(-w / 2 - .06, w / 2 + .06, -d - .06, .05, H - .45, H, wall, .02)
        p.box(-w / 2 - .12, w / 2 + .12, -d - .12, .05, H - .16, H, wall, .02)
        for x in (-w * .22, w * .22): p.box(x - .03, x + .03, -d - .025, -d, .9, H - .55, wall)
    elif kind == "band":
        z = 0
        while z < H - .2: p.box(-w / 2 - .03, w / 2 + .03, -d - .03, .05, z, z + .1, wall); z += 1.6
    return p.mesh()


@cached
def cornice(W, d, h, kind, wall):
    p = Part(f"cornice_{kind}_{W:.1f}_{wall}")
    prof = [(.05, 0), (.05, h), (-d, h), (-d, h * .72), (-d * .72, h * .72), (-d * .72, h * .42), (-d * .38, h * .42), (-d * .38, 0)]
    p.prism(prof, 0, W, wall, axis="X")
    if kind == "dentil":
        n = int(W / .5)
        for i in range(n):
            x = (i + .5) * W / n; p.box(x - .1, x + .1, -d * .66, -d * .38, h * .1, h * .42, wall)
    elif kind == "bracket":
        n = max(2, int(W / 1.8))
        for i in range(n):
            x = (i + .5) * W / n; p.prism([(.0, -h * .9), (.0, 0), (-d * .8, 0), (-d * .8, -h * .15)], x - .09, x + .09, wall, axis="X")
    return p.mesh()


# ------------------------------------------------------------------ things that hang on walls
@cached
def oriel(W, H, floors, wall):
    """An enclosed bay standing 1.6 m out of the wall over several storeys, on brackets; a window to the street on each."""
    p = Part(f"oriel_{W:.1f}_{floors}_{wall}"); d = 1.6
    for f in range(floors):
        z = f * H
        with p.at(loc=(0, -d, z)):
            _panel_with_opening(p, W, H, .4, W - .4, .95, H - .55, wall); _window(p, .4, W - .4, .95, H - .55, max(2, round(W / .7)), 2, depth=.18)
            p.box(.3, W - .3, -.08, .1, .85, .95, wall, .015)
        p.box(0, .28, -d + WT, 0, z, z + H, wall); p.box(W - .28, W, -d + WT, 0, z, z + H, wall)
        p.box(-.1, W + .1, -d - .1, 0, z - .14, z + .08, wall, .02)
    p.box(-.14, W + .14, -d - .14, 0, floors * H - .1, floors * H + .22, wall, .03)
    for x in (.3, W - .3): p.prism([(0, -.14), (0, -1.7), (-.2, -1.7), (-d, -.34), (-d, -.14)], x - .12, x + .12, wall, axis="X")
    p.box(0, W, -.03, 0, 0, floors * H, "black")
    return p.mesh()


@cached
def canopy(W, reach, seed=0):
    """A sheet canopy over a ground-floor opening: sloped, on tie rods from the wall above."""
    p = Part(f"canopy_{W:.1f}_{reach:.1f}_{seed}")
    p.prism([(0, .0), (0, .12), (-reach, -.42), (-reach, -.62), (-reach + .06, -.62), (-reach + .06, -.5)], 0, W, "awning", axis="X")
    for x in (.12, W / 2, W - .12):
        p.bar((x, 0, 1.5), (x, -reach + .1, -.42), .03, .03, "steel"); p.bar((x, 0, -.02), (x, -reach, -.5), .05, .08, "steel")
    return p.mesh()


@cached
def balcony(W, depth, seed=0):
    p = Part(f"balcony_{W:.1f}_{seed}"); rnd = random.Random(seed)
    p.box(0, W, -depth, 0, -.16, 0, "concrete", .02)
    for x in (.25, W - .25):
        p.prism([(0, -.16), (0, -.9), (-.12, -.9), (-depth + .1, -.26), (-depth + .1, -.16)], x - .06, x + .06, "steel", axis="X")
    n = max(2, round(W / .13))
    for i in range(n + 1): p.cyl((i * W / n, -depth + .04, 0), (i * W / n, -depth + .04, 1.0), .011, "steel", 5, caps=False)
    for y in (-depth + .04,):
        p.bar((0, y, 1.02), (W, y, 1.02), .05, .04, "steel"); p.bar((0, y, .08), (W, y, .08), .03, .03, "steel")
    for x in (0.02, W - .02):
        p.bar((x, -depth + .04, 1.02), (x, 0, 1.02), .05, .04, "steel"); p.bar((x, -depth + .04, .08), (x, 0, .08), .03, .03, "steel")
        for k in range(1, int(depth / .13)): p.cyl((x, -k * .13, 0), (x, -k * .13, 1.0), .011, "steel", 5, caps=False)
    if rnd.random() < .6: p.box(.2, .2 + rnd.uniform(.4, .9), -depth + .12, -depth + .5, 0, rnd.uniform(.4, .8), "rust", .01)
    return p.mesh()


@cached
def fire_escape(floors, H, W=3.4, depth=1.15):
    p = Part(f"fire_escape_{floors}x{H:.1f}")
    for f in range(floors):
        z = f * H
        p.box(0, W, -depth, 0, z - .05, z, "grate")
        p.bar((0, -depth, z - .1), (W, -depth, z - .1), .05, .12, "steel"); p.bar((0, 0, z - .1), (W, 0, z - .1), .05, .12, "steel")
        for x in (.05, W - .05):
            p.prism([(0, -.1), (0, -.8), (-.08, -.8), (-depth, -.16), (-depth, -.1)], x - .03, x + .03, "steel", axis="X")
        for zz in (.5, 1.0): p.bar((0, -depth, z + zz), (W, -depth, z + zz), .035, .035, "steel")
        for x in (0, W):
            for zz in (.5, 1.0): p.bar((x, -depth, z + zz), (x, 0, z + zz), .035, .035, "steel")
        n = round(W / .5)
        for i in range(n + 1): p.cyl((i * W / n, -depth, z), (i * W / n, -depth, z + 1.0), .014, "steel", 5, caps=False)
        if f < floors - 1:                                # stair to the next platform
            a = V((.5, -depth + .32, z)); b = V((W - .9, -depth + .32, z + H))
            for dy in (-.3, .3): p.bar(a + V((0, dy, 0)), b + V((0, dy, 0)), .04, .16, "steel")
            n = int(H / .22)
            for i in range(1, n):
                q = a.lerp(b, i / n); p.box(q.x - .12, q.x + .12, q.y - .3, q.y + .3, q.z - .015, q.z + .015, "grate")
            p.bar(a + V((0, -.32, .95)), b + V((0, -.32, .95)), .03, .03, "steel")
    p.bar((.3, -depth + .1, -3.2), (.3, -depth + .1, 0), .03, .03, "steel"); p.bar((.75, -depth + .1, -3.2), (.75, -depth + .1, 0), .03, .03, "steel")
    for i in range(10): p.cyl((.3, -depth + .1, -3.0 + i * .3), (.75, -depth + .1, -3.0 + i * .3), .012, "steel", 5, caps=False)
    return p.mesh()


@cached
def pipe_riser(H, n=3, seed=0):
    """A bundle of pipes up a wall: clamps on stand-offs, elbows into the wall at the top, valves near the foot."""
    p = Part(f"riser_{H:.0f}_{n}_{seed}"); rnd = random.Random(seed); x = 0
    for i in range(n):
        r = rnd.choice((.04, .055, .075, .11, .16)); off = r + .1; x += r + .05
        top = H - rnd.uniform(0, H * .35) if i else H; mat = rnd.choice(("pipe", "rust", "pipe2"))
        path = [(x, -off, 0), (x, -off, top - .3), (x, -off, top), (x, .15, top)]
        if rnd.random() < .4:                                # a jog round an obstacle
            zj = rnd.uniform(H * .3, H * .6); path = [(x, -off, 0), (x, -off, zj), (x, -off - .35, zj + .4), (x, -off - .35, zj + 1.6), (x, -off, zj + 2.0), (x, -off, top), (x, .15, top)]
        p.pipe(path, r, mat, 10 if r > .06 else 7)
        z = 1.2
        while z < top - .4:
            p.box(x - r - .02, x + r + .02, -off - r - .015, .0, z, z + .05, "steel"); z += 2.6
        if r > .07:
            zf = 1.5
            while zf < top - 1: p.flange((x, -off, zf), (0, 0, 1), r * 1.55, mat, .035); zf += rnd.uniform(4, 7)
            if rnd.random() < .7:                            # a gate valve with a handwheel
                zv = rnd.uniform(.9, 1.4); p.box(x - r * 1.2, x + r * 1.2, -off - r * 1.3, -off + r * 1.3, zv - r * 1.2, zv + r * 1.2, mat, .01)
                p.cyl((x, -off - r * 1.3, zv), (x, -off - r * 1.3 - .3, zv), .018, "steel", 6); p.cyl((x, -off - r * 1.3 - .3, zv), (x, -off - r * 1.3 - .33, zv), r * 1.6, "rust", 12)
        x += r + .04
    return p.mesh()


@cached
def duct(H, w=.7, d=.5, seed=0):
    p = Part(f"duct_{H:.0f}_{seed}"); z = .6
    p.box(-w / 2 - .08, w / 2 + .08, -d - .2, 0, 0, .6, "duct", .02)
    for i in range(5): p.box(-w / 2, w / 2, -d - .23, -d - .2, .08 + i * .1, .13 + i * .1, "frame")
    while z < H - .01:
        z1 = min(H, z + 1.25); p.box(-w / 2, w / 2, -d - .06, -.06, z, z1, "duct")
        p.box(-w / 2 - .03, w / 2 + .03, -d - .09, -.03, z1 - .04, z1, "duct"); z = z1
    p.box(-w / 2, w / 2, -d - .06, .2, H, H + d, "duct", .02)
    for zz in (2.0, H * .5, H - 1.0): p.box(-w / 2 - .06, w / 2 + .06, -d - .1, 0, zz, zz + .05, "steel")
    return p.mesh()


@cached
def sign_frame(h, w, lit=0):
    """A blade sign standing out from the wall on two arms.  The panel is blank: no lettering is invented."""
    p = Part(f"sign_{h:.1f}x{w:.1f}_{lit}")
    for z in (h * .12, h * .88):
        p.bar((0, 0, z), (0, -w - .35, z), .07, .07, "steel"); p.bar((0, 0, z + .5), (0, -w * .6, z + .02), .04, .04, "steel")
    p.box(-.06, .06, -w - .3, -.3, 0, h, "sign_lit" if lit else "sign", .01)
    for y in (-w - .3, -.3): p.box(-.08, .08, y - .03, y + .03, -.03, h + .03, "steel")
    for z in (-.03, h): p.box(-.08, .08, -w - .33, -.27, z, z + .03, "steel")
    return p.mesh()


CROSSARM_L = 3.6


def crossarm_points(n=4, span=2.6, L=CROSSARM_L):
    """Where the cables sit on a crossarm (module space)."""
    return [(-span / 2 + span * i / (n - 1), -L + .15, .42) for i in range(n)]


@cached
def crossarm(n=4, span=2.6, L=CROSSARM_L):
    """A utility arm standing out of a wall: beam, brace, a cross bar with insulators, a can transformer."""
    p = Part("crossarm")
    p.ibeam((0, .1, 0), (0, -L, 0), .2, .14, "steel"); p.bar((0, .05, -1.5), (0, -L * .8, -.12), .07, .07, "steel")
    p.box(-.2, .2, -.02, .04, -1.7, .3, "steel", .01)
    p.box(-span / 2 - .15, span / 2 + .15, -L + .08, -L + .22, .08, .2, "wood", .01)
    p.box(-span / 2 * .7, span / 2 * .7, -L * .55, -L * .55 + .12, .08, .18, "wood", .01)
    for (x, y, z) in crossarm_points(n, span, L): p.insulator((x, y, .2), (x, y, z), .06, "porcelain", 3)
    for i in range(2): p.insulator((-span * .25 + i * span * .5, -L * .55 + .06, .18), (-span * .25 + i * span * .5, -L * .55 + .06, .36), .05, "porcelain", 3)
    with p.at(loc=(0, -.9, 0)):                             # can transformer, hung under the beam
        p.lathe([(.001, -1.0), (.2, -.98), (.22, -.3), (.2, -.26), (.001, -.24)], "rust", 12)
        p.insulator((.1, 0, -.26), (.1, 0, -.02), .04, "porcelain", 2)
    return p.mesh()


@cached
def ac_unit(seed=0):
    p = Part(f"ac_{seed}")
    p.box(-.45, .45, -.42, -.06, 0, .62, "duct", .02); p.cyl((0, -.42, .31), (0, -.435, .31), .24, "black", 14)
    for i in range(5): p.box(-.24, .24, -.445, -.435, .12 + i * .095, .135 + i * .095, "frame")
    for x in (-.35, .35): p.prism([(0, 0), (0, -.45), (-.05, -.45), (-.45, -.04), (-.45, 0)], x - .02, x + .02, "steel", axis="X")
    p.pipe([(.3, -.1, .1), (.3, -.02, .1), (.3, -.02, -1.2)], .012, "rubber", 5)
    return p.mesh()


@cached
def wall_tank(L=2.6, r=.55):
    p = Part("wall_tank")
    with p.at(Matrix.Translation((-L / 2, -r - .25, 0)) @ Matrix.Rotation(math.radians(90), 4, "Y")):
        p.lathe([(.001, 0), (r * .8, .05), (r, .22), (r, L - .22), (r * .8, L - .05), (.001, L)], "rust", 16)
    for x in (-L * .3, L * .3):
        p.box(x - .05, x + .05, -r * 2 - .3, 0, -r - .12, -r + .1, "steel"); p.prism([(0, -r - .12), (0, -r - 1.1), (-.08, -r - 1.1), (-r * 2 - .2, -r - .2), (-r * 2 - .2, -r - .12)], x - .03, x + .03, "steel", axis="X")
        p.box(x - .04, x + .04, -r * 2 - .27, -.23, -r * 1.02, r * 1.02, "steel")
    p.pipe([(L * .35, -r - .25, r), (L * .35, -r - .25, r + .5), (L * .35, .1, r + .5)], .05, "pipe", 8)
    p.pipe([(-L * .35, -r - .25, -r), (-L * .35, -r - .25, -r - 1.5)], .04, "pipe", 8)
    return p.mesh()


@cached
def tiered_awning(tiers=6, W=5.5, reach=3.3, rise=.58):
    """The stepped slatted canopy on the dark wall in the street frame: each tier a heavy slat on brackets, the
    lowest reaching furthest into the street."""
    p = Part("tiered_awning")
    for i in range(tiers):
        z = (tiers - 1 - i) * rise; r = reach * (.42 + .58 * i / (tiers - 1))
        p.prism([(0, z), (0, z + .14), (-r + .12, z + .02), (-r, z - .05), (-r + .1, z - .12), (0, z - .04)], 0, W, "awning", axis="X")
        p.cyl((0, -r + .05, z - .05), (W, -r + .05, z - .05), .07, "awning", 8)
    for x in (.15, W * .5, W - .15):
        p.bar((x, 0, (tiers - 1) * rise + .5), (x, -reach, -.12), .08, .1, "steel"); p.bar((x, 0, -.9), (x, -reach * .9, -.2), .06, .08, "steel")
        p.box(x - .1, x + .1, -.02, .03, -1.1, (tiers - 1) * rise + .7, "steel")
    return p.mesh()


@cached
def practical(kind="tube", col="prac"):
    """A small lit fitting standing off a wall.  The frame has these dotted up both fronts and far down the street.
    Seen along the street a wall is almost edge-on, so each one is a lit solid that stands clear of it, not a flat pane."""
    p = Part(f"practical_{kind}_{col}")
    if kind == "tube":                                       # an upright tube on two brackets
        for z in (-.3, .3): p.bar((0, 0, z), (0, -.3, z), .02, .02, "steel")
        p.cyl((0, -.3, -.38), (0, -.3, -.33), .06, "steel", 8); p.cyl((0, -.3, .33), (0, -.3, .38), .06, "steel", 8)
        p.cyl((0, -.3, -.33), (0, -.3, .33), .045, col, 8, caps=False)
    elif kind == "tube_h":                                   # a tube standing straight out from the wall
        p.box(-.07, .07, -.1, 0, -.07, .07, "steel", .01); p.cyl((0, -.1, 0), (0, -.95, 0), .04, col, 8); p.cyl((0, -.95, 0), (0, -1.0, 0), .05, "steel", 8)
    elif kind == "globe":                                    # a lamp on an arm
        p.pipe([(0, 0, 0), (0, -.55, 0), (0, -.7, -.1)], .018, "steel", 6)
        with p.at(loc=(0, -.72, -.1)): p.lathe([(.03, 0), (.1, -.03), (.12, -.06)], "steel", 10)
        p.cyl((0, -.72, -.3), (0, -.72, -.16), .1, col, 10)
    else:                                                    # "blade": a lit sign standing out from the wall, facing up and down the street
        p.bar((0, 0, .2), (0, -.2, .2), .02, .02, "steel"); p.bar((0, 0, -.2), (0, -.2, -.2), .02, .02, "steel")
        p.box(-.04, .04, -.62, -.2, -.17, .17, "steel", .01); p.box(-.046, .046, -.6, -.22, -.14, .14, col)
    return p.mesh()


@cached
def wall_lamp(col="lamp"):
    p = Part(f"wall_lamp_{col}")
    p.pipe([(0, 0, 0), (0, -.5, 0), (0, -.7, -.12)], .02, "steel", 6)
    with p.at(loc=(0, -.72, -.13)): p.lathe([(.03, 0), (.06, -.04), (.16, -.1), (.17, -.12)], "steel", 12)
    p.cyl((0, -.72, -.215), (0, -.72, -.235), .08, col, 10)
    return p.mesh()


@cached
def conduit_run(L, seed=0):
    p = Part(f"conduit_{L:.0f}_{seed}"); rnd = random.Random(seed)
    for i in range(rnd.randint(2, 5)):
        z = i * .07; p.cyl((0, -.04, z), (L, -.04, z), .018, "rubber" if rnd.random() < .5 else "pipe", 6, caps=False)
    x = rnd.uniform(.5, 2)
    while x < L:
        p.box(x - .03, x + .03, -.07, 0, -.03, .32, "steel"); x += rnd.uniform(1.5, 3)
    p.box(L * .5 - .2, L * .5 + .2, -.16, 0, -.1, .4, "duct", .01)
    return p.mesh()


# ------------------------------------------------------------------ roof gear
@cached
def water_tower(seed=0):
    p = Part(f"water_tower_{seed}"); r = 1.7
    with p.at(loc=(0, 0, 3.0)): p.lathe([(.001, 0), (r, 0), (r, 3.2), (r * 1.06, 3.25), (.001, 4.3)], "wood", 16)
    for k in range(3): p.cyl((0, 0, 3.4 + k * 1.1), (0, 0, 3.47 + k * 1.1), r + .02, "steel", 16, caps=False)
    for a in range(4):
        x = 1.3 * math.cos(a * math.pi / 2 + .78); y = 1.3 * math.sin(a * math.pi / 2 + .78)
        p.bar((x, y, 0), (x, y, 3.0), .12, .12, "steel"); x2 = 1.3 * math.cos((a + 1) * math.pi / 2 + .78); y2 = 1.3 * math.sin((a + 1) * math.pi / 2 + .78)
        p.bar((x, y, .3), (x2, y2, 2.7), .05, .05, "steel"); p.bar((x, y, 2.9), (x2, y2, 2.9), .08, .1, "steel")
    return p.mesh()


@cached
def mast(h=9, seed=0):
    p = Part(f"mast_{h}_{seed}"); rnd = random.Random(seed)
    p.cyl((0, 0, 0), (0, 0, h), .06, "steel", 6, r1=.03)
    for i in range(rnd.randint(2, 4)):
        z = h * rnd.uniform(.45, .95); w = rnd.uniform(.5, 1.6); p.bar((-w, 0, z), (w, 0, z), .04, .04, "steel")
        for x in (-w, w): p.cyl((x, 0, z), (x, 0, z + .3), .02, "steel", 5)
    for a in (0, 2.1, 4.2): p.cyl((0, 0, h * .6), (1.8 * math.cos(a), 1.8 * math.sin(a), 0), .008, "rubber", 4, caps=False)
    return p.mesh()


@cached
def roof_box(w, d, h, seed=0):
    p = Part(f"roof_box_{seed}"); rnd = random.Random(seed)
    p.box(-w / 2, w / 2, -d / 2, d / 2, 0, h, "duct", .03)
    for i in range(int(h / .18) - 1): p.box(-w / 2 - .02, w / 2 + .02, -d / 2 - .02, -d / 2, .1 + i * .18, .2 + i * .18, "frame")
    p.cyl((w * .2, 0, h), (w * .2, 0, h + rnd.uniform(.6, 2.2)), .18, "rust", 10)
    return p.mesh()


# ------------------------------------------------------------------ ground props
@cached
def barrel(mat="barrel"):
    p = Part(f"barrel_{mat}"); r = .29
    prof = [(r - .012, 0), (r, .012)]
    for z in (.30, .59):
        prof += [(r, z - .025), (r + .012, z - .01), (r + .012, z + .01), (r, z + .025)]
    prof += [(r, .868), (r + .008, .88), (r - .02, .88), (r - .02, .86), (.001, .86)]
    p.lathe(prof, mat, 20); p.cyl((.17, 0, .86), (.17, 0, .875), .03, "steel", 8)
    return p.mesh()


@cached
def crate(w=1.0, d=.8, h=.7, seed=0):
    p = Part(f"crate_{seed}")
    p.box(-w / 2 + .02, w / 2 - .02, -d / 2 + .02, d / 2 - .02, .1, h - .02, "wood")
    for x in (-w / 2 + .05, w / 2 - .05):
        for y in (-d / 2, d / 2 - .025): p.box(x - .05, x + .05, y, y + .025, .1, h, "wood", .004)
    for z in (.1, h - .1):
        p.box(-w / 2, w / 2, -d / 2 - .01, -d / 2 + .02, z, z + .09, "wood", .004); p.box(-w / 2, w / 2, d / 2 - .02, d / 2 + .01, z, z + .09, "wood", .004)
        p.box(-w / 2 - .01, -w / 2 + .02, -d / 2, d / 2, z, z + .09, "wood", .004); p.box(w / 2 - .02, w / 2 + .01, -d / 2, d / 2, z, z + .09, "wood", .004)
    for x in (-w / 2 + .06, 0, w / 2 - .06): p.box(x - .05, x + .05, -d / 2, d / 2, 0, .1, "wood", .004)
    return p.mesh()


@cached
def gas_cylinder():
    p = Part("gas_cylinder")
    p.lathe([(.1, 0), (.115, .02), (.115, 1.15), (.09, 1.3), (.04, 1.36), (.04, 1.42), (.055, 1.43), (.055, 1.5), (.001, 1.5)], "pipe2", 14)
    return p.mesh()


@cached
def bollard():
    p = Part("bollard")
    p.lathe([(.17, 0), (.17, .08), (.135, .12), (.13, .95), (.15, .98), (.15, 1.04), (.12, 1.1), (.001, 1.13)], "concrete", 16)
    return p.mesh()


@cached
def cable_reel(r=.8, w=.7):
    p = Part("cable_reel")
    with p.at(Matrix.Translation((-w / 2, 0, r)) @ Matrix.Rotation(math.radians(90), 4, "Y")):
        p.lathe([(.08, 0), (r, 0), (r, .05), (r * .5, .05), (r * .5, w - .05), (r, w - .05), (r, w), (.08, w)], "wood", 20)
        p.lathe([(r * .5, .06), (r * .72, .08), (r * .72, w - .08), (r * .5, w - .06)], "rubber", 20)
    return p.mesh()


@cached
def rubble(seed=0, s=.25):
    p = Part(f"rubble_{seed}"); rnd = random.Random(seed)
    vs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (0, 1):
                vs.append((sx * s * rnd.uniform(.5, 1), sy * s * rnd.uniform(.4, 1), sz * s * rnd.uniform(.3, .8)))
    p.add(vs, [(0, 2, 6, 4), (1, 5, 7, 3), (0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6)], "concrete")
    return p.mesh()


@cached
def dumpster():
    p = Part("dumpster")
    p.prism([(0, .15), (1.9, .15), (2.05, 1.25), (-.15, 1.25)], -.6, .6, "pipe2", axis="Y")
    p.box(-.2, 2.1, -.65, .65, 1.25, 1.31, "pipe2", .01)
    with p.at(Matrix.Translation((0, 0, 1.31)) @ Matrix.Rotation(math.radians(-8), 4, "X")): p.box(-.18, 2.08, -.65, .65, 0, .04, "rust", .01)
    for x in (.15, 1.75):
        for y in (-.5, .5): p.cyl((x, y - .03, .08), (x, y + .03, .08), .08, "rubber", 10)
    for x in (.5, 1.4): p.box(x - .03, x + .03, -.63, -.6, .2, 1.2, "pipe2")
    return p.mesh()


@cached
def junction_cabinet(w=1.1, h=1.7, d=.45):
    p = Part("junction_cabinet")
    p.box(-w / 2, w / 2, -d, 0, .12, h, "duct", .015); p.box(-w / 2 + .03, w / 2 - .03, -d, 0, 0, .12, "concrete")
    p.box(-w / 2 + .04, -.01, -d - .012, -d, .2, h - .06, "duct", .006); p.box(.01, w / 2 - .04, -d - .012, -d, .2, h - .06, "duct", .006)
    for x in (-.08, .08): p.box(x - .012, x + .012, -d - .04, -d - .012, h * .5, h * .5 + .14, "steel")
    p.prism([(0, h), (0, h + .09), (-d - .05, h + .02), (-d - .05, h)], -w / 2 - .03, w / 2 + .03, "duct", axis="X")
    for i in range(4): p.box(-w / 2 + .12, -.1, -d - .016, -d - .01, h - .3 - i * .05, h - .28 - i * .05, "frame")
    for x in (-.3, 0, .3): p.pipe([(x, -d * .5, h), (x, -d * .5, h + .6), (x, -.04, h + .9), (x, -.04, h + 4.5)], .03, "pipe", 7)
    return p.mesh()


@cached
def transformer(seed=0):
    """Street transformer as in the right foreground of the street frame: a tank with fin banks, ribbed bushings on
    top, an expansion vessel on a pipe, flanged pipework."""
    p = Part(f"transformer_{seed}"); rnd = random.Random(seed); w, d, h = 2.3, 1.5, 1.75
    p.box(-w / 2, w / 2, -d / 2, d / 2, .25, h, "tank", .04); p.box(-w / 2 - .06, w / 2 + .06, -d / 2 - .06, d / 2 + .06, h, h + .07, "tank", .015)
    for x in (-w / 2 + .2, w / 2 - .2): p.ibeam((x, -d / 2 - .2, .12), (x, d / 2 + .2, .12), .24, .16, "steel")
    for side in (-1, 1):                                    # radiator fin banks on both long sides
        y = side * (d / 2 + .02); n = 22
        for i in range(n):
            x = -w / 2 + .18 + (w - .36) * i / (n - 1); p.box(x - .008, x + .008, y, y + side * .3, .5, h - .2, "tank")
        for z in (.55, h - .28): p.cyl((-w / 2 + .15, y + side * .15, z), (w / 2 - .15, y + side * .15, z), .05, "tank", 8)
    for i in range(3):                                      # bushings
        x = -.7 + i * .7; p.cyl((x, 0, h + .07), (x, 0, h + .2), .16, "tank", 12); p.insulator((x, 0, h + .2), (x, 0, h + .75), .11, "porcelain", 5)
        p.cyl((x, 0, h + .75), (x, 0, h + .88), .03, "steel", 6)
    p.pipe([(w / 2 - .3, d / 2 - .3, h + .07), (w / 2 - .3, d / 2 - .3, h + .45), (-w / 2 + .1, d / 2 - .3, h + .45)], .06, "rust", 8)
    with p.at(Matrix.Translation((-w / 2 - .1, d / 2 - .3, h + .45)) @ Matrix.Rotation(math.radians(90), 4, "Y")):
        p.lathe([(.001, 0), (.2, .04), (.23, .12), (.23, 1.5), (.2, 1.58), (.001, 1.62)], "rust", 14)
    for x in (-w / 2 + .2, w / 2 - .2):
        p.flange((x, -d / 2 - .34, .9), (1, 0, 0), .12, "rust")
    p.box(w / 2, w / 2 + .28, -.35, .35, .7, 1.5, "duct", .015)
    return p.mesh()


@cached
def insulator_stack(tiers=2, cols=2):
    """Two columns of big ribbed insulators on a low stand, as beside the transformer in the street frame (each
    column about 0.35 m across and 1.75 m tall)."""
    p = Part("insulator_stack")
    for c in range(cols):
        x = c * .4
        p.box(x - .16, x + .16, -.16, .16, 0, .25, "steel", .02)
        for t in range(tiers):
            z = .25 + t * .88; p.insulator((x, 0, z), (x, 0, z + .78), .19, "porcelain_dark", 6); p.cyl((x, 0, z + .78), (x, 0, z + .88), .1, "rust", 10)
        p.cyl((x, 0, .25 + tiers * .88), (x, 0, .25 + tiers * .88 + .2), .035, "steel", 6)
    p.bar((0, 0, .25 + tiers * .88 + .16), ((cols - 1) * .4, 0, .25 + tiers * .88 + .16), .05, .05, "steel")
    return p.mesh()


@cached
def flanged_pipe(L=3.0, r=.18, legs=True):
    """A horizontal run of heavy pipe with rusty flanges on stub legs (lies along local X at height 1.9)."""
    p = Part(f"flanged_pipe_{L:.1f}"); z = 1.9
    p.cyl((0, 0, z), (L, 0, z), r, "tank", 14)
    for x in (.0, L * .33, L * .66, L): p.flange((x, 0, z), (1, 0, 0), r * 1.5, "rust", .05)
    if legs:
        for x in (L * .18, L * .82): p.cyl((x, 0, 0), (x, 0, z - r), r * .55, "tank", 10); p.flange((x, 0, .03), (0, 0, 1), r * .95, "rust", .04)
    return p.mesh()


@cached
def grate(w=.55, l=.95):
    p = Part("grate")
    p.box(-w / 2 - .05, w / 2 + .05, -l / 2 - .05, -l / 2, -.03, .004, "steel"); p.box(-w / 2 - .05, w / 2 + .05, l / 2, l / 2 + .05, -.03, .004, "steel")
    p.box(-w / 2 - .05, -w / 2, -l / 2, l / 2, -.03, .004, "steel"); p.box(w / 2, w / 2 + .05, -l / 2, l / 2, -.03, .004, "steel")
    n = int(l / .055)
    for i in range(n): p.box(-w / 2, w / 2, -l / 2 + (i + .25) * l / n, -l / 2 + (i + .7) * l / n, -.03, .0, "steel")
    p.quad((-w / 2, -l / 2, -.12), (w / 2, -l / 2, -.12), (w / 2, l / 2, -.12), (-w / 2, l / 2, -.12), "black")
    return p.mesh()


@cached
def manhole(r=.38):
    p = Part("manhole"); p.lathe([(.001, .006), (r * .9, .006), (r * .92, .0), (r, .0), (r + .06, .004), (r + .07, -.01)], "steel", 20)
    for i in range(5): p.box(-r * .6, r * .6, -r * .5 + i * r * .25 - .012, -r * .5 + i * r * .25 + .012, .006, .011, "steel")
    return p.mesh()


# ------------------------------------------------------------------ small wall hardware (second pass: the frame's walls
# are covered in it; none of it is readable piece by piece, so these are the ordinary things such walls carry)
@cached
def vent_fan(r=.45, seed=0):
    """A wall fan: square plate, round housing, blades, a cross guard."""
    p = Part(f"vent_fan_{r:.2f}_{seed}"); rnd = random.Random(seed)
    p.box(-r - .12, r + .12, -.04, .02, -r - .12, r + .12, "duct", .01)
    with p.at(Matrix.Rotation(math.radians(90), 4, "X")): p.lathe([(r, .0), (r, .26), (r - .04, .26), (r - .04, .03)], "duct", 18)
    p.cyl((0, -.05, 0), (0, -.06, 0), r - .05, "black", 16)
    a0 = rnd.uniform(0, 1)
    for k in range(5):
        with p.at(Matrix.Rotation(a0 + k * 2 * math.pi / 5, 4, "Y") @ Matrix.Translation((0, -.14, 0)) @ Matrix.Rotation(.5, 4, "Z")): p.box(.04, r - .07, -.006, .006, -.07, .07, "frame")
    p.cyl((0, -.08, 0), (0, -.2, 0), .06, "steel", 8)
    for a in (0, math.pi / 2, math.pi / 4, 3 * math.pi / 4): p.bar((-r * math.cos(a), -.27, -r * math.sin(a)), (r * math.cos(a), -.27, r * math.sin(a)), .015, .015, "steel")
    for rr in (r * .5, r * .97):
        with p.at(Matrix.Translation((0, -.27, 0)) @ Matrix.Rotation(math.radians(90), 4, "X")): p.lathe([(rr - .012, -.008), (rr + .012, -.008), (rr + .012, .008), (rr - .012, .008)], "steel", 18)
    return p.mesh()


@cached
def vent_hood(w=.8, seed=0):
    p = Part(f"vent_hood_{w:.1f}_{seed}"); h = w * .8
    p.prism([(0, 0), (0, h), (-.18, h), (-.5, h * .35), (-.5, 0)], -w / 2, w / 2, "duct", axis="X")
    for i in range(int(h * .35 / .06)): p.box(-w / 2 + .04, w / 2 - .04, -.52, -.5, .03 + i * .06, .06 + i * .06, "frame")
    p.box(-w / 2 - .03, w / 2 + .03, -.03, .02, -.03, h + .03, "duct", .01)
    return p.mesh()


@cached
def rail(L, seed=0):
    """A railing along a ledge: posts every 1.1 m, a top rail and a knee rail."""
    p = Part(f"rail_{L:.1f}"); n = max(1, round(L / 1.1))
    for i in range(n + 1): p.cyl((i * L / n, -.06, 0), (i * L / n, -.06, 1.05), .02, "steel", 6, caps=False)
    for z in (.55, 1.05): p.cyl((0, -.06, z), (L, -.06, z), .022, "steel", 6, caps=False)
    return p.mesh()


@cached
def catwalk(L, seed=0):
    """A grated walkway on brackets with a railing on its open side."""
    p = Part(f"catwalk_{L:.1f}_{seed}"); d = .95
    p.box(0, L, -d, 0, -.04, 0, "grate"); p.bar((0, -d, -.07), (L, -d, -.07), .05, .1, "steel"); p.bar((0, -.02, -.07), (L, -.02, -.07), .05, .1, "steel")
    n = max(1, round(L / 2.4))
    for i in range(n + 1): p.prism([(0, -.04), (0, -.75), (-.06, -.75), (-d, -.12), (-d, -.04)], i * L / n - .03, i * L / n + .03, "steel", axis="X")
    m = max(1, round(L / 1.2))
    for i in range(m + 1): p.cyl((i * L / m, -d + .03, 0), (i * L / m, -d + .03, 1.05), .02, "steel", 6, caps=False)
    for z in (.5, 1.05): p.cyl((0, -d + .03, z), (L, -d + .03, z), .022, "steel", 6, caps=False)
    p.box(0, L, -d, -d + .012, 0, .1, "steel")
    for x in (0.02, L - .02):
        for z in (.5, 1.05): p.cyl((x, -d + .03, z), (x, 0, z), .02, "steel", 6, caps=False)
    return p.mesh()


@cached
def ladder(H, seed=0):
    """A fixed ladder with a safety cage from 2.4 m up."""
    p = Part(f"ladder_{H:.0f}"); w = .42; off = .22
    for x in (-w / 2, w / 2): p.bar((x, -off, 0), (x, -off, H), .05, .02, "steel")
    for i in range(int(H / .3)): p.cyl((-w / 2, -off, .3 + i * .3), (w / 2, -off, .3 + i * .3), .012, "steel", 5, caps=False)
    z = 1.0
    while z < H:
        for x in (-w / 2, w / 2): p.bar((x, 0, z), (x, -off, z), .03, .03, "steel")
        z += 2.4
    z = 2.4
    while z < H - .2:
        pts = [(-.36 * math.cos(math.pi * k / 8), -off - .72 * math.sin(math.pi * k / 8), z) for k in range(9)]
        p.sweep(pts, .012, "steel", 5); z += 1.1
    for k in (2, 4, 6):
        a = math.pi * k / 8; p.cyl((-.36 * math.cos(a), -off - .72 * math.sin(a), 2.4), (-.36 * math.cos(a), -off - .72 * math.sin(a), H - .2), .01, "steel", 5, caps=False)
    return p.mesh()


@cached
def box_cluster(seed=0):
    """Switch boxes, meters and their conduits."""
    p = Part(f"box_cluster_{seed}"); rnd = random.Random(seed); x = 0
    for i in range(rnd.randint(2, 5)):
        w = rnd.uniform(.25, .7); h = rnd.uniform(.3, .9); d = rnd.uniform(.12, .3); z = rnd.uniform(0, .5)
        p.box(x, x + w, -d, 0, z, z + h, rnd.choice(("duct", "pipe", "rust", "steel")), .012); p.box(x + .03, x + w - .03, -d - .01, -d, z + .03, z + h - .03, "duct", .005)
        p.cyl((x + w * .8, -d - .01, z + h * .5), (x + w * .8, -d - .04, z + h * .5), .015, "steel", 6)
        if rnd.random() < .7: p.pipe([(x + w / 2, -d / 2, z + h), (x + w / 2, -d / 2, z + h + rnd.uniform(.4, 2.5)), (x + w / 2, .05, z + h + rnd.uniform(2.6, 3.0))], .02, "pipe", 6)
        if rnd.random() < .5: p.pipe([(x + w * .3, -d / 2, z), (x + w * .3, -d / 2, z - rnd.uniform(.3, 1.2)), (x + w * .3 + .4, -d / 2, z - 1.3)], .018, "rubber", 6)
        x += w + rnd.uniform(.03, .2)
    return p.mesh()


@cached
def stack(H, r=.12, seed=0):
    """An exhaust pipe out of the wall and up, with a rain cap."""
    p = Part(f"stack_{H:.0f}_{seed}"); o = r + .25
    p.pipe([(0, .1, 0), (0, -o, 0), (0, -o, H)], r, "rust", 10, bend=r * 2)
    with p.at(loc=(0, -o, H)): p.lathe([(r * 1.9, .05), (r * 1.2, .22), (.01, .26)], "rust", 10); p.cyl((0, 0, -.02), (0, 0, .1), r * .5, "steel", 6)
    z = 1.5
    while z < H: p.box(-r - .02, r + .02, -o - r - .02, 0, z, z + .04, "steel"); z += 2.5
    return p.mesh()


@cached
def dish(r=.5, seed=0):
    p = Part(f"dish_{r:.1f}_{seed}"); rnd = random.Random(seed)
    p.pipe([(0, 0, 0), (0, -.5, 0), (0, -.5, .4)], .03, "steel", 6)
    with p.at(Matrix.Translation((0, -.5, .45)) @ Matrix.Rotation(rnd.uniform(-.6, .6), 4, "Z") @ Matrix.Rotation(math.radians(55), 4, "X")):
        p.lathe([(.02, 0), (r * .5, .04), (r * .85, .13), (r, .22), (r, .24), (r * .85, .15), (r * .5, .06), (.02, .02)], "duct", 14); p.cyl((0, 0, 0), (0, 0, r * .8), .012, "steel", 5)
    return p.mesh()


@cached
def floodlight(col="lamp", seed=0):
    """A lamp on an arm, throwing its light down the wall and onto the street."""
    p = Part(f"floodlight_{col}_{seed}")
    p.pipe([(0, 0, 0), (0, -.9, .15)], .025, "steel", 6); p.bar((0, 0, -.4), (0, -.6, .08), .02, .02, "steel")
    with p.at(Matrix.Translation((0, -.95, .12)) @ Matrix.Rotation(math.radians(-35), 4, "X")):
        p.box(-.16, .16, -.1, .1, -.08, .06, "steel", .01); p.box(-.13, .13, -.08, .08, -.086, -.08, col)
    return p.mesh()


@cached
def pipe_rack(L, seed=0):
    """Pipes run along a wall on brackets: mixed sizes, flanges, a valve or two."""
    p = Part(f"pipe_rack_{L:.0f}_{seed}"); rnd = random.Random(seed); z = 0
    for i in range(rnd.randint(2, 5)):
        r = rnd.choice((.03, .045, .06, .09, .13)); z += r; mat = rnd.choice(("pipe", "rust", "pipe2", "duct")); y = -r - .12
        p.cyl((0, y, z), (L, y, z), r, mat, 10 if r > .05 else 7)
        if r > .05:
            x = rnd.uniform(.5, 3)
            while x < L: p.flange((x, y, z), (1, 0, 0), r * 1.5, mat, .03); x += rnd.uniform(3, 6)
            if rnd.random() < .6:
                xv = rnd.uniform(1, L - 1); p.box(xv - r * 1.3, xv + r * 1.3, y - r * 1.2, y + r * 1.2, z - r * 1.2, z + r * 1.2, mat, .01); p.cyl((xv, y - r * 1.2, z), (xv, y - r * 1.2 - .25, z), .015, "steel", 6); p.cyl((xv, y - r * 1.2 - .25, z), (xv, y - r * 1.2 - .28, z), r * 1.6, "rust", 10)
        z += r + .04
    x = .4
    while x < L: p.box(x - .025, x + .025, -.4, 0, -.05, 0, "steel"); p.box(x - .02, x + .02, -.03, 0, -.5, z + .05, "steel"); x += 2.2
    return p.mesh()


@cached
def heap(seed=0, r=.9):
    """A low heap of mud and dirt against a kerb or a wall."""
    p = Part(f"heap_{seed}"); rnd = random.Random(seed); n = 12; rings = 4; vs = [(0, 0, r * rnd.uniform(.07, .13))]; fs = []
    for j in range(1, rings + 1):
        for k in range(n):
            a = 2 * math.pi * k / n; rr = r * j / rings * rnd.uniform(.8, 1.2); vs.append((rr * math.cos(a), rr * math.sin(a) * rnd.uniform(.6, .8), max(0, vs[0][2] * (1 - (j / rings) ** 1.5) * rnd.uniform(.7, 1.2)) - (.02 if j == rings else 0)))
    for k in range(n): fs.append((0, 1 + k, 1 + (k + 1) % n))
    for j in range(rings - 1):
        for k in range(n): fs.append((1 + j * n + k, 1 + (j + 1) * n + k, 1 + (j + 1) * n + (k + 1) % n, 1 + j * n + (k + 1) % n))
    p.add(vs, fs, "mud", True)
    return p.mesh()
