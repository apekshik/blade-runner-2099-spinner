# framecheck.py: where the stage falls in the camera frame at three frames of a studio .blend (0 = bottom edge, 1 = top;
# captions use the top 15%).  blender -b studio/<shot>.blend --python framecheck.py
# (studio/<shot>.blend is what `studio.py -- <shot>` saves when run without --render.)
# Measured at the middle of the stage box, so for a set with far pieces read it as a guide, not a proof.
import bpy, sys, numpy as np
from mathutils import Vector as V
sc = bpy.context.scene; cam = sc.camera
for f in (int(sc.frame_end * .45), int(sc.frame_end * .7), sc.frame_end):
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    lo = np.full(3, 1e18); hi = -lo
    for o in sc.objects:
        if o.type != 'MESH' or o.name in ('floor', 'worker'): continue
        me = o.evaluated_get(dg).to_mesh()
        if not len(me.vertices): continue
        co = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', co)
        m = np.array(o.matrix_world); w = co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]
        lo = np.minimum(lo, w.min(0)); hi = np.maximum(hi, w.max(0))
    fwd = cam.matrix_world.to_3x3() @ V((0, 0, -1))
    c = (lo + hi) / 2 if hi[0] > -1e17 else None
    print('CAM f', f, 'loc', [round(x, 1) for x in cam.location], 'fwd', [round(x, 3) for x in fwd], 'shift', cam.data.shift_y, 'lens', cam.data.lens,
          'stage lo', np.round(lo, 1) if c is not None else None, 'hi', np.round(hi, 1) if c is not None else None)
    if c is not None:
        # where the stage centre and its top and bottom fall in the frame (0 = bottom, 1 = top)
        from bpy_extras.object_utils import world_to_camera_view
        for name, p in (('centre', c), ('top', (c[0], c[1], hi[2])), ('bottom', (c[0], c[1], lo[2]))):
            v = world_to_camera_view(sc, cam, V(p)); print('   ', name, 'x', round(v.x, 3), 'y', round(v.y, 3))
