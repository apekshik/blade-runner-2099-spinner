# liftoff_stage.py: the making-of's studio views of the street lift-off shot (two cars start up, lift, hang, fly past).
#   blender -b street.blend --python bts/liftoff_stage.py -- <mode> [--frames a:b[:step]] [--out dir] [--spinner file]
#           [--fx <folder of liftoff.####.vdb>] [--solid] [--scale 100] [--spp 64]
# It sets the shot up exactly as the shot's own script does (it runs environments/render_set.py with --norender:
# the street, the two linked cars, anim.py's motion, the handheld camera), then takes the street's walls away and
# puts what is left in the making-of's studio: black world, a glossy floor pool, three suns.  Nothing of the shot's
# scripts is edited.  Modes (each a camera plan and a map from the making-of's time to the shot's time):
#   move    the move seen from outside: opens tight on the figure standing where the shot's camera is held, pulls
#           back to the two cars and follows them up, along their paths (drawn as lines) and past the figure
#   belly   the near car hanging at 4.5 m, seen from the road under it: the four lift openings, outlined
#   sim     the simulation's parts from one outside view, one layer a run (--layer):
#             points  the source points the solver is fed: under the openings, the exhaust below them, the road
#             gas     the jets alone (the volume files' flame and heat, no smoke)
#             smoke   the smoke alone (the volume files' density), in the studio's light
#             all     jets, smoke and the loose bits together, on until the cars have flown over the view
#   litter  the loose bits alone, close to the road, shown brighter than the shot has them
# --solid renders through Blender's solid-view engine (Workbench) for a look at the layout on this machine; without
# it Cycles renders (the farm).  Frames are written as <out>/f_####.png, numbered in the making-of's own frames.
# On the farm every file sits in one folder; here the shot's scripts are one folder up.
import bpy, sys, os, math, runpy, tempfile, time
import numpy as np
from mathutils import Vector as V, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
MODE = A[0] if A else "move"


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


def find(*names):
    for n in names:
        for base in (HERE, os.path.join(HERE, ".."), os.path.join(HERE, "src"), os.path.join(HERE, "..", "farm_bundle")):
            p = os.path.abspath(os.path.join(base, n))
            if os.path.exists(p): return p
    raise SystemExit("liftoff_stage: cannot find " + " or ".join(names))


OUT = os.path.abspath(opt("--out", os.path.join(HERE, "liftoff", "frames_" + MODE)))
SPINNER = os.path.abspath(opt("--spinner", "")) if "--spinner" in A else find("spinner_baked.blend")
FX = os.path.abspath(opt("--fx", "")) if "--fx" in A else ""
LAYER = opt("--layer", "all"); SOLID = "--solid" in A; SCALE = opt("--scale", 100); SPP = opt("--spp", 64)
FPS = 24; R = math.radians


def sstep(x):
    x = max(0.0, min(1.0, x)); return x * x * x * (x * (6 * x - 15) + 10)


def lerp(a, b, u):
    return a + (b - a) * u


def ramp(x, xs, ys):
    """Piecewise linear."""
    if x <= xs[0]: return ys[0]
    for i in range(1, len(xs)):
        if x <= xs[i]: return lerp(ys[i - 1], ys[i], (x - xs[i - 1]) / (xs[i] - xs[i - 1]))
    return ys[-1]


# ------------------------------------------------------------------ the shot, as its own script sets it up
t_start = time.time()
argv = sys.argv[:]
sys.argv = argv[:argv.index("--") + 1] + ["street", "wide", "--frames", "1:1", "--norender", "--out", tempfile.gettempdir(), "--spinner", SPINNER]
try: runpy.run_path(find("render_set.py"), run_name="render_set")
except SystemExit: pass
sys.argv = argv
import anim                                     # render_set.py has put its folder on the path
sc = bpy.context.scene; cy = sc.cycles
shot_cam = sc.camera; near = sc.objects["spinner_near"]; far = sc.objects["spinner_far"]; NSHOT = sc.frame_end

