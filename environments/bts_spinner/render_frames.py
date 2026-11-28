"""Render frames of an animated studio .blend to <out>/f_####.png: Cycles on the GPU (OptiX), or a quick grey
viewport-style check with Workbench.
  blender -b studio/<shot>.blend --python render_frames.py -- <a> <b> <out> [--step N] [--spp N] [--scale PCT] [--workbench] [--tag name]
The farm does not use this file: studio.py builds a shot and renders its frames in one go.  This one renders a saved
studio/<shot>.blend on the machine it is run on.
"""
import os
import sys

import bpy

A = sys.argv[sys.argv.index('--') + 1:]
a, b, out = int(A[0]), int(A[1]), A[2]
step = int(A[A.index('--step') + 1]) if '--step' in A else 1
tag = A[A.index('--tag') + 1] if '--tag' in A else 'f'
sc = bpy.context.scene
if '--workbench' in A:
    sc.render.engine = 'BLENDER_WORKBENCH'
    sc.display.shading.light = 'STUDIO'
    sc.display.shading.color_type = 'MATERIAL'
    sc.display.shading.show_shadows = False
    sc.view_settings.view_transform = 'Standard'
else:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'OPTIX'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == 'OPTIX'
    sc.cycles.device = 'GPU'
    sc.cycles.denoiser = 'OPTIX'
if '--spp' in A:
    sc.cycles.samples = int(A[A.index('--spp') + 1])
if '--scale' in A:
    sc.render.resolution_percentage = int(A[A.index('--scale') + 1])
os.makedirs(out, exist_ok=True)
import time
for f in range(a, b + 1, step):
    t0 = time.time()
    sc.frame_set(f)
    sc.render.filepath = os.path.join(out, f'{tag}_{f:04d}.png')
    bpy.ops.render.render(write_still=True)
    print('rendered', f, round(time.time() - t0, 1), 's', flush=True)
