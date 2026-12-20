#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat -- v3, blame the dog.

Halo on, paw pointing, coffee still wet on the pointing paw; the dog
has no idea what happened. Pure standard library: scanline rasterizer
at 2x, box downsample, hand-rolled PNG encoder. Deterministic; writes
$MAKEFUN_OUTPUT_DIR/entry.png (default /output).
"""

import math
import os
import struct
import zlib

W = 1024
SS = 2
S = W * SS

OUT = (58, 40, 36)
FUR = (242, 152, 72)
FUR_D = (214, 112, 46)
CREAM = (255, 243, 222)
PINK = (244, 141, 151)
COFFEE = (74, 42, 24)
COFFEE_L = (122, 76, 42)
MUG = (64, 96, 196)         # blue mug
MUG_D = (46, 72, 156)
SWEAT = (110, 190, 235)
DOG = (196, 150, 104)
DOG_D = (122, 82, 54)
GOLD = (250, 196, 64)


def lerp(c0, c1, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c0, c1))


def rot_pt(x, y, cx, cy, ang):
    c, s = math.cos(ang), math.sin(ang)
    dx, dy = x - cx, y - cy
    return (cx + dx * c - dy * s, cy + dx * s + dy * c)


class Canvas:
    def __init__(self):
        self.buf = bytearray(S * S * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= S:
            return
        x0 = max(0, x0)
        x1 = min(S - 1, x1)
        if x1 < x0:
            return
        i = (y * S + x0) * 3
        n = x1 - x0 + 1
        self.buf[i:i + n * 3] = bytes(col) * n

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, int(x0 * SS), int(x1 * SS), col)

    def vgrad(self, y0, y1, c0, c1):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            self.span(y, 0, S - 1, lerp(c0, c1, min(1.0, max(0.0, t))))

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        c, s = math.cos(rot), math.sin(rot)
        ex = math.sqrt((rx * c) ** 2 + (ry * s) ** 2)
        ey = math.sqrt((rx * s) ** 2 + (ry * c) ** 2)
        a = (c / rx) ** 2 + (s / ry) ** 2
        for y in range(int(cy - ey), int(cy + ey) + 1):
            dy = y + 0.5 - cy
            b = 2 * dy * c * s * (1 / rx ** 2 - 1 / ry ** 2)
            k = dy * dy * ((s / rx) ** 2 + (c / ry) ** 2) - 1
            disc = b * b - 4 * a * k
            if disc < 0:
                continue
            root = math.sqrt(disc)
            self.span(y, int(cx + (-b - root) / (2 * a)),
                      int(cx + (-b + root) / (2 * a)), col)

    def poly(self, pts, col):
        p = [(x * SS, y * SS) for x, y in pts]
        ys = [q[1] for q in p]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            xs = []
            for i in range(len(p)):
                x1, y1 = p[i]
                x2, y2 = p[(i + 1) % len(p)]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[i]), int(xs[i + 1]), col)

    def line(self, x1, y1, x2, y2, r, col):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * r, dx / ln * r
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col)
        self.ellipse(x1, y1, r, r, col)
        self.ellipse(x2, y2, r, r, col)

    def path(self, pts, r, col):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, rot=0.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 6))
        pts = []
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            pts.append(rot_pt(cx + rx * math.cos(a), cy + ry * math.sin(a),
                              cx, cy, rot))
        self.path(pts, r, col)

    def blob(self, cx, cy, rx, ry, col, wobble=0.16, phase=0.0):
        pts = []
        for i in range(64):
            a = i / 64 * 2 * math.pi
            m = 1 + wobble * math.sin(3 * a + phase) \
                + wobble * 0.6 * math.sin(5 * a + phase * 2)
            pts.append((cx + rx * m * math.cos(a), cy + ry * m * math.sin(a)))
        self.poly(pts, col)

    def drop(self, cx, cy, r, col, tilt=0.0):
        pts = []
        for i in range(40):
            a = i / 40 * 2 * math.pi
            x = r * 0.72 * math.sin(a)
            y = -r * math.cos(a) - r * 0.55 * math.cos(a) ** 3
            pts.append(rot_pt(cx + x, cy + y, cx, cy, tilt))
        self.poly(pts, col)
        self.ellipse(cx - r * 0.25, cy + r * 0.35, r * 0.18, r * 0.3,
                     (225, 245, 255), rot=tilt)

    def save(self, path):
        raw = bytearray()
        buf = self.buf
        for y in range(W):
            raw.append(0)
            r0 = (2 * y) * S * 3
            r1 = r0 + S * 3
            for x in range(W):
                i = r0 + x * 6
                j = r1 + x * 6
                raw.append((buf[i] + buf[i + 3] + buf[j] + buf[j + 3] + 2) >> 2)
                raw.append((buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4] + 2) >> 2)
                raw.append((buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5] + 2) >> 2)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        with open(path, "wb") as f:
            f.write(png)
        os.chmod(path, 0o644)


# ---------------------------------------------------------------- helpers

def outlined_ellipse(cv, cx, cy, rx, ry, col, rot=0.0, w=6):
    cv.ellipse(cx, cy, rx + w, ry + w, OUT, rot)
    cv.ellipse(cx, cy, rx, ry, col, rot)


def paw_floor(cv, cx, cy, rx, ry):
    outlined_ellipse(cv, cx, cy, rx, ry, CREAM)
    for dx in (-0.34, 0.0, 0.34):
        cv.line(cx + dx * rx, cy - ry * 0.55, cx + dx * rx, cy + ry * 0.1,
                3.5, OUT)


def spill(cv, cx, cy, rx, ry, phase=0.7):
    cv.blob(cx, cy, rx, ry, COFFEE, 0.18, phase)
    cv.blob(cx - rx * 0.12, cy - ry * 0.14, rx * 0.72, ry * 0.66,
            COFFEE_L, 0.15, phase + 2.0)
    cv.arc(cx - rx * 0.2, cy - ry * 0.1, rx * 0.42, ry * 0.4,
           math.pi * 1.05, math.pi * 1.75, 5, (196, 140, 92))
    for dx, dy, r in ((1.18, 0.25, 13), (1.32, -0.3, 9), (-1.15, 0.4, 10),
                      (0.75, 0.95, 11), (-0.6, 1.0, 8), (1.05, 0.8, 7)):
        cv.ellipse(cx + dx * rx, cy + dy * ry, r, r * 0.62, COFFEE)


def sparkle(cv, cx, cy, r, col=GOLD):
    pts = []
    for i in range(8):
        a = i / 8 * 2 * math.pi - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    cv.poly(pts, col)


def mug_toppled(cv, cx, cy, k=1.0, ang=-0.3):
    def T(x, y):
        return rot_pt(cx + x * k, cy + y * k, cx, cy, ang)

    pts = []
    for i in range(21):
        a = math.pi + i / 20 * math.pi
        pts.append(T(-5 + 52 * math.cos(a), -68 + 46 * math.sin(a)))
    cv.path(pts, 17 * k, OUT)
    cv.path(pts, 11 * k, MUG)
    body = []
    for ccx, ccy, a0 in ((38, -44, -90), (38, 44, 0), (-62, 44, 90),
                         (-62, -44, 180)):
        for i in range(9):
            a = math.radians(a0 + i * 11.25)
            body.append((ccx + 32 * math.cos(a), ccy + 32 * math.sin(a)))
    big = [(x * 1.07, y * 1.1) for x, y in body]
    cv.poly([T(x, y) for x, y in big], OUT)
    cv.poly([T(x, y) for x, y in body], MUG)
    cv.poly([T(-58, -74), T(-30, -74), T(-30, 74), T(-58, 74)], MUG_D)
    hx1, hy1 = T(-16, -46)
    hx2, hy2 = T(44, -46)
    cv.line(hx1, hy1, hx2, hy2, 9 * k, (168, 196, 248))
    ox, oy = T(70, 0)
    cv.ellipse(ox, oy, 30 * k, 76 * k, OUT, rot=ang)
    cv.ellipse(ox, oy, 25 * k, 70 * k, CREAM, rot=ang)
    ix, iy = T(72, 6)
    cv.ellipse(ix, iy, 19 * k, 58 * k, COFFEE, rot=ang)
    gx, gy = T(66, -30)
    cv.ellipse(gx, gy, 6 * k, 20 * k, COFFEE_L, rot=ang)


def cat_face(cv, cx, cy, r, look=(-1.0, -0.3), ear_flat=0.85,
             mouth="o", fur=FUR, fur_d=FUR_D, brow="worried"):
    for s in (-1, 1):
        base_out = (cx + s * r * (0.66 + 0.3 * ear_flat),
                    cy - r * (0.66 - 0.42 * ear_flat))
        base_in = (cx + s * r * (0.2 + 0.16 * ear_flat),
                   cy - r * (0.94 - 0.1 * ear_flat))
        tip_up = (cx + s * r * 0.8, cy - r * 1.3)
        tip_flat = (cx + s * r * 1.48, cy - r * 0.58)
        tip = (tip_up[0] + (tip_flat[0] - tip_up[0]) * ear_flat,
               tip_up[1] + (tip_flat[1] - tip_up[1]) * ear_flat)
        tri = [base_in, tip, base_out]
        gx = sum(p[0] for p in tri) / 3
        gy = sum(p[1] for p in tri) / 3
        cv.poly([(gx + (x - gx) * 1.13, gy + (y - gy) * 1.13)
                 for x, y in tri], OUT)
        cv.poly(tri, fur)
        inner = [(gx + (x - gx) * 0.55, gy + (y - gy) * 0.55) for x, y in tri]
        cv.poly(inner, PINK)
    for s in (-1, 1):
        cv.poly([(cx + s * r * 0.88, cy + r * 0.05),
                 (cx + s * r * 1.22, cy + r * 0.34),
                 (cx + s * r * 0.82, cy + r * 0.48)], fur)
    outlined_ellipse(cv, cx, cy, r, r * 0.92, fur, w=7)
    for dx, tilt in ((-0.34, -0.35), (0.0, 0.0), (0.34, 0.35)):
        cv.line(cx + dx * r, cy - r * 0.88,
                cx + (dx + tilt * 0.22) * r, cy - r * 0.58, r * 0.045, fur_d)
    cv.ellipse(cx, cy + r * 0.42, r * 0.52, r * 0.4, CREAM)
    cv.ellipse(cx - r * 0.62, cy + r * 0.3, r * 0.17, r * 0.1, (248, 183, 160))
    cv.ellipse(cx + r * 0.62, cy + r * 0.3, r * 0.17, r * 0.1, (248, 183, 160))
    for s in (-1, 1):
        ex, ey = cx + s * r * 0.4, cy - r * 0.1
        outlined_ellipse(cv, ex, ey, r * 0.215, r * 0.27, (255, 255, 255), w=5)
        ix = ex + look[0] * r * 0.1
        iy = ey + look[1] * r * 0.1
        cv.ellipse(ix, iy, r * 0.115, r * 0.15, (52, 140, 84))
        cv.ellipse(ix, iy, r * 0.055, r * 0.1, (24, 18, 16))
        cv.ellipse(ix - r * 0.04, iy - r * 0.06, r * 0.035, r * 0.045,
                   (255, 255, 255))
        if brow == "worried":
            cv.line(ex - s * r * 0.2, ey - r * 0.46,
                    ex + s * r * 0.2, ey - r * 0.34, r * 0.035, OUT)
        elif brow == "angel":
            cv.arc(ex, ey - r * 0.3, r * 0.2, r * 0.12,
                   math.pi * 1.15, math.pi * 1.85, r * 0.03, OUT)
    cv.poly([(cx - r * 0.11, cy + r * 0.3), (cx + r * 0.11, cy + r * 0.3),
             (cx, cy + r * 0.44)], PINK)
    if mouth == "o":
        outlined_ellipse(cv, cx, cy + r * 0.62, r * 0.1, r * 0.13,
                         (120, 52, 48), w=4)
        cv.ellipse(cx, cy + r * 0.68, r * 0.055, r * 0.05, PINK)
    elif mouth == "w":
        cv.arc(cx - r * 0.13, cy + r * 0.48, r * 0.13, r * 0.11,
               math.pi * 0.1, math.pi * 0.95, r * 0.028, OUT)
        cv.arc(cx + r * 0.13, cy + r * 0.48, r * 0.13, r * 0.11,
               math.pi * 0.05, math.pi * 0.9, r * 0.028, OUT)
    elif mouth == "flat":
        cv.line(cx - r * 0.16, cy + r * 0.62, cx + r * 0.16, cy + r * 0.58,
                r * 0.03, OUT)
    for s in (-1, 1):
        for i, dy in enumerate((-0.06, 0.08, 0.22)):
            cv.line(cx + s * r * 0.42, cy + r * (0.36 + dy * 0.5),
                    cx + s * r * 1.18, cy + r * (0.3 + dy * 1.5),
                    3.2, (120, 92, 74))


def dog(cv, cx, cy):
    """Small bewildered dog, sitting, head tilted, paws half-raised."""
    # wagging tail + motion arcs
    cv.path([(cx + 118, cy + 210), (cx + 196, cy + 170), (cx + 224, cy + 96)],
            26, OUT)
    cv.path([(cx + 118, cy + 210), (cx + 196, cy + 170), (cx + 224, cy + 96)],
            19, DOG)
    cv.arc(cx + 196, cy + 130, 66, 66, -0.6, 0.7, 6, (170, 140, 110))
    # body + belly + haunches
    outlined_ellipse(cv, cx, cy + 150, 138, 168, DOG, w=7)
    cv.ellipse(cx - 6, cy + 196, 82, 112, CREAM)
    for s in (-1, 1):
        outlined_ellipse(cv, cx + s * 104, cy + 268, 62, 70, DOG, w=6)
    # front legs half-raised in a shrug
    for s in (-1, 1):
        cv.line(cx + s * 74, cy + 150, cx + s * 138, cy + 66, 38, OUT)
        cv.line(cx + s * 74, cy + 150, cx + s * 138, cy + 66, 31, DOG)
        outlined_ellipse(cv, cx + s * 146, cy + 52, 40, 46, CREAM, w=5)
        cv.ellipse(cx + s * 146, cy + 66, 17, 13, PINK)
        for dx in (-0.5, 0.0, 0.5):
            cv.ellipse(cx + s * 146 + dx * 40, cy + 30, 8, 10, PINK)
    # floppy ears behind head
    outlined_ellipse(cv, cx - 118, cy - 66, 52, 118, DOG_D, rot=0.35, w=6)
    outlined_ellipse(cv, cx + 122, cy - 84, 52, 118, DOG_D, rot=-0.3, w=6)
    # head, tilted: draw features offset up-left
    outlined_ellipse(cv, cx, cy - 70, 132, 120, DOG, w=7)
    cv.ellipse(cx + 62, cy - 118, 52, 44, DOG_D)      # eye patch spot
    # snout
    outlined_ellipse(cv, cx - 14, cy - 6, 76, 56, CREAM, w=5)
    outlined_ellipse(cv, cx - 16, cy - 34, 30, 22, (40, 30, 28), w=3)
    cv.ellipse(cx - 26, cy - 42, 10, 7, (255, 255, 255))
    # wavy confused mouth + tongue lolling
    pts = [(cx - 52 + i * 13, cy + 22 + (9 if i % 2 else -4))
           for i in range(7)]
    cv.path(pts, 5, OUT)
    cv.poly([(cx + 6, cy + 26), (cx + 44, cy + 26), (cx + 40, cy + 84),
             (cx + 12, cy + 88)], OUT)
    cv.poly([(cx + 11, cy + 29), (cx + 39, cy + 29), (cx + 36, cy + 78),
             (cx + 16, cy + 81)], PINK)
    cv.line(cx + 25, cy + 36, cx + 25, cy + 72, 4, (214, 104, 118))
    # eyes: one squinting at the cat, one wide
    outlined_ellipse(cv, cx - 56, cy - 104, 27, 32, (255, 255, 255), w=5)
    cv.ellipse(cx - 66, cy - 100, 12, 16, (30, 22, 20))
    cv.ellipse(cx - 70, cy - 108, 4, 5, (255, 255, 255))
    cv.line(cx - 84, cy - 146, cx - 30, cy - 156, 7, OUT)   # raised brow
    outlined_ellipse(cv, cx + 58, cy - 112, 29, 35, (255, 255, 255), w=5)
    cv.ellipse(cx + 48, cy - 108, 13, 17, (30, 22, 20))
    cv.ellipse(cx + 44, cy - 116, 4, 5, (255, 255, 255))
    cv.line(cx + 30, cy - 162, cx + 86, cy - 150, 7, OUT)


# ---------------------------------------------------------------- scene v3

def scene(cv):
    cv.vgrad(0, 692, (222, 232, 244), (198, 214, 234))
    cv.rect(0, 692, W, W, (172, 124, 86))
    for y in (762, 840, 924):
        cv.line(0, y, W, y, 4, (146, 100, 64))
    for x, y0, y1 in ((300, 692, 762), (720, 762, 840), (480, 840, 924)):
        cv.line(x, y0, x, y1, 4, (146, 100, 64))
    cv.rect(0, 676, W, 696, (250, 250, 246))
    # rug
    cv.ellipse(512, 908, 488, 104, (88, 110, 168))
    cv.ellipse(512, 908, 448, 88, (116, 140, 196))
    cv.ellipse(512, 908, 380, 68, (142, 166, 214))

    # (mug + spill drawn last, in the foreground between the suspects)

    # ---- cat, left, performing innocence
    cv.ellipse(268, 946, 224, 36, (140, 96, 62))
    tail = [(128, 900), (66, 820), (64, 680), (104, 576)]
    cv.path(tail, 44, OUT)
    cv.path(tail, 36, FUR)
    for x, y in ((70, 750), (78, 640)):
        cv.line(x - 28, y + 8, x + 28, y - 8, 11, FUR_D)
    cv.ellipse(104, 576, 38, 38, CREAM)
    outlined_ellipse(cv, 272, 706, 196, 252, FUR, w=7)
    for s in (-1, 1):
        outlined_ellipse(cv, 272 + s * 148, 856, 84, 100, FUR, w=6)
    cv.ellipse(272, 764, 104, 164, CREAM)
    for i, y in enumerate((606, 672, 738)):
        cv.line(96, y, 142, y + 24, 11, FUR_D)
    # paw pressed to chest: "who, me?"
    cv.line(196, 664, 252, 726, 46, OUT)
    cv.line(196, 664, 252, 726, 38, FUR)
    outlined_ellipse(cv, 262, 738, 46, 52, CREAM, w=6)
    cv.ellipse(262, 752, 19, 14, PINK)
    for dx in (-0.5, 0.0, 0.5):
        cv.ellipse(262 + dx * 46, 714, 9, 11, PINK)
    paw_floor(cv, 216, 922, 58, 32)

    # face: eyes rolled heavenward, ears up, sweet little mouth
    cat_face(cv, 272, 380, 182, look=(0.25, -1.0), ear_flat=0.18,
             mouth="w", brow="angel")
    # halo, slightly crooked
    cv.arc(272, 148, 118, 34, 0, 2 * math.pi, 17, (252, 226, 150), rot=-0.07)
    cv.arc(272, 148, 118, 34, 0, 2 * math.pi, 10, GOLD, rot=-0.07)
    sparkle(cv, 112, 120, 30)
    sparkle(cv, 442, 96, 24)
    sparkle(cv, 468, 212, 18)
    # one betraying sweat drop behind the ear
    cv.drop(486, 330, 22, SWEAT, tilt=0.8)

    # pointing arm at the dog -- paw still wet with coffee
    cv.line(424, 648, 562, 548, 50, OUT)
    cv.line(424, 648, 562, 548, 42, FUR)
    cv.line(466, 616, 506, 590, 12, FUR_D)
    outlined_ellipse(cv, 588, 538, 52, 48, CREAM, rot=-0.5, w=6)
    cv.line(620, 518, 688, 492, 21, OUT)      # accusing toe
    cv.line(620, 518, 688, 492, 15, CREAM)
    for dx, dy in ((566, 504), (596, 492)):
        cv.ellipse(dx, dy, 15, 17, CREAM)
        cv.arc(dx, dy, 15, 17, math.pi * 0.9, math.pi * 2.0, 4, OUT)
    cv.blob(582, 556, 30, 20, COFFEE, 0.3, 0.6)   # wet coffee on the paw
    cv.line(592, 572, 594, 612, 7, COFFEE)        # ...and dripping

    # ---- dog, right, bewildered
    cv.ellipse(806, 946, 196, 34, (140, 96, 62))
    dog(cv, 796, 620)
    cv.drop(958, 356, 24, SWEAT, tilt=0.7)
    cv.drop(636, 420, 19, SWEAT, tilt=-0.8)

    # foreground: the toppled mug and its spill, between the suspects,
    # plus one damning coffee paw-print on the cat's side
    spill(cv, 528, 936, 210, 50, phase=2.9)
    mug_toppled(cv, 500, 862, k=1.02, ang=-0.14)
    cv.line(572, 894, 592, 930, 12, COFFEE)
    cv.ellipse(330, 948, 30, 20, COFFEE)
    for dx, dy in ((-26, -20), (0, -28), (26, -20)):
        cv.ellipse(330 + dx, 948 + dy, 11, 13, COFFEE)
    for x, y, r in ((676, 902, 9), (404, 884, 7)):
        cv.ellipse(x, y, r, r * 1.25, COFFEE)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    scene(cv)
    cv.save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
