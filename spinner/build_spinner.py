# build_spinner.py: the police spinner from refs/ref_1..8.jpg, built part by part.
#   blender -b --factory-startup --python build_spinner.py -- [--nobevel] [--noint] [--dry]
# Axes while building: +X forward, +Y left, +Z up, metres, ground z = 0.  Saved facing -Y.
# Parts list and measurements: PARTS.md.
import bpy, sys, os, math, json
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import importlib, spk
importlib.reload(spk)
import fittings as F
importlib.reload(F)
from spk import Kit, V, fillet, inset, plane, frame
from mathutils import Matrix, Euler

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

bpy.ops.wm.read_factory_settings(use_empty=True)
K = Kit("spinner")
PIVOTS = {}

# ================================================================= body section (cabin)
SP, ZR = 0.09, 1.57          # roof spine half width, roof height
YD, ZD = 0.82, 1.37          # door top edge (roof facet meets side glass)
YS, ZS = 1.04, 0.38          # body side, door bottom
ZK = 0.28                    # rocker bottom
YB, ZB = 0.80, 0.20          # belly edge
RL = math.hypot(YD - SP, ZR - ZD)
RN = V((0, (ZR - ZD) / RL, (YD - SP) / RL))        # roof facet normal


def zc(x):                   # beltline crease, falls towards the front
    return 0.915 + (x + 0.92) / 1.91 * (0.795 - 0.915)


def side(x, z, d=0.0):
    c = zc(x)
    if z <= c: return V((x, YS - d, z))
    t = (z - c) / (ZD - c)
    return V((x, YS + (YD - YS) * t - d * 0.9, z - d * 0.43))


def doorm(x, w, d=0.0):      # side below ZD, roof facet above it (unrolled towards the roof spine)
    if w <= ZD: return side(x, w, d)
    t = 1.0 - (w - ZD) / RL
    return V((x, SP + (YD - SP) * t, ZR - (ZR - ZD) * t)) - RN * d


CREASE = ((-0.92, 0.915), V((0.12, 1.91)).normalized())
FOLDS = [((0, ZD), (0, 1)), CREASE]


def mirror_loop(half):
    return [V(p) for p in half] + [V((p[0], -p[1], p[2])) for p in reversed(half)]


def M_at(c, rot=(0, 0, 0)):
    return Matrix.Translation(V(c)) @ Euler(rot, "XYZ").to_matrix().to_4x4()


# ================================================================= rear hull
# stations: spine edge, deck edge, shoulder, chine, sill, belly edge
ST_A = [(-.84, SP, ZR), (-.84, YD, ZD), (-.92, YS, .915), (-.85, YS, .78), (-.58, YS, ZK), (-.58, YB, ZB)]
ST_B = [(-1.40, .30, 1.37), (-1.39, .72, 1.35), (-1.48, 1.00, 1.12), (-1.35, 1.10, .85), (-1.45, .98, .40), (-1.45, .78, ZB)]
ST_C = [(-1.80, .30, 1.33), (-1.80, .70, 1.32), (-1.80, .98, 1.15), (-1.80, 1.10, .92), (-1.80, 1.00, .48), (-1.76, .76, .21)]
ST_D = [(-2.30, .30, 1.27), (-2.30, .70, 1.26), (-2.30, .97, 1.14), (-2.30, 1.06, .98), (-2.30, .98, .80), (-2.30, .76, .67)]
ST_E = [(-2.62, .30, 1.20), (-2.62, .70, 1.19), (-2.64, .96, 1.13), (-2.64, 1.00, 1.04), (-2.62, .95, .95), (-2.60, .80, .90)]
DECK = plane((-1.80, 0, 1.33), (-.82, 0, -.13), (0, -1, 0), out=(0, 0, 1))      # (u back along the deck, v to the right)
DKX = V((-.82, 0, -.13)).normalized(); DKY = V((0, -1, 0))


def hull():
    with K.g("body", sym=False, bev=0.012):
        nose = [(-1.40, 0, .9)] * 12
        h = K.loft("hull_rear", [nose] + [mirror_loop(s) for s in (ST_A, ST_B, ST_C, ST_D, ST_E)], "paint", closed=True, caps=(False, True), tri=True)
        K.bevnow(h, .02, 3)
        cuts = []
        # deck bay, tail light recesses, fascia slots, side recesses and tick slots
        bay_in = [(.13, -.37), (.34, -.49), (.78, -.42), (.78, .42), (.34, .49), (.13, .37)]
        cuts.append(K.prism("c_bay", DECK.O, DKX, DKY, bay_in, -.10, .10, "paint_in"))
        for sgn in (1, -1):
            cuts.append(K.box("c_tl", (-2.70, min(.56 * sgn, .94 * sgn), .955), (-2.585, max(.56 * sgn, .94 * sgn), 1.085), "dark"))
            cuts.append(K.obox("c_rec", (-1.40, 1.02 * sgn, .335), (.26, .12, .035), "dark", rot=(math.radians(-22) * sgn, 0, 0)))
            for (x, z, a) in ((-2.36, .73, 35), (-2.02, .56, 35), (-1.80, .37, 35), (-2.52, 1.00, 0), (-2.20, 1.04, 0)):
                cuts.append(K.obox("c_tick", (x, .98 * sgn, z), (.055, .30, .013), "dark", rot=(0, math.radians(a), 0)))
        for y in (-.22, 0, .22):
            cuts.append(K.obox("c_slot", (-2.50, y, .80), (.05, .024, .12), "dark", rot=(math.radians(14), math.radians(-43), 0)))
        A, B, C, D, E = ST_A, ST_B, ST_C, ST_D, ST_E
        for sgn in (1, -1):
            m = lambda p: V((p[0], p[1] * sgn, p[2]))
            # panel joints: B panel, quarter panel front edge, a vertical joint ahead of the tail, deck joint
            cuts.append(blade([m(B[0]), m(B[1]), m(B[2]), m(A[2])], (0, .7 * sgn, .7)))
            cuts.append(blade([m(B[3]), m((-.60, YS, ZK + .02))], (0, sgn, -.1)))
            cuts.append(blade([m(D[1]), m(D[2]), m(D[3]), m(D[4])], (0, sgn, .2)))
        cuts.append(K.cyl("c_rwell", (-1.98, -.21, .36), (-1.98, .21, .36), .165, n=28, mat="dark"))
        K.cut(h, cuts)
        # rocker and belly under the doors: sill top, rocker face, tooth-strip recess, belly
        sec = lambda x: [(x, YS - .08, ZS), (x, YS, ZS), (x, YS, ZK), (x, YS - .035, ZK), (x, YS - .035, ZK - .035), (x, YB, ZB),
                         (x, -YB, ZB), (x, -YS + .035, ZK - .035), (x, -YS + .035, ZK), (x, -YS, ZK), (x, -YS, ZS), (x, -YS + .08, ZS)]
        K.loft("tub", [sec(-.58), sec(1.25)], "paint", closed=False)
        K.box("firewall", (1.21, -YS + .01, ZB), (1.25, YS - .01, .97), "dark")
        # roof spine between the doors, with a latch receiver for each door
        K.ext("roof_spine", [(-SP + .004, ZR), (SP - .004, ZR), (SP - .026, ZR - .06), (-SP + .026, ZR - .06)], "x", -.84, .02, "paint_red")
        K.box("spine_cap", (-.80, -.05, ZR), (-.02, .05, ZR + .012), "paint_red", bev=.004)
        for x in (-.70, -.42, -.14):
            K.box("spine_latch", (x - .04, -.05, ZR - .068), (x + .04, .05, ZR - .058), "steel", bev=.003)
    with K.g("body", sym=True, bev=0.004):
        # tooth strip in the rocker recess, marker lamp pods under it
        K.multi("sill_teeth", [((x, YS - .034, ZK - .032), (x + .013, YS - .006, ZK - .004)) for x in [(-.55 + i * .0225) for i in range(70)]], "dark")
        K.box("sill_strip", (-.56, YS - .036, ZK - .036), (1.03, YS - .03, ZK), "dark")
        for xc in (-.224, .70):
            ol = [(xc - .12, .215), (xc - .09, .245), (xc + .09, .245), (xc + .12, .215), (xc + .09, .185), (xc - .09, .185)]
            K.ext("lamp_pod", ol, "y", .93, 1.012, "dark")
            K.ext("lamp_lens", inset(ol, .012), "y", 1.004, 1.016, "lamp_red")
            K.box("lamp_stem", (xc - .05, .95, .24), (xc + .05, 1.0, .26), "dark")
        C3, D3, C4, D4 = V(ST_C[3]), V(ST_D[3]), V(ST_C[4]), V(ST_D[4])
        Q = lambda u, v: (C3.lerp(D3, u)).lerp(C4.lerp(D4, u), v)
        plate("chevron", [Q(.30, .04), Q(.97, .04), Q(.97, .96), Q(.55, .96), Q(.30, .50)], .0, .009, "paint")
        K.ext("sill_bracket", [(-.03, .25), (.05, .25), (.03, .21), (-.01, .21)], "y", .96, 1.0, "dark")
        # raised panels on the rear quarter (panel joints run along their edges)
        A, B, C, D, E = ST_A, ST_B, ST_C, ST_D, ST_E


