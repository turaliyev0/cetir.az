#!/usr/bin/env python3
""""Kəlağayı" — light buta design for the same 6-panel mini umbrella (92 cm).

Ivory ground like a silk kəlağayı, a tone-on-tone field of tiny buta, one large classic buta on
each hero panel and a lattice of coloured buta on the background panels, all above a
crimson/teal kəlağayı border.  Outputs in print/buta-aciq/: panel-buta.png (x2),
panel-fon.png (x4), panel-guide.png, canopy-6.png, mockup.jpg.
Run: /usr/bin/python3 buta_aciq.py
"""
import math

from PIL import Image, ImageDraw

import design as D
from design import BASE, HEIGHT, PXMM, P, pts, circle, leaf
from butalib import buta_image

IVORY, IVORY_D, IVORY_T = (248, 242, 229), (234, 221, 196), (240, 230, 210)
CRIMSON, CRIMSON_D = (162, 28, 46), (118, 18, 34)
TEAL, TEAL_D = (22, 104, 110), (14, 72, 78)
GOLD, GOLD_L = (204, 158, 70), (232, 200, 130)
D.BURG, D.BURG_D, D.GOLD = IVORY, CRIMSON_D, GOLD
OUT = D.OUT / 'buta-aciq'

PAL_A = dict(outer=CRIMSON, gold=GOLD, field=IVORY, inner=TEAL, inner_rim=CRIMSON, dot=GOLD, flower=GOLD)
PAL_B = dict(outer=TEAL, gold=GOLD, field=IVORY, inner=CRIMSON, inner_rim=TEAL, dot=GOLD, flower=GOLD)
PAL_TONE = dict(outer=IVORY_D, gold=IVORY, field=IVORY_T, inner=IVORY_D, inner_rim=IVORY_D, dot=IVORY_D,
                flower=IVORY_D)
PAL_BORDER = dict(outer=GOLD, gold=CRIMSON, field=GOLD_L, inner=CRIMSON, inner_rim=GOLD, dot=CRIMSON,
                  flower=CRIMSON)


def place(im, b, cx, cy, mirror=False, ang=0):
    """Paste a buta image centred (bbox centre) at mm (cx, cy)."""
    if mirror:
        b = b.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if ang:
        b = b.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
    x, y = P(cx, cy)
    im.paste(b, (int(x - b.width / 2), int(y - b.height / 2)), b)


def mm(v):
    return int(v * PXMM)


def tone_field(im):
    """Kəlağayı ground: staggered rows of tiny tone-on-tone buta, mirrored row by row."""
    small = buta_image(mm(24), PAL_TONE, inner=False)
    sx, sy = 30.0, 34.0
    for j in range(-1, 16):
        for i in range(-2, 18):
            x = i * sx - D.BLEED + (sx / 2 if j % 2 else 0)
            y = j * sy - D.BLEED + 8
            place(im, small, x, y, mirror=bool(j % 2))


def flower(d, x, y, r, petal, centre, dot):
    for k in range(8):
        leaf(d, x, y, r, k * 45 + 22.5, petal)
    circle(d, x, y, r * .36, fill=centre)
    circle(d, x, y, r * .16, fill=dot)


def kelagayi_border(im):
    """Hem: gold scallops, crimson band with a row of gold buta, teal hem strip with rhombi."""
    d = ImageDraw.Draw(im)
    y0, y1, y2 = 366.0, 410.0, HEIGHT + D.BLEED
    x = -D.BLEED
    while x < BASE + D.BLEED:                      # scallops hanging above the band
        d.pieslice((*P(x, y0 - 6), *P(x + 12, y0 + 6)), 180, 360, fill=GOLD)
        x += 13
    d.rectangle((*P(-D.BLEED, y0), *P(BASE + D.BLEED, y1)), fill=CRIMSON)
    d.rectangle((*P(-D.BLEED, y1), *P(BASE + D.BLEED, y2)), fill=TEAL_D)
    for y in (y0 + 2.5, y1 - 2.5, y1 + 2):
        d.rectangle((*P(-D.BLEED, y - 1), *P(BASE + D.BLEED, y + 1)), fill=GOLD)
    b = buta_image(mm(32), PAL_BORDER, inner=False)
    x, k = -D.BLEED + 4, 0
    while x < BASE + D.BLEED + 20:
        place(im, b, x, (y0 + y1) / 2, mirror=bool(k % 2))
        x += 26
        k += 1
    d = ImageDraw.Draw(im)
    ym = (y1 + HEIGHT) / 2 + 1
    x, k = -D.BLEED + 4, 0
    while x < BASE + D.BLEED:
        if k % 2 == 0:
            d.polygon(pts([(x, ym), (x + 7, ym - 8), (x + 14, ym), (x + 7, ym + 8)]), fill=GOLD)
            circle(d, x + 7, ym, 2.2, fill=CRIMSON)
        else:
            circle(d, x + 7, ym, 2.2, fill=IVORY)
        x += 14
        k += 1


