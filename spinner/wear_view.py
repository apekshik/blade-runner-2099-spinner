# wear_view.py: where the cabin's dirt field puts things, as flat colour (a quick local check before any bake is paid for).
#   blender -b spinner.blend --python wear_view.py -- [view ...]      -> renders/wear/wear_a_<view>.png, wear_b_<view>.png
# wear_a: red = staining (AnyWreck's rust), green = grime, blue = edge wear.  wear_b: red = run marks, green = soil, blue = wet.
# Grey is a cabin surface the field says is clean; black is anything outside the cabin.
import bpy, sys, os
from mathutils import Vector as V
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import materials
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
INSIDE = {"pilot": ((-.40, .50, 1.17), (.75, .42, .88), 17), "passenger": ((-.40, -.48, 1.17), (.75, -.05, .86), 17), "seat": ((.40, -.34, 1.18), (-.28, .46, .74), 22),
          "doorin": ((.05, .30, .95), (.32, .97, .62), 18), "console": ((-.25, .10, 1.12), (.62, .12, .70), 22), "pedals": ((.45, .52, .66), (1.0, .52, .40), 24)}
want = [a for a in A if a in INSIDE] or ["pilot", "seat", "doorin"]
OUT = os.path.join(HERE, "renders", "wear"); os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene; sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as e: print("gpu off", e)
sc.cycles.samples = 6; sc.cycles.use_denoising = False; sc.view_settings.view_transform = "Standard"
sc.render.resolution_x = 960; sc.render.resolution_y = 600
w = bpy.data.worlds.new("w"); sc.world = w
for o in sc.objects:
    if o.type == "MESH" and o.name.endswith("glass"): o.hide_render = True
ng = materials.wear_group()
mats = {}
for which, ch in (("a", ("rust", "grime", "edge")), ("b", ("streak", "soil", "wet"))):
    m = bpy.data.materials.new("wear_" + which); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    g = nt.nodes.new("ShaderNodeGroup"); g.node_tree = ng
    c = nt.nodes.new("ShaderNodeCombineColor")
    for i, nm in enumerate(ch): nt.links.new(g.outputs[nm], c.inputs[i])
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "ADD"; mx.inputs[0].default_value = 1; mx.inputs[6].default_value = (.12, .12, .12, 1)
    nt.links.new(c.outputs[0], mx.inputs[7])
    on = nt.nodes.new("ShaderNodeMix"); on.data_type = "RGBA"; nt.links.new(g.outputs["on"], on.inputs[0]); on.inputs[6].default_value = (0, 0, 0, 1); nt.links.new(mx.outputs[2], on.inputs[7])
    e = nt.nodes.new("ShaderNodeEmission"); nt.links.new(on.outputs[2], e.inputs[0]); o_ = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(e.outputs[0], o_.inputs[0])
    mats[which] = m
cam = bpy.data.cameras.new("cam"); co = bpy.data.objects.new("cam", cam); sc.collection.objects.link(co); sc.camera = co
for which, m in mats.items():
    for o in sc.objects:
        if o.type == "MESH":
            for i in range(len(o.data.materials)): o.data.materials[i] = m
    for v in want:
        pos, tgt, lens = INSIDE[v]
        pos = V((pos[1], -pos[0], pos[2])); tgt = V((tgt[1], -tgt[0], tgt[2])); d = (pos - tgt).normalized()
        cam.lens = lens; cam.sensor_width = 36; cam.clip_start = .01
        co.location = pos; co.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"wear_{which}_{v}.png"); bpy.ops.render.render(write_still=True); print("WROTE", sc.render.filepath, flush=True)