# the street's walls, far end, cables and dressing go; the road and the sidewalks stay
for lc in bpy.context.view_layer.layer_collection.children:
    if lc.name in ("left", "right", "far", "cables", "dressing"): lc.exclude = True
for name in ("haze", "sun"):
    if name in sc.objects: bpy.data.objects.remove(sc.objects[name])
bpy.context.view_layer.material_override = None
bpy.context.view_layer.update(); print("stage: kept", sorted(o.name for o in sc.objects if o.visible_get()), flush=True)

# where the cars are at every frame of the shot (read off the baked motion)
TRACK = {"near": [], "far": []}
for f in range(0, NSHOT + 2):
    sc.frame_set(f); TRACK["near"].append(near.matrix_world.translation.copy()); TRACK["far"].append(far.matrix_world.translation.copy())


def car_at(which, t):
    """A car's place t seconds into the shot."""
    x = max(0.0, min(NSHOT + .999, t * FPS + 1)); i = int(x); u = x - i; tr = TRACK[which]
    return tr[i].lerp(tr[min(i + 1, len(tr) - 1)], u)


def ground(x, y):
    """Height of whatever is under (x, y): road or sidewalk."""
    dg = bpy.context.evaluated_depsgraph_get(); hit, loc, *_ = sc.ray_cast(dg, V((x, y, 3.0)), V((0, 0, -1)))
    return loc.z if hit else 0.0


# ------------------------------------------------------------------ the studio (as in bts/studio.py)
def studio(spp=64, key=(-0.62, -0.50, 0.60), rim=(0.50, 0.62, 0.60), fill=(0.60, -0.55, 0.58), energy=(5.0, 4.5, 0.9)):
    sc.render.engine = "CYCLES"; cy.samples = spp; cy.use_denoising = True; cy.max_bounces = 5; cy.sample_clamp_indirect = 6.0
    cy.volume_bounces = 1; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .01
    sc.render.resolution_x, sc.render.resolution_y = 1920, 1080; sc.render.resolution_percentage = SCALE; sc.render.fps = FPS
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_depth = "8"; sc.render.use_persistent_data = True; sc.render.use_motion_blur = False
    sc.render.film_transparent = False; sc.render.use_compositing = False
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = 0.0; sc.view_settings.gamma = 1.0
    w = bpy.data.worlds.new("studio"); w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs["Color"].default_value = (0, 0, 0, 1); w.color = (0, 0, 0); sc.world = w
    s = 4000.0; me = bpy.data.meshes.new("floor"); me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    fl = bpy.data.objects.new("floor", me); fl.location.z = -.03; fl.color = (.03, .045, .055, 1)
    m = bpy.data.materials.new("floor"); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry"); ln = nt.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; ctr = nt.nodes.new("ShaderNodeVectorMath"); ctr.operation = "SUBTRACT"
    nt.links.new(geo.outputs["Position"], ctr.inputs[0]); nt.links.new(ctr.outputs[0], ln.inputs[0])
    mr = nt.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHERSTEP"; mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1.0, 0.0
    nt.links.new(ln.outputs["Value"], mr.inputs["Value"])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.inputs["A"].default_value = (0, 0, 0, 1); mix.inputs["B"].default_value = (0.05, 0.075, 0.085, 1)
    nt.links.new(mr.outputs["Result"], mix.inputs["Factor"]); nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.16; b.inputs["Specular IOR Level"].default_value = 0.7
    blk = nt.nodes.new("ShaderNodeBsdfDiffuse"); blk.inputs["Color"].default_value = (0, 0, 0, 1); ms = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(mr.outputs["Result"], ms.inputs[0]); nt.links.new(blk.outputs[0], ms.inputs[1]); nt.links.new(b.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], nt.nodes["Material Output"].inputs["Surface"]); me.materials.append(m); sc.collection.objects.link(fl)

    def sun(name, d, e, color, angle):
        l = bpy.data.lights.new(name, "SUN"); l.energy, l.color, l.angle = e, color, R(angle)
        o = bpy.data.objects.new(name, l); o.rotation_euler = V(d).to_track_quat("Z", "Y").to_euler(); sc.collection.objects.link(o)
    sun("key", key, energy[0], (1.0, 0.84, 0.68), 6.0); sun("rim", rim, energy[1], (0.60, 0.80, 1.0), 6.0); sun("fill", fill, energy[2], (0.85, 0.90, 1.0), 20.0)
    cam = bpy.data.objects.new("studio_cam", bpy.data.cameras.new("studio_cam")); sc.collection.objects.link(cam); sc.camera = cam
    cam.data.clip_start, cam.data.clip_end = .05, 5000.0; cam.data.dof.use_dof = False
    return cam, mr, ctr


