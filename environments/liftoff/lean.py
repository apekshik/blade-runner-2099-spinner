# lean.py <in folder> <out folder> <first> <last> [smoke voxel=.11] [heat voxel=.09]: the simulation's VDBs made small
# enough to send to the farm.  The smoke ("density") and the heat are resampled to coarser grids; the flame keeps
# the simulation's own.  At .11 and .09 a frame of 29 MB comes to about 6.
# (The smoke simulation of 2026-11-28 is 10 million smoke voxels a frame at .06 m, 30 MB a frame; hardly any of it
# is faint, so leaving out thin smoke saves a tenth and no more.)  Half floats.  Skips frames already written.
# The litter's files (debris.json, debris.####.bin) are copied across as they are.
#   hython lean.py vdb/smoke vdb/smoke_lean 52 432
import hou, os, sys, time, shutil, glob
src, dst, f0, f1 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); vox = float(sys.argv[5]) if len(sys.argv) > 5 else .11; hvox = float(sys.argv[6]) if len(sys.argv) > 6 else .09
os.makedirs(dst, exist_ok=True)
g = hou.node("/obj").createNode("geo"); f = g.createNode("file"); f.parm("file").set(os.path.abspath(src).replace("\\", "/") + "/liftoff.$F4.vdb")
a = g.createNode("vdbresample"); a.setInput(0, f); a.parm("group").set("@name=density"); a.parm("mode").set("voxelsizeonly"); a.parm("voxelsize").set(vox); a.parm("order").set("linear")
b = g.createNode("vdbresample"); b.setInput(0, a); b.parm("group").set("@name=temperature"); b.parm("mode").set("voxelsizeonly"); b.parm("voxelsize").set(hvox); b.parm("order").set("linear")
h = g.createNode("python"); h.setInput(0, b)
h.parm("python").set('''
geo = hou.pwd().geometry()
for pr in geo.prims():
    if pr.type() == hou.primType.VDB: pr.setIntrinsicValue("vdb_is_saved_as_half_float", 1)
''')
t0 = time.time()
for fr in range(f0, f1 + 1):
    out = "%s/liftoff.%04d.vdb" % (dst, fr)
    if os.path.exists(out) or not os.path.exists("%s/liftoff.%04d.vdb" % (src, fr)): continue
    hou.setFrame(fr); geo = h.geometry(); geo.saveToFile(out + ".tmp.vdb"); os.replace(out + ".tmp.vdb", out)
    if fr % 20 == 0 or fr == f1: print("frame", fr, [(p.attribValue("name"), p.intrinsicValue("activevoxelcount")) for p in geo.prims()], "%.1f MB" % (os.path.getsize(out) / 1e6), "%.0f s" % (time.time() - t0), flush=True)
for p in glob.glob(os.path.join(src, "debris.*")):
    q = os.path.join(dst, os.path.basename(p))
    if not os.path.exists(q): shutil.copy2(p, q)
print("LEAN DONE")
