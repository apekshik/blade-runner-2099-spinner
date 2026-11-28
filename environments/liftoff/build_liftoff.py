# build_liftoff.py: the lift jets of the street shot, simulated in Houdini.  Run with hython:
#   hython build_liftoff.py [name=base] [voxel=.06] [f0=52] [f1=last frame] [speed=38] [steam=3] [cooling=.75] [flame=.07] [bits=1400] [steam_h=10] [wash=5] [swirl=0] [exhaust=1.6] [fade=.05] [turb=.7] [keel=0] [psize=1.1] [solver=sparse|gpu] [opencl=0|1] [nosim]
# Reads motion.json (written by: blender -b street.blend --python render_set.py -- street --dump-motion liftoff/motion.json):
# where each car is at every frame, how hard its jets blow, and where the jets' openings under the belly are and
# how big (anim.py's PADS: four, thin ones at the front and squarer ones at the back, towards the sides).
# What is simulated (sparse pyro, SOP solver), for every car in motion.json:
#   - each pad blows hot gas straight down out of the car at SPEED m/s times the jets' power: temperature, a little
#     density, velocity, and "flame", which the gas loses within FLAME seconds, so it marks only the gas that has
#     just left a pad (the visible, blue part of a jet);
#   - only with keel=1: along the keel, slower and hotter gas with no flame, the orange glow under the middle of
#     the car that the "mix" look had, with six pads.  Off for the four jets of the finished shot;
#   - where a jet meets the wet road, the road gives off steam (density, hardly any heat), less as the car climbs,
#     none above STEAM_H;
#   - the wash: under each car the road gives off steam over a disc 1.4 m in radius and wider as the car climbs, and
#     the air there is driven outwards along the road at WASH m/s (and round the car's axis at SWIRL m/s, if asked),
#     so the steam rolls out along the street whatever the visible jets do.  (With thin openings the jets are short
#     and no longer reach the road, and the steam, which their force used to spread, all but vanished.  So the smoke
#     does not depend on the jets' force: it has its own source and push, it thins FADE a second where it thinned
#     .24, and the turbulence works wherever there is smoke, not only where the gas is still warm.)
#   - the cars' own exhaust: under each opening, from where the flame ends (.9 m below) to 1.5 m below, the gas
#     turns to visible steam, EXHAUST of density a second, blown on down at 7 m/s.  It comes out for as long as the
#     jets blow, at any height.  (Exhaust steam shows at street and building height and would not high in the air;
#     the cars never leave building height in this shot.  It starts under the flame and not at the opening, where
#     it would wrap the flames in white.)
#   - the road is a closed floor, so the gas turns and runs out along it; each car's hull is a box the gas goes round.
# Loose bits on the road (paper scraps and grit, BITS of them) are carried by the gas: a Solver SOP moves each bit
# by the velocity field of the same frame, with drag, weight, the road under it and the kerbs beside it.
# What is written, in vdb/<name>/:
#   liftoff.####.vdb   grids "density" (steam and exhaust), "temperature" (heat) and "flame", half floats
#   debris.####.bin    float32, four per bit: place (Blender's axes) and how far it has turned
#   debris.json        per bit: what it is, its size, the axis it turns about, its heading
# Houdini is Y up; Blender's (x, y, z) is Houdini's (x, z, -y), and fx.py turns the volume back.
# The scene is saved as liftoff_<name>.hiplc to open and look at.
import hou, json, os, sys, time, random, array, math
HERE = os.path.dirname(os.path.abspath(__file__))
A = dict(a.split("=", 1) for a in sys.argv[1:] if "=" in a); NOSIM = "nosim" in sys.argv
NAME = A.get("name", "base"); VOX = float(A.get("voxel", .06)); F0 = int(A.get("f0", 52)); F1 = int(A.get("f1", 0))
SPEED = float(A.get("speed", 38.0)); STEAM = float(A.get("steam", 3.0)); KEEL = int(A.get("keel", 0)); PSIZE = float(A.get("psize", 1.1)); COOL = float(A.get("cooling", .75)); FLAME = float(A.get("flame", .07)); BITS = int(A.get("bits", 1400)); STEAM_H = float(A.get("steam_h", 10.0)); EXHAUST = float(A.get("exhaust", 1.6)); WASH = float(A.get("wash", 5.0)); SWIRL = float(A.get("swirl", 0.0)); FADE = float(A.get("fade", .05)); TURB = float(A.get("turb", .7)); SOLVER = A.get("solver", "sparse"); OPENCL = int(A.get("opencl", 0))
MOTION = os.path.join(HERE, "motion.json").replace("\\", "/"); M = json.load(open(MOTION)); NF = len(M["cars"][0]["frames"])
F1 = F1 or NF
OUT = os.path.join(HERE, "vdb", NAME).replace("\\", "/"); os.makedirs(OUT, exist_ok=True)
hou.setFps(M["fps"]); hou.playbar.setFrameRange(1, NF); hou.playbar.setPlaybackRange(1, NF)

