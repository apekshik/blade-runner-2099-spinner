# flare_houdini.py: the lens flare of the spinner's lamps, as a Copernicus slap comp block for Karma.
#   in Houdini's Python shell:   import sys; sys.path.append(r"<this folder>"); import flare_houdini; flare_houdini.build(hou.node("/stage"))
#   headless:                    hython houdini_render.py film --ev -9 --flare          (see houdini_render.py)
#   on a rendered EXR:           hython flare_houdini.py in.exr out.png [key=value ...]
# What the film frames show (refs/ref_9.jpg, ref_10.jpg, ref_12.jpg): every lamp throws a thin horizontal streak, far
# longer than the car, red from the tail lamps and blue-white from the white-hot point on top of each amber bar, and
# a soft glow round the lamp.  That is an anamorphic lens: it smears every bright point sideways and its coating
# tints the smear blue.  So the flare here is made from the picture itself, not painted on at the lamps' positions:
#   streak source = whatever is brighter than THRESHOLD, keeping its colour
#   streak        = that source smeared sideways over several lengths at once (bright at the lamp, long faint tail),
#                   tinted by TINT in proportion to how white the source is (a white point streaks blue-white,
#                   a red lamp stays red)
#   glow          = whatever is brighter than GLOW_THRESHOLD, blurred round, tight and wide
# and both are added back.  Any light in a scene that is bright enough gets the same flare, as it would on set.
# The numbers are per shot, like exposure: a lamp far away covers a pixel or two and needs more STREAK than a close one.
# The block reads and writes the colour AOV "C".  In Solaris: click the slap comp button over the viewport and pick
# this block.  For renders: on the USD Render ROP turn on Slap Comp, Source "COP Network", point it at .../OUT, and
# render to EXR: husk clips the picture to 0..1 before the slap comp when the output is PNG or JPEG, and then nothing
# is bright enough to flare.
import hou, os, sys

DEFAULTS = dict(
    threshold=5.0,           # scene-linear brightness above which a pixel streaks (a white card in daylight is about 1)
    soften=.0025,            # blur before the thresholds (image units): a lens cannot resolve single LEDs far off, and
                             # without this a lamp's ordinary LEDs sparkle over the threshold one pixel at a time
    streak=.7,               # strength of the streak
    length=1.2,              # longest smear in image units (the frame is 2 wide)
    octaves=5,               # how many smears, each a third as long as the last
    tint=(.45, .75, 1.9),    # the coating: what a pure white source is multiplied by
    thickness=.004,          # vertical softening of the streak (image units)
    glow=.5,                 # strength of the round glow
    glow_threshold=1.5,      # brightness above which a pixel glows
    glow_size=.012,          # tight glow radius (image units); the wide one is five times this
    angle=0.0,               # streak direction in degrees; 0 for an anamorphic lens held level
)


def build(parent, name="lamp_flare", **kw):
    """Make the COP network under `parent`; returns (copnet, block_begin, block_end)."""
    P = dict(DEFAULTS); P.update(kw)
    net = parent.createNode("copnet", name)
    b = net.createNode("block_begin", "IN"); e = net.createNode("block_end", "OUT")
    b.parm("blockpath").set("../OUT")
    for n in (b, e):
        n.parm("ports").set(1); n.parm("name1").set("C"); n.parm("type1").set("vector4")
    e.parm("slapcomp").set(1); e.parm("slapcompcameraspace").set(0)
    # the block will not compile for husk unless something is wired into its input; at render time the render's own
    # C replaces this stand-in (found by test in Houdini 22.0.508)
    b.setInput(0, net.createNode("constant", "stand_in"))

    def node(t, nm, src=None, **parms):
        n = net.createNode(t, nm)
        if src is not None: n.setInput(0, src)
        for k, v in parms.items():
            p = n.parmTuple(k)
            if p is None: raise KeyError(f"{t} has no parm {k}")
            p.set(v if isinstance(v, (tuple, list)) else (v,))
        return n

    def add(nm, a, c):
        n = node("blend", nm, a, mode="add", scopergba=7); n.setInput(1, c); return n

    soft = node("blur", "lens_softness", b, units="image", size=P["soften"])
    key = node("mono", "brightest_channel", soft, op="max")
    key_safe = node("bright", "key_not_zero", key, shift=1e-4)

    def over(nm, t):
        """The part of the picture brighter than t, colour kept: C * max(key - t, 0) / key."""
        ex = node("clamp", nm + "_excess", node("bright", nm + "_minus", key, shift=-t), lowerlimit=0.0, doupperlimit=0)
        fr = node("blend", nm + "_fraction", ex, mode="divide"); fr.setInput(1, key_safe)
        h = node("blend", nm, soft, mode="multiply", scopergba=7); h.setInput(1, node("monotorgba", nm + "_weight", fr))
        return h

    hi = over("streak_source", P["threshold"])
    # whiteness = smallest channel / largest; tinted = source + source * (tint - 1) * whiteness
    wh = node("blend", "whiteness", node("mono", "smallest_channel", hi, op="min"), mode="divide")
    wh.setInput(1, node("bright", "largest_not_zero", node("mono", "largest_channel", hi, op="max"), shift=1e-4))
    dl = node("blend", "tint_part", node("bright", "tint_minus_one", hi, brighttint=tuple(t - 1 for t in P["tint"])), mode="multiply", scopergba=7)
    dl.setInput(1, node("monotorgba", "whiteness_rgba", wh))
    hi = add("streak_source_tinted", hi, dl)
    acc = None
    for i in range(int(P["octaves"])):
        s = node("streakblur", f"smear{i}", hi, units="image", length=P["length"] / 3 ** i, angle=P["angle"], border="constant", usestreakweight=1)
        s.parm("streakweight").set(hou.Ramp((hou.rampBasis.Linear,) * 3, (0, .5, 1), (0, 1, 0)))      # a taper, not a bar
        acc = s if acc is None else add(f"smears{i}", acc, s)
    st = node("bright", "streak_gain", acc, bright=P["streak"])
    st = node("blur", "streak_soften", st, units="image", size=P["thickness"], scales=(0.0, 1.0))
    gs = over("glow_source", P["glow_threshold"])
    g1 = node("blur", "glow_tight", gs, units="image", size=P["glow_size"])
    g2 = node("blur", "glow_wide", gs, units="image", size=P["glow_size"] * 5)
    gl = node("bright", "glow_gain", add("glows", g1, g2), bright=P["glow"] * .5)
    out = add("plus_glow", add("plus_streak", b, st), gl)
    e.setInput(0, out)
    net.layoutChildren()
    return net, b, e


if __name__ == "__main__":      # hython flare_houdini.py in.exr out.png [key=value ...]: flare a rendered picture
    src, dst = sys.argv[1].replace("\\", "/"), sys.argv[2].replace("\\", "/")
    kw = {}
    for a in sys.argv[3:]:
        k, v = a.split("="); kw[k] = tuple(float(x) for x in v.split(",")) if "," in v else float(v)
    net, b, e = build(hou.node("/stage"), **kw)
    f = net.createNode("file", "picture"); f.parm("filename").set(src); f.parm("addaovs").pressButton(); b.setInput(0, f)
    r = net.createNode("rop_image", "write"); r.setInput(0, e); r.parm("copoutput").set(dst)
    r.parm("execute").pressButton()
    print("WROTE" if os.path.exists(dst) else "NO IMAGE", dst)
    for n in net.children():
        for m in n.errors() + n.warnings(): print("  ", n.name(), m)
