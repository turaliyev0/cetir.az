#!/usr/bin/env python3
"""Print files for a 6-panel mini (six-fold) umbrella, open span 92 cm.

Panel geometry (flat, per panel): base chord 46 cm, height ~44.4 cm (rib ~50 cm).
Outputs in print/ (150 dpi, 1.5 cm bleed on every side, sRGB):
  panel-nar.png    hero panel: cut-open pomegranate + gold arabesque + buta
  panel-fon.png    background panel: gold buta pattern
  panel-guide.png  hero panel with cut line, bleed and safe zone drawn + dimensions
  canopy-6.png     all 6 panels laid out around the centre (nar, fon, fon, nar, fon, fon)
  mockup.jpg       top-view preview of the open umbrella
Run: /usr/bin/python3 design.py
"""
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / 'print'
DPI = 150
SS = 2                                   # supersampling
PXMM = DPI / 25.4 * SS                   # px per mm while drawing
BASE, HEIGHT, BLEED, SAFE = 460.0, 444.0, 15.0, 30.0   # mm
CW, CH = BASE + 2 * BLEED, HEIGHT + 2 * BLEED
BURG, BURG_D, GOLD, GOLD_L = (150, 26, 46), (112, 16, 32), (214, 172, 92), (240, 210, 140)
CRIMSON, SEED_HI, PITH = (196, 34, 53), (255, 140, 150), (243, 226, 192)
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'


def shade(c, k):
    return tuple(int(v * k) for v in c)


def P(x, y):
    """mm (panel coords, origin = apex-row left of trim box) -> canvas px."""
    return ((x + BLEED) * PXMM, (y + BLEED) * PXMM)


def pts(seq):
    return [P(x, y) for x, y in seq]


def apex_tri(inset=0.0):
    """Trim triangle (inset > 0 gives the safe zone)."""
    h, b = HEIGHT, BASE
    side = math.hypot(b / 2, h)
    # inset an isosceles triangle by distance d (approx. via incentre scaling)
    r_in = (b * h / 2) / ((2 * side + b) / 2)
    k = (r_in - inset) / r_in
    cx, cy = b / 2, h - r_in
    tri = [(b / 2, 0), (0, h), (b, h)]
    return [(cx + (x - cx) * k, cy + (y - cy) * k) for x, y in tri]


def circle(d, x, y, r, fill=None, outline=None, w=0):
    (a, b), (c, e) = P(x - r, y - r), P(x + r, y + r)
    d.ellipse((a, b, c, e), fill=fill, outline=outline, width=int(w * PXMM) if w else 0)


def ell(d, x, y, rx, ry, fill, outline=None, w=0):
    (a, b), (c, e) = P(x - rx, y - ry), P(x + rx, y + ry)
    d.ellipse((a, b, c, e), fill=fill, outline=outline, width=int(w * PXMM) if w else 0)


def line(d, seq, fill, w):
    d.line(pts(seq), fill=fill, width=max(1, int(w * PXMM)), joint='curve')
    for x, y in (seq[0], seq[-1]):
        circle(d, x, y, w / 2, fill=fill)


def rot(seq, ang, ox, oy):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in seq]


def bez(p0, p1, p2, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in (i / n for i in range(n + 1))]


# ---------------------------------------------------------------- motifs
def buta(d, cx, cy, s, ang=0.0, fill=GOLD, inner=BURG, detail=True):
    """Paisley (buta): round body with a curling tail, rotated by ang degrees."""
    body = [(cx + s * math.cos(math.radians(a)), cy + s * math.sin(math.radians(a))) for a in range(-40, 200, 8)]
    start, end = body[-1], body[0]
    tip = (cx + s * 1.05, cy - s * 2.1)
    tail = bez(start, (cx - s * 1.0, cy - s * 1.6), tip)[1:] + bez(tip, (cx + s * 1.25, cy - s * 0.9), end)[1:-1]
    outline = rot(body + tail, ang, cx, cy)
    d.polygon(pts(outline), fill=fill)
    if detail:
        k = .62
        inner_pts = [(cx + (x - cx) * k, cy + (y - cy) * k + s * .12) for x, y in body + tail]
        d.polygon(pts(rot(inner_pts, ang, cx, cy)), fill=inner)
        circle(d, *rot([(cx, cy + s * .1)], ang, cx, cy)[0], s * .28, fill=fill)


