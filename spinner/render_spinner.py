# render_spinner.py: check renders of spinner.blend from the cameras of the references.
#   blender -b spinner.blend --python render_spinner.py -- [clay|color] [view ...] [--res 1240] [--spp 48] [--open 0.8]
# Views: ref1 ref2 ref3 ref4 ref5 (the clay maquette angles), ref6 ref8 (the colour photographs), top, front, rear, under.
import bpy, sys, os, math
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


MODE = "color" if "color" in A else "clay"
RES = opt("--res", 1240); SPP = opt("--spp", 48); OPEN = opt("--open", 0.0)
OUT = opt("--out", os.path.join(HERE, "renders"))
# name: azimuth (0 = from the front, 90 = from the car's left), elevation, lens mm, aspect, target, distance scale
VIEWS = {
    "ref1": (40, 17, 60, 2481 / 1232, (0, 0, .75), 1.0),
    "ref2": (118, 6, 70, 2481 / 1232, (0, 0, .75), 1.0),
    "ref3": (-150, 22, 60, 2481 / 1232, (0, 0, .75), 1.0),
    "ref4": (-31, 24, 55, 2481 / 1232, (0, 0, .75), 1.0),
    "ref5": (-90, 7, 120, 2481 / 1232, (0, 0, .75), 1.0),
    "ref6": (-112, 6, 50, 1635 / 920, (0, 0, .9), 1.0),
    "ref8": (-28, 5, 60, 1989 / 1119, (0, 0, .9), 1.0),
    "top": (0, 89.9, 120, 1.6, (0, 0, .75), 1.0),
    "front": (0, 2, 120, 1.6, (0, 0, .75), 1.0),
    "rear": (180, 2, 120, 1.6, (0, 0, .75), 1.0),
    "under": (140, -35, 70, 1.6, (0, 0, .75), 1.0),
    # close-ups; targets are in build axes (x forward, y left) and turned below
    "pod": (62, 8, 70, 1.6, (1.95, .9, .45), .34),
    "podin": (-40, 20, 70, 1.6, (1.9, .2, .5), .34),
    "prop": (-30, 7, 26, 1.6, (1.45, -.05, .78), .62),         # the angle of refs/ref_13.jpg (the full-size prop from the front)
    "film": (-14, 3, 85, 1.6, (1.0, 0, .6), 1.0),             # the angle of refs/ref_9.jpg (film frame, from the front)
    "engine": (8, 14, 70, 1.6, (1.6, 0, .62), .30),
    "tail": (172, 24, 70, 1.6, (-2.3, 0, 1.0), .40),
    "gear": (150, 18, 70, 1.6, (-1.15, 0, 1.6), .30),
    "cowl": (20, 40, 70, 1.6, (1.35, 0, 1.0), .34),
    "sill": (88, 2, 70, 1.6, (0.2, 1.0, .45), .36),
    "cabin": (60, 25, 35, 1.6, (0.2, 0.2, .9), .42),
    "seatL": (95, 12, 28, 1.6, (0.1, 0.3, .85), .42),
    "dash": (175, 8, 22, 1.6, (0.75, 0.25, .95), .22),
    "dashR": (150, 10, 24, 1.6, (0.8, 0.0, .95), .26),
    "doorh": (97, 6, 70, 1.6, (-.31, 1.04, .475), .10), "podh": (-28, 22, 70, 1.6, (2.085, .64, .485), .14),      # door release, pod grab handle
}
# cameras inside the cabin: position, target (build axes: x forward, y left, z up), lens mm.  A small lamp under the roof is
# switched on for these, or the cabin is a black hole in the studio.  ref7 wants --open 1 (it looks in past the open door).
INSIDE = {
    "pilot": ((-.40, .50, 1.17), (.75, .42, .88), 17), "ref7": ((-.62, 1.42, 1.15), (.66, .22, .78), 21),
    "passenger": ((-.40, -.48, 1.17), (.75, -.05, .86), 17), "console": ((-.25, .10, 1.12), (.62, .12, .70), 22),
    "monitor": ((.05, .52, 1.10), (.63, .50, .88), 28), "aft": ((.50, .0, 1.05), (-.70, .25, .85), 15),
    "through": ((2.9, 1.1, 1.75), (.55, .30, .95), 60),
    # fittings, close (added for the fittings pass)
    "stickL": ((.22, .60, .78), (.58, .82, .56), 32), "stickR": ((.20, .47, .82), (.58, .235, .56), 32), "sidecon": ((-.28, .34, 1.00), (-.27, .0, .61), 26),
    "quadrant": ((-.02, .30, .92), (.27, .0, .60), 28), "overhead": ((-.30, .40, 1.05), (-.30, .0, 1.46), 20), "doorin": ((.05, .30, .95), (.32, .97, .62), 18),
    "pedals": ((.45, .52, .66), (1.0, .52, .40), 24), "seat": ((.40, -.34, 1.18), (-.28, .46, .74), 22), "seatfit": ((.30, .10, 1.00), (-.20, .22, .58), 30), "dashp": ((-.10, -.45, 1.10), (.87, -.40, .84), 20),
    "switches": ((.42, -.30, 1.02), (.86, -.27, .85), 40), "wheels": ((.25, .52, .98), (.60, .52, .74), 40),
}
want = [a for a in A if a in VIEWS or a in INSIDE] or ["ref1", "ref2", "ref3", "ref4", "ref5"]

sc = bpy.context.scene
sc.render.engine = "CYCLES"
pr = bpy.context.preferences.addons["cycles"].preferences
try:
    pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as e:
    print("gpu off", e)
