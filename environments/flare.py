# flare.py: the lamps' lens flare for the Blender renders, as a compositor node group.  It does what
# spinner/flare_houdini.py does in Karma's slap comp, with the same parameter names and the same order of work:
#   soften the picture a little (a lens cannot resolve single LEDs)
#   streak source = what is brighter than THRESHOLD, colour kept
#   tint it by how white it is (a white point streaks blue-white, a red lamp stays red)
#   streak = that source smeared sideways over several lengths at once, each smear tapered (tent), softened vertically
#   glow   = what is brighter than GLOW_THRESHOLD, blurred round, tight and wide
#   out    = picture + streak + glow
# It works on the scene-linear render, before the view transform, so the lamps' real brightness drives it.
#
#   as a module:    import flare; flare.comp(exr_path, png_path, view=dict(...), **params)
#   on a picture:   blender -b --factory-startup --python flare.py -- in.exr out.png [source=lamps.exr] [key=value ...] [exposure=0] [look=...]
# Lengths are in image units as in the Houdini file: the 16:9 frame is 2 wide, so length 1.2 is 0.6 of its width.
import bpy, sys, os

DEFAULTS = dict(
    threshold=5.0,           # scene-linear brightness above which a pixel streaks
    soften=.0025,            # blur before the thresholds (image units)
    streak=.7,               # strength of the streak
    length=1.2,              # longest smear (image units; the frame is 2 wide)
    octaves=5,               # how many smears, each a third as long as the last
    tint=(.45, .75, 1.9),    # the coating: what a pure white source is multiplied by
    thickness=.005,          # vertical softening of the streak (image units)
    glow=.5,                 # strength of the round glow
    glow_threshold=1.5,      # brightness above which a pixel glows
    glow_size=.012,          # tight glow radius (image units); the wide one is five times this
    veil=0.0,                # a faint wash of the whole frame's light over itself (the film frames have one)
    streak_whiteness=0.0,    # 1: only the white part of a source streaks (the street frame: the amber bars glow, the white-hot points streak)
    streak_local=0.0,        # daylight sets: take the streak from what is brighter than this many times its surroundings
    glow_local=0.0,          # ... and the same for the glow
    local_size=.05,          # ... the surroundings being the picture blurred by this much (image units)
)
# comp() also takes grain=<amount> (0 is none): film grain laid over the finished picture, after the flare and the
# grade.  It is noise in exposure (the picture is multiplied by 1 + amount * noise), so after the view transform it
# is strongest in the middle tones and fades into the highlights, as on film, with a little added flat so that the
# blacks are not clean.  Mostly one noise for all three channels, a third of it separate per channel.


def grain_image(w, h, seed=7):
    """Unit-variance noise, softened to about a pixel and a half, as a float image the compositor can read."""
    import numpy as np
    r = np.random.RandomState(seed); n = r.normal(size=(h, w, 1)) * .85 + r.normal(size=(h, w, 3)) * .35
    for ax in (0, 1): n = .5 * n + .25 * (np.roll(n, 1, ax) + np.roll(n, -1, ax))
    n /= n.std(); px = np.ones((h, w, 4), np.float32); px[..., :3] = n
    img = bpy.data.images.new("grain", w, h, alpha=False, float_buffer=True, is_data=True); img.pixels.foreach_set(px.reshape(-1)); img.update()
    return img


