#!/usr/bin/env python3
""""Xalça" — Caucasian/Azerbaijani knotted-carpet design for the 6-panel mini umbrella (92 cm).

Everything is drawn on a knot grid (one knot = 3 mm), so the print reads like a woven rug:
stepped edges, abrash colour drift and knot shading.  Gazakh/Guba-style geometry:
  * apex: one 12-point star rosette shared by all six panels (continuous across the seams)
  * hero panels (red field): hooked octagon göl with ram-horn (qoçbuynuz) hooks and an 8-point star
  * alt panels (navy field): large hooked diamond göl
  * fillers: 8-point stars, S motifs, combs, little trees, small hooked diamonds
  * hem: barber-pole outer guard, ivory main border (hooked rhombi, stars, S motifs), gold
    diamond inner guard — one continuous carpet border round the open umbrella.
Panels alternate red / navy (3 + 3).  Outputs in print/xalca/: panel-qirmizi.png (x3),
panel-goy.png (x3), panel-guide.png, canopy-6.png, mockup.jpg.
Run: /usr/bin/python3 xalca.py
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw

import design as D
from design import BASE, HEIGHT, P

C = 3.0                                    # knot size, mm
PAL = {
    'r': (150, 28, 32),     # madder red
    'R': (108, 18, 24),     # dark red
    'n': (30, 42, 76),      # indigo navy
    'i': (236, 222, 192),   # undyed ivory wool
    'g': (208, 152, 58),    # saffron / ochre
    'e': (62, 106, 80),     # green
    's': (82, 128, 166),    # sky blue
    'b': (56, 32, 24),      # brown-black outline
}
OUT = D.OUT / 'xalca'
K = int((BASE / 2 + D.BLEED) / C) + 2      # columns each side of the axis
J0, J1 = -6, int((HEIGHT + D.BLEED) / C) + 2


def xy(k, j):
    """Knot (k across from the axis, j up from the hem) -> mm centre in panel coords."""
    return BASE / 2 + k * C, HEIGHT - (j + .5) * C


class Rug:
    def __init__(self, field):
        self.g = {}
        self.field = field
        for j in range(J0, J1):
            for k in range(-K, K + 1):
                self.g[k, j] = field

    def set(self, k, j, c):
        if (k, j) in self.g and c != '.':
            self.g[k, j] = c

    def sprite(self, k0, j0, rows, cmap, mirror=False):
        """rows: list of strings, top row first; letters are mapped through cmap ('.' = skip)."""
        h, w = len(rows), len(rows[0])
        for r, line in enumerate(rows):
            for c, ch in enumerate(line):
                if ch == '.':
                    continue
                cc = (w - 1 - c) if mirror else c
                self.set(k0 + cc - w // 2, j0 + (h - 1 - r) - h // 2, cmap.get(ch, ch))


def inside(k, j, margin):
    x, y = xy(k, j)
    return abs(x - BASE / 2) <= BASE / 2 * y / HEIGHT - margin


def star8(rug, k0, j0, q, col, core=None):
    for dk in range(-2 * q, 2 * q + 1):
        for dj in range(-2 * q, 2 * q + 1):
            if (abs(dk) <= q and abs(dj) <= q) or abs(dk) + abs(dj) <= round(q * 1.45):
                rug.set(k0 + dk, j0 + dj, col)
    if core:
        for dk in range(-1, 2):
            for dj in range(-1, 2):
                if abs(dk) + abs(dj) <= 1:
                    rug.set(k0 + dk, j0 + dj, core)


def diamond(rug, k0, j0, rad, col):
    for dk in range(-rad, rad + 1):
        for dj in range(-rad, rad + 1):
            if abs(dk) + abs(dj) <= rad:
                rug.set(k0 + dk, j0 + dj, col)


HORN = ['.aa.aa.',
        'a..a..a',
        'a..a..a',
        '...a...',
        '...a...']
S_MOT = ['.aaaa',
         '.a...',
         '.a...',
         '.aaa.',
         '...a.',
         '...a.',
         'aaaa.']
COMB = ['a.a.a.a',
        'a.a.a.a',
        'aaaaaaa',
        '...a...',
        '...a...']
TREE = ['..a..',
        '.aaa.',
        'aaaaa',
        '..a..',
        '.aaa.',
        'aaaaa',
        '..b..']
HDIA = ['...a...',
        '..aaa..',
        'aaaba.a',
        'a.aaa..',
        '...a...']


def horn(rug, k0, j0, direction, col):
    """Ram horn (qoçbuynuz) whose stem starts at (k0, j0) and points up/down/left/right."""
    rows = HORN
    arr = np.array([list(r) for r in rows])
    rot = {'up': 0, 'left': 1, 'down': 2, 'right': 3}[direction]
    arr = np.rot90(arr, rot)
    h, w = arr.shape
    # anchor: stem foot = bottom-centre of the unrotated sprite
    off = {'up': (0, 2), 'down': (0, -2), 'left': (-2, 0), 'right': (2, 0)}[direction]
    rug.sprite(k0 + off[0], j0 + off[1], [''.join(r) for r in arr], {'a': col})


# ---------------------------------------------------------------- shared parts
def apex_rosette(rug):
    """12-point star rosette at the apex, computed in 3-D angle so it is continuous across seams."""
    half_flat = math.atan(BASE / 2 / HEIGHT)
    for (k, j) in list(rug.g):
        x, y = xy(k, j)
        r = math.hypot(x - BASE / 2, y)
        if r > 62:
            continue
        th = math.degrees(math.atan2(x - BASE / 2, max(y, 1e-6))) * 30 / math.degrees(half_flat)
        d = abs(((th + 15) % 30) - 15)                # 0 on axis and seams, 15 between
        star_edge = 38 - 15 * d / 15
        if r < 14:
            c = 'g'
        elif r < 21:
            c = 'r'
        elif r < 24:
            c = 'b'
        elif r < star_edge:
            c = 'i'
        elif r < 45:
            c = 'n'
        elif r < 48:
            c = 'b'
        elif r < 58:
            tooth = abs((th % 15) - 7.5) / 7.5
            c = 'r' if (r - 48) / 10 > tooth else 'g'
        else:
            c = 'b'
        rug.set(k, j, c)


def hem_border(rug):
    # outer guard: barber pole (diagonal stripes)
    for j in range(J0, 4):
        for k in range(-K, K + 1):
            rug.set(k, j, 'rin'[((k + j) // 2) % 3])
    for k in range(-K, K + 1):
        for j in (4, 18, 24):
            rug.set(k, j, 'b')
        for j in range(5, 18):
            rug.set(k, j, 'i')
        for j in range(19, 24):
            dm = ((k + 3) % 6) - 3
            if abs(dm) + abs(j - 21) <= 1:
                c = 'g'
            elif dm == -3 and j == 21:
                c = 'r'
            else:
                c = 'n'
            rug.set(k, j, c)
    # main border: hooked rhombi and stars alternating, S motifs between
    jc = 11
    for u in range(-6, 7):
        kc = u * 16
        if u % 2 == 0:
            diamond(rug, kc, jc, 5, 'b')
            diamond(rug, kc, jc, 4, 'r')
            diamond(rug, kc, jc, 2, 'n')
            rug.set(kc, jc, 'g')
            for dk, dj in ((0, 6), (0, -6), (6, 0), (-6, 0)):
                rug.set(kc + dk, jc + dj, 'r')
        else:
            star8(rug, kc, jc, 3, 'n', core='g')
        for s in (-1, 1):
            rug.sprite(kc + s * 8, jc, S_MOT, {'a': 'g'}, mirror=s < 0)


def fillers(rug, keep_out, cmap_cycle, margin=15):
    """Small motifs on a mirrored lattice over the free field."""
    sprites = [('star', None), ('s', S_MOT), ('tree', TREE), ('comb', COMB), ('hdia', HDIA)]
    n = 0
    for row, j in enumerate(range(30, 140, 7)):
        ks = range(0 if row % 2 == 0 else 4, K, 8)
        for kk in ks:
            for s in ((1,) if kk == 0 else (1, -1)):
                k = kk * s
                if not (inside(k - 4, j, margin) and inside(k + 4, j, margin)):
                    continue
                x, y = xy(k, j)
                if math.hypot(x - BASE / 2, y) < 74:
                    continue
                if any(k0 <= k <= k1 and j0 <= j <= j1 for k0, j0, k1, j1 in keep_out):
                    continue
                if any(rug.g.get((k + dk, j + dj), rug.field) != rug.field
                       for dk in range(-5, 6) for dj in range(-5, 6)):
                    continue                              # keep a clear gap round every motif
                name, spr = sprites[(row + kk // 8) % len(sprites)]
                cm = cmap_cycle[(row * 3 + kk // 4) % len(cmap_cycle)]
                if name == 'star':
                    star8(rug, k, j, 2, cm['a'], core=cm['b'])
                else:
                    rug.sprite(k, j, spr, cm, mirror=s < 0)
                n += 1
    return n


# ---------------------------------------------------------------- panels
def rug_red():
    rug = Rug('r')
    jc, b, a = 69, 23, 33
    # hooked octagon göl
    for dk in range(-a - 2, a + 3):
        for dj in range(-a - 2, a + 3):
            ad, aj = abs(dk), abs(dj)
            m = max(ad, aj)
            s = ad + aj
            if m <= b and s <= a:
                if m == b or s == a:
                    c = 'b'
                elif m >= b - 3 or s >= a - 3:
                    c = 'n' if not ((dk + dj) % 2 == 0 and (m == b - 2 or s == a - 2)) else 'g'
                elif m <= b - 4 and s <= a - 4:
                    c = 'i'
                rug.set(dk, jc + dj, c)
            elif s == a + 1 and m <= b - 1 and (dk + dj) % 2 == 0:
                rug.set(dk, jc + dj, 'b')            # stepped teeth on the diagonals
    star8(rug, 0, jc, 10, 'b')
    star8(rug, 0, jc, 9, 'r')
    star8(rug, 0, jc, 6, 'n')
    diamond(rug, 0, jc, 4, 'g')
    diamond(rug, 0, jc, 2, 'r')
    rug.set(0, jc, 'i')
    for dk, dj in ((-15, 0), (15, 0), (0, 15), (0, -15)):
        star8(rug, dk, jc + dj, 1, 'g', core='r')
    for dk, dj in ((-12, 12), (12, 12), (-12, -12), (12, -12)):
        rug.sprite(dk, jc + dj, ['.a.', 'aba', '.a.'], {'a': 'e', 'b': 'g'})
    horn(rug, 0, jc + b + 1, 'up', 'n')
    horn(rug, 0, jc - b - 1, 'down', 'n')
    horn(rug, b + 1, jc, 'right', 'n')
    horn(rug, -b - 1, jc, 'left', 'n')
    # pendants above / below
    for jj, rad in ((jc + 37, 4), (jc - 36, 3)):
        diamond(rug, 0, jj, rad + 1, 'b')
        diamond(rug, 0, jj, rad, 'i')
        diamond(rug, 0, jj, rad - 2, 'g')
    keep = [(-b - 8, jc - b - 12, b + 8, jc + b + 12)]
    cyc = [{'a': 'i', 'b': 'n'}, {'a': 'g', 'b': 'r'}, {'a': 'n', 'b': 'g'}, {'a': 'e', 'b': 'i'},
           {'a': 's', 'b': 'i'}]
    fillers(rug, keep, cyc)
    hem_border(rug)
    apex_rosette(rug)
    return rug


def rug_navy():
    rug = Rug('n')
    jc, R = 69, 28
    for dk in range(-R - 1, R + 2):
        for dj in range(-R - 1, R + 2):
            d = abs(dk) + abs(dj)
            if d == R:
                c = 'b'
            elif d < R and d > 18:
                c = 'r'
            elif d in (18,):
                c = 'b'
            elif d < 18 and d > 13:
                c = 'i'
            elif d <= 13:
                c = 'n'
            elif d == R + 1 and (dk + dj) % 2 == 0:
                c = 'g'
            else:
                continue
            rug.set(dk, jc + dj, c)
    # small ivory diamonds sitting on the red band
    for dk, dj in ((0, 23), (0, -23), (23, 0), (-23, 0), (12, 11), (-12, 11), (12, -11), (-12, -11)):
        diamond(rug, dk, jc + dj, 2, 'i')
        rug.set(dk, jc + dj, 'n')
    star8(rug, 0, jc, 7, 'g')
    star8(rug, 0, jc, 4, 'r')
    rug.set(0, jc, 'i')
    horn(rug, 0, jc + R + 1, 'up', 'g')
    horn(rug, 0, jc - R - 1, 'down', 'g')
    horn(rug, R + 1, jc, 'right', 'g')
    horn(rug, -R - 1, jc, 'left', 'g')
    keep = [(-R - 6, jc - R - 8, R + 6, jc + R + 9)]
    cyc = [{'a': 'i', 'b': 'r'}, {'a': 'g', 'b': 'n'}, {'a': 'r', 'b': 'g'}, {'a': 's', 'b': 'i'},
           {'a': 'e', 'b': 'g'}]
    fillers(rug, keep, cyc)
    hem_border(rug)
    apex_rosette(rug)
    return rug


# ---------------------------------------------------------------- render
def render(rug, seed):
    im, d = D.canvas()
    rnd = random.Random(seed)
    abrash = {j: 1 + .035 * math.sin(j / 7.0 + seed) + .02 * math.sin(j / 2.3) for j in range(J0, J1)}
    for (k, j), ch in rug.g.items():
        x, y = xy(k, j)
        base = PAL[ch]
        f = abrash[j] * (1 + rnd.uniform(-.035, .035))
        col = tuple(max(0, min(255, int(v * f))) for v in base)
        dark = tuple(int(v * .8) for v in col)
        lite = tuple(min(255, int(v * 1.08)) for v in col)
        d.rectangle((*P(x - C / 2, y - C / 2), *P(x + C / 2, y + C / 2)), fill=dark)
        # knot: a soft rounded lozenge, lighter on top
        d.rounded_rectangle((*P(x - C / 2 + .25, y - C / 2 + .2), *P(x + C / 2 - .25, y + C / 2 - .35)),
                            radius=.9 * D.PXMM, fill=col)
        d.rectangle((*P(x - C / 2 + .6, y - C / 2 + .45), *P(x + C / 2 - .6, y - C / 2 + .85)), fill=lite)
    return D.finish(im)


def canopy(panels, size=2400):
    """Six panels round the centre (top view); panels = list of 6 images in order."""
    tris = [D.mask_triangle(p) for p in panels]
    h = size / 2 * .97
    w = int(2 * h * math.tan(math.radians(30))) + 2
    im = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    for i, t in enumerate(tris):
        t = t.resize((w, int(h)), Image.Resampling.LANCZOS)
        layer = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        layer.paste(t, (size // 2 - t.width // 2, size // 2), t)
        im.alpha_composite(layer.rotate(-60 * i + 180, resample=Image.Resampling.BICUBIC,
                                        center=(size / 2, size / 2)))
    d = ImageDraw.Draw(im)
    for i in range(6):
        a = math.radians(60 * i + 120)
        R = h / math.cos(math.radians(30))
        ex, ey = size / 2 + R * math.cos(a), size / 2 + R * math.sin(a)
        d.line((size / 2, size / 2, ex, ey), fill=(40, 22, 16, 255), width=4)
        d.ellipse((ex - 10, ey - 10, ex + 10, ey + 10), fill=PAL['g'])
    d.ellipse((size / 2 - 22, size / 2 - 22, size / 2 + 22, size / 2 + 22), fill=PAL['g'],
              outline=PAL['b'], width=4)
    return im


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    red, navy = render(rug_red(), 1), render(rug_navy(), 2)
    red.save(OUT / 'panel-qirmizi.png', dpi=(D.DPI, D.DPI))
    navy.save(OUT / 'panel-goy.png', dpi=(D.DPI, D.DPI))
    D.guide(red).save(OUT / 'panel-guide.png', dpi=(D.DPI, D.DPI))
    can = canopy([red, navy, red, navy, red, navy])
    bg = Image.new('RGBA', can.size, (232, 224, 210, 255))
    bg.alpha_composite(can)
    bg.convert('RGB').save(OUT / 'canopy-6.png', dpi=(D.DPI, D.DPI))
    bg.convert('RGB').resize((1200, 1200), Image.Resampling.LANCZOS).save(OUT / 'mockup.jpg', quality=92)
    print('ok', red.size)
