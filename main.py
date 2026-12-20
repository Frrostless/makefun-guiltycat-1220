#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat -- v4, frantic cleanup.

Mopping the spill with both paws, mug worn upside-down as a hat,
coffee dripping down its face. Pure standard library: scanline
rasterizer at 2x, box downsample, hand-rolled PNG encoder.
Deterministic; writes $MAKEFUN_OUTPUT_DIR/entry.png (default /output).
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
MUG = (240, 176, 48)        # mustard mug
MUG_D = (208, 140, 28)
SWEAT = (110, 190, 235)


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


def cat_face(cv, cx, cy, r, look=(0.0, 0.0), ear_flat=0.9,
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
    elif mouth == "grit":
        # teeth-gritting grimace
        outlined_ellipse(cv, cx, cy + r * 0.6, r * 0.2, r * 0.11,
                         (255, 255, 255), w=4)
        for dx in (-0.1, 0.0, 0.1):
            cv.line(cx + dx * r, cy + r * 0.51, cx + dx * r, cy + r * 0.69,
                    3.5, OUT)
        cv.line(cx - r * 0.2, cy + r * 0.6, cx + r * 0.2, cy + r * 0.6,
                3.5, OUT)
    for s in (-1, 1):
        for i, dy in enumerate((-0.06, 0.08, 0.22)):
            cv.line(cx + s * r * 0.42, cy + r * (0.36 + dy * 0.5),
                    cx + s * r * 1.18, cy + r * (0.3 + dy * 1.5),
                    3.2, (120, 92, 74))


def mug_hat(cv, cx, cy, k=1.0, ang=-0.16):
    """Upside-down mug worn as a hat; rim at local y=+70, base up."""
    def T(x, y):
        return rot_pt(cx + x * k, cy + y * k, cx, cy, ang)

    # handle sticking out to the right
    pts = []
    for i in range(21):
        a = -math.pi / 2 + i / 20 * math.pi
        pts.append(T(84 + 44 * math.cos(a), 44 * math.sin(a)))
    cv.path(pts, 16 * k, OUT)
    cv.path(pts, 10 * k, MUG)
    # body trapezoid, wider at the rim
    body = [(-88, 70), (88, 70), (72, -64), (-72, -64)]
    big = [(x * 1.08, y * 1.1) for x, y in body]
    cv.poly([T(x, y) for x, y in big], OUT)
    cv.poly([T(x, y) for x, y in body], MUG)
    cv.ellipse(*T(0, -64), 72 * k, 16 * k, MUG_D, rot=ang)
    cv.poly([T(-84, 34), T(84, 34), T(88, 70), T(-88, 70)], MUG_D)
    hx1, hy1 = T(-52, -40)
    hx2, hy2 = T(-58, 20)
    cv.line(hx1, hy1, hx2, hy2, 9 * k, (252, 222, 150))
    # coffee still inside, dripping from the rim
    for dx, ln in ((-66, 34), (52, 46), (80, 26)):
        x1, y1 = T(dx, 66)
        x2, y2 = T(dx, 66 + ln)
        cv.line(x1, y1, x2, y2, 5.5 * k, COFFEE)
        cv.ellipse(x2, y2 + 7 * k, 7 * k, 10 * k, COFFEE)


def crumpled_paper(cv, cx, cy, r):
    cv.blob(cx, cy, r, r * 0.82, OUT, 0.22, cx)
    cv.blob(cx, cy, r * 0.92, r * 0.74, (252, 252, 248), 0.22, cx)
    cv.arc(cx - r * 0.2, cy, r * 0.45, r * 0.34, 0.4, 2.6, 3.5,
           (196, 200, 204))
    cv.arc(cx + r * 0.3, cy + r * 0.1, r * 0.34, r * 0.26, 2.8, 5.2, 3.5,
           (196, 200, 204))


# ---------------------------------------------------------------- scene v4

def scene(cv):
    # kitchen tiles + floor
    cv.vgrad(0, 680, (232, 244, 240), (208, 230, 222))
    for x in range(128, W, 128):
        cv.line(x, 0, x, 680, 3, (188, 214, 204))
    for y in range(128, 680, 128):
        cv.line(0, y, W, y, 3, (188, 214, 204))
    cv.rect(0, 680, W, W, (190, 144, 98))
    for y in (756, 838, 924):
        cv.line(0, y, W, y, 4, (160, 114, 72))
    for x, y0, y1 in ((240, 680, 756), (680, 756, 838), (420, 838, 924),
                      (860, 924, 1024)):
        cv.line(x, y0, x, y1, 4, (160, 114, 72))
    cv.rect(0, 664, W, 684, (250, 252, 248))

    # the spill, big and spreading right
    spill(cv, 700, 918, 272, 66, phase=0.4)
    cv.line(880, 856, 920, 900, 10, COFFEE)

    # paper-towel roll unspooling across the floor, left
    cv.poly([(96, 884), (420, 928), (420, 962), (96, 934)],
            (244, 246, 244))
    cv.poly([(96, 884), (420, 928), (420, 940), (96, 902)],
            (226, 232, 230))
    outlined_ellipse(cv, 100, 872, 52, 66, (252, 252, 250), w=6)
    cv.ellipse(100, 872, 22, 30, (206, 178, 140))
    cv.ellipse(100, 872, 11, 16, (160, 128, 92))
    crumpled_paper(cv, 470, 952, 44)
    crumpled_paper(cv, 936, 806, 38)

    # ---- cat leaning over the spill, mopping with both paws
    cv.ellipse(392, 940, 280, 38, (150, 104, 66))
    # puffed tail straight up behind, zigzag fur
    tail = [(196, 820), (128, 700), (122, 548), (164, 436)]
    cv.path(tail, 50, OUT)
    cv.path(tail, 42, FUR)
    for x, y in ((130, 640), (132, 524)):
        cv.line(x - 32, y + 10, x + 32, y - 10, 12, FUR_D)
    cv.ellipse(164, 436, 44, 44, CREAM)
    cv.arc(164, 436, 44, 44, math.pi * 0.6, math.pi * 1.9, 5, OUT)
    # crouched body, tilted toward the spill
    outlined_ellipse(cv, 386, 700, 228, 212, FUR, rot=0.32, w=7)
    cv.ellipse(452, 768, 128, 128, CREAM, rot=0.32)
    for x, y, a in ((252, 592, 0.9), (300, 548, 0.9), (214, 664, 0.7)):
        cv.line(x, y, x + 52 * math.cos(a), y + 52 * math.sin(a), 12, FUR_D)
    # hind leg braced
    outlined_ellipse(cv, 252, 856, 96, 84, FUR, w=6)
    outlined_ellipse(cv, 330, 930, 64, 32, CREAM, w=5)
    for dx in (-0.34, 0.0, 0.34):
        cv.line(330 + dx * 64, 912, 330 + dx * 64, 934, 3.5, OUT)

    # towel bunched under both front paws, soaking up coffee
    cv.blob(668, 884, 196, 72, OUT, 0.2, 1.1)
    cv.blob(668, 880, 186, 66, (250, 250, 246), 0.2, 1.1)
    for i, dx in enumerate((-140, -84, -28, 28, 84, 140)):
        cv.line(668 + dx, 830, 668 + dx - 16, 924, 10,
                (150, 196, 226) if i % 2 == 0 else (196, 222, 240))
    cv.blob(700, 902, 104, 34, COFFEE_L, 0.24, 2.2)   # soaked through
    cv.blob(724, 908, 66, 22, COFFEE, 0.24, 3.0)

    # front arms straining down onto the towel
    for sx, sy, px, py in ((520, 700, 606, 852), (566, 742, 716, 846)):
        cv.line(sx, sy, px, py, 52, OUT)
        cv.line(sx, sy, px, py, 44, FUR)
        outlined_ellipse(cv, px, py, 56, 42, CREAM, w=6)
        for dx in (-0.36, 0.0, 0.36):
            cv.line(px + dx * 56, py - 26, px + dx * 56, py + 4, 4, OUT)
        cv.blob(px + 10, py + 24, 34, 16, COFFEE, 0.3, px)  # wet paws
    # frantic scrubbing motion arcs
    for a0, a1 in ((3.5, 4.3), (3.75, 4.55)):
        cv.arc(606, 852, 118, 88, a0, a1, 7, (170, 128, 92))
        cv.arc(716, 846, 118, 88, a0 - 3.1, a1 - 3.1, 7, (170, 128, 92))
    # coffee splashing back up
    for x, y, r in ((560, 788, 10), (800, 776, 12), (852, 824, 8),
                    (516, 840, 7)):
        cv.ellipse(x, y, r, r * 1.3, COFFEE)

    # head: caught mid-scrub, staring at the viewer, teeth gritted
    cat_face(cv, 398, 404, 188, look=(0.55, 0.45), ear_flat=0.94,
             mouth="grit")
    # mug worn as a hat, coffee dripping down the face
    mug_hat(cv, 402, 196, k=1.06, ang=-0.16)
    cv.line(548, 316, 554, 386, 7, COFFEE)
    cv.ellipse(556, 398, 8, 11, COFFEE)
    cv.blob(300, 300, 26, 18, COFFEE, 0.3, 0.9)

    # sweat flying in every direction
    cv.drop(640, 300, 28, SWEAT, tilt=0.9)
    cv.drop(676, 452, 22, SWEAT, tilt=1.2)
    cv.drop(150, 300, 24, SWEAT, tilt=-0.9)
    cv.drop(596, 168, 20, SWEAT, tilt=0.5)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    scene(cv)
    cv.save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
