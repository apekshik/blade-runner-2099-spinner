# interior.py: the cabin of the spinner, from refs/ref_7.jpg and refs/ref_15.jpg (the full-size prop's cabin), ref_6 / ref_8
# (doors, seat) and the maquette views through the windows.  Called by build_spinner.py; uses its section helpers.
# The hardware a hand touches comes from fittings.py, which follows the design sheets in refs/design/ (generated design
# aids drawn from the two cabin photographs).
#
# Groups:   interior    the shell: floor, sills, bulkhead, console, dash, monitor and tablet housings, overhead housing
#           seats       two bucket seats: shell, cross-pleated cushion, headrest, rails, recline lever, belt buckle
#           cabin_fit   every fitting fixed in the cabin: panels, switches, knobs, handles, radios, fasteners, looms
#           lever_L/R   the two control sticks, each turning on its bracket pin;  pedal_L/R  the pedals on their shaft
#           door_L/R    door liners with pull, latch release and trim (they swing with the doors)
# Parts, in build order:
#   floor pan, ribbed mats, inner sills with tread plates, rear bulkhead with pads and an equipment box
#   seats (sheet_08, ref_7): moulded shell, cushion with pleats across it that roll over the edges, headrest with a
#     five-sided plate on each cheek, slotted wings, rails with an adjusting bar, recline lever, belt buckle and anchor
#   centre console: body, embossed leather flanks, side control panel (sheet_04: selector lever, twelve lit keys, two
#     readouts, rockers, toggles, knob, push button, guarded red button), throttle quadrant (sheet_05), toggle strip,
#     lit switch bank in a screwed bezel, tablet on a stalk with a clamp knob
#   dash: faceted body, knee bolsters, vent grilles, gauges, switch panel with a guarded switch, glove door on a hinge
#     with a quarter-turn latch, passenger grab bar (sheet_06)
#   pilot's hooded monitor (sheet_09): housing, screwed twin-window bezel, hood with leather pads, thumbwheel bar
#   two control sticks (sheet_01, sheet_02): bracket, knuckle, twin struts, slotted frame, spring, loom, link plate,
#     twin ringed grips on a column with a red button;  two cast lattice pedals with rollers (sheet_03)
#   overhead (sheet_07): stepped housing, three radio units, loom in P clips, hand microphone on a coiled lead
#   door liners: inner skin, embossed trim, cast pull, latch release, speaker grille
# Lit surfaces take their picture from textures/screens.png (tex_screens.py); regions are named there.
import math
from mathutils import Matrix, Vector as V
import fittings as F
from spk import frame, rrect, plane

REG = {
    "main_l": (0.0, 0.5, 0.5, 1.0), "main_r": (0.5, 0.5, 0.75, 1.0), "tablet": (0.75, 0.5, 1.0, 1.0),
    "switches": (0.0, 0.25, 0.5, 0.5), "keypad": (0.5, 0.25, 0.75, 0.5), "aux": (0.75, 0.25, 1.0, 0.5),
    "overhead": (0.0, 0.0, 0.5, 0.25), "strip": (0.5, 0.0, 1.0, 0.25),
}
T, RX, RY, RZ = F.T, F.RX, F.RY, F.RZ


def kcell(c, r):            # one key legend of the keypad region (4 x 4 cells, see tex_screens.py)
    return (.5 + (56 + 106 * c) / 2048, .5 - (128 + 106 * r) / 2048, .5 + (128 + 106 * c) / 2048, .5 - (56 + 106 * r) / 2048)


def auxline(i):             # one amber line of the aux readout
    return (.75 + 26 / 2048, .5 - (78 + i * 70) / 2048, .75 + 290 / 2048, .5 - (34 + i * 70) / 2048)


def ohcell(c, r):           # one blue cell caption of the overhead region
    return ((38 + c * 122) / 2048, .25 - (68 + r * 118) / 2048, (110 + c * 122) / 2048, .25 - (40 + r * 118) / 2048)


def resample(pts, step):
    """Points every `step` along a polyline; returns (point, arc length)."""
    P = [V(p) for p in pts]; L = [0.0]
    for a, b in zip(P, P[1:]): L.append(L[-1] + (b - a).length)
    n = max(2, round(L[-1] / step)); out = []; k = 0
    for i in range(n + 1):
        s = L[-1] * i / n
        while k < len(P) - 2 and L[k + 1] < s: k += 1
        out.append((P[k].lerp(P[k + 1], (s - L[k]) / max(1e-9, L[k + 1] - L[k])), s))
    return out


