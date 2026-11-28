# build_field.py: the field of panels with its tower, spinner/refs/ref_11.jpg.   blender -b --factory-startup --python build_field.py
# Writes field.blend (geometry and materials; render_set.py adds the spinner, sky, haze and camera).
#
# Axes: the camera of the frame is at the origin, 200 m up, looking along +Y and 8.8 degrees down; +X right, +Z up.
# From the frame (vertical field of view assumed 20 degrees): the horizon is 120 px from the top, the tower's foot
# 4.4 degrees below the horizon and its height 3.6 degrees, so with the camera at 200 m the tower is 2.6 km off and
# about 163 m tall.  The camera height is a guess; everything scales with it.  Panels near the tower are about
# 6 px wide, about 3 m; they are built 4.5 x 3 m.
#
# Part list
#   ground     rolling dusty ground, 12 x 16 km
#   panels     rings of mirrors about the tower from 80 m to 1.7 km, each turned to throw the low sun at the tower's
#              head (the bisector of sun and tower), with rings and spokes left empty as tracks
#   tower      a slim tapered column in ringed lengths on a flared foot, fires at its foot
#   far tower  the thin one on the horizon at the top left of the frame, 9 km off
import bpy, sys, os, math, random, json, time
import numpy as np
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import envkit as K
from envkit import Part

T0 = time.time(); K.reset(); sc = bpy.context.scene
C = {n: K.collection(n) for n in ("ground", "panels", "tower")}
# the ground: near black and dull (in the frame the ground is much darker than a first reading had it), a little
# lighter and smoother in patches so the low light still finds the land's shape
m, nt, out = K._nt("dust"); N = K.NT(nt); geo = N.n("ShaderNodeNewGeometry")
n1 = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=.004, Detail=6.0, Roughness=.65)
n2 = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=.06, Detail=5.0, Roughness=.7)
b = N.n("ShaderNodeBsdfPrincipled", Roughness=N.ramp(N.math("ADD", N.math("MULTIPLY", n1, .6), N.math("MULTIPLY", n2, .4)), [(.35, .7), (.65, .95)]),
        Normal=N.n("ShaderNodeBump", Height=n2, Strength=.6, Distance=2.0))
b.inputs["Specular IOR Level"].default_value = .1            # dull: with any sheen the whole plain mirrors the red horizon
nt.links.new(N.mix(n1, (.012, .008, .006), (.045, .024, .015)).outputs[2], b.inputs["Base Color"]); nt.links.new(b.outputs[0], out.inputs[0])
K.surface("tower", (.02, .018, .016), .9, metal=0, grime=.6, rust=.2, scale=.08, splash=0)
m, nt, out = K._nt("mirror"); N = K.NT(nt)
oi = N.n("ShaderNodeObjectInfo"); geo = N.n("ShaderNodeNewGeometry")
dirt = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=.02, Detail=4.0, Roughness=.6)
b = N.n("ShaderNodeBsdfPrincipled", Metallic=1.0, Roughness=N.ramp(dirt, [(.35, .06), (.7, .35)]))
# about one panel in three is clean enough to show the sky; the rest are dull with dust (all of them bright made a white carpet)
pick = N.n("ShaderNodeTexNoise", Vector=(geo, "Position"), Scale=.21, Detail=0.0)
nt.links.new(N.mix(N.ramp(pick, [(.53, 0), (.58, 1)]), (.035, .035, .04), (.4, .42, .45)).outputs[2], b.inputs["Base Color"])
nt.links.new(b.outputs[0], out.inputs[0])

TX, TY, TH = -113.0, 2620.0, 163.0
SUN = V((math.sin(math.radians(-4)) * math.cos(math.radians(1.5)), math.cos(math.radians(-4)) * math.cos(math.radians(1.5)), math.sin(math.radians(1.5))))


def height(x, y):
    """Rolling land: broad swells, ridges with folds between them (the ridged term), and smaller rises on those."""
    ridge = 1 - np.abs(2 * K.fbm(x / 1100, y / 1100, 4, 11) - 1)
    return (K.fbm(x / 1700, y / 1700, 4, 3) - .5) * 120 + (ridge - .6) * 75 + (K.fbm(x / 520, y / 520, 3, 5) - .5) * 60 + (K.fbm(x / 180, y / 180, 3, 8) - .5) * 20


def slope(x, y):
    return np.hypot(height(x + 6, y) - height(x - 6, y), height(x, y + 6) - height(x, y - 6)) / 12


