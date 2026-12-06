#!/usr/bin/env python3
"""Draw the cutest puppy: a deterministic, pure-stdlib procedural picture.

The scene is painted on a 2048x2048 supersampled canvas with scanline
spans and small analytic shapes, then box-downsampled to 1024x1024 and
written as a PNG using only zlib/struct from the standard library.
"""
import math
import os
import random
import struct
import sys
import zlib

SIZE = 1024
SS = 2
W = SIZE * SS


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * W * 3)

    def span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= W:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 1.0 - alpha
            r, g, b = color
            for i in range(base, base + n * 3, 3):
                self.px[i] = int(self.px[i] * inv + r * alpha)
                self.px[i + 1] = int(self.px[i + 1] * inv + g * alpha)
                self.px[i + 2] = int(self.px[i + 2] * inv + b * alpha)

    def rect(self, x, y, w, h, color, alpha=1.0):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x * SS, (x + w) * SS - 1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, color, alpha)

    def ellipse_rot(self, cx, cy, rx, ry, deg, color, alpha=1.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry)
        for y in range(int(cy - ext), int(cy + ext) + 1):
            if y < 0 or y >= W:
                continue
            run_start = None
            for x in range(int(cx - ext), int(cx + ext) + 1):
                dx, dy = x - cx, y - cy
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                inside = u * u + v * v <= 1.0
                if inside and run_start is None:
                    run_start = x
                elif not inside and run_start is not None:
                    self.span(y, run_start, x - 1, color, alpha)
                    run_start = None
            if run_start is not None:
                self.span(y, run_start, int(cx + ext), color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            hits = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self.span(y, hits[i], hits[i + 1], color, alpha)

    def thick_line(self, pts, width, color, alpha=1.0):
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
            for s in range(steps + 1):
                t = s / steps
                self.ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                             width / 2, width / 2, color, alpha)

    def curve(self, p0, p1, p2, width, color, alpha=1.0):
        pts = []
        for i in range(41):
            t = i / 40
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.thick_line(pts, width, color, alpha)

    def heart(self, cx, cy, s, color, alpha=1.0):
        pts = []
        for i in range(60):
            t = 2 * math.pi * i / 60
            x = 16 * math.sin(t) ** 3
            y = (13 * math.cos(t) - 5 * math.cos(2 * t)
                 - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((cx + x * s / 16, cy - y * s / 16))
        self.polygon(pts, color, alpha)

    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        src = self.px
        for y in range(SIZE):
            row0 = (2 * y) * W * 3
            row1 = (2 * y + 1) * W * 3
            dst = y * SIZE * 3
            for x in range(SIZE):
                i0 = row0 + 6 * x
                i1 = row1 + 6 * x
                o = dst + 3 * x
                out[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3] + 2) >> 2
                out[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4] + 2) >> 2
                out[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5] + 2) >> 2
        return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)


# Palette
SKY_TOP = (168, 224, 248)
SKY_LOW = (255, 240, 205)
SUN = (255, 214, 110)
CLOUD = (255, 252, 245)
HILL_FAR = (168, 216, 160)
HILL_NEAR = (126, 199, 120)
GRASS_TOP = (143, 214, 122)
GRASS_LOW = (92, 176, 92)
FUR = (246, 193, 116)
FUR_LIGHT = (252, 214, 150)
FUR_DARK = (205, 138, 72)
EAR = (186, 112, 58)
EAR_IN = (232, 160, 140)
CREAM = (255, 244, 222)
PATCH = (222, 158, 92)
NOSE = (92, 54, 48)
EYE = (58, 36, 30)
BLUSH = (248, 150, 150)
TONGUE = (248, 138, 160)
BANDANA = (240, 92, 92)
BANDANA_DARK = (214, 66, 72)
WHITE = (255, 255, 255)


def cloud(c, cx, cy, s):
    for dx, dy, rx, ry in ((-70, 12, 70, 34), (0, -14, 88, 46),
                           (72, 10, 66, 32), (0, 18, 110, 30)):
        c.ellipse(cx + dx * s, cy + dy * s, rx * s, ry * s, CLOUD, 0.92)


