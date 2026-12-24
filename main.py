#!/usr/bin/env python3
"""Proud cat, obvious crime scene: a wordless, deadpan flat illustration.

A huge smug orange tabby sits in a perfect show-cat pose on a wooden table,
one clean front paw resting on a terracotta shard while, right beside it, an
overturned flowerpot, a fan of spilled soil, a roots-up plant, a trail of soil
paw-prints and one leaf on the cat's head tell the whole story.  Only the
picture frame on the wall is a little crooked.  No text is drawn anywhere.

Run:
    python3 -P -s main.py [output.png]

The default output is /output/entry.png.  A path given as the first argument,
or in the ENTRY_OUTPUT environment variable, overrides it for validation.
Pure standard library, deterministic (fixed random seed), 1024x1024 PNG.
"""

import math
import os
import random
import struct
import sys
import zlib

WIDTH = 1024
HEIGHT = 1024
DEFAULT_OUTPUT = "/output/entry.png"
SEED = 20261224

# ---------------------------------------------------------------------------
# Limited flat palette
# ---------------------------------------------------------------------------
DARK = (43, 26, 18)             # warm ink outline
WALL = (169, 192, 161)          # soft sage wall
WALL_LIGHT = (190, 209, 182)    # lighter sage halo behind the cat
WALL_DARK = (147, 170, 140)     # wall shadow
BASEBOARD = (224, 223, 200)     # tidy cream skirting board
BASEBOARD_LINE = (188, 195, 170)

WOOD = (201, 143, 91)           # warm table top
WOOD_LIGHT = (216, 161, 109)
WOOD_DARK = (168, 111, 67)      # shadows on the table
WOOD_SEAM = (181, 123, 77)

ORANGE = (238, 154, 66)         # orange tabby coat
ORANGE_DARK = (196, 111, 44)    # tabby stripes
CREAM = (248, 228, 195)         # chest, muzzle, paws
CREAM_LIGHT = (252, 238, 214)
INNER_EAR = (231, 163, 152)
NOSE = (217, 120, 110)
EYE = (245, 215, 110)

TERRA = (217, 124, 74)          # terracotta pot
TERRA_LIGHT = (232, 143, 90)
TERRA_DARK = (176, 92, 52)
POT_INNER = (108, 57, 36)

SOIL = (75, 46, 30)
SOIL_LIGHT = (107, 70, 44)
SOIL_DARK = (55, 33, 22)

ROOT = (216, 180, 124)
LEAF_A = (111, 162, 84)
LEAF_B = (84, 138, 78)
LEAF_VEIN = (63, 107, 51)

FRAME_WOOD = (160, 107, 63)
FRAME_MAT = (246, 234, 210)
ART_SKY = (167, 199, 198)
ART_HILL_A = (127, 162, 123)
ART_HILL_B = (100, 138, 108)
SUN = (242, 213, 138)


