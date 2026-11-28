# build_street.py: the street of spinner/refs/ref_9.jpg.   blender -b --factory-startup --python build_street.py
# Writes street.blend (geometry and materials only; render_set.py adds the spinner, light, haze and camera).
#
# Street axes: +Y runs down the street away from the camera, +X to the right, +Z up, metres.  The camera of the
# frame stands near y = 0.  Measured off the frame with the spinner (5.3 m long) as the ruler; see NOTES.md.
#
# Part list, in build order
#   road        9 m of broken slabs: tilted plates, joints, cracked plates, wheel ruts, a crown; real relief
#   road        wet asphalt: a height field (plates, joints, cracks, drag marks) under a material that is wet all over
#   sidewalks   kerb stones and paving flags, 2.2 m each side, 15 cm up
#   left side   L0 brick (behind and beside the camera), L1 the dark wall with the tiered canopy, L2 the stone
#               building with the arcade and the round turret, L3 to L6 continuing to the far end
#   right side  R0 grey, R1 the green concrete wall with the stepped block, R2 to R5 with the utility arms
#   far end     a low viaduct across the street at 345 m
#   cables      two heavy spans near the camera, thin spans from the utility arms, loops along the walls
#   dressing    transformer, insulator stack and flanged pipe on a plinth (right, 44 to 56 m), bollards, barrels,
#               crates, gas cylinders, cable reels, cabinets, a dumpster, rubble, a drain grate, manholes
import bpy, sys, os, math, random, json, time
import numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import envkit as K, modules as M
from envkit import Part

T0 = time.time()
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
WALLX = 6.7; RW = 4.5; KERB = .15; Y0, Y1 = -30.0, 420.0
K.reset()
sc = bpy.context.scene
C = {n: K.collection(n) for n in ("ground", "left", "right", "cables", "dressing", "far")}

# ------------------------------------------------------------------ materials
S = K.surface
S("wall_dark", (.02, .07, .08), .7, tint2=(.015, .045, .055), grime=.8, rust=.25, panel=(2.4, 1.2))
S("wall_stone", (.42, .34, .25), .8, tint2=(.3, .23, .16), grime=.9, panel=(1.2, .45), bump=.5)
S("wall_green", (.09, .3, .16), .75, tint2=(.06, .2, .12), grime=.9, rust=.12, panel=(3.0, 1.5))
S("wall_brick", (.3, .13, .08), .85, tint2=(.2, .09, .06), grime=.8, panel=(.24, .075), bump=.6)
S("wall_grey", (.3, .29, .26), .8, tint2=(.2, .2, .19), grime=.9, panel=(2.0, 1.0))
S("wall_pale", (.62, .52, .38), .8, tint2=(.5, .4, .28), grime=.6, panel=(1.0, .5))
S("trim", (.45, .37, .27), .75, grime=.8, bump=.4)
S("concrete", (.33, .31, .28), .85, grime=.9, bump=.5)
S("frame", (.05, .055, .055), .55, metal=.6, grime=.6, rust=.5)
S("steel", (.09, .09, .09), .5, metal=.8, grime=.7, rust=.55)
S("rust", (.24, .1, .04), .8, metal=.2, tint2=(.14, .06, .03), grime=.6, rust=.5, rust_col=(.35, .16, .05))
S("pipe", (.12, .16, .14), .5, metal=.3, grime=.7, rust=.4)
S("pipe2", (.3, .1, .06), .5, metal=.3, grime=.7, rust=.35)
S("duct", (.3, .3, .29), .45, metal=.7, grime=.8, rust=.3)
S("tank", (.07, .08, .08), .5, metal=.5, grime=.8, rust=.3)
S("awning", (.04, .05, .055), .6, metal=.4, grime=.7, rust=.3)
S("wood", (.16, .1, .06), .85, grime=.8, bump=.6)
S("barrel", (.1, .17, .2), .5, metal=.5, grime=.7, rust=.5)
S("barrel2", (.3, .09, .05), .5, metal=.5, grime=.7, rust=.5)
S("sign", (.12, .1, .08), .6, grime=.8, rust=.4)
S("grate", (.06, .06, .06), .6, metal=.7, grime=.5, rust=.6)
K.plain("rubber", (.012, .012, .012), .6)
K.plain("black", (.004, .004, .004), .9)
K.plain("porcelain", (.45, .35, .25), .25)
K.plain("porcelain_dark", (.16, .08, .05), .3)
# Light levels: a white card in this set's daylight is about 1 (render_set.py), the level the spinner's lamps were
# made for.  The street's own lights are set against that: lit windows well under the flare's threshold.
E = .6
K.window_glass("glass", lit=.14, strength=3.5 * E)
K.window_glass("glass_on", lit=1.1, strength=.7 * E)
K.emitter("lamp", (1.0, .36, .07), 10.0 * E)           # wall lamps and floodlights
K.emitter("prac", (1.0, .33, .06), 24.0 * E)           # the small orange lights dotted up the fronts: bright enough to glow in the flare
K.emitter("prac_dim", (1.0, .3, .05), 7.0 * E)         # lit signs standing out from the wall
K.emitter("lamp_red", (1.0, .12, .04), 20.0 * E)
K.emitter("sign_lit", (1.0, .4, .12), .5 * E)
K.road("road")
S("mud", (.05, .03, .015), .45, tint2=(.05, .03, .016), grime=.5, bump=.8, splash=0, scale=3.0)

