#!/usr/bin/env python3
"""Balıqlar (Pisces) print files for the same 6-panel mini umbrella (92 cm).

Reuses the geometry/export helpers from design.py with a navy/teal/gold palette.
Outputs in print/baliqlar/: panel-baliq.png (x2), panel-fon.png (x4), panel-guide.png,
canopy-6.png, mockup.jpg.  Run: /usr/bin/python3 burc_baliqlar.py
"""
import math
import random

from PIL import Image, ImageDraw

import design as D
from design import BASE, HEIGHT, PXMM, P, pts, circle, ell, line, rot, bez, swirl, leaf

NAVY, NAVY_D, NAVY_T = (26, 44, 82), (16, 28, 54), (34, 58, 102)
WAVE, WAVE_L, TEAL = (40, 96, 138), (122, 182, 204), (62, 140, 164)
GOLD, GOLD_L, CREAM = D.GOLD, D.GOLD_L, (242, 232, 206)
D.BURG, D.BURG_D = NAVY, NAVY_D          # canvas / border / canopy pick these up
OUT = D.OUT / 'baliqlar'


def star(d, x, y, s, fill=GOLD):
    d.polygon(pts([(x, y - s), (x + s * .28, y - s * .28), (x + s, y), (x + s * .28, y + s * .28),
                   (x, y + s), (x - s * .28, y + s * .28), (x - s, y), (x - s * .28, y - s * .28)]), fill=fill)


