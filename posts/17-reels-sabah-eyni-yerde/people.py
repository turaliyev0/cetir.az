"""Detailed cel-shaded cartoon people for "Sabah, eyni yerdə".

Coordinates are 1x (1080x1920); drawing happens on the 2x canvas via cartoon.S.
Every shape gets a thin dark outline and a darker shade side.
"""
import math

from PIL import ImageDraw

import cartoon as C

S = C.S
OL = (38, 30, 40)
SKIN, SKIN_SH = (238, 198, 164), (214, 168, 134)
SEAT = 1400
GROUND = 1560


def lerp(a, b, u):
    return a + (b - a) * u


def lerpc(a, b, u):
    u = max(0.0, min(1.0, u))
    return tuple(int(lerp(x, y, u)) for x, y in zip(a, b))


def shade(c, k=.78):
    return tuple(int(v * k) for v in c)


def poly(d, pts, fill, ol=OL, w=3):
    d.polygon(C.sc(pts), fill=fill, outline=ol, width=int(w * S))


def ell(d, cx, cy, rx, ry, fill, ol=OL, w=3):
    d.ellipse((S * (cx - rx), S * (cy - ry), S * (cx + rx), S * (cy + ry)), fill=fill,
              outline=ol, width=int(w * S) if ol else 0)


def limb(d, pts, width, fill):
    """Thick outlined limb through pts with round joints."""
    d.line(C.sc(pts), fill=OL, width=int((width + 6) * S), joint='curve')
    for x, y in pts:
        C.circle(d, x, y, (width + 6) / 2, fill=OL)
    d.line(C.sc(pts), fill=fill, width=int(width * S), joint='curve')
    for x, y in pts:
        C.circle(d, x, y, width / 2, fill=fill)


def hand(d, x, y, f=1, r=17):
    ell(d, x, y, r, r * .9, SKIN)
    ell(d, x + 10 * f, y - 10, 7, 9, SKIN)            # thumb


def bend_arm(sh, hd, f=1, droop=40):
    """Shoulder -> elbow -> hand, elbow pushed down/back for a natural bend."""
    mx, my = (sh[0] + hd[0]) / 2, (sh[1] + hd[1]) / 2
    return [sh, (mx - 18 * f, my + droop), hd]


def face(d, hx, hy, f, hair, mood, age, female=False):
    """Eyes, brows, nose, mouth facing direction f (+1 right, -1 left)."""
    ex, ey = hx + 26 * f, hy - 4
    # eye white + iris + highlight
    look_up = mood in ('surprised', 'cry_smile')
    if mood == 'closed':
        d.arc((S * (ex - 11), S * (ey - 6), S * (ex + 11), S * (ey + 10)), 200, 340, fill=OL, width=3 * S)
    else:
        ell(d, ex, ey, 11, 14 if mood == 'surprised' else 12, (255, 255, 255), w=2)
        iy = ey - 4 if look_up else ey + (3 if mood == 'sad' else 0)
        C.circle(d, ex + 3 * f, iy, 7.5, fill=(70, 44, 32))
        C.circle(d, ex + 3 * f, iy, 3.5, fill=(20, 14, 12))
        C.circle(d, ex + 5 * f, iy - 3, 2.4, fill=(255, 255, 255))
        if female:  # lashes
            for k in (-1, 0, 1):
                C.line(d, [(ex + 8 * k, ey - 12), (ex + 10 * k + 5 * f, ey - 20)], OL, 2)
        # upper lid line
        d.arc((S * (ex - 12), S * (ey - 14), S * (ex + 12), S * (ey + 12)), 200, 340, fill=OL, width=3 * S)
    # brows
    bc = shade(hair, .8) if sum(hair) < 450 else (150, 150, 156)
    if mood in ('sad', 'cry_smile'):
        C.line(d, [(ex - 12 * f, ey - 20), (ex + 12 * f, ey - 28)], bc, 5)
    elif mood == 'surprised':
        C.line(d, [(ex - 12 * f, ey - 30), (ex + 12 * f, ey - 32)], bc, 5)
    else:
        C.line(d, [(ex - 12 * f, ey - 24), (ex + 12 * f, ey - 26)], bc, 5)
    # nose
    C.line(d, [(hx + 46 * f, hy - 4), (hx + 56 * f, hy + 16), (hx + 44 * f, hy + 20)], SKIN_SH, 3)
    # mouth
    mx, my = hx + 32 * f, hy + 36
    if mood in ('smile', 'cry_smile'):
        d.arc((S * (mx - 14), S * (my - 12), S * (mx + 14), S * (my + 8)), 20, 160, fill=(150, 60, 60), width=3 * S)
    elif mood == 'sad':
        d.arc((S * (mx - 11), S * (my), S * (mx + 11), S * (my + 14)), 200, 340, fill=(150, 60, 60), width=3 * S)
    elif mood == 'surprised':
        ell(d, mx, my + 2, 6, 8, (110, 40, 40), w=2)
    else:
        C.line(d, [(mx - 9, my + 2), (mx + 9, my)], (150, 60, 60), 3)
    if female:
        ell(d, mx, my + 2, 9, 4, (196, 70, 84), ol=None)
    # cheek blush
    ell(d, hx + 14 * f, hy + 18, 11, 6, (240, 160, 150), ol=None)
    if mood == 'cry_smile':  # tear
        d.polygon(C.sc([(ex + 2, ey + 12), (ex - 4, ey + 26), (ex + 2, ey + 32), (ex + 8, ey + 26)]),
                  fill=(150, 210, 255))
    if age > .55:  # wrinkles + glasses
        C.line(d, [(hx - 2 * f, hy - 40), (hx + 26 * f, hy - 42)], SKIN_SH, 2)
        C.line(d, [(ex + 14 * f, ey + 2), (ex + 20 * f, ey + 8)], SKIN_SH, 2)
        d.ellipse((S * (ex - 17), S * (ey - 15), S * (ex + 17), S * (ey + 15)), outline=(70, 60, 60), width=3 * S)
        C.line(d, [(ex - 17 * f, ey - 2), (hx - 20 * f, hy - 6)], (70, 60, 60), 3)