STYLES = {
    "dark": dict(wall="wall_dark", pier=("steel", .3, .36), bayw=4.6, kinds=(("blind", 4), ("louvre", 2), ("slot", 2), ("strip", 2), ("vent", 2)),
                 ground=(("shutter", 3), ("blind", 3), ("vent", 1)), cornice=("plain", .75, .7)),
    "stone": dict(wall="wall_stone", pier=("stone", .95, .45), bayw=4.4, kinds=(("twin", 5), ("grid", 2), ("slot", 1)),
                  ground=(("arch", 1),), cornice=("dentil", .95, 1.0)),
    "green": dict(wall="wall_green", pier=("band", .7, .32), bayw=5.0, kinds=(("strip", 4), ("grid", 3), ("blind", 2), ("louvre", 1), ("slot", 1)),
                  ground=(("shutter", 2), ("blind", 2), ("shop", 1)), cornice=("bracket", .95, .8)),
    "brick": dict(wall="wall_brick", pier=("plain", .6, .22), bayw=3.8, kinds=(("twin", 4), ("grid", 4), ("blind", 1)),
                  ground=(("shop", 3), ("shutter", 2), ("blind", 1)), cornice=("bracket", .95, .8)),
    "grey": dict(wall="wall_grey", pier=("plain", .5, .26), bayw=4.2, kinds=(("grid", 5), ("strip", 2), ("blind", 2), ("louvre", 1)),
                 ground=(("shutter", 3), ("blind", 2), ("shop", 1)), cornice=("dentil", .85, .8)),
}


def pick(rnd, table):
    t = sum(w for _, w in table); r = rnd.uniform(0, t)
    for k, w in table:
        r -= w
        if r <= 0: return k
    return table[-1][0]


def put(me, coll, side, y, z, W=0.0, out=0.0, name=None):
    """Hang a module on a street wall.  side -1 left, +1 right; y is the low end of its run along the street."""
    return K.obj(me, coll, (side * (WALLX - out), y + (W if side > 0 else 0), z), math.radians(90 if side < 0 else -90), name)


ARMS = []        # world positions of the cable seats on every utility arm: (side, [points])