geo = hou.node("/obj").createNode("geo", "liftoff")
COMMON = '''
import hou, json
node = hou.pwd(); geo = node.geometry(); geo.clear()
if getattr(hou.session, "motion_path", None) != "%(MOTION)s":
    hou.session.motion = json.load(open("%(MOTION)s")); hou.session.motion_path = "%(MOTION)s"
m = hou.session.motion; fr = hou.frame()
def car_now(car):
    rows = car["frames"]; i = max(0, min(len(rows) - 2, int(fr) - 1)); u = max(0.0, min(1.0, fr - 1 - i)); a, b = rows[i], rows[i + 1]
    M = [[a["matrix"][r][c] * (1 - u) + b["matrix"][r][c] * u for c in range(4)] for r in range(3)]
    def world(p):          # the car's axes -> Blender's world -> Houdini's (x, z, -y)
        w = [M[r][0] * p[0] + M[r][1] * p[1] + M[r][2] * p[2] + M[r][3] for r in range(3)]; return hou.Vector3(w[0], w[2], -w[1])
    def direction(d):
        w = [M[r][0] * d[0] + M[r][1] * d[1] + M[r][2] * d[2] for r in range(3)]; return hou.Vector3(w[0], w[2], -w[1])
    return world, direction, a["power"] * (1 - u) + b["power"] * u
''' % dict(MOTION=MOTION)

# ---- the sources: six pads and the keel on each car, and the patches of road under the pads
pads = geo.createNode("python", "pads_and_road")
pads.parm("python").set(COMMON + '''
for nm, kind in (("v", "v"), ("temperature", "f"), ("density", "f"), ("burn", "f"), ("pscale", "f")):
    geo.addAttrib(hou.attribType.Point, nm, hou.Vector3(0, 0, 0) if kind == "v" else 0.0)
sep = %(VOX)s * .8
def emit(p, v, temperature, density, burn=0.0, size=1.5):
    q = geo.createPoint(); q.setPosition(p); q.setAttribValue("v", v); q.setAttribValue("temperature", temperature); q.setAttribValue("density", density); q.setAttribValue("burn", burn); q.setAttribValue("pscale", sep * size)
for car in m["cars"]:
    world, direction, power = car_now(car)
    if power <= 0: continue
    down = direction((0, 0, -1))
    for (px, py, pz, wx, wy) in m["pads"]:
        hx, hy = wx / 2, wy / 2; nx, ny = max(2, int(2 * hx / sep) + 1), max(2, int(2 * hy / sep) + 1)
        for ix in range(nx):
            for iy in range(ny):
                for layer in (.05, .05 + sep):          # two layers deep, just under the pad
                    emit(world((px - hx + 2 * hx * ix / (nx - 1), py - hy + 2 * hy * iy / (ny - 1), pz - layer)), down * (%(SPEED)s * power), 2.0 * power, .25 * power, power, %(PSIZE)s)          # psize: the source points' radius in point spacings; 1.5 makes a .09 m slot come out a quarter of a metre wide
        # this opening's exhaust turning to steam under the flame
        ex, ey = max(2, int((wx + .16) / (sep * 2)) + 1), max(2, int((wy + .16) / (sep * 2)) + 1)
        for ix in range(ex):
            for iy in range(ey):
                for dz in (.9, 1.2, 1.5):
                    q = world((px - hx - .08 + (wx + .16) * ix / (ex - 1), py - hy - .08 + (wy + .16) * iy / (ey - 1), pz - dz))
                    if q[1] > .1: emit(q, down * (7.0 * power), .3 * power, %(EXHAUST)s * power, 0.0, 2.6)          # not while that point is under the road
        # the road under this pad: where the jet's axis meets the floor
        c = world((px, py, pz)); h = c[1]
        if down[1] < -.2 and h < %(STEAM_H)s:
            g = c + down * (h / -down[1]); s = power * max(0.0, 1 - h / %(STEAM_H)s) * %(STEAM)s; r = .3 + .25 * h; n = max(2, int(2 * r / sep) + 1)
            for ix in range(n):
                for iz in range(n):
                    x, z = -r + 2 * r * ix / (n - 1), -r + 2 * r * iz / (n - 1)
                    if x * x + z * z <= r * r: emit(hou.Vector3(g[0] + x, .05, g[2] + z), hou.Vector3(0, 1.5, 0) * s, .25 * s, 1.6 * s)
    # the wash: steam off the road under the whole car, driven outwards (and round, with SWIRL)
    c = world((0, 0, m["pads"][0][2])); h = c[1]
    if down[1] < -.2 and h < %(STEAM_H)s:
        a = power * max(0.0, 1 - h / %(STEAM_H)s) ** .7; s = a * %(STEAM)s; g = c + down * (h / -down[1]); R = 1.4 + .25 * h; ds = sep * 2.0; n = int(R / ds)
        for ix in range(-n, n + 1):
            for iz in range(-n, n + 1):
                x, z = ix * ds, iz * ds; r = (x * x + z * z) ** .5
                if r > R or r < 1e-3: continue
                k = min(1.0, r / (.5 * R)); ux, uz = x / r, z / r
                emit(hou.Vector3(g[0] + x, .06, g[2] + z), hou.Vector3((ux * %(WASH)s - uz * %(SWIRL)s) * k, .8, (uz * %(WASH)s + ux * %(SWIRL)s) * k) * a, .25 * s, .9 * s * (.4 + .6 * k), 0.0, 3.0)
    # the keel, between the two rows of pads: hot, slow, no flame
    ys = [p[1] for p in m["pads"]]; n = max(2, int((max(ys) - min(ys) + .4) / sep) + 1) if %(KEEL)s else 0
    for i in range(n):
        for sx in (-.08, .08):
            emit(world((sx, min(ys) - .2 + (max(ys) - min(ys) + .4) * i / (n - 1), m["pads"][0][2] - .06)), down * (14.0 * power), 2.6 * power, .12 * power, 0.0)
''' % dict(SPEED=SPEED, STEAM=STEAM, VOX=VOX, STEAM_H=STEAM_H, KEEL=KEEL, PSIZE=PSIZE, WASH=WASH, SWIRL=SWIRL, EXHAUST=EXHAUST))
ras = geo.createNode("volumerasterizeattributes", "to_volumes"); ras.setInput(0, pads); ras.parm("attributes").set("density temperature burn v"); ras.parm("voxelsize").set(VOX)

