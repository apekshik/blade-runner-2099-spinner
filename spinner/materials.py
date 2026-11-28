# materials.py: the surface pass.  Procedural shaders in object space, so they need no UVs and survive a rebuild:
#   painted skin: patchwork of plates in slightly different tones with dark joints, sun-faded areas, tan dust settled on
#   upward faces and in the lee of edges, rain streaks down upright faces, chips to bare metal along convex edges,
#   grime in crevices, fine scratches in the gloss, shallow dents.  Variants: hull grey-green, oxide red trim, teal liners.
#   bare metals (brushed cabin alloy, worn steel), pleated oxblood leather, seat shell, rubber, black mechanicals,
#   glass, lamps, and the lit displays (textures/screens.png).
# Every material ends in four reroutes named bk_col, bk_rough, bk_metal, bk_emit; bake.py reads those to write the
# texture sets that go to Houdini.
import bpy, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
WEARJ = os.path.join(HERE, "textures", "cabin_wear.json")


def wear_group():
    """The cabin's dirt field as a node group.  wear_cabin.py writes it from AnyWreck's masks: a grid of 1 cm cells over the
    cabin, stored slice by slice in two images.  It is looked up at the point's rest position (the rest_p attribute), blended
    between the two nearest slices.  Outputs rust, grime, edge, streak, soil, wet (0..1) and on: 1 on cabin parts, 0 elsewhere."""
    ng = bpy.data.node_groups.get("cabin_wear")
    if ng: return ng
    if not os.path.exists(WEARJ): return None
    J = json.load(open(WEARJ))
    ng = bpy.data.node_groups.new("cabin_wear", "ShaderNodeTree")
    for nm in ("rust", "grime", "edge", "streak", "soil", "wet", "on"): ng.interface.new_socket(nm, in_out="OUTPUT", socket_type="NodeSocketFloat")
    g = G.__new__(G); g.nt = ng
    out = g.new("NodeGroupOutput")
    rp = g.new("ShaderNodeAttribute"); rp.attribute_name = "rest_p"
    cb = g.new("ShaderNodeAttribute"); cb.attribute_name = "cabin"
    sub = g.new("ShaderNodeVectorMath", operation="SUBTRACT"); g.link(rp.outputs["Vector"], sub.inputs[0]); sub.inputs[1].default_value = J["lo"]
    scl = g.new("ShaderNodeVectorMath", operation="SCALE"); g.link(sub.outputs[0], scl.inputs[0]); scl.inputs["Scale"].default_value = 1 / J["voxel"]
    sp = g.new("ShaderNodeSeparateXYZ"); g.link(scl.outputs[0], sp.inputs[0])
    nx, ny, nz, T, R = J["nx"], J["ny"], J["nz"], J["cols"], J["rows"]
    lim = lambda v, a, b: g.math("MINIMUM", g.math("MAXIMUM", v, a), b)
    x = lim(sp.outputs[0], .5, nx - .5); y = lim(sp.outputs[1], .5, ny - .5)             # half a cell in from the tile edge: no bleed between slices
    zf = lim(g.math("SUBTRACT", sp.outputs[2], .5), 0.0, nz - 1.0)
    z0 = g.math("FLOOR", zf); t = g.math("SUBTRACT", zf, z0); z1 = g.math("MINIMUM", g.math("ADD", z0, 1.0), nz - 1.0)

    def uv(z):
        row = g.math("FLOOR", g.math("DIVIDE", g.math("ADD", z, .5), float(T))); col = g.math("SUBTRACT", z, g.math("MULTIPLY", row, float(T)))
        u = g.math("DIVIDE", g.math("ADD", g.math("MULTIPLY", col, float(nx)), x), float(T * nx))
        v = g.math("DIVIDE", g.math("ADD", g.math("MULTIPLY", row, float(ny)), y), float(R * ny))
        c = g.new("ShaderNodeCombineXYZ"); g.link(u, c.inputs[0]); g.link(v, c.inputs[1]); return c.outputs[0]
    u0, u1 = uv(z0), uv(z1); k = 0
    for fn in ("cabin_wear_a.png", "cabin_wear_b.png"):
        img = bpy.data.images.load(os.path.join(HERE, "textures", fn), check_existing=True); img.reload(); img.colorspace_settings.name = "Non-Color"
        two = []
        for u in (u0, u1):
            im = g.new("ShaderNodeTexImage"); im.image = img; im.interpolation = "Linear"; im.extension = "EXTEND"; g.link(u, im.inputs[0]); two.append(im.outputs["Color"])
        sep = g.new("ShaderNodeSeparateColor"); g.link(g.mix(t, two[0], two[1]), sep.inputs[0])
        for i in range(3): g.link(sep.outputs[i], out.inputs[k]); k += 1
    g.link(cb.outputs["Fac"], out.inputs[6])
    return ng


