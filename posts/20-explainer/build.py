#!/usr/bin/env python3
"""Generates compositions/film.html and compositions/endcard.html.

The carpet is real pixel art: every knot is one cell, rasterised from the same
buta path the umbrella uses. Re-run after editing: python3 build.py
"""
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent
BUTA_D = ("M0,-34 C26,-34 40,-8 36,14 C31,37 8,46 -10,41 C-32,35 -36,10 -22,-3 "
          "C-12,-12 2,-10 6,-22 C8,-28 5,-32 0,-34 Z")

MADDER, DEEP, SAFFRON, CREAM, INDIGO, WALNUT = '#a3202c', '#6e1420', '#e3a33a', '#f3e6cc', '#2b3a6b', '#3a1a14'


# ---------- buta raster ----------
def buta_polygon(step=24):
    segs = [((0, -34), (26, -34), (40, -8), (36, 14)), ((36, 14), (31, 37), (8, 46), (-10, 41)),
            ((-10, 41), (-32, 35), (-36, 10), (-22, -3)), ((-22, -3), (-12, -12), (2, -10), (6, -22)),
            ((6, -22), (8, -28), (5, -32), (0, -34))]
    pts = []
    for p0, p1, p2, p3 in segs:
        for i in range(step):
            t = i / step
            mt = 1 - t
            pts.append(tuple(mt**3 * a + 3 * mt * mt * t * b + 3 * mt * t * t * c + t**3 * d
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    return pts


POLY = buta_polygon()
BX0, BX1 = min(p[0] for p in POLY), max(p[0] for p in POLY)
BY0, BY1 = min(p[1] for p in POLY), max(p[1] for p in POLY)
BCX, BCY = (BX0 + BX1) / 2, (BY0 + BY1) / 2          # path bbox centre
BW, BH = BX1 - BX0, BY1 - BY0
GW, GH = 18, 19                                       # knots


def raster_buta(body, outline, eye, mirror=False):
    sc = 10
    im = Image.new('L', (int(BW * sc) + 2, int(BH * sc) + 2), 0)
    ImageDraw.Draw(im).polygon([((x - BX0) * sc, (y - BY0) * sc) for x, y in POLY], fill=255)
    inside = [[False] * GW for _ in range(GH)]
    for j in range(GH):
        for i in range(GW):
            x = BX0 + (i + 0.5) * BW / GW
            y = BY0 + (j + 0.5) * BH / GH
            inside[j][i] = im.getpixel((min(im.width - 1, int((x - BX0) * sc)), min(im.height - 1, int((y - BY0) * sc)))) > 0
    cells = {}
    for j in range(GH):
        for i in range(GW):
            if not inside[j][i]:
                continue
            edge = any(not (0 <= j + dj < GH and 0 <= i + di < GW and inside[j + dj][i + di])
                       for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)))
            x = BX0 + (i + 0.5) * BW / GW
            y = BY0 + (j + 0.5) * BH / GH
            c = outline if edge else (eye if math.hypot(x, y - 4) < 7.5 else body)
            cells[(GW - 1 - i if mirror else i, j)] = c
    return cells


# ---------- carpet ----------
CW, CH = 65, 97
rng = random.Random(7)


def shade(hexc, f):
    r, g, b = (int(hexc[k:k + 2], 16) for k in (1, 3, 5))
    return '#%02x%02x%02x' % tuple(max(0, min(255, int(v * f))) for v in (r, g, b))


grid = [[MADDER] * CW for _ in range(CH)]
y = 9
while y < CH - 9:                                     # abrash: dye-lot bands
    h = rng.randint(3, 7)
    col = shade(MADDER, rng.uniform(0.94, 1.06))
    for yy in range(y, min(y + h, CH - 9)):
        for x in range(9, CW - 9):
            grid[yy][x] = col
    y += h

for yy in range(CH):
    for x in range(CW):
        d = min(x, yy, CW - 1 - x, CH - 1 - yy)
        if d == 0:
            grid[yy][x] = WALNUT
        elif d <= 7:
            depth = d - 1
            pos = yy if min(x, CW - 1 - x) == d else x
            u, v = abs(pos % 8 - 4), abs(depth - 3)
            grid[yy][x] = CREAM if u + v == 3 else SAFFRON if u + v == 0 else INDIGO
        elif d == 8:
            grid[yy][x] = CREAM

