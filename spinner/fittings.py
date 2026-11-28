# fittings.py: the hardware a hand touches, modelled once and placed many times.  Designed from the sheets in
# refs/design/ (generated design aids, drawn from the cabin photographs ref_7 and ref_15) and from those photographs.
# Every builder takes the kit K and a frame M (spk.frame): local z points out of the surface the part is fixed to.
# Dimensions are metres.  Nothing here is a bare box or tube: sections, chamfers, fasteners and seats are real geometry.
#
#   switchgear (sheet_05): toggle, rocker, pushbtn, knob, keycap, t_lever, quarter_turn, thumbscrew, dsub
#   handles (sheet_06):    door_pull, d_handle, grab_bar, paddle_release, latch_release
#   pilot's controls:      twin_grip, strut, spring (sheet_01, sheet_02), pedal (sheet_03)
#   overhead (sheet_07):   radio, mic
import math
from mathutils import Matrix, Vector as V
from spk import fillet, inset, rrect, oval, frame, axes, plane, TAU

rad = math.radians


def T(x=0, y=0, z=0): return Matrix.Translation((x, y, z))
def RX(a): return Matrix.Rotation(rad(a), 4, "X")
def RY(a): return Matrix.Rotation(rad(a), 4, "Y")
def RZ(a): return Matrix.Rotation(rad(a), 4, "Z")


def thread(r, z0, z1, pitch=.0011, depth=.00035):
    """Lathe profile of a threaded shank."""
    out = []; n = max(1, int((z1 - z0) / pitch))
    for k in range(n):
        z = z0 + (z1 - z0) * k / n; out += [(r, z), (r - depth, z + pitch * .5)]
    return out + [(r, z1)]


# ------------------------------------------------------------------------------------------------ switchgear
def toggle(K, M, lean=17, guard=False, tip=None, small=False):
    """Miniature toggle: serrated washer, hex nut, threaded bushing, bat lever leaning along local y.  guard: a red
    hinged cover standing open behind it."""
    k = .8 if small else 1.0
    with K.at(M), K.g(bev=.0004):
        K.lathe_ax("tg_washer", [(.0078 * k, 0), (.0078 * k, .0006), (.0070 * k, .0008)], n=14, mat="zinc")
        K.lathe_ax("tg_nut", [(.0064 * k, .0008), (.0064 * k, .0026), (.0055 * k, .0031)], n=6, mat="zinc")
        K.lathe_ax("tg_bush", thread(.0032 * k, .0031, .0072) + [(.0026 * k, .0078), (.0012 * k, .0078)], n=12, mat="zinc")
        a = rad(lean); ax = (0, math.sin(a), math.cos(a))
        K.lathe_ax("tg_bat", [(.0015 * k, 0), (.0014 * k, .006 * k), (.0021 * k, .013 * k), (.0026 * k, .0175 * k), (.0024 * k, .0200 * k), (.0013 * k, .0214 * k), (0, .0217 * k)],
                   p0=(0, 0, .0062), ax=ax, n=10, mat="chrome")
        if tip:
            K.lathe_ax("tg_tip", [(.0024 * k, .012 * k), (.0030 * k, .0125 * k), (.0032 * k, .0185 * k), (.0027 * k, .0215 * k), (.0012 * k, .0228 * k), (0, .023 * k)], p0=(0, 0, .0062), ax=ax, n=10, mat=tip)
        if guard:
            # the cover: two cheeks and a roof, hinged on a pin behind the switch, standing open at 62 degrees
            K.box("tg_gbase", (-.0105, -.0145, 0), (.0105, .0125, .0012), "zinc")
            with K.at(T(0, -.0115, .0045) @ RX(16)):
                side = fillet([(-.003, -.002), (-.003, .034), (.008, .034), (.012, .028), (.012, .006), (.004, -.002)], .003, 2)      # (y, z) of a cheek
                for sx in (-.0098, .0086):
                    K.ext("tg_gcheek", side, "x", sx, sx + .0012, "red_plastic")
                K.box("tg_groof", (-.0098, -.0030, .002), (.0098, -.0018, .034), "red_plastic")
                K.box("tg_gend", (-.0098, -.0030, .0328), (.0098, .0080, .034), "red_plastic")
            K.lathe_ax("tg_gpin", [(.0014, -.0118), (.0014, .0118)], p0=(0, -.0115, .0045), ax=(1, 0, 0), n=8, mat="zinc")
            for sx in (-.0112, .0100):
                K.box("tg_gear", (sx, -.0145, .0012), (sx + .0012, -.0085, .0068), "zinc")


