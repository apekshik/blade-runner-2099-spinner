# fx.py: the lift-off effects made in Houdini (liftoff/build_liftoff.py), put into the street shot.
# render_set.py calls this when it is given --fx <folder of liftoff.####.vdb> [--fx-look heat|jets|steam|mix|tiers].
#   setup()    the volume sequence as an object in the shot: steam that takes the scene's light, and the jets' glow
#   passes()   one more quick render per frame: how far away the nearest surface is at every pixel
#   distort()  heat shimmer.  Hot air bends light by the gradient, across the line of sight, of the heat summed
#              along it.  So the heat grid is summed along each pixel's line of sight (only the part in front of
#              the nearest surface), and the picture is shifted by the gradient of that sum, plus a fine rising
#              ripple where the sum is large.  Done on the scene-linear frame before the flare and the grade.
# The looks are ways of showing a simulation (the first three and "mix" were made for an earlier one with six pads):
#   heat   nothing to see but the shimmer and a trace of steam off the road
#   jets   the same, with short blue-white flames at the pads
#   steam  more steam off the wet road, and warmer, dimmer flames
# (The first test had the flames ten times as strong: a white blaze under the car.)
#   mix    a lot of steam along the wet road, blue flames at the sides, orange under the middle, stronger heat
#          shimmer.  Blue is the flame grid (the gas just out of the pads); orange is the hot gas that is no longer
#          flame: under the keel and where it gathers on the road.
#   tiers  the look of the finished shot: the jets in tiers of colour, not one blue.  The flame grid is 1 where the
#          gas leaves an opening and falls to 0 as it ages and where it thins at the jet's edge, so a colour ramp
#          over it gives tiers: blue for the freshest gas (a short core at the opening), purple for the body, orange
#          at the tip and the outer fringe (red was tried first; orange sits better in this street).  The hot gas
#          that is no longer flame glows orange.  This simulation has no keel gas.
# If the folder holds debris.json, the loose bits the gas carries (paper scraps and grit, simulated with it) are
# put in as one mesh that is rebuilt at every frame from debris.####.bin.
import bpy, os, sys, math, glob, numpy as np

LOOKS = {
    "heat": dict(steam=.5, flame=0.0, flame_colour=(1, 1, 1), shimmer=1.0),
    "jets": dict(steam=.5, flame=1.8, flame_colour=(.32, .5, 1.0), shimmer=1.0),
    "steam": dict(steam=2.2, flame=1.4, flame_colour=(1.0, .5, .2), shimmer=1.2),
    "tiers": dict(steam=float(os.environ.get("FX_STEAM", 1.5)), flame=2.6, flame_power=1.3, flame_colour=(.5, .1, 1.0), shimmer=1.6, glow=3.4, glow_colour=(1.0, .24, .02), glow_from=.4,
                  flame_tiers=((0.0, (1.0, .26, .02)), (.3, (1.0, .22, .03)), (.5, (.5, .08, 1.0)), (.8, (.4, .12, 1.0)), (.93, (.1, .3, 1.0)))),
    # (The tip's tier is orange and long, and the spent gas, hot but no longer flame, glows orange: below the purple
    # and where it gathers on the road.  At a glow of 2.0 the orange showed from the side and hardly at all from the
    # shot's camera, against the bright end of the street: hence 3.4, and the orange tier reaching further up the jet.
    # The steam strength is 1.5: at 3.0 the smoke swallowed the near car just after lift-off.)
    # (first test, from the side at the hover: blue for the top sixth, purple for under half, red for the rest, and
    # from the front the cores burnt out to lavender-white.  The red was cut back and the flame dimmed by a fifth.)
    "mix": dict(steam=3.0, flame=3.2, flame_power=2.2, flame_colour=(.12, .3, 1.0), glow=2.0, glow_colour=(1.0, .22, .02), glow_from=.5, shimmer=1.6),      # (second test: orange at 4.0 burnt out to pink-white between the blue jets; dimmer keeps its colour)      # (first test: flame 3.5 burnt out to white and the orange, at 2.2 from .7, did not show)
}
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
LOOK = LOOKS[A[A.index("--fx-look") + 1] if "--fx-look" in A else "jets"]
SHIMMER_PX = 2.4          # the gradient term: pixels of shift at full 1080 height where the heat is steepest (scaled with the frame)
RIPPLE_PX = float(os.environ.get("FX_RIPPLE_PX", 1.6))        # the rising ripple, pixels at 1080 height
RIPPLE_SIZE = float(os.environ.get("FX_RIPPLE_SIZE", 5.0))    # how fine it is: the blur radius of its noise, pixels at 1080
# (It was 1.1 px of noise 2.2 px fine.  At full size that drew a saw-tooth along every hard edge seen through the
# heat, and at 5 px of rise a frame such fine noise does not rise, it flickers.  Coarser, it wobbles the edges.)
ST = {}