sc.cycles.samples = SPP; sc.cycles.use_denoising = True
sc.view_settings.view_transform = "Standard" if MODE == "clay" else "AgX"

# world and lights: black studio, one key, soft fill (like the maquette photographs)
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.012, 0.012, 0.012, 1) if MODE == "clay" else (0.05, 0.055, 0.06, 1)
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0


def area(name, loc, size, power, col=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA"); l.size = size; l.energy = power; l.color = col
    o = bpy.data.objects.new(name, l); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (V((0, 0, .7)) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


if "--open" in A:
    for nm, sgn in (("door_L", 1), ("door_R", -1)):
        o = bpy.data.objects.get(nm)
        if o: o.rotation_euler.x = math.radians(75) * OPEN
if "--only" in A:          # render one side's door open only
    pass

if MODE == "clay":
    m = bpy.data.materials.new("clay"); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (.62, .62, .62, 1); b.inputs["Roughness"].default_value = .75
    for o in sc.objects:
        if o.type != "MESH": continue
        if o.name.endswith("glass"): o.hide_render = True; continue
        me = o.data
        gl = [i for i, mm in enumerate(me.materials) if mm and mm.name.endswith("_glass")]
        for i in range(len(me.materials)):
            if i not in gl: me.materials[i] = m
        for i in gl:
            g = me.materials[i]; g.use_nodes = True; nt = g.node_tree; nt.nodes.clear()
            t = nt.nodes.new("ShaderNodeBsdfTransparent"); oo = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(t.outputs[0], oo.inputs[0])

fl = bpy.data.meshes.new("floor"); fl.from_pydata([(-40, -40, 0), (40, -40, 0), (40, 40, 0), (-40, 40, 0)], [], [(0, 1, 2, 3)])
fo = bpy.data.objects.new("floor", fl); sc.collection.objects.link(fo)
fm = bpy.data.materials.new("floor"); fm.use_nodes = True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.01, .01, .01, 1); fl.materials.append(fm)
fo.location.z = -0.35 if MODE == "clay" else 0.0
if MODE == "color":
    fb = fm.node_tree.nodes["Principled BSDF"]; fb.inputs["Base Color"].default_value = (.03, .03, .03, 1); fb.inputs["Roughness"].default_value = .25
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.022, 0.025, 1)

cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
os.makedirs(OUT, exist_ok=True)
for o in [o for o in sc.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
KS = 1.0 if MODE == "clay" else 1.3
key = area("key", (2, -6, 6), 4, 700 * KS); fill = area("fill", (-6, 3, 3), 8, 90 * KS * 1.6); rim = area("rim", (5, 6, 4), 6, 250 * KS)
cab = bpy.data.lights.new("cabin", "POINT"); cab.energy = 0; cab.shadow_soft_size = .12; cab.color = (1, .93, .85)
cabo = bpy.data.objects.new("cabin", cab); sc.collection.objects.link(cabo); cabo.location = (.15, .12, 1.36)
for v in want:
    if v in INSIDE:
        pos, tgt, lens = INSIDE[v]
        pos = V((pos[1], -pos[0], pos[2])); tgt = V((tgt[1], -tgt[0], tgt[2])); d = (pos - tgt).normalized()
        cam.lens = lens; cam.sensor_width = 36; cam.clip_start = .01
        sc.render.resolution_x = RES; sc.render.resolution_y = int(RES / 1.6)
        co.location = pos; co.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        cab.energy = 0 if v == "through" else 14
        side = V((-d.y, d.x, 0)).normalized()
        key.location = tgt + V((1.5, -4, 5)); key.rotation_euler = (tgt - key.location).to_track_quat("-Z", "Y").to_euler()
        fill.location = tgt + V((6, 1, 2)); fill.rotation_euler = (tgt - fill.location).to_track_quat("-Z", "Y").to_euler()
        rim.location = tgt + V((-5, 3, 4)); rim.rotation_euler = (tgt - rim.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"{MODE}_{v}.png")
        bpy.ops.render.render(write_still=True)
        print("WROTE", sc.render.filepath, flush=True)
        continue
    cab.energy = 0; cam.clip_start = .1
    az, el, lens, asp, tgt, ds = VIEWS[v]
    a, e = math.radians(az), math.radians(el)
    # car faces -Y, its left is +X
    d = V((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)))
    cam.lens = lens; cam.sensor_width = 36
    sc.render.resolution_x = RES; sc.render.resolution_y = int(RES / asp)
    dist = 5.6 / (2 * math.tan(math.atan(18 / lens))) * 1.08 * ds
    tgt = (tgt[1], -tgt[0], tgt[2])
    co.location = V(tgt) + d * dist
    co.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    # key light follows the camera, up and to its left, as in the photographs
    side = V((-d.y, d.x, 0)).normalized()
    key.location = V(tgt) + d * 5 + side * -4 + V((0, 0, 6)); key.rotation_euler = (V(tgt) - key.location).to_track_quat("-Z", "Y").to_euler()
    fill.location = V(tgt) + d * 4 + side * 6 + V((0, 0, 1.5)); fill.rotation_euler = (V(tgt) - fill.location).to_track_quat("-Z", "Y").to_euler()
    rim.location = V(tgt) - d * 5 + V((0, 0, 5)); rim.rotation_euler = (V(tgt) - rim.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(OUT, f"{MODE}_{v}.png")
    bpy.ops.render.render(write_still=True)
    print("WROTE", sc.render.filepath, flush=True)