def rocker(K, M, w=.011, h=.019, on=True, mat="dark", mark="shell"):
    """Rectangular rocker in a snap-in bezel; the paddle is a shallow V, down at one end."""
    with K.at(M), K.g(bev=.0004):
        K.ring_plate("rk_bezel", (0, 0, 0), (1, 0, 0), (0, 1, 0), rrect(w + .006, h + .006, .0018, 2), rrect(w, h, .0008, 2), 0, .0018, "dark")
        K.box("rk_pit", (-w / 2, -h / 2, 0), (w / 2, h / 2, .0005), mat)
        z0, z1 = (.0010, .0036) if on else (.0036, .0010)
        o = K.ext("rk_paddle", [(-h / 2 + .0006, .0004), (h / 2 - .0006, .0004), (h / 2 - .0006, z1), (0, .0021), (-h / 2 + .0006, z0)], "x", -w / 2 + .0006, w / 2 - .0006, mat)
        if mark:
            yy = h * .26 * (1 if on else -1); zz = .0021 + .0015 * (h * .26 / (h / 2 - .0006))        # on the raised half
            o = K.box("rk_mark", (-w * .22, yy - .0005, zz - .0004), (w * .22, yy + .0005, zz + .0003), mark); o["bev"] = 0.0


def pushbtn(K, M, r=.008, cap="red_plastic", mushroom=False, bezel="zinc"):
    """Round push button in a knurled bezel ring; mushroom: the large emergency kind."""
    with K.at(M):
        K.knurl("pb_bezel", (0, 0, 0), (0, 0, .0042), r * 1.42, n=26, mat=bezel, depth=.0005)
        K.lathe_ax("pb_collar", [(r * 1.42, .0042), (r * 1.30, .0050), (r * 1.08, .0050), (r * 1.08, .0034)], n=22, mat=bezel)
        if mushroom:
            K.lathe_ax("pb_cap", [(r * .62, .003), (r * .62, .0085), (r * 1.50, .0088), (r * 1.58, .0105), (r * 1.58, .0135), (r * 1.40, .0165), (r * .95, .0188), (r * .4, .0198), (0, .0200)], n=24, mat=cap)
        else:
            K.lathe_ax("pb_cap", [(r, .003), (r, .0080), (r * .90, .0090), (r * .55, .0086), (0, .0084)], n=20, mat=cap)


def knob(K, M, r=.0105, h=.016, turn=0.0, mat="dark"):
    """Rotary knob: skirt, tapered fluted grip, metal cap with a white pointer line."""
    with K.at(M @ RZ(turn)), K.g(bev=0.0):
        K.lathe_ax("kn_skirt", [(r * 1.30, .0006), (r * 1.30, .0026), (r * 1.08, .0042)], n=24, mat=mat)
        K.flute("kn_grip", (0, 0, .0042), (0, 0, h), r * 1.04, n=16, mat=mat, depth=r * .10, r1=r * .86)
        K.lathe_ax("kn_cap", [(r * .80, h - .0002), (r * .80, h + .0008), (r * .70, h + .0014), (0, h + .0014)], n=20, mat="zinc")
        o = K.box("kn_ptr", (-.0007, r * .15, h + .0010), (.0007, r * .80, h + .0018), "shell"); o["bev"] = 0.0
        o = K.box("kn_ptr2", (-.0007, r * 1.06, .0010), (.0007, r * 1.31, .0030), "shell"); o["bev"] = 0.0


def keycap(K, M, w=.0165, d=.0165, h=.0085, mat="dark", uv=None):
    """Square key with sloped sides and a dished top.  uv: atlas rectangle of its lit legend."""
    with K.at(M):
        S = lambda ww, dd, r, z: [V((p[0], p[1], z)) for p in rrect(ww, dd, r, 2)]
        o = K.loft("key", [S(w, d, .0016, 0), S(w, d, .0016, .0022), S(w * .80, d * .80, .0022, h), S(w * .58, d * .58, .0018, h - .0007)], mat, closed=True, caps=(False, True))
        o["bev"] = 0.0; o["smooth"] = 1
        if uv:
            q = w * .25; z = h - .00055
            K.quad_uv("key_legend", [(-q, -q, z), (q, -q, z), (q, q, z), (-q, q, z)], uv)


def thumbscrew(K, M, r=.0048):
    """Captive knurled thumbscrew with a screwdriver slot."""
    with K.at(M):
        K.lathe_ax("ts_seat", [(r * 1.25, 0), (r * 1.25, .0008), (r * .7, .0012)], n=16, mat="zinc")
        K.knurl("ts_head", (0, 0, .0012), (0, 0, .0062), r, n=20, mat="zinc", depth=.0004)
        K.lathe_ax("ts_top", [(r * .9, .0062), (r * .78, .0070), (r * .30, .0070), (r * .30, .0058), (0, .0058)], n=16, mat="zinc")


