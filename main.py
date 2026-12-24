#!/usr/bin/env python3
"""My Shadow Did It — a wordless picture drawn with nothing but the stdlib.

Scene: an orange house cat sits bolt upright, chin high, eyes half shut,
turned pointedly away from the terracotta pot lying on its side beside it.
The cat's own enormous shadow on the wall behind is caught mid-push,
paw on the tipping pot, re-enacting the crime the cat denies.

Rendered at 2x with scanline shapes, then averaged down to 1024x1024.
Writes /output/entry.png (and a local entry.png beside this file).
"""

import math
import os
import random
import struct
import zlib

SS = 2                      # supersample factor
W = 1024 * SS
H = 1024 * SS
rows = [bytearray(W * 3) for _ in range(H)]
MASK = None     # when set, shapes paint into this 1-byte-per-pixel mask


def _span(y, x0, x1, color, alpha):
    """Paint one horizontal run, solid or alpha-blended."""
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    if MASK is not None:
        MASK[y][x0:x1 + 1] = b"\xff" * (x1 - x0 + 1)
        return
    row = rows[y]
    if alpha >= 0.999:
        row[x0 * 3:(x1 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
        return
    r, g, b = color
    ia = 1.0 - alpha
    for x in range(x0, x1 + 1):
        i = x * 3
        row[i] = int(r * alpha + row[i] * ia)
        row[i + 1] = int(g * alpha + row[i + 1] * ia)
        row[i + 2] = int(b * alpha + row[i + 2] * ia)


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    """Filled ellipse, optionally rotated (degrees). Coords in 1024-space."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    th = math.radians(rot)
    c, s = math.cos(th), math.sin(th)
    ext_y = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
    ext_x = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
    a = (c / rx) ** 2 + (s / ry) ** 2
    for y in range(int(cy - ext_y), int(cy + ext_y) + 1):
        dy = y - cy
        bq = 2.0 * dy * c * s * (1.0 / rx ** 2 - 1.0 / ry ** 2)
        cq = (s * dy / rx) ** 2 + (c * dy / ry) ** 2 - 1.0
        disc = bq * bq - 4.0 * a * cq
        if disc < 0:
            continue
        root = math.sqrt(disc)
        _span(y, cx + (-bq - root) / (2 * a), cx + (-bq + root) / (2 * a),
              color, alpha)
    return ext_x


def poly(points, color, alpha=1.0):
    """Filled polygon via scanline edge crossings. Coords in 1024-space."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    n = len(pts)
    for y in range(int(min(ys)), int(max(ys)) + 1):
        hits = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        hits.sort()
        for i in range(0, len(hits) - 1, 2):
            _span(y, hits[i], hits[i + 1], color, alpha)


def capsule(p1, p2, width, color, alpha=1.0):
    """Thick line segment with round caps. Coords in 1024-space."""
    (x1, y1), (x2, y2) = p1, p2
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * width / 2, dx / ln * width / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
    ellipse(x1, y1, width / 2, width / 2, color, alpha)
    ellipse(x2, y2, width / 2, width / 2, color, alpha)


def curve(points, width, color, alpha=1.0, taper=1.0):
    """Polyline of capsules, optionally tapering toward the end."""
    n = len(points) - 1
    for i in range(n):
        w = width * (1.0 - (1.0 - taper) * i / max(1, n - 1))
        capsule(points[i], points[i + 1], w, color, alpha)


def vgrad(y0, y1, top, bottom):
    for y in range(int(y0 * SS), int(y1 * SS)):
        t = (y / SS - y0) / max(1.0, y1 - y0)
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        _span(y, 0, W - 1, col, 1.0)


# ---------------------------------------------------------------- palette
WALL_TOP, WALL_BOT = (247, 229, 198), (233, 204, 162)
FLOOR_TOP, FLOOR_BOT = (182, 128, 84), (143, 93, 58)
SHADOW = (72, 46, 64)
ORANGE = (233, 140, 63)
ORANGE_D = (198, 102, 40)
ORANGE_DD = (165, 78, 30)
CREAM = (252, 238, 214)
PINK = (238, 150, 150)
TERRA = (190, 96, 62)
TERRA_D = (150, 70, 44)
TERRA_L = (214, 128, 88)
SOIL = (84, 58, 40)
SOIL_D = (62, 41, 28)
LEAF = (86, 160, 84)
LEAF_D = (58, 124, 62)
INK = (52, 34, 30)

rng = random.Random(20261224)


def room():
    vgrad(0, 772, WALL_TOP, WALL_BOT)
    vgrad(772, 1024, FLOOR_TOP, FLOOR_BOT)
    # warm light pooling in from the upper left
    ellipse(150, 130, 520, 380, (255, 246, 220), 0.20)
    ellipse(90, 90, 300, 220, (255, 250, 230), 0.16)
    # skirting board
    poly([(0, 742), (1024, 742), (1024, 774), (0, 774)], (240, 219, 186))
    capsule((0, 774), (1024, 774), 5, (120, 84, 58), 0.55)
    capsule((0, 744), (1024, 744), 3, (255, 244, 222), 0.7)
    # floorboards: long seams + staggered joints + grain streaks
    for y in (838, 908, 978):
        capsule((0, y), (1024, y), 3, (110, 70, 42), 0.45)
    for x, y in ((240, 772), (640, 838), (150, 908), (820, 908), (430, 978)):
        capsule((x, y), (x - 14, y + 66), 3, (110, 70, 42), 0.35)
    for _ in range(90):
        x = rng.uniform(0, 980)
        y = rng.uniform(786, 1010)
        capsule((x, y), (x + rng.uniform(30, 90), y + rng.uniform(-2, 2)),
                2.2, (120, 76, 46), 0.16)
    # faint wall speckle so the plaster is not dead flat
    for _ in range(500):
        ellipse(rng.uniform(0, 1024), rng.uniform(0, 740),
                rng.uniform(1, 3.4), rng.uniform(1, 3.4),
                (214, 186, 146), 0.20)


def giant_shadow():
    """The betrayer: the cat's shadow, mid-push, huge on the wall.

    Drawn into a mask first and composited once, so overlapping shapes
    never stack into darker patches — one flat silhouette, soft edge.
    """
    global MASK
    MASK = [bytearray(W) for _ in range(H)]
    # sitting profile facing right
    ellipse(505, 560, 150, 180, SHADOW)                    # haunch
    ellipse(592, 470, 116, 190, SHADOW, rot=-8)            # chest
    ellipse(630, 262, 100, 94, SHADOW)                     # head
    ellipse(718, 296, 52, 38, SHADOW)                      # muzzle
    poly([(748, 280), (780, 300), (748, 316)], SHADOW)     # nose point
    ellipse(698, 334, 46, 30, SHADOW)                      # jaw
    poly([(554, 198), (576, 92), (624, 174)], SHADOW)      # ear far
    poly([(642, 170), (704, 82), (718, 192)], SHADOW)      # ear near
    # the guilty foreleg, stretched out, paw still on the pot it shoved
    capsule((640, 500), (780, 400), 56, SHADOW)
    ellipse(788, 394, 37, 30, SHADOW, rot=-32)             # paw
    capsule((606, 596), (614, 726), 50, SHADOW)            # planted foreleg
    # the pot knocked clean over: base up-left under the paw,
    # mouth down-right, already pouring
    poly([(753, 397), (827, 323), (957, 413), (843, 527)], SHADOW)
    ellipse(900, 470, 82, 27, SHADOW, rot=-45)             # rim
    poly([(843, 527), (957, 413), (942, 398), (828, 512)], SHADOW)  # rim band
    # soil pouring out of the mouth
    for sx, sy, r in ((862, 578, 14), (838, 614, 10), (880, 628, 8),
                      (852, 656, 6)):
        ellipse(sx, sy, r, r, SHADOW)
    mask, MASK = MASK, None
    # composite once: solid heart, faint halo from shifted samples
    sr, sg, sb = SHADOW
    off = 7 * SS
    for y in range(60 * SS, 762 * SS):
        mrow = mask[y]
        up, dn = mask[y - off], mask[y + off]
        row = rows[y]
        for x in range(330 * SS, 1010 * SS):
            if mrow[x]:
                a = 0.55
            else:
                hits = (mrow[x - off] + mrow[x + off] + up[x] + dn[x]) // 255
                if not hits:
                    continue
                a = min(0.26, 0.085 * hits)
            i = x * 3
            ia = 1.0 - a
            row[i] = int(sr * a + row[i] * ia)
            row[i + 1] = int(sg * a + row[i + 1] * ia)
            row[i + 2] = int(sb * a + row[i + 2] * ia)


def floor_shadows():
    ellipse(330, 928, 265, 42, (70, 42, 30), 0.30)
    ellipse(770, 934, 215, 36, (70, 42, 30), 0.30)
    ellipse(600, 922, 150, 26, (70, 42, 30), 0.22)


def spilled_pot():
    # soil fan spreading from the mouth toward the cat
    for cx, cy, rx, ry in ((668, 888, 128, 38), (574, 900, 118, 33),
                           (498, 912, 82, 25), (700, 858, 92, 32)):
        ellipse(cx, cy, rx, ry, SOIL, 0.95)
    for _ in range(60):
        x = rng.gauss(592, 112)
        y = rng.gauss(896, 21)
        r = rng.uniform(3, 10)
        ellipse(x, y, r, r * 0.7, SOIL_D if rng.random() < 0.6 else SOIL, 0.9)
    # the one survivor: a sprout standing upright in the wreckage
    capsule((598, 886), (600, 806), 7, LEAF_D)
    ellipse(572, 792, 34, 15, LEAF, rot=-32)
    ellipse(630, 788, 36, 16, LEAF, rot=28)
    ellipse(601, 772, 15, 26, LEAF_D)
    capsule((598, 800), (574, 790), 3, LEAF_D, 0.7)
    capsule((602, 798), (628, 786), 3, LEAF_D, 0.7)
    # pot body lying on its side, mouth to the left
    poly([(712, 744), (884, 772), (884, 902), (712, 928)], TERRA)
    poly([(712, 744), (770, 754), (770, 918), (712, 928)], TERRA_D)
    poly([(712, 880), (884, 856), (884, 902), (712, 928)], TERRA_D, 0.55)
    capsule((742, 782), (862, 800), 16, TERRA_L, 0.65)   # sheen
    ellipse(884, 837, 27, 66, TERRA_D)                   # base
    ellipse(880, 837, 20, 56, TERRA)
    ellipse(714, 836, 47, 96, TERRA_D)                   # rim
    ellipse(714, 836, 38, 84, TERRA_L)
    ellipse(714, 836, 31, 74, SOIL_D)                    # soil still inside
    for _ in range(16):
        ellipse(rng.gauss(714, 13), rng.gauss(836, 42),
                rng.uniform(3, 7), rng.uniform(3, 7), SOIL, 0.9)
    # one honest shard, out front where it can be seen
    poly([(552, 950), (600, 942), (608, 966), (566, 972)], TERRA)
    poly([(552, 950), (600, 942), (594, 954), (562, 960)], TERRA_L)


def cat():
    # tail sweeping round the front, striped, tip flicked up
    curve([(452, 828), (528, 884), (566, 922), (520, 948), (448, 946)],
          52, ORANGE, taper=0.8)
    for x, y in ((520, 884), (556, 918), (512, 944)):
        capsule((x - 14, y - 18), (x + 10, y + 16), 13, ORANGE_D, 0.85)
    ellipse(446, 944, 30, 24, CREAM)
    # haunches and body, sitting very upright
    ellipse(178, 806, 92, 128, ORANGE, rot=14)
    ellipse(452, 806, 92, 128, ORANGE, rot=-14)
    ellipse(315, 700, 186, 238, ORANGE)
    ellipse(315, 752, 108, 168, CREAM)                    # chest/belly
    # tabby striping down the flanks
    for i, y in enumerate((600, 668, 736, 804)):
        capsule((168, y), (222, y + 26), 15, ORANGE_D, 0.75)
        capsule((462, y), (408, y + 26), 15, ORANGE_D, 0.75)
    # straight front legs, paws placed like a statue's
    capsule((256, 748), (250, 898), 60, ORANGE)
    capsule((374, 748), (380, 898), 60, ORANGE)
    capsule((256, 748), (250, 898), 60, ORANGE)           # keep edges clean
    for x in (250, 380):
        ellipse(x, 912, 54, 30, ORANGE)
        ellipse(x, 918, 46, 23, CREAM)
        for dx in (-18, 0, 18):
            capsule((x + dx, 900), (x + dx, 922), 4, ORANGE_D, 0.8)
    # fur texture: short strokes on the orange only, never the cream belly
    placed = 0
    while placed < 240:
        ang = rng.uniform(0, math.tau)
        rad = math.sqrt(rng.random())
        x = 315 + math.cos(ang) * rad * 172
        y = 700 + math.sin(ang) * rad * 224
        if ((x - 315) / 118) ** 2 + ((y - 752) / 178) ** 2 < 1.0:
            continue
        col = ORANGE_D if rng.random() < 0.55 else (246, 172, 96)
        capsule((x, y), (x + rng.uniform(-4, 4), y + rng.uniform(9, 18)),
                3.2, col, 0.20)
        placed += 1
    # ears, tall and unbothered
    poly([(182, 352), (198, 178), (302, 282)], ORANGE)
    poly([(332, 278), (436, 176), (448, 350)], ORANGE)
    poly([(210, 322), (222, 222), (278, 284)], PINK)
    poly([(358, 282), (414, 220), (424, 322)], PINK)
    # head, chin up
    ellipse(305, 418, 158, 142, ORANGE)
    ellipse(196, 478, 62, 56, ORANGE)                     # cheek fluff
    ellipse(418, 474, 58, 54, ORANGE)
    # small cream chin tuft
    ellipse(272, 534, 44, 26, CREAM)
    # forehead stripes
    for x in (258, 300, 342):
        capsule((x, 292), (x + (x - 300) // 6, 348), 13, ORANGE_D, 0.85)
    capsule((176, 420), (226, 436), 11, ORANGE_D, 0.7)
    capsule((438, 414), (392, 432), 11, ORANGE_D, 0.7)
    # muzzle turned away from the pot: face shifted left, gaze averted
    ellipse(258, 482, 82, 54, CREAM)
    poly([(228, 452), (262, 452), (245, 474)], (226, 110, 118))   # nose
    curve([(245, 474), (244, 488), (228, 498), (212, 492)], 5, INK)
    curve([(245, 488), (262, 500), (280, 494)], 5, INK)   # smug little mouth
    # half-lidded eyes: heavy lids, pupils slid away from the mess
    for ex, ey in ((208, 408), (326, 402)):
        ellipse(ex, ey, 30, 24, (255, 252, 244))
        ellipse(ex - 11, ey + 5, 13, 15, (74, 120, 72))   # iris, looking left
        ellipse(ex - 13, ey + 5, 5, 12, INK)              # slit pupil
        ellipse(ex - 16, ey - 1, 4, 4, (255, 255, 255))
        poly([(ex - 34, ey - 26), (ex + 34, ey - 26), (ex + 34, ey - 2),
              (ex - 34, ey + 6)], ORANGE)                 # the heavy lid
        capsule((ex - 33, ey + 5), (ex + 33, ey - 3), 6, INK)  # lid line
    # whiskers, swept back with disdain
    for dy, ln in ((-8, 118), (6, 128), (20, 112)):
        capsule((206, 478 + dy), (206 - ln, 462 + dy * 2), 3.4,
                (255, 250, 240), 0.9)
        capsule((306, 480 + dy), (306 + ln * 0.72, 466 + dy * 2), 3.4,
                (255, 250, 240), 0.75)


def finish():
    """Downscale 2x, add seeded grain and a soft vignette, return RGB bytes."""
    noise = rng.randbytes(512 * 512)   # 2x2-block grain: rich but compressible
    out = bytearray(1024 * 1024 * 3)
    col_f = [1.0 - 0.16 * ((x - 512) / 512) ** 2 for x in range(1024)]
    k = 0
    for y in range(1024):
        r0, r1 = rows[2 * y], rows[2 * y + 1]
        row_f = 1.0 - 0.16 * ((y - 512) / 512) ** 2
        base = y * 1024
        for x in range(1024):
            i = x * 6
            f = row_f * col_f[x]
            g = (noise[(y // 2) * 512 + x // 2] - 128) // 17
            out[k] = max(0, min(255, int((r0[i] + r0[i + 3] + r1[i] +
                                          r1[i + 3]) * 0.25 * f) + g))
            out[k + 1] = max(0, min(255, int((r0[i + 1] + r0[i + 4] +
                                              r1[i + 1] + r1[i + 4]) *
                                             0.25 * f) + g))
            out[k + 2] = max(0, min(255, int((r0[i + 2] + r0[i + 5] +
                                              r1[i + 2] + r1[i + 5]) *
                                             0.25 * f) + g))
            k += 3
    return bytes(out)


def write_png(path, rgb):
    raw = b"".join(b"\x00" + rgb[y * 3072:(y + 1) * 3072]
                   for y in range(1024))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(raw, 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    room()
    giant_shadow()
    floor_shadows()
    spilled_pot()
    cat()
    rgb = finish()
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    size = write_png(here, rgb)
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", rgb)
    except OSError:
        pass
    print(f"entry.png written: {size} bytes, 1024x1024")


if __name__ == "__main__":
    main()