def build(K, B):
    fillet, inset, M_at = B.fillet, B.inset, B.M_at
    K.cabin = 1               # every part from here on is cabin: tagged so the cabin wear reaches it and nothing outside
    YS, ZS, SP, ZR = B.YS, B.ZS, B.SP, B.ZR
    rad = math.radians
    # inner face of the windshield glass, as a height at x: everything in the cabin stays under it (check_inside.py tests this)
    zg = lambda x: B.WZ0 - .034 + (x - B.WX0) * (B.WZ1 - B.WZ0) / (B.WX1 - B.WX0)

    def under(name, M, pts, gap=.03):
        for p in pts:
            w = M @ V(p)
            assert w.z < zg(w.x) - gap, f"{name} reaches the windshield at x={w.x:.3f} z={w.z:.3f} (glass {zg(w.x):.3f})"

    def scr(name, M, y0, y1, z0, z1, x, reg):
        """A lit quad on the -x face of a box frame M (seen from the seats)."""
        P = lambda y, z: M @ V((x, y, z))
        return K.quad_uv(name, [P(y1, z0), P(y0, z0), P(y0, z1), P(y1, z1)], REG[reg])

    def pills(name, xs, y, z0, z1, mat="leather", r=.0085, sgn=1):
        """Embossed channel ribs on a trim pad: upright ribs with rounded ends that dive into the pad (ref_15, ref_7)."""
        for x in xs:
            a, b = (z0(x), z1(x)) if callable(z0) else (z0, z1)
            if b - a < .05: continue
            K.tube(name, [(x, y - sgn * .007, a), (x, y, a + .012), (x, y, b - .012), (x, y - sgn * .007, b)], r, 8, mat, bend=.010, seg=3)

    # ------------------------------------------------------------ shell of the cabin
    with K.g("interior", sym=False, bev=0.004):
        K.box("floor", (-.78, -.965, .215), (1.21, .965, .245), "metal_int")
        K.multi("floor_ribs", [((x, s * .26, .245), (x + .012, s * .90, .252)) if s > 0 else ((x, -.90, .245), (x + .012, -.26, .252))
                               for x in [(-.20 + i * .03) for i in range(40)] for s in (1, -1)], "rubber")
        bh = [(-.92, .245), (.92, .245), (.93, .90), (.69, 1.25), (.06, 1.45), (-.06, 1.45), (-.69, 1.25), (-.93, .90)]
        K.ext("bulkhead", bh, "x", -.775, -.735, "metal_int")
        for s in (1, -1):
            K.ribbed("bulk_pad", [(-.73, .70), (-.725, 1.25)], .56, 8, .01, .03, s * .48, "leather")
        K.box("bulk_box", (-.735, -.20, .62), (-.66, .20, .98), "metal_int", bev=.012)
        K.multi("bulk_box_ribs", [((-.662, -.17 + i * .034, .66), (-.652, -.15 + i * .034, .94)) for i in range(10)], "dark")
        K.box("bulk_shelf", (-.735, -.84, 1.02), (-.64, .84, 1.05), "metal_int", bev=.008)
    with K.g("interior", sym=True, bev=0.004):
        K.box("sill_in", (-.58, .925, .245), (1.21, .962, ZS), "metal_int")
        K.box("sill_tread", (-.55, .955, ZS), (.98, YS - .004, ZS + .006), "steel", bev=.002)
        K.multi("tread_bars", [((x, .965, ZS + .006), (x + .008, YS - .012, ZS + .010)) for x in [(-.52 + i * .03) for i in range(50)]], "steel")
    with K.g("cabin_fit", sym=True, bev=0.0):
        K.screws("bulk_box_screws", [((-.66, sy * .185, z), (1, 0, 0)) for sy in (1,) for z in (.64, .80, .96)] + [((-.66, .0, z), (1, 0, 0)) for z in (.635, .965)], "pan", r=.0045)
        K.screws("tread_screws", [((x, YS - .03, ZS + .006), (0, 0, 1)) for x in (-.535, -.20, .14, .48, .82, .965)], "flat", r=.0045)

    # ------------------------------------------------------------ seats (pilot left, passenger right: mirrored)
    PATH = fillet([(.345, .455), (.365, .535), (.335, .60), (.27, .615), (.02, .585), (-.22, .565), (-.36, .63), (-.45, .82), (-.53, 1.00), (-.575, 1.10)], .07, 4, closed=False)
    yc = .48
    with K.g("seats", sym=True, bev=0.004):
        # cushion: pleats run across the seat and roll over its edges into the shell; a seam each side where the bolster starts
        half = [(.15 * i / 6, 0.0, 0.0, 1.0, 1.0) for i in range(7)]
        for i in range(1, 6):
            t = i / 5; s = t * t * (3 - 2 * t); half.append((.15 + .075 * t, .032 * s, -.25 * math.sin(math.pi * t), 1.0, 1.0))
        for i in range(1, 7):
            a = rad(110) * i / 6; half.append((.225 + .034 * math.sin(a), .002 + .030 * math.cos(a), math.sin(a), math.cos(a), .75))
        half.append((.258, -.048, 1.0, 0.0, .25))
        half[6] = (.15, -.005, 0.0, 1.0, .8)
        XS = [(-y, h, -ny, nh, k) for y, h, ny, nh, k in reversed(half[1:])] + half
        pitch, amp = .030, .0062; RS = resample(PATH, pitch / 4); secs = []; n = len(RS)
        for i, (p, s) in enumerate(RS):
            t = (RS[min(i + 1, n - 1)][0] - RS[max(i - 1, 0)][0]).normalized(); nr = V((t.y, -t.x))
            e = min(1.0, i / 4, (n - 1 - i) / 4); ph = amp * abs(math.sin(math.pi * s / pitch)) ** .5 * e
            sec = []
            for y, h, ny, nh, k in XS:
                H = (h - .012 * (1 - e)) + ph * k * nh
                sec.append(V((p.x + nr.x * H, yc + y * (.96 + .04 * e) + ph * k * ny, p.y + nr.y * H)))
            secs.append(sec)
        o = K.loft("seat_pad", secs, "leather", closed=True, caps=(True, True)); o["smooth"] = 1; o["bev"] = 0.0
        # shell: a moulded channel the cushion sits in
        prof = [(-.276, -.016), (-.276, -.105), (.276, -.105), (.276, -.016), (.260, -.016), (.260, -.055), (-.260, -.055), (-.260, -.016)]
        P2 = [p for p, s in resample(PATH, .02)][3:-1]; secs = []                # the shell starts a little way up, so the front roll laps over its edge
        for i, p in enumerate(P2):
            t = (P2[min(i + 1, len(P2) - 1)] - P2[max(i - 1, 0)]).normalized(); nr = V((t.y, -t.x))
            secs.append([V((p.x + nr.x * h, yc + yy, p.y + nr.y * h)) for yy, h in prof])
        o = K.loft("seat_shell", secs, "shell", closed=True, caps=(True, True)); o["bev"] = .006
        # headrest: pad, backing shell, a five-sided plate in a raised rim on each cheek
        MH = M_at((-.655, yc, 1.20), (0, rad(-17), 0))
        o = K.box("head_pad", (-.050, -.135, -.105), (.050, .135, .105), "leather", bev=.034, seg=4, xf=MH); o["smooth"] = 1; o["bev"] = 0.0
        K.multi("head_seams", [(MH @ T(.0, 0, z), (.0515, .136, .0012)) for z in (-.036, .036)] + [(MH @ T(0, y, 0), (.0515, .0012, .106)) for y in (-.062, .062)], "leather")
        K.box("head_shell", (-.082, -.152, -.122), (-.044, .152, .122), "shell", bev=.012, xf=MH)
        pent = fillet([(-.072, -.082), (.032, -.082), (.072, 0.0), (.032, .082), (-.072, .082)], .010, 2)
        for s in (1, -1):
            ya = yc + s * .152
            K.ext("head_rim", [(p[0] - .66, p[1] + 1.20) for p in pent], "y", min(ya, ya + s * .010), max(ya, ya + s * .010), "shell")
            K.ext("head_plate", [(p[0] - .66, p[1] + 1.20) for p in inset(pent, .010)], "y", min(ya + s * .008, ya + s * .0125), max(ya + s * .008, ya + s * .0125), "alu")
        K.box("head_post", (-.645, yc - .05, 1.05), (-.605, yc + .05, 1.14), "steel", bev=.004)
        # base, rails, slotted wings
        K.box("seat_base", (-.30, yc - .20, .262), (.24, yc + .20, .45), "metal_int", bev=.02)
        for s in (1, -1):
            cs = [(-.020, 0), (.020, 0), (.020, .020), (.011, .020), (.011, .008), (-.011, .008), (-.011, .020), (-.020, .020)]      # C channel
            K.ext("seat_rail", [(yc + s * .215 + a, .245 + b) for a, b in cs], "x", -.44, .30, "steel")
            K.box("seat_runner", (-.30, yc + s * .215 - .009, .256), (.22, yc + s * .215 + .009, .285), "steel", bev=.002)
            sideo = fillet([(.33, .40), (.365, .555), (.06, .60), (-.22, .585), (-.38, .82), (-.50, 1.06), (-.66, 1.02), (-.52, .40)], .035, 4)
            sh = K.ext("seat_side", sideo, "y", yc + s * .290 - .014, yc + s * .290 + .014, "shell"); sh["bev"] = .005
            K.cut(sh, [K.obox("c_seatslot", (-.34 - i * .012, yc + s * .290, .70 + i * .032), (.085, .08, .011), "dark", rot=(0, rad(-8), 0)) for i in range(3)])
    with K.g("seats", sym=True, bev=0.0012):
        for s in (1, -1):
            ya = yc + s * .1645
            K.screws("head_screws", [((-.66 + a, ya, 1.20 + b), (0, s, 0)) for a, b in ((-.050, -.060), (.022, -.060), (.050, 0), (.022, .060), (-.050, .060))], "pan", r=.0042)
            K.box("head_data", (-.672, min(ya, ya + s * .0012), 1.152), (-.640, max(ya, ya + s * .0012), 1.166), "dark", bev=0.0)
            K.screws("rail_bolts", [((x, yc + s * .215 + d, .253), (0, 0, 1)) for x in (-.41, -.05, .27) for d in (-.0155, .0155)], "hex", r=.0045, h=.003, washer=False)
        # recline lever on the outer wing: boss, flat lever, black ball (sheet_08)
        yo = yc + .304
        K.lathe_ax("recline_boss", [(.024, 0), (.024, .006), (.020, .010), (.010, .010)], p0=(-.33, yo, .50), ax=(0, 1, 0), n=22, mat="alu")
        K.screws("recline_pivot", [((-.33, yo + .010, .50), (0, 1, 0))], "hex", r=.0075, h=.004, washer=False)
        K.sweep("recline_lever", [(-.33, yo + .013, .50), (-.25, yo + .020, .545), (-.20, yo + .020, .575)], rrect(.016, .005, .002, 2), "steel", bend=.03, up=(0, 1, 0))
        K.lathe_ax("recline_knob", [(.006, -.012), (.010, -.006), (.0125, 0), (.010, .006), (.006, .012), (0, .0135)], p0=(-.193, yo + .020, .579), ax=(.76, 0, .65), n=16, mat="dark")
        # belt: buckle on a stalk by the console, anchor plate and bolt on the outer wing
        yi = yc - .304
        K.sweep("buckle_stalk", [(-.30, yi - .014, .47), (-.27, yi - .016, .56), (-.25, yi - .018, .62)], rrect(.030, .005, .002, 2), "rubber", bend=.03, up=(0, 1, 0))
        MB = frame((-.243, yi - .018, .640), z=(0, -1, 0), x=(.34, 0, .94))
        with K.at(MB):
            o = K.box("buckle", (-.030, -.022, -.010), (.034, .022, .010), "dark", bev=.004, seg=2); o["bev"] = 0.0; o["smooth"] = 1
            K.box("buckle_mouth", (.030, -.015, -.003), (.0345, .015, .003), "rubber")
            K.box("buckle_press", (-.010, -.011, .0098), (.018, .011, .0122), "red_plastic", bev=.002)
        K.ext("belt_anchor", fillet([(-.47, .445), (-.42, .445), (-.42, .50), (-.445, .52), (-.47, .50)], .008, 2), "y", yo, yo + .004, "steel")
        K.screws("belt_anchor_bolt", [((-.445, yo + .004, .468), (0, 1, 0))], "hex", r=.008, h=.005)
        # adjusting bar under the front edge
        K.tube("seat_adjust", [(.20, yc - .215, .285), (.30, yc - .215, .300), (.30, yc + .215, .300), (.20, yc + .215, .285)], .007, 10, "steel", bend=.03)
        K.lathe_ax("seat_adjust_grip", [(.0095, -.07), (.0105, -.066), (.0105, .066), (.0095, .07)], p0=(.30, yc, .300), ax=(0, 1, 0), n=14, mat="grip")

    # ------------------------------------------------------------ centre console
    with K.g("interior", sym=False, bev=0.006):
        cprof = [(-.735, .245), (-.735, .60), (-.10, .60), (.45, .56), (.80, .705), (.97, .88), (1.02, .245)]
        K.ext("console", cprof, "y", -.14, .14, "metal_int")
        ztop = lambda x: (.60 if x < -.10 else .60 - (x + .10) / .55 * .04 if x < .45 else .56 + (x - .45) / .35 * .145 if x < .80 else .705 + (x - .80) / .17 * .175)
        for s in (1, -1):
            pad = fillet([(.16, .285), (.955, .285), (.945, .80), (.80, .665), (.47, .525), (.16, .555)], .02, 3)
            o = K.ext("console_pad", pad, "y", min(s * .139, s * .1465), max(s * .139, s * .1465), "leather"); o["bev"] = .003
            pills("console_ribs", [.195 + i * .0285 for i in range(26)], s * .1465, lambda x: .305, lambda x: ztop(x) - .055, sgn=s)
            K.box("console_rail", (-.70, s * .13 - .012, .60), (.44, s * .13 + .012, .615), "steel", bev=.004)
        # tablet on its stalk: portrait, leaning back towards the pilot, its top 6 cm under the glass
        MT = M_at((.70, .0, .905), (0, rad(12), 0))
        under("tablet", MT, [(.016, 0, .148), (-.03, 0, .148)], .05)
        K.tube("tablet_stalk", [(.86, .0, .75), (.86, .0, .82), MT @ V((.045, 0, -.06))], .014, 12, "steel", bend=.03)
        K.lathe_ax("tablet_collar", [(.030, 0), (.030, .004), (.024, .008), (.024, .022), (.019, .026)], p0=(.86, 0, .748), n=20, mat="alu")
        K.lathe_ax("tablet_knuckle", [(.019, -.034), (.022, -.031), (.022, .031), (.019, .034)], p0=MT @ V((.04, 0, -.06)), ax=(0, 1, 0), n=20, mat="alu")
        K.box("tablet_back", (.016, -.07, -.10), (.032, .07, .04), "metal_int", bev=.004, xf=MT)
        K.multi("tablet_back_ribs", [(MT @ Matrix.Translation((.034, -.055 + i * .022, -.03)), (.003, .004, .06)) for i in range(6)], "dark")
        K.box("tablet_body", (-.016, -.105, -.14), (.016, .105, .14), "dark", bev=.008, xf=MT)
        scr("tablet_screen", MT, -.09, .09, -.09, .125, -.0165, "tablet")
        K.box("tablet_hood", (-.03, -.11, .14), (.016, .11, .148), "dark", xf=MT)
        # lit switch bank on the slope
        sl = lambda x: .56 + (x - .45) * (.145 / .35)
        K.quad_uv("switch_bank", [(.49, .115, sl(.49) + .004), (.49, -.115, sl(.49) + .004), (.78, -.115, sl(.78) + .004), (.78, .115, sl(.78) + .004)], REG["switches"])
    SN = V((-.145, 0, .35)).normalized()                                  # normal of the switch bank slope
    with K.g("cabin_fit", sym=False, bev=0.0012):
        with K.at(MT):
            K.screws("tablet_bolts", [((-.016, y, z), (-1, 0, 0)) for y in (-.097, .097) for z in (-.132, .132)], "pan", r=.0032)
            for i in range(12): F.keycap(K, T(-.016, -.082 + i * .0149, -.114) @ RY(-90), w=.011, d=.011, h=.0045)
            F.thumbscrew(K, frame((.04, .034, -.06), z=(0, 1, 0)), r=.0095)
        # bezel round the switch bank: a screwed frame, and a strip of toggles between guard rails at its foot
        MS = frame((.635, 0, sl(.635) + .004), z=SN, x=(0, -1, 0))
        with K.at(MS):
            K.ring_plate("bank_bezel", (0, 0, 0), (1, 0, 0), (0, 1, 0), rrect(.264, .352, .010, 3), rrect(.234, .320, .004, 3), -.004, .004, "alu")
            K.screws("bank_screws", [((sx * .1245, sy * .168, .004), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 0, 1)] + [((0, sy * .168, .004), (0, 0, 1)) for sy in (-1, 1)], "pan", r=.0036)
        MQ = frame((.395, 0, ztop(.395) + .0005), z=(.0725, 0, .997), x=(0, -1, 0))
        with K.at(MQ):
            K.ext("strip_plate", rrect(.228, .060, .006, 3), "z", 0, .0025, "alu")
            K.screws("strip_screws", [((sx * .1065, sy * .0235, .0025), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "pan", r=.0030)
            for i in range(7): F.toggle(K, T(-.084 + i * .028, .002, .0025) @ RZ(180 if i in (1, 4, 5) else 0), tip="lamp_red" if i == 3 else None)
            for sy in (-1, 1): K.tube("strip_guard", [(-.100, sy * .019, .002), (-.100, sy * .019, .020), (.100, sy * .019, .020), (.100, sy * .019, .002)], .0022, 8, "steel", bend=.006)
            K.multi("strip_labels", [((-.091 + i * .028, -.0265, .0025), (-.077 + i * .028, -.0240, .0028)) for i in range(7)], "shell")
        # throttle quadrant ahead of the side panel: two T levers in notched gates (sheet_05)
        for sy, pos in ((1, .25), (-1, .7)):
            F.t_lever(K, frame((.17, sy * .034, ztop(.17) + .0005), z=(.0725, 0, .997), x=(0, -1, 0)), pos=pos)
        # side control panel on the console top, beside the seats (sheet_04, ref_15): reads upright from the pilot's seat
        MP = frame((-.30, 0, .6005), z=(0, 0, 1), x=(-1, 0, 0))
        with K.at(MP):
            pl = K.ext("panel_plate", rrect(.420, .140, .008, 3), "z", 0, .003, "alu")
            K.cut(pl, [K.box("c_keypit", (-.126, -.052, .0012), (.036, .052, .01), "dark"), K.box("c_redpit", (.147, -.008, .0008), (.197, .048, .01), "dark")])
            o = K.box("sel_slot", (-.1755, -.002, .0048), (-.1685, .030, .0051), "dark"); o["bev"] = 0.0
            K.screws("panel_screws", [((-.2025 + i * .10125, sy * .0635, .003), (0, 0, 1)) for i in range(5) for sy in (-1, 1)], "pan", r=.0036)
            # selector lever on its own three-cornered plate, a toggle under it
            K.ext("sel_plate", fillet([(-.198, .052), (-.142, .052), (-.170, -.050)], .006, 2), "z", .003, .0048, "alu")
            K.screws("sel_screws", [((-.190, .045, .0048), (0, 0, 1)), ((-.150, .045, .0048), (0, 0, 1)), ((-.170, -.038, .0048), (0, 0, 1))], "pan", r=.0026)
            ax = V((0, .50, .87))
            K.lathe_ax("sel_ball", [(.0075, -.004), (.0085, 0), (.0075, .004)], p0=(-.172, .010, .0048), n=14, mat="zinc")
            K.lathe_ax("sel_stem", [(.0028, 0), (.0028, .026), (.0040, .027)], p0=(-.172, .010, .0048), ax=ax, n=10, mat="chrome")
            K.lathe_ax("sel_handle", [(.0042, .026), (.0058, .030), (.0070, .044), (.0074, .054), (.0066, .061), (.0040, .0655), (0, .0665)], p0=(-.172, .010, .0048), ax=ax, n=16, mat="dark")
            F.toggle(K, T(-.170, -.022, .0048), small=True)
            K.multi("sel_ticks", [((-.160, .004 + i * .012, .0048), (-.154, .0052 + i * .012, .0051)) for i in range(3)], "dark")
            # keypad: twelve black keys with lit legends, the last column amber function keys
            for r in range(3):
                for c in range(4):
                    F.keycap(K, T(-.104 + c * .0395, .033 - r * .033, .0012), w=.033, d=.027, h=.0115, uv=kcell(c, r))
            # readouts, rockers and toggles on a raised plate with a cut corner
            sub = fillet([(.046, .056), (.140, .056), (.140, -.008), (.112, -.040), (.046, -.040)], .005, 2)
            K.ext("sub_plate", sub, "z", .003, .0052, "alu")
            K.screws("sub_screws", [((.052, .050, .0052), (0, 0, 1)), ((.134, .050, .0052), (0, 0, 1)), ((.134, -.004, .0052), (0, 0, 1)), ((.052, -.034, .0052), (0, 0, 1)), ((.108, -.034, .0052), (0, 0, 1))], "pan", r=.0026)
            for k, (cx, w) in enumerate(((.073, .036), (.116, .028))):
                K.ring_plate("readout_frame", (cx, .034, .0052), (1, 0, 0), (0, 1, 0), rrect(w + .008, .024, .002, 2), rrect(w, .016, .001, 2), 0, .0018, "dark")
                u0, v0, u1, v1 = auxline(k + 1)
                K.quad_uv("readout", [(cx - w / 2, .026, .0056), (cx + w / 2, .026, .0056), (cx + w / 2, .042, .0056), (cx - w / 2, .042, .0056)], (u0, v0, u0 + (u1 - u0) * w / .036 * .62, v1))
            for i in range(3): F.rocker(K, T(.062 + i * .017, -.018, .0052), w=.011, h=.019, on=i != 1)
            F.toggle(K, T(.078, .010, .0052), small=True); F.toggle(K, T(.122, .010, .0052) @ RZ(180), small=True)
            # knob and push button on a low plate, the guarded red button in its pocket
            K.ext("low_plate", fillet([(.106, -.054), (.200, -.054), (.200, -.022), (.140, -.022)], .005, 2), "z", .003, .0048, "alu")
            K.screws("low_screws", [((.116, -.049, .0048), (0, 0, 1)), ((.195, -.049, .0048), (0, 0, 1)), ((.195, -.027, .0048), (0, 0, 1))], "pan", r=.0024)
            F.knob(K, T(.148, -.038, .0048), r=.0095, h=.016, turn=25)
            F.pushbtn(K, T(.178, -.038, .0048), r=.0062, cap="chrome")
            K.ring_plate("red_frame", (.172, .020, .003), (1, 0, 0), (0, 1, 0), rrect(.060, .066, .006, 3), rrect(.050, .056, .004, 3), -.001, .0022, "alu")
            F.pushbtn(K, T(.172, .020, .0008), r=.0125, mushroom=True, cap="red_plastic")

    # ------------------------------------------------------------ dash
    with K.g("interior", sym=False, bev=0.008):
        dprof = [(1.21, .99), (1.02, .985), (.90, .93), (.87, .80), (.93, .62), (1.21, .55)]
        K.ext("dash", dprof, "y", -.885, .885, "metal_int")
        K.box("cowl_tray", (1.00, -.90, .985), (1.14, .90, 1.0), "dark")
        for s in (1, -1):
            # faceted knee bolster under each end of the dash
            K.loft("knee_bolster", [[(.90, s * .885, .78), (.74, s * .885, .70), (.80, s * .885, .50), (1.0, s * .885, .40)],
                                    [(.90, s * .76, .80), (.80, s * .76, .72), (.86, s * .76, .55), (1.0, s * .76, .45)]], "metal_int", closed=True, caps=(True, True))
            # vent grille on the dash end: frame and lattice
            MV = M_at((.885, s * .80, .865), (0, rad(-62), 0))
            K.box("vent_plate", (-.05, -.10, -.004), (.05, .10, .004), "dark", xf=MV)
            K.multi("vent_bars", [(MV @ Matrix.Translation((-.04 + i * .02, 0, .005)), (.003, .098, .004)) for i in range(5)]
                    + [(MV @ Matrix.Translation((0, -.09 + j * .0225, .005)), (.048, .003, .004)) for j in range(9)], "metal_int")
        # passenger side: glove door
        K.box("glove_door", (.862, -.69, .665), (.878, -.37, .805), "metal_int", bev=.006)
    FN = V((-.974, 0, .225))                                              # normal of the upper dash face
    fx = lambda z: .87 + (z - .80) / .13 * .03                             # the upper dash face: x at height z
    with K.g("cabin_fit", sym=False, bev=0.0012):
        # glove door: hinge along its foot, quarter-turn latch at the top (sheet_05), a placard
        for i in range(9):
            K.lathe_ax("glove_hinge", [(.0052, 0), (.0052, .032)], p0=(.860, -.686 + i * .0352, .664), ax=(0, 1, 0), n=10, mat="steel" if i % 2 else "alu")
        F.quarter_turn(K, frame((.862, -.53, .775), z=(-1, 0, 0), x=(0, -1, 0)))
        K.box("placard", (.8605, -.66, .70), (.862, -.58, .735), "alu", bev=0.0)
        K.screws("placard_rivets", [((.8605, y, .7175), (-1, 0, 0)) for y in (-.652, -.588)], "dome", r=.0022)
        F.grab_bar(K, frame((fx(.872), -.53, .872), z=FN, x=(0, 1, 0)), L=.30, H=.040)
        # switch panel on the dash face between the glove door and the console: ten toggles, a guarded one, two buttons
        MSW = frame((fx(.855) - .001, -.265, .855), z=FN, x=(0, -1, 0))
        with K.at(MSW):
            K.box("swbox", (-.082, -.062, -.03), (.082, .062, .008), "metal_int", bev=.004)
            K.ext("swplate", rrect(.150, .110, .005, 3), "z", .008, .0105, "alu")
            K.screws("sw_screws", [((sx * .068, sy * .048, .0105), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "pan", r=.003)
            for r in range(2):
                for c in range(5): F.toggle(K, T(-.052 + c * .020, .030 - r * .034, .0105) @ RZ(180 if (c * 3 + r) % 4 == 1 else 0), small=True)
            F.toggle(K, T(.052, -.002, .0105) @ RZ(180), guard=True, tip="lamp_red")
            F.pushbtn(K, T(-.050, -.036, .0105), r=.005, cap="dark"); F.pushbtn(K, T(-.028, -.036, .0105), r=.005, cap="lamp_red")
            K.multi("sw_labels", [((-.060 + c * .020, .041 - r * .034, .0105), (-.044 + c * .020, .0435 - r * .034, .0108)) for r in range(2) for c in range(5)], "shell")
        K.tube("sw_loom", [MSW @ V((.0, -.062, -.012)), (.905, -.265, .62), (1.0, -.265, .50), (1.15, -.265, .47)], .011, 8, "rubber", bend=.05)
        # three round gauges on the dash centre over the console
        for y in (-.075, 0, .075):
            MGa = frame((fx(.90), y, .90), z=FN, x=(0, 1, 0))
            with K.at(MGa):
                K.lathe_ax("gauge_rim", [(.031, -.004), (.031, .004), (.0285, .007), (.0245, .007), (.0245, .0015)], n=26, mat="alu")
                K.lathe_ax("gauge_face", [(.0245, .0012), (0, .0012)], n=26, mat="dark")
                K.multi("gauge_ticks", [(RZ(-120 + i * 30) @ T(0, .0205, .0014), (.0006, .0026, .0003)) for i in range(9)], "shell")
                K.box("gauge_needle", (-.0009, -.004, .0022), (.0009, .020, .0030), "lamp_red", xf=K.xf @ RZ(40 - 55 * (y / .075)))
                K.lathe_ax("gauge_hub", [(.0036, .0015), (.0036, .0036), (0, .0040)], n=10, mat="dark")
                K.screws("gauge_screws", [((.0355 * math.cos(a), .0355 * math.sin(a), -.004), (0, 0, 1)) for a in (rad(45), rad(135), rad(225), rad(315))], "pan", r=.0024)
        # dash top: grilles in screwed frames, a row of rivets
        MG = lambda y: M_at((.96, y, .9575), (0, rad(-24.6), 0))          # frame lying on the top facet of the dash
        for y in (.60, -.60):
            K.box("grille_frame", (-.05, -.17, .0), (.05, .17, .006), "alu", bev=.002, xf=MG(y))
            K.box("grille_pit", (-.042, -.162, .0055), (.042, .162, .0065), "dark", xf=MG(y))
            K.multi("grille_bars", [(MG(y) @ Matrix.Translation((-.035 + i * .0175, 0, .009)), (.0025, .16, .003)) for i in range(5)]
                    + [(MG(y) @ Matrix.Translation((0, -.147 + j * .021, .009)), (.042, .0025, .003)) for j in range(15)], "metal_int")
            with K.at(MG(y)):
                K.screws("grille_screws", [((a, b, .006), (0, 0, 1)) for a in (-.045, .045) for b in (-.165, .165)], "pan", r=.0034)
        K.screws("dash_rivets", [((.905, -.86 + i * .0465, .9325), (-.417, 0, .909)) for i in range(38) if abs(-.856 + i * .0465) > .12], "dome", r=.004)

    with K.g("interior", sym=True, bev=0.003):
        K.tube("sill_conduit", [(-.56, .915, .345), (.70, .915, .345), (.80, .915, .30), (1.18, .915, .30)], .011, 10, "steel", bend=.03)
    with K.g("cabin_fit", sym=True, bev=0.0012):
        for x in (-.45, -.15, .15, .45):                                  # P clips on the conduit
            K.lathe_ax("conduit_clip", [(.0128, -.008), (.0128, .008)], p0=(x, .915, .345), ax=(1, 0, 0), n=14, mat="alu")
            K.box("conduit_clip_tab", (x - .008, .913, .356), (x + .008, .9255, .3585), "alu")
            K.screws("conduit_clip_screw", [((x, .9255, .367), (0, -1, 0))], "pan", r=.0034)
            K.box("conduit_clip_lug", (x - .008, .9235, .356), (x + .008, .9255, .376), "alu")
    with K.g("interior", sym=False, bev=0.003):
        K.box("heel_plate", (.80, .30, .245), (1.06, .74, .257), "steel", bev=.002)
        K.multi("heel_studs", [((.81 + i * .03, .31 + j * .03, .257), (.818 + i * .03, .318 + j * .03, .2595)) for i in range(8) for j in range(14) if (i + j) % 2 == 0], "steel")

    # ------------------------------------------------------------ pilot's hooded monitor (car's left), sheet_09
    # Sits between the two sticks, over the pilot's knees, leaning back to face him, as in ref_7; the hood top is
    # 10 cm and more under the glass.
    ym = .5275
    MM = M_at((.63, ym, .88), (0, rad(12), 0))
    with K.g("interior", sym=False, bev=0.006):
        under("monitor", MM, [(.09, 0, .135), (-.045, 0, .14), (-.30, 0, .17)], .08)
        K.box("mon_body", (-.03, -.165, -.135), (.09, .165, .135), "metal_int", bev=.012, xf=MM)
        K.box("mon_bezel", (-.045, -.158, -.128), (-.03, .158, .128), "dark", bev=.006, xf=MM)
        scr("mon_screen_l", MM, -.005, .142, -.108, .108, -.0455, "main_l")
        scr("mon_screen_r", MM, -.142, -.03, -.108, .108, -.0455, "main_r")
        K.multi("mon_fins", [(MM @ Matrix.Translation((.094, -.13 + i * .026, .05)), (.007, .004, .07)) for i in range(11)], "dark")
        # hood: sheet-metal shroud flaring towards the pilot; ribbed leather pads on both flanks
        FL = .098                                                      # how fast the flanks open out
        ho = lambda sgn, x, z: MM @ V((x, sgn * (.17 + (-.045 - x) * FL), z))
        K.slab("hood_top", [ho(-1, -.045, .14), ho(1, -.045, .14), ho(1, -.30, .17), ho(-1, -.30, .17)], .012, "metal_int", out=(0, 0, 1))
        K.box("hood_lip", (-.305, -.196, .158), (-.295, .196, .176), "dark", bev=.003, xf=MM)
        for sgn in (1, -1):
            K.slab("hood_flank", [ho(sgn, -.045, .14), ho(sgn, -.30, .17), ho(sgn, -.16, -.135), ho(sgn, -.045, -.135)], .012, "metal_int", out=(0, sgn, 0))
            RZ_ = Matrix.Rotation(-sgn * math.atan(FL), 4, "Z")
            ribs = []
            for i in range(10):
                z = -.112 + i * .026
                xf_ = -.16 - (z + .135) / .305 * .14 + .028        # front (opening) edge of the flank at this height
                xc = (xf_ - .065) / 2; hl = (-.065 - xf_) / 2
                ribs.append((MM @ Matrix.Translation((xc, sgn * (.17 + (-.045 - xc) * FL + .007), z)) @ RZ_, (hl, .008, .0115)))
            o = K.multi("hood_pads", ribs, "leather"); o["bev"] = .005
        # carried on twin tubes from the dash, with a yoke on its back and a harness clipped along one tube
        K.box("mon_yoke", (.09, -.085, -.10), (.115, .085, -.02), "steel", bev=.006, xf=MM)
        for dy in (-.06, .06):
            K.tube("mon_arm", [MM @ V((.11, dy, -.06)), (.80, ym + dy, .80), (.90, ym + dy, .78)], .013, 12, "steel", bend=.04)
        K.tube("mon_harness", [MM @ V((.10, .10, .02)), (.80, ym + .09, .86), (.90, ym + .10, .88)], .007, 6, "rubber", bend=.04)
        K.tube("mon_harness", [MM @ V((.10, .12, .0)), (.81, ym + .115, .845), (.90, ym + .125, .86)], .005, 6, "rubber", bend=.04)
    with K.g("cabin_fit", sym=False, bev=0.0012):
        with K.at(MM):
            # bezel: one aluminium frame with a wide and a narrow window, screwed down round its edge
            fr = plane((-.0492, 0, 0), (0, 1, 0), (0, 0, 1), out=(-1, 0, 0))
            win = lambda y0, y1: fillet([(y0, -.107), (y1, -.107), (y1, .107), (y0, .107)], .008, 3)
            K.panel("mon_frame", rrect(.304, .250, .012, 3), [win(-.141, -.031), win(-.006, .141)], fr, .0034, "alu")
            K.screws("mon_screws", [((-.0492, y, z), (-1, 0, 0)) for y, z in ((-.146, -.118), (-.146, .118), (.146, -.118), (.146, .118), (-.0185, -.118), (-.0185, .118),
                                                                               (.07, -.118), (.07, .118), (-.146, 0), (.146, 0), (-.085, -.118), (-.085, .118))], "pan", r=.0036)
            K.box("mon_plate", (-.0500, .050, -.122), (-.0492, .120, -.112), "dark", bev=0.0)
            K.screws("mon_plate_rivets", [((-.0500, y, -.117), (-1, 0, 0)) for y in (.054, .116)], "dome", r=.0016)
            # thumbwheel bar under the screen: fourteen knurled wheels on a shaft between two cast ears
            zs, xs = -.160, -.052
            K.lathe_ax("wheel_shaft", [(.0042, -.150), (.0042, .150)], p0=(xs, 0, zs), ax=(0, 1, 0), n=10, mat="steel")
            for i in range(14):
                y0 = -.1295 + i * .0187
                K.knurl("wheel", (xs, y0, zs), (xs, y0 + .0118, zs), .0118, n=20, mat="dark", depth=.0011)
                K.lathe_ax("wheel_hub", [(.0070, -.0020), (.0070, .0138)], p0=(xs, y0, zs), ax=(0, 1, 0), n=12, mat="zinc")
            for sy in (-1, 1):
                ear = fillet([(xs - .016, -.126), (xs + .018, -.126), (xs + .014, zs - .004), (xs, zs - .016), (xs - .014, zs - .004)], .006, 2)
                K.ext("wheel_ear", ear, "y", sy * .149 - .004, sy * .149 + .004, "cast")
                K.screws("wheel_ear_bolt", [((xs, sy * .153, zs), (0, sy, 0))], "hex", r=.0058, h=.004)
            # two knurled adjusters on the side of the case, studs on the hood pads and rivets along the hood
            for z in (-.035, -.080):
                K.lathe_ax("adj_seat", [(.0135, 0), (.0135, .003), (.008, .004)], p0=(.035, -.165, z), ax=(0, -1, 0), n=18, mat="alu")
                K.knurl("adj_knob", (.035, -.169, z), (.035, -.183, z), .0115, n=22, mat="zinc", depth=.0006)
                K.lathe_ax("adj_cap", [(.0105, .018), (.0090, .0192), (0, .0192)], p0=(.035, -.165, z), ax=(0, -1, 0), n=18, mat="zinc")
            K.screws("hood_rivets", [((-.285, -.17 + i * .068, .170), (0, 0, 1)) for i in range(6)] + [((-.06, -.14 + i * .07, .1415), (0, 0, 1)) for i in range(5)], "dome", r=.0042)
            for sgn in (1, -1):
                K.screws("hood_pad_studs", [((-.058, sgn * (.1775 + .013 * FL), -.11 + i * .073), (0, sgn, 0)) for i in range(4)], "dome", r=.0045)
            K.screws("yoke_bolts", [((.115, y, z), (1, 0, 0)) for y in (-.07, .07) for z in (-.088, -.032)], "hex", r=.0058, h=.004)
        for dy in (-.06, .06):
            K.lathe_ax("mon_arm_boss", [(.030, 0), (.030, .004), (.022, .009), (.022, .022), (.017, .026)], p0=(.888, ym + dy, .782), ax=(-.98, 0, .2), n=20, mat="alu")
        for t in (.3, .65):                                             # ties holding the harness to the arm
            p = (MM @ V((.10, .10, .02))).lerp(V((.80, ym + .09, .86)), t)
            K.lathe_ax("harness_tie", [(.0082, -.0025), (.0082, .0025)], p0=p, ax=(.9, 0, -.2), n=10, mat="dark")

    # ------------------------------------------------------------ control sticks (each its own group, turning on its bracket pin)
    def stick(grp, y, brk):
        piv = V((.74, y, .80)); end = V((.56, y, .40)); B.PIVOTS[grp] = piv
        d = end - piv; L = d.length; d /= L
        MA = frame(piv, z=d.cross(V((0, 1, 0))), x=d)                  # local x down the arm, y across the car, z under it
        with K.g(grp, sym=False, bev=0.0012):
            with K.at(MA):
                K.lathe_ax("st_knuckle", [(.0165, -.022), (.0185, -.020), (.0185, .020), (.0165, .022)], ax=(0, 1, 0), n=22, mat="cast")
                K.lathe_ax("st_pivot_pin", [(.0065, -.049), (.0065, .049)], ax=(0, 1, 0), n=12, mat="steel")
                K.screws("st_pivot_nut", [((0, s * .0432, 0), (0, s, 0)) for s in (-1, 1)], "hex", r=.0088, h=.005, washer=False)
                K.box("st_head", (.010, -.027, -.034), (.052, .027, .014), "cast", bev=.004)
                # slotted frame plate on the outboard side, link plate on the inboard side
                pl = K.ext("st_frame", fillet([(.0, -.022), (.25, -.018), (.30, .002), (.30, .024), (.0, .026)], .007, 2), "y", -.0345, -.0315, "steel")
                K.cut(pl, [K.ext("c_stslot", fillet([(x0, .003), (x0 + .060, .003), (x0 + .060, .015), (x0, .015)], .0055, 3), "y", -.05, -.02, "steel") for x0 in (.075, .165)])
                lk = K.ext("st_link", fillet([(.21, -.016), (.21, .022), (L - .05, .034), (L + .004, .016), (L + .004, -.014), (L - .04, -.024)], .008, 2), "y", .0315, .0345, "steel")
                K.cut(lk, [K.cyl("c_stlight", (.29 + i * .035, 0, .006), (.29 + i * .035, .06, .006), .0085, n=18, mat="steel") for i in range(2)])
                K.screws("st_bolts_out", [((x, -.0345, z), (0, -1, 0)) for x, z in ((.022, .016), (.022, -.012), (.275, .012))], "hex", r=.0050, h=.0035)
                K.screws("st_bolts_in", [((x, .0345, z), (0, 1, 0)) for x, z in ((.225, .006), (L - .060, .022), (L - .012, .0))], "hex", r=.0050, h=.0035)
                # twin struts, the loop of pipe over their heads, the block their rods meet
                for yy in (-.013, .014):
                    F.strut(K, (.046, yy, -.022), (L - .040, yy, -.022), r=.0105, side=(0, 1, 0))
                K.tube("st_loop", [(.052, -.013, -.036), (-.006, -.013, -.050), (-.006, .014, -.050), (.052, .014, -.036)], .0042, 8, "chrome", bend=.014, seg=5)
                K.box("st_tail", (L - .052, -.027, -.036), (L - .018, .027, .016), "cast", bev=.004)
                K.box("st_tongue", (L - .020, -.0095, -.056), (L + .032, .0095, .014), "cast", bev=.003)          # reaches back to the fork of the grip
                # return spring along the frame, loom tied to it
                F.spring(K, (.070, -.0245, .019), (.215, -.0245, .019), R=.0058, turns=18)
                for k, zz in enumerate((.030, .0345)):
                    K.tube("st_loom", [(.030, -.028, zz), (.24, -.028, zz), (L - .07, -.020, zz - .004), (L - .03, .0, .020)], .0024 - k * .0005, 6, "rubber", bend=.03)
                for x in (.06, .15, .235):
                    K.box("st_tie", (x - .003, -.0315, .026), (x + .003, -.0245, .038), "dark", bev=.0005)
            F.twin_grip(K, frame(end + V((-.045, 0, .094)), z=(-.10, 0, .995), x=(1, 0, 0)))                   # the grips stand behind the arm, clear of the struts
        with K.g("cabin_fit", sym=False, bev=0.002):                   # the bracket it hangs from: two cheeks and a foot
            for s in (-1, 1):
                K.ext("stick_cheek", fillet(brk, .012, 3), "y", y + s * .040 - .003, y + s * .040 + .003, "cast")          # outside the plates of the arm
            fa, fb = V((brk[2][0], brk[2][1])), V((brk[3][0], brk[3][1])); fc = (fa + fb) / 2; ft = (fb - fa).normalized(); fn_ = V((-ft.y, ft.x))
            if fn_.x > 0: fn_ = -fn_
            MF = frame((fc.x, y, fc.y), z=(fn_.x, 0, fn_.y), x=(0, 1, 0))
            with K.at(MF):
                K.ext("stick_foot", rrect(.118, (fb - fa).length + .030, .008, 3), "z", -.004, .006, "cast")
                K.screws("stick_foot_bolts", [((sx * .0505, sy * ((fb - fa).length / 2 + .004), .006), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "hex", r=.0058, h=.004)

    stick("lever_L", .82, [(.722, .818), (.758, .818), (.870, .775), (.800, .722), (.722, .782)])           # foot on the knee bolster
    stick("lever_R", .235, [(.722, .818), (.758, .822), (.893, .900), (.870, .800), (.722, .782)])          # foot on the dash face

    # ------------------------------------------------------------ pedals (cast lattice plates with rollers, on a cross shaft)
    def pedal(grp, y):
        piv = V((1.00, y, .30)); B.PIVOTS[grp] = piv
        with K.g(grp, sym=False, bev=0.0012):
            F.pedal(K, M_at(piv, (0, rad(20), 0)))
    pedal("pedal_L", .64); pedal("pedal_R", .40)
    with K.g("interior", sym=False, bev=0.003):
        K.rcyl("pedal_shaft", (1.00, .29, .30), (1.00, .75, .30), .012, 14, "steel")
        for y in (.30, .52, .74):
            K.ext("pedal_stand", fillet([(.975, .245), (1.025, .245), (1.018, .31), (1.0, .325), (.982, .31)], .006, 2), "y", y - .008, y + .008, "metal_int")
        K.box("foot_rest", (.86, -.74, .245), (1.10, -.30, .27), "steel", bev=.004)
        K.multi("foot_rest_bars", [((.88 + i * .03, -.72, .27), (.89 + i * .03, -.32, .276)) for i in range(7)], "rubber")

    # ------------------------------------------------------------ overhead under the spine (sheet_07), header visor
    with K.g("interior", sym=False, bev=0.004):
        K.box("overhead_base", (-.665, -.086, 1.490), (-.015, .086, 1.512), "metal_int", bev=.006)          # no wider than the spine: the door roofs close beside it
        K.box("overhead", (-.635, -.080, 1.462), (-.045, .080, 1.492), "metal_int", bev=.008)
        K.box("visor", (.03, -.70, 1.335), (.11, .70, 1.35), "metal_int", bev=.004)
        K.multi("visor_ribs", [((.035, -.68 + i * .04, 1.327), (.105, -.66 + i * .04, 1.336)) for i in range(35)], "dark")
        K.box("visor_pad", (.02, -.12, 1.30), (.12, .12, 1.34), "metal_int", bev=.008)
        # cable run from the bulkhead shelf up to the overhead housing
        K.tube("roof_loom", [(-.73, .05, 1.05), (-.72, .05, 1.38), (-.69, .045, 1.455), (-.63, .04, 1.475)], .010, 8, "rubber", bend=.04)
        K.tube("roof_loom", [(-.73, .075, 1.05), (-.72, .075, 1.37), (-.695, .068, 1.445), (-.63, .062, 1.470)], .006, 6, "rubber", bend=.04)
    with K.g("cabin_fit", sym=False, bev=0.0012):
        for i in range(3):
            F.radio(K, frame((-.535 + i * .196, 0, 1.462), z=(0, 0, -1), x=(-1, 0, 0)), w=.180, h=.120, d=.020, kind=i, uv=ohcell(i * 2, i))      # reads upright from the pilot's side
        for s in (1, -1):                                               # a loom along each side of the housing, in P clips
            K.tube("oh_loom", [(-.66, s * .071, 1.4555), (-.05, s * .071, 1.4555), (-.03, s * .060, 1.4555)], .0062, 8, "rubber", bend=.02)
            for x in (-.633, -.437, -.241, -.049):
                K.lathe_ax("oh_clip", [(.0076, -.005), (.0076, .005)], p0=(x, s * .071, 1.4555), ax=(1, 0, 0), n=12, mat="alu")
        K.screws("oh_bolts", [((-.045, s * .055, 1.477), (1, 0, 0)) for s in (-1, 1)] + [((x, s * .083, 1.490), (0, 0, -1)) for x in (-.655, -.025) for s in (-1, 1)], "socket", r=.0042, h=.003)
        # hand microphone on a hook at the front of the housing, its coiled lead looping down from the last radio
        K.tube("mic_hook", [(-.030, 0, 1.462), (-.030, 0, 1.440), (-.018, 0, 1.432), (-.012, 0, 1.440)], .0025, 8, "steel", bend=.006)
        MMic = frame((-.016, 0, 1.392), z=(-1, 0, .12), x=(0, -1, 0))
        F.mic(K, MMic)
        F.coiled(K, "mic_lead", [MMic @ V((0, -.056, .013)), (-.035, .012, 1.285), (-.085, .030, 1.270), (-.120, .040, 1.330), (-.130, .045, 1.440)])

    # ------------------------------------------------------------ door liners (swing with the doors)
    with K.g("door_L", sym=True, bev=0.004):
        lm = lambda u, w, d=0.0: B.doorm(u, w, d + .055)
        holes = [fillet(inset(B.WIN_ROOF, -.012), .035, 2), fillet(inset(B.WIN_UP, -.012), .03, 2), fillet(inset(B.WIN_LO, -.012), .02, 2)]
        K.panel("door_liner", inset(B.DOOR, .028), holes, lm, .016, "teal", folds=B.FOLDS)
        yin = YS - .071
        # embossed trim under the lower window and along the foot of the door (ref_15): leather pads with channel ribs
        for (x0, x1, z0, z1) in ((-.54, -.04, .435, .505), (.05, .62, .43, .505)):
            o = K.ext("liner_pad", fillet([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], .012, 3), "y", yin - .006, yin, "leather"); o["bev"] = .002
            pills("liner_ribs", [x0 + .018 + i * .026 for i in range(int((x1 - x0 - .03) / .026) + 1)], yin - .006, z0 + .006, z1 - .006, r=.0075, sgn=-1)
        fr = fillet([(.735, .44), (.955, .44), (.955, .76), (.735, .76)], .015, 2)
        K.tube("liner_frame", [(p[0], yin - .004, p[1]) for p in fr] + [(fr[0][0], yin - .004, fr[0][1])], .005, 6, "teal")
        # speaker grille in the frame: perforated plate
        gp = K.ext("liner_grille", rrect(.20, .13, .008, 3), "z", 0, .003, "alu"); K.tf(gp, frame((.845, yin - .003, .545), z=(0, -1, 0), x=(1, 0, 0)))
        K.multi("liner_grille_holes", [((.767 + i * .0142, yin - .0064, .494 + j * .0142), (.775 + i * .0142, yin - .0058, .502 + j * .0142)) for i in range(11) for j in range(8)], "dark")
        # sill light strip on the door bottom edge
        K.quad_uv("door_strip", [(-.50, yin - .001, .405), (.90, yin - .001, .405), (.90, yin - .001, .417), (-.50, yin - .001, .417)], (0.5, 0.0, 1.0, 0.02))
    with K.g("door_L", sym=True, bev=0.0012):
        K.screws("liner_grille_screws", [((.845 + sx * .091, yin - .006, .545 + sz * .056), (0, -1, 0)) for sx in (-1, 1) for sz in (-1, 1)], "pan", r=.003)
        # pull handle on a backing plate, latch release ahead of it (sheet_06)
        K.ext("pull_plate", [(p[0] - .22, p[1] + .635) for p in rrect(.25, .062, .010, 3)], "y", yin - .004, yin, "alu")
        F.door_pull(K, frame((-.22, yin - .004, .635), z=(0, -1, 0), x=(1, 0, 0)), L=.20, H=.046)
        F.latch_release(K, frame((.855, yin - .004, .835), z=(0, -1, 0), x=(1, 0, 0)))
        K.screws("liner_screws", [((x, yin, z), (0, -1, 0)) for x, z in ((-.57, .53), (-.57, .66), (-.33, .665), (.64, .425), (-.02, .425), (.96, .47), (.96, .73))], "pan", r=.004)
    K.cabin = 0