# ---- each car's hull as a box that moves with it, so the gas goes round the car and not through it
hull = geo.createNode("python", "hulls")
hull.parm("python").set(COMMON + '''
lo, hi = (-1.05, -2.6, .24), (1.05, 2.6, 1.45)
for car in m["cars"]:
    world, direction, power = car_now(car)
    c = [geo.createPoint() for _ in range(8)]
    for k, q in enumerate(c): q.setPosition(world((hi[0] if k & 1 else lo[0], hi[1] if k & 2 else lo[1], hi[2] if k & 4 else lo[2])))
    for f in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)):
        poly = geo.createPolygon()
        for k in f: poly.addVertex(c[k])
''')
hull.setInput(0, pads)
sdf = geo.createNode("vdbfrompolygons", "hull_sdf"); sdf.setInput(0, hull); sdf.parm("voxelsize").set(VOX); sdf.parm("distancename").set("collision"); sdf.parm("fillinterior").set(1)

# ---- the solver
sol = geo.createNode("pyrosolver", "jets"); sol.setInput(0, ras); sol.setInput(1, sdf); sol.parm("col_type").set("volumevel")
# the box the gas may fill: 8 m round the cars' whole paths, 14 m high
xs = [r["matrix"][0][3] for c in M["cars"] for r in c["frames"]]; zs = [-r["matrix"][1][3] for c in M["cars"] for r in c["frames"]]
centre = ((min(xs) + max(xs)) / 2, 7.0, (min(zs) + max(zs)) / 2); size = (max(xs) - min(xs) + 16.0, 14.0, max(zs) - min(zs) + 16.0)
for k, v in dict(divsize=VOX, startframe=F0, closeystatus="below", closeyat=0.0, addflamefield=1, flames_lifespan=FLAME, soot_doemit=0, temperature_doadd=0, div_doadd=0, enable_dissipation=1, dissipation=FADE, tempcooling=COOL, tempdiffusion=.15,
                 buoyancylift=.5, enable_disturbance=1, disturbance=.9, enable_turbulence=1, turbulence=TURB, turbulence_influencefield="density", turbulence_swirlsize=1.3, turbulence_pulselength=1.0, enable_shredding=0, clampsize=1,
                 minimumsubsteps=2, substeps=6, cflcond=1.5, numsources=4, col_divsize=VOX, solver=SOLVER, opencl=OPENCL).items():
    p = sol.parm(k)
    if p is None: print("solver has no parm", k); continue
    p.set(v)