def flower(c, cx, cy, s, petal):
    for k in range(5):
        a = 2 * math.pi * k / 5 - math.pi / 2
        c.ellipse(cx + 11 * s * math.cos(a), cy + 11 * s * math.sin(a),
                  10 * s, 10 * s, petal)
    c.ellipse(cx, cy, 7 * s, 7 * s, (255, 205, 80))


def butterfly(c, cx, cy, s, color):
    c.ellipse_rot(cx - 20 * s, cy - 8 * s, 22 * s, 13 * s, -32, color, 0.95)
    c.ellipse_rot(cx + 20 * s, cy - 8 * s, 22 * s, 13 * s, 32, color, 0.95)
    c.ellipse_rot(cx - 15 * s, cy + 12 * s, 16 * s, 10 * s, 30, color, 0.85)
    c.ellipse_rot(cx + 15 * s, cy + 12 * s, 16 * s, 10 * s, -30, color, 0.85)
    c.ellipse(cx, cy, 5 * s, 18 * s, (90, 64, 70))
    c.curve((cx, cy - 14 * s), (cx - 12 * s, cy - 30 * s),
            (cx - 20 * s, cy - 32 * s), 3 * s, (90, 64, 70))
    c.curve((cx, cy - 14 * s), (cx + 12 * s, cy - 30 * s),
            (cx + 20 * s, cy - 32 * s), 3 * s, (90, 64, 70))


