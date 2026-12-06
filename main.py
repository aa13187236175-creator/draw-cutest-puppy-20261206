#!/usr/bin/env python3
"""draw-cutest-puppy-20261206 entrypoint.

Draws ONE picture of a cute puppy with code (Pillow shapes only — no photo,
no copied artwork): a golden retriever puppy sitting in a sunny meadow,
floppy ears, big round eyes, tongue out in a happy pant, a red bandana
round its neck, a butterfly drifting by its nose.

The program draws the picture with Pillow only: no network, no files read,
deterministic output. It writes /output/entry.png (or $MAKEFUN_OUTPUT_DIR)
and checks the result against the image gate (PNG, at most 1 MiB,
at most 1024x1024).
"""

import gc
import math
import os
import struct
import sys

from PIL import Image, ImageDraw, ImageFilter

MAX_BYTES = 1_048_576
MAX_DIM = 1024
W = 1024
H = 1024
SS = 2  # supersample factor for smooth edges

# palette
GOLD = (233, 181, 110)
GOLD_D = (205, 148, 78)
GOLD_L = (248, 211, 150)
CREAM = (255, 238, 208)
EAR = (196, 138, 66)
EAR_D = (172, 114, 52)
DARK = (46, 32, 26)
NOSE = (40, 26, 22)
PINK = (240, 130, 140)
PINK_D = (224, 100, 112)
RED = (206, 62, 58)
SKY_T = (198, 228, 248)
SKY_B = (255, 240, 208)
GRASS = (126, 178, 106)
GRASS_D = (104, 152, 88)


def s(v):
    return int(v * SS)


def ellipse(d, cx, cy, rx, ry, **kw):
    d.ellipse([s(cx - rx), s(cy - ry), s(cx + rx), s(cy + ry)], **kw)


def rrect(d, x0, y0, x1, y1, r, **kw):
    d.rounded_rectangle([s(x0), s(y0), s(x1), s(y1)], radius=s(r), **kw)


def poly(d, pts, **kw):
    d.polygon([(s(x), s(y)) for x, y in pts], **kw)


def line(d, pts, **kw):
    d.line([(s(x), s(y)) for x, y in pts], **kw)


def arc(d, box, a0, a1, **kw):
    d.arc([s(box[0]), s(box[1]), s(box[2]), s(box[3])], a0, a1, **kw)


def vgrad(img, top, bottom):
    """Vertical gradient over the whole canvas (every supersampled row)."""
    d = ImageDraw.Draw(img)
    rows = s(H)
    for i in range(rows):
        t = i / rows
        col = tuple(int(top[c] + (bottom[c] - top[c]) * t) for c in range(3))
        d.line([(0, i), (s(W), i)], fill=col)


def bez(p0, p1, p2, n=40):
    """Quadratic bezier points."""
    pts = []
    for k in range(n + 1):
        t = k / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def draw_eye(d, cx, cy, r):
    """One big round puppy eye with a double highlight."""
    ellipse(d, cx, cy, r, r * 1.06, fill=(255, 255, 255))
    ellipse(d, cx, cy + r * 0.06, r * 0.60, r * 0.64, fill=(110, 72, 40))
    ellipse(d, cx, cy + r * 0.06, r * 0.36, r * 0.40, fill=(24, 16, 12))
    ellipse(d, cx - r * 0.28, cy - r * 0.32, r * 0.24, r * 0.24, fill=(255, 255, 255))
    ellipse(d, cx + r * 0.30, cy + r * 0.30, r * 0.11, r * 0.11, fill=(255, 255, 255))


def cloud(d, cx, cy, scale=1.0):
    """A soft white cloud from overlapping ellipses."""
    for dx, dy, r in [(-52, 8, 30), (0, -12, 38), (52, 8, 30), (-24, 14, 28), (28, 14, 28)]:
        ellipse(d, cx + dx * scale, cy + dy * scale, r * scale, r * scale * 0.72,
                fill=(255, 255, 255, 235))


def daisy(d, cx, cy, r=16):
    """A small white daisy with a yellow heart."""
    for k in range(8):
        a = math.radians(k * 45)
        px, py = cx + math.cos(a) * r * 0.85, cy + math.sin(a) * r * 0.85
        ellipse(d, px, py, r * 0.42, r * 0.42, fill=(255, 255, 255))
    ellipse(d, cx, cy, r * 0.45, r * 0.45, fill=(250, 200, 80))


def butterfly(d, bx, by, scale, top_col, bot_col):
    """A small butterfly with two wing pairs and antennae."""
    r = 22 * scale
    ellipse(d, bx - r, by - 6 * scale, r, 14 * scale, fill=top_col)
    ellipse(d, bx + r, by - 6 * scale, r, 14 * scale, fill=top_col)
    ellipse(d, bx - r * 0.8, by + 14 * scale, 15 * scale, 11 * scale, fill=bot_col)
    ellipse(d, bx + r * 0.8, by + 14 * scale, 15 * scale, 11 * scale, fill=bot_col)
    ellipse(d, bx, by, 5 * scale, 14 * scale, fill=DARK)
    arc(d, (bx - 12 * scale, by - 30 * scale, bx, by - 10 * scale),
        180, 300, fill=DARK, width=s(3))
    arc(d, (bx, by - 30 * scale, bx + 12 * scale, by - 10 * scale),
        240, 360, fill=DARK, width=s(3))