GUL = ["..x..", ".xxx.", "xxoxx", ".xxx.", "..x.."]
for gx in (16, 48):
    for gy in (20, 34, 48, 62, 76):
        for j, row in enumerate(GUL):
            for i, ch in enumerate(row):
                if ch != '.':
                    grid[gy - 2 + j][gx - 2 + i] = INDIGO if ch == 'x' else CREAM

HX, HY = 32 - GW // 2 + 1, 48 - GH // 2               # hero buta top-left knot
grid_inner = [row[:] for row in grid]                 # the cut-out piece: hero buta only
for (cx, cy, mirror, body, line, eye, hero) in ((HX, HY - 26, True, CREAM, INDIGO, DEEP, False),
                                                (HX, HY, False, SAFFRON, WALNUT, DEEP, True),
                                                (HX, HY + 26, True, CREAM, INDIGO, DEEP, False)):
    cells = raster_buta(body, line, eye, mirror)
    if hero:
        HERO = {(cx + i, cy + j): c for (i, j), c in cells.items()}
    else:
        for (i, j), c in cells.items():
            grid[cy + j][cx + i] = c

# the hero knot for the opening macro: a saffron body knot near the middle
cand = sorted((k for k, c in HERO.items() if c == SAFFRON),
              key=lambda k: math.hypot(k[0] + .5 - (HX + 6.5), k[1] + .5 - (HY + 13.5)))
KX, KY = cand[0][0] + 0.5, cand[0][1] + 0.5
HERO_CX, HERO_CY = HX + GW / 2, HY + GH / 2
HERO_SCALE = GH / BH                                  # knots per path unit


def runs(cells_rows):
    out = []
    for yy, row in cells_rows:
        x = 0
        while x < len(row):
            c = row[x]
            if c is None:
                x += 1
                continue
            x2 = x
            while x2 + 1 < len(row) and row[x2 + 1] == c:
                x2 += 1
            out.append(f'<rect x="{x}" y="{yy}" width="{x2 - x + 1}" height="1" fill="{c}"/>')
            x = x2 + 1
    return out


carpet_rects = runs(enumerate(grid))
inner_rects = runs(enumerate(grid_inner))
hero_rows = [(yy, [HERO.get((x, yy)) for x in range(CW)]) for yy in range(HY, HY + GH)]
hero_rects = runs(hero_rows)

fringe = ''.join(f'<line x1="{x / 2 + .25:.2f}" y1="{y0}" x2="{x / 2 + .25 + rng.uniform(-.25, .25):.2f}" y2="{y1}"/>'
                 for x in range(CW * 2) for (y0, y1) in ((0, -3.2), (CH, CH + 3.2)))

planks, seams = [], []
for i, x in enumerate(range(-96, 170, 12)):
    planks.append(f'<rect x="{x}" y="-140" width="12" height="380" fill="{"#5a3a28" if i % 2 else "#4e3222"}"/>')
    for k in range(3):
        sy = rng.uniform(-130, 230)
        seams.append(f'<line x1="{x}" y1="{sy:.1f}" x2="{x + 12}" y2="{sy:.1f}"/>')

U = 0.5 / HERO_SCALE                                  # B units per knot
CARPET_T = f'translate(0,62) scale({U:.5f}) translate({-HERO_CX},{-HERO_CY})'
carpet_def = f'''<g id="carpet-art">
          <g stroke="{CREAM}" stroke-width=".16" stroke-linecap="round">{fringe}</g>
          <g shape-rendering="crispEdges">{''.join(carpet_rects)}{''.join(hero_rects)}</g>
          <image href="assets/knot-jitter.png" width="{CW}" height="{CH}" preserveAspectRatio="none" style="image-rendering: pixelated; mix-blend-mode: multiply"/>
          <rect width="{CW}" height="{CH}" fill="url(#knot)"/>
        </g>
        <g id="carpet-piece">
          <g shape-rendering="crispEdges">{''.join(inner_rects)}{''.join(hero_rects)}</g>
          <image href="assets/knot-jitter.png" width="{CW}" height="{CH}" preserveAspectRatio="none" style="image-rendering: pixelated; mix-blend-mode: multiply"/>
          <rect width="{CW}" height="{CH}" fill="url(#knot)"/>
        </g>'''
floor_svg = f'''<g id="floor" transform="{CARPET_T}">
          <image href="assets/tex-floor.jpg" x="-96" y="-140" width="270" height="380" preserveAspectRatio="none"/>
        </g>'''
