# recomp.py: flare and grade a finished render again from its EXRs, without rendering (compositing only, runs locally).
#   blender -b --factory-startup --python recomp.py -- <dir> <set>_<view> <out.png> exposure=-.3 look="AgX - Medium High Contrast" gain=1.03,.99,.92 lift=.008,.004,0 [flare key=value ...]
# Reads <dir>/<name>.exr and, if it is there, <dir>/<name>_lamps.exr as the flare's source.
import bpy, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flare
A = sys.argv[sys.argv.index("--") + 1:]; d, name, out = A[0], A[1], A[2]; view = {}; grade = {}; kw = {}
for a in A[3:]:
    k, v = a.split("=", 1)
    if k in ("look", "view_transform"): view[k] = v
    elif k in ("exposure", "gamma"): view[k] = float(v)
    elif k in ("gain", "lift"): grade[k] = tuple(float(x) for x in v.split(","))
    else: kw[k] = tuple(float(x) for x in v.split(",")) if "," in v else float(v)
src = os.path.join(d, name + "_lamps.exr")
ok = flare.comp(os.path.abspath(os.path.join(d, name + ".exr")), os.path.abspath(out), view, grade or None, source=os.path.abspath(src) if os.path.exists(src) else None, **kw)
print("WROTE" if ok else "NO IMAGE", out)