# ---------------------------------------------------------------------------
# Raster canvas helpers (stdlib only, RGB byte buffer)
# ---------------------------------------------------------------------------
class Canvas:
    """A small flat-colour raster canvas holding an RGB bytearray."""

    def __init__(self, width, height, background=(255, 255, 255)):
        self.w = width
        self.h = height
        self.buf = bytearray(bytes(background) * (width * height))

    # -- low level span fill ------------------------------------------------
    def _span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        a = int(math.floor(x0 + 0.5))
        b = int(math.floor(x1 + 0.5))
        if a < 0:
            a = 0
        if b > self.w:
            b = self.w
        if b <= a:
            return
        start = (y * self.w + a) * 3
        row = bytes(color) * (b - a)
        self.buf[start:start + len(row)] = row

    # -- axis aligned shapes ------------------------------------------------
    def rect(self, x0, y0, x1, y1, color):
        top = max(0, int(round(y0)))
        bottom = min(self.h, int(round(y1)))
        for y in range(top, bottom):
            self._span(y, x0, x1, color)

    def ellipse(self, cx, cy, rx, ry, color):
        if rx <= 0 or ry <= 0:
            return
        top = max(0, int(math.floor(cy - ry)))
        bottom = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(top, bottom + 1):
            dy = (y + 0.5 - cy) / ry
            if abs(dy) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            self._span(y, cx - dx, cx + dx, color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def oval(self, cx, cy, rx, ry, fill, outline_w=10, outline=DARK):
        """Filled ellipse with an ink ring of the given total width."""
        half = outline_w / 2.0
        self.ellipse(cx, cy, rx + half, ry + half, outline)
        self.ellipse(cx, cy, max(rx - half, 0.25), max(ry - half, 0.25), fill)

    def rrect(self, x0, y0, x1, y1, radius, color):
        top = max(0, int(math.ceil(y0)))
        bottom = min(self.h, int(math.floor(y1)))
        for y in range(top, bottom):
            py = y + 0.5
            d = max(y0 + radius - py, py - (y1 - radius), 0.0)
            inset = 0.0
            if d > 0.0:
                inset = radius - math.sqrt(max(radius * radius - d * d, 0.0))
            self._span(y, x0 + inset, x1 - inset, color)

    def rrect_oval(self, x0, y0, x1, y1, radius, fill, outline_w=10,
                   outline=DARK, pad=0):
        """Rounded rectangle with an ink ring."""
        self.rrect(x0 - outline_w - pad, y0 - outline_w - pad,
                   x1 + outline_w + pad, y1 + outline_w + pad,
                   radius + outline_w + pad, outline)
        self.rrect(x0 - pad, y0 - pad, x1 + pad, y1 + pad,
                   max(radius + pad, 0.1), fill)

    # -- polygons -----------------------------------------------------------
    def polygon(self, pts, color):
        """Scanline fill of a simple polygon (even-odd rule)."""
        n = len(pts)
        if n < 3:
            return
        ys = [p[1] for p in pts]
        top = max(0, int(math.floor(min(ys))))
        bottom = min(self.h - 1, int(math.ceil(max(ys))))
        for y in range(top, bottom + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            if len(xs) < 2:
                xs.sort()
            else:
                xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self._span(y, xs[k], xs[k + 1], color)

    # -- thick strokes (capsules with round caps and joins) -----------------
    @staticmethod
    def _capsule_row(x0, y0, x1, y1, r, py):
        lows = []
        highs = []
        for cx, cy in ((x0, y0), (x1, y1)):
            d = py - cy
            if abs(d) <= r:
                hw = math.sqrt(max(r * r - d * d, 0.0))
                lows.append(cx - hw)
                highs.append(cx + hw)
        dx = x1 - x0
        dy = y1 - y0
        length = math.hypot(dx, dy)
        if length > 1e-9:
            nx = -dy / length * r
            ny = dx / length * r
            quad = ((x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                    (x1 - nx, y1 - ny), (x0 - nx, y0 - ny))
            hits = []
            for i in range(4):
                ax, ay = quad[i]
                bx, by = quad[(i + 1) % 4]
                if (ay <= py < by) or (by <= py < ay):
                    hits.append(ax + (py - ay) * (bx - ax) / (by - ay))
            if len(hits) >= 2:
                lows.append(min(hits))
                highs.append(max(hits))
        if not lows:
            return None
        return min(lows), max(highs)

    def thick_line(self, x0, y0, x1, y1, width, color):
        r = width / 2.0
        top = max(0, int(math.floor(min(y0, y1) - r - 1)))
        bottom = min(self.h - 1, int(math.ceil(max(y0, y1) + r + 1)))
        for y in range(top, bottom + 1):
            bounds = self._capsule_row(x0, y0, x1, y1, r, y + 0.5)
            if bounds is not None:
                self._span(y, bounds[0], bounds[1], color)

    def polyline(self, pts, width, color):
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            self.thick_line(x0, y0, x1, y1, width, color)

    def polygon_outline(self, pts, width, color, closed=True):
        self.polyline(pts, width, color)
        if closed:
            self.thick_line(pts[-1][0], pts[-1][1], pts[0][0], pts[0][1],
                            width, color)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, steps=24):
        """Elliptical arc; angles in degrees, 0=right, 90=down (screen)."""
        pts = []
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            rad = math.radians(t)
            pts.append((cx + rx * math.cos(rad), cy + ry * math.sin(rad)))
        self.polyline(pts, width, color)

    # -- compound shapes ----------------------------------------------------
    def leaf(self, cx, cy, length, width, angle_deg, fill, vein=LEAF_VEIN,
             outline=DARK, outline_w=8):
        """A pointed leaf with an ink outline and a centre vein."""
        rad = math.radians(angle_deg)
        ca, sa = math.cos(rad), math.sin(rad)

        def rotate(pts):
            return [(cx + px * ca - py * sa, cy + px * sa + py * ca)
                    for px, py in pts]

        def shape(length_l, width_l, samples=26):
            pts = []
            for i in range(samples + 1):
                t = i / samples
                x = -length_l / 2.0 + t * length_l
                half = (width_l / 2.0) * (math.sin(math.pi * t) ** 0.85)
                pts.append((x, -half))
            for i in range(samples, -1, -1):
                t = i / samples
                x = -length_l / 2.0 + t * length_l
                half = (width_l / 2.0) * (math.sin(math.pi * t) ** 0.85)
                pts.append((x, half))
            return pts

        self.polygon(rotate(shape(length, width)), outline)
        inner_l = max(length - 2.0 * outline_w, 8.0)
        inner_w = max(width - 2.0 * outline_w, 5.0)
        self.polygon(rotate(shape(inner_l, inner_w)), fill)
        # centre vein
        v0 = (-length / 2.0 + outline_w + 5.0, 0.0)
        v1 = (length / 2.0 - outline_w - 9.0, 0.0)
        self.thick_line(v0[0] * ca + cx, v0[1] * sa + cy,
                        v1[0] * ca + cx, v1[1] * sa + cy,
                        max(outline_w * 0.62, 3.0), vein)
        # two short side veins
        for sx, sy in ((0.05, -0.22), (0.05, 0.22)):
            ax = sx * length
            ay = 0.0
            bx = (sx + 0.16) * length
            by = sy * width
            self.thick_line(ax * ca - ay * sa + cx, ax * sa + ay * ca + cy,
                            bx * ca - by * sa + cx, bx * sa + by * ca + cy,
                            max(outline_w * 0.45, 2.5), vein)

    # -- PNG output ---------------------------------------------------------
    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)  # filter type 0 (None)
            raw.extend(self.buf[y * stride:(y + 1) * stride])

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data +
                    struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        signature = b"\x89PNG\r\n\x1a\n"
        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        idat = zlib.compress(bytes(raw), 9)
        png = signature + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat)
        png += chunk(b"IEND", b"")
        parent = os.path.dirname(os.path.abspath(path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(path, "wb") as handle:
            handle.write(png)
        return len(png)


# ---------------------------------------------------------------------------
# Geometry helpers shared by several scene pieces
# ---------------------------------------------------------------------------
def rotate_point(cx, cy, angle, lx, ly):
    ca, sa = math.cos(angle), math.sin(angle)
    return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)


def rotate_rect(c, cx, cy, w, h, angle, color):
    pts = [rotate_point(cx, cy, angle, -w / 2.0, -h / 2.0),
           rotate_point(cx, cy, angle, w / 2.0, -h / 2.0),
           rotate_point(cx, cy, angle, w / 2.0, h / 2.0),
           rotate_point(cx, cy, angle, -w / 2.0, h / 2.0)]
    c.polygon(pts, color)


def rotate_polygon(c, cx, cy, angle, local_pts, color):
    c.polygon([rotate_point(cx, cy, angle, x, y) for x, y in local_pts], color)


def shrink_triangle(pts, factor):
    """Pull a triangle's corners toward its centroid (for inset fills)."""
    gx = sum(p[0] for p in pts) / 3.0
    gy = sum(p[1] for p in pts) / 3.0
    return [(gx + (x - gx) * (1.0 - factor),
             gy + (y - gy) * (1.0 - factor)) for x, y in pts]


def point_along(pts, t):
    """Position and unit tangent at fraction t of a polyline's length."""
    lengths = []
    total = 0.0
    for i in range(len(pts) - 1):
        seg = math.hypot(pts[i + 1][0] - pts[i][0],
                         pts[i + 1][1] - pts[i][1])
        lengths.append(seg)
        total += seg
    target = max(0.0, min(1.0, t)) * total
    acc = 0.0
    for i, seg in enumerate(lengths):
        if acc + seg >= target or i == len(lengths) - 1:
            u = 0.0 if seg <= 1e-9 else (target - acc) / seg
            x = pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u
            y = pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u
            tx = (pts[i + 1][0] - pts[i][0]) / seg if seg > 1e-9 else 1.0
            ty = (pts[i + 1][1] - pts[i][1]) / seg if seg > 1e-9 else 0.0
            return x, y, tx, ty
        acc += seg
    return pts[-1][0], pts[-1][1], 1.0, 0.0


def paw_print(c, cx, cy, scale, fill):
    """A soil paw print: one pad and four toes."""
    c.ellipse(cx, cy + 5 * scale, 17 * scale, 12.5 * scale, fill)
    toes = ((-18.0, -10.0, 6.2), (-6.5, -18.0, 6.8),
            (7.0, -18.0, 6.8), (18.5, -10.0, 6.2))
    for tx, ty, tr in toes:
        c.circle(cx + tx * scale, cy + ty * scale, tr * scale, fill)


# ---------------------------------------------------------------------------
# Scene pieces
# ---------------------------------------------------------------------------
def draw_wall(c):
    """Soft sage room: halo disc, tidy skirting board, slightly crooked frame."""
    c.rect(0, 0, WIDTH, 668, WALL)
    c.ellipse(345, 468, 308, 320, WALL_LIGHT)

    # skirting board behind the table
    c.rect(0, 638, WIDTH, 668, BASEBOARD)
    c.rect(0, 638, WIDTH, 643, BASEBOARD_LINE)

    # slightly crooked picture frame, upper right
    cx, cy = 860, 176
    ang = math.radians(6.0)
    rotate_rect(c, cx + 9, cy + 9, 204, 150, ang, WALL_DARK)
    rotate_rect(c, cx, cy, 200, 146, ang, DARK)
    rotate_rect(c, cx, cy, 184, 130, ang, FRAME_WOOD)
    rotate_rect(c, cx, cy, 150, 96, ang, FRAME_MAT)
    rotate_rect(c, cx, cy, 122, 68, ang, ART_SKY)
    # tiny tidy landscape inside the frame
    rotate_polygon(c, cx, cy, ang,
                   [(-61, 34), (-61, 20), (-38, -2), (-14, 20), (-6, 34)],
                   ART_HILL_A)
    rotate_polygon(c, cx, cy, ang,
                   [(-10, 34), (14, 2), (34, 16), (50, 6), (61, 16), (61, 34)],
                   ART_HILL_B)
    sx, sy = rotate_point(cx, cy, ang, -36, -16)
    c.circle(sx, sy, 10, SUN)
    nx, ny = rotate_point(cx, cy, ang, 0, -86)
    c.circle(nx, ny, 5, DARK)


def draw_table(c):
    """Wooden table surface across the lower third."""
    c.rect(0, 668, WIDTH, HEIGHT, WOOD)
    c.rect(0, 677, WIDTH, 697, WOOD_LIGHT)
    # plank seams, kept low contrast and tidy
    c.rect(0, 788, WIDTH, 792, WOOD_SEAM)
    c.rect(0, 900, WIDTH, 904, WOOD_SEAM)
    for x, y0, y1 in ((176, 792, 900), (648, 792, 900),
                      (426, 904, HEIGHT), (836, 904, HEIGHT),
                      (64, 904, HEIGHT)):
        c.rect(x, y0, x + 4, y1, WOOD_SEAM)
    c.thick_line(0, 668, WIDTH, 668, 10, DARK)


def draw_evidence(c):
    """Terracotta shard under the cat's outstretched paw."""
    c.ellipse(558, 906, 56, 11, WOOD_DARK)
    shard = [(520, 888), (536, 867), (566, 868), (604, 882),
             (596, 905), (552, 912), (524, 906)]
    c.polygon(shard, TERRA)
    c.polygon_outline(shard, 8, DARK)
    c.polyline([(562, 872), (580, 883), (570, 895), (590, 899)], 4.5, DARK)
    c.polygon([(536, 868), (566, 868), (560, 878), (542, 878)], TERRA_LIGHT)


def draw_extended_arm(c):
    """Cat's right foreleg, drawn before the body so its shoulder is hidden."""
    arm = [(424, 792), (462, 824), (496, 848), (516, 858)]
    c.polyline(arm, 62, DARK)
    c.polyline(arm, 46, ORANGE)


def draw_cat_body(c):
    """Plump show-cat torso, chest patch, tabby flank stripes and left leg."""
    c.ellipse(340, 745, 157, 157, DARK)
    c.ellipse(340, 745, 147, 147, ORANGE)
    c.ellipse(340, 708, 84, 110, CREAM)

    # tabby flank stripes
    for x0, y0, x1, y1 in ((206, 692, 244, 704), (197, 742, 236, 746),
                           (204, 792, 242, 804), (474, 692, 436, 704),
                           (483, 742, 444, 746), (476, 792, 438, 804)):
        c.thick_line(x0, y0, x1, y1, 12, ORANGE_DARK)

    # straight left front leg with a clean cream paw
    c.thick_line(302, 752, 302, 870, 60, DARK)
    c.thick_line(302, 752, 302, 870, 44, ORANGE)
    c.oval(300, 884, 37, 27, CREAM, outline_w=10)
    c.thick_line(289, 889, 289, 902, 5, DARK)
    c.thick_line(311, 889, 311, 902, 5, DARK)


def draw_paw_trail(c):
    """Soil paw-prints from the spill straight to the cat's clean paws."""
    for cx, cy in ((602, 964), (562, 940), (522, 966), (480, 948)):
        paw_print(c, cx, cy, 1.0, SOIL)


def draw_tail(c):
    """Orange striped tail curled neatly around the paws."""
    tail = [(474, 842), (503, 872), (509, 900), (488, 924), (436, 938),
            (366, 942), (296, 938), (244, 926), (216, 906), (224, 888)]
    c.polyline(tail, 44, DARK)
    c.polyline(tail, 29, ORANGE)
    for t in (0.10, 0.22, 0.34, 0.46, 0.58, 0.70):
        x, y, tx, ty = point_along(tail, t)
        half = 10.5
        c.thick_line(x - ty * half, y + tx * half,
                     x + ty * half, y - tx * half, 7, ORANGE_DARK)
    # neat cream tail tip tucked beside the clean paws
    c.oval(224, 888, 14, 14, CREAM, outline_w=7)


def draw_extended_paw(c):
    """Clean cream paw resting on top of the evidence (the pot shard)."""
    c.oval(531, 861, 37, 27, CREAM, outline_w=10)
    c.thick_line(521, 867, 521, 880, 5, DARK)
    c.thick_line(542, 867, 542, 880, 5, DARK)


def draw_cat_head(c):
    """Huge serene face: ears, tabby stripes, half-lidded eyes, smug smile."""
    # ears: ink outer triangle, orange coat inset, pink inner ear
    left_ear = [(200, 366), (172, 270), (312, 328)]
    right_ear = [(380, 328), (520, 270), (492, 366)]
    for ear in (left_ear, right_ear):
        coat = shrink_triangle(ear, 0.16)
        c.polygon(ear, DARK)
        c.polygon(coat, ORANGE)
        c.polygon(shrink_triangle(coat, 0.62), INNER_EAR)

    # head
    c.oval(345, 460, 158, 134, ORANGE, outline_w=10)

    # forehead tabby stripes
    for x0, y0, x1, y1 in ((345, 332, 345, 384), (318, 336, 308, 380),
                           (372, 336, 382, 380), (294, 350, 288, 382),
                           (396, 350, 402, 382)):
        c.thick_line(x0, y0, x1, y1, 13, ORANGE_DARK)

    # cheek stripes
    for x0, y0, x1, y1 in ((206, 462, 246, 470), (204, 492, 246, 496),
                           (484, 462, 444, 470), (486, 492, 444, 496)):
        c.thick_line(x0, y0, x1, y1, 11, ORANGE_DARK)

    # the single leaf stuck to the top of the head
    c.leaf(410, 314, 112, 48, -32, LEAF_A, vein=LEAF_VEIN, outline_w=8)

    # muzzle pads
    c.ellipse(320, 516, 34, 27, CREAM_LIGHT)
    c.ellipse(370, 516, 34, 27, CREAM_LIGHT)

    # nose
    nose = [(329, 492), (361, 492), (345, 508)]
    c.polygon(nose, NOSE)
    c.polygon_outline(nose, 5, DARK)

    # tiny satisfied smile
    c.thick_line(345, 507, 345, 517, 6, DARK)
    c.arc(333, 516, 12, 12, 0, 180, 6, DARK, steps=16)
    c.arc(357, 516, 12, 12, 0, 180, 6, DARK, steps=16)
    c.thick_line(321, 516, 316, 509, 5, DARK)
    c.thick_line(369, 516, 374, 509, 5, DARK)

    # half-lidded, unbothered eyes
    for ex, ey, lid_l, lid_r in ((285, 452, (247, 453), (323, 449)),
                                 (405, 452, (367, 449), (443, 453))):
        lower = []
        for i in range(25):
            a = math.pi * i / 24.0
            lower.append((ex + 34 * math.cos(a), ey + 22 * math.sin(a)))
        lower.append((ex - 34, ey))
        c.polygon(lower, EYE)
        c.polyline(lower, 6, DARK)
        c.ellipse(ex + 5, ey + 11, 8, 11, DARK)
        c.circle(ex + 9, ey + 15, 2.6, CREAM_LIGHT)
        c.thick_line(lid_l[0], lid_l[1], lid_r[0], lid_r[1], 8, DARK)

    # neat whiskers
    for x0, y0, x1, y1 in ((252, 500, 118, 478), (248, 514, 108, 512),
                           (254, 528, 124, 550), (438, 500, 572, 478),
                           (442, 514, 582, 512), (436, 528, 566, 550)):
        c.thick_line(x0, y0, x1, y1, 3.5, DARK)

    # one soil smudge on the cheek nearest the scene of the crime
    c.ellipse(462, 502, 25, 13, SOIL)
    c.ellipse(479, 511, 14, 9, SOIL)
    c.ellipse(448, 495, 12, 7, SOIL)
    c.ellipse(458, 498, 10, 5, SOIL_LIGHT)
    c.circle(437, 510, 4, SOIL)
    c.circle(488, 497, 3, SOIL)


def draw_overturned_pot(c):
    """Overturned, cracked terracotta flowerpot lying on its side."""
    c.ellipse(886, 808, 118, 18, WOOD_DARK)
    body = [(786, 648), (952, 674), (952, 788), (786, 804)]
    c.polygon(body, TERRA)
    c.polygon([(796, 660), (944, 683), (944, 701), (796, 678)], TERRA_LIGHT)
    # crack zig-zagging across the pot
    c.polyline([(806, 652), (832, 690), (818, 716), (850, 746),
                (834, 776), (858, 772)], 5.5, DARK)
    c.polyline([(832, 690), (856, 686)], 4.5, DARK)
    c.polygon_outline(body, 9, DARK, closed=False)
    # thick rim and dark mouth
    c.oval(786, 724, 34, 86, TERRA_LIGHT, outline_w=10)
    c.ellipse(781, 724, 16, 64, POT_INNER)


def draw_soil_spill(c):
    """Big fan of dark soil spreading from the pot mouth across the table."""
    fan = [(786, 760), (750, 772), (710, 790), (672, 816), (642, 850),
           (616, 884), (600, 916), (612, 944), (650, 956), (696, 948),
           (734, 932), (772, 916), (804, 894), (826, 862), (832, 824),
           (814, 788)]
    c.polygon(fan, SOIL)
    c.polygon_outline(fan, 8, DARK)

    clods = ((690, 880, 28, 17, SOIL_LIGHT), (748, 830, 22, 14, SOIL_LIGHT),
             (776, 900, 18, 12, SOIL_LIGHT), (645, 916, 16, 11, SOIL_LIGHT),
             (722, 924, 13, 9, SOIL_LIGHT), (798, 848, 14, 10, SOIL_LIGHT),
             (768, 786, 12, 8, SOIL_LIGHT), (682, 828, 10, 7, SOIL_LIGHT),
             (808, 886, 10, 7, SOIL_LIGHT), (664, 946, 9, 6, SOIL_LIGHT),
             (712, 900, 6, 4, SOIL_DARK), (660, 860, 5, 4, SOIL_DARK),
             (742, 872, 6, 4, SOIL_DARK), (790, 822, 5, 4, SOIL_DARK),
             (622, 900, 5, 4, SOIL_DARK), (760, 940, 5, 3, SOIL_DARK))
    for cx, cy, rx, ry, col in clods:
        c.ellipse(cx, cy, rx, ry, col)

    rng = random.Random(SEED)
    crumbs = ((566, 896, 7), (578, 868, 5), (556, 938, 6), (608, 980, 6),
              (650, 972, 5), (704, 968, 6), (756, 958, 6), (802, 936, 5),
              (844, 894, 6), (854, 850, 5), (838, 806, 4), (566, 838, 5),
              (612, 802, 4), (552, 966, 4), (800, 974, 4), (706, 768, 4),
              (772, 740, 4), (870, 830, 4), (586, 972, 3), (670, 984, 3),
              (828, 946, 3), (868, 876, 3), (544, 880, 3), (884, 930, 3),
              (640, 790, 3), (742, 760, 3), (890, 852, 3), (898, 968, 3))
    for x, y, r in crumbs:
        jx = x + rng.randint(-3, 3)
        jy = y + rng.randint(-3, 3)
        col = SOIL_LIGHT if rng.random() < 0.6 else SOIL
        if r >= 5:
            c.circle(jx, jy, r + 2.5, DARK)
        c.circle(jx, jy, r, col)


def draw_plant(c):
    """Roots-up plant: tan roots at the pot mouth, stems, five splayed leaves."""
    roots = (
        [(772, 744), (752, 756), (736, 750), (720, 760), (710, 774)],
        [(772, 760), (754, 776), (738, 788), (724, 804), (712, 812)],
        [(776, 732), (756, 726), (738, 736), (724, 730), (710, 738)],
        [(762, 790), (744, 802), (732, 820), (718, 826)],
    )
    for root in roots:
        c.polyline(root, 10, DARK)
        c.polyline(root, 5, ROOT)

    # back leaf pointing up toward the tidy room
    c.leaf(682, 712, 86, 40, -78, LEAF_B, outline_w=7)

    stems = (
        [(768, 752), (744, 766), (716, 774), (700, 768)],
        [(714, 772), (690, 778), (674, 788)],
        [(706, 772), (682, 790), (662, 798)],
        [(704, 774), (694, 792), (684, 806)],
        [(708, 774), (708, 790), (706, 800)],
    )
    for stem in stems:
        c.polyline(stem, 16, DARK)
        c.polyline(stem, 9, LEAF_VEIN)

    # four big splayed leaves in front
    c.leaf(646, 738, 112, 52, -120, LEAF_A, outline_w=8)
    c.leaf(620, 792, 106, 50, 174, LEAF_B, outline_w=8)
    c.leaf(652, 836, 102, 48, 122, LEAF_A, outline_w=8)
    c.leaf(730, 812, 96, 46, 62, LEAF_B, outline_w=8)


# ---------------------------------------------------------------------------
# Scene assembly
# ---------------------------------------------------------------------------
def draw_scene(c):
    draw_wall(c)
    draw_table(c)

    # cat shadow on the table
    c.ellipse(350, 914, 205, 27, WOOD_DARK)

    # evidence shard and outstretched arm sit behind the torso
    draw_evidence(c)
    draw_extended_arm(c)

    draw_cat_body(c)
    draw_paw_trail(c)
    draw_tail(c)
    draw_extended_paw(c)
    draw_cat_head(c)

    # the mess, right of the cat
    draw_overturned_pot(c)
    draw_soil_spill(c)
    draw_plant(c)


def render(path):
    canvas = Canvas(WIDTH, HEIGHT, WALL)
    draw_scene(canvas)
    return canvas.save_png(path)


def resolve_output(argv):
    if len(argv) > 1 and argv[1].strip():
        return argv[1]
    env_path = os.environ.get("ENTRY_OUTPUT", "").strip()
    if env_path:
        return env_path
    return DEFAULT_OUTPUT


def main(argv=None):
    argv = sys.argv if argv is None else argv
    out_path = resolve_output(argv)
    size = render(out_path)
    print("wrote %s (%dx%d, %d bytes)" % (out_path, WIDTH, HEIGHT, size))


if __name__ == "__main__":
    main()