def blade(pts, nrm, w=.004, d=.012):
    """A thin cutter along a polyline lying on the skin: cuts a panel joint w wide, about d deep."""
    pts = [V(p) for p in pts]; n = V(nrm).normalized(); secs = []
    for i, p in enumerate(pts):
        t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized(); s_ = t.cross(n).normalized() * (w / 2)
        secs.append([p - n * d - s_, p - n * d + s_, p + n * .05 + s_, p + n * .05 - s_])
    return K.loft("c_blade", secs, "dark", closed=True, caps=(True, True))


def plate(name, pts, ins, thick, mat="paint", out=None):
    """A raised plate on a flat facet: the facet outline inset, lifted `thick` off the surface."""
    pts = [V(p) for p in pts]; c = sum(pts, V((0, 0, 0))) / len(pts)
    n = V((0, 0, 0))
    for i in range(len(pts)): n += (pts[i] - c).cross(pts[(i + 1) % len(pts)] - c)
    n.normalize()
    o = out if out is not None else (c - V((c.x, 0, .8)))
    if n.dot(V(o)) < 0: n = -n
    eu = (pts[1] - pts[0]).normalized(); ev = n.cross(eu)
    p2 = [((p - c).dot(eu), (p - c).dot(ev)) for p in pts]
    q = [c + eu * a + ev * b + n * thick for a, b in inset(p2, ins)]
    return K.slab(name, q, thick + .004, mat, out=n)


# ================================================================= doors (scissor: hinged at the front upper corner, by the A pillar foot)
# The roof part of each door stops 5 cm short of the header, which is raked back under it, so the door can lift.
HINGE = V((1.19, YS - .025, .99)); HINGE_TILT = math.radians(15)      # hinge leans so the open door stands a little outwards
DOOR = [(-.84, ZD + RL), (-.03, ZD + RL), (-.03, ZD), (.03, ZD), (1.12, .87), (.99, .795), (.99, ZS + .02), (-.60, ZS + .02), (-.92, .915), (-.84, ZD)]
WIN_ROOF = [(-.74, ZD + .09), (-.07, ZD + .09), (-.06, ZD + RL - .07), (-.74, ZD + RL - .07)]
WIN_UP = [(-.776, 1.287), (-.032, 1.287), (.80, .942), (.573, .883), (-.673, .934), (-.80, 1.028)]
WIN_LO = [(-.50, .83), (.71, .787), (.71, .587), (.036, .535)]


def doors():
    with K.g("door_L", sym=True, bev=0.004):
        holes = [fillet(WIN_ROOF, .06, 4), fillet(WIN_UP, .05, 4), fillet(WIN_LO, .035, 4)]
        skin = K.panel("door_skin", fillet(inset(DOOR, .004), [0, 0, 0, 0, .02, .02, .05, .05, .02, 0], 3), holes, doorm, .055, "paint", folds=FOLDS)
        gm = lambda u, w, d=0.0: doorm(u, w, d + .022)
        with K.g("door_L_glass"):
            for nm, h in zip(("roof", "upper", "lower"), holes):
                o = K.panel("door_glass_" + nm, inset(h, -.01), [], gm, .004, "glass", folds=FOLDS); o["bev"] = 0.0
        # each pane sits in a rubber gasket that laps 14 mm over its edge, with a black frit band printed behind the glass
        for nm, h in zip(("roof", "upper", "lower"), holes):
            o = K.panel("door_gasket_" + nm, inset(h, -.004), [inset(h, .014)], lambda u, w, d=0.0: doorm(u, w, d + .011), .012, "rubber", folds=FOLDS); o["bev"] = .003
            o = K.panel("door_frit_" + nm, inset(h, -.008), [inset(h, .034)], lambda u, w, d=0.0: doorm(u, w, d + .0285), .0015, "frit", folds=FOLDS); o["bev"] = 0.0
        # hinge knuckle and arm at the front upper corner, latch tongues along the roof edge
        K.rcyl("hinge_knuckle", (HINGE.x, YS - .045, HINGE.z), (HINGE.x, YS - .005, HINGE.z), .028, 16, "steel")
        K.tube("hinge_arm", [(1.00, YS - .025, .905), (1.06, YS - .025, .955), (HINGE.x, YS - .025, HINGE.z)], .014, 10, "steel", bend=.03)
        K.box("hinge_foot", (.93, YS - .042, .875), (1.02, YS - .008, .915), "steel", bev=.004)
        for x in (-.70, -.42, -.14):
            K.box("latch_tongue", (x - .03, SP + .004, ZR - .075), (x + .03, SP + .03, ZR - .058), "steel", bev=.003)
    with K.g("body", sym=True, bev=0.004):
        # the fixed half of the hinge: a bracket inside the fender carrying the pin, and a gas strut stub
        K.box("hinge_base", (HINGE.x - .05, YS - .075, .88), (HINGE.x + .07, YS + .02, .925), "steel", bev=.006)
        for y0 in (YS - .069, YS - .003):
            K.ext("hinge_cheek", fillet([(HINGE.x - .045, .92), (HINGE.x + .06, .92), (HINGE.x + .035, HINGE.z + .04), (HINGE.x - .03, HINGE.z + .04)], .012, 2), "y", y0, y0 + .02, "steel")
        K.rcyl("hinge_pin", (HINGE.x, YS - .072, HINGE.z), (HINGE.x, YS + .02, HINGE.z), .011, 12, "steel")
        K.multi("hinge_bolts", [((HINGE.x + dx - .008, YS - .027 + dy - .008, .925), (HINGE.x + dx + .008, YS - .027 + dy + .008, .931)) for dx in (-.035, .055) for dy in (-.035, .035)], "steel")
    with K.g("door_L", sym=True, bev=0.0012):
        # door release near the rear lower corner, where the maquette has its handle: a framed pan cut into the skin with a
        # hinged paddle and a lock (fittings.py, refs/design/sheet_06)
        MH_ = frame((-.31, YS, .475), z=(0, 1, 0), x=(-1, 0, 0))
        K.cut(skin, [F.pan_cutter(K, MH_)])
        F.paddle_release(K, MH_)


