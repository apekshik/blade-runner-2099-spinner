# bake.py: bake one group's procedural surface to a texture set (base colour, roughness, metallic, normal, emission).
#   blender -b spinner.blend --python bake.py -- <group> [--size 2048] [--spp 24] --out <dir>
# Reads the bk_col / bk_rough / bk_metal / bk_emit reroutes that materials.py leaves in every material.
# One job per group on the render farm; needs nothing from the network.  Exits non-zero if a map is missing.
import bpy, sys, os
A = sys.argv[sys.argv.index("--") + 1:]


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


GRP = A[0]; SIZE = opt("--size", 2048); SPP = opt("--spp", 24); OUT = opt("--out", "baked")
os.makedirs(OUT, exist_ok=True)
sc = bpy.context.scene; sc.render.engine = "CYCLES"
try:
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception as e:
    print("gpu off:", e)
sc.cycles.samples = SPP; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False
o = bpy.data.objects[GRP]
for x in sc.objects: x.hide_render = x is not o
# the displays keep the layout of their atlas: only the dirt on their faces is baked (colour and roughness)
o.data.uv_layers.active = o.data.uv_layers["atlas" if GRP == "screens" else "UVMap"]
bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o

GLASS = GRP.endswith("glass")
mats = [m for m in o.data.materials if m and (GLASS or not m.get("is_glass"))]
has_emit = any(m.get("emit_strength", 0) > 0 for m in mats)
state = {}
for m in mats:
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    tex = nt.nodes.new("ShaderNodeTexImage"); tex.name = "bk_target"; nt.nodes.active = tex
    em = nt.nodes.new("ShaderNodeEmission")
    state[m.name] = (nt, out, tex, em, nt.nodes["bsdf"])


def run(name, src, cs):
    im = bpy.data.images.new(f"{GRP}_{name}", SIZE, SIZE, alpha=False); im.colorspace_settings.name = cs
    for nt, out, tex, em, bsdf in state.values():
        tex.image = im; nt.nodes.active = tex
        for l in list(out.inputs[0].links): nt.links.remove(l)
        if src == "normal": nt.links.new(bsdf.outputs[0], out.inputs[0])
        else:
            for l in list(em.inputs[0].links): nt.links.remove(l)
            nt.links.new(nt.nodes[src].outputs[0], em.inputs[0]); nt.links.new(em.outputs[0], out.inputs[0])
    bpy.ops.object.bake(type="NORMAL" if src == "normal" else "EMIT", margin=8, margin_type="EXTEND", normal_space="TANGENT", use_clear=True)
    p = os.path.join(OUT, f"{GRP}_{name}.png"); im.filepath_raw = p; im.file_format = "PNG"; im.save()
    print("BAKED", p, flush=True)
    return p


if GRP == "screens":
    done = [run("basecolor", "bk_col", "sRGB"), run("roughness", "bk_rough", "Non-Color")]
elif GLASS:
    done = [run("basecolor", "bk_col", "sRGB"), run("roughness", "bk_rough", "Non-Color"), run("dirt", "bk_dirt", "Non-Color")]
else:
    done = [run("basecolor", "bk_col", "sRGB"), run("roughness", "bk_rough", "Non-Color"), run("metallic", "bk_metal", "Non-Color"), run("normal", "normal", "Non-Color")]
    if has_emit: done.append(run("emission", "bk_emit", "sRGB"))
if not all(os.path.exists(p) and os.path.getsize(p) > 1000 for p in done): sys.exit(1)
