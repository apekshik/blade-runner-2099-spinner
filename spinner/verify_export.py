# verify_export.py: re-import export/spinner.usdc and export/spinner.glb into empty scenes and count what came through.
#   blender -b --factory-startup --python verify_export.py
import bpy, os, json
HERE = os.path.dirname(os.path.abspath(__file__))
info = json.load(open(os.path.join(HERE, "spinner_info.json")))
rep = {}
for kind, path in (("usd", "export/spinner.usdc"), ("glb", "export/spinner.glb"), ("fbx", "export/spinner.fbx")):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    p = os.path.join(HERE, path)
    if kind == "usd": bpy.ops.wm.usd_import(filepath=p)
    elif kind == "glb": bpy.ops.import_scene.gltf(filepath=p)
    else: bpy.ops.import_scene.fbx(filepath=p)
    meshes = [o for o in bpy.data.objects if o.type == "MESH"]; tris = 0; tex = 0; lo = [1e9] * 3; hi = [-1e9] * 3
    for o in meshes:
        o.data.calc_loop_triangles(); tris += len(o.data.loop_triangles)
        for v in o.bound_box:
            w = o.matrix_world @ __import__("mathutils").Vector(v)
            for i in range(3): lo[i] = min(lo[i], w[i]); hi[i] = max(hi[i], w[i])
    for m in bpy.data.materials:
        if m.node_tree: tex += sum(1 for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and n.image.size[0] > 0)
    names = sorted(o.name.split(".")[0] for o in meshes)
    rep[kind] = dict(meshes=len(meshes), triangles=tris, materials=len([m for m in bpy.data.materials if m.users]), image_textures=tex,
                     size=[round(hi[i] - lo[i], 3) for i in range(3)], missing=[g for g in info["groups"] if not any(g in n for n in names)])
    print(kind.upper(), rep[kind], flush=True)
json.dump(rep, open(os.path.join(HERE, "export", "verify.json"), "w"), indent=1)