# ================================================================= windshield, header, pillars, cowl
WX0, WZ0, WX1, WZ1 = 0.10, 1.40, 1.12, 1.00
WS_L = math.hypot(WX1 - WX0, WZ1 - WZ0)
WSM = plane((WX0, 0, WZ0), (0, 1, 0), (WX1 - WX0, 0, WZ1 - WZ0), out=(1, 0, 1))
P1 = V((.10, .74, 1.40)); P2 = V((.03, .82, ZD)); P3 = V((1.12, 1.04, .87)); P4 = V((1.12, .90, 1.00))


def windshield():
    with K.g("body", sym=False, bev=0.005):
        outer = [(-.74, 0), (.74, 0), (.90, WS_L), (-.90, WS_L)]
        hole = fillet([(-.66, .07), (.66, .07), (.79, .86), (.66, WS_L - .08), (-.66, WS_L - .08), (-.79, .86)], .07, 5)
        o = K.panel("ws_frame", outer, [hole], WSM, .05, "paint", []); o["bev"] = .008
        with K.g("body_glass"):
            o = K.panel("ws_glass", inset(hole, -.012), [], lambda u, v, d=0.0: WSM(u, v, d + .02), .0055, "glass_ws"); o["bev"] = 0.0
        o = K.panel("ws_gasket", inset(hole, -.004), [inset(hole, .016)], lambda u, v, d=0.0: WSM(u, v, d + .009), .012, "rubber", []); o["bev"] = .003
        o = K.panel("ws_frit", inset(hole, -.008), [inset(hole, .045)], lambda u, v, d=0.0: WSM(u, v, d + .0285), .0015, "frit", []); o["bev"] = 0.0
        # two wiper arms parked along the base of the screen
        for pu in (.45, -.10):
            pv = WSM(pu, WS_L - .05, -.012)
            tip = WSM(pu - .52, WS_L - .11, -.014)
            K.rcyl("wiper_boss", WSM(pu, WS_L - .05, .0), WSM(pu, WS_L - .05, -.03), .018, 12, "dark")
            K.tube("wiper_arm", [pv, pv.lerp(tip, .5) + V((0, 0, .012)), tip], .006, 6, "dark", bend=.05)
            K.tube("wiper_blade", [tip.lerp(pv, .62) - V((0, 0, .004)), tip - V((0, 0, .004))], .0045, 5, "rubber")
        # header: follows the roof, closes the gap down to the windshield top
        def hs_(y):
            zr = ZR if abs(y) <= SP else ZR - (abs(y) - SP) / (YD - SP) * (ZR - ZD)
            return [(.025, y, zr), (.05, y, zr), (.13, y, min(zr - .03, 1.40)), (.025, y, zr - .09), (-.03, y, zr - .10)]
        o = K.loft("header", [hs_(y) for y in (-.73, -SP, SP, .73)], "paint", closed=True, caps=(True, True)); o["bev"] = .008
        # cowl: plate with louvres and a perforated panel, front lip with a slot
        cw = K.slab("cowl", [(1.12, -.90, 1.00), (1.12, .90, 1.00), (1.46, .66, .95), (1.46, -.66, .95)], .035, "paint_red", out=(0, 0, 1))
        cuts = []
        for yc in (-.24, 0, .24):
            for i in range(3):
                x = 1.33 + i * .03
                cuts.append(K.obox("c_louv", (x, yc, .97), (.013, .17, .12), "dark", rot=(0, math.radians(-8), 0)))
        cuts.append(K.multi("c_perf", [((1.17 + i * .014, -.115 + j * .0145, .9), (1.178 + i * .014, -.107 + j * .0145, 1.05)) for i in range(5) for j in range(16)], "dark"))
        K.cut(cw, cuts)
        K.box("cowl_under", (1.14, -.60, .88), (1.45, .60, .935), "dark")
        for sgn in (1, -1):
            K.multi("cowl_screws", [((1.15 + t * .29 - .007, sgn * (.84 - t * .205) - .007, 1.0 - t * .046), (1.15 + t * .29 + .007, sgn * (.84 - t * .205) + .007, 1.004 - t * .046)) for t in (0, .33, .66, 1)], "steel")
        K.multi("cowl_screws_f", [((1.435, y - .007, .953), (1.449, y + .007, .957)) for y in (-.5, -.25, 0, .25, .5)], "steel")
        lip = K.slab("cowl_lip", [(1.465, -.60, .935), (1.465, .60, .935), (1.60, .52, .905), (1.60, -.52, .905)], .035, "paint_red", out=(0, 0, 1))
        K.cut(lip, [K.box("c_lipslot", (1.52, -.008, .85), (1.57, .008, 1.0), "dark")])
        K.box("cowl_step", (1.44, -.62, .90), (1.475, .62, .945), "paint")
        # raised border lines on the cowl (the angled joints to the pillars)
        for sgn in (1, -1):
            K.tube("cowl_trim", [(1.13, .86 * sgn, 1.003), (1.45, .63 * sgn, .955)], .006, 6, "paint_red")
    with K.g("body", sym=True, bev=0.005):
        o = K.slab("a_pillar", [P1, P2 + (P1 - P2).normalized() * .082, P3 + (P4 - P3).normalized() * .082, P4], .05, "paint", out=(1, 1, 1)); o["bev"] = .008
        K.slab("cowl_wing", [(1.12, .90, 1.00), P3 + V((0, 0, .0)), (1.50, 1.07, .865), (1.46, .66, .95)], .035, "paint", out=(0, 0, 1))
        K.panel("fender", fillet(inset([(.99, ZS + .02), (1.25, ZS + .02), (1.25, .845), (1.12, .855), (.99, .78)], .004), .012, 2), [], side, .03, "paint", [CREASE])
        K.box("fender_low", (.99, YS - .03, ZK), (1.25, YS, ZS + .016), "paint")
        # flap over the pod root, three slats near its front edge
        fp = [(1.30, .72, .885), (1.80, .74, .845), (1.76, 1.05, .835), (1.30, 1.07, .875)]
        K.slab("pod_flap", fp, .022, "paint", out=(0, 0, 1))
        K.slab("pod_flap_lip", [(1.76, .76, .846), (1.80, .76, .825), (1.76, 1.03, .815), (1.72, 1.03, .838)], .02, "paint", out=(0, 0, 1))
        for i in range(3):
            K.obox("flap_slat", (1.60 + i * .035, .905, .862 - i * .003), (.016, .16, .012), "dark", rot=(0, math.radians(5), math.radians(4)))
        K.obox("flap_rib", (1.42, .90, .88), (.10, .24, .014), "paint", rot=(0, math.radians(3), 0), bev=.004)


