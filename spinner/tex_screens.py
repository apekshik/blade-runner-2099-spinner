# tex_screens.py: draws the display atlas (textures/screens.png) for every lit console in the cabin.
#   blender -b --factory-startup --python tex_screens.py
# Regions (u0, v0, u1, v1) are in REGIONS; interior.py maps each screen quad to one of them.
import bpy, os, random
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
W = H = 2048
REGIONS = {
    "main_l": (0.0, 0.5, 0.5, 1.0), "main_r": (0.5, 0.5, 0.75, 1.0), "tablet": (0.75, 0.5, 1.0, 1.0),
    "switches": (0.0, 0.25, 0.5, 0.5), "keypad": (0.5, 0.25, 0.75, 0.5), "aux": (0.75, 0.25, 1.0, 0.5),
    "overhead": (0.0, 0.0, 0.5, 0.25), "strip": (0.5, 0.0, 1.0, 0.25),
}
FONT = {
    "A": "010101111101101", "B": "110101110101110", "C": "011100100100011", "D": "110101101101110", "E": "111100110100111",
    "F": "111100110100100", "G": "011100101101011", "H": "101101111101101", "I": "111010010010111", "J": "001001001101010",
    "K": "101101110101101", "L": "100100100100111", "M": "101111111101101", "N": "110101101101101", "O": "010101101101010",
    "P": "110101110100100", "Q": "010101101111011", "R": "110101110101101", "S": "011100010001110", "T": "111010010010010",
    "U": "101101101101111", "V": "101101101101010", "W": "101101111111101", "X": "101101010101101", "Y": "101101010010010",
    "Z": "111001010100111", "0": "111101101101111", "1": "010110010010111", "2": "110001010100111", "3": "110001010001110",
    "4": "101101111001001", "5": "111100110001110", "6": "011100110101010", "7": "111001010100100", "8": "010101010101010",
    "9": "010101011001110", "-": "000000111000000", ".": "000000000000010", ":": "000010000010000", "/": "001001010100100", " ": "0" * 15,
}
img = np.zeros((H, W, 3), np.float32)
rng = random.Random(11)
CY = np.array((0.10, 0.55, 1.0)); BL = np.array((0.05, 0.22, 0.9)); RD = np.array((1.0, 0.12, 0.03)); AM = np.array((1.0, 0.45, 0.05)); WH = np.array((0.75, 0.9, 1.0))


def box(reg):
    u0, v0, u1, v1 = REGIONS[reg]
    return int(u0 * W), int((1 - v1) * H), int(u1 * W), int((1 - v0) * H)


def rect(x0, y0, x1, y1, c, a=1.0):
    x0, y0, x1, y1 = [int(round(v)) for v in (x0, y0, x1, y1)]
    img[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] = img[max(0, y0):max(0, y1), max(0, x0):max(0, x1)] * (1 - a) + np.array(c) * a


def frame(x0, y0, x1, y1, c, t=2):
    rect(x0, y0, x1, y0 + t, c); rect(x0, y1 - t, x1, y1, c); rect(x0, y0, x0 + t, y1, c); rect(x1 - t, y0, x1, y1, c)


def line(x0, y0, x1, y1, c, t=2):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n; y = y0 + (y1 - y0) * i / n; rect(x - t / 2, y - t / 2, x + t / 2, y + t / 2, c)


def text(x, y, s, c, px=4, vertical=False):
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for r in range(5):
            for q in range(3):
                if g[r * 3 + q] == "1":
                    if vertical: rect(x + (4 - r) * px, y + q * px, x + (5 - r) * px, y + (q + 1) * px, c)
                    else: rect(x + q * px, y + r * px, x + (q + 1) * px, y + (r + 1) * px, c)
        if vertical: y += 4 * px
        else: x += 4 * px


def words(n):
    pool = ["SYS", "PWR", "ALT", "HDG", "VEC", "LIFT", "TRIM", "AUX", "NAV", "COM", "FUEL", "TEMP", "BUS", "LOCK", "SCAN", "LINK", "GYRO", "RAD"]
    return " ".join(rng.choice(pool) for _ in range(n))


def nums(n):
    return "".join(rng.choice("0123456789") for _ in range(n))


# ---- main display, left pane: flight page
x0, y0, x1, y1 = box("main_l"); rect(x0, y0, x1, y1, (0.004, 0.008, 0.02))
for i in range(1, 12):
    rect(x0 + i * (x1 - x0) / 12, y0 + 40, x0 + i * (x1 - x0) / 12 + 1, y1 - 40, BL * 0.12)
    rect(x0 + 40, y0 + i * (y1 - y0) / 12, x1 - 40, y0 + i * (y1 - y0) / 12 + 1, BL * 0.12)