def _wearspec(kind, base, rusty):
    """What each of AnyWreck's masks does to a kind of surface: (mask, colour, weight, roughness, metallic or None to leave it).
    Read off the photographs of the prop's cabin (refs/ref_7.jpg, refs/ref_15.jpg): black-brown grime packed into corners and
    round fittings, alloy tarnished in blotches and rubbed bright on its edges, leather pale on the crowns and dark between
    them, tan dust lying on every upward face and in every recess of the trim, dried run marks down the upright faces."""
    GR, DU = (.026, .023, .020), (.36, .32, .26)
    if kind == "metal":
        st = (.21, .09, .04) if rusty else (base[0] * .40, base[1] * .34, base[2] * .27)
        return [("stain", st, .85, .74, 0.0 if rusty else .45), ("streak", (.05, .042, .034), .9, .68, .3), ("edge", [min(1.0, c * 1.55) for c in base], .8, .20, 1.0),
                ("grime", GR, .95, .84, .1), ("dust", DU, .8, .93, .1)]
    if kind == "leather":
        return [("stain", (.035, .012, .010), .65, .62, None), ("streak", (.03, .012, .01), .25, .6, None), ("edge", (.34, .13, .10), .7, .36, None),
                ("grime", (.018, .007, .006), .9, .78, None), ("dust", (.30, .24, .19), .55, .90, None)]
    if kind == "paint":
        return [("stain", (.17, .11, .065), .7, .70, 0.0), ("streak", (.045, .04, .034), .7, .66, 0.0), ("edge", (.52, .52, .50), .75, .34, 1.0),
                ("grime", GR, .95, .86, 0.0), ("dust", DU, .85, .93, 0.0)]
    if sum(base) / 3 < .09:      # black plastic and rubber: dirt shows on it as dried grey mud and dust, wear as a grey scuff
        return [("stain", (.11, .095, .075), .5, .80, None), ("streak", (.10, .09, .075), .5, .75, None), ("edge", [c * 1.5 + .045 for c in base], .7, .32, None),
                ("grime", (.07, .06, .05), .7, .90, None), ("dust", DU, .8, .93, None)]
    return [("stain", (.22, .15, .08), .75, .70, None), ("streak", (.09, .07, .05), .9, .66, None), ("edge", [c * .55 for c in base], .7, .40, None),
            ("grime", (.035, .03, .026), .95, .85, None), ("dust", (.38, .34, .28), .85, .93, None)]


