#!/usr/bin/env python3
"""Şir (Leo) print files for the same 6-panel mini umbrella (92 cm).

Reuses the geometry/export helpers from design.py with a cinnamon/amber/gold palette.
Concept: the Sun (Leo's ruler) — tone-on-tone rays from the apex form one sunburst
across the open canopy; the hero panel carries a frontal lion head in a flaming sun
medallion; the hem has a band of 8-petal star flowers above the gold rhombus border.
Outputs in print/shir/: panel-shir.png (x2), panel-fon.png (x4), panel-guide.png,
canopy-6.png, mockup.jpg.  Run: /usr/bin/python3 burc_shir.py
"""
import math
import random

from PIL import Image

import design as D
from design import BASE, HEIGHT, pts, circle, ell, line, rot, bez, swirl, leaf, buta

BG, BG_D, BG_T = (92, 38, 18), (58, 22, 10), (108, 48, 22)
AMBER, ORANGE, MANE_D = (196, 110, 34), (226, 142, 46), (150, 72, 22)
GOLD, GOLD_L, CREAM = D.GOLD, D.GOLD_L, (246, 228, 186)
D.BURG, D.BURG_D = BG, BG_D          # canvas / border / canopy pick these up
OUT = D.OUT / 'shir'
APEX = (BASE / 2, 0.0)


# ---------------------------------------------------------------- motifs
def rays(d, n=36):
    """Tone-on-tone wedges fanning out of the apex: one big sunburst when the canopy is open."""
    for k in range(n):
        if k % 2:
            continue
        a0 = math.radians(90 - 40 + k * 80 / n)
        a1 = math.radians(90 - 40 + (k + 1) * 80 / n)
        L = 900
        d.polygon(pts([APEX, (APEX[0] + L * math.cos(a0), L * math.sin(a0)),
                       (APEX[0] + L * math.cos(a1), L * math.sin(a1))]), fill=BG_T)


def rosette(d, x, y, r, petal=GOLD, centre=BG_D, dot=GOLD_L):
    """8-petal star flower (like the carpet-border flowers)."""
    for k in range(8):
        leaf(d, x, y, r, k * 45 + 22.5, petal)
    circle(d, x, y, r * .34, fill=centre)
    circle(d, x, y, r * .16, fill=dot)


def flame(d, cx, cy, r0, r1, ang, half, fill, curl=.18):
    """A pointed, slightly curling flame/mane lock from radius r0 to r1 at angle ang (deg)."""
    a = math.radians(ang)
    def at(r, da):
        return (cx + r * math.cos(a + da), cy + r * math.sin(a + da))
    hw = math.radians(half)
    b1, b2 = at(r0, -hw), at(r0, hw)
    tip = at(r1, curl)
    left = bez(b1, at((r0 + r1) / 2, -hw * .9), tip)
    right = bez(tip, at((r0 + r1) / 2, hw * 1.2), b2)
    d.polygon(pts(left + right[1:]), fill=fill)


def crown(d, cx, cy, w):
    h = w * .55
    seq = [(cx - w / 2, cy + h / 2)]
    for k in range(5):
        x = cx - w / 2 + k * w / 4
        seq += [(x, cy - h / 2 if k % 2 == 0 else cy - h * .05)]
    seq += [(cx + w / 2, cy + h / 2)]
    d.polygon(pts(seq), fill=GOLD)
    d.rectangle((*D.P(cx - w / 2, cy + h / 2 - 2), *D.P(cx + w / 2, cy + h / 2 + 3)), fill=GOLD)
    for k in range(0, 5, 2):
        circle(d, cx - w / 2 + k * w / 4, cy - h / 2 - 1.5, 2.6, fill=GOLD_L)
    circle(d, cx, cy + h * .2, 2.4, fill=BG_D)