carpet_svg = f'''<g id="carpet-outer"><g transform="{CARPET_T}"><rect x="1.2" y="1.8" width="{CW}" height="{CH}" fill="#000" opacity=".5" filter="url(#soft)"/><use href="#carpet-art"/></g></g>
        <g id="carpet-inner" clip-path="url(#cut-clip)" opacity="0"><g transform="{CARPET_T}"><use href="#carpet-piece"/></g></g>'''

# ---------- street (world B, units: hero umbrella radius = 100) ----------
srng = random.Random(23)
walkers = []
tries = 0
while len(walkers) < 44 and tries < 5000:
    tries += 1
    x, y = srng.uniform(-1150, 1150), srng.uniform(-1900, 1950)
    if math.hypot(x, y) < 300:
        continue
    if any(math.hypot(x - w[0], y - w[1]) < 205 for w in walkers):
        continue
    on_road = 520 < y < 940
    if on_road and abs(x) > 300:
        continue
    if on_road:
        vx, vy = 0, srng.choice((-1, 1)) * srng.uniform(22, 34)
    else:
        vx, vy = srng.choice((-1, 1)) * srng.uniform(18, 40), srng.uniform(-4, 4)
    walkers.append((x, y, vx, vy, srng.uniform(82, 100), srng.uniform(0, 45), srng.random() < 0.22))

walker_svg = ''.join(
    f'<g class="walker" data-x="{x:.1f}" data-y="{y:.1f}" data-vx="{vx:.1f}" data-vy="{vy:.1f}" data-r="{r:.1f}" data-rot="{rot:.1f}">'
    f'<use href="#umb-shadow"/><use href="{"#umb-grey" if grey else "#umb-black"}"/></g>'
    for x, y, vx, vy, r, rot, grey in walkers)


def octagon_panels(R, fills, scallop=0.93):
    out = []
    for k in range(8):
        a0, a1, am = math.radians(45 * k - 22.5), math.radians(45 * k + 22.5), math.radians(45 * k)
        p0 = (R * math.cos(a0), R * math.sin(a0))
        p1 = (R * math.cos(a1), R * math.sin(a1))
        q = (R * scallop * math.cos(am), R * scallop * math.sin(am))
        out.append(f'<path d="M0,0 L{p0[0]:.2f},{p0[1]:.2f} Q{q[0]:.2f},{q[1]:.2f} {p1[0]:.2f},{p1[1]:.2f} Z" fill="{fills[k % 2]}"/>')
    return out, [(R * math.cos(math.radians(45 * k - 22.5)), R * math.sin(math.radians(45 * k - 22.5))) for k in range(8)]


def octagon_outline(R, scallop=0.93):
    d = ''
    for k in range(8):
        a0, a1, am = math.radians(45 * k - 22.5), math.radians(45 * k + 22.5), math.radians(45 * k)
        if k == 0:
            d += f'M{R * math.cos(a0):.3f},{R * math.sin(a0):.3f} '
        d += f'Q{R * scallop * math.cos(am):.3f},{R * scallop * math.sin(am):.3f} {R * math.cos(a1):.3f},{R * math.sin(a1):.3f} '
    return d + 'Z'


def dark_umbrella(idn, fills):
    panels, verts = octagon_panels(1, fills)
    seams = ''.join(f'<line x1="0" y1="0" x2="{vx:.3f}" y2="{vy:.3f}"/>' for vx, vy in verts)
    return (f'<symbol id="{idn}" overflow="visible">{"".join(panels)}'
            f'<g stroke="#000" stroke-width=".02" opacity=".6">{seams}</g>'
            f'<path d="{octagon_outline(1)}" fill="url(#dome)"/>'
            f'<circle r=".06" fill="#55555a"/></symbol>')


hp, hverts = octagon_panels(100, ('#c8283a', '#b01f31'))
HERO_PANEL_D = hp[2].split('d="')[1].split('"')[0]     # k=2: the panel facing down
panel_groups = []
for k in (0, 4, 1, 3, 5, 7, 6, 2):                    # hero panel (k=2) drawn last, on top
    fill = '#c8283a' if k % 2 == 0 else '#b01f31'
    panel_groups.append(
        f'<g class="panel" id="panel-{k}" data-k="{k}" opacity="0">'
        f'<path d="{HERO_PANEL_D}" fill="{fill}"/><path d="{HERO_PANEL_D}" fill="url(#weave)"/>'
        f'<g transform="translate(0,62) scale(.5) translate({-BCX:.2f},{-BCY:.2f})"><use href="#buta-art"/></g></g>')