class G:
    def __init__(s, m):
        m.use_nodes = True; s.m = m; s.nt = m.node_tree; s.nt.nodes.clear()
        s.P = s.new("ShaderNodeTexCoord").outputs["Object"]
        s.geo = s.new("ShaderNodeNewGeometry")

    def new(s, t, **kw):
        n = s.nt.nodes.new(t)
        for k, v in kw.items(): setattr(n, k, v)
        return n

    def link(s, a, b): s.nt.links.new(a, b)

    def set(s, sock, v):
        if isinstance(v, bpy.types.NodeSocket): s.nt.links.new(v, sock)
        elif isinstance(v, (tuple, list)): sock.default_value = tuple(v) if len(v) == len(sock.default_value) else tuple(v)[:len(sock.default_value)]
        else: sock.default_value = v

    def math(s, op, a, b=None, clamp=False):
        n = s.new("ShaderNodeMath", operation=op, use_clamp=clamp); s.set(n.inputs[0], a)
        if b is not None: s.set(n.inputs[1], b)
        return n.outputs[0]

    def mix(s, f, a, b, blend="MIX"):
        n = s.new("ShaderNodeMix", data_type="RGBA", blend_type=blend); n.clamp_factor = True
        s.set(n.inputs[0], f)
        for i, v in ((6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): s.link(v, n.inputs[i])
            else: n.inputs[i].default_value = tuple(v) + ((1,) if len(v) == 3 else ())
        return n.outputs[2]

    def mixf(s, f, a, b):
        n = s.new("ShaderNodeMix", data_type="FLOAT"); n.clamp_factor = True
        s.set(n.inputs[0], f); s.set(n.inputs[2], a); s.set(n.inputs[3], b); return n.outputs[0]

    def ramp(s, x, a, b, c=0.0, d=1.0, smooth=True):
        n = s.new("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP" if smooth else "LINEAR"); n.clamp = True
        s.set(n.inputs[0], x)
        for i, v in enumerate((a, b, c, d)): n.inputs[1 + i].default_value = v
        return n.outputs[0]

    def mapping(s, scale, off=(0, 0, 0), rot=(0, 0, 0), vec=None):
        n = s.new("ShaderNodeMapping"); s.link(vec or s.P, n.inputs[0])
        n.inputs["Scale"].default_value = scale if isinstance(scale, tuple) else (scale,) * 3
        n.inputs["Location"].default_value = off; n.inputs["Rotation"].default_value = rot
        return n.outputs[0]

    def noise(s, scale, detail=4, rough=0.55, vec=None, off=(0, 0, 0), dist=0.0):
        n = s.new("ShaderNodeTexNoise")
        s.link(vec if vec is not None else s.mapping(1.0, off), n.inputs["Vector"])
        n.inputs["Scale"].default_value = scale; n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough; n.inputs["Distortion"].default_value = dist
        return n.outputs[0]

    def ao(s, inside, dist, samples=8):
        n = s.new("ShaderNodeAmbientOcclusion", inside=inside, only_local=True, samples=samples)
        n.inputs["Distance"].default_value = dist; return n.outputs["AO"]

    def nz(s):
        n = s.new("ShaderNodeSeparateXYZ"); s.link(s.geo.outputs["True Normal"], n.inputs[0]); return n.outputs["Z"]

    def wz(s):
        n = s.new("ShaderNodeSeparateXYZ"); s.link(s.geo.outputs["Position"], n.inputs[0]); return n.outputs["Z"]

    def wear(s, col, rough, metal, kind, base, rusty=False, cav=None, rub=None):
        """AnyWreck's dirt, laid over a finished cabin surface.  Its masks say where on the scale of a hand's width (low down,
        in the seat buckets, on the dash top); they are a centimetre coarse, so each is broken up with noise of its own, and
        the shader's own fine masks decide where inside that: cav (hollows, where dirt packs in) and rub (crowns and edges
        that get wiped by whatever touches them).  Outside the cabin the masks are 0 and nothing changes."""
        ng = wear_group()
        if ng is None: return col, rough, metal
        n = s.new("ShaderNodeGroup"); n.node_tree = ng; o = n.outputs; on = o["on"]
        nb = s.noise(21, 5, .65, dist=.8, off=(3, 1, 5)); nb2 = s.noise(6.5, 5, .65, dist=.6, off=(7, 2, 1)); nf = s.noise(150, 3, .6, off=(1, 6, 2)); big = s.noise(2.4, 4, .6, off=(4, 9, 2))
        add = lambda *t: t[0] if len(t) == 1 else s.math("ADD", t[0], add(*t[1:]))
        mul = lambda a, b: s.math("MULTIPLY", a, b)
        nz_ = lambda x, k: mul(s.math("SUBTRACT", x, .5), k)
        cv = cav if cav is not None else 0.0; rb = rub if rub is not None else 0.0
        lane = s.ramp(s.noise(1.0, 4, .65, vec=s.mapping((70, 70, 1.2), (2, 3, 0))), .42, .70)       # run marks are narrow and go straight down
        up = s.ramp(s.nz(), .25, .9)
        srust = add(o["rust"], nz_(nb2, .7))
        # thresholds sit low on the field as AnyWreck leaves it at wear 0.6, so about half of every cabin surface carries something: grime is 0.15 at its median and 0.4 at its ninetieth percentile,
        # rust 0.3 and 0.5, edge wear 0 and 0.04, run marks 0 and 0.2, soil 0 and 0.56
        masks = {"grime": mul(s.ramp(add(o["grime"], mul(cv, .70), nz_(nb, .6)), .18, .50), on),
                 "stain": mul(s.ramp(srust, .20, .48), on), "stain2": mul(s.ramp(srust, .36, .60), on),
                 "edge": mul(s.ramp(add(mul(o["edge"], 4.0), mul(rb, add(.30, mul(o["edge"], 4.0))), nz_(nf, .45)), .34, .66), on),
                 "streak": mul(mul(s.ramp(o["streak"], .02, .18), lane), on),
                 "dust": mul(s.ramp(add(o["soil"], mul(mul(o["wet"], up), .45), nz_(nb, .6), nz_(big, .7), mul(cv, .30), mul(rb, -.5)), .15, .60), on)}
        dvar = s.ramp(nb2, .30, .70)                                                                  # dust is not one colour: paler where it is dry and thick, darker where it is trodden in
        for nm, c, w, r, mt in _wearspec(kind, base, rusty):
            f = s.math("MULTIPLY", masks[nm], w * WEAR_AMOUNT, clamp=True)
            if nm == "dust": c = s.mix(dvar, [v * .42 for v in c], c)
            col = s.mix(f, col, c); rough = s.mixf(f, rough, r)
            if mt is not None: metal = s.mixf(f, metal, mt)
            if nm == "stain":                                                                         # the middle of a stain is darker than its edge
                col = s.mix(s.math("MULTIPLY", masks["stain2"], w * .6 * WEAR_AMOUNT, clamp=True), col, [v * .5 for v in c])
        return col, rough, metal

    def finish(s, col, rough, metal=0.0, height=None, bump=0.3, emit=None, emit_strength=0.0, bump_dist=0.002, extra=None, wear=None, base=(.5, .5, .5), rusty=False, cav=None, rub=None):
        if wear: col, rough, metal = s.wear(col, rough, metal, wear, base, rusty, cav, rub)
        b = s.new("ShaderNodeBsdfPrincipled"); out = s.new("ShaderNodeOutputMaterial")

        def rr(name, v, color):
            r = s.new("NodeReroute"); r.name = r.label = name
            if not isinstance(v, bpy.types.NodeSocket):
                if color:
                    c = s.new("ShaderNodeRGB"); c.outputs[0].default_value = tuple(v) + ((1,) if len(v) == 3 else ()); v = c.outputs[0]
                else:
                    c = s.new("ShaderNodeValue"); c.outputs[0].default_value = v; v = c.outputs[0]
            s.link(v, r.inputs[0]); return r.outputs[0]
        col = rr("bk_col", col, True); rough = rr("bk_rough", rough, False); metal = rr("bk_metal", metal, False)
        emit = rr("bk_emit", emit if emit is not None else (0, 0, 0), True)
        s.link(col, b.inputs["Base Color"]); s.link(rough, b.inputs["Roughness"]); s.link(metal, b.inputs["Metallic"])
        if emit_strength > 0:
            s.link(emit, b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = emit_strength
        s.m["emit_strength"] = emit_strength
        if height is not None:
            bm = s.new("ShaderNodeBump"); bm.inputs["Strength"].default_value = bump; bm.inputs["Distance"].default_value = bump_dist
            s.link(height, bm.inputs["Height"]); s.link(bm.outputs[0], b.inputs["Normal"])
        for k, v in (extra or {}).items(): s.set(b.inputs[k], v)
        s.link(b.outputs[0], out.inputs[0]); b.name = "bsdf"
        return b


def painted(m, base, dustcol=(.40, .355, .28), dust=0.6, chips=0.6, streaks=0.5, patch=0.35, rough=0.58, grime=0.6, fade=0.4, seed=0.0, bare=(.55, .55, .53), decals=(), wear=False):
    g = G(m); o = (seed * 3.1, seed * 1.7, seed * 2.3)
    # plates: cube cells, a random tone per cell, a dark joint where two cells meet
    def vor(feat):
        n = g.new("ShaderNodeTexVoronoi", feature=feat, distance="CHEBYCHEV"); n.inputs["Scale"].default_value = 2.3
        g.link(g.mapping((1.0, 1.3, 1.9), o), n.inputs["Vector"]); return n
    v1 = vor("F1"); v2 = vor("F2")
    cellr = g.new("ShaderNodeSeparateColor"); g.link(v1.outputs["Color"], cellr.inputs[0])
    pm = g.ramp(g.noise(0.8, 2, .5, off=(o[0] + 5, o[1], o[2])), .50, .60)            # plates only show in patches of the skin
    seam = g.math("MULTIPLY", g.ramp(g.math("SUBTRACT", v2.outputs["Distance"], v1.outputs["Distance"]), 0.0, 0.006, 1.0, 0.0), pm)
    n_big = g.noise(1.3, 3, .5, off=o); n_med = g.noise(7, 5, .6, off=o); n_fine = g.noise(60, 4, .6, off=o); n_micro = g.noise(380, 2, .5)
    col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(cellr.outputs[0], .4, 1.0), pm), patch * 1.6), base, [min(1, c * 1.3 + .03) for c in base])
    col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(cellr.outputs[1], .6, .95), pm), patch * 1.2), col, [c * .62 for c in base])
    col = g.mix(g.math("MULTIPLY", g.ramp(n_big, .35, .75), fade), col, [min(1, c * 1.25 + .06) for c in (sum(base) / 3,) * 3])     # sun fade towards grey
    col = g.mix(g.ramp(g.noise(2.1, 4, .6, off=(o[0] + 9, o[1], o[2])), .3, .75, 0.0, 0.45), col, [c * .5 for c in base])            # darker, older areas
    # stencilled markings, projected along one axis; chips, dust and grime go over them
    if decals:
        sp = g.new("ShaderNodeSeparateXYZ"); g.link(g.P, sp.inputs[0]); X, Y, Z = sp.outputs
        for img, c, axis, w, h, depth in decals:
            if axis == "z":
                u = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", X, c[0]), -1 / w), .5); v = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", Y, c[1]), -1 / h), .5)
                near = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", Z, c[2])), depth)
            else:
                sg = 1 if axis == "x+" else -1
                u = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", Y, c[1]), sg / w), .5); v = g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", Z, c[2]), 1 / h), .5)
                near = g.math("LESS_THAN", g.math("ABSOLUTE", g.math("SUBTRACT", X, c[0])), depth)
            cv = g.new("ShaderNodeCombineXYZ"); g.link(u, cv.inputs[0]); g.link(v, cv.inputs[1])
            im = g.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(os.path.join(HERE, "textures", img + ".png"), check_existing=True); im.extension = "CLIP"
            g.link(cv.outputs[0], im.inputs[0])
            col = g.mix(g.math("MULTIPLY", g.math("MULTIPLY", im.outputs["Alpha"], near), .8), col, (.70, .68, .60))
    # chips to bare metal on convex edges
    convex = g.ramp(g.ao(True, 0.004, 12), 0.985, 0.80, 0, 1)
    ci = g.math("ADD", g.math("MULTIPLY", convex, 0.75), g.math("ADD", g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .9), g.math("MULTIPLY", g.math("SUBTRACT", n_fine, .5), .5)))
    chip = g.math("MULTIPLY", g.ramp(ci, 0.50, 0.56), chips, clamp=True)
    halo = g.math("MULTIPLY", g.ramp(ci, 0.36, 0.56), chips, clamp=True)
    scuff = g.math("MULTIPLY", g.ramp(g.noise(22, 6, .7, off=o, dist=1.5), .70, .78), chips * .6)                       # isolated scuffs away from edges
    chip = g.math("MAXIMUM", chip, scuff)
    col = g.mix(g.math("MULTIPLY", g.math("SUBTRACT", halo, chip), 0.5), col, [c * .6 for c in base])
    col = g.mix(chip, col, g.mix(g.ramp(n_fine, .3, .7), bare, (.20, .15, .11)))
    # grime in crevices and along the plate joints
    cav = g.ramp(g.ao(False, 0.06), 0.9, 0.3, 0, 1)
    gm = g.math("MULTIPLY", g.ramp(g.math("ADD", cav, g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .6)), .2, .8), grime, clamp=True)
    col = g.mix(gm, col, (.035, .03, .025))
    col = g.mix(g.math("MULTIPLY", seam, 0.7), col, (.03, .028, .025))
    # brown staining that pools low and in the lee of edges
    stn = g.math("MULTIPLY", g.ramp(g.math("ADD", g.math("MULTIPLY", cav, .6), g.noise(2.6, 5, .65, off=o, dist=.8)), .40, .70), grime * .85, clamp=True)
    col = g.mix(stn, col, (.16, .10, .06))
    # rain streaks on upright faces, dust on upward faces and low down
    nzv = g.nz(); upright = g.math("SUBTRACT", 1.0, g.math("ABSOLUTE", nzv))
    st = g.noise(1.0, 5, .65, vec=g.mapping((42, 42, 1.4), o))
    stm = g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(st, .44, .72), upright), streaks)
    col = g.mix(stm, col, g.mix(g.ramp(g.noise(3, 2, .5, off=o), .35, .65), [c * .35 for c in base], dustcol))
    up = g.ramp(nzv, 0.15, 0.9)
    dm = g.math("ADD", g.math("MULTIPLY", up, 0.75), g.math("MULTIPLY", g.ramp(g.wz(), 0.75, 0.15), 0.35))
    dm = g.math("MULTIPLY", g.ramp(g.math("ADD", dm, g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), 1.1)), .25, .85), dust, clamp=True)
    dm = g.math("MAXIMUM", dm, g.math("MULTIPLY", g.ramp(g.noise(1.7, 5, .6, off=(o[0], o[1] + 3, o[2])), .42, .72), dust * .6))
    col = g.mix(dm, col, dustcol)
    # roughness: gloss broken by scratches, dust and grime are dull, bare metal is brighter
    scr = g.noise(1.0, 3, .6, vec=g.mapping((3, 90, 90), o, rot=(0.3, 0.2, 0.5)))
    r = g.math("ADD", rough, g.math("MULTIPLY", g.math("SUBTRACT", n_fine, .5), .25))
    r = g.math("ADD", r, g.math("MULTIPLY", g.ramp(scr, .6, .75), .15))
    r = g.mixf(chip, r, 0.38); r = g.mixf(gm, r, 0.9); r = g.mixf(dm, r, 0.92)
    r = g.ramp(r, 0, 1, 0.08, 1.0, smooth=False)
    mt = g.mixf(dm, g.mixf(gm, chip, 0.0), 0.0)
    # height: joints and chips sit below the paint, the coat is slightly lumpy, plates are faintly dished
    h = g.math("ADD", g.math("MULTIPLY", n_micro, .08), g.math("MULTIPLY", n_fine, .12))
    h = g.math("SUBTRACT", h, g.math("MULTIPLY", seam, 1.0)); h = g.math("SUBTRACT", h, g.math("MULTIPLY", chip, .5))
    h = g.math("ADD", h, g.math("MULTIPLY", n_big, 1.2)); h = g.math("ADD", h, g.math("MULTIPLY", dm, .15))
    g.finish(col, r, mt, h, bump=0.55, bump_dist=0.0016, wear="paint" if wear else None, base=base, cav=cav, rub=convex)


