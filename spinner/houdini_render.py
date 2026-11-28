# houdini_render.py: reference export/spinner.usdc into a Solaris stage and render test stills with Karma.
#   hython houdini_render.py [views...] [--open 0..1] [--res 1280] [--spp 96] [--engine xpu|cpu] [--ev -3] [--tag name] [--save]
# Views: ext (front-left), rear, side, front, cabin (pilot's eye), dash, glass, tailc and podc (lamp close-ups), prop and film (the angles of ref_13 and ref_9),
# screen (down through the windshield), far and farfront (50 m away: the lamps as points).
# --open swings both doors (1 = 78 degrees).  --ev is the exposure of the sky dome (-3 day, about -9 dusk).
# --flare adds the lamps' lens flare (flare_houdini.py) as a slap comp on the render; key=value arguments after it set
# its numbers (threshold=2 streak=1.5 ...).  --sky r,g,b puts an opaque backdrop of that colour behind the car.
# --fmt exr writes EXR; --outdir sends the stills elsewhere; --lamp-atlas file and --lamp-scale n try another lamp
# atlas or strength without touching the export.
# --save also writes houdini/spinner_check.hiplc so the same network can be opened in the Houdini window.
# Stills land in renders/houdini/.  Nothing here changes the export.
import hou, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
A = sys.argv[1:]


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


HERE = os.path.dirname(os.path.abspath(__file__)).replace("\\", "/")
OPEN = opt("--open", 0.0); RES = opt("--res", 1280); SPP = opt("--spp", 96); ENG = opt("--engine", "xpu")
TAG = opt("--tag", ""); FMT = opt("--fmt", "png")
OUT = opt("--outdir", HERE + "/renders/houdini").replace("\\", "/"); os.makedirs(OUT, exist_ok=True)
SKY = opt("--sky", ""); FLARE = "--flare" in A
LAMP_ATLAS = opt("--lamp-atlas", "").replace("\\", "/"); LAMP_SCALE = opt("--lamp-scale", 0.0)
# camera position, target, focal length (mm, 36 mm wide gate).  Houdini axes: Y up, car front +Z, car's left +X.
VIEWS = {"ext": ((6.2, 2.2, 7.2), (0, .8, 0.1), 50), "rear": ((4.4, 2.3, -5.6), (0, .9, -.2), 50), "side": ((8.5, 1.2, 0), (0, .9, 0), 70),
         "front": ((0, 1.3, 8.0), (0, 1.0, 0), 60), "cabin": ((.52, 1.17, -.30), (.42, .93, 1.2), 16), "dash": ((.15, 1.12, -.25), (.50, .78, .95), 22),
         "glass": ((.52, 1.15, -.10), (.30, 1.18, 1.3), 28), "tailc": ((1.7, 1.4, -4.7), (.45, .95, -2.6), 55), "podc": ((2.7, .95, 4.7), (.75, .45, 2.5), 55),
         "screen": ((1.6, 2.2, 3.6), (.2, 1.0, .5), 50), "far": ((7, 7, -50), (0, 1, 0), 85), "farfront": ((-6, 5, 50), (0, 1, 0), 85),
         # the angles of refs/ref_13.jpg (the full-size prop from the front) and refs/ref_9.jpg (film frame, from the front)
         "prop": ((-1.40, 1.11, 3.78), (-.05, .78, 1.45), 26), "film": ((-3.45, 1.35, 14.84), (0, .6, 1.0), 85),
         # cabin fittings, close (added for the fittings pass): sticks, side console, door liner, overhead, passenger dash, pedals,
         # and outside the pod handle and the door release
         "sticks": ((.50, 1.02, -.08), (.50, .74, .56), 24), "sidecon": ((.36, 1.06, -.10), (0, .62, -.14), 22),
         "doorin": ((.22, .98, -.42), (.97, .60, -.05), 20), "overhead": ((.42, 1.0, -.30), (0, 1.46, -.30), 18),
         "dashp": ((-.45, 1.10, -.10), (-.43, .85, .87), 20), "pedals": ((.52, .60, .34), (.52, .36, 1.0), 20),
         "stickL": ((.42, .98, .12), (.82, .72, .56), 35), "seat": ((-.05, 1.05, .55), (.50, .75, -.25), 20),
         "podh": ((.12, .88, 2.62), (.63, .48, 2.08), 40), "doorh": ((2.1, .72, -.05), (1.04, .475, -.31), 50),
         # the same close-ups as render_spinner.py's cabin views (fittings pass)
         "stickLc": ((.60, .78, .22), (.82, .56, .58), 32), "stickRc": ((.47, .82, .20), (.235, .56, .58), 32), "panel": ((.34, 1.00, -.28), (0, .61, -.27), 26),
         "quadrant": ((.30, .92, -.02), (0, .60, .27), 28), "switches": ((-.30, 1.02, .42), (-.27, .85, .86), 40), "wheels": ((.52, .98, .25), (.52, .74, .60), 40),
         "seatc": ((-.34, 1.18, .40), (.46, .74, -.28), 22), "pedalc": ((.52, .66, .45), (.52, .40, 1.0), 24), "doorpull": ((.30, .95, .05), (.97, .62, .32), 18),
         "podhc": ((.25, .80, 2.55), (.64, .485, 2.085), 60), "doorhc": ((1.75, .62, -.20), (1.04, .475, -.31), 70)}