def leaf(d, x, y, l, ang, fill=GOLD):
    seq = bez((x, y), (x + l * .5, y - l * .35), (x + l, y)) + bez((x + l, y), (x + l * .5, y + l * .35), (x, y))[1:]
    d.polygon(pts(rot(seq, ang, x, y)), fill=fill)


def swirl(d, cx, cy, r, turns, start, direction, w, fill=GOLD):
    seq = []
    for i in range(80):
        t = i / 79
        a = math.radians(start + direction * 360 * turns * t)
        rr = r * (1 - .75 * t)
        seq.append((cx + rr * math.cos(a), cy + rr * math.sin(a)))
    line(d, seq, fill, w)
    return seq


def pomegranate(d, cx, cy, r):
    """Cut-open pomegranate: crown, gold rim, 6 seed chambers with neat rows, medallion ring."""
    # medallion ring of gold dots + petals
    for k in range(40):
        a = math.radians(k * 9)
        circle(d, cx + (r + 30) * math.cos(a), cy + (r + 30) * math.sin(a), 2.4 if k % 2 else 3.4, fill=GOLD)
    for k in range(8):
        a = math.radians(k * 45 + 22.5)
        x, y = cx + (r + 44) * math.cos(a), cy + (r + 44) * math.sin(a)
        leaf(d, x, y, 14, k * 45 + 22.5, GOLD)
    # crown (calyx)
    crown = [(cx - r * .34, cy - r * .9)]
    for k in range(7):
        t = k / 6
        x = cx + (t - .5) * r * .9
        y = cy - r * (1.42 if k % 2 == 0 else 1.12)
        crown.append((x, y))
    crown.append((cx + r * .34, cy - r * .9))
    d.polygon(pts(crown), fill=GOLD, outline=BURG_D, width=int(1.4 * PXMM))
    circle(d, cx, cy, r + 8, fill=GOLD)
    circle(d, cx, cy, r + 1, fill=CRIMSON)
    circle(d, cx, cy, r - 8, fill=PITH)
    # six chambers densely filled with hex-packed seeds (kept off the membranes)
    n = 6
    sp = 9.6
    R_in = r - 13
    rows = int(2 * R_in / (sp * .866)) + 2
    for j in range(-rows, rows + 1):
        y = cy + j * sp * .866
        for i in range(-rows, rows + 1):
            x = cx + i * sp + (sp / 2 if j % 2 else 0)
            dx, dy = x - cx, y - cy
            dist = math.hypot(dx, dy)
            if dist > R_in or dist < 13:
                continue
            ang = math.degrees(math.atan2(dy, dx)) % 60
            gap = min(ang, 60 - ang) * math.pi / 180 * dist      # distance to nearest membrane
            if gap < 4.2:
                continue
            sr = 4.3 + .9 * dist / R_in
            a = math.atan2(dy, dx)
            seed = [(x + sr * 1.15 * math.cos(t), y + sr * .92 * math.sin(t)) for t in [k / 14 * 2 * math.pi for k in range(14)]]
            d.polygon(pts(rot(seed, math.degrees(a), x, y)), fill=CRIMSON, outline=(118, 12, 26), width=int(.8 * PXMM))
            ell(d, x - sr * .28, y - sr * .32, sr * .3, sr * .36, SEED_HI)
    for c in range(n):
        # membrane between chambers
        am = math.radians(c * 360 / n)
        line(d, [(cx + 10 * math.cos(am), cy + 10 * math.sin(am)),
                 (cx + (r - 10) * math.cos(am), cy + (r - 10) * math.sin(am))], PITH, 3)
    circle(d, cx, cy, 11, fill=PITH)
    for k in range(6):
        a = math.radians(k * 60)
        ell(d, cx + 6 * math.cos(a), cy + 6 * math.sin(a), 2.6, 2.6, GOLD)
    circle(d, cx, cy, r + 8, outline=BURG_D, w=1.2)