def dsub(K, M, w=.050):
    """Multi-pin D connector: flange, D shell, pin bed with two rows of pins, hex jack posts."""
    with K.at(M), K.g(bev=0.0):
        D = lambda ww, hh: fillet([(-ww / 2, hh / 2), (-ww / 2 + hh * .22, -hh / 2), (ww / 2 - hh * .22, -hh / 2), (ww / 2, hh / 2)], hh * .22, 2)
        K.ext("ds_flange", rrect(w + .018, .0145, .002, 2), "z", 0, .0010, "zinc")
        K.ring_plate("ds_shell", (0, 0, 0), (1, 0, 0), (0, 1, 0), D(w, .0096), D(w - .0014, .0082), .0010, .0068, "zinc")
        K.ext("ds_bed", D(w - .0016, .0080), "z", .0010, .0034, "dark")
        n = max(4, int((w - .008) / .0028))
        K.multi("ds_pins", [((-(n - 1) * .0014 + i * .0028 - .0004, .0016 - .0004, .0034), (-(n - 1) * .0014 + i * .0028 + .0004, .0016 + .0004, .0058)) for i in range(n)]
                + [((-(n - 2) * .0014 + i * .0028 - .0004, -.0016 - .0004, .0034), (-(n - 2) * .0014 + i * .0028 + .0004, -.0016 + .0004, .0058)) for i in range(n - 1)], "zinc")
        K.screws("ds_posts", [((sx * (w / 2 + .0052), 0, .0010), (0, 0, 1), .3) for sx in (-1, 1)], "hex", r=.0026, h=.0042, washer=False)


