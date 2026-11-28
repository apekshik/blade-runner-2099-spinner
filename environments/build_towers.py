# build_towers.py: the towers over water of spinner/refs/ref_10.jpg.   blender -b --factory-startup --python build_towers.py
# Writes towers.blend (geometry and materials; render_set.py adds the spinner, haze, light and camera).
#
# Axes: the camera of the frame is at the origin, 25 m above the water, looking along +Y; +X right, +Z up, metres.
# Sizes come from the frame with the spinner as the ruler (it is 210 px wide for 2.3 m, so 80 m away if the frame's
# height covers 15 degrees; that field of view is assumed).  See NOTES.md for the arithmetic.
#
# Part list
#   water      a flat sheet with ripples in the shader
#   tower A    the near tower of the frame: a cage on a clad base, a faceted cap, two masts (192 m to the cap's top)
#   tower B    the column to its right: drums, ring platforms, a tall mast with a beacon (216 m)
#   bridge     a boxed truss between A and B at about 105 m
#   quay       a low deck at the towers' feet with a row of lamps along its edge
#   far group  the fainter spires left of A in the frame, 3 km off
#   C to F     further towers to the right, outside the upright crop: not in the reference, continued in the same manner
import bpy, sys, os, math, random, json, time
from mathutils import Vector as V, Matrix
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import envkit as K, megastructures as G
from envkit import Part

T0 = time.time(); K.reset(); sc = bpy.context.scene
C = {n: K.collection(n) for n in ("water", "towers", "far", "lights")}
K.surface("mega_dark", (.16, .11, .07), .7, metal=.2, grime=.6, rust=.35, scale=.12, splash=0, bump=.2)
K.surface("mega_rust", (.4, .2, .08), .75, metal=.1, grime=.6, rust=.5, scale=.12, splash=0, bump=.2, rust_col=(.45, .2, .06))
K.surface("quay", (.2, .18, .15), .8, grime=.8, scale=.2, splash=0)
# lamp levels: under the streak threshold of this set (12), so that only the spinner's tail lamps streak, as in the frame
# (measured at 34: up to 21 in the picture; the tail lamps 26 at a gain of 3)
K.emitter("light_warm", (1.0, .42, .13), 16.0); K.emitter("light_red", (1.0, .1, .03), 12.0); K.emitter("light_pale", (1.0, .55, .22), 18.0)      # fifth pass: the tower's lights brighter
K.emitter("panel_red", (1.0, .1, .05), 2.5); K.emitter("panel_warm", (1.0, .5, .2), 1.6)
for n in ("light_warm", "light_red", "light_pale"): K.MATS[n].cycles.emission_sampling = "NONE"      # seen, not lighting the haze: too small and too many
# The flat below the towers.  Third reading, after comparing the first finals with the frame: near black with a blue-green
# cast, reflective enough to carry the tower lights as soft smears, with stark red patches lying on it in the lower
# left and lower middle of the frame (what they are is not known; they are placed where the frame has them:
# 380 to 620 m out and 15 to 35 m left of the axis, and 340 to 440 m out and 0 to 20 m right of it).
m, nt, out = K._nt("water"); N = K.NT(nt); geo = N.n("ShaderNodeNewGeometry"); pos = (geo, "Position")
mp = N.n("ShaderNodeMapping", Vector=pos); mp.inputs["Scale"].default_value = (.02, .012, 1.0)
n1 = N.n("ShaderNodeTexNoise", Vector=mp, Scale=1.0, Detail=6.0, Roughness=.7)
n2 = N.n("ShaderNodeTexNoise", Vector=pos, Scale=.22, Detail=3.0, Roughness=.55)
mp3 = N.n("ShaderNodeMapping", Vector=pos); mp3.inputs["Scale"].default_value = (.3, .05, 1.0)
n3 = N.n("ShaderNodeTexNoise", Vector=mp3, Scale=1.0, Detail=5.0, Roughness=.75)
xyz = N.n("ShaderNodeSeparateXYZ", Vector=pos)


def blob(cx, cy, rx, ry):                                    # 1 at the middle of an ellipse on the ground, 0 at its edge
    dx = N.math("DIVIDE", N.math("SUBTRACT", (xyz, 0), cx), rx); dy = N.math("DIVIDE", N.math("SUBTRACT", (xyz, 1), cy), ry)
    return N.math("SUBTRACT", 1.0, N.math("ADD", N.math("MULTIPLY", dx, dx), N.math("MULTIPLY", dy, dy)), clamp=True)