def worker(loc, turn):
    """The scale figure, 1.75 m (bts/src/worker.glb, a generated human figure, not in the repository; any glTF figure will do), feet at
    loc, turned `turn` degrees about the upright from the way it is imported (facing -Y)."""
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=find("worker.glb"))
    new = [o for o in bpy.data.objects if o not in before]; meshes = [o for o in new if o.type == "MESH"]; bpy.context.view_layer.update()
    for o in meshes:
        mw = o.matrix_world.copy(); o.parent = None; o.data.transform(mw); o.matrix_world = Matrix.Identity(4)
    for o in new:
        if o.type != "MESH": bpy.data.objects.remove(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshes: o.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1: bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active; me = ob.data
    co = np.array([v.co[:] for v in me.vertices]); lo, hi = co.min(axis=0), co.max(axis=0); s = 1.75 / (hi[2] - lo[2])
    me.transform(Matrix.Scale(s, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2])))
    for p in me.polygons: p.use_smooth = True
    for m in me.materials:
        b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
        if b: b.inputs["Emission Strength"].default_value = 0.0
    ob.name = "worker"; ob.matrix_world = Matrix.Translation(loc) @ Matrix.Rotation(R(turn), 4, "Z"); ob.color = (.75, .4, .25, 1)
    return ob


def glow(name, colour, strength):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); e.inputs["Color"].default_value = (*colour, 1); e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], out.inputs["Surface"]); m.diffuse_color = (*colour, 1); return m


def line(name, pts, radius, mat, cyclic=False, parent=None):
    """A thin glowing tube through points."""
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = radius; cu.bevel_resolution = 2
    for run in (pts if isinstance(pts[0], (list, tuple)) and not isinstance(pts[0][0], (int, float)) else [pts]):
        sp = cu.splines.new("POLY"); sp.points.add(len(run) - 1); sp.use_cyclic_u = cyclic
        for p, q in zip(sp.points, run): p.co = (*q, 1.0)
    cu.materials.append(mat); o = bpy.data.objects.new(name, cu); o.color = mat.diffuse_color; sc.collection.objects.link(o)
    if parent is not None: o.parent = parent
    return o


cam, POOL, POOL_AT = studio(SPP)
for o in sc.objects:
    if o.name in ("road", "sidewalks"): o.color = (.16, .16, .17, 1)
near.color = far.color = (.6, .58, .55, 1)


# ------------------------------------------------------------------ the volume files and the loose bits
def volumes(layer):
    """The simulation in the scene, with fx.py's own material for the look the shot uses; the layer says what of it shows."""
    import fx
    fx.LOOK = dict(fx.LOOKS["tiers"]); fx.setup("street", sc, FX)
    vol = fx.ST["object"]; nt = vol.data.materials[0].node_tree; lit = fx.ST.get("litter")
    for n in nt.nodes:
        if n.bl_idname == "ShaderNodeVolumeScatter" and layer in ("gas", "litter"): n.inputs["Density"].links[0].from_node.inputs[1].default_value = 0.0
        if n.bl_idname == "ShaderNodeEmission" and layer in ("smoke", "litter"): n.inputs["Strength"].links[0].from_node.inputs[1].default_value = 0.0
    if layer in ("litter",): vol.hide_render = True
    if lit is not None:
        lit.hide_render = layer not in ("all", "litter"); lit.color = (.9, .85, .7, 1)
        if layer == "litter":                       # shown pale and a little self-lit, so the bits can be followed against the dark road
            for m, col in zip(lit.data.materials, ((.85, .8, .65), (.6, .55, .45))):
                b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = .6
    return vol, lit