def building(side, y0, width, tiers, style, seed, depth=26.0, risers=3, ducts=1, escapes=0, balconies=.0, acs=.08, signs=1, arms=(), lamps=True,
             roof="blocks", kinds=None, oriels=0, canopies=.35, detail=None, practicals=.7):
    """One building front.  tiers: (floors, floor height, setback) from the ground up."""
    rnd = random.Random(seed); S_ = STYLES[style]; wall = S_["wall"]; coll = C["left" if side < 0 else "right"]
    if detail is None: detail = 1.5 if y0 < 120 else (.8 if y0 < 220 else .25)       # pieces of small hardware per metre of front
    nb = max(1, round(width / S_["bayw"])); bw = round(width / nb, 4); mass = Part(f"mass_{'L' if side < 0 else 'R'}{y0:.0f}")
    pk, pw, pd = S_["pier"]; ck, cd, ch = S_["cornice"]; z = 0.0; sb = 0.0; total = sum(f * h for f, h, _ in tiers)
    for ti, (floors, fh, setback) in enumerate(tiers):
        sb += setback; H = floors * fh; xw = side * (WALLX + sb)
        xa, xb = sorted((xw + side * M.WT, xw + side * depth)); mass.box(xa, xb, y0, y0 + width, z, z + H, wall)
        cols = [pick(rnd, kinds or S_["kinds"]) for _ in range(nb)]
        for b in range(nb):
            for f in range(floors):
                kind = pick(rnd, S_["ground"]) if (ti == 0 and f == 0) else (cols[b] if rnd.random() > .1 else pick(rnd, (("blind", 2), ("louvre", 1), ("vent", 1))))
                put(M.bay(bw, fh, kind, wall), coll, side, y0 + b * bw, z + f * fh, bw, -sb)
                if ti == 0 and f == 0 and kind in ("shop", "shutter") and rnd.random() < canopies:
                    put(M.canopy(round(bw - .5, 2), rnd.choice((1.6, 2.2, 2.8)), rnd.randint(0, 2)), coll, side, y0 + b * bw + .25, min(fh - .5, rnd.uniform(3.6, 4.5)), bw - .5, 0)
                if ti + f > 0 and rnd.random() < acs and kind in ("grid", "twin", "strip"):
                    put(M.ac_unit(rnd.randint(0, 2)), coll, side, y0 + b * bw + bw * rnd.uniform(.3, .7), z + f * fh + .15, 0, -sb)
                if ti + f > 0 and rnd.random() < balconies and kind in ("twin", "grid"):
                    put(M.balcony(round(bw - 1.0, 2), 1.1, rnd.randint(0, 3)), coll, side, y0 + b * bw + .5, z + f * fh + .5, bw - 1.0, -sb)
        for b in range(nb + 1): put(M.pier(H, pw, pd, pk, wall), coll, side, y0 + b * bw, z, 0, -sb)
        put(M.cornice(width, cd, ch, ck, wall), coll, side, y0, z + H - ch * .4, width, -sb)
        if ti + 1 < len(tiers) and tiers[ti + 1][2] > .8 and y0 < 240:      # a railing along the ledge where the next tier steps back
            L = round(width, 1); put(M.rail(L), coll, side, y0, z + H + ch * .6, L, -sb + cd - .1)
        z += H
    # roof: a parapet, then blocks that step the skyline
    xw = side * (WALLX + sb); xa, xb = sorted((xw, xw + side * .5)); mass.box(xa, xb, y0, y0 + width, z, z + 1.1, wall)
    if roof == "blocks":
        for k in range(rnd.randint(2, 4)):
            a = rnd.uniform(0, width * .6); w = rnd.uniform(width * .2, width * .5); h = rnd.uniform(3, 9); d0 = rnd.uniform(.5, 4)
            xa, xb = sorted((xw + side * d0, xw + side * (d0 + rnd.uniform(6, 14)))); mass.box(xa, xb, y0 + a, y0 + min(width, a + w), z, z + h, wall)
            if rnd.random() < .5: mass.box(xa + 1, xb - 1, y0 + a + w * .25, y0 + min(width, a + w * .75), z + h, z + h + rnd.uniform(2, 5), wall)
    elif roof == "ziggurat":                                # stepped crown, as the left skyline of the frame
        n = 5
        for k in range(n):
            a = width * .5 * k / n * .8; mass.box(*sorted((xw + side * k * .9, xw + side * (depth * .7))), y0 + a, y0 + width - a, z + k * 2.2, z + (k + 1) * 2.2, wall)
    K.obj(mass.mesh(), coll)
    for k in range(rnd.randint(1, 3)):                      # roof gear at the street edge
        yy = y0 + rnd.uniform(2, width - 2); xx = xw + side * rnd.uniform(1.5, 4)
        me = rnd.choice((M.water_tower(rnd.randint(0, 1)), M.mast(rnd.choice((7, 11)), rnd.randint(0, 3)), M.roof_box(2.4, 1.8, 1.8, rnd.randint(0, 3))))
        K.obj(me, coll, (xx, yy, z), rnd.uniform(0, 6))
    # wall furniture (hung on the first tier's plane, which is the street wall)
    t0h = tiers[0][0] * tiers[0][1]
    for k in range(risers):
        b = rnd.randint(0, nb); h = rnd.choice((t0h, t0h, total * rnd.uniform(.4, .9)))
        put(M.pipe_riser(round(min(h, t0h if len(tiers) > 1 and tiers[1][2] else h)), rnd.randint(2, 4), rnd.randint(0, 5)), coll, side, y0 + b * bw + pw * .5 + .08, 0, 0, 0)
    for k in range(oriels):                                 # enclosed bays standing out over the street
        b = rnd.randint(0, nb - 1); fh = tiers[1][1] if len(tiers) > 1 else tiers[0][1]; nf = rnd.randint(2, 4); f0 = rnd.randint(0, max(0, (tiers[1][0] if len(tiers) > 1 else 3) - nf - 1))
        put(M.oriel(round(bw - .9, 2), fh, nf, wall), coll, side, y0 + b * bw + .45, t0h + f0 * fh if len(tiers) > 1 and not tiers[1][2] else tiers[0][1], bw - .9, 0)
    for k in range(ducts):
        b = rnd.randint(0, nb - 1); put(M.duct(round(min(t0h, rnd.uniform(8, 22))), .7, .5, rnd.randint(0, 3)), coll, side, y0 + (b + .5) * bw, 0, 0, 0)
    for k in range(escapes):
        b = rnd.randint(0, nb - 1); fh = tiers[0][1]; nf = min(tiers[0][0] - 1, rnd.randint(3, 6))
        if nf > 1: put(M.fire_escape(nf, fh), coll, side, y0 + b * bw + .5, fh + .4, 3.4, 0)
    for k in range(signs):
        b = rnd.randint(0, nb); put(M.sign_frame(rnd.choice((3.0, 4.5, 6.0, 9.0)), rnd.choice((.9, 1.3, 1.7)), int(rnd.random() < .2)), coll, side, y0 + b * bw, rnd.uniform(4.5, 14), 0, 0)
    if lamps:
        for b in range(0, nb, 2):
            if rnd.random() < .6: put(M.wall_lamp("lamp"), coll, side, y0 + (b + .5) * bw, rnd.choice((3.4, 4.2)), 0, 0)
    for k in range(rnd.randint(1, 3)):
        L = rnd.choice((6.0, 9.0, 14.0)); put(M.conduit_run(L, rnd.randint(0, 5)), coll, side, y0 + rnd.uniform(0, max(.1, width - L)), rnd.uniform(3.6, 5.2), L, 0)
    if detail > 0:                                          # small hardware, scattered: fans, hoods, walkways, ladders, boxes, stacks, dishes, lamps, pipes
        n = int(width * detail)
        for k in range(n):
            kind = pick(rnd, (("fan", 5), ("hood", 3), ("catwalk", 3), ("ladder", 2), ("boxes", 5), ("stack", 3), ("dish", 2), ("flood", 4), ("rack", 4), ("ac", 4), ("lamp", 3)))
            yy = y0 + rnd.uniform(.6, width - .6); b = min(nb - 1, int((yy - y0) / bw)); yp = y0 + b * bw + pw * .5 + rnd.uniform(.3, .9)        # beside a pier
            if kind == "fan": put(M.vent_fan(rnd.choice((.3, .45, .6)), rnd.randint(0, 3)), coll, side, yy, rnd.uniform(3, t0h), 0, 0)
            elif kind == "hood": put(M.vent_hood(rnd.choice((.6, .8, 1.1)), 0), coll, side, yy, rnd.uniform(2.5, t0h), 0, 0)
            elif kind == "catwalk":
                L = rnd.choice((4.0, 6.0, 9.0, 12.0)); fh = tiers[min(1, len(tiers) - 1)][1]; zz = tiers[0][1] + fh * rnd.randint(0, max(0, int((t0h - tiers[0][1]) / fh) - 1))
                put(M.catwalk(L, 0), coll, side, min(yy, y0 + width - L), zz + .25, L, 0)
            elif kind == "ladder": put(M.ladder(float(rnd.choice((6, 9, 12, 16))), 0), coll, side, yp, rnd.choice((2.6, tiers[0][1] + .3)), 0, 0)
            elif kind == "boxes": put(M.box_cluster(rnd.randint(0, 9)), coll, side, yy, rnd.choice((KERB + .9, KERB + 1.2, rnd.uniform(3, 9))), 0, 0)
            elif kind == "stack": put(M.stack(float(rnd.choice((3, 5, 8))), rnd.choice((.08, .12, .18)), rnd.randint(0, 2)), coll, side, yp, rnd.uniform(3, t0h * .7), 0, 0)
            elif kind == "dish": put(M.dish(rnd.choice((.4, .6)), rnd.randint(0, 5)), coll, side, yy, rnd.uniform(9, t0h), 0, 0)
            elif kind == "flood": put(M.floodlight("lamp", 0), coll, side, yy, rnd.uniform(4.5, 11), 0, 0)
            elif kind == "rack": L = float(rnd.choice((5, 8, 12))); put(M.pipe_rack(L, rnd.randint(0, 6)), coll, side, min(yy, y0 + width - L), rnd.uniform(3.2, t0h * .8), L, 0)
            elif kind == "ac": put(M.ac_unit(rnd.randint(0, 2)), coll, side, yy, rnd.uniform(3.5, t0h), 0, 0)
            else: put(M.wall_lamp("lamp"), coll, side, yy, rnd.uniform(3.2, 7), 0, 0)
    pr = random.Random(seed * 7 + 5); zt = 0.0; st = 0.0     # small orange lights, so many per 100 m2 of front, on every tier
    for (floors, fh, setback) in tiers:
        st += setback; H = floors * fh
        for k in range(int(width * H * practicals / 100 + pr.random())):
            kind = pick(pr, (("tube", 4), ("globe", 3), ("blade", 2), ("tube_h", 2))); yy = y0 + pr.uniform(.5, width - .5)
            if yy < 34: continue                              # none beside the camera: at 20 m one of these fills the corner of the frame
            put(M.practical(kind, "prac_dim" if kind == "blade" else "prac"), coll, side, yy, zt + pr.uniform(3.0 if zt == 0 else .6, H - .6), 0, -st)
        zt += H
    for (ya, za) in arms:                                   # utility arms and their cable seats
        o = put(M.crossarm(), coll, side, y0 + ya, za, 0, 0)
        ARMS.append((side, [o.matrix_basis @ V(p) for p in M.crossarm_points()]))
    return z


