#!/usr/bin/env python3
"""Bakes the raster textures the film uses (seeded, so every run is identical).

assets/tex-floor.jpg   walnut plank floor, 12 px per knot, covers knots x -96..174, y -140..240
assets/tex-street.jpg  sandstone pavers + asphalt road, 1 px per unit, covers x -1500..1500, y -2300..2400
assets/knot-jitter.png per-knot brightness variation for the 65 x 97 carpet (multiply)
assets/grain.png       film grain tile
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

OUT = Path(__file__).resolve().parent / 'assets'
rng = np.random.default_rng(11)


def smooth_noise(h, w, scale, seed):
    r = np.random.default_rng(seed)
    small = r.random((max(2, h // scale + 2), max(2, w // scale + 2)))
    img = Image.fromarray((small * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
    return np.asarray(img).astype(float) / 255


# ---------- floor ----------
PX = 12
W, H = 270 * PX, 380 * PX
floor = np.zeros((H, W, 3))
yy, xx = np.mgrid[0:H, 0:W].astype(float)
warp = smooth_noise(H, W, 220, 1) * 2 + smooth_noise(H, W, 40, 2) * 0.35
fine = smooth_noise(H, W, 3, 3)
plank_w = 12 * PX
for i in range(W // plank_w + 1):
    x0, x1 = i * plank_w, min(W, (i + 1) * plank_w)
    y = -int(rng.integers(0, 120 * PX))
    while y < H:
        L = int(rng.integers(70, 150)) * PX
        ya, yb = max(0, y), min(H, y + L)
        if yb > ya:
            base = np.array([0.36, 0.23, 0.15]) * rng.uniform(0.82, 1.12)
            sl = (slice(ya, yb), slice(x0, x1))
            xl = (xx[sl] - x0) / plank_w
            period = rng.uniform(0.09, 0.16)
            grain = np.sin(2 * np.pi * (xl / period + warp[sl] * rng.uniform(0.8, 1.4) + rng.random()))
            v = 1 + 0.07 * grain + 0.06 * (fine[sl] - 0.5) + 0.05 * (smooth_noise(yb - ya, x1 - x0, 60, int(rng.integers(1e6))) - 0.5)
            floor[sl] = base[None, None, :] * v[..., None]
            floor[ya:min(H, ya + 2), x0:x1] *= 0.55            # end joint
        y += L
    floor[:, x0:min(W, x0 + 2)] *= 0.5                          # long joint
floor = np.clip(floor, 0, 1)
Image.fromarray((floor * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.6)).save(OUT / 'tex-floor.jpg', quality=86)

# ---------- street ----------
X0, Y0, W, H = -1500, -2300, 3000, 4700
st = np.zeros((H, W, 3))
yy, xx = np.mgrid[0:H, 0:W].astype(float)
ux, uy = xx + X0, yy + Y0
mott = smooth_noise(H, W, 18, 5) * 0.6 + smooth_noise(H, W, 4, 6) * 0.4
speck = rng.random((H, W))
tile_tone = rng.uniform(0.9, 1.08, (H // 50 + 2, W // 50 + 2))
tx = ((ux - (-1500)) // 50).astype(int)
ty = ((uy - (-2300)) // 50).astype(int)
tone = tile_tone[ty, tx]
fx, fy = (ux % 50) / 50, (uy % 50) / 50
edge = np.minimum(np.minimum(fx, 1 - fx), np.minimum(fy, 1 - fy))
bevel = np.clip(edge / 0.06, 0, 1) * 0.12 + 0.88
sand = np.array([0.85, 0.76, 0.62])
st[:] = sand
st *= (tone * bevel * (0.92 + 0.14 * mott) * (1 - 0.06 * (speck > 0.985)))[..., None]
road = (uy > 520) & (uy < 940)
asph = np.array([0.36, 0.34, 0.33]) * (0.9 + 0.18 * smooth_noise(H, W, 3, 7) + 0.08 * smooth_noise(H, W, 90, 8))[..., None]
st[road] = asph[road]
lane = road & (np.abs(uy - 730) < 4) & (((ux + 1500) % 140) < 60) & (np.abs(ux) > 340)
st[lane] = np.array([0.88, 0.86, 0.8]) * (0.85 + 0.15 * mott[lane])[..., None]
zebra = road & (uy > 548) & (uy < 912) & (ux >= -318) & (ux < 300) & (((ux + 318) % 72) < 36)
wear = smooth_noise(H, W, 6, 9)
paint = zebra & (wear > 0.18)
st[paint] = np.array([0.93, 0.91, 0.86])[None, :] * (0.88 + 0.12 * wear[paint])[..., None]
curb = ((uy > 510) & (uy <= 522)) | ((uy >= 938) & (uy < 950))
st[curb] = np.array([0.72, 0.68, 0.6]) * (0.9 + 0.1 * mott[curb])[..., None]
st = np.clip(st, 0, 1)
Image.fromarray((st * 255).astype(np.uint8)).save(OUT / 'tex-street.jpg', quality=84)

# ---------- carpet knot jitter ----------
j = rng.uniform(0.84, 1.0, (97, 65))
j *= 0.96 + 0.04 * smooth_noise(97, 65, 9, 10)
Image.fromarray((np.clip(j, 0, 1) * 255).astype(np.uint8), 'L').save(OUT / 'knot-jitter.png')

# ---------- grain ----------
g = rng.normal(0.5, 0.18, (360, 360))
Image.fromarray((np.clip(g, 0, 1) * 255).astype(np.uint8), 'L').save(OUT / 'grain.png')
print('textures written')