names = [a for a in A if a in VIEWS] or ["ext"]
st = hou.node("/stage")
ref = st.createNode("reference", "spinner"); ref.parm("filepath1").set(HERE + "/export/spinner.usdc"); ref.parm("primpath1").set("/spinner")
last = ref
if OPEN > 0:        # the door hinge is the prim's local X axis: add to the X of xformOp:rotateXYZ, keep the +/-15 degree Y lean
    py = st.createNode("pythonscript", "open_doors"); py.setInput(0, last)
    py.parm("python").set("from pxr import Gf\nstage = hou.pwd().editableStage()\nfor d in ('door_L', 'door_R'):\n"
                          "    a = stage.GetPrimAtPath('/spinner/spinner/' + d).GetAttribute('xformOp:rotateXYZ'); r = a.Get()\n"
                          f"    a.Set(Gf.Vec3f(r[0] + {78.0 * OPEN}, r[1], r[2]))\n")
    last = py
if LAMP_ATLAS or LAMP_SCALE:     # try another lamp atlas or strength without touching the export
    py = st.createNode("pythonscript", "lamp_test"); py.setInput(0, last)
    py.parm("python").set("from pxr import Gf, Sdf\nstage = hou.pwd().editableStage()\n"
                          "sh = stage.GetPrimAtPath('/spinner/_materials/lights/Image_Texture')\n"
                          + (f"sh.GetAttribute('inputs:file').Set(Sdf.AssetPath('{LAMP_ATLAS}'))\n" if LAMP_ATLAS else "")
                          + (f"sh.GetAttribute('inputs:scale').Set(Gf.Vec4f({LAMP_SCALE}, {LAMP_SCALE}, {LAMP_SCALE}, 1))\n" if LAMP_SCALE else ""))
    last = py
# ground
try:
    g = st.createNode("sopcreate", "ground"); g.parm("pathprefix").set("/ground")
    gr = g.node("sopnet/create").createNode("grid"); gr.parmTuple("size").set((60, 60)); gr.setDisplayFlag(True); gr.setRenderFlag(True)
    mg = st.createNode("merge"); mg.setInput(0, last); mg.setInput(1, g); last = mg
except Exception as e:
    print("no ground:", e)
dome = st.createNode("domelight", "sky"); dome.setInput(0, last)
dome.parm("xn__inputstexturefile_r3ah").set(hou.text.expandString("$HFS/houdini/pic/hdri/HDRIHaven_kiara_5_noon_2k.rat")); dome.parm("ry").set(140)
dome.parm("xn__inputsexposure_vya").set(opt("--ev", -3.0))
last = dome
if SKY:             # a backdrop the camera sees and nothing else does: an opaque sky of one colour behind the car
    py = st.createNode("pythonscript", "backdrop"); py.setInput(0, last)
    py.parm("python").set("from pxr import UsdGeom, UsdShade, Sdf, Gf\nstage = hou.pwd().editableStage()\n"
                          "s = UsdGeom.Sphere.Define(stage, '/backdrop/sky'); s.CreateRadiusAttr(400.0)\n"
                          "UsdGeom.PrimvarsAPI(s).CreatePrimvar('karma:object:rendervisibility', Sdf.ValueTypeNames.String, 'constant').Set('primary')\n"
                          "m = UsdShade.Material.Define(stage, '/backdrop/mat'); sh = UsdShade.Shader.Define(stage, '/backdrop/mat/surf')\n"
                          "sh.CreateIdAttr('UsdPreviewSurface'); sh.CreateInput('diffuseColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f(0, 0, 0))\n"
                          "sh.CreateInput('roughness', Sdf.ValueTypeNames.Float).Set(1.0); sh.CreateInput('specular', Sdf.ValueTypeNames.Float).Set(0.0)\n"
                          f"sh.CreateInput('emissiveColor', Sdf.ValueTypeNames.Color3f).Set(Gf.Vec3f({SKY}))\n"
                          "m.CreateSurfaceOutput().ConnectToSource(sh.ConnectableAPI(), 'surface'); UsdShade.MaterialBindingAPI.Apply(s.GetPrim()).Bind(m)\n")
    last = py
