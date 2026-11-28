# tex_lights.py: draws the lamp atlas (textures/lights.png): what sits behind each lens when it is lit.
#   blender -b --factory-startup --python tex_lights.py
# From the full-size prop photographs (refs/ref_13.jpg, ref_14.jpg): the tail lamps are two rows of red LEDs behind a
# smoked lens; each pod lamp is three blocks of LEDs, one above the other, behind a smoked lens.  From the film frame
# refs/ref_9.jpg: the pod blocks are all lit amber, and there is a thin upright amber bar each side of the engine.
# Each LED is a soft dot with a faint halo, so a lamp is separate dots close up and one bar or point of light from
# far away.  The atlas is the emission of the `lights` mesh; its strength is one number on that material (see
# spinner_info.json "lamps").  To switch a lamp off, set its level below to 0.
# Hot LEDs: in refs/ref_9.jpg the top of every amber bar burns white, and that white point is what throws the long
# thin streak across the lens (see flare.py).  So the top row of each pod lamp and the top LED of each bay strip are
# white and HEAD times as bright as an ordinary LED.  The atlas is 8 bit, so it is stored 1/HEAD as bright and
# materials.LAMP_STRENGTH is 30 * HEAD to make up for it.  LEVEL["hot"] = 0 gives the plain amber lamps back.
#   blender -b --factory-startup --python tex_lights.py -- [--out other.png]
import bpy, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 1024
REGIONS = {"tail": (0.0, 0.75, 1.0, 1.0), "pod": (0.0, 0.0, 0.34, 0.75), "bay": (0.375, 0.625, 1.0, 0.75)}
LEVEL = {"tail": 1.0, "pod": 1.0, "bay": 1.0, "hot": 1.0}
HEAD = 6.0                    # a hot LED is this many times an ordinary amber one
TAIL = 4.0                    # the tail LEDs are this many times an ordinary amber one (they burn out to yellow in ref_10)
A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = A[A.index("--out") + 1] if "--out" in A else os.path.join(HERE, "textures", "lights.png")
img = np.zeros((H, W, 3), np.float32); hot_img = np.zeros((H, W, 3), np.float32); tail_img = np.zeros((H, W, 3), np.float32)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)


def px(reg):
    u0, v0, u1, v1 = REGIONS[reg]
    return u0 * W, (1 - v1) * H, u1 * W, (1 - v0) * H


def led(cx, cy, r, col, level=1.0, img=img):
    """One LED: hot core, soft shoulder, wide faint halo (the scatter inside the lens)."""
    d2 = (xx - cx) ** 2 + (yy - cy) ** 2
    core = np.exp(-d2 / (2 * (r * .55) ** 2)); halo = np.exp(-d2 / (2 * (r * 2.2) ** 2)) * .10
    c = np.array(col, np.float32)
    hot = np.minimum(1.0, c + .55 * core[..., None])                  # the very centre burns towards white
    img[:] = np.maximum(img, (core[..., None] * hot + halo[..., None] * c) * level)


def block(x0, y0, x1, y1, cols, rows, col, level, r=.30, img=img):
    """A grid of LEDs filling a pixel rectangle."""
    cw, ch = (x1 - x0) / cols, (y1 - y0) / rows
    for j in range(rows):
        for i in range(cols):
            led(x0 + (i + .5) * cw, y0 + (j + .5) * ch, min(cw, ch) * r, col, level, img)


def grid(reg, cols, rows, col, pad=(.06, .08), r=.30, img=img):
    x0, y0, x1, y1 = px(reg); w, h = x1 - x0, y1 - y0
    block(x0 + w * pad[0], y0 + h * pad[1], x1 - w * pad[0], y1 - h * pad[1], cols, rows, col, LEVEL[reg], r, img)


RED = (1.0, .045, .015); AMB = (1.0, .50, .13); WHITE = (1.0, .93, .80)
# tail: two rows of 26, all lit
grid("tail", 26, 2, RED, pad=(.03, .20), r=.30)
grid("tail", 26, 2, RED, pad=(.03, .20), r=.30, img=tail_img)
# pod: three blocks of 8 x 5, one above the other, with a dark band between them
x0, y0, x1, y1 = px("pod"); w, h = x1 - x0, y1 - y0
gap = h * .045; bh = (h * .94 - 2 * gap) / 3
for k in range(3):
    t = y0 + h * .03 + k * (bh + gap)
    block(x0 + w * .05, t, x1 - w * .05, t + bh, 8, 5, AMB, LEVEL["pod"], r=.30)
    if k == 0:                                                        # the top row burns white
        for i in range(8):
            cw = w * .90 / 8; led(x0 + w * .05 + (i + .5) * cw, t + bh / 10, min(cw, bh / 5) * .30, WHITE, LEVEL["pod"] * LEVEL["hot"], hot_img)
HOT_END = 13                                                          # which end of the line is the top of the strip
# bay: one line of 14 (the strip is mapped upright on the car)
grid("bay", 14, 1, AMB, pad=(.03, .10), r=.30)
x0, y0, x1, y1 = px("bay"); w, h = x1 - x0, y1 - y0; cw = w * .94 / 14       # its top LED burns white
led(x0 + w * .03 + (HOT_END + .5) * cw, (y0 + y1) / 2, min(cw, h * .8) * .30, WHITE, LEVEL["bay"] * LEVEL["hot"], hot_img)


def eotf(c): return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def oetf(l): return np.where(l <= .0031308, l * 12.92, 1.055 * np.maximum(l, 1e-9) ** (1 / 2.4) - .055)


lin = eotf(np.clip(img, 0, 1)) + (HEAD - 1) * eotf(np.clip(hot_img, 0, 1)) + (TAIL - 1) * eotf(np.clip(tail_img, 0, 1))
img = oetf(lin / HEAD).astype(np.float32)

im = bpy.data.images.new("lights", W, H, alpha=False)
p = np.ones((H, W, 4), np.float32); p[..., :3] = np.clip(img[::-1], 0, 1)
im.pixels.foreach_set(p.ravel()); im.filepath_raw = OUT; im.file_format = "PNG"; im.save()
print("WROTE", im.filepath_raw)