def setup(SET, sc, folder, clay=False):
    files = sorted(glob.glob(os.path.join(folder, "liftoff.*.vdb")))
    if not files: raise SystemExit("fx: no liftoff.####.vdb in " + folder)
    first = int(os.path.basename(files[0]).split(".")[1]); ST.update(folder=folder, first=first, last=int(os.path.basename(files[-1]).split(".")[1]))
    v = bpy.data.volumes.new("liftoff"); v.filepath = files[0]; v.is_sequence = True; v.frame_duration = len(files); v.frame_start = first; v.frame_offset = first - 1; v.sequence_mode = "CLIP"
    o = bpy.data.objects.new("liftoff", v); sc.collection.objects.link(o); o.rotation_euler = (math.pi / 2, 0, 0)        # Houdini's Y up to Blender's Z up
    m = bpy.data.materials.new("liftoff"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); L = nt.links.new
    out = nt.nodes.new("ShaderNodeOutputMaterial"); add = nt.nodes.new("ShaderNodeAddShader"); L(add.outputs[0], out.inputs["Volume"])
    def grid(name):
        n = nt.nodes.new("ShaderNodeAttribute"); n.attribute_name = name; return n.outputs["Fac"]
    def mul(a, b):
        n = nt.nodes.new("ShaderNodeMath"); n.operation = "MULTIPLY"; L(a, n.inputs[0]); n.inputs[1].default_value = b; return n.outputs[0]
    sca = nt.nodes.new("ShaderNodeVolumeScatter"); sca.inputs["Color"].default_value = (.92, .92, .9, 1); sca.inputs["Anisotropy"].default_value = .4
    L(mul(grid("density"), LOOK["steam"]), sca.inputs["Density"]); L(sca.outputs[0], add.inputs[0])
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (*LOOK["flame_colour"], 1)
    fl = grid("flame")
    if LOOK.get("flame_tiers"):                             # the jet's colour by how fresh the gas is
        ramp = nt.nodes.new("ShaderNodeValToRGB"); cr = ramp.color_ramp; tiers = LOOK["flame_tiers"]
        while len(cr.elements) < len(tiers): cr.elements.new(.5)
        for el, (pos, col) in zip(cr.elements, tiers): el.position = pos; el.color = (*col, 1)
        L(fl, ramp.inputs["Fac"]); L(ramp.outputs["Color"], em.inputs["Color"])
    if LOOK.get("flame_power"):                             # the flame grid falls evenly from 1 to 0 and then stops: raised to a power it tapers, and has no edge
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = "POWER"; L(fl, pw.inputs[0]); pw.inputs[1].default_value = LOOK["flame_power"]; fl = pw.outputs[0]
    L(mul(fl, LOOK["flame"]), em.inputs["Strength"]); L(em.outputs[0], add.inputs[1])
    if LOOK.get("glow"):                                    # the hot gas that is not flame glows orange: (heat - glow_from) * (1 - 2 flame)
        def math_(op, a, b, clamp=False):
            n = nt.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
            for i, x in enumerate((a, b)):
                if isinstance(x, (int, float)): n.inputs[i].default_value = x
                else: L(x, n.inputs[i])
            return n.outputs[0]
        hot = math_("MAXIMUM", math_("SUBTRACT", grid("temperature"), LOOK["glow_from"]), 0.0)
        notflame = math_("SUBTRACT", 1.0, math_("MULTIPLY", grid("flame"), 2.0, True), True)
        em2 = nt.nodes.new("ShaderNodeEmission"); em2.inputs["Color"].default_value = (*LOOK["glow_colour"], 1)
        L(math_("MULTIPLY", math_("MULTIPLY", hot, notflame), LOOK["glow"]), em2.inputs["Strength"])
        add2 = nt.nodes.new("ShaderNodeAddShader"); L(add.outputs[0], add2.inputs[0]); L(em2.outputs[0], add2.inputs[1]); L(add2.outputs[0], out.inputs["Volume"])
    v.materials.append(m); ST["object"] = o; o.hide_render = bool(clay)
    if os.path.exists(os.path.join(folder, "debris.json")): litter(sc, folder)
    print("fx: liftoff volume, frames", first, "to", ST["last"], "look", LOOK, flush=True)