def lattice(d, gold_motifs):
    """Carpet-like diamond lattice over the whole canvas (incl. bleed)."""
    step = 46.0
    tone = (128, 20, 38)
    for k in range(-20, 30):
        x0 = k * step
        line(d, [(x0 - BLEED, -BLEED), (x0 - BLEED + CH, CH - BLEED)], tone, 1.4)
        line(d, [(x0 - BLEED, -BLEED), (x0 - BLEED - CH, CH - BLEED)], tone, 1.4)
    for i in range(-2, 16):
        for j in range(-2, 16):
            x = i * step - BLEED + (step / 2 if j % 2 else 0)
            y = j * step / 2 - BLEED + step / 2
            if gold_motifs:
                circle(d, x, y - step / 2, 2.2, fill=GOLD)
                buta(d, x, y + 4, 7.5, ang=-15 if j % 2 else 15, fill=GOLD, inner=BURG)
            else:
                buta(d, x, y + 4, 8, ang=-15 if j % 2 else 15, fill=tone, inner=BURG, detail=False)


def border(d):
    """Gold ornamental band along the hem (straight base of the panel)."""
    y0, y1 = HEIGHT - 42, HEIGHT + BLEED
    d.rectangle((*P(-BLEED, y0), *P(BASE + BLEED, y1)), fill=BURG_D)
    for y in (y0 + 3, HEIGHT - 6):
        d.rectangle((*P(-BLEED, y - 1.3), *P(BASE + BLEED, y + 1.3)), fill=GOLD)
    step = 23.0
    x = -BLEED + 4
    ym = (y0 + 3 + HEIGHT - 6) / 2
    i = 0
    while x < BASE + BLEED:
        if i % 2 == 0:  # rhombus
            d.polygon(pts([(x, ym), (x + 8, ym - 10), (x + 16, ym), (x + 8, ym + 10)]), fill=GOLD)
            circle(d, x + 8, ym, 2.6, fill=BURG_D)
        else:           # three dots
            for dy in (-8, 0, 8):
                circle(d, x + 8, ym + dy, 2, fill=GOLD_L)
        x += step / 2 + 8
        i += 1
    # little scallops above the band
    x = -BLEED
    while x < BASE + BLEED:
        d.pieslice((*P(x, y0 - 6), *P(x + 12, y0 + 6)), 180, 360, fill=GOLD)
        x += 14


def canvas():
    im = Image.new('RGB', (round(CW * PXMM), round(CH * PXMM)), BURG)
    return im, ImageDraw.Draw(im)


