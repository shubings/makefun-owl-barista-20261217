#!/usr/bin/env python3
"""Sleepy owl barista pouring a crooked latte-art heart.

Pure standard library only (the grading sandbox has no PIL): shapes are
rasterised into an RGB buffer at double size, box-downsampled to
1024x1024, and encoded as PNG via zlib/struct. Deterministic, offline.
Output: $MAKEFUN_OUTPUT_DIR/entry.png, else /output/entry.png,
else ./entry.png.
"""
import math
import os
import random
import struct
import zlib

SS = 2
SIDE = 1024
DEV = SIDE * SS


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Painter:
    """Tiny shape rasteriser working in logical 1024x1024 coordinates."""

    def __init__(self):
        self.buf = bytearray(DEV * DEV * 3)
        self._tables = {}

    def _span(self, row, x_lo, x_hi, col, alpha=1.0):
        if row < 0 or row >= DEV:
            return
        x_lo = max(0, int(x_lo))
        x_hi = min(DEV - 1, int(x_hi))
        if x_hi < x_lo:
            return
        start = (row * DEV + x_lo) * 3
        n = x_hi - x_lo + 1
        if alpha >= 0.999:
            self.buf[start:start + 3 * n] = bytes(col) * n
            return
        for ch in range(3):
            key = (col[ch], round(alpha, 3))
            table = self._tables.get(key)
            if table is None:
                src, a = key
                table = bytes(round(src * a + d * (1 - a)) for d in range(256))
                self._tables[key] = table
            seg = slice(start + ch, start + ch + 3 * n, 3)
            self.buf[seg] = bytes(self.buf[seg]).translate(table)

    def rect(self, x, y, w, h, col, alpha=1.0):
        for row in range(int(y * SS), int((y + h) * SS)):
            self._span(row, x * SS, (x + w) * SS - 1, col, alpha)

    def vgrad(self, y0, y1, top, bottom):
        rows = max(1, int((y1 - y0) * SS))
        for i in range(rows):
            self._span(int(y0 * SS) + i, 0, DEV - 1,
                       mix(top, bottom, i / max(1, rows - 1)))

    def ellipse(self, cx, cy, rx, ry, col, alpha=1.0):
        for row in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            t = (row / SS - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(row, (cx - dx) * SS, (cx + dx) * SS - 1, col, alpha)

    def circle(self, cx, cy, r, col, alpha=1.0):
        self.ellipse(cx, cy, r, r, col, alpha)

    def poly(self, pts, col, alpha=1.0):
        ys = [p[1] for p in pts]
        n = len(pts)
        for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = row / SS
            hits = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    hits.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            hits.sort()
            for i in range(0, len(hits) - 1, 2):
                self._span(row, hits[i] * SS, hits[i + 1] * SS - 1, col, alpha)

    def rrect(self, x, y, w, h, r, col, alpha=1.0):
        self.rect(x + r, y, w - 2 * r, h, col, alpha)
        self.rect(x, y + r, w, h - 2 * r, col, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col, alpha)

    def stroke(self, x1, y1, x2, y2, w, col, alpha=1.0):
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / max(1.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col, alpha)

    def path(self, pts, w, col, alpha=1.0):
        for i in range(len(pts) - 1):
            self.stroke(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                        w, col, alpha)

    def arc(self, cx, cy, r, a0, a1, w, col, alpha=1.0, ry=None):
        ry = r if ry is None else ry
        steps = max(8, int(abs(a1 - a0) * max(r, ry) / max(1.0, w * 0.35)))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            p = (cx + math.cos(a) * r, cy + math.sin(a) * ry)
            if prev is not None:
                self.stroke(prev[0], prev[1], p[0], p[1], w, col, alpha)
            prev = p

    def ring(self, cx, cy, r, w, col, alpha=1.0, ry=None):
        self.arc(cx, cy, r, 0, math.tau, w, col, alpha, ry=ry)

    def curve(self, p0, p1, p2, w, col, alpha=1.0):
        prev = p0
        for i in range(1, 41):
            t = i / 40
            p = ((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
                 (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1])
            self.stroke(prev[0], prev[1], p[0], p[1], w, col, alpha)
            prev = p

    def speckle(self, x0, y0, x1, y1, count, cols, seed, rmax=3.0, alpha=0.55):
        rng = random.Random(seed)
        for _ in range(count):
            self.circle(rng.uniform(x0, x1), rng.uniform(y0, y1),
                        rng.uniform(0.8, rmax),
                        cols[rng.randrange(len(cols))], alpha)

    def save(self, path):
        raw = bytearray()
        buf = self.buf
        for y in range(SIDE):
            raw.append(0)
            r0 = (2 * y) * DEV * 3
            r1 = (2 * y + 1) * DEV * 3
            for x in range(SIDE):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
                raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2)
                raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2)

        def chunk(tag, data):
            return (struct.pack(">I", len(data)) + tag + data
                    + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", SIDE, SIDE, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
               + chunk(b"IEND", b""))
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(png)
        return len(png)