def litter(sc, folder):
    """The loose bits as one mesh of small quads; a handler puts every bit where its file says at each frame."""
    import json
    D = json.load(open(os.path.join(folder, "debris.json"))); n = D["count"]; B = D["bits"]
    # (first test: every paper scrap shown, pale: the road looked strewn with confetti.  One scrap in four is kept, smaller and darker.)
    keep = np.array([(not b["paper"]) or i % 4 == 0 for i, b in enumerate(B)]); sc_ = np.where(keep, np.array([.7 if b["paper"] else 1.0 for b in B]), 0.0)
    w = np.array([b["size"][0] for b in B]) / 2 * sc_; l = np.array([b["size"][1] for b in B]) / 2 * sc_; yaw = np.array([b["yaw"] for b in B]); ax = np.array([b["axis"] for b in B])
    c, s = np.cos(yaw), np.sin(yaw); corners = np.zeros((n, 4, 3), np.float32)                  # lying flat, turned by its heading
    for j, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        corners[:, j, 0] = sx * w * c - sy * l * s; corners[:, j, 1] = sx * w * s + sy * l * c
    k = np.stack([np.cos(ax), np.sin(ax), np.zeros(n)], 1).astype(np.float32)                   # the level axis it tumbles about
    me = bpy.data.meshes.new("litter"); me.from_pydata(np.zeros((n * 4, 3)).tolist(), [], [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(n)])
    for name, col, rough in (("litter_paper", (.2, .19, .16), .7), ("litter_grit", (.05, .05, .045), .9)):
        m = bpy.data.materials.new(name); m.use_nodes = True; b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; me.materials.append(m)
    me.polygons.foreach_set("material_index", [0 if b["paper"] else 1 for b in B]); me.update()
    o = bpy.data.objects.new("litter", me); sc.collection.objects.link(o)
    try: o.cycles.use_motion_blur = False              # the mesh is rebuilt per frame, so it has no in-between
    except Exception: pass

    def place(scene, *args):
        f = max(D["first"], min(D["last"], scene.frame_current)); p = os.path.join(folder, f"debris.{f:04d}.bin")
        if not os.path.exists(p): return
        a = np.fromfile(p, np.float32).reshape(-1, 4); pos, ang = a[:, None, :3], a[:, 3][:, None, None]
        kk = k[:, None, :]; v = corners; co = v * np.cos(ang) + np.cross(kk, v) * np.sin(ang) + kk * (kk * v).sum(-1, keepdims=True) * (1 - np.cos(ang))
        me.vertices.foreach_set("co", (pos + co).astype(np.float32).reshape(-1)); me.update()
    bpy.app.handlers.frame_change_post.append(place); place(sc); ST["litter"] = o
    print("fx: litter,", n, "bits", flush=True)


def passes(sc, cy, frames, path, spp):
    """<frame>_z.exr: distance along the view to the nearest surface (0 where there is none)."""
    m = bpy.data.materials.new("depth"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); c = nt.nodes.new("ShaderNodeCameraData")
    nt.links.new(c.outputs["View Z Depth"], e.inputs["Strength"]); nt.links.new(e.outputs[0], out.inputs["Surface"])
    vl = bpy.context.view_layer; cam = sc.camera.data
    def is_volume(o):
        if o.type == "VOLUME": return True
        return any(s.material and s.material.use_nodes and any(n.bl_idname == "ShaderNodeOutputMaterial" and n.inputs["Volume"].links for n in s.material.node_tree.nodes) for s in o.material_slots)
    hid = [(o, o.hide_render) for o in sc.objects if is_volume(o) or o.type == "LIGHT"]
    keep = (sc.world, cy.samples, cy.use_denoising, cam.dof.use_dof, sc.render.use_motion_blur, vl.material_override)
    dark = bpy.data.worlds.new("dark_z"); dark.use_nodes = True; dark.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    sc.world = dark; cy.samples = 4; cy.use_denoising = False; cam.dof.use_dof = False; sc.render.use_motion_blur = False; vl.material_override = m
    for o, _ in hid: o.hide_render = True
    for f in frames:
        sc.frame_set(f); sc.render.filepath = path(f, "_z.exr"); bpy.ops.render.render(write_still=True)
    sc.world, cy.samples, cy.use_denoising, cam.dof.use_dof, sc.render.use_motion_blur, vl.material_override = keep
    for o, h in hid: o.hide_render = h


def _pixels(p):
    img = bpy.data.images.load(p); w, h = img.size; a = np.empty(w * h * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img); return a.reshape(h, w, 4)


def _blur(a, r):
    """Gaussian blur of a 2D array, radius r pixels (separable, by FFT-free convolution with a short kernel)."""
    if r <= .3: return a
    n = int(r * 3) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / r) ** 2); k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 0, a); return np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 1, a)


