"""Classic Azerbaijani buta (paisley) drawn as a layered RGBA image.

buta_image(h_px, pal) -> RGBA image of a buta whose tip curls to the right, body at the bottom.
Layers (outside -> in): lace scallops, outer band, gold band, thin band, light field with a dotted
ring, inner buta (own rim + fill), a small 8-petal flower in the body and a leafy vine up the neck.
"""
import math

import numpy as np
from PIL import Image, ImageDraw


def cubic(p0, p1, p2, p3, n=40):
    out = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t * t, t ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


# unit outline: body circle radius 1 at (0,0), tip up and curling right; y grows downward
SEGS = [
    ((0, 1), (-.56, 1), (-1, .56), (-1, 0)),
    ((-1, 0), (-1, -.8), (-.72, -1.45), (-.22, -1.95)),
    ((-.22, -1.95), (.15, -2.4), (.55, -2.66), (.86, -2.56)),
    ((.86, -2.56), (1.16, -2.46), (1.2, -2.1), (1.0, -1.98)),     # curl
    ((1.0, -1.98), (.82, -1.88), (.6, -1.86), (.6, -1.55)),
    ((.6, -1.55), (.66, -1.0), (1, -.62), (1, 0)),
    ((1, 0), (1, .56), (.56, 1), (0, 1)),
]


def outline(n=40):
    pts = []
    for s in SEGS:
        pts += cubic(*s, n=n)[:-1]
    return pts


BBOX = (-1.0, -2.66, 1.2, 1.0)        # approx unit bounds


def _erode(m, k):
    for i in range(k):
        s = m.copy()
        s[1:, :] &= m[:-1, :]
        s[:-1, :] &= m[1:, :]
        s[:, 1:] &= m[:, :-1]
        s[:, :-1] &= m[:, 1:]
        if i % 2:  # diagonals every other pass -> roughly round
            s[1:, 1:] &= m[:-1, :-1]
            s[:-1, :-1] &= m[1:, 1:]
            s[1:, :-1] &= m[:-1, 1:]
            s[:-1, 1:] &= m[1:, :-1]
        m = s
    return m


def _leaf(d, x, y, l, ang, fill):
    a = math.radians(ang)
    def R(px, py):
        return (x + px * math.cos(a) - py * math.sin(a), y + px * math.sin(a) + py * math.cos(a))
    seq = [R(l * t, -l * .32 * math.sin(math.pi * t)) for t in np.linspace(0, 1, 16)] + \
          [R(l * t, l * .32 * math.sin(math.pi * t)) for t in np.linspace(1, 0, 16)][1:]
    d.polygon(seq, fill=fill)


def _flower(d, x, y, r, petal, centre, dot):
    for k in range(8):
        _leaf(d, x, y, r, k * 45, petal)
    d.ellipse((x - r * .36, y - r * .36, x + r * .36, y + r * .36), fill=centre)
    d.ellipse((x - r * .16, y - r * .16, x + r * .16, y + r * .16), fill=dot)