for k, v in (("maxsize", size), ("t", centre)):
    sol.parmTuple(k).set(v)
for i, (vol, field, op, scale, acc, dec) in enumerate((("density", "density", "add", 1.0, 1.0, 1.0), ("temperature", "temperature", "guide", 1.0, 60.0, 0.0), ("burn", "flame", "max", 1.0, 1.0, 1.0), ("v", "vel", "add", 1.0, 1.0, 1.0)), 1):
    sol.parm(f"source_volume{i}").set(vol); sol.parm(f"source_vfield{i}").set(field); sol.parm(f"source_voperator{i}").set(op); sol.parm(f"source_vscale{i}").set(scale)
    sol.parm(f"source_rank{i}").set("vector" if vol == "v" else "scalar"); sol.parm(f"source_accguidestr{i}").set(acc); sol.parm(f"source_decguidestr{i}").set(dec); sol.parm(f"source_activate{i}").set(1)
    sol.parm(f"source_vnormalize{i}").set(0 if vol == "v" else 1)      # the jets' speed is added whole every step: the pads force the gas out, they do not just push it
i = 1
while sol.parm(f"export_fieldname{i}") is not None:
    sol.parm(f"export_enable{i}").set(1 if sol.parm(f"export_fieldname{i}").eval() in ("density", "temperature", "flame", "vel") else 0); i += 1

# ---- out: VDB, half floats, only what is worth keeping (the velocity is for the loose bits and is not written)
novel = geo.createNode("blast", "no_velocity"); novel.setInput(0, sol); novel.parm("group").set("@name=vel.*")
cut = geo.createNode("volumewrangle", "drop_traces"); cut.setInput(0, novel)          # what is too faint to show or to bend light is not written
cut.parm("snippet").set("@density = @density < 0.006 ? 0 : @density; @temperature = @temperature < 0.03 ? 0 : @temperature; @flame = @flame < 0.01 ? 0 : @flame;")
cv = geo.createNode("convertvdb", "to_vdb"); cv.setInput(0, cut); cv.parm("conversion").set("vdb")
half = geo.createNode("python", "half_floats"); half.setInput(0, cv)
half.parm("python").set('''
geo = hou.pwd().geometry()
for pr in geo.prims():
    if pr.type() == hou.primType.VDB: pr.setIntrinsicValue("vdb_is_saved_as_half_float", 1)
''')

# ---- loose bits on the road, carried by the gas
rnd = random.Random(5); bits = []
y0, y1 = -max(zs) - 6, -min(zs) + 6          # along the street, in Blender's y
for i in range(BITS):
    paper = rnd.random() < .4
    bits.append(dict(x=rnd.uniform(-4.3, 4.3), y=rnd.uniform(max(-3.0, y0), y1), paper=paper, size=(rnd.uniform(.08, .2), rnd.uniform(.06, .16)) if paper else (rnd.uniform(.02, .05), rnd.uniform(.02, .05)),
                     yaw=rnd.uniform(0, 6.283), axis=rnd.uniform(0, 6.283)))