def source_points(t):
    """The points liftoff/build_liftoff.py feeds the solver at t seconds into the shot, in Blender's axes:
    (places, radii, kinds).  Kinds: 0 the jets (two layers under each opening), 1 the exhaust turning to steam below
    them, 2 the road under each opening, 3 the wash (the road under the whole car).  Same numbers as that script."""
    VOX, STEAM_H = .06, 10.0; sep = VOX * .8; P, Rr, K = [], [], []
    for car, lag in ((near, 0.0), (far, anim.FOLLOW_LAG)):
        power = anim.jet_power(t - lag)
        if power <= 0: continue
        M = car.matrix_world; down = (M.to_3x3() @ V((0, 0, -1))).normalized()
        for (px, py, pz, wx, wy) in anim.PADS:
            hx, hy = wx / 2, wy / 2; nx, ny = max(2, int(2 * hx / sep) + 1), max(2, int(2 * hy / sep) + 1)
            for ix in range(nx):
                for iy in range(ny):
                    for layer in (.05, .05 + sep):
                        P.append(M @ V((px - hx + 2 * hx * ix / (nx - 1), py - hy + 2 * hy * iy / (ny - 1), pz - layer))); Rr.append(sep * 1.1); K.append(0)
            ex, ey = max(2, int((wx + .16) / (sep * 2)) + 1), max(2, int((wy + .16) / (sep * 2)) + 1)
            for ix in range(ex):
                for iy in range(ey):
                    for dz in (.9, 1.2, 1.5):
                        q = M @ V((px - hx - .08 + (wx + .16) * ix / (ex - 1), py - hy - .08 + (wy + .16) * iy / (ey - 1), pz - dz))
                        if q.z > .1: P.append(q); Rr.append(sep * 2.6); K.append(1)
            c = M @ V((px, py, pz)); h = c.z
            if down.z < -.2 and h < STEAM_H:
                g = c + down * (h / -down.z); r = .3 + .25 * h; n = max(2, int(2 * r / sep) + 1)
                for ix in range(n):
                    for iy in range(n):
                        x, y = -r + 2 * r * ix / (n - 1), -r + 2 * r * iy / (n - 1)
                        if x * x + y * y <= r * r: P.append(V((g.x + x, g.y + y, .05))); Rr.append(sep * 1.5); K.append(2)
        c = M @ V((0, 0, anim.PADS[0][2])); h = c.z
        if down.z < -.2 and h < STEAM_H:
            g = c + down * (h / -down.z); Rw = 1.4 + .25 * h; ds = sep * 2.0; n = int(Rw / ds)
            for ix in range(-n, n + 1):
                for iy in range(-n, n + 1):
                    x, y = ix * ds, iy * ds; r = (x * x + y * y) ** .5
                    if r > Rw or r < 1e-3: continue
                    P.append(V((g.x + x, g.y + y, .06))); Rr.append(sep * 3.0); K.append(3)
    return P, Rr, K


