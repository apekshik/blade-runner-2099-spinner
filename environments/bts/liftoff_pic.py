# liftoff_pic.py: the steps of the lift-off shot's picture, through the shot's own camera, for the making-of.
#   blender -b street.blend --python bts/liftoff_pic.py -- <step> --frames a:b --out <dir> [--spinner file] [--fx <vdb folder>] [--spp 384]
# It runs environments/render_set.py (the shot's own script, unedited) with what one step needs switched off, and
# names the frames <step>_####.png.  Steps:
#   grey     the shot's camera and move, everything in one grey material, no haze (render_set.py --clay)      farm
#   lit      light and haze, the cars' lamps; no lift-off effects, no flare, no grain                         farm
#   jets     the same with the jets' glow from the volume files: no smoke, no loose bits, no heat shimmer    farm
#   smoke    the shot's finished render before anything is done to it: jets, smoke, loose bits               this machine
#   shimmer  the same with the heat shimmer                                                                  this machine
#   final    the same with the lamps' flare and the grain: the finished frame                                this machine
# The last three render nothing: they are made from the shot's kept EXRs (render_set.py --recomp --keep-exr).  Copy the
# frames' EXRs (<name>.exr, _lamps.exr, _z.exr) from anim/frames/street_final/ into --out first; never point --out
# at that folder.
import bpy, sys, os, runpy, glob

HERE = os.path.dirname(os.path.abspath(__file__))
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
STEP = A[0]


def opt(k, d):
    return type(d)(A[A.index(k) + 1]) if k in A else d


def find(*names):
    for n in names:
        for base in (HERE, os.path.join(HERE, ".."), os.path.join(HERE, "..", "farm_bundle")):
            p = os.path.abspath(os.path.join(base, n))
            if os.path.exists(p): return p
    raise SystemExit("liftoff_pic: cannot find " + " or ".join(names))


OUT = os.path.abspath(opt("--out", os.path.join(HERE, "liftoff", "pic")))
if "street_final" in OUT.replace("\\", "/").split("/"): raise SystemExit("liftoff_pic: not into the shot's own frames folder")
FRAMES = opt("--frames", "196:196"); SPP = opt("--spp", 384)
SPINNER = os.path.abspath(opt("--spinner", "")) if "--spinner" in A else find("spinner_baked.blend")
FX = os.path.abspath(opt("--fx", "")) if "--fx" in A else ""
RS = find("render_set.py"); sys.path.insert(0, os.path.dirname(RS))
NOFLARE = ["streak=0", "glow=0", "veil=0", "grain=0"]
args = ["street", "wide", "--frames", FRAMES, "--out", OUT, "--spinner", SPINNER, "--spp", str(SPP)]
if STEP == "grey": args += ["--clay"]; made = "street_clay_wide_"
elif STEP == "lit": args += ["--tag", "lit"] + NOFLARE; made = "street_lit_wide_"
elif STEP == "jets": args += ["--fx", FX, "--fx-look", "tiers", "--tag", "jets"] + NOFLARE; made = "street_jets_wide_"
elif STEP == "full": args += ["--fx", FX, "--fx-look", "tiers", "--tag", "tiers"]; made = "street_tiers_wide_"      # the shot's frame rendered whole, to check these scripts still give the finished shot
elif STEP in ("smoke", "shimmer", "final"):
    args += ["--fx", FX, "--fx-look", "tiers", "--tag", "tiers", "--recomp", "--keep-exr"] + ([] if STEP == "final" else NOFLARE); made = "street_tiers_wide_"
else: raise SystemExit("liftoff_pic: no step " + STEP)
argv = sys.argv[:]; sys.argv = argv[:argv.index("--") + 1] + args
if STEP in ("jets", "smoke"):
    import fx                                         # the shot's fx.py, with this step's parts of the look switched off
    fx.LOOK["shimmer"] = 0.0
    if STEP == "jets":
        fx.LOOK["steam"] = 0.0; fx.litter = lambda *a, **k: None; fx.passes = lambda *a, **k: None
try: runpy.run_path(RS, run_name="render_set")
except SystemExit as e:
    if e.code not in (0, None): raise
sys.argv = argv
n = 0
for p in sorted(glob.glob(os.path.join(OUT, made + "[0-9][0-9][0-9][0-9].png"))):
    q = os.path.join(OUT, "%s_%s" % (STEP, os.path.basename(p)[len(made):]))
    if os.path.exists(q): os.remove(q)
    os.rename(p, q); n += 1
print("liftoff_pic: %s, %d frames -> %s" % (STEP, n, OUT), flush=True)
