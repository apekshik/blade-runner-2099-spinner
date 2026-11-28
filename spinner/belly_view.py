# belly_view.py: the underside of the car, seen from straight below, as a quick solid-view check (local, seconds).
#   blender -b spinner.blend --python belly_view.py          -> renders/belly_check.png
#   blender -b spinner_baked.blend --python belly_view.py -- tex   -> renders/belly_check_tex.png, with the baked colour maps  (front of the car to the left or right: the thin slots are the front)
# The check views in render_spinner.py stand the car on a floor, which hides the belly; this one has no floor.
import bpy, math, os
sc = bpy.context.scene
cam = bpy.data.objects.new("belly_cam", bpy.data.cameras.new("belly_cam")); sc.collection.objects.link(cam)
cam.data.type = "ORTHO"; cam.data.ortho_scale = 6.4; cam.location = (-.3, 0, -6); cam.rotation_euler = (math.pi, 0, math.pi / 2)
sc.camera = cam
sc.render.engine = "BLENDER_WORKBENCH"; sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "TEXTURE" if "tex" in __import__("sys").argv else "SINGLE"; sh.single_color = (.62, .62, .62); sh.show_cavity = True; sh.show_shadows = False
try: sh.cavity_type = "BOTH"; sh.show_object_outline = True
except Exception as e: print("shading:", e)
sc.render.film_transparent = False
if sc.world is None: sc.world = bpy.data.worlds.new("w")
sc.world.color = (.02, .02, .02)
out = os.path.join(os.path.dirname(bpy.data.filepath), "renders", "belly_check_tex.png" if "tex" in __import__("sys").argv else "belly_check.png")
sc.render.filepath = out; bpy.ops.render.render(write_still=True); print("WROTE", out)