def build(width, height, name="lamp_flare", **kw):
    """Make the node group.  One colour input, one colour output.  An image unit is half the width of the 16:9
    frame of that height, so the upright crop of a frame gets the same flare as the frame it is cut from."""
    P = dict(DEFAULTS); P.update(kw); px = height * 16 / 9 / 2.0           # pixels per image unit
    ng = bpy.data.node_groups.new(name, "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="INPUT", socket_type="NodeSocketColor")
    ng.interface.new_socket("Source", in_out="INPUT", socket_type="NodeSocketColor")     # what flares: the picture itself, or a render of the lamps alone
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    gi = ng.nodes.new("NodeGroupInput"); go = ng.nodes.new("NodeGroupOutput"); L = ng.links.new

    def blur(src, sx, sy, kind="Gaussian"):
        n = ng.nodes.new("CompositorNodeBlur"); n.inputs["Type"].default_value = kind; n.inputs["Size"].default_value = (sx, sy)
        n.inputs["Extend Bounds"].default_value = False; L(src, n.inputs["Image"]); return n.outputs[0]

    def math(op, a, b=None):
        n = ng.nodes.new("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L(v, n.inputs[i])
        return n.outputs[0]

    def mixc(kind, a, b, fac=1.0):
        n = ng.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = kind; n.clamp_result = False; n.clamp_factor = False
        for sock, v in ((n.inputs[0], fac), (n.inputs[6], a), (n.inputs[7], b)):
            if isinstance(v, (int, float)): sock.default_value = v
            elif isinstance(v, tuple): sock.default_value = v
            else: L(v, sock)
        return n.outputs[2]

    def channels(src):
        n = ng.nodes.new("CompositorNodeSeparateColor"); L(src, n.inputs[0]); return n.outputs[0], n.outputs[1], n.outputs[2]

    def over(src, key, t):
        """The part of the picture brighter than t, colour kept: C * max(key - t, 0) / key."""
        frac = math("DIVIDE", math("MAXIMUM", math("SUBTRACT", key, t), 0.0), math("MAXIMUM", key, 1e-4))
        return mixc("MULTIPLY", src, frac)

    src = gi.outputs[0]
    soft = blur(gi.outputs[1], P["soften"] * px, P["soften"] * px)
    r, g, b = channels(soft); key = math("MAXIMUM", math("MAXIMUM", r, g), b)
    bg = blur(key, P["local_size"] * px, P["local_size"] * px, "Fast Gaussian") if (P["streak_local"] > 0 or P["glow_local"] > 0) else None
    # In the Houdini block a source is whatever is brighter than a threshold.  That is right at dusk, where a lamp is
    # a thousand times the sky.  In a daylight haze the sky is as bright as a lamp seen from across the street
    # (measured in the street's renders: sky 5, a pod lamp 14 to 80 depending on its size in the frame), so there the
    # source is taken against the surroundings instead: brighter than LOCAL times the local average, plus the
    # threshold.  A smooth bright sky then gives nothing; a lamp against a dark car gives all it has.
    skey = key if P["streak_local"] <= 0 else math("SUBTRACT", key, math("MULTIPLY", bg, P["streak_local"]))
    hi = mixc("MULTIPLY", soft, math("DIVIDE", math("MAXIMUM", math("SUBTRACT", skey, P["threshold"]), 0.0), math("MAXIMUM", key, 1e-4)))
    r, g, b = channels(hi); white = math("DIVIDE", math("MINIMUM", math("MINIMUM", r, g), b), math("MAXIMUM", math("MAXIMUM", math("MAXIMUM", r, g), b), 1e-4))
    hi = mixc("MIX", hi, mixc("MULTIPLY", hi, (*P["tint"], 1.0)), white)
    if P["streak_whiteness"] > 0: hi = mixc("MIX", hi, mixc("MULTIPLY", hi, white), P["streak_whiteness"])
    acc = None
    for i in range(int(P["octaves"])):
        s = blur(hi, P["length"] / 3 ** i * px, 0.0, "Tent")
        acc = s if acc is None else mixc("ADD", acc, s)
    st = mixc("MULTIPLY", acc, (P["streak"],) * 3 + (1.0,))
    st = blur(st, 0.0, max(.5, P["thickness"] * px))
    gkey = key if P["glow_local"] <= 0 else math("SUBTRACT", key, math("MULTIPLY", bg, P["glow_local"]))
    frac = math("DIVIDE", math("MAXIMUM", math("SUBTRACT", gkey, P["glow_threshold"]), 0.0), math("MAXIMUM", key, 1e-4))
    gs = mixc("MULTIPLY", soft, frac)
    gl = mixc("ADD", blur(gs, P["glow_size"] * px, P["glow_size"] * px), blur(gs, P["glow_size"] * 5 * px, P["glow_size"] * 5 * px))
    out = mixc("ADD", mixc("ADD", src, st), mixc("MULTIPLY", gl, (P["glow"] * .5,) * 3 + (1.0,)))
    if P["veil"] > 0:
        out = mixc("ADD", out, mixc("MULTIPLY", blur(src, .35 * px, .35 * px, "Fast Gaussian"), (P["veil"],) * 3 + (1.0,)))
    L(out, go.inputs[0])
    return ng


def comp(exr, png, view=None, grade=None, source=None, **kw):
    """Flare a scene-linear picture and write it through the view transform.  view: view_transform, look, exposure, gamma.
    source: a second picture of the same frame to take the flare from (render_set.py renders the lamps alone for this:
    sun, sky and set lamps off).  With it no threshold has to tell a lamp from a bright sky."""
    grain = float(kw.pop("grain", 0.0)); seed = int(kw.pop("grain_seed", 7)); img = bpy.data.images.load(exr); w, h = img.size; made = [img]
    sc = bpy.data.scenes.new("flare_comp"); sc.render.resolution_x = w; sc.render.resolution_y = h; sc.render.resolution_percentage = 100
    tree = bpy.data.node_groups.new("flare_comp", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    n = tree.nodes.new("CompositorNodeImage"); n.image = img
    g = tree.nodes.new("CompositorNodeGroup"); g.node_tree = build(w, h, **kw)
    o = tree.nodes.new("NodeGroupOutput"); tree.links.new(n.outputs[0], g.inputs[0]); last = g.outputs[0]
    n2 = n
    if source: n2 = tree.nodes.new("CompositorNodeImage"); n2.image = bpy.data.images.load(source); made.append(n2.image)
    tree.links.new(n2.outputs[0], g.inputs[1])
    if grade:                                                # lift and tint, per shot: out = picture * gain + lift
        m = tree.nodes.new("ShaderNodeMix"); m.data_type = "RGBA"; m.blend_type = "MULTIPLY"; m.inputs[0].default_value = 1.0; m.clamp_result = False
        m.inputs[7].default_value = (*grade.get("gain", (1, 1, 1)), 1); tree.links.new(last, m.inputs[6])
        a = tree.nodes.new("ShaderNodeMix"); a.data_type = "RGBA"; a.blend_type = "ADD"; a.inputs[0].default_value = 1.0; a.clamp_result = False
        a.inputs[7].default_value = (*grade.get("lift", (0, 0, 0)), 1); tree.links.new(m.outputs[2], a.inputs[6]); last = a.outputs[2]
    if grain > 0:                                            # out = picture * (1 + grain * noise) + .03 * grain * noise
        def mixn(kind, a, b):
            x = tree.nodes.new("ShaderNodeMix"); x.data_type = "RGBA"; x.blend_type = kind; x.inputs[0].default_value = 1.0; x.clamp_result = False; x.clamp_factor = False
            for sock, v in ((x.inputs[6], a), (x.inputs[7], b)):
                if isinstance(v, tuple): sock.default_value = v
                else: tree.links.new(v, sock)
            return x.outputs[2]
        gn = tree.nodes.new("CompositorNodeImage"); gn.image = grain_image(w, h, seed); made.append(gn.image)
        gs = mixn("MULTIPLY", gn.outputs[0], (grain, grain, grain, 1.0))
        last = mixn("ADD", mixn("MULTIPLY", last, mixn("ADD", gs, (1.0, 1.0, 1.0, 0.0))), mixn("MULTIPLY", gs, (.03, .03, .03, 1.0)))
    tree.links.new(last, o.inputs[0])
    sc.compositing_node_group = tree; sc.render.use_compositing = True; sc.render.use_sequencer = False
    sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
    v = dict(view_transform="AgX", look="None", exposure=0.0, gamma=1.0); v.update(view or {})
    sc.view_settings.view_transform = v["view_transform"]; sc.view_settings.look = v["look"]; sc.view_settings.exposure = v["exposure"]; sc.view_settings.gamma = v["gamma"]
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGB"; sc.render.filepath = png
    bpy.ops.render.render(write_still=True, scene=sc.name)
    bpy.data.scenes.remove(sc)
    for ng in (g.node_tree, tree): bpy.data.node_groups.remove(ng)          # a shot is hundreds of these: leave nothing behind
    for im in made: bpy.data.images.remove(im)
    return os.path.exists(png)


if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:]; kw = {}; view = {}
    for a in A[2:]:
        k, v = a.split("=")
        if k == "source": kw[k] = os.path.abspath(v)
        elif k in ("look", "view_transform"): view[k] = v
        elif k in ("exposure", "gamma"): view[k] = float(v)
        else: kw[k] = tuple(float(x) for x in v.split(",")) if "," in v else float(v)
    print("WROTE" if comp(os.path.abspath(A[0]), os.path.abspath(A[1]), view, **kw) else "NO IMAGE", A[1])