# ---------------------------------------------------------------- scene ---
def lamp(p, x, drop, shade):
    p.stroke(x, 0, x, drop, 6, C("#2b2118"))
    p.circle(x, drop + 58, 92, C("#ffd98a"), alpha=0.20)
    p.circle(x, drop + 58, 58, C("#ffd98a"), alpha=0.22)
    p.poly([(x - 58, drop + 52), (x + 58, drop + 52), (x + 26, drop),
            (x - 26, drop)], shade)
    p.circle(x, drop + 58, 17, C("#ffe9b0"))


def bean(p, x, y, s, col):
    p.ellipse(x, y, 15 * s, 20 * s, col)
    p.curve((x, y - 16 * s), (x - 8 * s, y), (x, y + 16 * s), 4.5 * s,
            C("#3d2417"))


def zzz(p, x, y, s, col):
    p.path([(x - 22 * s, y - 20 * s), (x + 22 * s, y - 20 * s),
            (x - 22 * s, y + 20 * s), (x + 22 * s, y + 20 * s)], 11 * s, col)


def draw():
    p = Painter()
    brown, dark_brown = C("#8a5a33"), C("#5d3a20")
    cream, ink = C("#f7e8d2"), C("#2b2118")
    # cosy night-cafe wall
    p.vgrad(0, 800, C("#1f4a4a"), C("#2c6b5e"))
    p.speckle(0, 0, 1024, 780, 160, [C("#ffffff")], 13, 2.2, 0.16)
    for x in range(0, 1024, 170):                      # wall panelling
        p.stroke(x, 640, x, 800, 4, C("#1a3f3f"), alpha=0.7)
    p.rect(0, 636, 1024, 8, C("#1a3f3f"), alpha=0.7)
    lamp(p, 150, 66, C("#e85d47"))
    lamp(p, 512, 40, C("#f2a03d"))
    lamp(p, 874, 66, C("#e85d47"))
    # arched window, moon and stars outside (top right)
    p.rrect(792, 150, 176, 250, 80, C("#7c4a2b"))
    p.rrect(806, 164, 148, 222, 68, C("#16294f"))
    p.circle(918, 224, 34, cream)
    p.circle(936, 212, 29, C("#16294f"))
    rng = random.Random(4)
    for _ in range(36):
        p.circle(rng.uniform(818, 942), rng.uniform(178, 372),
                 rng.uniform(1.4, 3.2), cream, alpha=rng.uniform(0.4, 1.0))
    p.stroke(880, 164, 880, 386, 9, C("#7c4a2b"))
    p.stroke(806, 282, 954, 282, 9, C("#7c4a2b"))
    # menu board with chalk lines and a cup doodle (top left)
    p.rrect(52, 168, 228, 196, 16, C("#7c4a2b"))
    p.rrect(66, 182, 200, 168, 10, C("#24382f"))
    for i, wdt in enumerate((150, 118, 164, 96)):
        p.rrect(88, 208 + i * 34, wdt, 11, 5, cream, alpha=0.85)
    p.rrect(196, 300, 44, 34, 8, cream)
    p.arc(244, 317, 13, -1.2, 1.2, 7, cream)
    p.curve((208, 292), (200, 278), (210, 264), 5, cream, alpha=0.8)
    p.curve((228, 292), (236, 278), (226, 264), 5, cream, alpha=0.8)
    # clock stuck at deep-night o'clock
    p.circle(356, 238, 56, C("#7c4a2b"))
    p.circle(356, 238, 46, cream)
    for i in range(12):
        a = i * math.tau / 12
        p.circle(356 + math.cos(a) * 38, 238 + math.sin(a) * 38, 3.4, ink)
    p.stroke(356, 238, 356, 206, 8, ink)               # minute hand up
    p.stroke(356, 238, 380, 252, 9, C("#e85d47"))      # hour hand near 4
    p.circle(356, 238, 7, ink)
    # shelf of cups and syrup bottles (left)
    p.rrect(56, 500, 216, 16, 7, C("#7c4a2b"))
    for i, col in enumerate((C("#e85d47"), C("#ffd34d"), C("#7ec8ee"))):
        x = 96 + i * 62
        p.rrect(x - 22, 458, 44, 42, 9, col)
        p.arc(x + 26, 479, 13, -1.2, 1.2, 7, col)
    for i, col in enumerate((C("#c95f7e"), C("#5d8a4a"))):
        x = 92 + i * 52
        p.rrect(x - 17, 566, 34, 78, 10, col)
        p.rrect(x - 8, 540, 16, 30, 6, ink)
        p.rrect(x - 12, 592, 24, 30, 5, cream)

    # ---- the owl, big and droopy behind the counter ----
    p.poly([(268, 330), (238, 196), (356, 268)], dark_brown)   # ear tufts
    p.poly([(572, 330), (604, 196), (486, 268)], dark_brown)
    p.poly([(282, 306), (262, 228), (338, 272)], brown)
    p.poly([(558, 306), (580, 228), (504, 272)], brown)
    p.ellipse(420, 566, 238, 306, dark_brown)
    p.ellipse(420, 556, 224, 294, brown)
    p.speckle(240, 320, 600, 820, 240, [dark_brown, C("#a87444")], 23, 4.6, 0.5)
    # belly and barista apron
    p.ellipse(420, 700, 150, 168, cream)
    for row in range(4):                               # belly feather scallops
        for col in range(4):
            p.arc(356 + col * 44 + (row % 2) * 20, 636 + row * 40, 21,
                  0.25, math.pi - 0.25, 6, C("#e3cdb2"))
    p.poly([(322, 640), (518, 640), (546, 856), (294, 856)], C("#2f7a6e"))
    p.path([(322, 640), (294, 856), (546, 856), (518, 640)], 7, C("#1f5a50"))
    p.stroke(348, 640, 330, 566, 16, C("#2f7a6e"))     # apron straps
    p.stroke(492, 640, 510, 566, 16, C("#2f7a6e"))
    p.rrect(376, 756, 88, 66, 14, C("#35907f"))
    p.stroke(376, 780, 464, 780, 6, C("#1f5a50"))
    bean(p, 420, 706, 1.15, C("#6b3a22"))              # apron emblem
    # face discs
    p.circle(348, 438, 102, cream)
    p.circle(492, 438, 102, cream)
    p.circle(420, 492, 74, cream)
    # left eye shut, right eye half-mast and glancing at the cup
    p.arc(348, 448, 46, 0.3, math.pi - 0.3, 13, ink)
    p.arc(348, 486, 40, 0.4, math.pi - 0.4, 7, C("#c9a86f"))
    p.ellipse(492, 446, 50, 54, C("#ffffff"))
    p.circle(512, 472, 21, ink)
    p.circle(519, 464, 6.5, C("#ffffff"))
    p.ellipse(492, 402, 56, 40, brown)                 # heavy eyelid
    p.arc(492, 438, 50, math.pi * 1.08, math.pi * 1.92, 11, ink)
    p.arc(492, 500, 42, 0.4, math.pi - 0.4, 7, C("#c9a86f"))
    # droopy brows, beak, blush
    p.curve((292, 372), (344, 348), (398, 366), 13, dark_brown)
    p.curve((444, 360), (498, 340), (550, 362), 13, dark_brown)
    p.poly([(420, 492), (388, 520), (420, 556), (452, 520)], C("#f2a03d"))
    p.poly([(420, 492), (452, 520), (420, 556)], C("#d97f26"))
    p.circle(300, 522, 22, C("#ffb3a0"), alpha=0.85)
    p.circle(540, 522, 22, C("#ffb3a0"), alpha=0.85)
    # tilted flat cap, sliding toward the shut eye
    p.ellipse(452, 292, 138, 52, C("#2f7a6e"))
    p.ellipse(452, 276, 112, 44, C("#35907f"))
    p.ellipse(330, 318, 74, 20, C("#1f5a50"))
    p.circle(452, 240, 15, C("#ffd34d"))
    p.stroke(356, 262, 548, 262, 7, C("#1f5a50"), alpha=0.65)
    # sleep drifting off him
    zzz(p, 158, 424, 0.7, C("#bfe9f7"))
    zzz(p, 660, 262, 0.75, C("#bfe9f7"))
    zzz(p, 722, 188, 1.05, C("#bfe9f7"))

    # ---- counter ----
    p.rect(0, 856, 1024, 168, C("#5d3a20"))
    for x in range(64, 1024, 128):
        p.stroke(x, 872, x, 1024, 5, C("#4a2d18"))
    p.rrect(-10, 800, 1044, 64, 18, C("#9c6238"))
    p.rrect(-10, 800, 1044, 22, 10, C("#b97c48"))
    p.speckle(0, 806, 1024, 856, 120, [C("#7c4a2b")], 31, 3.0, 0.5)
    # owl feet peeking over the counter edge, left wing with a cloth
    for fx in (356, 484):
        for dx in (-24, 0, 24):
            p.stroke(fx + dx, 806, fx + dx * 1.3, 780, 15, C("#f2a03d"))
    p.path([(252, 640), (196, 748), (226, 816)], 62, dark_brown)
    p.path([(252, 640), (196, 748), (226, 816)], 44, brown)
    p.poly([(186, 796), (268, 786), (282, 856), (200, 864)], cream)
    for i in range(3):
        p.stroke(196 + i * 6, 814 + i * 18, 274 + i * 4, 806 + i * 18, 8,
                 C("#7ec8ee"))

    # ---- pouring wing, tilted steel pitcher, milk stream ----
    p.path([(596, 648), (664, 588), (700, 556)], 58, dark_brown)
    p.path([(596, 648), (664, 588), (700, 556)], 40, brown)
    # pitcher body, tipped toward the cup
    p.poly([(668, 512), (772, 478), (806, 588), (712, 632)], C("#8a97a5"))
    p.poly([(668, 512), (722, 494), (748, 612), (712, 632)], C("#c3cedb"))
    p.ellipse(720, 496, 56, 20, C("#eef3f8"))
    p.ellipse(722, 494, 44, 14, C("#ffffff"))          # milk surface
    p.poly([(766, 480), (834, 512), (788, 540)], C("#aab6c2"))   # spout
    p.arc(664, 556, 42, math.pi * 0.55, math.pi * 1.5, 15, C("#8a97a5"))
    for dx in (-16, 4, 24):                            # feather fingers
        p.stroke(692 + dx, 580, 700 + dx, 622, 16, dark_brown)
    # the stream, wobbling as it falls
    p.curve((826, 518), (792, 630), (806, 742), 13, C("#ffffff"))
    p.curve((826, 518), (800, 630), (812, 742), 6, C("#e8f4fb"))
    for x, y, r in ((778, 736, 8), (842, 730, 7), (812, 716, 6)):
        p.circle(x, y, r, C("#ffffff"))

    # ---- the mug and its gloriously crooked heart ----
    p.ellipse(806, 856, 150, 24, C("#4a2d18"), alpha=0.55)       # saucer shadow
    p.ellipse(806, 848, 146, 26, cream)
    p.ellipse(806, 844, 112, 18, C("#e3cdb2"))
    p.poly([(700, 748), (912, 748), (892, 848), (720, 848)], C("#e85d47"))
    p.poly([(700, 748), (764, 748), (752, 848), (720, 848)], C("#f28a72"))
    p.arc(918, 796, 40, -1.25, 1.25, 20, C("#e85d47"))            # handle
    p.ellipse(806, 748, 106, 34, C("#8a4a2a"))                    # coffee
    p.ellipse(806, 744, 94, 28, C("#6b3a22"))
    # crooked heart: uneven lobes, tip bent sideways, off-centre
    p.circle(770, 732, 26, cream)
    p.circle(820, 726, 19, cream)
    p.poly([(748, 738), (840, 732), (822, 774)], cream)
    p.circle(797, 722, 11, C("#6b3a22"))               # heart cleft
    p.circle(742, 756, 7, cream, alpha=0.9)
    p.circle(862, 752, 6, cream, alpha=0.9)
    p.circle(838, 764, 5, cream, alpha=0.8)
    # steam curls
    p.curve((756, 700), (728, 662), (760, 624), 10, cream, alpha=0.85)
    p.curve((856, 700), (884, 662), (852, 624), 10, cream, alpha=0.85)
    # croissant on a plate and scattered beans
    p.ellipse(120, 842, 92, 18, cream)
    p.arc(120, 830, 52, math.pi * 1.05, math.pi * 1.95, 34, C("#d98a3d"), ry=30)
    for dx in (-34, 0, 34):
        p.stroke(120 + dx, 800, 120 + dx, 834, 7, C("#a85f24"))
    for x, y, s in ((596, 838, 1.0), (640, 820, 0.85), (972, 830, 0.95),
                    (560, 816, 0.8), (330, 838, 0.9)):
        bean(p, x, y, s, C("#6b3a22"))
    return p


def main():
    env_dir = os.environ.get("MAKEFUN_OUTPUT_DIR")
    candidates = ([os.path.join(env_dir, "entry.png")] if env_dir else []) + [
        "/output/entry.png", os.path.join(".", "entry.png")]
    last_err = None
    for path in candidates:
        try:
            size = draw().save(path)
        except OSError as err:      # e.g. /output not writable in the sandbox
            last_err = err
            continue
        print(f"wrote {path}: 1024x1024, {size} bytes")
        return
    raise last_err


if __name__ == "__main__":
    main()