# ================================================================= engine bay between the pods
def engine():
    with K.g("body", sym=False, bev=0.006):
        K.box("bay_floor", (1.25, -.74, .30), (1.76, .74, .335), "dark", bev=.006)
        K.box("bay_roof", (1.25, -.70, .80), (1.52, .70, .905), "dark", bev=.01)
        K.box("bay_back", (1.25, -.74, .33), (1.33, .74, .80), "dark")
        # finned drum: core on a cross axle, ten plate fins
        K.rcyl("drum_core", (1.55, -.29, .58), (1.55, .29, .58), .15, 28, "steel")
        fin = fillet([(1.39, .36), (1.71, .36), (1.71, .82), (1.39, .82)], .10, 5)
        for i in range(16):
            y = -.262 + i * .034
            o = K.ext("drum_fin", fin, "y", y, y + .014, "steel"); o["bev"] = .003
        K.rcyl("drum_axle", (1.55, -.56, .58), (1.55, .56, .58), .03, 12, "dark")
        # right-hand bracket (car's right): an upright loop plate with a crossbar and a wedge cap up to the lip
        FR = plane((1.735, 0, 0), (0, 1, 0), (0, 0, 1), out=(1, 0, 0))
        ol = fillet([(-.545, .35), (-.365, .35), (-.365, .87), (-.545, .87)], .045, 3)
        hl = fillet([(-.495, .47), (-.415, .47), (-.415, .79), (-.495, .79)], .038, 3)
        K.panel("brk_loop", ol, [hl], FR, .07, "paint", [])
        K.box("brk_bar", (1.68, -.495, .615), (1.72, -.415, .645), "paint")
        K.ext("brk_cap", [(1.60, .905), (1.76, .87), (1.74, .80), (1.60, .80)], "y", -.54, -.37, "paint")
        K.box("brk_foot", (1.60, -.55, .335), (1.74, -.36, .37), "dark", bev=.006)
        # left-hand unit (car's left): a framed canister box with clamps
        K.box("can_body", (1.50, .35, .37), (1.72, .57, .86), "paint", bev=.012)
        for y in (.355, .55):
            K.box("can_rail", (1.715, y, .39), (1.74, y + .02, .84), "paint", bev=.004)
        for z in (.40, .82):
            K.box("can_band", (1.715, .35, z), (1.745, .57, z + .025), "paint", bev=.004)
            K.box("can_clamp", (1.60, .565, z - .01), (1.66, .595, z + .04), "steel", bev=.004)
        K.box("can_lid", (1.52, .37, .86), (1.70, .55, .885), "paint", bev=.006)
        # plumbing: feed pipes from the firewall into the drum ends, a drain cock at the floor
        K.tube("pipe_a", [(1.33, -.42, .70), (1.45, -.42, .70), (1.45, -.34, .62), (1.50, -.30, .58)], .018, 8, "steel", bend=.03)
        K.tube("pipe_b", [(1.33, .10, .74), (1.40, .10, .74), (1.40, .10, .66)], .014, 8, "steel", bend=.025)
        K.tube("drain", [(1.66, -.58, .36), (1.74, -.58, .36), (1.80, -.59, .33)], .012, 8, "steel", bend=.02)
        K.rcyl("drain_cock", (1.79, -.59, .335), (1.84, -.595, .31), .016, 10, "steel")
        for y in (-.57, .58):
            K.box("bay_post", (1.70, y - .015, .335), (1.74, y + .015, .80), "dark")
        # an upright lamp strip in each side unit.  With the two pod lenses these make the four upright amber bars the
        # car shows from the front in the film (refs/ref_9.jpg).  u of the atlas strip runs up the lamp.
        K.box("baylamp_back", (1.655, -.50, .465), (1.674, -.41, .795), "dark")
        K.quad_uv("baylamp_R", [(1.676, -.427, .49), (1.676, -.427, .77), (1.676, -.483, .77), (1.676, -.483, .49)], LREG["bay"], mat="lights")
        K.box("baylamp_back", (1.716, .425, .465), (1.7215, .495, .795), "dark")
        K.quad_uv("baylamp_L", [(1.7222, .488, .49), (1.7222, .488, .77), (1.7222, .432, .77), (1.7222, .432, .49)], LREG["bay"], mat="lights")


# ================================================================= front pods
# Outer side from the maquette (ref_1, ref_5).  Width and front from the full-size prop (refs/ref_13.jpg): tall narrow
# slabs with an upright face, a collar round the nose, and a smoked lens recessed in a raised surround that covers
# most of the face, with a sloping hood panel above the lens.
POD = [(1.24, .82), (2.65, .765), (2.65, .06), (2.05, .09), (1.40, .265), (1.40, .47), (1.24, .47)]
PODR = [.045, .06, .08, .05, .045, .02, .03]
PY0, PY1 = 0.76, 1.08
PFX = 2.65                                                   # the face plane
LAMP_POD = (PY0 + .072, PY1 - .072, .238, .615)              # pod lens on the face: y0, y1, z0, z1
LAMP_TOP = .692                                              # top of the recess (hood panel between this and the lens)
LREG = {"tail": (0.0, 0.75, 1.0, 1.0), "pod": (0.0, 0.0, 0.34, 0.75), "bay": (0.375, 0.625, 1.0, 0.75)}     # textures/lights.png, see tex_lights.py
rect = lambda a, b, c, d: [(a, c), (b, c), (b, d), (a, d)]


def zt(x):                    # pod top height
    return .82 - (x - 1.24) * (.055 / 1.41)


