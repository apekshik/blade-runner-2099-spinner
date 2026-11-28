# web_glb.py: a repository-sized copy of the finished model, export/spinner_web.glb.
#   blender -b spinner_baked.blend --python web_glb.py            (after assemble.py)
#   blender -b --factory-startup --python web_glb.py -- check     (imports it again, counts, writes renders/web_glb_check.png)
# assemble.py's export/spinner.glb carries every map as a 4K or 2K PNG and is about 170 MB, over what a git host takes
# as one file. This one is the same meshes, pivots and materials with the maps as JPEG (none of them has an alpha
# channel) and the geometry Draco-compressed. Nothing in spinner_baked.blend is changed or saved.
import bpy, os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "export", "spinner_web.glb")
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

if "check" in A:
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=OUT)
    dg = bpy.context.evaluated_depsgraph_get()
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    tris = 0
    for o in meshes:
        m = o.evaluated_get(dg).to_mesh(); m.calc_loop_triangles(); tris += len(m.loop_triangles)
    imgs = [i for i in bpy.data.images if i.size[0] > 0]
    lo = [min((o.matrix_world @ v.co)[k] for o in meshes for v in o.data.vertices) for k in range(3)]
    hi = [max((o.matrix_world @ v.co)[k] for o in meshes for v in o.data.vertices) for k in range(3)]
    print("CHECK", json.dumps({"mb": round(os.path.getsize(OUT) / 1e6, 1), "meshes": len(meshes), "tris": tris, "materials": len(bpy.data.materials),
                               "images": len(imgs), "largest_image": max(i.size[0] for i in imgs), "size_m": [round(hi[k] - lo[k], 3) for k in range(3)]}))
    import mathutils
    sc = bpy.context.scene
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
    c = mathutils.Vector([(lo[k] + hi[k]) / 2 for k in range(3)]); r = max(hi[k] - lo[k] for k in range(3))
    cam.location = c + mathutils.Vector((r * 0.95, -r * 1.05, r * 0.5)); cam.data.lens = 50
    cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "TEXTURE"
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900
    sc.render.filepath = os.path.join(HERE, "renders", "web_glb_check.png"); sc.render.use_stamp = False
    bpy.ops.render.render(write_still=True)
else:
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", export_apply=True, export_yup=True, export_tangents=False,
                              export_image_format="JPEG", export_image_quality=88,
                              export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
                              export_draco_position_quantization=14, export_draco_normal_quantization=10, export_draco_texcoord_quantization=12)
    print("WEB GLB", round(os.path.getsize(OUT) / 1e6, 1), "MB")
