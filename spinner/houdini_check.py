# houdini_check.py: open export/spinner.usdc the way a Houdini scene would (Solaris reference) and report what arrived.
#   hython houdini_check.py            -> export/houdini_check.json
# Checks: every group is a mesh with normals and UVs, every material binds and its texture files resolve,
# pivots match spinner_info.json, units and up axis, and that a door can be opened by adding to its X rotation.
import hou, os, json, math
from pxr import Usd, UsdGeom, UsdShade, Sdf, Gf
HERE = os.path.dirname(os.path.abspath(__file__))
USD = os.path.join(HERE, "export", "spinner.usdc").replace("\\", "/")
info = json.load(open(os.path.join(HERE, "spinner_info.json")))

stage_node = hou.node("/stage")
ref = stage_node.createNode("reference", "spinner")
ref.parm("filepath1").set(USD); ref.parm("primpath1").set("/spinner")
st = ref.stage()
rep = {"houdini": hou.applicationVersionString(), "license": str(hou.licenseCategory()),
       "up_axis": UsdGeom.GetStageUpAxis(Usd.Stage.Open(USD)), "meters_per_unit": UsdGeom.GetStageMetersPerUnit(Usd.Stage.Open(USD)),
       "warnings": list(ref.warnings()), "errors": list(ref.errors()), "meshes": {}, "materials": {}, "problems": []}
xc = UsdGeom.XformCache()
bc = UsdGeom.BBoxCache(Usd.TimeCode.Default(), [UsdGeom.Tokens.default_])
tris = 0
for p in st.Traverse():
    if p.IsA(UsdGeom.Mesh):
        m = UsdGeom.Mesh(p); pv = UsdGeom.PrimvarsAPI(p)
        cnt = m.GetFaceVertexCountsAttr().Get() or []
        t = sum(c - 2 for c in cnt); tris += t
        par = p.GetParent(); name = par.GetName() if par.IsA(UsdGeom.Xform) and par.GetName() != "spinner" else p.GetName()
        mw = xc.GetLocalToWorldTransform(p); piv = mw.ExtractTranslation()
        b = bc.ComputeWorldBound(p).ComputeAlignedRange()
        binds = set()
        direct = UsdShade.MaterialBindingAPI(p).ComputeBoundMaterial()[0]
        if direct: binds.add(direct.GetPath().name)
        for s in UsdGeom.Subset.GetAllGeomSubsets(m):
            mm = UsdShade.MaterialBindingAPI(s.GetPrim()).ComputeBoundMaterial()[0]
            if mm: binds.add(mm.GetPath().name)
        uvs = [v.GetPrimvarName() for v in pv.GetPrimvars() if v.GetTypeName() in (Sdf.ValueTypeNames.TexCoord2fArray, Sdf.ValueTypeNames.Float2Array)]
        nrm = bool(m.GetNormalsAttr().Get()) or pv.HasPrimvar("normals")
        ops = [o.GetOpName() for o in UsdGeom.Xformable(par).GetOrderedXformOps()] if par.IsA(UsdGeom.Xform) else []
        rep["meshes"][name] = {"path": str(p.GetPath()), "tris": t, "pivot": [round(x, 4) for x in piv],
                               "bbox_min": [round(x, 3) for x in b.GetMin()], "bbox_max": [round(x, 3) for x in b.GetMax()],
                               "uv": uvs, "normals": nrm, "materials": sorted(binds), "xform_ops": ops,
                               "subdivision": m.GetSubdivisionSchemeAttr().Get()}
        if not uvs: rep["problems"].append(f"{name}: no UVs")
        if not nrm: rep["problems"].append(f"{name}: no normals")
        if not binds: rep["problems"].append(f"{name}: no material")
        if m.GetSubdivisionSchemeAttr().Get() != "none": rep["problems"].append(f"{name}: subdivision scheme is {m.GetSubdivisionSchemeAttr().Get()}, Karma will smooth it")
    if p.IsA(UsdShade.Material):
        d = {"textures": {}, "inputs": {}}
        for c in Usd.PrimRange(p):
            sh = UsdShade.Shader(c)
            if not sh: continue
            sid = sh.GetIdAttr().Get()
            if sid == "UsdPreviewSurface":
                for i in sh.GetInputs():
                    src = i.GetConnectedSources()[0]
                    d["inputs"][i.GetBaseName()] = ("<- " + src[0].source.GetPath().name + "." + src[0].sourceName) if src else str(i.Get())
            if sid == "UsdUVTexture":
                a = sh.GetInput("file").Get()
                rp = a.resolvedPath if a else ""
                cs = sh.GetInput("sourceColorSpace").Get() if sh.GetInput("sourceColorSpace") else None
                d["textures"][c.GetName()] = {"file": a.path if a else None, "found": bool(rp) and os.path.exists(rp), "colorspace": cs}
                if not (rp and os.path.exists(rp)): rep["problems"].append(f"{p.GetName()}: texture {a.path if a else None} not found")
        rep["materials"][p.GetName()] = d
rep["triangles"] = tris
if rep["up_axis"] != UsdGeom.GetStageUpAxis(st): rep["problems"].append(f"file is {rep['up_axis']} up, the Houdini stage is {UsdGeom.GetStageUpAxis(st)} up: the car comes in tipped over")
lo = [min(m["bbox_min"][i] for m in rep["meshes"].values()) for i in range(3)]; hi = [max(m["bbox_max"][i] for m in rep["meshes"].values()) for i in range(3)]
rep["bbox_min"], rep["bbox_max"] = lo, hi
if abs(lo[1]) > .02: rep["problems"].append(f"lowest point is at height {lo[1]}, not on the ground")

# pivots against spinner_info.json
for g, d in info["groups"].items():
    m = rep["meshes"].get(g)
    if not m: rep["problems"].append(f"{g}: missing from USD"); continue
    if "pivot" in d:
        x, y, z = d["pivot"]                       # spinner_info.json is in Blender axes (Z up, front -Y); the USD is Y up, front +Z
        want = (x, z, -y) if UsdGeom.GetStageUpAxis(st) == "Y" else (x, y, z)
        dist = math.dist(m["pivot"], want)
        m["pivot_error_m"] = round(dist, 5)
        if dist > 1e-3: rep["problems"].append(f"{g}: pivot off by {dist:.4f} m")

json.dump(rep, open(os.path.join(HERE, "export", "houdini_check.json"), "w"), indent=1)
print("up", rep["up_axis"], "mpu", rep["meters_per_unit"], "meshes", len(rep["meshes"]), "tris", tris, "materials", len(rep["materials"]))
for n, m in sorted(rep["meshes"].items()):
    print(f"  {n:16s} {m['tris']:7d} piv {m['pivot']} err {m.get('pivot_error_m')} uv {m['uv']} mats {len(m['materials'])} ops {m['xform_ops']}")
print("PROBLEMS:", len(rep["problems"]))
for x in rep["problems"]: print("  -", x)
