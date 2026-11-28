# fit_bench.py: every fitting in fittings.py on a bench, rendered in clay, to judge them before they go in the car.
#   blender -b --factory-startup --python fit_bench.py -- [name ...] [--res 1400] [--out renders/bench]
# Local GPU, clay only.  One picture per fitting in renders/bench/.
import bpy, sys, os, math, importlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import spk, fittings
importlib.reload(spk); importlib.reload(fittings)
from spk import Kit, V, frame
from mathutils import Matrix
F = fittings; T, RX, RY, RZ = F.T, F.RX, F.RY, F.RZ
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
RES = int(A[A.index("--res") + 1]) if "--res" in A else 1400
OUT = os.path.join(HERE, A[A.index("--out") + 1] if "--out" in A else "renders/bench")


def switchgear(K):
    K.box("panel", (-.13, -.05, -.004), (.13, .05, 0), "cast")
    F.toggle(K, T(-.105, 0, 0)); F.toggle(K, T(-.075, 0, 0), guard=True, tip="lamp_red"); F.rocker(K, T(-.045, 0, 0)); F.rocker(K, T(-.028, 0, 0), on=False)
    F.pushbtn(K, T(-.002, 0, 0)); F.pushbtn(K, T(.030, 0, 0), r=.011, mushroom=True); F.knob(K, T(.062, 0, 0), turn=30); F.keycap(K, T(.090, .0, 0)); F.keycap(K, T(.109, .0, 0))
    F.thumbscrew(K, T(.090, .03, 0)); F.quarter_turn(K, T(-.09, -.028, 0)); F.dsub(K, T(.0, -.032, 0)); F.dsub(K, T(.07, -.032, 0), w=.03)
    K.screws("s", [((-.12 + i * .012, .04, 0), (0, 0, 1)) for i in range(5)], "pan"); K.screws("s", [((-.05 + i * .012, .04, 0), (0, 0, 1)) for i in range(5)], "socket")
    K.screws("s", [((.02 + i * .014, .04, 0), (0, 0, 1)) for i in range(4)], "hex", r=.005); K.screws("s", [((.085 + i * .012, .04, 0), (0, 0, 1)) for i in range(3)], "flat")
    return (.0, -.26, .22), (0, 0, .0), 70


def handles(K):
    K.box("panel", (-.35, -.22, -.004), (.35, .22, 0), "cast")
    F.door_pull(K, T(-.2, .14, 0)); F.d_handle(K, T(.15, .14, 0)); F.grab_bar(K, T(-.15, 0, 0))
    F.latch_release(K, T(.2, 0, 0)); F.paddle_release(K, T(-.18, -.13, 0)); F.t_lever(K, T(.12, -.13, 0)); F.t_lever(K, T(.20, -.13, 0), pos=.8)
    return (.0, -.80, .80), (0, 0, .0), 50


def stick(K):
    F.twin_grip(K, T(0, 0, .0)); F.strut(K, (.08, 0, .10), (.08, 0, -.12)); F.spring(K, (.12, 0, .06), (.12, 0, -.06))
    return (-.32, -.34, .12), (.03, 0, -.01), 60


def pedal(K):
    F.pedal(K, RY(-20)); return (-.42, -.30, .30), (0, 0, .11), 60


def radio(K):
    K.box("panel", (-.3, -.08, -.004), (.3, .08, 0), "cast")
    for i in range(3): F.radio(K, T(-.18 + i * .18, 0, 0), kind=i, uv=(0, 0, .1, .05))
    F.mic(K, T(.0, -.14, 0))
    return (.0, -.42, .30), (0, -.03, .0), 60


BENCH = {"switchgear": switchgear, "handles": handles, "stick": stick, "pedal": pedal, "radio": radio}
want = [a for a in A if a in BENCH] or list(BENCH)
for nm in want:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    K = Kit("bench"); pos, tgt, lens = BENCH[nm](K)
    objs = K.finish({}); tris = 0
    for o in objs.values(): o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
    sc = bpy.context.scene; sc.render.engine = "CYCLES"
    try:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
        for d in pr.devices: d.use = d.type == "OPTIX"
        sc.cycles.device = "GPU"
    except Exception as e: print("gpu off", e)
    sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "Standard"
    tone = {"grip": .12, "dark": .16, "rubber": .10, "red_plastic": .45, "lamp_red": .45, "red_paint": .45, "chrome": .8, "zinc": .7, "steel": .6, "cast": .5, "shell": .85, "screens": .3}
    for k, m in K.matdb.items():
        b = m.node_tree.nodes["Principled BSDF"]; v = tone.get(k, .5)
        b.inputs["Base Color"].default_value = (v, v * (.3 if "red" in k else 1), v * (.3 if "red" in k else 1), 1); b.inputs["Roughness"].default_value = .45
        b.inputs["Metallic"].default_value = 1.0 if k in ("chrome", "zinc", "steel") else 0.0
    w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.12, .12, .13, 1)
    for nm2, loc, e in (("key", (-.6, -.8, 1.2), 14), ("fill", (.9, -.3, .5), 4)):
        l = bpy.data.lights.new(nm2, "AREA"); l.size = .6; l.energy = e; lo = bpy.data.objects.new(nm2, l); sc.collection.objects.link(lo); lo.location = loc
        lo.rotation_euler = (V(tgt) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    # the bench is built in car axes and finish() turns it to face -Y: a point (x, y, z) lands at (y, -x, z)
    tr = lambda p: V((p[1], -p[0], p[2]))
    for l in [o for o in sc.objects if o.type == "LIGHT"]:
        l.location = tr(l.location); l.rotation_euler = (tr(tgt) - l.location).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.cameras.new("c"); co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co
    cam.lens = lens; cam.clip_start = .005; co.location = tr(pos); co.rotation_euler = (tr(tgt) - tr(pos)).to_track_quat("-Z", "Y").to_euler()
    sc.render.resolution_x = RES; sc.render.resolution_y = int(RES * .625); os.makedirs(OUT, exist_ok=True)
    sc.render.filepath = os.path.join(OUT, f"bench_{nm}.png"); bpy.ops.render.render(write_still=True)
    print("BENCH", nm, "tris", tris, sc.render.filepath, flush=True)