frame(x0 + 30, y0 + 30, x1 - 30, y1 - 30, CY * 0.5, 3)
cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 30
line(x0 + 120, cy + 40, x1 - 120, cy - 40, CY, 3)                      # horizon
for k in range(-4, 5):
    w = 90 if k % 2 == 0 else 45; yy = cy + k * 52
    line(cx - w, yy + 0, cx + w, yy, CY * (0.9 if k else 0.3), 2)
    if k % 2 == 0 and k: text(cx + w + 14, yy - 10, str(abs(k) * 5), CY * 0.8, 4)
frame(cx - 26, cy - 26, cx + 26, cy + 26, WH, 3); rect(cx - 3, cy - 3, cx + 3, cy + 3, WH)
for i in range(11):                                                   # heading tape
    xx = x0 + 150 + i * (x1 - x0 - 300) / 10; rect(xx, y0 + 96, xx + 2, y0 + (128 if i % 2 == 0 else 112), CY)
    if i % 2 == 0: text(xx - 16, y0 + 60, nums(3), CY, 4)
text(x0 + 60, y0 + 150, "HDG " + nums(3), WH, 6); text(x1 - 330, y0 + 150, "ALT " + nums(4), WH, 6)
for i in range(7):
    text(x0 + 60, y1 - 330 + i * 38, words(1) + " " + nums(3) + "." + nums(1), CY * (0.5 + 0.5 * rng.random()), 4)
    text(x1 - 330, y1 - 330 + i * 38, words(2), BL * 1.4, 4)
rect(x0 + 60, y1 - 64, x0 + 60 + 420, y1 - 52, CY * 0.25); rect(x0 + 60, y1 - 64, x0 + 60 + 270, y1 - 52, CY)

# ---- main display, right pane: status column
x0, y0, x1, y1 = box("main_r"); rect(x0, y0, x1, y1, (0.004, 0.008, 0.02))
frame(x0 + 24, y0 + 30, x1 - 24, y1 - 30, CY * 0.5, 3)
text(x1 - 150, y0 + 250, "STANDBY", CY, 14, vertical=True)
for i in range(16):
    yy = y0 + 70 + i * 54; v = rng.random()
    rect(x0 + 50, yy, x0 + 50 + 200, yy + 22, BL * 0.25); rect(x0 + 50, yy, x0 + 50 + 200 * v, yy + 22, CY * 0.9 if v < 0.8 else AM)
    text(x0 + 50, yy + 28, words(1), CY * 0.6, 3)
text(x0 + 50, y1 - 80, nums(2) + ":" + nums(2), WH, 8)

# ---- centre tablet: system page with a wireframe plan
x0, y0, x1, y1 = box("tablet"); rect(x0, y0, x1, y1, (0.006, 0.02, 0.08))
rect(x0 + 20, y0 + 20, x1 - 20, y0 + 70, BL * 0.8); text(x0 + 36, y0 + 30, "SYSTEM", (0, 0, 0.05), 6)
for i in range(11):
    c = BL * (1.2 if i % 3 else 2.0)
    rect(x0 + 40, y0 + 100 + i * 34, x0 + 40 + rng.randint(120, 380), y0 + 118 + i * 34, c)
    text(x1 - 150, y0 + 100 + i * 34, nums(4), WH * 0.8, 4)
bx0, by0, bx1, by1 = x0 + 120, y0 + 500, x1 - 120, y0 + 800
frame(bx0, by0, bx1, by1, WH, 4); line(bx0, by0, bx1, by1, WH * 0.8, 3); line(bx0, by1, bx1, by0, WH * 0.8, 3)
frame(bx0 + 70, by0 + 90, bx1 - 70, by1 - 90, CY, 3); text(bx0 + 96, by0 + 138, "LOCKED", WH, 5)
for i in range(4):
    rect(x0 + 40, y0 + 840 + i * 30, x1 - 40, y0 + 856 + i * 30, BL * (0.5 + 0.4 * rng.random()))
for i in range(14):
    xx = x0 + 44 + i * 30; rect(xx, y1 - 58, xx + 18, y1 - 28, CY if rng.random() < 0.7 else BL * 0.4)

# ---- switch bank: rows of lit keys (red, a few amber, some dark)
x0, y0, x1, y1 = box("switches"); rect(x0, y0, x1, y1, (0.012, 0.011, 0.01))
for r in range(5):
    for c in range(18):
        kx = x0 + 40 + c * 54; ky = y0 + 60 + r * 86; v = rng.random()
        col = RD if v < 0.62 else (AM if v < 0.74 else np.array((0.03, 0.01, 0.008)))
        rect(kx, ky, kx + 40, ky + 30, col * (0.7 + 0.6 * rng.random())); frame(kx - 3, ky - 3, kx + 43, ky + 33, (0.05, 0.05, 0.05), 2)
        text(kx + 2, ky + 40, rng.choice(["A", "B", "L", "R", "X", "1", "2", "3"]) + nums(1), (0.25, 0.22, 0.2), 3)