def lion_head(d, cx, cy, R):
    """Frontal stylised lion inside a medallion of radius R."""
    M = R  # mane radius
    # mane: three rings of locks, dark -> amber -> orange
    for ring, (r0, r1, n, half, col) in enumerate([(R * .48, R * .98, 22, 9, MANE_D),
                                                    (R * .44, R * .86, 22, 8, AMBER),
                                                    (R * .42, R * .72, 22, 7, ORANGE)]):
        off = 360 / n / 2 * ring
        for k in range(n):
            flame(d, cx, cy, r0, r1, k * 360 / n + off, half, col, curl=.16)
    R = M * 1.2   # face features drawn a little larger than the mane proportions
    # ears
    for s in (-1, 1):
        circle(d, cx + s * R * .33, cy - R * .36, R * .13, fill=AMBER)
        circle(d, cx + s * R * .33, cy - R * .36, R * .07, fill=MANE_D)
    # face
    face = bez((cx - R * .38, cy - R * .18), (cx, cy - R * .62), (cx + R * .38, cy - R * .18)) + \
        bez((cx + R * .38, cy - R * .18), (cx + R * .36, cy + R * .5), (cx, cy + R * .52))[1:] + \
        bez((cx, cy + R * .52), (cx - R * .36, cy + R * .5), (cx - R * .38, cy - R * .18))[1:]
    d.polygon(pts(face), fill=GOLD)
    line(d, face, MANE_D, 1.4)
    # forehead diamond + brow lines
    d.polygon(pts([(cx, cy - R * .36), (cx + 5, cy - R * .26), (cx, cy - R * .16), (cx - 5, cy - R * .26)]),
              fill=ORANGE)
    for s in (-1, 1):
        line(d, bez((cx + s * R * .06, cy - R * .14), (cx + s * R * .16, cy - R * .2), (cx + s * R * .28, cy - R * .12)),
             MANE_D, 1.6)
        # almond eye
        ex, ey = cx + s * R * .17, cy - R * .05
        eye = bez((ex - 7, ey), (ex, ey - 6), (ex + 7, ey)) + bez((ex + 7, ey), (ex, ey + 5), (ex - 7, ey))[1:]
        d.polygon(pts(eye), fill=CREAM)
        circle(d, ex, ey, 2.8, fill=BG_D)
        line(d, eye[:len(eye) // 2 + 1], MANE_D, 1.2)
    # nose bridge + nose
    d.polygon(pts([(cx - 5, cy - R * .02), (cx + 5, cy - R * .02), (cx + 8, cy + R * .16), (cx - 8, cy + R * .16)]),
              fill=(232, 192, 112))
    d.polygon(pts(bez((cx - 10, cy + R * .15), (cx, cy + R * .13), (cx + 10, cy + R * .15)) + [(cx, cy + R * .26)]),
              fill=BG_D)
    # muzzle
    for s in (-1, 1):
        circle(d, cx + s * 8, cy + R * .3, 9, fill=CREAM)
        for k in range(3):
            circle(d, cx + s * (5 + k * 4), cy + R * (.28 + k % 2 * .04), 1, fill=MANE_D)
            line(d, [(cx + s * 17, cy + R * (.26 + k * .05)), (cx + s * 34, cy + R * (.22 + k * .08))], CREAM, .8)
    line(d, [(cx, cy + R * .26), (cx, cy + R * .34)], BG_D, 1.4)
    line(d, bez((cx - 9, cy + R * .4), (cx, cy + R * .45), (cx + 9, cy + R * .4)), BG_D, 1.4)
    ell(d, cx, cy + R * .46, 6, 3.4, CREAM)


def flower_band(d, y0, y1):
    """Dark strip with a row of 8-petal star flowers just above the hem border."""
    d.rectangle((*D.P(-D.BLEED, y0), *D.P(BASE + D.BLEED, y1)), fill=BG_D)
    for y in (y0 + 1.5, y1 - 1.5):
        d.rectangle((*D.P(-D.BLEED, y - .8), *D.P(BASE + D.BLEED, y + .8)), fill=AMBER)
    ym = (y0 + y1) / 2
    x, k = -D.BLEED + 6, 0
    while x < BASE + D.BLEED:
        if k % 2 == 0:
            rosette(d, x, ym, 13, petal=GOLD if k % 4 == 0 else ORANGE)
        else:
            leaf(d, x - 7, ym, 14, 0, AMBER)
        x += 17
        k += 1


def scatter_dots(d, rnd, n, y_lo, y_hi, margin):
    for _ in range(n):
        y = rnd.uniform(y_lo, y_hi)
        half = BASE / 2 * y / HEIGHT - margin
        if half > 6:
            circle(d, BASE / 2 + rnd.uniform(-half, half), y, rnd.uniform(1.4, 2.6), fill=GOLD)


# ---------------------------------------------------------------- panels
def panel_shir():
    im, d = D.canvas()
    rays(d)
    scatter_dots(d, random.Random(5), 40, 40, 340, 24)
    cx, cy, R = BASE / 2, 236, 76
    # crown + stem of dots hanging from the apex
    crown(d, cx, 96, 34)
    for y in range(116, int(cy - R - 36), 11):
        circle(d, cx, y, 2.3, fill=GOLD)
    # flaming sun corona around the medallion
    for k in range(32):
        long = k % 2 == 0
        flame(d, cx, cy, R + 4, R + (28 if long else 18), k * 360 / 32 - 90, 4.2 if long else 3.2,
              GOLD if long else ORANGE, curl=.1)
    circle(d, cx, cy, R + 7, fill=GOLD)
    circle(d, cx, cy, R + 2, fill=BG_D)
    circle(d, cx, cy, R - 3, fill=BG)
    for k in range(40):
        a = math.radians(k * 9)
        circle(d, cx + (R - 1) * math.cos(a), cy + (R - 1) * math.sin(a), .9, fill=GOLD_L)
    lion_head(d, cx, cy + 4, R - 6)
    # flanking buta + swirls + flowers
    for s in (-1, 1):
        buta(d, cx + s * 128, cy + 78, 13, ang=s * 25, fill=GOLD, inner=BG)
        swirl(d, cx + s * 116, cy + 12, 18, 1.2, 0 if s > 0 else 180, -s, 2.6)
        leaf(d, cx + s * 112, cy - 30, 16, -60 if s > 0 else 240)
        rosette(d, cx + s * 62, cy + R + 22, 8, petal=ORANGE)
    flower_band(d, 360, 400)
    D.border(d)
    return D.finish(im)


def panel_fon():
    im, d = D.canvas()
    rays(d)
    scatter_dots(d, random.Random(9), 46, 40, 350, 22)
    cx = BASE / 2
    # small sun
    cy = 150
    for k in range(16):
        flame(d, cx, cy, 15, 30 if k % 2 == 0 else 23, k * 22.5, 9, GOLD if k % 2 == 0 else ORANGE, curl=.1)
    circle(d, cx, cy, 16, fill=GOLD)
    circle(d, cx, cy, 11, fill=BG_D)
    circle(d, cx, cy, 5, fill=GOLD_L)
    # mirrored pair of buta with a rosette between
    for s in (-1, 1):
        buta(d, cx + s * 62, 262, 16, ang=s * 20, fill=GOLD, inner=BG)
        leaf(d, cx + s * 30, 300, 15, 90 - s * 40, AMBER)
    rosette(d, cx, 250, 13)
    for s in (-1, 1):
        rosette(d, cx + s * 120, 322, 8, petal=ORANGE)
    flower_band(d, 360, 400)
    D.border(d)
    return D.finish(im)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    hero, fon = panel_shir(), panel_fon()
    hero.save(OUT / 'panel-shir.png', dpi=(D.DPI, D.DPI))
    fon.save(OUT / 'panel-fon.png', dpi=(D.DPI, D.DPI))
    D.guide(hero).save(OUT / 'panel-guide.png', dpi=(D.DPI, D.DPI))
    can = D.canopy(hero, fon)
    can.convert('RGB').save(OUT / 'canopy-6.png', dpi=(D.DPI, D.DPI))
    can.convert('RGB').resize((1200, 1200), Image.Resampling.LANCZOS).save(OUT / 'mockup.jpg', quality=92)
    print('ok', hero.size)