# ---------------------------------------------------------------- fish
def fish_layer(L, body, belly, fin=GOLD):
    """A fish facing +x drawn on its own RGBA layer (L = length in mm)."""
    Wm, Hm = 1.45 * L, 1.0 * L
    im = Image.new('RGBA', (int(Wm * PXMM), int(Hm * PXMM)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    ox, oy = .72 * L, .5 * L
    Q = lambda seq: [((x + ox) * PXMM, (y + oy) * PXMM) for x, y in seq]
    N, T = (.5 * L, 0), (-.36 * L, 0)
    top = bez(N, (.06 * L, -.44 * L), T)
    bot = bez(T, (.02 * L, .38 * L), N)
    shape = top + bot[1:]
    # tail and fins first (behind the body)
    tail = [T, (-.66 * L, -.3 * L), (-.55 * L, 0), (-.66 * L, .3 * L)]
    d.polygon(Q(tail), fill=fin)
    for k in range(4):
        yy = (-.2 + k * .13) * L
        d.line(Q([(-.4 * L, yy * .3), (-.6 * L, yy)]), fill=D.shade(fin, .75), width=int(1.4 * PXMM))
    d.polygon(Q([(.02 * L, -.27 * L), (-.2 * L, -.43 * L), (.16 * L, -.29 * L)]), fill=fin)
    d.polygon(Q([(-.05 * L, .26 * L), (-.2 * L, .38 * L), (.08 * L, .28 * L)]), fill=fin)
    d.polygon(Q(shape), fill=body)
    d.polygon(Q(bez((.42 * L, .1 * L), (.0, .38 * L), (-.3 * L, .06 * L)) + [(.1 * L, .1 * L)]), fill=belly)

    def half_h(x):
        u = (x - .07 * L) / (.43 * L)
        return .3 * L * math.sqrt(max(0, 1 - u * u))
    step = .085 * L
    xs = -.24 * L
    col = 0
    while xs < .28 * L:
        ys = -half_h(xs) + step * .6 + (step / 2 if col % 2 else 0)
        while ys < half_h(xs) - step * .5:
            r = step * .55
            d.arc(((xs - r + ox) * PXMM, (ys - r + oy) * PXMM, (xs + r + ox) * PXMM, (ys + r + oy) * PXMM),
                  90, 270, fill=GOLD_L, width=max(2, int(.9 * PXMM)))
            ys += step
        xs += step * .9
        col += 1
    d.arc(((.2 * L + ox) * PXMM, (-.2 * L + oy) * PXMM, (.36 * L + ox) * PXMM, (.2 * L + oy) * PXMM),
          100, 260, fill=fin, width=int(2 * PXMM))                     # gill
    d.line(Q(shape + shape[:1]), fill=fin, width=int(2.2 * PXMM), joint='curve')
    ex, ey = .37 * L, -.06 * L
    r1, r2 = .055 * L, .03 * L
    d.ellipse(((ex - r1 + ox) * PXMM, (ey - r1 + oy) * PXMM, (ex + r1 + ox) * PXMM, (ey + r1 + oy) * PXMM),
              fill=CREAM, outline=fin, width=int(1.2 * PXMM))
    d.ellipse(((ex - r2 + ox) * PXMM, (ey - r2 + oy) * PXMM, (ex + r2 + ox) * PXMM, (ey + r2 + oy) * PXMM),
              fill=NAVY_D)
    return im, (ox, oy)


def put_fish(im, cx, cy, L, ang, body, belly, fin=GOLD):
    lay, (ox, oy) = fish_layer(L, body, belly, fin)
    # rotate around the fish centre (0,0 in its own frame)
    big = Image.new('RGBA', (lay.width * 2, lay.height * 2), (0, 0, 0, 0))
    big.paste(lay, (int(lay.width - ox * PXMM), int(lay.height - oy * PXMM)))
    big = big.rotate(-ang, resample=Image.Resampling.BICUBIC)
    x, y = P(cx, cy)
    im.paste(big, (int(x - big.width / 2), int(y - big.height / 2)), big)


# ---------------------------------------------------------------- backdrops
def scales_pattern(d, gold_dots):
    """Overlapping wave-scale pattern (tone on tone) over the whole canvas."""
    r = 22.0
    for j in range(-1, 26):
        for i in range(-2, 16):
            x = i * 2 * r - D.BLEED + (r if j % 2 else 0)
            y = j * r * .62 - D.BLEED
            for k, rr in enumerate((r, r * .72, r * .44)):
                circle(d, x, y, rr, fill=(NAVY_T, NAVY, NAVY_T)[k])
            if gold_dots and (i + j) % 3 == 0:
                circle(d, x, y, 2.4, fill=GOLD)


def wave_band(d, y0):
    """Stylised Caspian wave crests with gold curls, filled down to the hem border."""
    d.rectangle((*P(-D.BLEED, y0 + 10), *P(BASE + D.BLEED, HEIGHT)), fill=WAVE)
    x = -D.BLEED - 10
    k = 0
    while x < BASE + D.BLEED + 30:
        r = 24 if k % 2 == 0 else 18
        cy = y0 + 10
        d.pieslice((*P(x - r, cy - r), *P(x + r, cy + r)), 180, 360, fill=WAVE)
        d.pieslice((*P(x - r * .55, cy - r * .55), *P(x + r * .55, cy + r * .55)), 180, 360, fill=NAVY)
        swirl(d, x + r * .1, cy - r * .1, r * .9, 1.0, 180, 1, 2.2, fill=GOLD)
        for t in range(3):
            line(d, [(x - r + 4 + t * 10, cy + 12 + t * 9), (x + r - 4 - t * 4, cy + 12 + t * 9)], WAVE_L, 1.6)
        x += r * 1.75
        k += 1


# ---------------------------------------------------------------- panels
def panel_baliq():
    im, d = D.canvas()
    scales_pattern(d, gold_dots=False)
    rnd = random.Random(3)
    for _ in range(22):
        y = rnd.uniform(60, 200)
        half = BASE / 2 * y / HEIGHT - 26
        if half > 10:
            star(d, BASE / 2 + rnd.uniform(-half, half), y, rnd.uniform(3, 6))
    cx, cy, R = BASE / 2, 228, 90
    # crescent + stem above the medallion
    circle(d, cx, 104, 15, fill=GOLD)
    circle(d, cx + 7, 99, 13, fill=NAVY)
    for y in range(130, int(cy - R - 34), 12):
        circle(d, cx, y, 2.4, fill=GOLD)
    # medallion
    for k in range(44):
        a = math.radians(k * 360 / 44)
        circle(d, cx + (R + 22) * math.cos(a), cy + (R + 22) * math.sin(a), 3.2 if k % 2 else 2.2, fill=GOLD)
    circle(d, cx, cy, R + 8, fill=GOLD)
    circle(d, cx, cy, R, fill=(30, 74, 120))
    for k in range(3):  # soft water rings
        circle(d, cx, cy, R - 14 - k * 22, outline=(44, 92, 140), w=2)
    for side in (-1, 1):  # swirls flanking the medallion
        swirl(d, cx + side * (R + 46), cy + 30, 22, 1.2, 0 if side > 0 else 180, -side, 3)
        leaf(d, cx + side * (R + 36), cy - 34, 18, -60 if side > 0 else 240)
    put_fish(im, cx + 6, cy - 30, 98, 196, (58, 136, 168), (150, 204, 214))
    put_fish(im, cx - 6, cy + 30, 98, 16, (34, 92, 150), (110, 170, 206))
    d = ImageDraw.Draw(im)
    for k, (bx, by) in enumerate([(cx - 44, cy - 52), (cx - 52, cy - 62), (cx + 46, cy + 54), (cx + 54, cy + 64)]):
        circle(d, bx, by, 3 + k % 2, outline=CREAM, w=1.2)
    wave_band(d, 356)
    D.border(d)
    return D.finish(im)


def panel_fon():
    im, d = D.canvas()
    scales_pattern(d, gold_dots=True)
    for x, y, ang in ((BASE / 2 - 70, 250, 10), (BASE / 2 + 70, 205, 190), (BASE / 2, 150, 200)):
        circle(d, x, y, 34, fill=NAVY)
    put_fish(im, BASE / 2 - 70, 250, 54, 10, GOLD, GOLD_L, fin=(190, 146, 66))
    put_fish(im, BASE / 2 + 70, 205, 54, 190, GOLD, GOLD_L, fin=(190, 146, 66))
    d = ImageDraw.Draw(im)
    cx, cy = BASE / 2, 150
    circle(d, cx, cy, 22, fill=GOLD)
    circle(d, cx, cy, 15, fill=NAVY)
    star(d, cx, cy, 10, fill=GOLD_L)
    wave_band(d, 356)
    D.border(d)
    return D.finish(im)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    hero, fon = panel_baliq(), panel_fon()
    hero.save(OUT / 'panel-baliq.png', dpi=(D.DPI, D.DPI))
    fon.save(OUT / 'panel-fon.png', dpi=(D.DPI, D.DPI))
    D.guide(hero).save(OUT / 'panel-guide.png', dpi=(D.DPI, D.DPI))
    can = D.canopy(hero, fon)
    can.convert('RGB').save(OUT / 'canopy-6.png', dpi=(D.DPI, D.DPI))
    can.convert('RGB').resize((1200, 1200), Image.Resampling.LANCZOS).save(OUT / 'mockup.jpg', quality=92)
    print('ok', hero.size)
