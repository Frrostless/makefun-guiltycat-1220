#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat -- v2, the evidence trail.

Coffee paw-prints lead from the spill straight to a cat hiding in a
houseplant. Pure standard library: scanline rasterizer at 2x, box
downsample, hand-rolled PNG encoder. Deterministic; writes
$MAKEFUN_OUTPUT_DIR/entry.png (default /output).
"""

import math
import os
import struct
import zlib

W = 1024
SS = 2
S = W * SS

OUT = (62, 40, 32)
FUR = (242, 152, 72)
FUR_D = (214, 112, 46)
CREAM = (255, 243, 222)
PINK = (244, 141, 151)
COFFEE = (74, 42, 24)
COFFEE_L = (122, 76, 42)
MUG = (196, 62, 58)         # red mug this time
MUG_D = (158, 44, 42)
SWEAT = (110, 190, 235)
LEAF = (66, 148, 82)
LEAF_D = (44, 112, 60)
LEAF_L = (104, 184, 106)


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


def spill(cv, cx, cy, rx, ry, phase=0.7):
    cv.blob(cx, cy, rx, ry, COFFEE, 0.18, phase)
    cv.blob(cx - rx * 0.12, cy - ry * 0.14, rx * 0.72, ry * 0.66,
            COFFEE_L, 0.15, phase + 2.0)
    cv.arc(cx - rx * 0.2, cy - ry * 0.1, rx * 0.42, ry * 0.4,
           math.pi * 1.05, math.pi * 1.75, 5, (196, 140, 92))
    for dx, dy, r in ((1.18, 0.25, 13), (1.32, -0.3, 9), (-1.15, 0.4, 10),
                      (0.75, 0.95, 11), (-0.6, 1.0, 8), (1.05, 0.8, 7)):
        cv.ellipse(cx + dx * rx, cy + dy * ry, r, r * 0.62, COFFEE)


def paw_print(cv, cx, cy, r, ang, col):
    """Coffee paw-print: main pad + three toes, rotated to travel dir."""
    def T(x, y):
        return rot_pt(cx + x, cy + y, cx, cy, ang)
    px, py = T(0, r * 0.22)
    cv.ellipse(px, py, r * 0.7, r * 0.58, col, rot=ang)
    for dx, dy in ((-0.52, -0.4), (0.0, -0.58), (0.52, -0.4)):
        tx, ty = T(dx * r, dy * r)
        cv.ellipse(tx, ty, r * 0.3, r * 0.38, col, rot=ang)


def leaf(cv, cx, cy, length, width, ang, col):
    """Pointed leaf along direction ang, with a centre vein."""
    pts = []
    for i in range(25):
        t = i / 24
        wdt = width * math.sin(math.pi * t) ** 0.8
        pts.append(rot_pt(cx + length * t, cy - wdt, cx, cy, ang))
    for i in range(24, -1, -1):
        t = i / 24
        wdt = width * math.sin(math.pi * t) ** 0.8
        pts.append(rot_pt(cx + length * t, cy + wdt, cx, cy, ang))
    cv.poly(pts, col)
    tx, ty = rot_pt(cx + length * 0.94, cy, cx, cy, ang)
    cv.line(cx, cy, tx, ty, 3.5, LEAF_D)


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
    cv.line(hx1, hy1, hx2, hy2, 9 * k, (248, 170, 160))
    ox, oy = T(70, 0)
    cv.ellipse(ox, oy, 30 * k, 76 * k, OUT, rot=ang)
    cv.ellipse(ox, oy, 25 * k, 70 * k, CREAM, rot=ang)
    ix, iy = T(72, 6)
    cv.ellipse(ix, iy, 19 * k, 58 * k, COFFEE, rot=ang)
    gx, gy = T(66, -30)
    cv.ellipse(gx, gy, 6 * k, 20 * k, COFFEE_L, rot=ang)


def cat_face(cv, cx, cy, r, look=(-1.0, -0.3), ear_flat=0.85,
             mouth="o", fur=FUR, fur_d=FUR_D):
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
        cv.line(ex - s * r * 0.2, ey - r * 0.46,
                ex + s * r * 0.2, ey - r * 0.34, r * 0.035, OUT)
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


# ---------------------------------------------------------------- scene v2

def scene(cv):
    # sage wall, wooden floor
    cv.vgrad(0, 690, (226, 238, 220), (204, 224, 198))
    cv.rect(0, 690, W, W, (186, 138, 92))
    for y in (758, 838, 922):
        cv.line(0, y, W, y, 4, (158, 110, 68))
    for x, y0, y1 in ((260, 690, 758), (700, 758, 838), (420, 838, 922),
                      (880, 922, 1024)):
        cv.line(x, y0, x, y1, 4, (158, 110, 68))
    cv.rect(0, 674, W, 694, (248, 250, 240))
    # wall clock, stopped at the moment of the crime
    outlined_ellipse(cv, 238, 236, 104, 104, (252, 250, 244), w=10)
    for i in range(12):
        a = i / 12 * 2 * math.pi
        cv.line(238 + 82 * math.cos(a), 236 + 82 * math.sin(a),
                238 + 92 * math.cos(a), 236 + 92 * math.sin(a), 4, OUT)
    cv.line(238, 236, 238, 172, 8, OUT)
    cv.line(238, 236, 292, 262, 8, OUT)
    cv.ellipse(238, 236, 11, 11, MUG)
    # long rug under the whole crime scene
    cv.ellipse(500, 916, 492, 96, (150, 74, 66))
    cv.ellipse(500, 916, 452, 80, (196, 112, 92))
    cv.ellipse(500, 916, 386, 62, (222, 150, 120))

    # the crime: toppled mug + spill, lower left
    spill(cv, 268, 896, 204, 56, phase=1.3)
    mug_toppled(cv, 238, 796, k=1.14, ang=0.24)
    cv.line(330, 842, 356, 886, 13, COFFEE)
    for x, y, r in ((392, 820, 10), (120, 742, 8), (428, 872, 7)):
        cv.ellipse(x, y, r, r * 1.25, COFFEE)

    # evidence trail: coffee paw-prints curving to the plant,
    # alternating feet, fading as the coffee runs out
    trail = [(478, 858), (542, 918), (604, 850), (662, 912), (712, 848)]
    for i, (x, y) in enumerate(trail):
        col = lerp(COFFEE, (170, 120, 84), i / (len(trail) + 2))
        paw_print(cv, x, y, 42, ang=math.radians(82 if i % 2 else 98),
                  col=col)

    # puffed tail sticking out behind the pot, giving the game away
    tail = [(902, 880), (972, 800), (984, 660), (950, 540)]
    cv.path(tail, 46, OUT)
    cv.path(tail, 38, FUR)
    for x, y in ((978, 724), (972, 614)):
        cv.line(x - 30, y + 10, x + 30, y - 10, 12, FUR_D)
    cv.ellipse(950, 540, 40, 40, CREAM)
    cv.arc(950, 540, 40, 40, math.pi * 0.6, math.pi * 1.9, 5, OUT)

    # back layer of leaves
    leaf(cv, 800, 620, 330, 74, math.radians(-158), LEAF_D)
    leaf(cv, 820, 610, 350, 80, math.radians(-112), LEAF_D)
    leaf(cv, 830, 610, 320, 76, math.radians(-66), LEAF_D)
    leaf(cv, 840, 630, 300, 70, math.radians(-24), LEAF_D)
    leaf(cv, 810, 600, 300, 66, math.radians(-136), LEAF)
    leaf(cv, 835, 600, 290, 64, math.radians(-44), LEAF)

    # cat body hinted behind pot, then the guilty face in the leaves
    outlined_ellipse(cv, 818, 668, 158, 140, FUR, w=7)
    cat_face(cv, 812, 442, 168, look=(-0.75, 0.55), ear_flat=0.92,
             mouth="flat")

    # terracotta pot
    cv.ellipse(820, 956, 168, 30, (140, 94, 58))
    cv.poly([(688, 700), (952, 700), (916, 946), (724, 946)], OUT)
    cv.poly([(698, 706), (942, 706), (908, 938), (732, 938)],
            (198, 106, 72))
    cv.poly([(698, 706), (780, 706), (764, 938), (732, 938)],
            (216, 128, 88))
    cv.rect(672, 648, 968, 712, OUT)
    cv.rect(682, 656, 958, 704, (212, 118, 80))
    cv.rect(682, 656, 958, 676, (228, 144, 100))
    cv.ellipse(820, 652, 132, 20, (96, 64, 44))   # soil

    # paws gripping the rim -- left one still wet with coffee
    for px, wet in ((706, True), (934, False)):
        outlined_ellipse(cv, px, 668, 52, 42, CREAM, w=6)
        for dx in (-0.36, 0.0, 0.36):
            cv.line(px + dx * 52, 640, px + dx * 52, 672, 4, OUT)
        if wet:
            cv.blob(px + 6, 686, 34, 20, COFFEE, 0.3, 1.0)
            cv.line(px + 18, 700, px + 20, 748, 7, COFFEE)

    # front leaves framing (not covering) the face
    leaf(cv, 640, 600, 240, 58, math.radians(-102), LEAF_L)
    leaf(cv, 972, 580, 230, 56, math.radians(-72), LEAF_L)
    leaf(cv, 676, 318, 220, 52, math.radians(-146), LEAF)
    leaf(cv, 944, 308, 210, 50, math.radians(-32), LEAF)
    leaf(cv, 806, 252, 190, 46, math.radians(-88), LEAF_L)

    # a leaf stuck on the head + sweat
    leaf(cv, 772, 292, 96, 26, math.radians(-24), LEAF_L)
    cv.drop(548, 300, 26, SWEAT, tilt=-0.7)
    cv.drop(566, 420, 20, SWEAT, tilt=-1.0)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    scene(cv)
    cv.save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