def metal(m, base=(.60, .60, .58), rough=0.42, grime=0.6, rust=0.0, brushed=True, dust=0.25, floor=0.0, edge=0.0, patina=0.0, cast=0.0, handled=0.0, metallic=1.0, bump=None):
    g = G(m)
    n_med = g.noise(9, 5, .6); n_fine = g.noise(70, 3, .6)
    br = g.noise(1.0, 3, .6, vec=g.mapping((4, 160, 160) if brushed else (40, 40, 40), rot=(.2, .1, .3)))
    col = g.mix(g.ramp(n_med, .3, .7), [c * .78 for c in base], base)
    col = g.mix(g.math("MULTIPLY", g.ramp(br, .3, .7), .25), col, [min(1, c * 1.2) for c in base])
    cav = g.ramp(g.ao(False, 0.05), 0.9, 0.35, 0, 1)
    gm = g.math("MULTIPLY", g.ramp(g.math("ADD", cav, g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .7)), .25, .8), grime, clamp=True)
    col = g.mix(gm, col, (.03, .027, .024))
    rm = g.math("MULTIPLY", g.ramp(g.noise(14, 6, .7, dist=1.0), .62, .74), rust) if rust > 0 else 0.0
    if rust > 0: col = g.mix(rm, col, (.22, .09, .04))
    dm = g.math("MULTIPLY", g.ramp(g.math("ADD", g.nz(), g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .8)), .5, 1.0), dust)
    col = g.mix(dm, col, (.45, .41, .34))
    r = g.math("ADD", rough, g.math("MULTIPLY", g.math("SUBTRACT", br, .5), .3))
    r = g.mixf(gm, r, .85); r = g.mixf(dm, r, .9)
    if patina > 0:           # cast and handled alloy is never one grey: darker oxide blotches, slightly warm
        pm = g.math("MULTIPLY", g.ramp(g.noise(2.6, 5, .62, dist=.9), .40, .72), patina)
        col = g.mix(pm, col, [base[0] * .52, base[1] * .50, base[2] * .46]); r = g.mixf(pm, r, .62)
    cvx = None
    if edge > 0:             # corners and edges rubbed bright by hands, boots and cloth; the flats stay dull
        cvx = g.ramp(g.ao(True, 0.006, 12), 0.985, 0.74, 0, 1); em = g.math("MULTIPLY", cvx, edge)
        col = g.mix(em, col, [min(1.0, c * 1.5) for c in base]); r = g.mixf(em, r, .2)
    if floor > 0:            # dirt tracked in on boots: heaviest on the floor, fading by knee height, with hand-worn bright patches above
        fm = g.math("MULTIPLY", g.ramp(g.math("ADD", g.ramp(g.wz(), .62, .24), g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .7)), .35, .85), floor, clamp=True)
        col = g.mix(fm, col, g.mix(g.ramp(n_fine, .3, .7), (.10, .085, .065), (.20, .17, .13))); r = g.mixf(fm, r, .88); dm = g.math("MAXIMUM", dm, fm)
        wipe = g.math("MULTIPLY", g.ramp(g.noise(1.0, 3, .6, vec=g.mapping((5, 40, 12), rot=(.5, .3, 1.1))), .6, .78), .5)
        r = g.mixf(wipe, r, .22)
    pit = None
    if cast > 0:             # sand-cast skin: no grain, a pitted orange-peel surface, darker and duller down in the pits
        pit = g.math("MULTIPLY", g.ramp(g.noise(900, 2, .6), .64, .34), cast)
        col = g.mix(g.math("MULTIPLY", pit, .20), col, [c * .55 for c in base]); r = g.mixf(g.math("MULTIPLY", pit, .35), r, .85)
        lump = g.ramp(g.noise(38, 4, .6, dist=.6), .25, .75)
        r = g.math("ADD", r, g.math("MULTIPLY", g.math("SUBTRACT", lump, .5), .16 * cast))
    if handled > 0:          # what hands leave: glossy grease smears wiped along one way, clusters of fingerprints, a dull film between them
        sm = g.math("MULTIPLY", g.ramp(g.noise(1.0, 4, .62, vec=g.mapping((6, 15, 9), rot=(.6, .2, .9))), .52, .74), handled)
        fp = g.math("MULTIPLY", g.math("MULTIPLY", g.ramp(g.noise(130, 3, .5, dist=3.2), .56, .66), g.ramp(g.noise(3.3, 2, .5, off=(3, 7, 1)), .50, .62)), handled)
        haze = g.math("MULTIPLY", g.ramp(g.noise(2.3, 4, .6, off=(5, 2, 8)), .38, .72), .55 * handled)
        r = g.mixf(haze, r, .80); r = g.mixf(g.math("MULTIPLY", sm, .85), r, .20); r = g.mixf(fp, r, .55)
        col = g.mix(g.math("MULTIPLY", sm, .18), col, [c * .62 for c in base]); col = g.mix(g.math("MULTIPLY", haze, .15), col, (.33, .31, .28))
        sc2 = g.math("MULTIPLY", g.ramp(g.noise(1.0, 2, .5, vec=g.mapping((2, 240, 240), rot=(1.1, .4, .7))), .70, .76), .7 * handled)       # hairline scratches
        col = g.mix(g.math("MULTIPLY", sc2, .5), col, [min(1.0, c * 1.45) for c in base]); r = g.mixf(sc2, r, .30)
    if rust > 0: r = g.mixf(rm, r, .9)
    mt = g.mixf(dm, g.mixf(gm, metallic, 0.1), 0.2)
    if rust > 0: mt = g.mixf(rm, mt, 0.0)
    h = g.math("ADD", g.math("MULTIPLY", br, .5 if cast <= 0 else .1), g.math("MULTIPLY", n_fine, .2))
    if pit is not None: h = g.math("SUBTRACT", h, g.math("MULTIPLY", pit, .5))
    g.finish(col, g.ramp(r, 0, 1, .06, 1, smooth=False), mt, h, bump=bump if bump is not None else 0.25, bump_dist=0.0008, wear="metal", base=base, rusty=rust > 0, cav=cav, rub=cvx)