# ground
xs = np.arange(-6000, 6001, 25.0); ys = np.arange(-1500, 14501, 25.0); X, Y = np.meshgrid(xs, ys); Z = height(X, Y)
Z -= Z[np.argmin(abs(ys - TY)), np.argmin(abs(xs - TX))]          # the tower's foot is at z = 0
n, mm = X.shape; idx = np.arange(n * mm).reshape(n, mm)
me = bpy.data.meshes.new("ground"); me.from_pydata(np.stack([X, Y, Z], -1).reshape(-1, 3).tolist(), [], np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4).tolist())
me.materials.append(K.MATS["dust"]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); K.obj(me, C["ground"])
z0 = float(height(np.array([TX]), np.array([TY]))[0])
# the same land on a coarse grid from 14 km to 60 km, so the fine mesh's far edge is not a step against the flat beyond
xs2 = np.arange(-26000, 26001, 200.0); ys2 = np.arange(14000, 60001, 200.0); X2, Y2 = np.meshgrid(xs2, ys2); Z2 = height(X2, Y2) - float(height(np.array([TX]), np.array([TY]))[0])
fall = np.clip((60000 - Y2) / 15000, 0, 1) * np.clip((26000 - np.abs(X2)) / 6000, 0, 1); Z2 = Z2 * fall - 30 * (1 - fall) - 3.0       # down to the flat's level at its edges
n2_, m2_ = X2.shape; idx2 = np.arange(n2_ * m2_).reshape(n2_, m2_)
me = bpy.data.meshes.new("ground_mid"); me.from_pydata(np.stack([X2, Y2, Z2], -1).reshape(-1, 3).tolist(), [], np.stack([idx2[:-1, :-1], idx2[:-1, 1:], idx2[1:, 1:], idx2[1:, :-1]], -1).reshape(-1, 4).tolist())
me.materials.append(K.MATS["dust"]); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.update(); K.obj(me, C["ground"])
far = Part("ground_far"); far.quad((-90000, -3000, -30), (90000, -3000, -30), (90000, 90000, -30), (-90000, 90000, -30), "dust"); K.obj(far.mesh(), C["ground"])   # out to the horizon

# panels: rings about the tower
rng = np.random.default_rng(7); cx = []; cy = []
r = 80.0; ring = 0
while r < 1900:                                                   # rings 13 m apart, panels nearly touching along each, so the circles read
    ring += 1
    if rng.uniform() < .12: r += 13.0; continue                   # a ring left out here and there
    nseg = int(2 * math.pi * r / 5.2); a = (np.arange(nseg) + rng.uniform(0, 1)) * 2 * math.pi / nseg; x = TX + np.cos(a) * r; y = TY + np.sin(a) * r
    keep = rng.uniform(0, 1, nseg) > (.1 if r < 1600 else .1 + .85 * (r - 1600) / 300)      # thinning to stragglers from 1.6 km: the near third of the frame is bare.  (The second pass had twelve straight tracks to the tower here; the frame has no straight road.)
    patch = (K.fbm(x / 420, y / 420, 4, 5) > .43) & (slope(x, y) < .2)                                    # the land breaks the rows up: bare ground in patches and on every steep side
    a = a[keep & patch]; cx.append(TX + np.cos(a) * r); cy.append(TY + np.sin(a) * r); r += 13.0
# beyond the tower the rows go on to the horizon in the frame: rings out to 10 km, only inside the camera's view
# (fifth pass: more of the far panels show in the frame; closer rings, further out)
r = 1900.0
while r < 10000:
    nseg = int(2 * math.pi * r / 6.5); a = (np.arange(nseg) + rng.uniform(0, 1)) * 2 * math.pi / nseg; x = TX + np.cos(a) * r; y = TY + np.sin(a) * r
    keep = (y > TY + 300) & (np.abs(np.arctan2(x, y)) < .4) & (rng.uniform(0, 1, nseg) > .15) & (K.fbm(x / 500, y / 500, 3, 6) > .4)
    cx.append(x[keep]); cy.append(y[keep]); r += 17.0 if int(r / 17) % 7 else 60.0
cx = np.concatenate(cx); cy = np.concatenate(cy); cz = height(cx, cy) - z0 + 1.2; P = np.stack([cx, cy, cz], -1)       # low to the ground: no posts to see
# Each panel lies nearly flat, leaning a little one way, no two quite alike.  (The second pass stood them
# up to throw the sun at the tower's head; seen from behind, as the frame sees them, that shows their dark backs.  In
# the frame they are pale glints of the sky.)
t = P.copy(); t[:, 2] = 0; t /= np.linalg.norm(t, axis=1, keepdims=True)
nrm = np.array([0, 0, 1.0]) - t * .4          # leaning towards the frame's camera: their faces show, mirroring the sky overhead.  (They leant away from the tower before, so those beyond it showed their dark side.)
nrm += rng.normal(0, .13, nrm.shape); stow = rng.uniform(0, 1, len(P)) < .1; nrm[stow] = (0, 0, 1) + rng.normal(0, .05, (int(stow.sum()), 3))     # a few lie flat
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
u = np.cross(np.array([0, 0, 1.0]), nrm); u /= np.maximum(np.linalg.norm(u, axis=1, keepdims=True), 1e-6); v = np.cross(nrm, u)
hw, hh = 2.0, 1.3
verts = np.concatenate([P - u * hw - v * hh, P + u * hw - v * hh, P + u * hw + v * hh, P - u * hw + v * hh]); k = len(P)
faces = np.stack([np.arange(k), np.arange(k) + k, np.arange(k) + 2 * k, np.arange(k) + 3 * k], -1)
me = bpy.data.meshes.new("panels"); me.from_pydata(verts.tolist(), [], faces.tolist()); me.materials.append(K.MATS["mirror"]); me.update(); K.obj(me, C["panels"])


