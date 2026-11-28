# build_city.py: the towers at night of spinner/refs/ref_12.jpg.   blender -b --factory-startup --python build_city.py
# Writes city.blend (geometry, materials and the set's own lights; render_set.py adds the spinners, haze and camera).
#
# Axes: the camera of the frame is at the origin, 400 m up, looking along +Y and 6 degrees down; +X right, +Z up.
# The frame is a screenshot (1318 x 865 with the picture between x = 65 and 1165).  The two spinners are about 30 px
# long, so about 360 m off if the picture's width covers 30 degrees (assumed).  Nothing in the frame gives the
# towers' size; they are set at 600 to 1800 m and 120 to 240 m wide so that their banks of fins come out one fin
# to a storey.
#
# Part list
#   slabs       megatowers built of offset volumes; fields of horizontal fins, rows of small windows, a few lit
#   low city    a floor of low blocks far below, seen through the gap between the towers
#   lamps       the scatter of points below: pale in the middle, blue-green to the right
#   glow        blue-green light from below on the right, sodium orange on the left (large lamps under the haze)
import bpy, sys, os, math, random, json, time
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import envkit as K, megastructures as G
from envkit import Part

T0 = time.time(); K.reset(); sc = bpy.context.scene
C = {n: K.collection(n) for n in ("slabs", "low", "lights")}
K.surface("slab_dark", (.03, .035, .04), .6, metal=.2, grime=.5, rust=.1, scale=.03, splash=0, bump=.15, panel=(18.0, 3.6))
K.surface("slab_fin", (.4, .42, .44), .45, metal=.3, grime=.4, scale=.05, splash=0, bump=.1)
K.emitter("light_warm", (1.0, .45, .12), 4.0); K.emitter("light_pale", (1.0, .92, .7), 4.0); K.emitter("light_teal", (.25, .95, 1.0), 3.5)
for n in ("light_warm", "light_pale", "light_teal"): K.MATS[n].cycles.emission_sampling = "NONE"
L = G.Lights()
# name, x, y (centre), width, depth, height, seed.  Placed to give the frame's read: a dark mass on the left third,
# a grey slab top centre, the lit blue-green slab right of centre, a tower with bright rows top right, a gap low in the middle.
SLABS = [("left_near", -210, 620, 170, 150, 900, 1), ("left_back", -420, 1150, 220, 180, 1000, 2), ("left_far", -120, 1650, 160, 150, 1100, 3),
         ("top_centre", 30, 1250, 130, 140, 1000, 4), ("right_centre", 235, 1000, 200, 170, 950, 5), ("right_near", 420, 640, 150, 160, 820, 6),
         ("right_back", 520, 1500, 220, 180, 1100, 7), ("far_a", 130, 2300, 240, 200, 1200, 8), ("far_b", -330, 2500, 260, 200, 1150, 9), ("far_c", 700, 2400, 240, 200, 1250, 10),
         ("edge_l", -640, 760, 200, 180, 900, 11), ("edge_r", 780, 900, 200, 180, 980, 12)]
for (name, x, y, w, d, h, seed) in SLABS:
    p = G.slab_tower(name, w, d, h, seed, L, origin=(x, y, 0), lit=.55 if name in ("top_centre", "right_back", "left_near") else .4)
    K.obj(p.mesh(), C["slabs"], (x, y, 0), name=name)
# the low city in the gap: blocks 20 to 120 m tall
rnd = random.Random(40); lo = Part("low_city")
for i in range(260):
    x = rnd.uniform(-700, 900); y = rnd.uniform(450, 2600); w = rnd.uniform(30, 90); d = rnd.uniform(30, 90); h = rnd.uniform(15, 130)
    if any(abs(x - sx) < sw / 2 + 50 and abs(y - sy) < sd / 2 + 50 for (_, sx, sy, sw, sd, _, _) in SLABS): continue
    lo.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0, h, "slab_dark")
    for k in range(rnd.randint(2, 9)): L.add((x + rnd.uniform(-w / 2, w / 2), y - d / 2 - 1, rnd.uniform(4, h)), rnd.uniform(.6, 1.2), "light_pale" if x < 220 else rnd.choice(("light_teal", "light_teal", "light_pale")))
    for k in range(rnd.randint(0, 4)): L.add((x + rnd.uniform(-w / 2, w / 2), y + rnd.uniform(-d / 2, d / 2), h + 1.5), rnd.uniform(.7, 1.4), "light_pale" if x < 200 else "light_teal")
lo.box(-3000, 3000, -200, 5000, -2, 0, "slab_dark"); K.obj(lo.mesh(), C["low"])
for i in range(520):                                          # street lamps on the floor of the gap, thickest low in the middle
    x = rnd.gauss(170, 190); y = rnd.uniform(500, 2200); L.add((x, y, rnd.uniform(2, 40)), rnd.uniform(.8, 1.6), "light_pale" if rnd.random() < (.75 if x < 230 else .3) else "light_teal")
K.obj(L.mesh("city_lights"), C["lights"])


def lamp(name, loc, energy, col, size, aim):
    l = bpy.data.lights.new(name, "AREA"); l.energy = energy; l.color = col; l.size = size; l.shape = "DISK"
    o = bpy.data.objects.new(name, l); C["lights"].objects.link(o); o.location = loc
    o.rotation_euler = (V(aim) - V(loc)).to_track_quat("-Z", "Y").to_euler(); return o


# the glow from below: these stand for whole districts of light under the haze
lamp("glow_teal_a", (250, 780, 15), 1.6e6, (.04, .6, .85), 200, (240, 1000, 420))       # in front of the slab right of centre: its face and fins take the light
lamp("glow_teal_b", (120, 1150, 15), 9e5, (.04, .6, .85), 240, (130, 1200, 400))      # in the gap behind
lamp("glow_teal_c", (560, 1200, 20), 7e5, (.06, .55, .9), 260, (540, 1400, 420))
lamp("glow_sodium", (-330, 520, 15), 2.4e6, (1.0, .5, .16), 200, (-300, 620, 400))      # low on the left
lamp("glow_sodium_b", (-560, 1500, 20), 2e6, (1.0, .55, .2), 240, (-500, 1600, 400))
info = dict(units="metres", axes="camera at the origin 400 m up, looking +Y", slabs=[s[0] for s in SLABS], lamps=len(L.pts), stats=K.stats())
json.dump(info, open(os.path.join(HERE, "city_info.json"), "w"), indent=1)
print("CITY", json.dumps(info["stats"]), "lamps", len(L.pts), f"{time.time() - T0:.0f}s")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "city.blend"), compress=True); print("SAVED city.blend")
