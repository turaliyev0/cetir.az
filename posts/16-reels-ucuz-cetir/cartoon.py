"""Hand-built flat cartoon drawing for "Ucuz çətirin gündəliyi".

Everything is drawn with Pillow at 2x (S) and downscaled for anti-aliasing.
Coordinates passed to these functions are in 1x (1080x1920) units.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

S = 2
W, H = 1080, 1920
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'


def sc(pts):
    return [(x * S, y * S) for x, y in pts]


def rot(pts, ang, ox, oy):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def vgrad(top, bot, h0=0, h1=H):
    t = np.clip((np.arange(H * S) / S - h0) / (h1 - h0), 0, 1)[:, None]
    col = np.array(top) * (1 - t) + np.array(bot) * t
    return Image.fromarray(np.repeat(col[:, None, :], W * S, 1).astype(np.uint8), 'RGB')


def circle(d, x, y, r, fill=None, outline=None, width=0):
    d.ellipse((S * (x - r), S * (y - r), S * (x + r), S * (y + r)), fill=fill, outline=outline,
              width=int(width * S))


def line(d, pts, fill, width):
    d.line(sc(pts), fill=fill, width=int(width * S), joint='curve')
    for p in (pts[0], pts[-1]):  # round caps
        circle(d, p[0], p[1], width / 2, fill=fill)


def heart(d, x, y, s, fill):
    circle(d, x - s * .5, y, s * .55, fill=fill)
    circle(d, x + s * .5, y, s * .55, fill=fill)
    d.polygon(sc([(x - s * 1.02, y + s * .15), (x + s * 1.02, y + s * .15), (x, y + s * 1.35)]), fill=fill)


# ---------------------------------------------------------------- umbrella
def umbrella(d, cx, cy, r, body, edge, flip=0.0, tilt=0.0, eyes='open', mouth='smile',
             nar=False, broken=False, look=(0, 0), scale_y=1.0, handle=True):
    """Cartoon umbrella character. (cx, cy) is the centre of the canopy rim."""
    h = r * .78 * (1 - 2 * flip) * scale_y
    R = lambda pts: rot(pts, tilt, cx, cy)
    n = 40
    top = [(cx - r * math.cos(math.pi * i / n), cy - h * math.sin(math.pi * i / n)) for i in range(n + 1)]
    ribs = 7
    rib_pts = [(cx - r + 2 * r * k / ribs, cy) for k in range(ribs + 1)]
    bottom = []
    sgn = 1 if h >= 0 else -1
    for k in range(ribs, 0, -1):
        x0, x1 = rib_pts[k][0], rib_pts[k - 1][0]
        for j in range(8):
            u = j / 8
            bottom.append((x0 + (x1 - x0) * u, cy - sgn * .09 * r * math.sin(math.pi * u)))
    canopy = R(top + bottom)
    tip = (cx, cy - h)
    # handle first so the canopy overlaps the shaft top
    if handle:
        L = 1.25 * r
        hook = [(cx, cy)] + [(cx, cy + L * (i / 6)) for i in range(1, 7)]
        hr = .13 * r
        hook += [(cx - hr + hr * math.cos(math.pi * i / 10), cy + L + hr * math.sin(math.pi * i / 10))
                 for i in range(11)]
        line(d, R(hook), edge, max(8, r * .045))
        line(d, R(hook), (120, 78, 40) if nar else (25, 25, 28), max(5, r * .03))
    d.polygon(sc(canopy), fill=body)
    for p in rib_pts[1:-1]:  # panel seams
        line(d, R([tip, (p[0], p[1] - sgn * .05 * r)]), tuple(max(0, c - 28) for c in body), 3)
    if nar:  # gold band along the rim + two little pomegranates
        line(d, R(bottom[::-1]), (214, 172, 92), r * .05)
        for side in (-1, 1):
            px, py = R([(cx + side * .58 * r, cy - .33 * h)])[0]
            circle(d, px, py, .14 * r, fill=(214, 172, 92))
            circle(d, px, py, .11 * r, fill=(196, 34, 52))
            for a in range(6):
                circle(d, px + .055 * r * math.cos(a), py + .055 * r * math.sin(a), .022 * r, fill=(255, 120, 130))
            d.polygon(sc([(px - .05 * r, py - .12 * r), (px, py - .2 * r), (px + .05 * r, py - .12 * r)]),
                      fill=(214, 172, 92))
    d.line(sc(canopy + [canopy[0]]), fill=edge, width=int(max(5, r * .025) * S), joint='curve')
    tx, ty = R([(cx, cy - h - sgn * .07 * r)])[0]
    circle(d, tx, ty, .04 * r, fill=(214, 172, 92) if nar else edge)
    if broken:
        rnd = random.Random(3)
        for p in rib_pts[1::2]:
            a = rnd.uniform(-1, 1)
            line(d, R([p, (p[0] + .18 * r * a, p[1] + .16 * r)]), (190, 190, 200), 4)
    # face
    fy = cy - .45 * h
    face = lambda x, y: R([(cx + x * r, fy + y * r)])[0]
    ex = .2
    if eyes == 'cool':
        for side in (-1, 1):
            x, y = face(side * ex, -.02)
            d.rounded_rectangle((S * (x - .14 * r), S * (y - .08 * r), S * (x + .14 * r), S * (y + .08 * r)),
                                radius=int(.05 * r * S), fill=(18, 18, 22))
            line(d, [(x - .08 * r, y - .04 * r), (x - .02 * r, y - .04 * r)], (120, 120, 140), 4)
        a, b = face(-.06, -.02), face(.06, -.02)
        line(d, [a, b], (18, 18, 22), 6)
    else:
        for side in (-1, 1):
            x, y = face(side * ex, 0)
            if eyes == 'open' or eyes == 'sad':
                d.ellipse((S * (x - .085 * r), S * (y - .11 * r), S * (x + .085 * r), S * (y + .11 * r)),
                          fill=(255, 255, 255), outline=(20, 20, 24), width=int(3 * S))
                circle(d, x + look[0] * .03 * r, y + look[1] * .04 * r + (.03 * r if eyes == 'sad' else 0),
                       .045 * r, fill=(20, 20, 24))
                if eyes == 'sad':  # droopy brow
                    line(d, [(x - side * .1 * r, y - .19 * r), (x + side * .08 * r, y - .13 * r)],
                         (235, 235, 240), 5)
            elif eyes == 'happy':
                pts = [(x + .08 * r * math.cos(math.pi * i / 8), y + .02 * r - .08 * r * math.sin(math.pi * i / 8))
                       for i in range(9)]
                line(d, pts, (255, 255, 255), 6)
            elif eyes == 'x':
                q = .065 * r
                line(d, [(x - q, y - q), (x + q, y + q)], (255, 255, 255), 6)
                line(d, [(x - q, y + q), (x + q, y - q)], (255, 255, 255), 6)
            elif eyes == 'closed':
                pts = [(x + .08 * r * math.cos(math.pi * i / 8), y + .07 * r * math.sin(math.pi * i / 8))
                       for i in range(9)]
                line(d, pts, (235, 235, 240), 5)
    mx, my = face(0, .17)
    mc = (255, 255, 255) if not nar else (255, 236, 200)
    if mouth == 'smile':
        line(d, [(mx + .09 * r * math.cos(math.pi * i / 8), my + .05 * r * math.sin(math.pi * i / 8))
                 for i in range(9)], mc, 5)
    elif mouth == 'grin':
        d.chord((S * (mx - .11 * r), S * (my - .07 * r), S * (mx + .11 * r), S * (my + .08 * r)),
                0, 180, fill=(255, 255, 255), outline=(60, 10, 20), width=int(3 * S))
    elif mouth == 'frown':
        line(d, [(mx + .07 * r * math.cos(math.pi * i / 8), my + .03 * r - .045 * r * math.sin(math.pi * i / 8))
                 for i in range(9)], mc, 5)
    elif mouth == 'o':
        d.ellipse((S * (mx - .04 * r), S * (my - .05 * r), S * (mx + .04 * r), S * (my + .06 * r)),
                  fill=(20, 20, 24), outline=mc, width=int(3 * S))
    elif mouth == 'flat':
        line(d, [(mx - .06 * r, my), (mx + .06 * r, my)], mc, 5)
    return face


# ---------------------------------------------------------------- backgrounds
def bg_city():
    im = vgrad((14, 20, 48), (52, 32, 74), 0, 1500)
    d = ImageDraw.Draw(im)
    circle(d, 860, 260, 60, fill=(240, 236, 210))
    rnd = random.Random(1)
    x = -20
    while x < W:
        w = rnd.randint(110, 190)
        top = rnd.randint(780, 1180)
        d.rectangle(sc([(x, top), (x + w, 1520)]), fill=(26, 22, 50))
        for wy in range(top + 30, 1480, 70):
            for wx in range(x + 20, x + w - 30, 50):
                if rnd.random() < .45:
                    d.rectangle(sc([(wx, wy), (wx + 24, wy + 34)]), fill=(255, 205, 110))
        x += w + rnd.randint(4, 20)
    d.rectangle(sc([(0, 1520), (W, H)]), fill=(38, 40, 58))
    for px, pw in ((200, 220), (700, 300)):
        d.ellipse(sc([(px, 1700), (px + pw, 1760)]), fill=(64, 60, 96))
    # metro sign on a pole
    d.rectangle(sc([(895, 960), (911, 1560)]), fill=(70, 70, 80))
    circle(d, 903, 900, 78, fill=(214, 40, 48), outline=(255, 255, 255), width=6)
    d.polygon(sc([(858, 940), (858, 860), (903, 905), (948, 860), (948, 940), (930, 940), (930, 900),
                  (903, 927), (876, 900), (876, 940)]), fill=(255, 255, 255))
    return im


def bg_storm():
    im = vgrad((92, 104, 120), (52, 64, 78), 0, 1350)
    d = ImageDraw.Draw(im)
    rnd = random.Random(2)
    for _ in range(14):
        x, y, s = rnd.uniform(-100, W + 100), rnd.uniform(60, 700), rnd.uniform(90, 190)
        circle(d, x, y, s, fill=(70, 80, 96))
    d.rectangle(sc([(0, 1330), (W, 1560)]), fill=(28, 70, 82))
    d.rectangle(sc([(0, 1560), (W, H)]), fill=(96, 98, 104))
    return im


def railing(d):
    d.rectangle(sc([(0, 1470), (W, 1484)]), fill=(210, 205, 190))
    d.rectangle(sc([(0, 1520), (W, 1530)]), fill=(210, 205, 190))
    for x in range(30, W, 120):
        d.rectangle(sc([(x, 1470), (x + 22, 1570)]), fill=(225, 220, 205))


def bg_bus():
    im = vgrad((40, 58, 98), (24, 34, 62))
    d = ImageDraw.Draw(im)
    mask = Image.new('L', im.size, 0)
    md = ImageDraw.Draw(mask)
    for x0, x1 in ((70, 520), (560, 1010)):
        d.rounded_rectangle(sc([(x0 - 14, 640), (x1 + 14, 1080)]), radius=40 * S, fill=(160, 168, 180))
        md.rounded_rectangle(sc([(x0, 654), (x1, 1066)]), radius=30 * S, fill=255)
    d.rounded_rectangle(sc([(40, 1110), (1040, 1360)]), radius=50 * S, fill=(36, 90, 168))
    for x in range(140, 1000, 150):
        d.line(sc([(x, 1130), (x, 1340)]), fill=(28, 74, 140), width=4 * S)
    d.rounded_rectangle(sc([(20, 1350), (1060, 1480)]), radius=40 * S, fill=(44, 104, 190))
    d.rectangle(sc([(60, 1480), (110, 1620)]), fill=(120, 124, 136))
    d.rectangle(sc([(970, 1480), (1020, 1620)]), fill=(120, 124, 136))
    d.rectangle(sc([(0, 1620), (W, H)]), fill=(52, 54, 62))
    d.rectangle(sc([(1010, 0), (1034, 1620)]), fill=(240, 196, 40))
    return im, mask


def bus_outside(t):
    im = Image.new('RGB', (W * S, H * S), (16, 20, 40))
    d = ImageDraw.Draw(im)
    rnd = random.Random(4)
    for i in range(26):
        y = rnd.uniform(680, 1050)
        x = (rnd.uniform(0, 1500) - t * 900) % 1500 - 200
        c = rnd.choice([(255, 196, 90), (255, 140, 70), (140, 190, 255)])
        circle(d, x, y, rnd.uniform(6, 16), fill=c)
    for i in range(40):
        x = rnd.uniform(0, W)
        y = (rnd.uniform(0, 500) + t * 260) % 460 + 640
        d.line(sc([(x, y), (x - 16, y + 30)]), fill=(150, 170, 210), width=2 * S)
    return im.filter(ImageFilter.GaussianBlur(3))


def bg_alley():
    im = vgrad((44, 34, 42), (24, 20, 28), 0, 1600)
    d = ImageDraw.Draw(im)
    for row, y in enumerate(range(0, 1600, 70)):
        d.line(sc([(0, y), (W, y)]), fill=(34, 26, 34), width=4 * S)
        off = 0 if row % 2 else 70
        for x in range(off, W, 140):
            d.line(sc([(x, y), (x, y + 70)]), fill=(34, 26, 34), width=4 * S)
    d.rectangle(sc([(0, 1600), (W, H)]), fill=(30, 32, 40))
    # street lamp
    d.rectangle(sc([(150, 560), (168, 1620)]), fill=(60, 60, 70))
    d.line(sc([(160, 570), (250, 520), (330, 540)]), fill=(60, 60, 70), width=14 * S)
    d.polygon(sc([(290, 540), (370, 540), (355, 585), (305, 585)]), fill=(70, 70, 82))
    glow = Image.new('RGBA', im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.polygon(sc([(305, 585), (355, 585), (900, 1640), (-150, 1640)]), fill=(255, 214, 130, 46))
    gd.ellipse(sc([(80, 1590), (900, 1700)]), fill=(255, 214, 130, 40))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    im = im.convert('RGBA')
    im.alpha_composite(glow)
    circle(ImageDraw.Draw(im), 330, 590, 18, fill=(255, 236, 170))
    return im.convert('RGB')


def bin_front():
    """Trash bin body (drawn over the umbrella), RGBA."""
    im = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon(sc([(420, 1290), (760, 1290), (730, 1660), (450, 1660)]), fill=(112, 120, 130))
    for x in range(450, 740, 40):
        d.line(sc([(x, 1310), (x + (590 - x) * .08, 1650)]), fill=(92, 100, 110), width=6 * S)
    d.ellipse(sc([(404, 1262), (776, 1318)]), outline=(150, 158, 168), width=14 * S)
    return im


def bg_gold():
    im = vgrad((255, 186, 104), (236, 106, 120), 0, 1350)
    d = ImageDraw.Draw(im)
    circle(d, 300, 760, 150, fill=(255, 232, 160))
    # Flame Towers, simplified
    for x, w, h in ((640, 120, 560), (770, 150, 700), (920, 120, 520)):
        base = 1340
        d.polygon(sc([(x, base), (x + w, base), (x + w * .9, base - h * .6), (x + w * .55, base - h),
                      (x + w * .15, base - h * .55)]), fill=(120, 52, 88))
        for k in range(6):
            yy = base - 40 - k * h * .13
            d.line(sc([(x + 16, yy), (x + w - 16, yy - 10)]), fill=(255, 190, 120), width=3 * S)
    d.rectangle(sc([(0, 1340), (W, 1500)]), fill=(56, 108, 150))
    rnd = random.Random(5)
    for _ in range(40):
        x, y = rnd.uniform(0, W), rnd.uniform(1350, 1490)
        d.line(sc([(x, y), (x + rnd.uniform(15, 40), y)]), fill=(255, 210, 150), width=3 * S)
    d.rectangle(sc([(0, 1500), (W, H)]), fill=(214, 168, 128))
    for x in range(0, W, 180):
        d.line(sc([(x, 1500), (x - 120, H)]), fill=(196, 150, 112), width=3 * S)
    return im


# ---------------------------------------------------------------- weather / fx
def rain(d, t, n=110, speed=1700, color=(190, 205, 235), seed=9, slant=.18):
    rnd = random.Random(seed)
    for _ in range(n):
        x0, y0, ln = rnd.uniform(-200, W + 200), rnd.uniform(0, H), rnd.uniform(40, 80)
        y = (y0 + t * speed) % (H + 100) - 100
        x = (x0 - t * speed * slant) % (W + 400) - 200
        d.line(sc([(x, y), (x - ln * slant, y + ln)]), fill=color, width=3 * S)


def wind(d, t, n=16, color=(235, 240, 245), seed=11, y0=650, y1=1450):
    rnd = random.Random(seed)
    for _ in range(n):
        y = rnd.uniform(y0, y1)
        x = (rnd.uniform(0, W + 600) + t * 1600) % (W + 600) - 400
        ln = rnd.uniform(160, 320)
        pts = [(x + ln * i / 10, y + 14 * math.sin(i / 10 * math.pi * 2 + t * 6)) for i in range(11)]
        d.line(sc(pts), fill=color, width=4 * S, joint='curve')


def leaves(d, t, seed=12, color=(210, 140, 60)):
    rnd = random.Random(seed)
    for _ in range(9):
        y0 = rnd.uniform(680, 1300)
        x = (rnd.uniform(0, W + 400) + t * 1300) % (W + 400) - 200
        y = y0 + 60 * math.sin(t * 5 + y0)
        a = t * 8 + y0
        pts = rot([(x - 18, y), (x, y - 9), (x + 18, y), (x, y + 9)], math.degrees(a), x, y)
        d.polygon(sc(pts), fill=color)


def waves(d, t):
    for k, y0 in enumerate((1360, 1400, 1440)):
        pts = [(x, y0 + 12 * math.sin(x / 70 + t * (3 + k) + k)) for x in range(-20, W + 40, 20)]
        d.line(sc(pts), fill=(170, 210, 215), width=5 * S, joint='curve')


def sparkle(d, x, y, s, color=(255, 240, 180)):
    d.polygon(sc([(x, y - s), (x + s * .25, y - s * .25), (x + s, y), (x + s * .25, y + s * .25),
                  (x, y + s), (x - s * .25, y + s * .25), (x - s, y), (x - s * .25, y - s * .25)]), fill=color)


def price_tag(d, x, y, swing):
    tx, ty = x + 60 * math.sin(swing), y + 110
    d.line(sc([(x, y), (tx, ty)]), fill=(230, 230, 230), width=3 * S)
    pts = rot([(tx - 55, ty), (tx + 55, ty), (tx + 55, ty + 60), (tx - 55, ty + 60)], math.degrees(swing) * .6, tx, ty)
    d.polygon(sc(pts), fill=(250, 236, 120))
    f = ImageFont.truetype(SANS, 34 * S, index=10)
    d.text((tx * S, (ty + 30) * S), '5 AZN', font=f, fill=(40, 40, 40), anchor='mm')


def finish(im2x):
    return im2x.reduce(S)