def heat_sum(sc, f, w, h, depth):
    """The heat grid of frame f summed along each pixel's line of sight, in front of the nearest surface."""
    import openvdb
    p = os.path.join(ST["folder"], f"liftoff.{f:04d}.vdb"); out = np.zeros((h, w), np.float32)
    if not os.path.exists(p): return out
    try: g = openvdb.read(p, "temperature")
    except Exception as e: print("fx: no heat in", p, e); return out
    if g.activeVoxelCount() == 0: return out
    lo, hi = g.evalActiveVoxelBoundingBox(); dim = [hi[i] - lo[i] + 1 for i in range(3)]; a = np.zeros(dim, np.float32); g.copyToArray(a, ijk=lo)
    idx = np.argwhere(a > .03); T = a[idx[:, 0], idx[:, 1], idx[:, 2]]; vs = g.transform.voxelSize()[0]
    o = np.array(g.transform.indexToWorld((0, 0, 0))); ph = o + (idx + np.array(lo)) * vs                 # Houdini's axes
    pb = np.stack([ph[:, 0], -ph[:, 2], ph[:, 1], np.ones(len(ph))], 1)                                 # Blender's world
    cam = sc.camera; view = np.array(cam.matrix_world.inverted()); pc = pb @ view.T; z = -pc[:, 2]; ok = z > .2
    fpx = cam.data.lens / cam.data.sensor_height * h
    x = w / 2 + fpx * pc[:, 0] / np.maximum(z, .2); y = h / 2 + fpx * pc[:, 1] / np.maximum(z, .2)
    xi, yi = np.round(x).astype(int), np.round(y).astype(int); ok &= (xi >= 0) & (xi < w) & (yi >= 0) & (yi < h)
    xi, yi, z, T = xi[ok], yi[ok], z[ok], T[ok]
    d = depth[yi, xi]; front = (d <= 0) | (z < d - .05)
    xi, yi, z, T = xi[front], yi[front], z[front], T[front]
    np.add.at(out, (yi, xi), T * vs ** 3 * (fpx / z) ** 2)          # heat times metres of path, per pixel
    return _blur(out, max(1.0, .5 * vs * fpx / max(1.0, float(np.median(z))) if len(z) else 1.0))


def distort(path, f):
    """Write <frame>_fx.exr: the frame with heat shimmer.  Returns its path (or the frame's own, if there is no heat)."""
    src = path(f, ".exr"); sc = bpy.context.scene
    if f < ST["first"] or f > ST["last"] or LOOK["shimmer"] <= 0: return src
    sc.frame_set(f); pic = _pixels(src); h, w = pic.shape[:2]; depth = _pixels(path(f, "_z.exr"))[..., 0] if os.path.exists(path(f, "_z.exr")) else np.zeros((h, w), np.float32)
    m = heat_sum(sc, f, w, h, depth)
    if m.max() <= 1e-5: return src
    s = h / 1080.0 * LOOK["shimmer"]; gy, gx = np.gradient(m)
    # the gradient term: 0.02 of heat-metres per pixel is a steep edge in the simulation; soft-limited to SHIMMER_PX
    k = SHIMMER_PX * s / .02 / (1080.0 / h); dx, dy = gx * k, gy * k; mag = np.sqrt(dx * dx + dy * dy) + 1e-6; lim = SHIMMER_PX * s * np.tanh(mag / (SHIMMER_PX * s)) / mag; dx *= lim; dy *= lim
    # the ripple: fine noise that rises 5 px a frame, in proportion to how much heat is in the line of sight
    if "noise" not in ST or ST["noise"].shape[1] != w:
        r = np.random.RandomState(11); n = r.normal(size=(2, h * 3, w)).astype(np.float32); ST["noise"] = np.stack([_blur(n[0], RIPPLE_SIZE * h / 1080), _blur(n[1], RIPPLE_SIZE * h / 1080)]); ST["noise"] /= ST["noise"].std()
    N = ST["noise"]; off = int(f * 5 * h / 1080) % (2 * h); amt = np.tanh(m / .15) * RIPPLE_PX * s
    dx += N[0][off:off + h] * amt; dy += N[1][off:off + h] * amt
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32); sx = np.clip(xx + dx, 0, w - 1.001); sy = np.clip(yy + dy, 0, h - 1.001)
    x0, y0 = sx.astype(int), sy.astype(int); fx_, fy_ = (sx - x0)[..., None], (sy - y0)[..., None]
    res = pic[y0, x0] * (1 - fx_) * (1 - fy_) + pic[y0, x0 + 1] * fx_ * (1 - fy_) + pic[y0 + 1, x0] * (1 - fx_) * fy_ + pic[y0 + 1, x0 + 1] * fx_ * fy_
    out = path(f, "_fx.exr"); img = bpy.data.images.new("fx_out", w, h, alpha=False, float_buffer=True); img.pixels.foreach_set(res.astype(np.float32).reshape(-1))
    img.filepath_raw = out; img.file_format = "OPEN_EXR"; img.save(); bpy.data.images.remove(img)
    print("fx: frame %d heat max %.3f, shift max %.1f px" % (f, float(m.max()), float(np.sqrt(dx * dx + dy * dy).max())), flush=True)
    return out