# ------------------------------------------------------------------ road, water, sidewalks
def road():
    xs = np.arange(-RW, RW + 1e-6, .05); ys = [-14.0]
    while ys[-1] < Y1: ys.append(ys[-1] + (.05 if ys[-1] < 44 else min(8.0, .05 * 1.05 ** (len(ys) - 1160))))
    ys = np.array(ys); X, Y = np.meshgrid(xs, ys); far = np.clip((Y - 50) / 60, 0, 1)
    SX, SY = 3.0, 4.2; u = (X + RW) / SX; v = Y / SY; iu = np.floor(u); iv = np.floor(v); fu = u - iu; fv = v - iv
    hA = K._hash(iu.astype(np.int64), iv.astype(np.int64), 11); hB = K._hash(iu.astype(np.int64), iv.astype(np.int64), 23); hC = K._hash(iu.astype(np.int64), iv.astype(np.int64), 37)
    hD = K._hash(iu.astype(np.int64), iv.astype(np.int64), 51)
    h = (hA - .5) * .006 + (hB - .5) * .004 * (fu - .5) * SX + (hC - .5) * .004 * (fv - .5) * SY               # tilted plates
    edge = np.minimum(np.minimum(fu, 1 - fu) * SX, np.minimum(fv, 1 - fv) * SY)
    h -= .014 * np.clip(1 - edge / .022, 0, 1) * (1 - far)                                                      # joints
    f1, f21, cid = K.cells(X / .7, Y / .7, 5); broken = (hD < .06)                                             # cracked plates
    h += np.where(broken, (cid - .5) * .004 - .005 * np.clip(1 - f21 / .03, 0, 1), 0) * (1 - far)
    asph = (hD > .78); h += np.where(asph, (K.fbm(X * 2.2, Y * 2.2, 4, 3) - .5) * .022 - .006, 0) * (1 - far)   # patched with asphalt
    ruts = np.zeros_like(X); tread = np.zeros_like(X)
    for i, xc in enumerate((-2.2, 2.2, -.3)):                                                                   # wheel tracks: two lanes and one that wanders
        for j, dx in enumerate((-.85, .85)):
            c = xc + dx + (.35 * np.sin(Y * .06 + i * 2.1) if i == 2 else .08 * np.sin(Y * .11 + i))
            g = np.exp(-((X - c) / .26) ** 2) * (.35 + .65 * K.fbm(X * 0 + xc + dx, Y * .11, 3, 9 + i))
            ruts += g; tread += g * np.sin(Y * 2 * np.pi / .11 + X * 9)
    h -= .007 * ruts
    h -= .004 * np.clip((K.fbm(X * 9.0, Y * .25, 3, 71) - .58) / .2, 0, 1)                                       # drag marks along the street
    h += (K.fbm(X * 1.7, Y * .13, 4, 31) - .5) * .016                                                            # wear in streaks along the street
    h += (K.fbm(X * 3.1, Y * 3.1, 3, 41) - .5) * .006                                                            # pitting
    heave = (K.fbm(X * .17, Y * .17, 3, 2) - .5) * .02 - (X / RW) ** 4 * .03; h += heave                         # heave, and gutters at the kerbs
    hole = K.fbm(X * .45, Y * .45, 4, 21); h -= np.clip(hole - .72, 0, 1) * .06 * (1 - far)                     # a few shallow hollows
    # dirt: washed against the kerbs and lying in a few streaks; a thin layer, the plates show through.  (The second
    # pass had a deep mud layer and a sheet of water here; the frame's road is wet asphalt, so both went.)
    mn = K.fbm(X * .22, Y * .1, 4, 61) * .5 + K.fbm(X * 1.3, Y * 1.3, 3, 62) * .2 + (np.abs(X) / RW) ** 3 * .45
    mud = np.clip((mn - .5) / .1, 0, 1) * (1 - .7 * far); h += mud * (.006 + (K.fbm(X * 2.6, Y * 2.6, 3, 63) - .5) * .008)
    near = (Y > 6) & (Y < 45); level = float(np.percentile(h[near], 50))          # where things standing on the road are put
    n, m = X.shape; verts = np.stack([X, Y, h], -1).reshape(-1, 3)
    idx = np.arange(n * m).reshape(n, m); faces = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    me = bpy.data.meshes.new("road"); me.from_pydata(verts.tolist(), [], faces.tolist()); me.materials.append(K.MATS["road"])
    a = me.attributes.new("mud", "FLOAT", "POINT"); a.data.foreach_set("value", mud.reshape(-1).astype(np.float32))
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); K.obj(me, C["ground"])
    return level