# ---------------------------------------------------------------- man (seated, facing right)
def man(d, x, age, hold=None, mood='neutral', cane=False):
    hair = lerpc((40, 30, 26), (238, 238, 242), (age - .1) * 1.4)
    jacket = lerpc((112, 74, 48), (86, 92, 104), age)        # brown corduroy -> grey coat
    trousers = lerpc((52, 56, 72), (60, 58, 62), age)
    bend = 30 * age
    # legs
    limb(d, [(x + 10, SEAT - 34), (x + 150, SEAT - 28)], 60, trousers)
    limb(d, [(x + 150, SEAT - 28), (x + 166, SEAT + 140)], 52, shade(trousers, .88))
    poly(d, [(x + 136, SEAT + 134), (x + 214, SEAT + 140), (x + 228, SEAT + 172), (x + 136, SEAT + 174)], (34, 28, 26))
    C.line(d, [(x + 136, SEAT + 168), (x + 226, SEAT + 168)], (90, 80, 70), 3)
    # torso
    sx, sy = x + 30 + bend, SEAT - 262 + bend * .6
    body = [(x - 56, SEAT + 4), (x + 66, SEAT + 4), (x + 72 + bend * .8, SEAT - 180 + bend * .5),
            (sx + 40, sy + 10), (sx + 10, sy - 4), (sx - 40, sy + 4), (sx - 58, sy + 40),
            (x - 66 + bend * .4, SEAT - 120)]
    poly(d, body, jacket)
    poly(d, [(x - 56, SEAT + 4), (x - 14, SEAT + 4), (sx - 22, sy + 30), (sx - 40, sy + 6), (sx - 58, sy + 40),
             (x - 66 + bend * .4, SEAT - 120)], shade(jacket), ol=None)
    # shirt V + lapels
    poly(d, [(sx + 18, sy + 10), (sx + 46, sy + 12), (sx + 40, sy + 96)], (246, 244, 236))
    C.line(d, [(sx + 14, sy + 10), (sx + 34, sy + 110), (sx + 58, sy + 70)], shade(jacket, .6), 3)
    # neck + head
    hx, hy = sx + 6 + bend * .5, sy - 74 + bend * .4
    poly(d, [(hx - 14, hy + 40), (hx + 18, hy + 40), (hx + 20, sy + 16), (hx - 12, sy + 16)], SKIN_SH)
    if age < .55:
        ell(d, hx - 10, hy - 10, 60, 62, hair)                # back hair mass
    ell(d, hx, hy, 54, 64, SKIN)
    ell(d, hx - 18, hy + 6, 11, 15, SKIN)                     # ear
    C.line(d, [(hx - 20, hy), (hx - 16, hy + 12)], SKIN_SH, 2)
    if age < .55:  # wavy fringe
        poly(d, [(hx - 56, hy + 4), (hx - 62, hy - 40), (hx - 34, hy - 76), (hx + 8, hy - 82),
                 (hx + 46, hy - 66), (hx + 60, hy - 34), (hx + 44, hy - 40), (hx + 34, hy - 28),
                 (hx + 18, hy - 42), (hx - 2, hy - 30), (hx - 16, hy - 44), (hx - 28, hy - 14),
                 (hx - 30, hy + 14)], hair)
    else:          # receding white hair at the back and sides
        poly(d, [(hx - 54, hy + 14), (hx - 58, hy - 22), (hx - 44, hy - 46), (hx - 30, hy - 36),
                 (hx - 26, hy - 12), (hx - 30, hy + 18)], hair)
        for k in range(4):  # a few thin strands on top
            C.line(d, [(hx - 30 + k * 12, hy - 58 + k * 2), (hx - 10 + k * 14, hy - 66 + k)], hair, 4)
    face(d, hx, hy, 1, hair, mood, age)
    if age > .55:  # moustache
        poly(d, [(hx + 22, hy + 28), (hx + 52, hy + 24), (hx + 50, hy + 34), (hx + 24, hy + 36)], hair, w=2)
    # arm
    sh = (sx + 2, sy + 34)
    if hold:
        limb(d, bend_arm(sh, hold), 40, jacket)
        hand(d, *hold)
    else:
        rest = (x + 140, SEAT - 66)
        limb(d, bend_arm(sh, rest, droop=60), 40, jacket)
        hand(d, *rest)
    if cane:
        C.line(d, [(x + 132, SEAT - 76), (x + 250, GROUND)], (110, 70, 40), 10)
        d.arc((S * (x + 110), S * (SEAT - 100), S * (x + 150), S * (SEAT - 60)), 180, 360, fill=(110, 70, 40),
              width=10 * S)
    return hx, hy


