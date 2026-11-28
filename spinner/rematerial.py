# rematerial.py: rebuild every shader in spinner.blend from materials.py and save, without rebuilding the model.
#   blender -b spinner.blend --python rematerial.py
# For tuning the surface pass (the cabin dirt in particular): the meshes, UVs and the wear field are left as they are.
import bpy, sys, os
sys.path.insert(0, os.path.dirname(bpy.data.filepath))
ng = bpy.data.node_groups.get("cabin_wear")
if ng: bpy.data.node_groups.remove(ng)
import materials
materials.apply({m.name[len("spinner_"):]: m for m in bpy.data.materials if m.name.startswith("spinner_") and "." not in m.name})
bpy.ops.wm.save_mainfile(); print("REAPPLIED")