hero_umbrella = f'''
          <g id="umb-shadow-hero" opacity="0"><circle cx="16" cy="21" r="116" fill="url(#shadow-soft)"/></g>
          {''.join(panel_groups)}
          <g id="umb-hardware" opacity="0">
            <g stroke="#7a1222" stroke-width="1.3" opacity=".7">{''.join(f'<line x1="0" y1="0" x2="{x:.2f}" y2="{y:.2f}"/>' for x, y in hverts)}</g>
            <g fill="#e8b84a">{''.join(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="2.6"/>' for x, y in hverts)}</g>
            <path d="{octagon_outline(100)}" fill="url(#dome)"/>
            <circle r="6" fill="url(#brass)"/><circle r="2.4" fill="#9a6d1e"/>
          </g>'''

crosswalk = ''.join(f'<rect x="{x}" y="548" width="36" height="364" fill="#ece6da"/>' for x in range(-318, 300, 72))
street_svg = f'''
        <image href="assets/tex-street.jpg" x="-1500" y="-2300" width="3000" height="4700" preserveAspectRatio="none"/>
        <rect x="-1500" y="-2300" width="3000" height="2810" fill="url(#joints)"/>
        <rect x="-1500" y="950" width="3000" height="1450" fill="url(#joints)"/>
        <g id="walkers">{walker_svg}</g>
        __FLOOR__
        __CARPET__
        <g id="hero-umb">{hero_umbrella}</g>
        <path id="cut-line" d="__PANEL_D__" fill="none" stroke="#f6efe2" stroke-width="1.8" stroke-linejoin="round" pathLength="1" stroke-dasharray="1 1" stroke-dashoffset="1" opacity="0"/>'''

# ---------- end-card border (knot size 30px) ----------
EW, EH = 54, 96
eb = [[None] * EW for _ in range(EH)]
for yy in range(EH):
    for x in range(EW):
        d = min(x, yy, EW - 1 - x, EH - 1 - yy)
        if d == 0:
            eb[yy][x] = WALNUT
        elif d <= 7:
            depth = d - 1
            pos = yy if min(x, EW - 1 - x) == d else x
            u, v = abs(pos % 8 - 4), abs(depth - 3)
            eb[yy][x] = CREAM if u + v == 3 else SAFFRON if u + v == 0 else INDIGO
        elif d == 8:
            eb[yy][x] = CREAM
field_rows = []
y = 9
while y < EH - 9:
    h = rng.randint(2, 5)
    field_rows.append(f'<rect x="9" y="{y}" width="{EW - 18}" height="{min(h, EH - 9 - y)}" fill="{shade(MADDER, rng.uniform(.95, 1.05))}"/>')
    y += h
end_border = ''.join(runs(enumerate(eb)))

tpl = (OUT / 'templates/film.tpl.html').read_text()
street_svg = street_svg.replace('__FLOOR__', floor_svg).replace('__CARPET__', carpet_svg).replace('__PANEL_D__', HERO_PANEL_D)
film = (tpl.replace('<!--CARPET_DEF-->', carpet_def).replace('<!--STREET-->', street_svg).replace('__PANEL_D__', HERO_PANEL_D)
        .replace('<!--DARK_UMBS-->', dark_umbrella('umb-black', ('#1c1c1f', '#2a2a2e')) + dark_umbrella('umb-grey', ('#3a3d42', '#2f3236'))
                 + '<symbol id="umb-shadow" overflow="visible"><circle cx=".16" cy=".21" r="1.16" fill="url(#shadow-soft)"/></symbol>')
        .replace('__BUTA_D__', BUTA_D)
        .replace('__BCX__', f'{BCX:.3f}').replace('__BCY__', f'{BCY:.3f}'))
(OUT / 'compositions/film.html').write_text(film)

etpl = (OUT / 'templates/endcard.tpl.html').read_text()
(OUT / 'compositions/endcard.html').write_text(
    etpl.replace('<!--FIELD-->', ''.join(field_rows)).replace('<!--BORDER-->', end_border)
        .replace('__BUTA_D__', BUTA_D).replace('__BCX__', f'{BCX:.3f}').replace('__BCY__', f'{BCY:.3f}'))
print('units/knot', round(U, 3), 'walkers', len(walkers), 'carpet rects', len(carpet_rects))