def sidewalks():
    rnd = random.Random(4); p = Part("sidewalks"); k = Part("kerbs")
    for side in (-1, 1):
        y = Y0
        while y < Y1:
            L = 1.0 if y < 130 else 8.0
            if rnd.random() > .04 or y > 130:
                dz = rnd.uniform(-.012, .006); dx = rnd.uniform(-.008, .008); a, b = sorted((side * (RW + dx), side * (RW + .2 + dx)))
                k.box(a, b, y + .006, y + L - .006, -.15, KERB + dz, "concrete", .02)
            y += L
        y = Y0
        while y < Y1:
            L = .8 if y < 110 else 12.0; nx = 3 if y < 110 else 1; w = (WALLX - RW - .2) / nx
            for i in range(nx):
                a, b = sorted((side * (RW + .2 + i * w), side * (RW + .2 + (i + 1) * w))); dz = rnd.uniform(-.008, .005) if nx > 1 else 0
                if rnd.random() < .03 and nx > 1: dz -= .03
                p.box(a + .004, b - .004, y + .004, y + L - .004, -.1, KERB - .01 + dz, "concrete", .008 if nx > 1 else 0)
            y += L
    K.obj(p.mesh(), C["ground"]); K.obj(k.mesh(), C["ground"])
    b = Part("verge"); b.box(-WALLX - 1, -RW, Y0, Y1, -.3, -.02, "concrete"); b.box(RW, WALLX + 1, Y0, Y1, -.3, -.02, "concrete"); K.obj(b.mesh(), C["ground"])


# ------------------------------------------------------------------ hero pieces of the frame
def turret():
    """The round turret on the stone building (left, about 80 m down the street).  In the frame it is about 200 px
    wide at 80 m, so some 4 m across, its body from about 14.5 to 19 m up, on a corbel, under a low dome."""
    p = Part("turret"); r = 2.1
    p.lathe([(.4, -2.6), (.8, -2.1), (1.0, -1.5), (1.6, -.9), (1.8, -.35), (r + .2, -.2), (r + .2, 0), (r, .05), (r, 4.9), (r + .28, 5.0), (r + .28, 5.3), (r - .1, 5.45),
             (r - .5, 6.2), (1.0, 6.9), (.3, 7.15), (.12, 7.3), (.1, 8.6), (.001, 8.7)], "wall_stone", 24)
    for k in range(10):
        a = 2 * math.pi * k / 10
        with p.at(Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((0, -r, 1.1))):
            p.box(-.3, .3, -.04, .1, 0, 2.7, "frame", .01); p.box(-.24, .24, -.06, -.03, .06, 2.64, "glass_on" if (k * 7) % 5 < 2 else "glass")
            p.box(-.38, .38, -.12, .05, -.12, 0, "trim", .015); p.box(-.36, .36, -.1, .05, 2.7, 2.9, "trim", .015)
        with p.at(Matrix.Rotation(a + math.pi / 10, 4, "Z") @ Matrix.Translation((0, -r, .5))): p.box(-.14, .14, -.1, .05, 0, 4.2, "trim", .02)
    return p.mesh()