def leather(m, base=(.105, .018, .016)):
    g = G(m)
    n_med = g.noise(11, 5, .6); grain = g.noise(650, 2, .5); wr = g.noise(34, 6, .7, dist=2.2)
    cav = g.ramp(g.ao(False, 0.03), 0.92, 0.4, 0, 1); convex = g.ramp(g.ao(True, 0.008), 0.97, 0.7, 0, 1)
    col = g.mix(g.ramp(n_med, .3, .75), [c * .55 for c in base], [min(1, c * 1.35 + .01) for c in base])
    col = g.mix(g.math("MULTIPLY", convex, .22), col, (.30, .10, .08))            # rubbed pale on the pleat crowns
    col = g.mix(g.math("MULTIPLY", cav, .8), col, (.03, .008, .008))               # dark down in the pleats
    col = g.mix(g.math("MULTIPLY", g.ramp(wr, .62, .7), .35), col, (.05, .012, .01))   # crease lines
    dustm = g.math("MULTIPLY", g.ramp(g.math("ADD", g.math("MULTIPLY", cav, .8), g.math("MULTIPLY", g.ramp(g.nz(), .3, .95), g.ramp(n_med, .35, .7))), .45, .9), .22)
    col = g.mix(dustm, col, (.22, .17, .13))
    r = g.math("ADD", .46, g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .3))
    r = g.mixf(convex, r, .32); r = g.mixf(cav, r, .75); r = g.mixf(dustm, r, .85)
    h = g.math("ADD", g.math("MULTIPLY", grain, .3), g.math("MULTIPLY", g.ramp(wr, .55, .72), -1.0))
    g.finish(col, r, 0.0, h, bump=0.5, bump_dist=0.0012, wear="leather", base=base, cav=cav, rub=convex)