def draw():
    c = Canvas()
    rng = random.Random(20261206)

    # Sky gradient, sun with a soft halo, clouds.
    for y in range(0, 760, 4):
        c.rect(0, y, SIZE, 4, mix(SKY_TOP, SKY_LOW, y / 760))
    c.rect(0, 760, SIZE, SIZE - 760, SKY_LOW)
    for r, a in ((150, 0.16), (118, 0.22), (92, 0.30)):
        c.ellipse(862, 148, r, r, SUN, a)
    c.ellipse(862, 148, 66, 66, SUN)
    c.ellipse(862, 148, 54, 54, (255, 228, 150))
    cloud(c, 178, 132, 0.95)
    cloud(c, 560, 84, 0.62)
    cloud(c, 880, 318, 0.55)

    # Rolling hills and the meadow the puppy sits in.
    c.ellipse(120, 790, 520, 210, HILL_FAR)
    c.ellipse(930, 800, 520, 220, HILL_FAR)
    c.ellipse(512, 1010, 780, 330, HILL_NEAR)
    for y in range(700, SIZE, 4):
        t = (y - 700) / (SIZE - 700)
        c.rect(0, y, SIZE, 4, mix(GRASS_TOP, GRASS_LOW, t), 0.55)
    c.ellipse(512, 1030, 760, 300, GRASS_TOP, 0.35)

    # Distant tiny flowers and grass flecks (behind the puppy).
    petals = [(255, 170, 190), (255, 255, 255), (255, 214, 120), (196, 170, 245)]
    for _ in range(90):
        x = rng.uniform(20, 1004)
        y = rng.uniform(720, 1000)
        if 250 < x < 774 and y < 940:
            continue
        flower(c, x, y, rng.uniform(0.35, 0.7), rng.choice(petals))
    for _ in range(260):
        x = rng.uniform(10, 1014)
        y = rng.uniform(720, 1014)
        c.thick_line([(x, y), (x + rng.uniform(-6, 6), y - rng.uniform(10, 24))],
                     3, mix(GRASS_LOW, (60, 140, 70), rng.random()), 0.7)

    # Soft ground shadow under the puppy.
    for rx, ry, a in ((330, 62, 0.16), (280, 50, 0.18), (225, 40, 0.20)):
        c.ellipse(512, 948, rx, ry, (46, 110, 62), a)

    # Wagging tail peeking out on the right, cream tip.
    c.curve((660, 850), (830, 830), (862, 668), 74, FUR_DARK)
    c.curve((660, 850), (830, 830), (862, 668), 54, FUR)
    c.ellipse(862, 664, 42, 52, CREAM)
    c.ellipse(848, 640, 26, 30, WHITE, 0.8)

    # Haunches and the round little body.
    c.ellipse(330, 862, 118, 96, FUR_DARK)
    c.ellipse(694, 862, 118, 96, FUR_DARK)
    c.ellipse(512, 792, 218, 196, FUR)
    c.ellipse(512, 824, 150, 142, FUR_LIGHT)
    c.ellipse(512, 846, 108, 112, CREAM)

    # Back paws splayed out sideways.
    for cx, flip in ((268, -1), (756, 1)):
        c.ellipse_rot(cx, 930, 92, 46, 14 * flip, FUR_LIGHT)
        c.ellipse_rot(cx + 8 * flip, 936, 66, 34, 14 * flip, CREAM)
        for k in (-1, 0, 1):
            c.thick_line([(cx + (34 + 26 * k) * flip, 912),
                          (cx + (40 + 26 * k) * flip, 940)], 5, FUR_DARK, 0.75)
        c.ellipse(cx + 30 * flip, 944, 16, 10, (240, 170, 160), 0.9)

    # Front legs standing straight, oversized paws in front.
    for cx in (424, 600):
        c.ellipse(cx, 852, 52, 104, FUR)
        c.ellipse(cx, 862, 38, 92, FUR_LIGHT)
        c.ellipse(cx, 946, 66, 38, CREAM)
        for k in (-1, 1):
            c.thick_line([(cx + 24 * k, 922), (cx + 24 * k, 950)], 5, FUR_DARK, 0.8)

    # Floppy ears first, so the head overlaps their tops.
    for cx, deg, flip in ((238, 16, -1), (786, -16, 1)):
        c.ellipse_rot(cx, 468, 104, 238, deg, EAR)
        c.ellipse_rot(cx + 10 * flip, 486, 72, 196, deg, mix(EAR, FUR_DARK, 0.45))
        c.ellipse_rot(cx + 22 * flip, 500, 44, 150, deg, EAR_IN, 0.85)
        c.ellipse(cx, 694, 58, 44, EAR)
    # The huge round head.
    c.ellipse(512, 442, 302, 276, FUR)
    c.ellipse(512, 420, 282, 252, FUR_LIGHT, 0.55)
    # Forehead tuft: three soft bumps of hair.
    for dx, dy, r in ((-46, -262, 34), (0, -278, 40), (48, -260, 32)):
        c.ellipse(512 + dx, 442 + dy, r, r * 0.82, FUR)
        c.ellipse(512 + dx, 442 + dy - 6, r * 0.66, r * 0.52, FUR_LIGHT)
    # A caramel patch over the puppy's left eye (viewer's right).
    c.ellipse_rot(652, 408, 92, 104, -12, PATCH, 0.55)
    c.ellipse_rot(652, 408, 76, 88, -12, mix(PATCH, FUR, 0.35), 0.5)

    # Muzzle, nose, smiling mouth and a tiny tongue.
    c.ellipse(512, 572, 158, 112, CREAM)
    c.ellipse(512, 556, 132, 88, WHITE, 0.55)
    c.ellipse(512, 528, 56, 40, NOSE)
    c.ellipse(512, 540, 44, 26, mix(NOSE, (140, 84, 74), 0.55))
    c.ellipse(492, 514, 18, 10, WHITE, 0.85)
    c.thick_line([(512, 562), (512, 592)], 7, NOSE)
    c.curve((512, 592), (478, 626), (440, 606), 8, NOSE)
    c.curve((512, 592), (546, 626), (584, 606), 8, NOSE)
    c.ellipse(512, 636, 34, 40, TONGUE)
    c.ellipse(512, 624, 26, 26, (252, 168, 186))
    c.thick_line([(512, 612), (512, 656)], 5, (226, 104, 132), 0.8)

    # Enormous glossy eyes with lashes and raised brows.
    for cx in (388, 636):
        c.curve((cx - 58, 336), (cx, 312), (cx + 58, 336), 11, FUR_DARK, 0.75)
        c.ellipse(cx, 436, 57, 72, EYE)
        c.ellipse(cx, 452, 46, 56, (84, 48, 38))
        c.ellipse(cx, 436, 34, 46, (40, 24, 22))
        c.ellipse(cx - 18, 408, 17, 22, WHITE)
        c.ellipse(cx + 20, 466, 9, 12, WHITE, 0.9)
        c.ellipse(cx + 6, 398, 6, 8, WHITE, 0.75)
        flip = -1 if cx < 512 else 1
        for k in range(3):
            x0 = cx + flip * (44 + 8 * k)
            y0 = 392 + 16 * k
            c.thick_line([(x0, y0), (x0 + flip * 26, y0 - 14 + 8 * k)], 7, EYE)

    # Rosy blush cheeks.
    for cx in (322, 702):
        for rx, ry, a in ((62, 34, 0.35), (46, 25, 0.4), (30, 16, 0.45)):
            c.ellipse(cx, 548, rx, ry, BLUSH, a)

    # A pink bow on the left ear.
    for dx, deg in ((-34, -28), (34, 28)):
        c.ellipse_rot(238 + dx, 262, 40, 24, deg, (248, 120, 168))
        c.ellipse_rot(238 + dx, 262, 26, 14, deg, (252, 158, 192))
    c.ellipse(238, 262, 17, 17, (232, 84, 140))
    c.ellipse(232, 256, 6, 6, WHITE, 0.85)


    # Coral bandana with white dots, tied at the side.
    c.polygon([(368, 676), (656, 676), (512, 806)], BANDANA)
    c.polygon([(368, 676), (656, 676), (620, 716), (404, 716)], BANDANA_DARK)
    for x, y in ((452, 712), (512, 700), (572, 712), (482, 748),
                 (542, 748), (512, 778)):
        c.ellipse(x, y, 11, 11, WHITE, 0.92)
    c.ellipse(652, 690, 30, 26, BANDANA_DARK)
    c.polygon([(652, 700), (706, 748), (664, 762)], BANDANA)
    c.polygon([(640, 706), (612, 766), (656, 758)], BANDANA_DARK)

    # A chewy bone on the left, a striped ball on the right.
    c.thick_line([(128, 928), (216, 884)], 34, CREAM)
    for x, y in ((118, 908), (126, 946), (208, 862), (226, 898)):
        c.ellipse(x, y, 27, 27, CREAM)
        c.ellipse(x - 6, y - 7, 12, 12, WHITE, 0.8)
    c.ellipse(874, 916, 58, 58, (96, 178, 240))
    c.ellipse_rot(874, 916, 58, 24, -24, (255, 214, 110))
    c.ellipse_rot(874, 916, 58, 12, -24, (248, 120, 140))
    c.ellipse(852, 890, 16, 11, WHITE, 0.85)

    # Floating hearts, sparkles and two butterflies.
    c.heart(150, 470, 34, (248, 120, 150), 0.95)
    c.heart(884, 500, 27, (248, 150, 170), 0.9)
    c.heart(820, 392, 18, (252, 180, 196), 0.9)
    c.heart(206, 592, 18, (252, 180, 196), 0.85)
    for x, y, s in ((116, 330, 16), (930, 640, 14), (742, 196, 12), (300, 150, 11)):
        c.polygon([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
                   (x + s * 0.28, y + s * 0.28), (x, y + s),
                   (x - s * 0.28, y + s * 0.28), (x - s, y),
                   (x - s * 0.28, y - s * 0.28)], (255, 206, 92), 0.95)
    butterfly(c, 168, 700, 0.9, (170, 140, 245))
    butterfly(c, 884, 724, 0.75, (248, 160, 90))

    # Foreground flowers framing the bottom corners.
    for x, y, s, col in ((66, 972, 1.5, (255, 150, 180)),
                         (150, 1000, 1.2, (255, 255, 255)),
                         (958, 976, 1.5, (196, 170, 245)),
                         (872, 1004, 1.15, (255, 190, 200)),
                         (330, 1006, 1.0, (255, 214, 120)),
                         (700, 1010, 1.0, (255, 170, 190))):
        flower(c, x, y, s, col)
    for _ in range(70):
        x = rng.choice((rng.uniform(6, 300), rng.uniform(724, 1018)))
        y = rng.uniform(940, 1018)
        c.thick_line([(x, y), (x + rng.uniform(-7, 7), y - rng.uniform(14, 30))],
                     4, mix(GRASS_LOW, (52, 128, 66), rng.random()), 0.8)

    return c.downsample()


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.environ.get(
        "OUTPUT_PATH", "/output/entry.png")
    write_png(out, draw())


if __name__ == "__main__":
    main()
