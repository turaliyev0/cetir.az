#!/usr/bin/env python3
"""çətir.az end card in the brand style of posts/17 (cream, navy/red Baskerville, nar umbrella icon).
Writes 1080x1920 PNG frames to endcard/ (scaled to the video size by ffmpeg)."""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
POSTS = HERE.parents[1] / 'posts'
sys.path.insert(0, str(POSTS / '16-reels-ucuz-cetir'))
import cartoon as C  # noqa: E402

W, H, FPS, DUR = 1080, 1920, 24, 5.8
CREAM, NAVY, RED, GOLD = (245, 239, 227), (31, 42, 74), (158, 27, 44), (182, 138, 61)
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
UMB = dict(body=(150, 26, 46), edge=(72, 10, 26), nar=True, eyes='none', mouth='none')
_f = {}


def font(size, kind='serif'):
    if (size, kind) not in _f:
        path, idx = {'serif': (SERIF, 0), 'serif_i': (SERIF, 2), 'sans': (SANS, 7)}[kind]
        _f[(size, kind)] = ImageFont.truetype(path, size, index=idx)
    return _f[(size, kind)]


def ease(x):
    x = max(0.0, min(1.0, x)); return 1 - (1 - x) ** 3


def put(im, msg, y, size, color, kind='serif', alpha=1.0, rise=0.0):
    if alpha <= 0: return
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(L)
    f = font(size, kind); x = (W - d.textlength(msg, font=f)) / 2
    d.text((x, y + rise), msg, font=f, fill=(*color, int(255 * alpha)))
    im.alpha_composite(L)


ic = Image.new('RGBA', (W * C.S, H * C.S), (0, 0, 0, 0))
C.umbrella(ImageDraw.Draw(ic), 540, 900, 300, **UMB)
ic = C.finish(ic); ic = ic.crop(ic.getbbox())
ICON = ic.resize((260, round(ic.height * 260 / ic.width)), Image.Resampling.LANCZOS)

out = HERE / 'endcard'; out.mkdir(exist_ok=True)
for i in range(int(DUR * FPS)):
    t = i / FPS
    im = Image.new('RGBA', (W, H), CREAM)
    a1, a2, a3 = ease((t - 0.2) / .5), ease((t - 1.5) / .5), ease((t - 2.6) / .5)
    s = ease((t - 0.1) / .6)
    if s > 0:
        ic2 = ICON.resize((max(1, int(ICON.width * s)), max(1, int(ICON.height * s))), Image.Resampling.BICUBIC)
        im.alpha_composite(ic2, ((W - ic2.width) // 2, 430 - ic2.height // 2))
    put(im, 'Bir çətir,', 740, 110, NAVY, alpha=a1, rise=25 * (1 - a1))
    put(im, 'iki nəfər.', 870, 110, RED, alpha=a2, rise=25 * (1 - a2))
    if a3 > 0:
        ImageDraw.Draw(im).line((440, 1080, 640, 1080), fill=(*GOLD, int(255 * a3)), width=3)
    put(im, 'çətir.az', 1120, 120, NAVY, alpha=a3)
    put(im, 'Yağışda yanında.', 1290, 50, NAVY, 'serif_i', alpha=a3)
    put(im, 'Tezliklə Bakıda', 1400, 32, NAVY, 'sans', alpha=a3)
    im.convert('RGB').save(out / f'e_{i:03d}.png')
print('frames', i + 1)