def plastic(m, base, rough=0.55, scuff=0.5, dust=0.3, floor=0.0, worn=0.0, wear=True):
    g = G(m)
    n_med = g.noise(8, 5, .6); n_fine = g.noise(90, 3, .6)
    cav = g.ramp(g.ao(False, 0.04), 0.9, 0.35, 0, 1); convex = g.ramp(g.ao(True, 0.006), 0.98, 0.7, 0, 1)
    col = g.mix(g.ramp(n_med, .3, .7), [c * .8 for c in base], base)
    sc = g.math("MULTIPLY", g.ramp(g.math("ADD", convex, g.math("MULTIPLY", g.math("SUBTRACT", n_fine, .5), .8)), .45, .6), scuff, clamp=True)
    col = g.mix(sc, col, [min(1, c * 1.5 + .08) for c in base])
    col = g.mix(g.math("MULTIPLY", cav, .7), col, (.03, .028, .025))
    dm = g.math("MULTIPLY", g.ramp(g.math("ADD", g.nz(), g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .8)), .45, 1.0), dust)
    col = g.mix(dm, col, (.45, .41, .34))
    r = g.math("ADD", rough, g.math("MULTIPLY", g.math("SUBTRACT", n_fine, .5), .25))
    if worn > 0:             # handled plastic and rubber: crowns polished by palms, grease smears, a dull bloom elsewhere
        pol = g.math("MULTIPLY", g.ramp(g.math("ADD", convex, g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .9)), .35, .75), worn, clamp=True)
        sm = g.math("MULTIPLY", g.ramp(g.noise(1.0, 4, .62, vec=g.mapping((9, 22, 12), rot=(.3, .7, .2))), .50, .72), worn)
        bloom = g.math("MULTIPLY", g.ramp(g.noise(3.1, 4, .6, off=(1, 4, 2)), .40, .70), .5 * worn)
        r = g.mixf(bloom, r, .88); r = g.mixf(pol, r, .24); r = g.mixf(g.math("MULTIPLY", sm, .8), r, .20)
        col = g.mix(g.math("MULTIPLY", bloom, .35), col, (.20, .19, .17))
    r = g.mixf(cav, r, .9); r = g.mixf(dm, r, .92)
    if floor > 0:
        fm = g.math("MULTIPLY", g.ramp(g.math("ADD", g.ramp(g.wz(), .62, .24), g.math("MULTIPLY", g.math("SUBTRACT", n_med, .5), .7)), .35, .85), floor, clamp=True)
        col = g.mix(fm, col, (.16, .135, .10)); r = g.mixf(fm, r, .9)
    g.finish(col, r, 0.0, g.math("ADD", g.math("MULTIPLY", n_fine, .3), g.math("MULTIPLY", sc, -.4)), bump=0.3, bump_dist=0.001, wear="plastic" if wear else None, base=base, cav=cav, rub=convex)


def lamp(m, col, strength, base=(.02, .02, .02)):
    g = G(m); n = g.noise(40, 3, .5)
    e = g.mix(g.ramp(n, .2, .8), [c * .75 for c in col], col)
    g.finish(g.mix(0.5, base, col), 0.25, 0.0, emit=e, emit_strength=strength)