# ---------------------------------------------------------------- panels
def panel_buta():
    im, d = D.canvas()
    tone_field(im)
    d = ImageDraw.Draw(im)
    cx = BASE / 2
    # calm oval behind the hero buta so it reads clearly over the pattern
    d.ellipse((*P(cx - 100, 120), *P(cx + 100, 356)), fill=IVORY)
    for k in range(60):                            # ring of gold dots round the oval
        a = math.radians(k * 6)
        circle(d, cx + 104 * math.cos(a), 238 + 122 * math.sin(a), 1.8 if k % 2 else 2.6, fill=GOLD)
    # hanging stem from the apex with three flowers
    for y in range(64, 104, 9):
        circle(d, cx, y, 1.8, fill=CRIMSON)
    flower(d, cx, 56, 8, CRIMSON, GOLD, IVORY)
    flower(d, cx, 84, 6, TEAL, GOLD, IVORY)
    flower(d, cx, 106, 5, CRIMSON, GOLD, IVORY)
    big = buta_image(mm(250), PAL_A)
    place(im, big, cx - 2, 240)
    d = ImageDraw.Draw(im)
    for s in (-1, 1):                              # side flowers at the foot of the oval
        flower(d, cx + s * 92, 340, 8, TEAL, GOLD, IVORY)
        flower(d, cx + s * 116, 306, 6, CRIMSON, GOLD, IVORY)
    kelagayi_border(im)
    return D.finish(im)


def panel_fon():
    im, d = D.canvas()
    tone_field(im)
    a, b = buta_image(mm(66), PAL_A), buta_image(mm(66), PAL_B)
    rows = [(122, [0]), (208, [-1, 1]), (298, [-2, 0, 2])]
    for j, (y, cols) in enumerate(rows):
        for c in cols:
            pal_b = a if (c + j) % 2 == 0 else b
            place(im, pal_b, BASE / 2 + c * 58, y, mirror=c < 0)
    d = ImageDraw.Draw(im)
    for x, y in ((BASE / 2, 250), (BASE / 2 - 58, 160), (BASE / 2 + 58, 160), (BASE / 2 - 116, 250), (BASE / 2 + 116, 250)):
        flower(d, x, y, 7, TEAL if y == 250 else CRIMSON, GOLD, IVORY)
    kelagayi_border(im)
    return D.finish(im)


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    hero, fon = panel_buta(), panel_fon()
    hero.save(OUT / 'panel-buta.png', dpi=(D.DPI, D.DPI))
    fon.save(OUT / 'panel-fon.png', dpi=(D.DPI, D.DPI))
    D.guide(hero).save(OUT / 'panel-guide.png', dpi=(D.DPI, D.DPI))
    can = D.canopy(hero, fon, with_bg=False)
    bg = Image.new('RGBA', can.size, (60, 52, 48, 255))       # dark backdrop so the light canopy reads
    bg.alpha_composite(can)
    bg.convert('RGB').save(OUT / 'canopy-6.png', dpi=(D.DPI, D.DPI))
    bg.convert('RGB').resize((1200, 1200), Image.Resampling.LANCZOS).save(OUT / 'mockup.jpg', quality=92)
    print('ok', hero.size)