start = geo.createNode("python", "bits_at_rest")
start.parm("python").set('''
import hou, json
geo = hou.pwd().geometry(); geo.clear(); bits = json.loads(%r)
for nm in ("drag", "heavy", "lift", "loft", "spin", "rest", "ang"): geo.addAttrib(hou.attribType.Point, nm, 0.0)
geo.addAttrib(hou.attribType.Point, "v", hou.Vector3(0, 0, 0))
for b in bits:
    q = geo.createPoint(); rest = .006 if b["paper"] else .012; q.setPosition(hou.Vector3(b["x"], rest, -b["y"])); q.setAttribValue("rest", rest)
    for nm, v in (("drag", 5.0 if b["paper"] else 1.6), ("heavy", .35 if b["paper"] else 1.0), ("lift", 3.0 if b["paper"] else 7.0), ("loft", .25 if b["paper"] else .08), ("spin", 6.0 if b["paper"] else 3.0)): q.setAttribValue(nm, v)
''' % json.dumps(bits))
blown = geo.createNode("solver", "bits_blown"); blown.setInput(0, start); blown.setInput(1, sol)
if blown.parm("startframe"): blown.parm("startframe").set(F0)
if blown.parm("substep"): blown.parm("substep").set(2)
inner = blown.node("d/s"); prev = inner.node("Prev_Frame"); gas = inner.node("Input_2")
if prev is None or gas is None: raise SystemExit("solver SOP: no Prev_Frame/Input_2 inside; found " + str([n.name() for n in inner.children()]))
w = inner.createNode("attribwrangle", "carry"); w.setInput(0, prev); w.setInput(1, gas)
w.parm("snippet").set('''
float dt = @TimeInc;
vector vg = set(volumesample(1, "vel.x", @P), volumesample(1, "vel.y", @P), volumesample(1, "vel.z", @P));
float sp = length(vg); float kerb = abs(@P.x) > 4.5 ? 0.15 : 0.0; float fl = kerb + f@rest;
int ground = @P.y <= fl + 0.002;
// on the road a bit moves only when the gas is fast enough to pick it up
float grip = ground ? smooth(f@lift * 0.5, f@lift, sp) : 1.0;
v@v += (vg - v@v) * min(1.0, f@drag * dt) * grip;
v@v.y += (-9.8 * f@heavy + (ground && sp > f@lift ? sp * f@loft * 20.0 : 0.0)) * dt;
if (ground) v@v *= exp(-6.0 * dt * (1.0 - grip));
vector p0 = @P; @P += v@v * dt;
if (abs(@P.x) > 4.45 && abs(p0.x) <= 4.45 && @P.y < 0.15) { @P.x = sign(@P.x) * 4.45; v@v.x *= -0.1; }      // the kerb stops what slides
if (abs(@P.x) > 6.5) { @P.x = sign(@P.x) * 6.5; v@v.x *= -0.2; }                                             // the walls
kerb = abs(@P.x) > 4.5 ? 0.15 : 0.0; fl = kerb + f@rest;
if (@P.y < fl) { @P.y = fl; if (v@v.y < 0) v@v.y *= -0.15; }
if (@P.y <= fl + 0.002 && grip <= 0.0 && length(v@v) < 0.25) v@v = 0;      // what lies still lies still
f@ang += length(v@v) > 0.1 ? length(v@v) * dt * f@spin : 0.0;
''')
w.setDisplayFlag(True); w.setRenderFlag(True)
if inner.node("OUT") is not None: inner.node("OUT").setInput(0, w)          # the solver takes what reaches its OUT node, not what is displayed

half.setDisplayFlag(True); half.setRenderFlag(True); geo.layoutChildren()
rop = hou.node("/out").createNode("geometry", "write_vdb"); rop.parm("soppath").set(half.path()); rop.parm("sopoutput").set(OUT + "/liftoff.$F4.vdb")
rop.parm("trange").set(1); rop.parmTuple("f").set((F0, F1, 1)); rop.parm("mkpath").set(1)
hou.hipFile.save(os.path.join(HERE, f"liftoff_{NAME}.hiplc").replace("\\", "/"))
print("saved", f"liftoff_{NAME}.hiplc", "voxel", VOX, "frames", F0, F1, "cars", len(M["cars"]), "box", [round(x, 1) for x in size], flush=True)
if NOSIM: sys.exit(0)
json.dump(dict(count=BITS, first=F0, last=F1, bits=[dict(paper=b["paper"], size=b["size"], yaw=b["yaw"], axis=b["axis"]) for b in bits]), open(OUT + "/debris.json", "w"))
for old in os.listdir(OUT):
    if old.endswith((".vdb", ".bin")): os.remove(os.path.join(OUT, old))
t0 = time.time(); moved = 0.0
for f in range(F0, F1 + 1):
    rop.render(frame_range=(f, f)); hou.setFrame(f); g = blown.geometry()
    P = g.pointFloatAttribValues("P"); ang = g.pointFloatAttribValues("ang"); n = len(ang); out = array.array("f")
    for i in range(n): out.extend((P[3 * i], -P[3 * i + 2], P[3 * i + 1], ang[i]))          # Blender's axes
    out.tofile(open(f"{OUT}/debris.{f:04d}.bin", "wb")); moved = max(moved, max(ang) if n else 0.0)
    if f % 10 == 0 or f == F1:
        print("frame", f, "%.0f s" % (time.time() - t0), "%.1f MB" % (os.path.getsize(f"{OUT}/liftoff.{f:04d}.vdb") / 1e6), "bits", n, "moved", sum(1 for a in ang if a > .05), flush=True)
print("DONE", OUT, "%.0f s" % (time.time() - t0))
