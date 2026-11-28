# assemble.py: put the baked texture sets on the model and export it for Houdini.
#   blender -b spinner.blend --python assemble.py -- [--tex textures/baked]
# Writes spinner_baked.blend, export/spinner.usdc (+ export/textures), export/spinner.fbx, export/spinner.glb.
# Each group becomes one mesh with one material (base colour, roughness, metallic, normal, emission maps); glass
# keeps a plain transmissive material.  Pivots and the parent tree are kept, so doors, wheels, levers and pedals turn
# about the right axes (see spinner_info.json).
import bpy, sys, os, shutil
HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
TEX = os.path.join(HERE, A[A.index("--tex") + 1] if "--tex" in A else "textures/baked")
EXP = os.path.join(HERE, "export"); os.makedirs(os.path.join(EXP, "textures"), exist_ok=True)
missing = []; ES = {}
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    g = o.name; me = o.data
    if g.endswith("glass"):     # transmissive, with the baked dirt: colour and roughness of the dirt, and how opaque it is
        m = bpy.data.materials.new(g); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; b.inputs["IOR"].default_value = 1.5
        def G(k, cs):
            src = os.path.join(TEX, f"{g}_{k}.png"); dst = os.path.join(EXP, "textures", os.path.basename(src)); shutil.copyfile(src, dst)
            n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(dst); n.image.colorspace_settings.name = cs; return n
        if not os.path.exists(os.path.join(TEX, f"{g}_dirt.png")): missing.append(g); continue
        nt.links.new(G("basecolor", "sRGB").outputs[0], b.inputs["Base Color"]); nt.links.new(G("roughness", "Non-Color").outputs[0], b.inputs["Roughness"])
        d = G("dirt", "Non-Color"); inv = nt.nodes.new("ShaderNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
        nt.links.new(d.outputs[0], inv.inputs[1]); nt.links.new(inv.outputs[0], b.inputs["Transmission Weight"])
        al = nt.nodes.new("ShaderNodeMapRange"); al.inputs[3].default_value = .25; al.inputs[4].default_value = 1.0
        nt.links.new(d.outputs[0], al.inputs[0]); nt.links.new(al.outputs[0], b.inputs["Alpha"])
        me.materials.clear(); me.materials.append(m)
        for p in me.polygons: p.material_index = 0
        continue
    if g in ("screens", "lights"):   # cabin displays and lamps: the atlas itself, as emission; swap the PNG to change what they show
        es = max([mm.get("emit_strength", 0) for mm in me.materials if mm] + [0]) or 3.5
        dst = os.path.join(EXP, "textures", g + ".png"); shutil.copyfile(os.path.join(HERE, "textures", g + ".png"), dst)
        m = bpy.data.materials.new(g); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(dst); n.interpolation = "Closest" if g == "screens" else "Linear"
        b.inputs["Base Color"].default_value = (.004, .004, .005, 1); b.inputs["Roughness"].default_value = .2
        for k, sock, cs in (("basecolor", "Base Color", "sRGB"), ("roughness", "Roughness", "Non-Color")):      # baked smears, prints and dust on the display faces
            src = os.path.join(TEX, f"{g}_{k}.png")
            if os.path.exists(src):
                d2 = os.path.join(EXP, "textures", os.path.basename(src)); shutil.copyfile(src, d2)
                t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(d2); t.image.colorspace_settings.name = cs; nt.links.new(t.outputs[0], b.inputs[sock])
        nt.links.new(n.outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = es; m["emit_strength"] = es; ES[g] = es
        me.materials.clear(); me.materials.append(m); me.uv_layers["atlas"].name = "UVMap"
        for p in me.polygons: p.material_index = 0
        continue
    f = lambda k: os.path.join(TEX, f"{g}_{k}.png")
    if not os.path.exists(f("basecolor")): missing.append(g); continue
    es = max([mm.get("emit_strength", 0) for mm in me.materials if mm] + [0])
    m = bpy.data.materials.new(g); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]

    def T(k, cs, y):
        dst = os.path.join(EXP, "textures", os.path.basename(f(k))); shutil.copyfile(f(k), dst)
        n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(dst); n.image.colorspace_settings.name = cs; n.location = (-600, y); return n
    nt.links.new(T("basecolor", "sRGB", 400).outputs[0], b.inputs["Base Color"])
    nt.links.new(T("roughness", "Non-Color", 100).outputs[0], b.inputs["Roughness"])
    nt.links.new(T("metallic", "Non-Color", -200).outputs[0], b.inputs["Metallic"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(T("normal", "Non-Color", -500).outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    if es > 0 and os.path.exists(f("emission")):
        nt.links.new(T("emission", "sRGB", -800).outputs[0], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = es; ES[g] = es
    me.materials.clear(); me.materials.append(m)
    for p in me.polygons: p.material_index = 0
    if "atlas" in me.uv_layers: me.uv_layers.remove(me.uv_layers["atlas"])
    me.uv_layers["UVMap"].active_render = True
if missing: print("MISSING BAKES", missing); sys.exit(1)
for m in [m for m in bpy.data.materials if m.users == 0]: bpy.data.materials.remove(m)
# faces with more than four sides are split for the exports (Houdini and glTF tangents want none); quads stay
for o in [o for o in bpy.data.objects if o.type == "MESH"]:
    md = o.modifiers.new("tri", "TRIANGULATE"); md.min_vertices = 5; md.keep_custom_normals = True
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_apply(modifier=md.name)
# the wear field's lookup attributes are for the bakes only: they do not go into the exports
for me in bpy.data.meshes:
    for nm in ("cabin", "rest_p"):
        if nm in me.attributes: me.attributes.remove(me.attributes[nm])
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "spinner_baked.blend"))
bpy.ops.object.select_all(action="SELECT")
bpy.ops.wm.usd_export(filepath=os.path.join(EXP, "spinner.usdc"), selected_objects_only=False, export_materials=True, export_textures_mode="KEEP", relative_paths=True,
                      export_uvmaps=True, export_normals=True, generate_preview_surface=True, root_prim_path="/spinner_asset",
                      # Houdini stages are Y up: without this the car arrives lying on its tail.  Front becomes +Z, left +X.
                      convert_orientation=True, export_global_forward_selection="NEGATIVE_Z", export_global_up_selection="Y")
# ---- make the USD right for Karma (found by opening it in Houdini: houdini_check.py, houdini_render.py) -------------------
# 1. Blender's exporter drops Emission Strength, so lamps and screens came in at a fraction of their brightness:
#    it goes back as the scale of the emission texture.
# 2. UsdPreviewSurface has no transmission, so the glass came in as an opaque sheet and the cabin was black: every glass
#    material also gets a MaterialX standard_surface (Karma uses it, other renderers keep the preview surface) that is
#    clear glass where the baked dirt map is 0 and the dirt's own colour and roughness where it is 1.
from pxr import Usd, UsdShade, Sdf
st = Usd.Stage.Open(os.path.join(EXP, "spinner.usdc"))
FL, C3 = Sdf.ValueTypeNames.Float, Sdf.ValueTypeNames.Color3f
for prim in list(st.Traverse()):
    if not prim.IsA(UsdShade.Material): continue
    name = prim.GetName(); tex = {}
    for c in Usd.PrimRange(prim):
        sh = UsdShade.Shader(c)
        if sh and sh.GetIdAttr().Get() == "UsdUVTexture": tex[os.path.basename(sh.GetInput("file").Get().path)] = sh
    es = ES.get(name, 0)
    for fn, sh in tex.items():
        if es and (fn.endswith("_emission.png") or fn in ("screens.png", "lights.png")):
            sh.CreateInput("scale", Sdf.ValueTypeNames.Float4).Set((es, es, es, 1.0))
    if name.endswith("glass"):
        P = prim.GetPath()
        def node(n, nid):
            s = UsdShade.Shader.Define(st, P.AppendChild(n)); s.CreateIdAttr(nid); return s
        uv = node("mx_st", "ND_geompropvalue_vector2"); uv.CreateInput("geomprop", Sdf.ValueTypeNames.String).Set("st")
        uvo = uv.CreateOutput("out", Sdf.ValueTypeNames.Float2)
        def img(k, color):
            s = node("mx_" + k, "ND_image_color3" if color else "ND_image_float")
            a = s.CreateInput("file", Sdf.ValueTypeNames.Asset); a.Set(tex[f"{name}_{k}.png"].GetInput("file").Get())
            a.GetAttr().SetColorSpace("srgb_texture" if color else "raw")
            s.CreateInput("texcoord", Sdf.ValueTypeNames.Float2).ConnectToSource(uvo)
            return s.CreateOutput("out", C3 if color else FL)
        dirt = img("dirt", False)
        clear = node("mx_clear", "ND_subtract_float"); clear.CreateInput("in1", FL).Set(1.0); clear.CreateInput("in2", FL).ConnectToSource(dirt)
        ss = node("mx_surface", "ND_standard_surface_surfaceshader")
        ss.CreateInput("base", FL).Set(1.0); ss.CreateInput("base_color", C3).ConnectToSource(img("basecolor", True))
        ss.CreateInput("specular", FL).Set(1.0); ss.CreateInput("specular_IOR", FL).Set(1.5)
        ss.CreateInput("specular_roughness", FL).ConnectToSource(img("roughness", False))
        ss.CreateInput("transmission", FL).ConnectToSource(clear.CreateOutput("out", FL))
        UsdShade.Material(prim).CreateSurfaceOutput("mtlx").ConnectToSource(ss.CreateOutput("out", Sdf.ValueTypeNames.Token))
st.GetRootLayer().Save()
print("USD patched for Karma: emission scale", ES, "glass", [p.GetName() for p in st.Traverse() if p.IsA(UsdShade.Material) and p.GetName().endswith("glass")])
bpy.ops.export_scene.fbx(filepath=os.path.join(EXP, "spinner.fbx"), use_selection=False, object_types={"MESH", "EMPTY"}, path_mode="RELATIVE", mesh_smooth_type="FACE",
                         add_leaf_bones=False, bake_anim=False, axis_forward="-Z", axis_up="Y")
bpy.ops.export_scene.gltf(filepath=os.path.join(EXP, "spinner.glb"), export_format="GLB", export_apply=True, export_yup=True, export_tangents=True)
print("EXPORTED", os.listdir(EXP))