for nm in names:
    pos, tgt, fl = VIEWS[nm]
    cam = st.createNode("camera", "cam_" + nm); cam.setInput(0, last); cam.parm("primpath").set("/cameras/" + nm)
    rot = hou.hmath.buildRotateLookAt(hou.Vector3(pos), hou.Vector3(tgt), hou.Vector3(0, 1, 0)).extractRotates()
    cam.parmTuple("t").set(pos); cam.parmTuple("r").set(rot)
    cam.parm("focalLength").set(fl); cam.parm("horizontalAperture").set(36); cam.parm("verticalAperture").set(36 * 9 / 16)
    try: cam.parmTuple("clippingRange").set((.02, 500))
    except Exception as e: print("clip not set:", e)
    last = cam
flare_out = None
if FLARE or "--save" in A:      # the lamp flare as a slap comp block: husk runs it on the colour AOV before the picture is written
    import flare_houdini        # a saved stage always carries the block (for the viewport's slap comp button); only --flare renders with it
    fkw = {a.split("=")[0]: (tuple(float(x) for x in a.split("=")[1].split(",")) if "," in a else float(a.split("=")[1])) for a in A if "=" in a}
    flare_out = flare_houdini.build(st, **fkw)[2].path()
    if not FLARE: flare_out = None
rops = []
for nm in names:
    ks = st.createNode("karmarendersettings", "karma_" + nm); ks.setInput(0, last)
    ks.parm("camera").set("/cameras/" + nm); ks.parm("engine").set(ENG)
    ks.parm("resolutionx").set(RES)        # height follows the camera gate (16:9)
    for p in ("samplesperpixel", "pathtracedsamples"):
        if ks.parm(p): ks.parm(p).set(SPP)
    pic = f"{OUT}/h_{nm}{'_open' if OPEN > 0 else ''}{'_' + TAG if TAG else ''}.{FMT}"
    # husk clips a PNG to 0..1 before the slap comp, which kills the flare: render EXR and convert afterwards
    ks.parm("picture").set(pic[:-3] + "exr" if FLARE else pic)
    rop = st.createNode("usdrender_rop", "render_" + nm); rop.setInput(0, ks)
    if flare_out:
        rop.parm("husk_slapcomp").set(1); rop.parm("husk_sc_source1").set("cop"); rop.parm("husk_sc_cop1").set(flare_out)
    rops.append((nm, rop, pic))
st.layoutChildren()
if "--save" in A:
    last.setDisplayFlag(True)       # so the file opens showing the whole stage (car, ground, sky, cameras), not the bare reference
    os.makedirs(HERE + "/houdini", exist_ok=True); hou.hipFile.save(HERE + "/houdini/spinner_check.hiplc"); print("SAVED", hou.hipFile.path())
for nm, rop, pic in rops:
    if os.path.exists(pic): os.remove(pic)
    if "--verbose" in A and rop.parm("verbosity"): rop.parm("verbosity").set("3")
    rop.render(verbose="--verbose" in A, output_progress="--verbose" in A)
    if FLARE and FMT != "exr" and os.path.exists(pic[:-3] + "exr"):
        import subprocess
        subprocess.run([hou.text.expandString("$HFS/bin/iconvert"), pic[:-3] + "exr", pic]); os.remove(pic[:-3] + "exr")
    print("RENDERED" if os.path.exists(pic) else "NO IMAGE", pic, flush=True)
    for m in rop.errors() + rop.warnings(): print("  ", m)
