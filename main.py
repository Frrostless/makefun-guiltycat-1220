#!/usr/bin/env python3
"""Caught Red-Handed: The Guilty Cat -- v5, the dramatic close-up.

Huge guilty face filling the frame, coffee splashed across the white
chest, one paw still touching the toppled mug's handle, eyes darting
sideways. Pure standard library: scanline rasterizer at 2x, box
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

OUT = (56, 36, 30)
FUR = (243, 154, 74)
FUR_D = (212, 110, 44)
FUR_S = (236, 140, 64)      # side shading
CREAM = (255, 244, 224)
PINK = (244, 141, 151)
COFFEE = (72, 40, 22)
COFFEE_L = (124, 78, 42)
MUG = (206, 52, 64)         # crimson mug
MUG_D = (164, 36, 48)
SWEAT = (120, 198, 240)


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
        for i in range(72):
            a = i / 72 * 2 * math.pi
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
                     (230, 248, 255), rot=tilt)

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
    cv.blob(cx, cy, rx, ry, COFFEE, 0.16, phase)
    cv.blob(cx - rx * 0.12, cy - ry * 0.16, rx * 0.72, ry * 0.64,
            COFFEE_L, 0.14, phase + 2.0)
    cv.arc(cx - rx * 0.2, cy - ry * 0.1, rx * 0.42, ry * 0.4,
           math.pi * 1.05, math.pi * 1.75, 6, (204, 150, 98))
    for dx, dy, r in ((1.14, 0.2, 15), (-1.1, 0.35, 12), (0.7, 0.9, 12),
                      (-0.55, 0.95, 9)):
        cv.ellipse(cx + dx * rx, cy + dy * ry, r, r * 0.6, COFFEE)


def mug_toppled(cv, cx, cy, k=1.0, ang=-0.3):
    def T(x, y):
        return rot_pt(cx + x * k, cy + y * k, cx, cy, ang)

    pts = []
    for i in range(25):
        a = math.pi + i / 24 * math.pi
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
    cv.line(hx1, hy1, hx2, hy2, 9 * k, (250, 168, 168))
    ox, oy = T(70, 0)
    cv.ellipse(ox, oy, 30 * k, 76 * k, OUT, rot=ang)
    cv.ellipse(ox, oy, 25 * k, 70 * k, CREAM, rot=ang)
    ix, iy = T(72, 6)
    cv.ellipse(ix, iy, 19 * k, 58 * k, COFFEE, rot=ang)
    gx, gy = T(66, -30)
    cv.ellipse(gx, gy, 6 * k, 20 * k, COFFEE_L, rot=ang)
    return T(-5, -112)   # top of the handle, where the paw rests


def cat_face(cv, cx, cy, r, look=(1.0, -0.2), ear_flat=0.95):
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
        cv.poly([(gx + (x - gx) * 1.1, gy + (y - gy) * 1.1)
                 for x, y in tri], OUT)
        cv.poly(tri, FUR)
        inner = [(gx + (x - gx) * 0.55, gy + (y - gy) * 0.55) for x, y in tri]
        cv.poly(inner, PINK)
    for s in (-1, 1):
        cv.poly([(cx + s * r * 0.88, cy + r * 0.05),
                 (cx + s * r * 1.24, cy + r * 0.36),
                 (cx + s * r * 0.82, cy + r * 0.5)], FUR)
    outlined_ellipse(cv, cx, cy, r, r * 0.92, FUR, w=9)
    # soft side shading + cheek stripes
    cv.ellipse(cx - r * 0.78, cy + r * 0.18, r * 0.3, r * 0.62, FUR_S,
               rot=0.25)
    cv.ellipse(cx + r * 0.78, cy + r * 0.18, r * 0.3, r * 0.62, FUR_S,
               rot=-0.25)
    for s in (-1, 1):
        for i, dy in enumerate((0.02, 0.22)):
            cv.line(cx + s * r * 0.92, cy + r * dy,
                    cx + s * r * 0.68, cy + r * (dy + 0.1), r * 0.04, FUR_D)
    for dx, tilt in ((-0.36, -0.4), (-0.12, -0.12), (0.12, 0.12),
                     (0.36, 0.4)):
        cv.line(cx + dx * r, cy - r * 0.9,
                cx + (dx + tilt * 0.2) * r, cy - r * 0.6, r * 0.042, FUR_D)
    # muzzle + blush
    cv.ellipse(cx, cy + r * 0.44, r * 0.54, r * 0.42, CREAM)
    cv.ellipse(cx - r * 0.64, cy + r * 0.32, r * 0.18, r * 0.1,
               (248, 178, 154))
    cv.ellipse(cx + r * 0.64, cy + r * 0.32, r * 0.18, r * 0.1,
               (248, 178, 154))
    # enormous eyes, irises darting sideways
    for s in (-1, 1):
        ex, ey = cx + s * r * 0.4, cy - r * 0.12
        outlined_ellipse(cv, ex, ey, r * 0.23, r * 0.29, (255, 255, 255),
                         w=7)
        ix = ex + look[0] * r * 0.115
        iy = ey + look[1] * r * 0.11
        cv.ellipse(ix, iy, r * 0.12, r * 0.16, (46, 138, 82))
        cv.ellipse(ix, iy, r * 0.115, r * 0.155, (66, 162, 98))
        cv.ellipse(ix, iy, r * 0.055, r * 0.105, (22, 16, 14))
        cv.ellipse(ix - r * 0.045, iy - r * 0.07, r * 0.04, r * 0.052,
                   (255, 255, 255))
        cv.ellipse(ix + r * 0.05, iy + r * 0.06, r * 0.022, r * 0.03,
                   (255, 255, 255))
        # upper lid line + worried brow, inner end high
        cv.arc(ex, ey - r * 0.04, r * 0.23, r * 0.29,
               math.pi * 1.08, math.pi * 1.92, r * 0.032, OUT)
        cv.line(ex - s * r * 0.22, ey - r * 0.52,
                ex + s * r * 0.22, ey - r * 0.38, r * 0.038, OUT)
    # nose with a shine, small shocked mouth
    cv.poly([(cx - r * 0.12, cy + r * 0.3), (cx + r * 0.12, cy + r * 0.3),
             (cx, cy + r * 0.46)], PINK)
    cv.ellipse(cx - r * 0.04, cy + r * 0.345, r * 0.035, r * 0.02,
               (255, 214, 218))
    outlined_ellipse(cv, cx, cy + r * 0.66, r * 0.105, r * 0.14,
                     (118, 50, 46), w=6)
    cv.ellipse(cx, cy + r * 0.725, r * 0.06, r * 0.055, PINK)
    # long whiskers, drooping with guilt
    for s in (-1, 1):
        for dy, droop in ((-0.04, 0.02), (0.1, 0.16), (0.24, 0.34)):
            cv.line(cx + s * r * 0.44, cy + r * (0.38 + dy * 0.5),
                    cx + s * r * 1.3, cy + r * (0.34 + droop),
                    4.5, (116, 88, 70))


# ---------------------------------------------------------------- scene v5

def scene(cv):
    # interrogation-room backdrop: dark teal, rays, spotlight
    cv.vgrad(0, W, (24, 58, 66), (16, 40, 48))
    cx0, cy0 = 470, 430
    for i in range(24):
        if i % 2:
            continue
        a0 = i / 24 * 2 * math.pi
        a1 = (i + 1) / 24 * 2 * math.pi
        cv.poly([(cx0, cy0),
                 (cx0 + 900 * math.cos(a0), cy0 + 900 * math.sin(a0)),
                 (cx0 + 900 * math.cos(a1), cy0 + 900 * math.sin(a1))],
                (30, 70, 78))
    cv.ellipse(cx0, cy0, 470, 440, (44, 92, 100))
    cv.ellipse(cx0, cy0, 400, 375, (58, 110, 116))

    # shoulders + white chest filling the bottom of frame
    outlined_ellipse(cv, 460, 1020, 470, 330, FUR, w=9)
    cv.ellipse(430, 1040, 272, 262, CREAM)
    for s in (-1, 1):
        for i, y in enumerate((820, 900)):
            cv.line(460 + s * 420, y, 460 + s * 330, y + 34, 16, FUR_D)
    # coffee splashed across the chest: the smoking gun
    cv.blob(420, 912, 124, 80, COFFEE, 0.22, 2.6)
    cv.blob(400, 894, 78, 50, COFFEE_L, 0.2, 0.4)
    for dx, ln in ((-70, 96), (6, 128), (76, 78)):
        cv.line(420 + dx, 962, 420 + dx + 6, 962 + ln, 11, COFFEE)
        cv.ellipse(426 + dx, 972 + ln, 12, 15, COFFEE)
    for x, y, r in ((268, 842, 14), (572, 856, 11), (300, 962, 9),
                    (556, 966, 13)):
        cv.ellipse(x, y, r, r * 1.2, COFFEE)

    # the face: huge, ears flat, eyes darting away from the mug
    cat_face(cv, 470, 428, 332, look=(-1.0, -0.25), ear_flat=0.96)
    # coffee flecks on the cheek
    for x, y, r in ((742, 560, 12), (700, 624, 8), (776, 632, 7)):
        cv.ellipse(x, y, r, r * 1.25, COFFEE)

    # spill across the foreground
    spill(cv, 700, 978, 330, 58, phase=1.9)

    # toppled mug, foreground right, still rocking
    hx, hy = mug_toppled(cv, 772, 884, k=1.42, ang=-0.3)
    cv.arc(772, 884, 196, 150, math.pi * 1.15, math.pi * 1.55, 7,
           (120, 180, 188))
    cv.arc(772, 884, 228, 176, math.pi * 1.2, math.pi * 1.5, 7,
           (96, 152, 160))
    # coffee arcing out of the mug mouth
    cv.arc(918, 862, 84, 62, math.pi * 1.05, math.pi * 1.7, 9, COFFEE)
    for x, y, r in ((986, 806, 13), (946, 748, 9), (892, 724, 7)):
        cv.ellipse(x, y, r, r * 1.3, COFFEE)

    # the incriminating paw, still resting on the handle
    px, py = hx - 38, hy - 8
    cv.line(636, 836, px - 18, py + 14, 62, OUT)
    cv.line(636, 836, px - 18, py + 14, 52, FUR)
    cv.line(664, 806, 700, 784, 14, FUR_D)
    outlined_ellipse(cv, px, py, 66, 50, CREAM, rot=-0.35, w=7)
    for dx, dy in ((-38, -26), (0, -38), (38, -26)):
        cv.ellipse(px + dx, py + dy, 17, 20, CREAM)
        cv.arc(px + dx, py + dy, 17, 20,
               math.pi * 0.85, math.pi * 2.05, 5, OUT)
    cv.blob(px + 8, py + 26, 42, 24, COFFEE, 0.3, 0.8)   # wet with coffee
    cv.line(px + 22, py + 44, px + 24, py + 96, 9, COFFEE)
    cv.ellipse(px + 24, py + 106, 10, 13, COFFEE)

    # sweat drops flying off the head
    cv.drop(120, 196, 40, SWEAT, tilt=-0.8)
    cv.drop(856, 168, 36, SWEAT, tilt=0.8)
    cv.drop(926, 330, 28, SWEAT, tilt=1.1)
    cv.drop(72, 420, 30, SWEAT, tilt=-1.1)
    cv.drop(470, 52, 26, SWEAT, tilt=0.2)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    cv = Canvas()
    scene(cv)
    cv.save(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