def pods():
    yc = (PY0 + PY1) / 2; y0, y1, z0, z1 = LAMP_POD
    with K.g("pod_L", sym=True, bev=0.04):
        prof = fillet(POD, PODR, 5)
        sh = K.ext("pod_shell", prof, "y", PY0, PY1, "paint"); K.bevnow(sh, seg=3)
        K.cut(sh, [K.cyl("c_well", (2.25, PY0 + .035, .12), (2.25, PY1 - .055, .12), .15, n=32, mat="dark"),
                   K.box("c_hood", (PFX - .05, y0, z1), (PFX + .05, y1, LAMP_TOP - .002), "dark")])
    with K.g("pod_L", sym=True, bev=0.006):
        # outer face plate, 12 mm proud, with two pockets, two slots
        pl = fillet([(1.46, .76), (2.40, .72), (2.49, .66), (2.49, .24), (2.42, .12), (2.06, .145), (1.46, .31)], [.03, .05, .06, .08, .05, .03, .03], 4)
        op = K.ext("pod_plate", pl, "y", PY1 - .01, PY1 + .012, "paint")
        cuts = []
        cuts.append(K.ext("c_pock1", [(2.13, .69), (2.31, .69), (2.22, .60), (2.13, .60)], "y", PY1 - .04, PY1 + .05, "dark"))
        cuts.append(K.ext("c_pock2", [(2.11, .24), (2.26, .24), (2.19, .155), (2.11, .155)], "y", PY1 - .04, PY1 + .05, "dark"))
        for z in (.625, .39):
            cuts.append(K.ext("c_pslot", fillet([(1.52, z - .013), (1.72, z - .013), (1.72, z + .013), (1.52, z + .013)], .012, 3), "y", PY1 - .02, PY1 + .05, "dark"))
        K.cut(op, cuts)
        K.cut(sh, [K.ext("c_pock1b", [(2.13, .69), (2.31, .69), (2.22, .60), (2.13, .60)], "y", PY1 - .04, PY1 + .05, "dark"),
                   K.ext("c_pock2b", [(2.11, .24), (2.26, .24), (2.19, .155), (2.11, .155)], "y", PY1 - .04, PY1 + .05, "dark")])
        # raised step round each pocket (a second skin over the front half of the plate)
        st1 = K.ext("pod_step1", fillet([(2.07, .728), (2.36, .712), (2.47, .65), (2.47, .56), (2.12, .56), (2.07, .60)], [.01, .04, .06, .01, .01, .02], 3), "y", PY1 + .008, PY1 + .022, "paint")
        K.cut(st1, [K.ext("c_pk", [(2.13, .69), (2.31, .69), (2.22, .60), (2.13, .60)], "y", PY1 - .04, PY1 + .05, "dark")])
        st2 = K.ext("pod_step2", fillet([(2.07, .29), (2.47, .29), (2.47, .25), (2.40, .135), (2.07, .15)], [.02, .01, .06, .05, .01], 3), "y", PY1 + .008, PY1 + .022, "paint")
        K.cut(st2, [K.ext("c_pk", [(2.11, .24), (2.26, .24), (2.19, .155), (2.11, .155)], "y", PY1 - .04, PY1 + .05, "dark")])
        # screws round the outer plate, one every 20 cm or so, set in from the edge
        ring = inset(pl, .028); L = len(ring)
        K.multi("pod_screws", [((ring[i].x - .007, PY1 + .012, ring[i].y - .007), (ring[i].x + .007, PY1 + .0155, ring[i].y + .007)) for i in range(0, L, max(1, L // 16))], "steel")
        # tick slots on the upper outer edge
        for x in (1.62, 2.07, 2.27):
            K.obox("pod_tick", (x, PY1 - .075, zt(x) + .001), (.012, .05, .01), "dark", rot=(0, math.radians(2.3), 0))
        # two blocks on the inner top edge
        for x0 in (1.60, 1.88):
            K.obox("pod_block", (x0 + .12, PY0 + .10, zt(x0 + .12) + .018), (.24, .11, .06), "paint", rot=(0, math.radians(2.3), 0), bev=.006)
        # collar round the nose, a finger proud, and the rim line behind it
        K.ext("pod_collar", fillet(rect(PY0 - .011, PY1 + .011, .054, zt(2.53) + .011), .052, 4), "x", 2.50, 2.56, "paint")
        K.ext("pod_rim", fillet(rect(PY0 - .004, PY1 + .004, .0695, zt(2.38) + .004), .045, 4), "x", 2.36, 2.40, "paint")
        # lamp: a raised surround on the face, the lens recessed in it over a panel of LEDs, a sloping hood panel in a
        # pocket above the lens
        bz = K.ext("pod_lamp_frame", fillet(rect(y0 - .037, y1 + .037, z0 - .048, LAMP_TOP + .033), .04, 4), "x", PFX - .01, PFX + .022, "steel"); bz["bev"] = .004
        K.cut(bz, [K.ext("c_podlamp", fillet(rect(y0 - .004, y1 + .004, z0 - .004, LAMP_TOP), .022, 3), "x", PFX - .05, PFX + .05, "dark")])
        K.ext("pod_lamp_back", fillet(rect(y0 - .002, y1 + .002, z0 - .002, z1 + .002), .02, 3), "x", PFX - .005, PFX + .0028, "dark")
        xl = PFX + .0035
        K.quad_uv("pod_leds", [(xl, y0 + .006, z0 + .006), (xl, y1 - .006, z0 + .006), (xl, y1 - .006, z1 - .006), (xl, y0 + .006, z1 - .006)], LREG["pod"], mat="lights")
        o = K.slab("pod_hood", [(PFX + .002, y0, z1 + .002), (PFX + .002, y1, z1 + .002), (PFX - .036, y1, LAMP_TOP - .003), (PFX - .036, y0, LAMP_TOP - .003)], .006, "paint", out=(1, 0, 1)); o["bev"] = .002
        K.multi("pod_lamp_screws", [((PFX + .022, y - .005, z - .005), (PFX + .024, y + .005, z + .005)) for y in (y0 - .02, y1 + .02) for z in (z0 + .03, (z0 + LAMP_TOP) / 2, LAMP_TOP - .03)], "dark")
        with K.g("body_glass", sym=True, bev=0.0):
            o = K.ext("pod_lens", fillet(rect(y0, y1, z0, z1), .018, 3), "x", PFX + .007, PFX + .013, "glass"); o["bev"] = 0.0
        # inner face: raised box with a D handle, two pairs of pegs
        o = K.ext("pod_inbox", fillet([(1.50, .70), (2.22, .655), (2.22, .30), (1.50, .30)], .05, 4), "y", PY0 - .11, PY0 + .01, "paint"); o["bev"] = .02
        F.d_handle(K, frame((2.085, PY0 - .117, .485), z=(0, -1, 0), x=(0, 0, 1)), L=.21, H=.052)      # grab handle on its backing plate (fittings.py, sheet_06)
        K.ext("pod_dplate", fillet([(2.02, .64), (2.15, .64), (2.15, .33), (2.02, .33)], .03, 3), "y", PY0 - .117, PY0 - .105, "paint")
        for z in (.50, .30):
            for dz in (0, .035):
                K.rcyl("pod_peg", (2.47, PY0, z + dz), (2.47, PY0 - .05, z + dz - .006), .009, 8, "steel")
        # neck to the body: three accordion ribs round a core
        K.box("pod_neck", (1.14, PY0 + .04, .24), (1.30, PY1 - .04, .78), "dark", bev=.01)
        K.box("pod_root", (1.24, PY0 + .03, .22), (1.44, PY1 - .03, .49), "dark", bev=.012)
        for x in (1.20, 1.22, 1.24):
            K.box("neck_rib", (x, PY0 + .02, .22), (x + .012, PY1 - .02, .80), "dark", bev=.004)
    wheel("wheel_FL", (2.25, yc - .01, .12), .12, .20, True)
    with K.g("pod_L", sym=True, bev=0.004):
        K.rcyl("axle_f", (2.25, PY0 + .025, .12), (2.25, PY1 - .045, .12), .02, 12, "steel")

def wheel(grp, c, r, w, sym):
    c = V(c); PIVOTS[grp] = c
    if sym: PIVOTS[grp[:-2] + "FR"] = V((c.x, -c.y, c.z))
    M = Matrix.Translation(c) @ Matrix.Rotation(math.pi / 2, 4, "X")
    with K.g(grp, sym=sym, bev=0.0):
        prof = [(r * .56, -w / 2), (r * .88, -w / 2), (r * .97, -w / 2 + .018), (r, -w / 2 + .05), (r, w / 2 - .05), (r * .97, w / 2 - .018), (r * .88, w / 2), (r * .56, w / 2)]
        o = K.lathe("tyre", prof, n=48, mat="rubber"); o["smooth"] = 1; K.tf(o, M)
        n = 40; items = []
        for i in range(n):
            a = 2 * math.pi * i / n
            items.append((M @ Matrix.Rotation(a, 4, "Z") @ Matrix.Translation((r + .002, 0, 0)), (.006, .008, w / 2 - .045)))
        K.multi("tread", items, "rubber")
        hp = [(0, -w / 2 + .05), (r * .30, -w / 2 + .05), (r * .34, -w / 2 + .02), (r * .57, -w / 2 + .012), (r * .57, w / 2 - .012), (r * .34, w / 2 - .02), (r * .30, w / 2 - .05), (0, w / 2 - .05)]
        o = K.lathe("hub", hp, n=24, mat="steel"); o["smooth"] = 1; K.tf(o, M)
        K.multi("hub_bolts", [(M @ Matrix.Rotation(2 * math.pi * i / 6, 4, "Z") @ Matrix.Translation((r * .44, 0, s * (w / 2 - .012))), (.012, .012, .006)) for i in range(6) for s in (1, -1)], "steel")


# ================================================================= roof equipment (behind the cabin, on the falling roof)
def roofgear():
    with K.g("body", sym=False, bev=0.006):
        # plinth under everything
        K.loft("gear_plinth", [[(-.86, y, z0), (-1.46, y, z0 - .17), (-1.42, y * .92, z1 - .10), (-.90, y * .92, z1)] for (y, z0, z1) in ((-.60, 1.40, 1.46), (-.2, 1.52, 1.56), (.2, 1.52, 1.56), (.66, 1.39, 1.46))],
               "paint", closed=True, caps=(True, True))
        # fin: wedge housing, wide at the foot, louvred front
        fs = lambda x, yb, yt, zb, zt_: [(x, -yb, zb), (x, yb, zb), (x, yt, zt_), (x, -yt, zt_)]
        K.loft("fin", [fs(-.85, .165, .075, 1.50, 1.775), fs(-1.07, .15, .065, 1.44, 1.77), fs(-1.68, .10, .05, 1.335, 1.43)], "paint", closed=True, caps=(True, True))
        FF = plane((-.845, 0, 0), (0, 1, 0), (0, 0, 1), out=(1, 0, 0))
        fo = [(-.18, 1.49), (.18, 1.49), (.085, 1.79), (-.085, 1.79)]
        K.panel("fin_flange", fillet(fo, .025, 3), [fillet(inset(fo, .035), .015, 2)], FF, .03, "paint_red", [])
        FF.O = V((-.795, 0, 0))
        for i in range(8):
            z = 1.545 + i * .027; hw = .135 - (z - 1.52) / .27 * .085
            K.obox("fin_slat", (-.85, 0, z), (.03, hw * 2, .009), "dark", rot=(0, math.radians(-25), 0))
        K.box("fin_back", (-.885, -.12, 1.52), (-.87, .12, 1.76), "dark")
        K.cut(next(o for o in K.parts if o.name.startswith("fin") and o.name.split(".")[0] == "fin"),
              [K.obox("c_finslot", (-1.50, 0, 1.47), (.16, .07, .06), "dark", rot=(0, math.radians(-10), 0))])
        # antenna on the car's right: pyramid base, ball stack, stub
        K.loft("ant_base", [[(-1.40, -.58, 1.375), (-.98, -.58, 1.43), (-.98, -.22, 1.50), (-1.40, -.22, 1.40)],
                            [(-1.31, -.50, 1.57), (-1.06, -.50, 1.57), (-1.06, -.30, 1.57), (-1.31, -.30, 1.57)]], "paint", closed=True, caps=(True, True))
        o = K.lathe("ant_stack", [(0, 0), (.022, 0), (.022, .012), (.05, .03), (.058, .06), (.05, .09), (.026, .105), (.026, .118), (.016, .122), (.016, .15), (.009, .153), (.009, .185), (0, .188)],
                    n=20, mat="steel", at=(-1.185, -.40, 1.57)); o["smooth"] = 1
        # scanner on the car's left: body, rear funnel, front lens box, tube cage
        gy, gz = .40, 1.735
        K.box("scan_post", (-1.26, gy - .06, 1.46), (-1.08, gy + .06, gz - .07), "paint", bev=.006)
        K.box("scan_body", (-1.36, gy - .085, gz - .08), (-1.00, gy + .085, gz + .08), "paint", bev=.022, seg=2)
        K.loft("scan_funnel", [[(-1.36, gy - .07, gz - .065), (-1.36, gy + .07, gz - .065), (-1.36, gy + .07, gz + .065), (-1.36, gy - .07, gz + .065)],
                               [(-1.50, gy - .05, gz - .05), (-1.50, gy + .05, gz - .05), (-1.50, gy + .05, gz + .05), (-1.50, gy - .05, gz + .05)]], "paint", closed=True, caps=(True, True))
        K.box("scan_funnel_in", (-1.505, gy - .038, gz - .038), (-1.49, gy + .038, gz + .038), "dark")
        K.box("scan_head", (-1.00, gy - .075, gz - .07), (-.90, gy + .075, gz + .07), "paint", bev=.012)
        K.rcyl("scan_ring", (-.90, gy, gz), (-.875, gy, gz), .055, 24, "steel")
        K.rcyl("scan_lens", (-.885, gy, gz), (-.87, gy, gz), .04, 24, "lens")
        for x in (-1.30, -1.03):
            K.tube("scan_hoop", [(x, gy - .12, 1.47), (x, gy - .12, gz + .12), (x, gy + .12, gz + .12), (x, gy + .12, 1.47)], .011, 8, "steel", bend=.035)
        for y in (gy - .075, gy + .075):
            K.tube("scan_rail", [(-1.30, y, gz + .12), (-1.03, y, gz + .12)], .009, 8, "steel")
        K.box("scan_strap", (-1.20, gy - .09, gz - .085), (-1.16, gy + .09, gz + .085), "dark", bev=.003)
        # cable loom from the plinth down the right-hand B panel into a gland box (ref_6)
        for i in range(4):
            dx = -.05 + i * .028
            K.tube("loom", [(-.95 + dx, -.60, 1.44), (-.93 + dx, -.80, 1.385), (-.96 + dx, -.925, 1.16), (-1.00 + dx, -1.02, 1.00)], .011, 8, "rubber", bend=.05)
        K.obox("loom_gland", (-1.00, -1.02, .985), (.16, .05, .05), "dark", rot=(math.radians(15), 0, 0), bev=.006)
        K.obox("loom_clamp", (-.955, -.87, 1.275), (.14, .02, .035), "steel", rot=(math.radians(-60), 0, 0), bev=.003)
        # two small hatches on the rear deck either side of the fin, flush plates
    with K.g("body", sym=True, bev=0.003):
        hp = fillet([(.10, .16), (.24, .16), (.24, .24), (.13, .24), (.10, .21)], .012, 2)
        K.prism("deck_hatch", DECK.O, DKX, DKY, [(u, -v) for u, v in hp][::-1], -.002, .005, "paint")


# ================================================================= tail: deck bay, lights, fins, rear wheel
def tail():
    with K.g("body", sym=False, bev=0.006):
        bay_out = [(.04, -.46), (.30, -.60), (.87, -.52), (.87, .52), (.30, .60), (.04, .46)]
        bay_in = [(.13, -.37), (.34, -.49), (.78, -.42), (.78, .42), (.34, .49), (.13, .37)]
        o = K.ring_plate("bay_frame", DECK.O, DKX, DKY, bay_out, bay_in, -.02, .05, "paint"); K.fixn(o)
        K.multi("bay_screws", [(Matrix.Translation(DECK(u, v, -.052)), (.008, .008, .003)) for (u, v) in ((.09, -.38), (.09, 0), (.09, .38), (.32, -.53), (.32, .53), (.58, -.48), (.58, .48), (.82, -.44), (.82, .44))], "steel")
        K.prism("bay_gate", DECK.O, DKX, DKY, [(.78, -.42), (.87, -.50), (.87, .50), (.78, .42)], -.06, .02, "paint")
        # inside the bay: floor, a stepped shelf, the hatch plate with its V cut, the latch tab
        K.prism("bay_floor", DECK.O, DKX, DKY, inset(bay_in, -.01), -.11, -.085, "paint_in")
        K.prism("bay_shelf", DECK.O, DKX, DKY, [(.15, -.33), (.33, -.40), (.33, .40), (.15, .33)], -.09, -.02, "paint_in")
        K.prism("bay_shelf2", DECK.O, DKX, DKY, [(.33, -.30), (.42, -.30), (.42, .30), (.33, .30)], -.09, -.045, "paint_in")
        K.prism("bay_hatch_l", DECK.O, DKX, DKY, [(.44, -.36), (.72, -.37), (.72, -.02), (.60, -.02)], -.09, -.062, "paint")
        K.prism("bay_hatch_r", DECK.O, DKX, DKY, [(.60, .02), (.72, .02), (.72, .37), (.44, .36)], -.09, -.062, "paint")
        K.prism("bay_latch", DECK.O, DKX, DKY, [(.70, -.05), (.79, -.05), (.79, .05), (.70, .05)], -.062, -.035, "steel")
        for v in (-.2, .2):
            K.prism("bay_stop", DECK.O, DKX, DKY, [(.50, v - .03), (.56, v - .03), (.56, v + .03), (.50, v + .03)], -.062, -.05, "dark")
        # fascia ledge under the bay, lower valance plate
        K.box("fascia_ledge", (-2.66, -.52, 1.095), (-2.60, .52, 1.125), "paint", bev=.006)
    with K.g("body", sym=True, bev=0.004):
        # tail lamp: lens in the recess, hood over it
        # (as on the full-size prop: two rows of red LEDs behind a smoked lens, set back in the recess)
        K.box("tail_bezel", (-2.60, .575, .965), (-2.588, .93, 1.075), "dark")
        K.quad_uv("tail_leds", [(-2.6008, .915, .978), (-2.6008, .59, .978), (-2.6008, .59, 1.062), (-2.6008, .915, 1.062)], LREG["tail"], mat="lights")
        fr = fillet([(.582, .97), (.923, .97), (.923, 1.07), (.582, 1.07)], .012, 3)
        o = K.ext("tail_frame", fr, "x", -2.614, -2.598, "dark"); o["bev"] = .002
        K.cut(o, [K.ext("c_taillamp", inset(fr, .008), "x", -2.64, -2.59, "dark")])
        with K.g("body_glass", sym=True, bev=0.0):
            o = K.ext("tail_lens", inset(fr, .007), "x", -2.611, -2.606, "glass"); o["bev"] = 0.0
        K.ext("tail_hood", [(-2.665, 1.10), (-2.585, 1.10), (-2.585, 1.084), (-2.65, 1.084)], "y", .55, .95, "paint")
        # diffuser fins under the rake
        for y in (.33, .39, .45, .51, .57):
            K.ext("diff_fin", [(-2.50, .84), (-2.16, .58), (-2.16, .46), (-2.28, .49), (-2.52, .74)], "y", y + .04, y + .062, "dark")
        # rear wheel fork
        K.ext("fork_r", [(-2.03, .32), (-1.93, .32), (-1.86, .46), (-2.0, .58), (-2.10, .50)], "y", .175, .20, "dark")
    wheel("wheel_R", (-1.98, 0, .36), .13, .30, False)
    with K.g("body", sym=False, bev=0.0):
        K.rcyl("axle_r", (-1.98, -.22, .36), (-1.98, .22, .36), .022, 12, "steel")


# ================================================================= belly (not shown in any reference: kept plain and plausible)
def belly():
    with K.g("body", sym=False, bev=0.006):
        K.box("keel", (-1.40, -.16, ZB - .035), (1.10, .16, ZB + .01), "dark", bev=.01)
        for x in (-1.0, -.3, .4):
            K.box("belly_rib", (x, -.74, ZB - .02), (x + .06, .74, ZB + .01), "dark", bev=.006)
    with K.g("body", sym=True, bev=0.006):
        # four lift jets (our own design, 2026-11-28: no jets show in the references, so this follows none):
        # a thin slot each side at the front, out by the belly edge, and a bigger, squarer opening each side at the back.
        # The lift-off simulation in ../environments/liftoff blows from these same rectangles; change both together.
        # (made smaller the same day after the first test frames: the front pair read as wide as the rear from the side)
        K.box("lift_pad", (.70, .575, ZB - .03), (.96, .665, ZB + .01), "dark", bev=.008)                  # front: 0.26 long, 0.09 wide
        K.multi("lift_slats", [((.718 + i * .04, .588, ZB - .036), (.734 + i * .04, .652, ZB - .028)) for i in range(6)], "steel")
        K.box("lift_pad", (-.78, .36, ZB - .03), (-.46, .64, ZB + .01), "dark", bev=.01)                   # rear: 0.32 long, 0.28 wide
        K.multi("lift_slats", [((-.75 + i * .045, .385, ZB - .036), (-.73 + i * .045, .615, ZB - .028)) for i in range(6)], "steel")


for f in (hull, doors, windshield, engine, pods, roofgear, tail, belly):
    f()
    print("built", f.__name__, len(K.parts), flush=True)
if "--noint" not in ARGS and os.path.exists(os.path.join(HERE, "interior.py")):
    import interior; importlib.reload(interior); interior.build(K, sys.modules[__name__])

ORIENT = {}
for k in ("door_L", "door_L_glass"):
    PIVOTS[k] = HINGE; PIVOTS[k.replace("_L", "_R")] = V((HINGE.x, -HINGE.y, HINGE.z))
    ORIENT[k] = (0, HINGE_TILT, 0); ORIENT[k.replace("_L", "_R")] = (0, -HINGE_TILT, 0)
objs = K.finish(PIVOTS, bevel="--nobevel" not in ARGS, orient=ORIENT)

import materials
importlib.reload(materials)
materials.apply(K.matdb)

# one root, doors carry their glass
root = bpy.data.objects.new("spinner", None); bpy.context.scene.collection.objects.link(root); root.empty_display_size = 0.5
bpy.context.view_layer.update()
for g, o in objs.items():
    par = objs.get(g[:-6]) if g.endswith("_glass") and g[:-6] in objs else root
    if g == "body_glass": par = objs["body"]
    o.parent = par; o.matrix_parent_inverse = par.matrix_world.inverted()

# where every cabin vertex is with the car at rest: the wear shader looks the dirt up there, so it stays put when a door,
# stick or pedal moves (wear_cabin.py writes the field it is looked up in)
bpy.context.view_layer.update()
import numpy as _np
for g, o in objs.items():
    me = o.data; cb = me.attributes.get("cabin")
    if cb is None: continue
    n = len(me.vertices); c = _np.empty(n, _np.float32); cb.data.foreach_get("value", c)
    if c.max() <= 0: me.attributes.remove(cb); continue
    co = _np.empty(n * 3, _np.float32); me.vertices.foreach_get("co", co); M = _np.array(o.matrix_world)
    w = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    at = me.attributes.new("rest_p", "FLOAT_VECTOR", "POINT"); at.data.foreach_set("vector", w.astype(_np.float32).ravel())

# unwrap everything that will be baked (glass keeps its shader)
tris = 0
for g, o in objs.items():
    o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    if g in ("screens", "lights") or "--nouv" in ARGS: continue
    uv = o.data.uv_layers.new(name="UVMap"); o.data.uv_layers.active = uv; uv.active_render = True
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0015, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")

# what moves, about which axis (object-local, car facing -Y, Z up), and how far
MOVES = {"door_L": ("X", 0, 78, "scissor door, hinge at the front upper corner; keep the rest Y rotation, add X to open"),
         "door_R": ("X", 0, 78, "scissor door, hinge at the front upper corner; keep the rest Y rotation, add X to open"),
         "wheel_FL": ("X", None, None, "front roller, free spin"), "wheel_FR": ("X", None, None, "front roller, free spin"), "wheel_R": ("X", None, None, "rear roller, free spin"),
         "lever_L": ("X", -18, 8, "pilot's left control stick, on its bracket pin"), "lever_R": ("X", -18, 8, "pilot's right control stick, on its bracket pin"),
         "pedal_L": ("X", 0, 20, "pedal"), "pedal_R": ("X", 0, 20, "pedal")}
info = {"units": "metres", "front": "-Y", "up": "+Z", "triangles": tris, "groups": {}}
# where the lamps are (centre, file axes), which way they shine, their size and colour: for hanging real lights or flares on them
fa = lambda x, y, z: [round(y, 4), round(-x, 4), round(z, 4)]
info["lamps"] = {}
for sgn, sd in ((1, "L"), (-1, "R")):
    info["lamps"]["tail_" + sd] = {"centre": fa(-2.601, sgn * .7525, 1.02), "facing": [0, 1, 0], "size": [.325, .084], "colour": [1.0, .045, .015]}
    info["lamps"]["pod_" + sd] = {"centre": fa(PFX + .0035, sgn * (LAMP_POD[0] + LAMP_POD[1]) / 2, (LAMP_POD[2] + LAMP_POD[3]) / 2), "facing": [0, -1, 0],
                                  "size": [round(LAMP_POD[1] - LAMP_POD[0] - .012, 4), round(LAMP_POD[3] - LAMP_POD[2] - .012, 4)], "colour": [1.0, .50, .13]}
info["lamps"]["bay_L"] = {"centre": fa(1.7222, .46, .63), "facing": [0, -1, 0], "size": [.056, .28], "colour": [1.0, .50, .13]}
info["lamps"]["bay_R"] = {"centre": fa(1.676, -.455, .63), "facing": [0, -1, 0], "size": [.056, .28], "colour": [1.0, .50, .13]}
info["lamp_material"] = {"mesh": "lights", "texture": "textures/lights.png", "emission_strength": materials.LAMP_STRENGTH}
for g, o in objs.items():
    o.data.calc_loop_triangles()
    d = {"triangles": len(o.data.loop_triangles), "pivot": [round(v, 4) for v in o.matrix_world.translation], "materials": [m.name for m in o.data.materials if m],
         "rest_rotation_deg": [round(math.degrees(v), 2) for v in o.rotation_euler]}
    if g in MOVES:
        ax, lo, hi, what = MOVES[g]; d.update({"axis": ax, "min_deg": lo, "max_deg": hi, "what": what}); o["axis"] = ax; o["what"] = what
        if lo is not None: o["min_deg"] = lo; o["max_deg"] = hi
    info["groups"][g] = d
if "--dry" not in ARGS: json.dump(info, open(os.path.join(HERE, "spinner_info.json"), "w"), indent=1)
print("GROUPS", {g: len(o.data.polygons) for g, o in objs.items()}, "tris", tris)
print("FASTENERS", getattr(K, "fasteners", {}))
if "--dry" in ARGS: sys.exit(0)             # count and check without touching spinner.blend or spinner_info.json
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "spinner.blend"))
print("SAVED")