def points_object():
    me = bpy.data.meshes.new("source_points"); o = bpy.data.objects.new("source_points", me); sc.collection.objects.link(o); o.color = (.3, .8, 1.0, 1)
    m = bpy.data.materials.new("source_points"); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); m.diffuse_color = (.3, .8, 1.0, 1)
    out = nt.nodes.new("ShaderNodeOutputMaterial"); e = nt.nodes.new("ShaderNodeEmission"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = "kind"
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"; els = cr.color_ramp.elements
    cols = ((0.0, (.45, .2, 1.0)), (.2, (1.0, 1.0, 1.0)), (.45, (.2, .75, 1.0)), (.7, (.1, .5, .6)))        # jets violet, exhaust white, road under the openings blue, the wash dimmer
    while len(els) < len(cols): els.new(.5)
    for el, (pos, col) in zip(els, cols): el.position = pos; el.color = (*col, 1)
    dv = nt.nodes.new("ShaderNodeMath"); dv.operation = "DIVIDE"; dv.inputs[1].default_value = 4.0; nt.links.new(at.outputs["Fac"], dv.inputs[0]); nt.links.new(dv.outputs[0], cr.inputs["Fac"])
    nt.links.new(cr.outputs["Color"], e.inputs["Color"]); e.inputs["Strength"].default_value = 2.2; nt.links.new(e.outputs[0], out.inputs["Surface"])
    ng = bpy.data.node_groups.new("source_points", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, L = ng.nodes, ng.links; gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput"); m2p = N.new("GeometryNodeMeshToPoints")
    na = N.new("GeometryNodeInputNamedAttribute"); na.data_type = "FLOAT"; na.inputs["Name"].default_value = "rad"; sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = m
    L.new(gi.outputs[0], m2p.inputs["Mesh"]); L.new(na.outputs["Attribute"], m2p.inputs["Radius"]); L.new(m2p.outputs["Points"], sm.inputs["Geometry"]); L.new(sm.outputs[0], go.inputs[0])
    md = o.modifiers.new("points", "NODES"); md.node_group = ng
    return o


def set_points(o, t):
    P, Rr, K = source_points(t); me = o.data; me.clear_geometry()
    if not P: me.update(); return 0
    me.vertices.add(len(P)); me.vertices.foreach_set("co", np.array([p[:] for p in P], np.float32).reshape(-1))
    for name, arr in (("rad", np.array(Rr, np.float32) * .2), ("kind", np.array(K, np.float32) + .5)):      # drawn at a fifth of the solver's radius, so they read as points and not as a sheet
        a = me.attributes.get(name) or me.attributes.new(name, "FLOAT", "POINT"); a.data.foreach_set("value", arr)
    me.update(); return len(P)


# ------------------------------------------------------------------ the modes
def look(eye, at, lens, pool_at, pool_r):
    cam.location = eye; cam.rotation_euler = (V(at) - V(eye)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = lens
    POOL_AT.inputs[1].default_value = (pool_at[0], pool_at[1], -.03); POOL.inputs["From Min"].default_value = pool_r * .65; POOL.inputs["From Max"].default_value = pool_r * 2.6


def away(az, el):
    """Unit vector from the subject towards the camera: az degrees round from the -Y side towards +X, el degrees up."""
    return V((math.cos(R(el)) * math.sin(R(az)), -math.cos(R(el)) * math.cos(R(az)), math.sin(R(el))))


def smooth(arr, sigma):
    k = np.exp(-.5 * (np.arange(-3 * sigma, 3 * sigma + 1) / sigma) ** 2); k /= k.sum(); a = np.asarray(arr, float)
    pad = np.concatenate([np.repeat(a[:1], 3 * sigma, 0), a, np.repeat(a[-1:], 3 * sigma, 0)])
    return np.stack([np.convolve(pad[:, j], k, "valid") for j in range(a.shape[1])], 1)


CAMPOS = V(shot_cam.location)                      # where the shot's camera is held
before_frame = lambda i, t: None
if MODE == "move":
    TOTAL = 252
    shot_time = lambda s: ramp(s, (0.0, 1.5, 4.0, 10.5), (0.0, .4, 2.6, 18.0))
    fig = V((CAMPOS.x, CAMPOS.y - .42, ground(CAMPOS.x, CAMPOS.y - .42))); worker(fig, 200.0); head = fig + V((0, 0, 1.6))
    # the shot's camera, as a small box with its field of view, moving as the shot's camera moves
    gm = glow("camera_lines", (1.0, .95, .85), 1.6); L_ = 3.2; hh = L_ * shot_cam.data.sensor_height / 2 / shot_cam.data.lens; hw = hh * 16 / 9
    corners = [(-hw, -hh, -L_), (hw, -hh, -L_), (hw, hh, -L_), (-hw, hh, -L_)]
    line("camera_view", [[(0, 0, 0), c] for c in corners] + [corners + [corners[0]]], .006, gm, parent=shot_cam)
    bm = bpy.data.meshes.new("camera_box"); s_ = (.09, .07, .13); bm.from_pydata([(sx * s_[0], sy * s_[1], sz * s_[2] + .1) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)], [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    bo = bpy.data.objects.new("camera_box", bm); bo.parent = shot_cam; bo.color = (.1, .1, .1, 1); sc.collection.objects.link(bo)
    m_ = bpy.data.materials.new("camera_box"); m_.use_nodes = True; m_.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.03, .03, .03, 1); bm.materials.append(m_)
    # the cars' paths
    for which, col in (("near", (1.0, .42, .08)), ("far", (.25, .6, 1.0))):
        line("path_" + which, [tuple(p + V((0, 0, .75))) for p in TRACK[which][1:NSHOT + 1:2]], .05, glow("path_" + which, col, 2.2))
    # the framing: the figure, the camera and both cars (a car is let go once it is 14 m past the figure)
    ctr, rad = [], []
    for i in range(TOTAL + 1):
        t = shot_time(i / FPS); pts = [head, CAMPOS]
        for which in ("near", "far"):
            p = car_at(which, t) + V((0, 0, .8))
            if p.y < fig.y - 14.0: p = V((p.x, fig.y - 14.0, max(2.0, p.z * .5)))
            pts.append(p)
        a = np.array([p[:] for p in pts]); lo, hi = a.min(0), a.max(0); ctr.append((lo + hi) / 2); rad.append([np.linalg.norm(hi - lo) / 2 + 1.6])
    ctr = smooth(ctr, 9); rad = smooth(rad, 9)[:, 0]

    def plan(i):
        s = i / FPS; u = sstep((s - 1.2) / 3.0)                         # tight on the figure, then out to the whole move
        tight = (head + CAMPOS) / 2 + V((0, .25, .05)); c = tight.lerp(V(ctr[i]), u); r = max(math.exp(lerp(math.log(1.45), math.log(rad[i]), u)), (c - tight).length + 1.45)      # the figure never leaves the frame
        az = lerp(122.0, 76.0, sstep((s - 1.0) / 4.0)) - 8.0 * sstep((s - 5.0) / 5.5); el = lerp(6.0, 12.0, u)
        look(c + away(az, el) * (r * 2.1), c, 35.0, (c.x, c.y), max(3.0, r * .9))
elif MODE == "belly":
    TOTAL = 144
    shot_time = lambda s: 8.5 + .14 * s                                # the near car hanging at 4.5 m
    c0 = car_at("near", 8.9); fig = V((c0.x + 1.75, c0.y - .7, 0.0)); fig.z = ground(fig.x, fig.y); worker(fig, -5.0); head = fig + V((0, 0, 1.6))
    om = glow("openings", (1.0, .5, .1), 6.0)
    for (px, py, pz, wx, wy) in anim.PADS:
        hx, hy = wx / 2 + .012, wy / 2 + .012
        line("opening", [(px - hx, py - hy, pz - .012), (px + hx, py - hy, pz - .012), (px + hx, py + hy, pz - .012), (px - hx, py + hy, pz - .012)], .007, om, cyclic=True, parent=near)
    # light from the road: the studio's suns are above the car and its belly would be black
    al = bpy.data.lights.new("belly_light", "AREA"); al.shape = "RECTANGLE"; al.size, al.size_y = 5.0, 8.0; al.energy = 420.0; al.color = (.85, .92, 1.0)
    ao = bpy.data.objects.new("belly_light", al); ao.location = (c0.x, c0.y, .05); ao.rotation_euler = (math.pi, 0, 0); sc.collection.objects.link(ao)
    ao.visible_camera = False; ao.visible_glossy = False

    def plan(i):
        s = i / FPS; t = shot_time(s); c = car_at("near", t); u = sstep((s - 1.0) / 2.6)
        eye0 = head + away(-25.0, 4.0) * 3.0; eye1 = V((c.x + 2.5 + .5 * sstep((s - 3.4) / 2.6), c.y - 3.9 + 1.2 * sstep((s - 3.4) / 2.6), .42))
        at = head.lerp(c + V((0, 0, .15)), u); look(eye0.lerp(eye1, u), at, lerp(35.0, 21.0, u), (c.x, c.y), 9.0)
elif MODE in ("sim", "litter"):
    SPEED = 1.85; T0 = anim.T_JETS                                     # the making-of's seconds run 1.85 times the shot's, from the jets coming on
    TOTAL = 132 if (MODE == "sim" and LAYER == "all") else 72
    if MODE == "litter": SPEED, T0, TOTAL, LAYER = 1.6, 3.0, 60, "litter"
    shot_time = lambda s: T0 + s * SPEED
    n0, f0 = car_at("near", 0.0), car_at("far", 0.0)
    fig = V((-5.3, n0.y - 1.2, 0.0)); fig.z = ground(fig.x, fig.y); worker(fig, 250.0)
    pts_ob = points_object() if LAYER == "points" else None
    if FX and LAYER != "points": volumes(LAYER)
    if pts_ob is not None: before_frame = lambda i, t: set_points(pts_ob, t)

    def plan(i):
        s = i / FPS; t = shot_time(s)
        if MODE == "litter":
            look(V((n0.x + 5.4, n0.y - 6.2, .55)), V((n0.x + .2, n0.y + 1.5, .5 + .25 * (car_at("near", t).z - n0.z))), 38.0, (n0.x, n0.y), 9.0); return
        a, b = car_at("near", t), car_at("far", t); mid = (a + b) / 2; go = sstep((t - 9.6) / 3.0)      # once they fly, the view lets them come over it
        c = V((lerp(mid.x, (n0.x + f0.x) / 2, go), lerp(mid.y, (n0.y + f0.y) / 2 - 6.0, go), 1.0 + .5 * (mid.z - (n0.z + f0.z) / 2) + 2.0 * go))
        r = 8.8 + .45 * (mid.z - n0.z) + 2.0 * go; az = 34.0 + 2.2 * (t - T0); el = 5.0 - 2.0 * go
        look(c + away(az, el) * (r * 2.45), c, 35.0, ((n0.x + f0.x) / 2, (n0.y + f0.y) / 2), 14.0)
else:
    raise SystemExit("liftoff_stage: no mode " + MODE)

if SOLID:
    sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "OBJECT"; sh.show_cavity = True; sh.show_shadows = False
    sc.display.render_aa = "5"; sc.view_settings.view_transform = "Standard"; sc.view_settings.look = "None"

p = [int(x) for x in opt("--frames", "1:%d" % TOTAL).split(":")]
SEQ = range(p[0], min(TOTAL, p[1] if len(p) > 1 else p[0]) + 1, p[2] if len(p) > 2 else 1)
os.makedirs(OUT, exist_ok=True)
print("stage: %s%s, %d frames of %d, set-up %.0f s" % (MODE, (" " + LAYER) if MODE == "sim" else "", len(SEQ), TOTAL, time.time() - t_start), flush=True)
for i in SEQ:
    t0 = time.time(); t = min(shot_time((i - 1) / FPS), (NSHOT - 1) / FPS); x = t * FPS + 1
    sc.frame_set(int(x), subframe=x - int(x)); before_frame(i, t); plan(i - 1)
    sc.render.filepath = os.path.join(OUT, f"f_{i:04d}.png"); bpy.ops.render.render(write_still=True)
    print("WROTE f_%04d shot %.2f s (%.1f s)" % (i, t, time.time() - t0), flush=True)