def stepped_block():
    """The pale stepped block on the green wall (right, 60 to 70 m, about 14 to 19 m up): steps down towards the camera."""
    p = Part("stepped_block")
    for i in range(5):
        p.box(i * 1.5, i * 1.5 + 1.6, -1.6, .1, 0, 1.1 + i * 1.15, "wall_pale", .03)
        p.box(i * 1.5 - .05, i * 1.5 + 1.65, -1.7, .1, 1.1 + i * 1.15, 1.3 + i * 1.15, "wall_pale", .03)
    p.box(-.1, 7.7, -1.4, .1, -.6, 0, "wall_pale", .03)
    return p.mesh()


def viaduct():
    """The low level line across the far end of the street (at the horizon in the frame)."""
    p = Part("viaduct"); y = Y1 + 4
    p.box(-80, 80, y, y + 9, 3.6, 5.0, "wall_grey"); p.box(-80, 80, y - .3, y + 9.3, 5.0, 5.6, "wall_grey")
    for x in range(-76, 80, 12): p.box(x - 1.0, x + 1.0, y + 1, y + 8, 0, 3.6, "wall_grey")
    for x in range(-80, 80, 3): p.box(x - .06, x + .06, y - .2, y, 5.6, 6.7, "steel")
    p.box(-80, 80, y - .25, y - .1, 6.65, 6.8, "steel")
    return p.mesh()


def cables():
    rnd = random.Random(8); p = Part("cables")
    # the two heavy spans that cross the top of the frame
    for a, b, sag, r in (((-WALLX, 41, 11.9), (WALLX, 45, 11.6), 1.45, .022), ((-WALLX, 39, 9.3), (WALLX, 42, 9.9), 1.5, .02)):
        p.sweep(K.catenary(a, b, sag, 24), r, "rubber", 6)
    for side, pts in ARMS:                                   # from each arm across the street to a bracket: one parallel bundle
        if rnd.random() < .25: continue
        dy = rnd.uniform(-26, 26); dz = rnd.uniform(-8, 2); sag = rnd.uniform(.8, 3.0); zb = max(7, pts[0].z + dz)
        for i, q in enumerate(pts):
            e = V((-side * WALLX, q.y + dy + (i - 1.5) * .5 * (1 if dy > 0 else -1), zb))
            p.sweep(K.catenary(q, e, sag + rnd.uniform(-.15, .15), 16), .014, "rubber", 5)
        p.box(-side * WALLX - .12, -side * WALLX + .12, pts[0].y + dy - 1.1, pts[0].y + dy + 1.1, zb - .12, zb + .02, "steel")
    arms = sorted(ARMS, key=lambda a: (a[0], a[1][0].y))     # arm to arm along each side
    for (s0, p0), (s1, p1) in zip(arms, arms[1:]):
        if s0 != s1: continue
        for a, b in zip(p0, p1): p.sweep(K.catenary(a, b, rnd.uniform(.5, 2.0), 16), .013, "rubber", 5)
    for side in (-1, 1):                                     # loops slung along the walls
        y = 20
        while y < 300:
            L = rnd.uniform(8, 22); z = rnd.uniform(5, 16); x = side * (WALLX - rnd.uniform(.3, .7))
            for k in range(rnd.randint(1, 3)): p.sweep(K.catenary((x, y, z + k * .12), (x, y + L, z + rnd.uniform(-1, 1)), rnd.uniform(.3, 1.6), 12), .012, "rubber", 5)
            y += L * rnd.uniform(.6, 1.4)
    for i in range(16):                                      # more spans across the street, at every height, on down the street
        y = 30 + i * 14 + rnd.uniform(-5, 5); za = rnd.uniform(7, 32); zb = za + rnd.uniform(-4, 4); dy = rnd.uniform(-10, 10); sag = rnd.uniform(.8, 2.6)
        for k in range(rnd.choice((1, 1, 2, 3))):
            p.sweep(K.catenary((-WALLX, y + k * .3, za + k * .1), (WALLX, y + dy + k * .3, zb + k * .1), sag + k * .05, 18), rnd.choice((.012, .016, .022)), "rubber", 5)
    for side in (-1, 1):                                     # long diagonals down the fronts (the frame has them on the right): feeders dropping from high brackets
        for i in range(10 if side > 0 else 5):
            y = rnd.uniform(25, 240); L = rnd.uniform(14, 40) * rnd.choice((-1, 1)); zt = rnd.uniform(14, 30)
            p.sweep(K.catenary((side * (WALLX - rnd.uniform(.4, 1.4)), y, zt), (side * (WALLX - .3), y + L, zt - rnd.uniform(6, 12)), rnd.uniform(.2, .8), 12), .012, "rubber", 5)
    K.obj(p.mesh(), C["cables"])


