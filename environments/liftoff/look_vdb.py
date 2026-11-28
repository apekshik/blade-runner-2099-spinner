# look_vdb.py: a look at the simulation without rendering.  For chosen frames, the grids' sizes and peaks, and a
# picture of each grid seen from the side (along the street) and from above, brightest value along the line of sight.
#   blender -b --factory-startup --python look_vdb.py -- vdb/<name> out.png 60 80 100 ...
import bpy, sys, os, numpy as np, openvdb
A = sys.argv[sys.argv.index("--") + 1:]; d, out, frames = A[0], A[1], [int(x) for x in A[2:]]
rows = []
for f in frames:
    p = os.path.join(d, f"liftoff.{f:04d}.vdb"); tiles = []
    if not os.path.exists(p): print(f, "no file"); continue
    grids = openvdb.readAll(p)[0] if hasattr(openvdb, "readAll") else []
    for g in grids:
        lo, hi = g.evalActiveVoxelBoundingBox(); dim = [hi[i] - lo[i] + 1 for i in range(3)]; vs = g.transform.voxelSize()[0]
        a = np.zeros(dim, np.float32); g.copyToArray(a, ijk=lo)
        w0 = g.transform.indexToWorld(lo); w1 = g.transform.indexToWorld(hi)
        print(f, g.name, type(g).__name__, "active", g.activeVoxelCount(), "dim", dim, "voxel %.3f" % vs, "max %.3f" % a.max(), "sum %.0f" % a.sum(), "world", [round(x, 2) for x in w0], [round(x, 2) for x in w1], flush=True)
        if g.name in ("density", "temperature"):
            for ax in (2, 1):                                # along Houdini z (the street), then from above
                im = a.max(axis=ax); im = im.T[::-1] if ax == 2 else im.T
                canvas = np.zeros((160, 320), np.float32); h, w = min(160, im.shape[0]), min(320, im.shape[1]); canvas[160 - h:, :w] = im[im.shape[0] - h:, :w] / max(1e-6, (2.0 if g.name == "temperature" else 1.0)); tiles.append(canvas)
    if tiles: rows.append(np.concatenate(tiles, 1))
if rows:
    w = max(r.shape[1] for r in rows); img = np.concatenate([np.pad(r, ((0, 4), (0, w - r.shape[1]))) for r in rows], 0)[::-1]
    px = np.ones(img.shape + (4,), np.float32); px[..., :3] = np.clip(img, 0, 1)[..., None] ** .5
    im = bpy.data.images.new("look", img.shape[1], img.shape[0]); im.pixels.foreach_set(px.reshape(-1)); im.filepath_raw = os.path.abspath(out); im.file_format = "PNG"; im.save(); print("WROTE", out)