# ---------------------------------------------------------------- woman (standing)
def woman(d, x, age, walk=0.0, hold=None, cover=False, face_dir=-1, mood='neutral'):
    f = face_dir
    hair = lerpc((52, 30, 24), (206, 206, 212), (age - .1) * 1.4)
    coat = lerpc((226, 204, 168), (122, 92, 110), age)     # beige trench -> plum coat
    dress = lerpc((190, 52, 66), (150, 130, 140), age)
    sw = 30 * math.sin(walk) if walk else 0
    # legs + shoes
    for k, s in ((-1, sw), (1, -sw)):
        lx = x + 22 * k + s
        limb(d, [(lx, 1380), (lx + s * .3, GROUND - 16)], 26, (70, 56, 60))
        ell(d, lx + 10 * f + s * .3, GROUND - 8, 22, 11, (40, 24, 28))
    # dress under the coat
    poly(d, [(x - 52, 1160), (x + 52, 1160), (x + 84, 1400), (x - 84, 1400)], dress)
    # coat: two open panels + belt
    for side in (-1, 1):
        pts = [(x + 58 * side, 1150), (x + 14 * side, 1150), (x + 30 * side, 1300), (x + 50 * side, 1410),
               (x + 104 * side, 1404)]
        poly(d, pts, coat if side == f else shade(coat))
    C.line(d, [(x - 70, 1262), (x + 70, 1262)], shade(coat, .6), 8)
    if age > .55:  # shawl over the shoulders
        poly(d, [(x - 70, 1150), (x + 70, 1150), (x + 40, 1230), (x, 1250), (x - 40, 1230)], (150, 26, 46))
        C.line(d, [(x - 60, 1170), (x, 1236), (x + 60, 1170)], (214, 172, 92), 3)
    # neck + head
    hx, hy = x + 6 * f, 1060 + 6 * age
    poly(d, [(hx - 13, hy + 44), (hx + 13, hy + 44), (hx + 14, 1156), (hx - 14, 1156)], SKIN_SH)
    if age < .55:  # long wavy hair behind
        back = [(hx - 50 * f, hy - 50), (hx - 66 * f, hy + 20), (hx - 70 * f, hy + 90), (hx - 56 * f, hy + 150),
                (hx - 72 * f, hy + 190), (hx - 30 * f, hy + 200), (hx - 10 * f, hy + 160), (hx + 10 * f, hy + 40),
                (hx + 30 * f, hy - 50)]
        poly(d, back, hair)
    else:
        ell(d, hx - 46 * f, hy - 36, 26, 24, hair)            # bun
    ell(d, hx, hy, 48, 58, SKIN)
    # fringe / top hair
    poly(d, [(hx - 50 * f, hy + 10), (hx - 52 * f, hy - 36), (hx - 24 * f, hy - 66), (hx + 14 * f, hy - 68),
             (hx + 44 * f, hy - 46), (hx + 50 * f, hy - 18), (hx + 30 * f, hy - 34), (hx + 6 * f, hy - 28),
             (hx - 16 * f, hy - 40), (hx - 26 * f, hy - 4)], hair)
    if age > .55:  # earring
        C.circle(d, hx - 14 * f, hy + 22, 5, fill=(214, 172, 92))
    face(d, hx, hy, f, hair, mood, age, female=True)
    # arms
    sh = (x + 46 * f, 1172)
    if hold:
        limb(d, bend_arm(sh, hold, f, droop=30), 30, coat)
        hand(d, *hold, f=f, r=15)
    elif cover:
        tip = (hx - 10 * f, hy - 80)
        limb(d, [sh, (hx + 60 * f, hy - 30), tip], 30, coat)
        hand(d, *tip, f=-f, r=15)
    else:
        limb(d, [sh, (sh[0] + 14 * f, 1290), (sh[0] + 6 * f, 1360)], 30, coat)
        hand(d, sh[0] + 6 * f, 1366, f=f, r=15)
    return hx, hy