# ---- keypad: pale legends on dark keys, one lit
x0, y0, x1, y1 = box("keypad"); rect(x0, y0, x1, y1, (0.015, 0.015, 0.016))
keys = "123A456B789C-0.D"
for i, k in enumerate(keys):
    kx = x0 + 50 + (i % 4) * 106; ky = y0 + 50 + (i // 4) * 106
    rect(kx, ky, kx + 84, ky + 84, (0.03, 0.03, 0.032)); frame(kx, ky, kx + 84, ky + 84, (0.09, 0.09, 0.09), 3)
    text(kx + 30, ky + 24, k, (0.55, 0.55, 0.5) if k != "A" else AM, 8)

# ---- aux: small readout
x0, y0, x1, y1 = box("aux"); rect(x0, y0, x1, y1, (0.02, 0.006, 0.002))
for i in range(6): text(x0 + 30, y0 + 40 + i * 70, words(1) + " " + nums(4), AM * (0.6 + 0.4 * rng.random()), 7)

# ---- overhead panels: blue-white segmented bars
x0, y0, x1, y1 = box("overhead"); rect(x0, y0, x1, y1, (0.01, 0.012, 0.02))
for r in range(4):
    for c in range(8):
        kx = x0 + 30 + c * 122; ky = y0 + 30 + r * 118
        rect(kx, ky, kx + 104, ky + 92, np.array((0.25, 0.4, 1.0)) * (0.55 + 0.5 * rng.random())); frame(kx, ky, kx + 104, ky + 92, (0.02, 0.02, 0.03), 4)
        text(kx + 12, ky + 14, words(1)[:4], (0.9, 0.95, 1.0), 4); rect(kx + 12, ky + 60, kx + 12 + 80 * rng.random(), ky + 70, (0.9, 0.95, 1.0))

# ---- strip: plain light bar with ticks (door sills, readers)
x0, y0, x1, y1 = box("strip"); rect(x0, y0, x1, y1, (0.6, 0.75, 1.0))
for i in range(40): rect(x0 + i * 26, y0, x0 + i * 26 + 4, y1, (0.05, 0.08, 0.15))

os.makedirs(os.path.join(HERE, "textures"), exist_ok=True)
im = bpy.data.images.new("screens", W, H, alpha=False)
px = np.ones((H, W, 4), np.float32); px[..., :3] = img[::-1]
im.pixels.foreach_set(px.ravel()); im.filepath_raw = os.path.join(HERE, "textures", "screens.png"); im.file_format = "PNG"; im.save()
print("WROTE", im.filepath_raw)


# ---------------------------------------------------------------- stencil decals (white on clear), used by materials.py
def decal(name, lines, px, pad=12, stripes=False):
    w = max(len(l) for l in lines) * 4 * px + pad * 2; h = len(lines) * 6 * px + pad * 2 + (px * 4 if stripes else 0)
    a = np.zeros((h, w), np.float32)
    for r, l in enumerate(lines):
        x = pad
        for ch in l.upper():
            g = FONT.get(ch, FONT[" "])
            for rr in range(5):
                for q in range(3):
                    if g[rr * 3 + q] == "1": a[pad + r * 6 * px + rr * px: pad + r * 6 * px + (rr + 1) * px, x + q * px: x + (q + 1) * px] = 1
            x += 4 * px
    if stripes:
        y0 = h - pad - px * 3
        for x in range(pad, w - pad):
            if ((x + 0) // (px * 2)) % 2 == 0: a[y0:y0 + px * 3, x] = 1
    a[:, ::px * 4][:, :] *= 1.0
    for x in range(px * 6, w, px * 9): a[:, x:x + max(1, px // 3)] = 0          # stencil bridges
    out = np.ones((h, w, 4), np.float32); out[..., 3] = a[::-1]
    im = bpy.data.images.new(name, w, h, alpha=True); im.pixels.foreach_set(out.ravel())
    im.filepath_raw = os.path.join(HERE, "textures", name + ".png"); im.file_format = "PNG"; im.save(); print("WROTE", im.filepath_raw, w, h)


decal("decal_num", ["07"], 28)
decal("decal_nostep", ["NO STEP"], 10, stripes=True)
decal("decal_lift", ["LIFT HERE"], 8)
decal("decal_caution", ["CAUTION", "HOT VENT"], 8, stripes=True)