def tower(name, h, at):
    """Slim, tapering upward, flared at the foot: in the frame 28 px wide at mid height for 339 px of height (of the
    crop's 1080 by 1920), so about 13.5 m across for 163 m."""
    p = Part(name); s = h / 163.0; prof = [(14 * s, 0), (10 * s, 5 * s), (7.6 * s, 20 * s)]; z = 20 * s; k = 0
    while z < h - 14 * s:
        r0 = (7.6 - 3.0 * z / h) * s; z1 = min(h - 14 * s, z + 17 * s); r1 = (7.6 - 3.0 * z1 / h) * s
        prof += [(r0 * 1.06, z + .5 * s), (r0, z + 2 * s), (r1, z1 - 2 * s), (r1 * 1.06, z1 - .5 * s)]; z = z1; k += 1
    prof += [(4.9 * s, h - 13 * s), (5.5 * s, h - 11 * s), (5.5 * s, h - 2 * s), (4.6 * s, h), (.1, h + 1 * s)]
    p.lathe(prof, "tower", 20)
    return K.obj(p.mesh(), C["tower"], at, name=name)


tower("tower", TH, (TX, TY, 0))
# The far tower: in the frame its foot is on the land's far edge, 8 px under the horizon, 3.2 degrees left of the
# axis, and it stands 0.92 degrees tall.  At 9 km (second pass) its foot was 120 px under the horizon.  A foot at the
# horizon means far off, so tall: 25 km and 400 m here.  Both numbers follow from the assumed camera height.
fz = float(height(np.array([-1390.0]), np.array([25000.0]))[0]) - z0; tower("far_tower", 400.0, (-1390, 25000, fz))
# Light at the tower's foot.  The frame shows no burning thing there, only its light: a glow in the air to the left
# and right of the foot, the lower shaft lit orange, the ground near it warm.  So: lamps with no body (three round
# the foot, close in, and one each side further out), and render_set.py puts a little haze round them to glow in.
for nm, (dx, dy, dz), e in (("foot_light_a", (-24, -20, 2), 2.5e5), ("foot_light_b", (24, -18, 2), 2.5e5), ("foot_light_c", (0, -32, 2), 1.5e5),
                            ("foot_light_l", (-62, -34, 5), 1.6e4), ("foot_light_r", (78, -12, 5), 1.6e4)):
    gz = float(height(np.array([TX + dx]), np.array([TY + dy]))[0]) - z0; side = nm[-1] in "lr"
    l = bpy.data.lights.new(nm, "POINT" if side else "SPOT"); l.energy = e; l.color = (1.0, .4, .08); l.shadow_soft_size = 2
    o = bpy.data.objects.new(nm, l); C["tower"].objects.link(o); o.location = (TX + dx, TY + dy, gz + dz); o.visible_camera = False
    if not side:                                              # aimed up the shaft from the ground, so it is the shaft and the air that are lit, not the ground under the lamp
        l.spot_size = math.radians(70); l.spot_blend = .6; o.rotation_euler = (V((TX, TY, 34.0)) - o.location).to_track_quat("-Z", "Y").to_euler()
info = dict(units="metres", axes="camera at the origin 200 m up, looking +Y", tower=[TX, TY, TH], panels=int(k), panel_size=[4.0, 2.6], stats=K.stats())
json.dump(info, open(os.path.join(HERE, "field_info.json"), "w"), indent=1)
print("GROUND under the camera", round(float(height(np.array([0.0]), np.array([0.0]))[0]) - z0, 1), "under the spinner", round(float(height(np.array([0.0]), np.array([38.0]))[0]) - z0, 1),
      "at 600 m", round(float(height(np.array([0.0]), np.array([600.0]))[0]) - z0, 1), "highest in view", round(float((Z[(np.abs(X) < Y * .25) & (Y > 300) & (Y < 3000)]).max()), 1))
print("FIELD", json.dumps(info["stats"]), "panels", k, f"{time.time() - T0:.0f}s")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "field.blend"), compress=True); print("SAVED field.blend")