def buta_image(h_px, pal, inner=True):
    """pal: dict with keys outer, gold, field, inner, inner_rim, dot, flower."""
    u = h_px / (BBOX[3] - BBOX[1] + .5)           # px per unit (+ room for lace)
    pad = .25 * u
    W = int((BBOX[2] - BBOX[0]) * u + 2 * pad)
    H = int((BBOX[3] - BBOX[1]) * u + 2 * pad)
    ox, oy = pad - BBOX[0] * u, pad - BBOX[1] * u
    T = lambda seq, s=1.0, dx=0.0, dy=0.0: [(ox + (x * s + dx) * u, oy + (y * s + dy) * u) for x, y in seq]
    line = outline()

    def mask_of(seq):
        m = Image.new('L', (W, H), 0)
        ImageDraw.Draw(m).polygon(seq, fill=255)
        return np.array(m) > 127

    def paint(img, m, col):
        layer = Image.new('RGBA', (W, H), col)
        img.paste(layer, (0, 0), Image.fromarray((m * 255).astype(np.uint8)))

    img = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    # lace scallops along the outline
    P = T(line)
    step = max(1, len(P) // 46)
    r_s = .09 * u
    for i in range(0, len(P), step):
        x, y = P[i]
        d.ellipse((x - r_s, y - r_s, x + r_s, y + r_s), fill=pal['outer'])
    m0 = mask_of(P)
    k = max(1, int(.07 * u))
    m1 = _erode(m0, k)
    m2 = _erode(m1, max(1, int(.05 * u)))
    m3 = _erode(m2, max(1, int(.025 * u)))
    paint(img, m0, pal['outer'])
    paint(img, m1, pal['gold'])
    paint(img, m2, pal['outer'])
    paint(img, m3, pal['field'])
    d = ImageDraw.Draw(img)
    # dotted ring just inside the field
    m4 = _erode(m3, max(1, int(.07 * u)))
    edge = m4 & ~_erode(m4, 1)
    ys, xs = np.nonzero(edge)
    if len(xs):
        cx0, cy0 = ox, oy - .6 * u
        ang = np.arctan2(ys - cy0, xs - cx0)
        order = np.argsort(ang)
        xs, ys = xs[order], ys[order]
        n = 54
        rd = .032 * u
        for i in np.linspace(0, len(xs) - 1, n).astype(int):
            d.ellipse((xs[i] - rd, ys[i] - rd, xs[i] + rd, ys[i] + rd), fill=pal['dot'])
    if inner:
        # inner buta, scaled and nested in the body
        s, dx, dy = .5, -.08, .2
        Pi = T(line, s, dx, dy)
        mi = mask_of(Pi)
        paint(img, mi, pal['inner_rim'])
        mi2 = _erode(mi, max(1, int(.045 * u)))
        paint(img, mi2, pal['inner'])
        d = ImageDraw.Draw(img)
        cx, cy = ox + dx * u, oy + dy * u
        _flower(d, cx, cy, .3 * u, pal['flower'], pal['inner_rim'], pal['field'])
        # small flower and leaves on the inner buta's neck
        for t, ln, a in ((.0, .16, -150), (.0, .16, -30)):
            _leaf(d, cx + .08 * u, cy - .58 * u, ln * u, a, pal['flower'])
        # vine with leaves up the neck of the big buta
        vine = T(cubic((-.18, -.55), (-.35, -1.2), (-.1, -1.7), (.45, -2.1), 30))
        d.line(vine, fill=pal['inner_rim'], width=max(2, int(.035 * u)), joint='curve')
        for j, t in enumerate((.2, .36, .52, .68, .82)):
            x, y = vine[int(t * (len(vine) - 1))]
            _leaf(d, x, y, (.22 - j * .025) * u, -25 if j % 2 else 205, pal['inner'])
            r = .025 * u
            bx, by = vine[int(min(.97, t + .08) * (len(vine) - 1))]
            d.ellipse((bx - r, by - r, bx + r, by + r), fill=pal['gold'])
        x, y = vine[-1]
        r = .06 * u
        d.ellipse((x - r, y - r, x + r, y + r), fill=pal['gold'])
    return img


if __name__ == '__main__':
    pal = dict(outer=(160, 28, 46), gold=(206, 160, 72), field=(250, 242, 226), inner=(22, 104, 110),
               inner_rim=(160, 28, 46), dot=(206, 160, 72), flower=(206, 160, 72))
    im = buta_image(900, pal)
    bg = Image.new('RGB', im.size, (247, 240, 226))
    bg.paste(im, (0, 0), im)
    bg.save('/private/tmp/claude-501/-Users-tu--claude-spares-spare-3VnQG8/64c8e164-7ee0-43ae-8543-44d89dbab20b/scratchpad/buta_test.png')
    print(im.size)