where = N.math("MAXIMUM", N.math("MAXIMUM", blob(-25, 500, 22, 200), blob(10, 390, 18, 90)), N.math("MULTIPLY", blob(-4, 700, 60, 320), .35))
n4 = N.n("ShaderNodeTexNoise", Vector=pos, Scale=.9, Detail=4.0, Roughness=.8)                    # speckle
smear = N.math("ADD", N.math("MULTIPLY", n3, .7), N.math("MULTIPLY", n4, .3))
red = N.ramp(N.math("SUBTRACT", smear, N.math("MULTIPLY", N.math("SUBTRACT", 1.0, where), .45)), [(.4, 0), (.54, 1)])      # smears and speckles, soft at the edge, thickest at the middle of each place
wet = N.ramp(n1, [(.42, 0), (.6, 1)])
b = N.n("ShaderNodeBsdfPrincipled", Roughness=N.mix(red, N.mix(wet, .5, .16), .45), Normal=N.n("ShaderNodeBump", Height=n2, Strength=.3, Distance=.05))
nt.links.new(N.mix(red, N.mix(wet, .15, .5), .2).outputs[2], b.inputs["Specular IOR Level"])
nt.links.new(N.mix(red, N.mix(wet, (.002, .005, .0045), (.001, .002, .002)), (.085, .004, .003)).outputs[2], b.inputs["Base Color"]); nt.links.new(b.outputs[0], out.inputs[0])

L = G.Lights()


def tower(name, spec, seed, at, coll="towers", light_r=.38, detail=1.0):
    p, top = G.gantry(name, spec, seed, L, origin=at, light_r=light_r, detail=detail); K.obj(p.mesh(), C[coll], at, name=name); return top


# tower A: centre 61 m right of the axis, 1400 m out
A = (61.0, 1400.0, 0.0)
# (Re-measured for the second pass.  In the frame the near tower is 198 px wide of the crop's 1080 and 986 px tall to
# the top of its dome: 38 m by 189 m at 1400 m.  It keeps nearly one width all the way up.  An arm stands out of
# its left side 66 m up, about 25 m long, with a lamp at its end.)
tower("tower_A", [("block", 38, 34, 68), ("cage", 38, 34, 42), ("block", 34, 30, 30), ("cage", 30, 28, 32), ("cap", 20, 20, 14), ("mast", 1.0, 3, 8)], 1, A)
m = Part("A_mast2"); m.cyl((0, 0, 0), (0, 0, 22), .4, "mega_dark", 6, r1=.15); K.obj(m.mesh(), C["towers"], (A[0] - 8, A[1] - 6, 172)); L.add((A[0] - 8, A[1] - 6, 194.5), .45)
arm = Part("A_arm"); rnd = random.Random(6); G.truss(arm, (A[0] - 19, A[1] - 4, 66), (A[0] - 45, A[1] - 4, 66), 5, 6, "mega_dark", rnd, bay=4.5)
G.lattice(arm, A[0] - 50, A[0] - 43, A[1] - 8, A[1], 52, 72, 2.6, 2.9, "mega_dark", rnd, col=.2, beam=.15, brace=.11); arm.cyl((A[0] - 46.5, A[1] - 4, 72), (A[0] - 46.5, A[1] - 4, 84), .25, "mega_dark", 6)
K.obj(arm.mesh(), C["towers"]); L.add((A[0] - 46.5, A[1] - 4, 85), .5); L.add((A[0] - 50, A[1] - 8, 60), .35); L.add((A[0] - 44, A[1] - 8, 70), .35)
# tower B: its left edge is 81 m right of the axis in the frame, its mast tops out 17 m above A's dome
B = (103.0, 1445.0, 0.0)
tower("tower_B", [("block", 36, 34, 56), ("drum", 26, 26, 44), ("cage", 30, 28, 26), ("drum", 20, 20, 34), ("cap", 16, 16, 10), ("mast", 1.6, 7, 36)], 2, B)
br = Part("bridge"); rnd = random.Random(5)
G.truss(br, (A[0] + 17, A[1], 104), (B[0] - 15, B[1], 104), 9, 11, "mega_dark", rnd); G.truss(br, (A[0] + 19, A[1] + 8, 78), (B[0] - 18, B[1] + 6, 78), 6, 7, "mega_dark", rnd)
K.obj(br.mesh(), C["towers"])
# the quay at their feet, lamps along its edge every 6.7 m
q = Part("quay"); q.box(20, 420, 1352, 1500, -4, 3.2, "quay")
for x in range(24, 420, 14): q.box(x - .8, x + .8, 1351, 1353, -6, 3.2, "quay")
K.obj(q.mesh(), C["towers"])
x = 22.0
while x < 420: L.add((x, 1351.5, 5.0), .5, "light_pale"); x += 6.7
# low plant on the quay between and beside the towers: tanks, a clad block, stacks (the frame shows a low mass at the towers' feet)
for i, ((x, y), spec) in enumerate((((150, 1392), [("block", 44, 30, 26), ("cage", 30, 24, 20)]),
                                  ((228, 1400), [("drum", 30, 30, 34)]), ((305, 1395), [("block", 50, 34, 30), ("drum", 20, 20, 28), ("cap", 16, 16, 8)]), ((392, 1400), [("drum", 26, 26, 30), ("cap", 22, 22, 8)]))):
    tower(f"plant_{i}", spec, 50 + i, (x, y, 3.2), detail=.6)