def screens(m, image="screens.png", strength=3.5, interp="Closest", worn=False):
    g = G(m)
    uv = g.new("ShaderNodeUVMap"); uv.uv_map = "atlas"
    im = g.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(os.path.join(HERE, "textures", image), check_existing=True)
    im.interpolation = interp; g.link(uv.outputs[0], im.inputs[0])
    if not worn:
        g.finish((.004, .004, .005), g.ramp(g.noise(30, 4, .6, dist=1.0), .45, .8, .12, .32), 0.0, emit=im.outputs["Color"], emit_strength=strength); return
    # the face of a display that is touched and never cleaned: wipe smears, clusters of fingerprints, dust that greys the black.
    # bake.py writes these to screens_basecolor / screens_roughness, on the atlas layout.
    sm = g.ramp(g.noise(1.0, 4, .6, vec=g.mapping((14, 40, 22), rot=(.5, .3, 1.0))), .45, .75)
    fp = g.math("MULTIPLY", g.ramp(g.noise(150, 3, .5, dist=3.0), .55, .66), g.ramp(g.noise(9, 2, .5, off=(4, 1, 7)), .48, .62))
    dust = g.ramp(g.math("ADD", g.math("MULTIPLY", g.noise(60, 4, .65), .6), g.math("MULTIPLY", g.noise(6, 3, .5, off=(2, 2, 2)), .6)), .55, .90, 0.0, .26)
    speck = g.math("MULTIPLY", g.ramp(g.noise(420, 2, .4), .70, .76), .4)
    dm = g.math("MAXIMUM", dust, speck)
    r = g.mixf(sm, .10, .34); r = g.mixf(fp, r, .55); r = g.mixf(dm, r, .85)
    col = g.mix(dm, g.mix(g.math("MULTIPLY", fp, .5), (.004, .004, .005), (.03, .03, .032)), (.12, .11, .095))
    g.finish(col, r, 0.0, emit=im.outputs["Color"], emit_strength=strength)


def glass(m, wiper=False):
    """Dirty glass.  The outer face carries dust, dried water spots and run marks, thickest near the frame; on the
    windshield two wiper arcs are swept nearly clean with a line of dirt at the end of each stroke.  The inner face
    carries a grey film, wipe smears and patches of fingerprints.  bk_dirt is the opacity of all of it."""
    g = G(m)
    vm = g.new("ShaderNodeVectorMath", operation="SUBTRACT"); g.link(g.geo.outputs["Position"], vm.inputs[0]); vm.inputs[1].default_value = (0, 0, 1.0)
    dt = g.new("ShaderNodeVectorMath", operation="DOT_PRODUCT"); g.link(vm.outputs[0], dt.inputs[0]); g.link(g.geo.outputs["True Normal"], dt.inputs[1])
    inner = g.math("LESS_THAN", dt.outputs["Value"], 0.0)
    edge = g.ramp(g.ao(False, 0.12, 12), 0.97, 0.45, 0, 1)                                  # near the frame
    n_a = g.noise(3.5, 5, .6); n_b = g.noise(17, 5, .65, dist=.6)
    dust = g.ramp(g.math("ADD", g.math("MULTIPLY", n_a, .7), g.math("ADD", g.math("MULTIPLY", n_b, .35), g.math("MULTIPLY", edge, .55))), .50, .95, 0.04, 0.55)
    spots = g.math("MULTIPLY", g.ramp(g.noise(170, 2, .4), .70, .76), g.ramp(n_a, .35, .6, 0.0, .28))
    runs = g.math("MULTIPLY", g.ramp(g.noise(1.0, 4, .6, vec=g.mapping((55, 55, 1.6))), .60, .78), .22)
    outer = g.math("ADD", dust, g.math("ADD", spots, runs), clamp=True)
    if wiper:
        clean = 0.0; rim = 0.0
        for px in (.45, -.10):          # pivots at the base of the screen, in the saved axes
            d = g.new("ShaderNodeVectorMath", operation="DISTANCE"); g.link(g.P, d.inputs[0]); d.inputs[1].default_value = (px, -1.07, 1.03)
            sw = g.math("MULTIPLY", g.ramp(d.outputs["Value"], .70, .715, 1, 0), g.ramp(d.outputs["Value"], .12, .135, 0, 1))
            clean = g.math("MAXIMUM", clean, sw)
            rim = g.math("MAXIMUM", rim, g.math("MULTIPLY", g.ramp(d.outputs["Value"], .69, .715, 0, 1), g.ramp(d.outputs["Value"], .715, .74, 1, 0)))
        # the blades smear rather than clean: fine arcs centred on the pivot are left inside the sweep, dirt piles up at the end of the stroke
        dd = g.new("ShaderNodeVectorMath", operation="DISTANCE"); g.link(g.P, dd.inputs[0]); dd.inputs[1].default_value = (.45, -1.07, 1.03)
        cv = g.new("ShaderNodeCombineXYZ"); g.link(g.math("MULTIPLY", dd.outputs["Value"], 90.0), cv.inputs[0])
        arcs = g.ramp(g.noise(1.0, 3, .7, vec=cv.outputs[0]), .45, .75, 0.0, .16)
        outer = g.math("MULTIPLY", outer, g.math("SUBTRACT", 1.0, g.math("MULTIPLY", clean, .8)))
        outer = g.math("ADD", outer, g.math("ADD", g.math("MULTIPLY", clean, arcs), g.math("MULTIPLY", rim, .16)), clamp=True)
    # the inside face: never as clean as it looks from outside.  A grey film of breath and smoke that is thicker in patches,
    # arcs left by a cloth, clusters of fingerprints, and grease that changes the gloss more than it hides the view.
    smear = g.math("MULTIPLY", g.ramp(g.noise(1.0, 3, .6, vec=g.mapping((3, 26, 9), rot=(.4, .2, .9))), .50, .78), .24)
    smear2 = g.math("MULTIPLY", g.ramp(g.noise(1.0, 3, .6, vec=g.mapping((21, 4, 7), rot=(.9, .5, .2))), .56, .80), .16)
    prints = g.math("MULTIPLY", g.ramp(g.noise(95, 3, .5, dist=3.0), .60, .70), g.ramp(g.noise(2.6, 2, .5, off=(4, 1, 7)), .54, .66, 0.0, .40))
    haze = g.ramp(g.noise(1.7, 4, .6, off=(2, 5, 1)), .34, .76, 0.0, .13)
    film = g.math("ADD", g.math("ADD", g.math("ADD", .075, haze), g.math("MULTIPLY", edge, .26)), g.math("ADD", g.math("ADD", smear, smear2), prints), clamp=True)
    grease = g.ramp(g.noise(1.0, 4, .65, vec=g.mapping((5, 13, 30), rot=(.2, .8, .4))), .42, .74)
    dirt = g.mixf(inner, outer, g.math("MULTIPLY", film, .62))       # the film dulls the reflection more than it blocks the view
    col = g.mix(inner, g.mix(g.ramp(n_b, .3, .7), (.23, .20, .15), (.33, .30, .24)), (.30, .31, .31))
    # the outer face is seen from the cabin too, from inside the glass: where the wipers leave it nearly clean it would mirror
    # the dash sharply, so the swept glass keeps the fine haze of worn, pitted glass (a roughness of about .05 to .10)
    pitted = g.ramp(g.noise(1.0, 3, .6, vec=g.mapping((28, 6, 11), rot=(.3, .6, .1))), .30, .80, .045, .095)
    r_out = g.math("ADD", pitted, g.math("MULTIPLY", outer, .55))
    r_in = g.math("ADD", g.math("ADD", .07, g.math("MULTIPLY", film, .60)), g.math("MULTIPLY", grease, .26), clamp=True)
    rough = g.mixf(inner, r_out, r_in)
    b = g.finish(col, rough, 0.0)
    r = g.new("NodeReroute"); r.name = r.label = "bk_dirt"; g.link(dirt, r.inputs[0])
    b.inputs["IOR"].default_value = 1.5; g.link(g.math("SUBTRACT", 1.0, dirt), b.inputs["Transmission Weight"])
    m["is_glass"] = 1