def dressing(level):
    rnd = random.Random(12); D = C["dressing"]
    # the transformer plinth on the right (X - Xcam about 4.7 to 7 at 48 m in the frame)
    pl = Part("plinth"); pl.box(1.9, WALLX, 44, 58, -.1, .2, "concrete", .03); K.obj(pl.mesh(), D)
    K.obj(M.transformer(0), D, (4.7, 49.2, .2), math.radians(90)); K.obj(M.transformer(1), D, (5.3, 54.6, .2), math.radians(90))
    K.obj(M.insulator_stack(2, 2), D, (2.45, 48.3, .2), 0)
    K.obj(M.flanged_pipe(3.6), D, (3.2, 49.6, .2), 0); K.obj(M.junction_cabinet(), D, (WALLX - .05, 45.5, .2), math.radians(-90))
    ris = Part("yard_pipes")
    for (x, y, r, h) in ((3.3, 51.0, .16, 2.9), (3.75, 51.3, .12, 3.3), (6.2, 51.5, .2, 7.5), (6.3, 46.2, .1, 9.0)):
        ris.pipe([(x, y, .2), (x, y, h), (x, y + 1.2, h + .01)] if h < 4 else [(x, y, .2), (x, y, h), (WALLX + .2, y, h + .6)], r, "tank", 12, bend=r * 2.5)
        ris.flange((x, y, 1.1), (0, 0, 1), r * 1.5, "rust", .05); ris.flange((x, y, h * .7), (0, 0, 1), r * 1.5, "rust", .05)
    for k in range(5):                                       # leads up from the bushings to the wall
        a = V((4.7 + rnd.uniform(-.3, .3), 48.5 + k * .35, 2.75)); b = V((WALLX - .1, 47 + k * 1.2, rnd.uniform(8, 12))); ris.sweep(K.catenary(a, b, rnd.uniform(.3, .9), 12), .02, "rubber", 5)
    for i in range(9):                                       # a low rail round the yard on the street side
        y = 44.3 + i * 1.7; ris.cyl((2.0, y, .2), (2.0, y, 1.15), .035, "pipe2", 8)
    ris.cyl((2.0, 44.3, 1.1), (2.0, 57.9, 1.1), .03, "pipe2", 8); ris.cyl((2.0, 44.3, .65), (2.0, 57.9, .65), .025, "pipe2", 8)
    K.obj(ris.mesh(), D)
    for y in np.arange(8, 120, 6.0):                         # bollards on the left kerb (one stands at about 38 m in the frame)
        if rnd.random() < .8: K.obj(M.bollard(), D, (-RW - .45, y + rnd.uniform(-.3, .3), KERB))
    spots = []
    def cluster(x, y, base, n, spread=.8):
        for i in range(n):
            kind = rnd.choice(("barrel", "barrel", "barrel2", "crate", "gas", "rubble"))
            xx = x + rnd.uniform(-spread, spread); yy = y + rnd.uniform(-spread * 1.6, spread * 1.6)
            if any(abs(xx - a) < .62 and abs(yy - b) < .62 for a, b in spots): continue
            spots.append((xx, yy))
            if kind.startswith("barrel"):
                o = K.obj(M.barrel(kind), D, (xx, yy, base), rnd.uniform(0, 6))
                if rnd.random() < .12: o.rotation_euler = (math.radians(90), 0, rnd.uniform(0, 6)); o.location.z = base + .3
            elif kind == "crate": K.obj(M.crate(rnd.choice((1.0, 1.2)), .8, rnd.choice((.6, .8)), rnd.randint(0, 2)), D, (xx, yy, base), rnd.uniform(0, 6))
            elif kind == "gas": K.obj(M.gas_cylinder(), D, (xx, yy, base), rnd.uniform(0, 6))
            else: K.obj(M.rubble(rnd.randint(0, 9), rnd.uniform(.15, .4)), D, (xx, yy, base), rnd.uniform(0, 6))
    for (x, y, n) in ((-5.8, 17, 6), (-5.9, 27, 5), (-6.0, 44, 7), (-5.7, 61, 6), (5.8, 14, 6), (5.9, 24, 7), (5.6, 33, 5), (5.9, 62, 8), (-5.9, 84, 6), (5.8, 80, 6), (5.8, 98, 7), (-5.8, 104, 6)):
        cluster(x, y, KERB, n)
    for (x, y) in ((3.6, 59.5), (3.9, 42.0), (-4.0, 70), (4.0, 86)): cluster(x, y, level + .005, 4, .5)
    K.obj(M.dumpster(), D, (-6.0, 34.5, KERB), math.radians(90)); K.obj(M.dumpster(), D, (5.9, 70.0, KERB), math.radians(-90))
    K.obj(M.cable_reel(), D, (5.6, 39.5, KERB), .3); K.obj(M.cable_reel(.6, .5), D, (-5.9, 52.5, KERB), 1.2)
    for (y, s) in ((22, -1), (57, -1), (30, 1), (76, 1), (95, -1)): K.obj(M.junction_cabinet(), D, (s * (WALLX - .05), y, KERB), math.radians(90 if s < 0 else -90))
    K.obj(M.grate(), D, (.2, 13.8, level + .012)); K.obj(M.grate(), D, (-4.15, 31.0, level - .005)); K.obj(M.grate(), D, (4.15, 63.0, level - .005))
    K.obj(M.manhole(), D, (1.6, 30.5, level + .012)); K.obj(M.manhole(), D, (-1.9, 66.0, level + .012))
    for i in range(36):                                      # heaps of dirt against the kerbs and the walls
        s = rnd.choice((-1, 1)); atwall = rnd.random() < .35; y = rnd.uniform(4, 110)
        x = s * (WALLX - rnd.uniform(.3, .7)) if atwall else s * (RW - rnd.uniform(.1, .7))
        K.obj(M.heap(rnd.randint(0, 11), rnd.choice((.4, .6, .8, 1.0))), D, (x, y, KERB - .01 if atwall else level - .015), rnd.uniform(0, 6), scale=(1, 1, rnd.uniform(.6, 1.3)))
    for i in range(160):                                     # loose rubble and scraps, thickest at the kerbs
        s = rnd.choice((-1, 1)); x = s * (RW - abs(rnd.gauss(0, 1.1)) - .05); y = rnd.uniform(4, 90)
        o = K.obj(M.rubble(rnd.randint(0, 9), rnd.choice((.04, .06, .09, .14))), D, (x, y, level - .01), rnd.uniform(0, 6))
    for i in range(60):
        s = rnd.choice((-1, 1)); K.obj(M.rubble(rnd.randint(0, 9), rnd.choice((.05, .08, .12))), D, (s * rnd.uniform(RW + .3, WALLX - .2), rnd.uniform(4, 100), KERB), rnd.uniform(0, 6))