def t_lever(K, M, pos=.3, plate=True, w=.052, l=.105):
    """Throttle lever: T handle with a fluted grip on a flat stem, in a slotted gate plate with detent notches.
    pos 0..1 along the slot (local y)."""
    with K.at(M), K.g(bev=.0006):
        s0, s1 = -l / 2 + .016, l / 2 - .016
        if plate:
            slot = [(-.004, s0)]
            for i in range(5):
                y = s0 + (s1 - s0) * (i + .5) / 5
                slot += [(-.004, y - .0045), (-.0085, y - .0030), (-.0085, y + .0030), (-.004, y + .0045)]
            slot += [(-.004, s1), (.004, s1), (.004, s0)]
            K.panel("tl_gate", rrect(w, l, .005, 3), [slot], plane((0, 0, .003), (1, 0, 0), (0, 1, 0), out=(0, 0, 1)), .003, "alu")
            K.box("tl_well", (-.010, s0 - .002, -.012), (.006, s1 + .002, .0004), "dark")
            K.screws("tl_screws", [((sx * (w / 2 - .007), sy * (l / 2 - .007), .003), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "pan", r=.0032)
            K.multi("tl_ticks", [((.010, s0 + (s1 - s0) * (i + .5) / 5 - .0005, 0), (.018, s0 + (s1 - s0) * (i + .5) / 5 + .0005, .0034)) for i in range(5)], "dark")
        y = s0 + (s1 - s0) * pos; a = 28 - 56 * pos
        with K.at(T(0, y, -.006) @ RX(a)):
            K.box("tl_stem", (-.0018, -.0065, 0), (.0018, .0065, .060), "steel")
            K.lathe_ax("tl_boss", [(.0085, -.0030), (.0085, .0030)], p0=(0, 0, .066), ax=(1, 0, 0), n=16, mat="zinc")
            K.flute("tl_grip", (-.030, 0, .066), (.030, 0, .066), .0105, n=18, mat="dark", depth=.0010)
            for sx in (-1, 1):
                K.lathe_ax("tl_cap", [(.0105, .030), (.0112, .0305), (.0112, .0335), (.0095, .0345), (0, .0345)], p0=(0, 0, .066), ax=(sx, 0, 0), n=18, mat="zinc")
            K.screws("tl_rivet", [((.0018, 0, .012), (1, 0, 0)), ((.0018, 0, .040), (1, 0, 0))], "dome", r=.0022)


def quarter_turn(K, M, s=.036):
    """Quarter-turn latch: square plate, slotted stud in a boss, folding D ring lying flat below it."""
    with K.at(M), K.g(bev=.0005):
        K.ext("qt_plate", rrect(s, s, .004, 3), "z", 0, .0020, "zinc")
        K.screws("qt_screws", [((sx * (s / 2 - .0052), sy * (s / 2 - .0052), .0020), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "flat", r=.0026)
        K.lathe_ax("qt_boss", [(.0115, .0020), (.0115, .0040), (.0100, .0052), (.0088, .0052)], n=22, mat="zinc")
        K.lathe_ax("qt_stud", [(.0086, .0030), (.0086, .0062), (.0076, .0070), (0, .0070)], n=20, mat="steel")
        o = K.box("qt_slot", (-.0082, -.0009, .0058), (.0082, .0009, .0072), "dark"); o["bev"] = 0.0
        K.tube("qt_ring", [(-.0105, -.004, .0046), (-.0105, -.022, .0046), (.0105, -.022, .0046), (.0105, -.004, .0046)], .0017, 8, "steel", bend=.006)
        for sx in (-1, 1):
            K.lathe_ax("qt_ear", [(.0034, -.0016), (.0034, .0016)], p0=(sx * .0105, -.0040, .0046), ax=(1, 0, 0), n=10, mat="zinc")


# ------------------------------------------------------------------------------------------------ handles
def door_pull(K, M, L=.19, H=.044, mat="cast"):
    """Cast pull handle (sheet_06, 2): a bar of flattened section with finger scallops under it, on two feet, each
    foot on a plate with two socket cap screws.  Local x along the handle."""
    with K.at(M), K.g(bev=.0010):
        sec = rrect(.024, .014, .006, 3)
        bar = K.sweep("dp_bar", [(-L / 2 + .012, 0, .004), (-L / 2 + .034, 0, H), (L / 2 - .034, 0, H), (L / 2 - .012, 0, .004)], sec, mat, bend=.018, seg=6, up=(0, 1, 0))
        n = 4; span = L - .092
        K.cut(bar, [K.cyl("c_scallop", (-span / 2 + span * (i + .5) / n, -.03, H - .0185), (-span / 2 + span * (i + .5) / n, .03, H - .0185), .0135, n=20, mat=mat) for i in range(n)])
        for sx in (-1, 1):
            o = K.ext("dp_foot", rrect(.050, .034, .006, 3), "z", 0, .0065, mat); K.tf(o, T(sx * (L / 2 - .004)))
            K.box("dp_gusset", (sx * (L / 2 - .012) - .007, -.010, .0060), (sx * (L / 2 - .012) + .007, .010, .0120), mat, bev=.003)
            K.screws("dp_screws", [((sx * (L / 2 - .004) + dx, 0, .0065), (0, 0, 1)) for dx in (-.0165, .0165)], "socket", r=.0038, h=.0030)
    return bar


def d_handle(K, M, L=.23, H=.052, r=.0085):
    """Equipment grab handle (sheet_06, 4): bent round bar with a knurled centre sleeve, welded into flanged bosses on
    two chamfered feet, each foot bolted down with a hex bolt and washer.  Local x along the handle."""
    with K.at(M), K.g(bev=.0012):
        K.tube("dh_bar", [(-L / 2, 0, .010), (-L / 2, 0, H), (L / 2, 0, H), (L / 2, 0, .010)], r, 14, "steel", bend=.026, seg=6)
        K.knurl("dh_sleeve", (-L * .22, 0, H), (L * .22, 0, H), r + .0016, n=30, mat="steel", depth=.0007)
        for sx in (-1, 1):
            K.lathe_ax("dh_collar", [(r + .0016, 0), (r + .0030, .0012), (r + .0030, .0040), (r + .0016, .0052)], p0=(sx * L * .22, 0, H), ax=(sx, 0, 0), n=18, mat="steel")
            foot = [(-.022, -.021), (.030, -.021), (.040, -.010), (.040, .010), (.030, .021), (-.022, .021)]
            o = K.ext("dh_foot", [(sx * p[0], p[1]) for p in foot][::sx], "z", 0, .0070, "cast"); K.tf(o, T(sx * L / 2))
            K.lathe_ax("dh_boss", [(r + .0075, .0070), (r + .0070, .0100), (r + .0035, .0128), (r + .0026, .0165), (r, .0175)], p0=(sx * L / 2, 0, 0), n=18, mat="cast")
            K.screws("dh_bolt", [((sx * (L / 2 + .027), 0, .0070), (0, 0, 1))], "hex", r=.0062, h=.0048)


def grab_bar(K, M, L=.30, H=.040):
    """Passenger grab bar (sheet_06, 5): a tube in a ringed rubber sleeve between two cast stanchions, each on a base
    with two socket cap screws.  Local x along the bar."""
    with K.at(M), K.g(bev=.0012):
        K.lathe_ax("gb_tube", [(.0090, -L / 2 - .004), (.0090, L / 2 + .004)], p0=(0, 0, H), ax=(1, 0, 0), n=16, mat="steel")
        prof = [(.0090, 0), (.0118, .001)]; n = int((L - .09) / .0105)
        for i in range(n):
            t = .002 + i * .0105; prof += [(.0126, t), (.0126, t + .0080), (.0116, t + .0086), (.0116, t + .0099)]
        prof += [(.0118, .002 + n * .0105), (.0090, .003 + n * .0105)]
        K.lathe_ax("gb_sleeve", prof, p0=(-(n * .0105 + .003) / 2, 0, H), ax=(1, 0, 0), n=18, mat="grip")
        for sx in (-1, 1):
            x = sx * (L / 2 - .010)
            o = K.ext("gb_base", rrect(.052, .034, .006, 3), "z", 0, .0060, "cast"); K.tf(o, T(x))
            o = K.ext("gb_post", fillet([(-.012, .0055), (.012, .0055), (.0085, H - .008), (-.0085, H - .008)], .002, 2), "y", -.0085, .0085, "cast"); K.tf(o, T(x))
            K.lathe_ax("gb_eye", [(.0150, -.012), (.0162, -.0105), (.0162, .0105), (.0150, .012)], p0=(x, 0, H), ax=(1, 0, 0), n=20, mat="cast")
            K.lathe_ax("gb_end", [(.0090, 0), (.0100, .0006), (.0100, .0030), (.0075, .0044), (0, .0044)], p0=(sx * (L / 2 + .004), 0, H), ax=(sx, 0, 0), n=16, mat="steel")
            K.screws("gb_screws", [((x + dx, 0, .0060), (0, 0, 1)) for dx in (-.018, .018)], "socket", r=.0036, h=.0028)


def paddle_release(K, M, w=.175, h=.074, depth=.020, mat="steel"):
    """Outside door release (sheet_06, 1): a framed recessed pan with a hinged paddle and a lock cylinder.  Local x along
    the door, z out of the skin.  The caller cuts the pocket (pan_cutter) in the skin first."""
    with K.at(M), K.g(bev=.0008):
        pw, ph = w - .062, h - .026; px = -.016
        K.ring_plate("pr_frame", (0, 0, 0), (1, 0, 0), (0, 1, 0), rrect(w, h, .010, 3), [(p[0] + px, p[1]) for p in rrect(pw, ph, .007, 3)], -.001, .0030, mat)
        K.ring_plate("pr_wall", (0, 0, 0), (1, 0, 0), (0, 1, 0), [(p[0] + px, p[1]) for p in rrect(pw + .003, ph + .003, .008, 3)], [(p[0] + px, p[1]) for p in rrect(pw, ph, .007, 3)], -depth, .0, "dark")
        o = K.ext("pr_floor", [(p[0] + px, p[1]) for p in rrect(pw + .003, ph + .003, .008, 3)], "z", -depth - .002, -depth, "dark")
        # the paddle: hinged at the right, its free end lying deeper so fingers go under it
        with K.at(T(px + pw / 2 - .012, 0, -.0045) @ RY(-9)):
            K.ext("pr_paddle", fillet([(-pw + .030, -ph / 2 + .012), (-.004, -ph / 2 + .006), (-.004, ph / 2 - .006), (-pw + .052, ph / 2 - .006)], .004, 2), "z", -.0030, 0, mat)
            K.ext("pr_lip", fillet([(-pw + .030, -ph / 2 + .012), (-pw + .040, -ph / 2 + .012), (-pw + .060, ph / 2 - .006), (-pw + .052, ph / 2 - .006)], .002, 1), "z", -.0075, -.0030, mat)
            for sy in (-1, 1):
                K.lathe_ax("pr_knuckle", [(.0048, 0), (.0048, ph * .26), (.0040, ph * .26 + .0008)], p0=(.0, sy * .0015, -.0012), ax=(0, sy, 0), n=14, mat=mat)
            K.lathe_ax("pr_pin", [(.0022, -ph / 2 + .003), (.0022, ph / 2 - .003)], p0=(0, 0, -.0012), ax=(0, 1, 0), n=8, mat="zinc")
        cx = w / 2 - .026
        K.lathe_ax("pr_lock", [(.0125, .0030), (.0125, .0046), (.0108, .0056), (.0080, .0056), (.0080, .0044), (.0074, .0044), (.0074, .0060), (0, .0060)], p0=(cx, 0, 0), n=22, mat="zinc")
        o = K.box("pr_key", (cx - .0008, -.0048, .0052), (cx + .0008, .0048, .0062), "dark"); o["bev"] = 0.0
        K.screws("pr_screws", [((sx * (w / 2 - .0085), sy * (h / 2 - .0085), .0030), (0, 0, 1)) for sx in (-1, 1) for sy in (-1, 1)], "flat", r=.0034)


def pan_cutter(K, M, w=.175, h=.074, depth=.020):
    """The pocket paddle_release sits in: a cutter for K.cut."""
    with K.at(M):
        pw, ph = w - .062, h - .026
        return K.ext("c_pan", [(p[0] - .016, p[1]) for p in rrect(pw + .004, ph + .004, .008, 3)], "z", -depth - .003, .02, "dark")


def latch_release(K, M, w=.150, h=.062, d=.026, mat="cast"):
    """Inside door latch release (sheet_06, 3): a cast housing with a slanted end and three slots, a pocket, and in it a
    lever on a pivot boss with a red-painted tip.  Local x along the door (lever tip towards -x), z into the cabin."""
    with K.at(M), K.g(bev=.0012):
        out = fillet([(-w / 2 + .030, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], [.006, .008, .008, .006], 3)
        body = K.ext("lr_body", out, "z", 0, d, mat); K.bevnow(body, .0025, 2)
        cuts = [K.ext("c_lrpocket", fillet([(-w / 2 + .046, -h / 2 + .012), (w / 2 - .012, -h / 2 + .012), (w / 2 - .012, h / 2 - .012), (-w / 2 + .040, h / 2 - .012)], .006, 3), "z", .007, d + .01, "dark")]
        for i in range(3):
            cuts.append(K.obox("c_lrslot", (-w / 2 + .018 + i * .0085, .002 + i * .0018, d), (.0034, h * .50, .008), "dark", rot=(0, 0, rad(-17))))
        K.cut(body, cuts)
        with K.at(T(w / 2 - .030, 0, .007)):
            K.lathe_ax("lr_hub", [(.0125, 0), (.0125, .0090), (.0105, .0105), (.0050, .0105)], n=20, mat="steel")
            K.screws("lr_pivot", [((0, 0, .0105), (0, 0, 1))], "socket", r=.0048, h=.0030)
            with K.at(RZ(9)):
                arm = [(.0, -.0080), (-.052, -.0105), (-.052, .0105), (.0, .0080)]
                K.ext("lr_arm", fillet(arm, .002, 1), "z", .0020, .0085, "steel")
                K.ext("lr_tip", fillet([(-.052, -.0105), (-.088, -.0120), (-.088, .0120), (-.052, .0105)], [0, .004, .004, 0], 2), "z", .0020, .0090, "red_paint")
        K.screws("lr_screws", [((w / 2 - .0065, sy * (h / 2 - .0065), d), (0, 0, 1)) for sy in (-1, 1)], "flat", r=.0030)


# ------------------------------------------------------------------------------------------------ pilot's controls
def strut(K, p0, p1, r=.011, rod=.0042, body=.62, side=(0, 1, 0), band=True, mat="chrome"):
    """Pneumatic strut from p0 (barrel end) to p1 (rod end): end cap, barrel, gland nut, rod, eyes on cross pins."""
    p0, p1 = V(p0), V(p1); L = (p1 - p0).length; ax = (p1 - p0) / L; Lb = L * body
    prof = [(r * .50, .010), (r * .50, .016), (r * 1.10, .0168), (r * 1.10, .0260), (r, .0268), (r, Lb - .014), (r * 1.12, Lb - .0132), (r * 1.12, Lb - .0030), (r * .80, Lb - .0005),
            (rod * 1.7, Lb), (rod * 1.7, Lb + .0050), (rod, Lb + .0056), (rod, L - .020), (rod * 1.8, L - .0195), (rod * 1.8, L - .010)]
    K.lathe_ax("st_body", prof, p0=p0, ax=ax, n=20, mat=mat)
    for q in (p0, p1):
        K.lathe_ax("st_eye", [(.0040, -.0062), (.0085, -.0058), (.0085, .0058), (.0040, .0062)], p0=q, ax=side, n=16, mat="zinc")
        K.lathe_ax("st_pin", [(.0030, -.0105), (.0030, .0105)], p0=q, ax=side, n=8, mat="steel")
    if band:
        for t in (.34, .80):
            K.lathe_ax("st_band", [(r * 1.02, -.0045), (r * 1.14, -.0040), (r * 1.14, .0040), (r * 1.02, .0045)], p0=p0 + ax * (Lb * t), ax=ax, n=20, mat="zinc")


def spring(K, p0, p1, R=.0065, r=.0011, turns=16, mat="steel"):
    p0, p1 = V(p0), V(p1); ex, ey, az = axes(p1 - p0); n = turns * 10
    K.tube("spring", [p0.lerp(p1, i / n) + (ex * math.cos(TAU * turns * i / n) + ey * math.sin(TAU * turns * i / n)) * R for i in range(n + 1)], r, 5, mat)
    for q, s in ((p0, -1), (p1, 1)):
        K.lathe_ax("spring_seat", [(R + .0022, 0), (R + .0022, .0020), (R * .5, .0030), (R * .5, .0075)], p0=q, ax=az * s, n=12, mat="zinc")


def twin_grip(K, M, splay=7):
    """The twin hand grip of a control stick (sheet_01, ref_7): a square cast column with a red button on top, and on
    each side a ringed rubber grip with a flared guard and a knurled cap.  Local z up the column, grips at local y."""
    with K.at(M), K.g(bev=.0015):
        col = K.box("gr_col", (-.017, -.015, -.070), (.017, .015, .052), "dark", bev=.004, seg=2); col["bev"] = 0.0; col["smooth"] = 1
        K.box("gr_part", (-.0174, -.0006, -.068), (.0174, .0006, .050), "rubber")                 # the parting line of the two half castings
        K.screws("gr_screws", [((-.017, sy * .0085, z), (-1, 0, 0)) for sy in (-1, 1) for z in (-.050, .030)], "socket", r=.0034, h=.0026)
        K.lathe_ax("gr_neck", [(.0135, .052), (.0135, .056), (.0120, .058)], n=20, mat="dark")
        for sx in (-1, 1):                                                                          # steel fork under the column, on a cross bolt
            K.ext("gr_fork", fillet([(-.011, -.060), (.011, -.060), (.011, -.098), (.0, -.108), (-.011, -.098)], .005, 2), "x", sx * .0125 - .002, sx * .0125 + .002, "steel", )
            K.screws("gr_fork_bolt", [((sx * .0145, 0, -.094), (sx, 0, 0))], "hex", r=.0058, h=.0040)
        K.lathe_ax("gr_fork_pin", [(.0042, -.0145), (.0042, .0145)], p0=(0, 0, -.094), ax=(1, 0, 0), n=10, mat="steel")
        K.lathe_ax("gr_fork_eye", [(.0085, -.0100), (.0085, .0100)], p0=(0, 0, -.094), ax=(1, 0, 0), n=16, mat="zinc")
        pushbtn(K, T(0, 0, .058), r=.0078, cap="lamp_red")
        for sy in (-1, 1):
            a = rad(splay) * sy; ax = V((0, math.sin(a), -math.cos(a))); top = V((0, sy * .034, .046))
            # bridge from the column to the grip core, top and bottom
            for z in (.036, -.052):
                K.box("gr_bridge", (-.010, min(sy * .012, sy * .030), z - .006), (.010, max(sy * .012, sy * .030), z + .006), "dark", bev=.002)
            prof = [(.0060, -.016), (.0098, -.0155), (.0098, -.0030), (.0112, -.0022), (.0205, .0005), (.0212, .0040), (.0170, .0085)]
            for k in range(6):
                t = .0105 + k * .0152; prof += [(.0170, t), (.0188, t + .0022), (.0199, t + .0050), (.0199, t + .0092), (.0188, t + .0120), (.0170, t + .0142)]
            prof += [(.0170, .1030), (.0190, .1052), (.0190, .1110), (.0160, .1160), (.0075, .1186), (0, .1190)]
            K.lathe_ax("gr_handle", prof, p0=top, ax=ax, n=24, mat="grip")
            K.knurl("gr_cap", top - ax * .016, top - ax * .0245, .0086, n=20, mat="dark", depth=.0006)
            K.lathe_ax("gr_cap_top", [(.0080, .0245), (.0066, .0258), (0, .0258)], p0=top, ax=-ax, n=16, mat="dark")
            K.screws("gr_end", [(top + ax * .119, ax)], "pan", r=.0030)


def pedal(K, M, mat="cast"):
    """Foot pedal (sheet_03, ref_15): sand-cast lattice plate with clipped top corners and a raised rim, a fluted rubber
    roller between two lugs along its lower edge, and a clamp hub on the cross shaft.  Local y across the car, z up the
    plate, the pilot at -x; the shaft is the local y axis through the origin."""
    with K.at(M), K.g(bev=.0012):
        fn = plane((-.004, 0, 0), (0, 1, 0), (0, 0, 1), out=(-1, 0, 0))
        out = fillet([(-.066, .040), (.066, .040), (.066, .190), (.036, .240), (-.036, .240), (-.066, .190)], .008, 3)
        holes = []
        for row in (.079, .130):
            for i in range(4):
                u = -.045 + i * .030; holes.append(fillet([(u - .0115, row - .020), (u + .0115, row - .020), (u + .0115, row + .020), (u - .0115, row + .020)], .004, 2))
        for sx in (-1, 1):
            holes.append(fillet([(sx * p[0], p[1]) for p in [(.055, .163), (.014, .163), (.051, .193)]][::sx], .004, 2))
            holes.append(fillet([(sx * p[0], p[1]) for p in [(.0065, .176), (.036, .209), (.029, .229), (.0065, .229)]][::sx], .004, 2))
        K.panel("pd_plate", out, holes, fn, .008, mat)
        K.panel("pd_rim", out, [inset(out, .008)], lambda u, v, d=0.0: fn(u, v, d - .0030), .0030, mat)
        K.lathe_ax("pd_boss", [(.0085, 0), (.0085, .0050), (.0060, .0062), (0, .0062)], p0=(-.004, 0, .163), ax=(-1, 0, 0), n=16, mat=mat)
        # roller between two lugs
        zr, xr = .034, -.027
        K.flute("pd_roller", (xr, -.058, zr), (xr, .058, zr), .0175, n=36, mat="grip", depth=.0011)
        K.lathe_ax("pd_axle", [(.0050, -.071), (.0050, .071)], p0=(xr, 0, zr), ax=(0, 1, 0), n=10, mat="steel")
        for sy in (-1, 1):
            lug = fillet([(xr - .012, zr - .006), (xr + .002, zr - .014), (.004, .012), (.004, .050), (-.004, .050), (xr - .012, zr + .008)], .005, 2)
            K.ext("pd_lug", lug, "y", sy * .066 - .004, sy * .066 + .004, mat)
            K.screws("pd_axle_bolt", [((xr, sy * .070, zr), (0, sy, 0))], "hex", r=.0058, h=.0040)
        # arm and split clamp hub on the shaft
        K.lathe_ax("pd_hub", [(.0200, -.016), (.0215, -.0145), (.0215, .0145), (.0200, .016)], p0=(0, 0, 0), ax=(0, 1, 0), n=22, mat=mat)
        K.box("pd_ear", (.012, -.012, -.010), (.034, .012, .010), mat, bev=.003)
        K.box("pd_split", (.016, -.0125, -.0012), (.0345, .0125, .0012), "dark")
        K.screws("pd_pinch", [((.026, 0, .010), (0, 0, 1))], "socket", r=.0046, h=.0040)
        K.ext("pd_arm", fillet([(.002, .012), (.014, .016), (.012, .062), (.004, .100), (-.0, .100), (-.002, .040)], .004, 2), "y", -.009, .009, mat)


# ------------------------------------------------------------------------------------------------ overhead (sheet_07)
def radio(K, M, w=.165, h=.085, d=.022, kind=0, uv=None):
    """A rack unit: cast case, recessed face, three toggles, a volume knob, a small display, a D connector, four captive
    thumbscrews.  Local x along the unit, z out of its face."""
    with K.at(M), K.g(bev=.0012):
        K.box("rd_case", (-w / 2, -h / 2, 0), (w / 2, h / 2, d), "cast", bev=.003)
        K.ring_plate("rd_bezel", (0, 0, d), (1, 0, 0), (0, 1, 0), rrect(w - .006, h - .006, .006, 3), rrect(w - .034, h - .020, .004, 3), -.001, .0026, "cast")
        K.box("rd_face", (-w / 2 + .014, -h / 2 + .008, d - .0005), (w / 2 - .014, h / 2 - .008, d + .0006), "dark")
        for sx in (-1, 1):
            for sy in (-1, 1): thumbscrew(K, T(sx * (w / 2 - .0095), sy * (h / 2 - .0105), d + .0026), r=.0040)
        z = d + .0006; x0 = -w / 2 + .030
        yt, yb = h * .19, -h * .20
        for i in range(3): toggle(K, T(x0 + i * .0165, yt, z) @ RZ(180 if (i + kind) % 2 else 0), small=True)
        knob(K, T(x0 + .066, yt, z), r=.0075, h=.011, turn=40 + kind * 70)
        if uv:
            K.ring_plate("rd_win", (w / 2 - .046, yt, z), (1, 0, 0), (0, 1, 0), rrect(.046, .020, .002, 2), rrect(.040, .014, .001, 2), 0, .0016, "dark")
            K.quad_uv("rd_display", [(w / 2 - .066, yt - .007, z + .0004), (w / 2 - .026, yt - .007, z + .0004), (w / 2 - .026, yt + .007, z + .0004), (w / 2 - .066, yt + .007, z + .0004)], uv)
        dsub(K, T(-.012 if kind != 1 else -.030, yb, z), w=.074 if kind != 1 else .040)
        if kind == 1:
            for i in range(2): rocker(K, T(.022 + i * .020, yb, z), w=.011, h=.016, on=bool(i))
        K.multi("rd_label", [((x0 - .006 + i * .0165, yt + .0125, z), (x0 + .006 + i * .0165, yt + .0145, z + .0003)) for i in range(4)], "shell")


def mic(K, M):
    """Hand microphone: ribbed body with a slotted grille, a press bar on the side, a cord gland.  Local z out of the hook
    face, y up the body."""
    with K.at(M), K.g(bev=.0015):
        o = K.ext("mc_body", fillet([(-.024, -.036), (.024, -.036), (.027, .020), (.020, .038), (-.020, .038), (-.027, .020)], .007, 3), "z", 0, .026, "dark"); K.bevnow(o, .004, 2)
        K.multi("mc_grille", [((-.016, .004 + i * .0052, .026), (.016, .0062 + i * .0052, .0272)) for i in range(6)], "rubber")
        K.box("mc_ptt", (.0262, -.022, .006), (.0295, .010, .020), "rubber", bev=.001)
        K.lathe_ax("mc_gland", [(.0070, 0), (.0070, .004), (.0052, .005), (.0056, .009), (.0044, .010), (.0048, .014), (.0036, .015), (.0036, .020)], p0=(0, -.036, .013), ax=(0, -1, 0), n=12, mat="rubber")
        K.box("mc_clip", (-.008, .010, -.004), (.008, .030, .0), "zinc")
        K.screws("mc_screws", [((sx * .017, -.026, .026), (0, 0, 1)) for sx in (-1, 1)], "pan", r=.0022)


def coiled(K, name, pts, R=.0055, r=.0019, pitch=.0058, mat="rubber", n=6, straight=.03):
    """A coiled lead along a smooth path (list of points): straight tails, then a helix of the given pitch."""
    P = [V(p) for p in pts]; path = []
    seg = [(P[i + 1] - P[i]).length for i in range(len(P) - 1)]; total = sum(seg)

    def at(s):
        for i, l in enumerate(seg):
            if s <= l or i == len(seg) - 1: return P[i].lerp(P[i + 1], min(1.0, s / l)), (P[i + 1] - P[i]).normalized()
            s -= l
    turns = int((total - 2 * straight) / pitch); m = turns * 9; ex = None; out = []
    for i in range(m + 1):
        s = straight + (total - 2 * straight) * i / m; c, t = at(s)
        ex = (ex - t * ex.dot(t)).normalized() if ex is not None else t.orthogonal().normalized(); ey = t.cross(ex)
        k = min(1.0, i / 9, (m - i) / 9); a = TAU * i / 9
        out.append(c + (ex * math.cos(a) + ey * math.sin(a)) * R * k)
    return K.tube(name, [P[0]] + out + [P[-1]], r, n, mat)