st = Part("stacks")
for (x, y, h) in ((176, 1470, 150), (286, 1455, 110), (372, 1480, 135)):
    st.cyl((x, y, 3), (x, y, h), 3.2, "mega_rust", 12, r1=2.0)
    for k in range(4): st.cyl((x, y, h * (.3 + .2 * k)), (x, y, h * (.3 + .2 * k) + 1.2), 3.6 - k * .3, "mega_dark", 12)
    L.add((x, y - 3, h + 1), .5, "light_red"); L.add((x - 3, y - 3, h * .6), .45, "light_red")
K.obj(st.mesh(), C["towers"])
# towers to the right of the crop (not in the reference)
for i, (x, y, s) in enumerate(((190, 1520, 11), (262, 1440, 12), (345, 1600, 13), (430, 1500, 14))):
    rnd = random.Random(s); spec = [("block", rnd.uniform(40, 60), 44, rnd.uniform(40, 70))]
    for k in range(rnd.randint(2, 4)): spec.append((rnd.choice(("cage", "drum", "block", "cage")), rnd.uniform(26, 44), rnd.uniform(26, 40), rnd.uniform(24, 50)))
    spec += [("cap", 24, 24, rnd.uniform(10, 20)), ("mast", 1.4, 6, rnd.uniform(14, 34))]; tower(f"tower_{'CDEF'[i]}", spec, s, (x, y, 0), detail=.7)
# the far group left of A in the frame: 3 km out, between 20 m left and 80 m right of the axis
for i, (x, y, hh) in enumerate(((-12, 3000, 150), (22, 3080, 118), (52, 2960, 132), (88, 3120, 96), (-60, 3300, 90), (150, 3250, 140), (230, 3350, 120), (320, 3150, 150))):
    rnd = random.Random(30 + i)
    spec = [("block", 34, 30, hh * .35), (rnd.choice(("cage", "drum")), 26, 26, hh * .3), ("drum", 18, 18, hh * .2), ("cap", 16, 16, hh * .08), ("mast", 1.6, 5, hh * .15)]
    tower(f"far_{i}", spec, 30 + i, (x, y, 0), "far", light_r=.8, detail=0)
w = Part("water"); w.quad((-9000, -600, 0), (9000, -600, 0), (9000, 14000, 0), (-9000, 14000, 0), "water"); K.obj(w.mesh(), C["water"])
K.obj(L.mesh("tower_lights"), C["lights"])
info = dict(units="metres", axes="camera at the origin 25 m up, looking +Y", tower_A=A, tower_B=B, lamps=len(L.pts), stats=K.stats())
json.dump(info, open(os.path.join(HERE, "towers_info.json"), "w"), indent=1)
print("TOWERS", json.dumps(info["stats"]), "lamps", len(L.pts), f"{time.time() - T0:.0f}s")
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "towers.blend"), compress=True); print("SAVED towers.blend")