# ------------------------------------------------------------------ the street
level = road(); sidewalks()
F = 4.0
# left side
building(-1, -30, 50, ((1, 5.0, 0), (8, F, 0), (2, F, 2.5)), "brick", 1, escapes=2, balconies=.12, risers=4, signs=3, oriels=2)
h1 = building(-1, 20, 56, ((1, 6.0, 0), (9, 4.2, 0), (2, 4.2, 3.0)), "dark", 2, risers=6, ducts=3, signs=1, acs=0, arms=((16, 15.5), (47, 18.0)))
put(M.tiered_awning(7, 5.5, 3.3, .5), C["left"], -1, 46.5, 8.2, 5.5, 0, "tiered_awning")
h2 = building(-1, 76, 57.2, ((1, 7.6, 0), (5, 4.3, 0), (4, 4.3, 1.2)), "stone", 3, risers=2, ducts=0, signs=3, balconies=.14, roof="ziggurat", arms=((30, 20),), oriels=3)
K.obj(turret(), C["left"], (-WALLX + 1.0, 80.0, 14.2), 0, "turret")
building(-1, 133.2, 42, ((1, 5.0, 0), (6, F, 0), (3, F, 2.0)), "grey", 4, escapes=1, risers=4, arms=((12, 22), (34, 30)), oriels=2, signs=2)
building(-1, 175.2, 55, ((1, 5.5, 0), (8, F, 0), (1, F, 2.0)), "brick", 5, escapes=2, balconies=.1, arms=((20, 26),), oriels=3, signs=2)
building(-1, 230.2, 60, ((1, 5.0, 0), (7, F, 0)), "green", 6, risers=5, arms=((30, 24),))
building(-1, 290.2, 55, ((1, 5.0, 0), (9, F, 0), (2, F, 3)), "grey", 7)
building(-1, 345.2, 75, ((1, 5.0, 0), (8, F, 0), (3, F, 3)), "brick", 8, risers=0, ducts=0, signs=0, lamps=False)
# right side (taller)
building(1, -30, 68, ((1, 5.0, 0), (10, F, 0), (3, F, 2.0)), "grey", 11, escapes=2, risers=5, ducts=2, signs=3, arms=((52, 14.0),), oriels=3)
building(1, 38, 70, ((1, 6.0, 0), (9, 4.4, 0), (5, 4.4, 1.5)), "green", 12, risers=7, ducts=3, signs=2, acs=.04, arms=((22, 21.0), (58, 26.0)), oriels=2, balconies=.06)
put(stepped_block(), C["right"], 1, 60.0, 13.6, 7.6, 0, "stepped_block")
building(1, 108, 52, ((1, 5.0, 0), (9, F, 0), (5, F, 2.0)), "brick", 13, escapes=2, balconies=.1, risers=4, arms=((10, 24), (30, 33), (46, 18)), oriels=3, signs=3)
building(1, 160, 55, ((1, 6.0, 0), (11, F, 0), (4, F, 2.5)), "stone", 14, kinds=(("twin", 4), ("grid", 3)), arms=((14, 38), (40, 28)), roof="ziggurat", oriels=3, balconies=.1)
building(1, 215, 60, ((1, 5.0, 0), (12, F, 0), (3, F, 2)), "grey", 15, risers=4, arms=((8, 50), (30, 41), (52, 30)))
building(1, 275, 70, ((1, 5.0, 0), (11, F, 0), (4, F, 3)), "dark", 16, arms=((20, 36),))
building(1, 345, 75, ((1, 5.0, 0), (12, F, 0), (3, F, 3)), "grey", 17, risers=0, ducts=0, signs=0, lamps=False)
K.obj(viaduct(), C["far"])
cables(); dressing(level)

sc["water_level"] = level
info = dict(units="metres", axes="+Y down the street, +X right, +Z up", wall_x=WALLX, road_half_width=RW, kerb=KERB, water_level=level,
            length=[Y0, Y1], stats=K.stats(), modules=len(M._cache))
json.dump(info, open(os.path.join(HERE, "street_info.json"), "w"), indent=1)
print("STREET", json.dumps(info["stats"]), "modules", len(M._cache), f"{time.time() - T0:.0f}s")
if "--dry" not in ARGS:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "street.blend"), compress=True)
    print("SAVED street.blend")