def build():
    img = Image.new("RGB", (s(W), s(H)))
    vgrad(img, SKY_T, SKY_B)
    d = ImageDraw.Draw(img, "RGBA")

    # sun, top left, with soft rays
    sun = Image.new("RGBA", (s(W), s(H)), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    sd.ellipse([s(90), s(60), s(250), s(220)], fill=(255, 222, 120, 200))
    for k in range(12):
        a = math.radians(k * 30)
        x0, y0 = 170 + math.cos(a) * 96, 140 + math.sin(a) * 96
        x1, y1 = 170 + math.cos(a) * 128, 140 + math.sin(a) * 128
        sd.line([(s(x0), s(y0)), (s(x1), s(y1))], fill=(255, 214, 110, 220), width=s(8))
    sun = sun.filter(ImageFilter.GaussianBlur(s(2)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), sun).convert("RGB"), (0, 0))
    del sun
    gc.collect()  # sandbox fix: free the full-canvas RGBA layer promptly
    d = ImageDraw.Draw(img, "RGBA")
    ellipse(d, 170, 140, 62, 62, fill=(255, 228, 130))

    # clouds
    cloud(d, 700, 130, 1.0)
    cloud(d, 300, 210, 0.7)
    cloud(d, 880, 300, 0.6)

    # ---------------- meadow: wavy grass band along the bottom
    grass = Image.new("RGBA", (s(W), s(H)), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grass)
    top = []
    for x in range(0, W + 1, 16):
        top.append((x, 872 + 10 * math.sin(x / 130.0)))
    poly(gd, top + [(W, H), (0, H)], fill=GRASS)
    for x in range(0, W + 1, 16):
        top.append((x, 0))
    grass = grass.filter(ImageFilter.GaussianBlur(s(1)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), grass).convert("RGB"), (0, 0))
    del grass
    gc.collect()  # sandbox fix: free the full-canvas RGBA layer promptly
    d = ImageDraw.Draw(img, "RGBA")
    # grass tufts + daisies
    for gx, gy in [(150, 940), (330, 900), (700, 950), (880, 910), (240, 980), (800, 985)]:
        line(d, [(gx, gy), (gx - 11, gy - 24)], fill=GRASS_D, width=s(4))
        line(d, [(gx, gy), (gx, gy - 28)], fill=GRASS_D, width=s(4))
        line(d, [(gx, gy), (gx + 11, gy - 24)], fill=GRASS_D, width=s(4))
    daisy(d, 210, 930, 15)
    daisy(d, 830, 940, 17)
    daisy(d, 120, 985, 13)
    daisy(d, 910, 980, 13)

    # soft shadow under the puppy
    shadow = Image.new("RGBA", (s(W), s(H)), (0, 0, 0, 0))
    shd = ImageDraw.Draw(shadow)
    shd.ellipse([s(320), s(890), s(710), s(950)], fill=(90, 110, 60, 80))
    shadow = shadow.filter(ImageFilter.GaussianBlur(s(16)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), shadow).convert("RGB"), (0, 0))
    del shadow
    gc.collect()  # sandbox fix: free the full-canvas RGBA layer promptly
    d = ImageDraw.Draw(img, "RGBA")

    # ---------------- tail (behind the body, wagging up to the right)
    tail = Image.new("RGBA", (s(W), s(H)), (0, 0, 0, 0))
    td = ImageDraw.Draw(tail)
    curve = bez((640, 800), (800, 830), (800, 660))
    pts = [(s(x), s(y)) for x, y in curve]
    td.line(pts, fill=GOLD_D, width=s(52), joint="curve")
    td.line(pts, fill=GOLD, width=s(42), joint="curve")
    ellipse(td, 800, 660, 26, 26, fill=GOLD_L)
    # wag motion arcs
    arc(td, (700, 600, 880, 740), 300, 60, fill=(255, 255, 255, 160), width=s(5))
    arc(td, (720, 620, 860, 720), 300, 60, fill=(255, 255, 255, 120), width=s(4))
    tail = tail.filter(ImageFilter.GaussianBlur(s(1)))
    img.paste(Image.alpha_composite(img.convert("RGBA"), tail).convert("RGB"), (0, 0))
    del tail
    gc.collect()  # sandbox fix: free the full-canvas RGBA layer promptly
    d = ImageDraw.Draw(img, "RGBA")

    # ---------------- body (sitting)
    ellipse(d, 512, 730, 158, 148, fill=GOLD)
    # haunches
    ellipse(d, 392, 800, 62, 72, fill=GOLD_D)
    ellipse(d, 632, 800, 62, 72, fill=GOLD_D)
    ellipse(d, 392, 800, 50, 58, fill=GOLD)
    ellipse(d, 632, 800, 50, 58, fill=GOLD)
    # fluffy chest patch
    ellipse(d, 512, 740, 96, 108, fill=CREAM)
    # chest fur tufts
    for tx, ty in [(470, 660), (512, 650), (554, 660)]:
        poly(d, [(tx - 12, ty), (tx, ty - 22), (tx + 12, ty)], fill=CREAM)

    # front legs + paws
    rrect(d, 428, 740, 484, 884, 26, fill=GOLD)
    rrect(d, 540, 740, 596, 884, 26, fill=GOLD)
    ellipse(d, 456, 884, 44, 26, fill=GOLD_L)
    ellipse(d, 568, 884, 44, 26, fill=GOLD_L)
    for cx in (456, 568):
        for dx in (-14, 0, 14):
            line(d, [(cx + dx, 896), (cx + dx, 908)], fill=GOLD_D, width=s(3))

    # ---------------- bandana round the neck
    poly(d, [(398, 636), (626, 636), (512, 736)], fill=RED)
    ellipse(d, 512, 640, 14, 12, fill=(176, 44, 40))
    for bx, by, r in [(452, 668, 7), (566, 668, 7), (512, 700, 8), (486, 676, 5), (540, 676, 5)]:
        ellipse(d, bx, by, r, r, fill=(255, 255, 255, 220))

    # ---------------- head
    # floppy ears: filled drooping shapes down the cheeks, mirrored pair
    ear_l = [(412, 308), (356, 348), (334, 440), (336, 540), (366, 592),
             (404, 580), (424, 480), (432, 380), (428, 330)]
    ear_l_in = [(404, 340), (372, 390), (362, 470), (372, 540),
                (392, 556), (408, 480), (414, 400)]
    mirror = lambda pts: [(W - x, y) for x, y in pts]
    poly(d, ear_l, fill=EAR)
    poly(d, ear_l_in, fill=(226, 170, 100))
    poly(d, mirror(ear_l), fill=EAR)
    poly(d, mirror(ear_l_in), fill=(226, 170, 100))

    ellipse(d, 512, 470, 168, 160, fill=GOLD)
    # forehead fur strokes + lighter brow patch
    arc(d, (492, 306, 522, 340), 200, 340, fill=GOLD_D, width=s(4))
    arc(d, (504, 300, 534, 334), 200, 340, fill=GOLD_D, width=s(4))
    ellipse(d, 512, 360, 74, 34, fill=GOLD_L)
    # cheek fur tufts
    poly(d, [(352, 520), (392, 552), (360, 562)], fill=GOLD)
    poly(d, [(672, 520), (632, 552), (664, 562)], fill=GOLD)
    # blush
    ellipse(d, 400, 540, 26, 15, fill=(255, 170, 170, 120))
    ellipse(d, 624, 540, 26, 15, fill=(255, 170, 170, 120))

    # eyes + brows
    draw_eye(d, 448, 462, 35)
    draw_eye(d, 576, 462, 35)
    arc(d, (420, 398, 478, 432), 200, 340, fill=GOLD_D, width=s(5))
    arc(d, (546, 398, 604, 432), 200, 340, fill=GOLD_D, width=s(5))

    # muzzle
    ellipse(d, 512, 548, 98, 62, fill=CREAM)
    # nose
    poly(d, [(484, 508), (540, 508), (526, 534), (498, 534)], fill=NOSE)
    ellipse(d, 512, 512, 28, 12, fill=NOSE)
    ellipse(d, 500, 508, 8, 5, fill=(255, 255, 255, 200))
    # happy open mouth with tongue
    ellipse(d, 512, 556, 46, 34, fill=(122, 52, 48))
    rrect(d, 488, 548, 536, 616, 22, fill=PINK)
    line(d, [(512, 566), (512, 606)], fill=PINK_D, width=s(4))
    arc(d, (478, 540, 512, 576), 0, 180, fill=DARK, width=s(4))
    arc(d, (512, 540, 546, 576), 0, 180, fill=DARK, width=s(4))

    # ---------------- butterflies: one by the puppy's nose, one balancing left
    butterfly(d, 726, 392, 1.0, (255, 180, 90, 235), (255, 205, 130, 235))
    butterfly(d, 296, 330, 0.7, (180, 150, 235, 235), (205, 180, 245, 235))

    return img.resize((W, H), Image.LANCZOS)


def png_size(data: bytes):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", data[16:24])


def main() -> int:
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    dst = os.path.join(out_dir, "entry.png")
    build().save(dst, format="PNG", optimize=True)
    # Sandbox fix: the grader reads entry.png as a different user, so make
    # sure it is world-readable regardless of the sandbox umask.
    os.chmod(dst, 0o644)

    data = open(dst, "rb").read()
    size = png_size(data)
    if size is None:
        print("entry.png: not a PNG image", file=sys.stderr)
        return 1
    width, height = size
    if width > MAX_DIM or height > MAX_DIM:
        print(f"entry.png: {width}x{height} exceeds {MAX_DIM}", file=sys.stderr)
        return 1
    if len(data) > MAX_BYTES:
        print(f"entry.png: {len(data)} bytes exceeds {MAX_BYTES}", file=sys.stderr)
        return 1
    print(f"entry.png: {width}x{height}, {len(data)} bytes — OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