WEAR_AMOUNT = 1.0             # all of the cabin's AnyWreck dirt, scaled together: 0 is the cabin without it
LAMP_STRENGTH = 180.0         # 30 for an ordinary LED times tex_lights.HEAD (6): the atlas is stored 1/HEAD as bright so its
                              # hot LEDs fit in 8 bits.  The dots are small, so this is what makes a lamp read from far off


def apply(matdb):
    """matdb: {short name: material} as collected by the kit."""
    F = {
        "paint": lambda m: painted(m, (.17, .215, .185), seed=0.0, dust=.5, streaks=.6, fade=.3, grime=.95, decals=[
            # (image, centre in saved axes: x = car's left, y = rearwards, z up; facing axis; width, height, depth)
            ("decal_num", (1.10, -1.86, .47), "x+", .26, .17, .06), ("decal_num", (-1.10, -1.86, .47), "x-", .26, .17, .06),
            ("decal_lift", (1.04, 1.36, .56), "x+", .24, .045, .12), ("decal_lift", (-1.04, 1.36, .56), "x-", .24, .045, .12),
            ("decal_nostep", (.84, 2.05, 1.2), "z", .26, .075, .12), ("decal_nostep", (-.84, 2.05, 1.2), "z", .26, .075, .12),
            ("decal_caution", (.0, -1.25, 1.0), "z", .20, .09, .05)]),
        "paint_in": lambda m: painted(m, (.12, .15, .14), dust=.8, patch=.2, seed=2.0, wear=True),
        "paint_red": lambda m: painted(m, (.26, .055, .04), dust=.45, chips=.8, patch=.2, streaks=.3, seed=4.0, bare=(.5, .5, .48)),
        "teal": lambda m: painted(m, (.06, .22, .21), dust=.25, chips=.7, patch=.15, streaks=.15, fade=.25, seed=6.0, wear=True),
        "dark": lambda m: plastic(m, (.022, .022, .024), rough=.5, scuff=.35, dust=.5, worn=.6),
        "steel": lambda m: metal(m, (.42, .41, .39), rough=.38, rust=.5, brushed=False, dust=.3),
        "metal_int": lambda m: metal(m, (.47, .47, .455), rough=.52, grime=.9, dust=.4, floor=.9, edge=.85, patina=.6, brushed=False, cast=.8, handled=.8),
        # fittings: cast alloy (pedals, handles, housings), sheet aluminium (panels, bezels), plated fasteners, chrome, grip rubber
        "cast": lambda m: metal(m, (.50, .50, .48), rough=.50, grime=.9, dust=.3, edge=.9, patina=.5, brushed=False, cast=1.0, handled=.6),
        "alu": lambda m: metal(m, (.60, .60, .585), rough=.34, grime=.8, dust=.3, edge=.5, patina=.35, handled=1.0, bump=.15),
        "zinc": lambda m: metal(m, (.56, .53, .46), rough=.36, grime=.9, dust=.25, rust=.25, brushed=False, patina=.6, handled=.5, bump=.07),
        "chrome": lambda m: metal(m, (.80, .80, .82), rough=.10, grime=.7, dust=.3, rust=.12, brushed=False, patina=.15, handled=1.0, bump=.025),
        "grip": lambda m: plastic(m, (.020, .020, .021), rough=.66, scuff=.25, dust=.45, worn=1.0),
        "red_plastic": lambda m: plastic(m, (.36, .022, .016), rough=.40, scuff=.55, dust=.35, worn=.8),
        "red_paint": lambda m: plastic(m, (.30, .035, .025), rough=.50, scuff=.95, dust=.3, worn=.5),
        "shell": lambda m: plastic(m, (.46, .44, .39), rough=.5, scuff=.6, dust=.3, floor=.6, worn=.6),
        "leather": leather,
        "rubber": lambda m: plastic(m, (.018, .018, .018), rough=.8, scuff=.2, dust=.55, floor=.9),
        "frit": lambda m: plastic(m, (.006, .006, .007), rough=.22, scuff=.05, dust=.15, wear=False),
        "glass": glass,
        "glass_ws": lambda m: glass(m, wiper=True),
        "lamp_red": lambda m: lamp(m, (1.0, .07, .02), 4.0),
        "lamp_white": lambda m: lamp(m, (1.0, .93, .82), 2.5),
        "lens": lambda m: plastic(m, (.01, .01, .014), rough=.08, scuff=.1, dust=.1, wear=False),
        "screens": lambda m: screens(m, worn=True),
        "lights": lambda m: screens(m, "lights.png", LAMP_STRENGTH, "Linear"),
    }
    for nm, m in matdb.items():
        if nm in F: F[nm](m)
        else: print("WARN no shader for", nm)