def finish(im):
    out = im.resize((im.width // SS, im.height // SS), Image.Resampling.LANCZOS)
    return out


# ---------------------------------------------------------------- panels
def panel_nar():
    im, d = canvas()
    lattice(d, gold_motifs=False)
    cx, cy, r = BASE / 2, 272, 80
    # calm field behind the medallion so the fruit reads clearly
    circle(d, cx, cy, r + 58, fill=BURG)
    for side in (-1, 1):
        # big S-curves from under the fruit, curling up into spirals
        c1 = bez((cx + side * 30, cy + r + 40), (cx + side * 150, cy + r + 60), (cx + side * 150, cy + 10))
        line(d, c1, GOLD, 3.4)
        swirl(d, cx + side * 132, cy - 6, 20, 1.2, 0 if side > 0 else 180, -side, 3)
        for t, ln, ang in ((.35, 20, -40), (.6, 18, -70), (.82, 16, -100)):
            x, y = c1[int(t * (len(c1) - 1))]
            leaf(d, x, y, ln, ang if side > 0 else 180 - ang)
        buta(d, cx + side * 165, cy + 88, 12, ang=side * 30)
    # straight stem with paired leaves rising toward the apex, ending in a small buta
    top = cy - r - 150
    line(d, [(cx, cy - r - 58), (cx, top + 16)], GOLD, 2.4)
    for k, y in enumerate([cy - r - 74, cy - r - 100, cy - r - 126]):
        leaf(d, cx, y, 18 - k * 2, -32)
        leaf(d, cx, y, 18 - k * 2, 212)
    buta(d, cx, top + 6, 9, ang=0)
    pomegranate(d, cx, cy, r)
    border(d)
    return finish(im)


def panel_fon():
    im, d = canvas()
    lattice(d, gold_motifs=True)
    cx, cy = BASE / 2, 250
    circle(d, cx, cy, 40, fill=BURG)
    circle(d, cx, cy, 30, fill=GOLD)
    circle(d, cx, cy, 23, fill=BURG)
    for k in range(8):
        a = math.radians(k * 45)
        ell(d, cx + 12 * math.cos(a), cy + 12 * math.sin(a), 5, 5, GOLD)
    circle(d, cx, cy, 5, fill=GOLD_L)
    border(d)
    return finish(im)


def guide(img):
    im = img.copy().convert('RGB')
    d = ImageDraw.Draw(im)
    k = 1 / SS

    def Q(x, y):
        a, b = P(x, y)
        return (a * k, b * k)
    trim = apex_tri(0)
    safe = apex_tri(SAFE)
    d.line([Q(*p) for p in trim + trim[:1]], fill=(0, 200, 255), width=4)
    for a, b in zip(safe, safe[1:] + safe[:1]):
        (x0, y0), (x1, y1) = Q(*a), Q(*b)
        n = int(math.hypot(x1 - x0, y1 - y0) // 18)
        for i in range(0, n, 2):
            d.line((x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n,
                    x0 + (x1 - x0) * (i + 1) / n, y0 + (y1 - y0) * (i + 1) / n), fill=(120, 255, 140), width=3)
    f = ImageFont.truetype(SANS, 34, index=10)
    d.text(Q(BASE / 2, HEIGHT + 4), 'aşağı kənar (ətək) 46 sm', font=f, fill=(255, 255, 255), anchor='mt')
    d.text(Q(BASE - 40, HEIGHT / 2 - 40), 'hündürlük\n~44 sm', font=f, fill=(255, 255, 255), anchor='mm')
    d.text(Q(8, 6), 'mavi: kəsim xətti   yaşıl: təhlükəsiz zona (3 sm)   xarici: 1.5 sm bleed',
           font=ImageFont.truetype(SANS, 26, index=10), fill=(255, 255, 255))
    return im


def mask_triangle(img):
    m = Image.new('L', img.size, 0)
    tri = [(x * PXMM / SS, y * PXMM / SS) for x, y in [(BLEED + p[0], BLEED + p[1]) for p in apex_tri(0)]]
    ImageDraw.Draw(m).polygon(tri, fill=255)
    out = img.convert('RGBA')
    out.putalpha(m)
    return out.crop(m.getbbox())


def canopy(nar, fon, size=2400, with_bg=True):
    """Six panels around the centre, apex in the middle (top-view layout)."""
    tn, tf = mask_triangle(nar), mask_triangle(fon)
    h = size / 2 * .97
    w = int(2 * h * math.tan(math.radians(30))) + 2      # 60 degree wedge
    tn = tn.resize((w, int(h)), Image.Resampling.LANCZOS)
    tf = tf.resize((w, int(h)), Image.Resampling.LANCZOS)
    im = Image.new('RGBA', (size, size), (245, 239, 227, 255) if with_bg else (0, 0, 0, 0))
    order = [tn, tf, tf, tn, tf, tf]
    for i, t in enumerate(order):
        layer = Image.new('RGBA', (size, size), (0, 0, 0, 0))
        layer.paste(t, (size // 2 - t.width // 2, size // 2), t)
        im.alpha_composite(layer.rotate(-60 * i + 180, resample=Image.Resampling.BICUBIC, center=(size / 2, size / 2)))
    d = ImageDraw.Draw(im)
    for i in range(6):
        a = math.radians(60 * i + 90 + 30)
        ex, ey = size / 2 + h / math.cos(math.radians(30)) * math.cos(a), size / 2 + h / math.cos(math.radians(30)) * math.sin(a)
        d.line((size / 2, size / 2, ex, ey), fill=shade(BURG_D, .8), width=5)
        d.ellipse((ex - 10, ey - 10, ex + 10, ey + 10), fill=GOLD)
    d = ImageDraw.Draw(im)
    d.ellipse((size / 2 - 22, size / 2 - 22, size / 2 + 22, size / 2 + 22), fill=GOLD, outline=BURG_D, width=4)
    return im


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    nar, fon = panel_nar(), panel_fon()
    nar.save(OUT / 'panel-nar.png', dpi=(DPI, DPI))
    fon.save(OUT / 'panel-fon.png', dpi=(DPI, DPI))
    guide(nar).save(OUT / 'panel-guide.png', dpi=(DPI, DPI))
    can = canopy(nar, fon)
    can.convert('RGB').save(OUT / 'canopy-6.png', dpi=(DPI, DPI))
    can.convert('RGB').resize((1200, 1200), Image.Resampling.LANCZOS).save(OUT / 'mockup.jpg', quality=92)
    print('panel px', nar.size, 'at', DPI, 'dpi =', round(nar.width / DPI * 2.54, 1), 'x',
          round(nar.height / DPI * 2.54, 1), 'cm')
