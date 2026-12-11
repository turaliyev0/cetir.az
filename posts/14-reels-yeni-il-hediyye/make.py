#!/usr/bin/env python3
"""Yeni il hədiyyəsi reel (15 s, 1080x1920, 30 fps). Run ./build.sh.

Script:
 0.0– 2.4  Hook (navy, gold sparkles): "Yeni il üçün hədiyyə fikri tükənib?"
 2.4– 5.4  Three rejected gifts (cream): Gül? / Şokolad? / Yenə corab?  -> red X
 5.4– 8.0  Gift box photo: "Bu il fərqli olsun."
 8.0–10.6  Nar umbrellas: "Nar naxışlı çətir. Bərəkət rəmzi."
10.6–12.8  Couple on Bulvar: "Hər yağışda səni xatırlayacaq."
12.8–15.0  End card: çətir.az
Every frame is drawn locally with Pillow and piped into ffmpeg; audio is
ElevenLabs music + SFX from audio/ (flow wZ3nqb6Bh9U9ckOkczoi). Sources are read-only.
"""
import json
import math
import os
from pathlib import Path
import random
import subprocess


import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
W, H, FPS, DUR = 1080, 1920, 30, 15.0
N = int(DUR * FPS)
CREAM, NAVY, GOLD, RED = (245, 239, 227), (31, 42, 74), (182, 138, 61), (158, 27, 44)
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
EMOJI = '/System/Library/Fonts/Apple Color Emoji.ttc'
FF = os.environ.get('FFMPEG', '/opt/homebrew/bin/ffmpeg')
PROBE = os.environ.get('FFPROBE', '/opt/homebrew/bin/ffprobe')
GIFT = OUT / 'raw/gift-shir.png'
BURC = [(ROOT / f'posts/05-burcler/raw/{f}.png', n) for f, n in [
    ('01-qoc', 'Qoç'), ('02-bugha', 'Buğa'), ('03-ekizler', 'Əkizlər'), ('04-xerceng', 'Xərçəng'),
    ('06-qiz', 'Qız'), ('07-terezi', 'Tərəzi'), ('08-eqreb', 'Əqrəb'), ('09-oxatan', 'Oxatan'),
    ('10-oglaq', 'Oğlaq'), ('11-dolca', 'Dolça'), ('12-baliqlar', 'Balıqlar'), ('05-shir', 'Şir')]]
COUPLE = ROOT / 'posts/08-elde-cetir/raw/12-baliqlar.png'
# (start, end) of each scene; cuts get a 6-frame dissolve.
SCENES = [(0.0, 2.4), (2.4, 5.4), (5.4, 8.0), (8.0, 10.6), (10.6, 12.8), (12.8, 15.0)]
XF = 0.2
ITEMS = [('🌹', 'Gül?', 'Üç günə solur.'),
         ('🍫', 'Şokolad?', 'Pəhrizdədir.'),
         ('🧦', 'Yenə corab?', 'Bəsdir artıq.')]
THUDS = [2.4 + i + .62 for i in range(3)]
_fonts = {}


def font(size, kind='serif'):
    key = (size, kind)
    if key not in _fonts:
        path, idx = {'serif': (SERIF, 0), 'serif_b': (SERIF, 1), 'sans': (SANS, 7),
                     'sans_m': (SANS, 10)}[kind]
        _fonts[key] = ImageFont.truetype(path, size, index=idx)
    return _fonts[key]


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def layer():
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def put(im, msg, y, size, color, kind='serif', alpha=1.0, rise=0.0, x=None, shadow=False):
    """Draw text with fade (alpha) and upward slide (rise in px)."""
    if alpha <= 0:
        return
    f = font(size, kind)
    L = layer()
    d = ImageDraw.Draw(L)
    tw = d.textlength(msg, font=f)
    xx = (W - tw) / 2 if x is None else x
    assert xx >= 60 and xx + tw <= W - 60, (msg, xx, tw)
    a = int(255 * alpha)
    if shadow:
        S = layer()
        ImageDraw.Draw(S).text((xx, y + rise + 3), msg, font=f, fill=(0, 0, 0, int(a * .55)))
        im.alpha_composite(S.filter(ImageFilter.GaussianBlur(8)))
    d.text((xx, y + rise), msg, font=f, fill=(*color, a))
    im.alpha_composite(L)


def fade_in(t, start, dur=.35):
    return ease((t - start) / dur)


def load(path):
    with Image.open(path) as src:
        return ImageOps.exif_transpose(src).convert('RGB')


def cover_crop(im, focal_x=.5, focal_y=.5):
    """Largest 9:16 crop around a focal point, upscaled 2x for smooth zoom."""
    w, h = im.size
    if w / h > 9 / 16:
        cw, ch = h * 9 / 16, h
    else:
        cw, ch = w, w * 16 / 9
    x0 = max(0, min(w - cw, focal_x * w - cw / 2))
    y0 = max(0, min(h - ch, focal_y * h - ch / 2))
    return im.resize((W * 2, H * 2), Image.Resampling.LANCZOS, box=(x0, y0, x0 + cw, y0 + ch))


def kenburns(big, p, z0=1.0, z1=1.08, fx=.5, fy=.5):
    z = z0 + (z1 - z0) * p
    cw, ch = big.width / z, big.height / z
    x0 = (big.width - cw) * fx
    y0 = (big.height - ch) * fy
    return big.resize((W, H), Image.Resampling.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert('RGBA')


def wash(y0, y1, strength, color=NAVY):
    col = np.zeros(H, dtype=np.float32)
    ys = np.arange(H)
    dist = np.abs(ys - (y0 + y1) / 2) / ((y1 - y0) / 2)
    col = np.where(dist < 1, strength * (.5 + .5 * np.cos(np.pi * np.minimum(dist, 1))), 0)
    alpha = Image.fromarray(np.repeat(col[:, None], W, axis=1).astype(np.uint8), 'L')
    im = Image.new('RGBA', (W, H), color)
    im.putalpha(alpha)
    return im


def emoji(ch, size):
    f = ImageFont.truetype(EMOJI, 160)
    im = Image.new('RGBA', (200, 200))
    ImageDraw.Draw(im).text((20, 20), ch, font=f, embedded_color=True)
    im = im.crop(im.getbbox())
    return im.resize((size, round(im.height * size / im.width)), Image.Resampling.LANCZOS)


# ---------- assets prepared once ----------
random.seed(14)
SPARKS = [(random.uniform(0, W), random.uniform(0, H), random.uniform(2, 6),
           random.uniform(25, 70), random.uniform(0, 6.28)) for _ in range(90)]
A = {}


def prepare():
    TMP.mkdir(exist_ok=True)
    A['gift'] = cover_crop(load(GIFT), .5, .5)
    A['couple'] = cover_crop(load(COUPLE), .5, .5)
    A['burc'] = [cover_crop(load(f)).resize((W, H), Image.Resampling.LANCZOS) for f, _ in BURC]
    A['burc_sq'] = [load(f).resize((W, W), Image.Resampling.LANCZOS, box=(161, 260, 961, 1060)) for f, _ in BURC]
    A['emoji'] = [emoji(e, 330) for e, _, _ in ITEMS]
    A['gift_emoji'] = emoji('🎁', 120)


def sparkles(im, t, color=GOLD, k=1.0):
    L = layer()
    d = ImageDraw.Draw(L)
    for x, y, r, v, ph in SPARKS:
        yy = (y + v * t) % H
        tw = .5 + .5 * math.sin(ph + t * 3.1)
        a = int(200 * tw * k)
        rr = r * (.6 + .6 * tw)
        d.ellipse((x - rr, yy - rr, x + rr, yy + rr), fill=(*color, a))
    im.alpha_composite(L.filter(ImageFilter.GaussianBlur(1.2)))
    im.alpha_composite(L)


# ---------- scenes: f(t_local, duration) -> RGBA ----------
def s_hook(t, D):
    im = Image.new('RGBA', (W, H), NAVY)
    sparkles(im, t)
    put(im, 'Yeni il üçün', 640, 46, GOLD, 'sans_m', fade_in(t, .05), 30 * (1 - fade_in(t, .05)))
    put(im, 'hədiyyə fikri', 760, 118, CREAM, 'serif', fade_in(t, .3), 40 * (1 - fade_in(t, .3)))
    put(im, 'tükənib?', 900, 118, CREAM, 'serif', fade_in(t, .75), 40 * (1 - fade_in(t, .75)))
    g = A['gift_emoji']
    a = fade_in(t, 1.2)
    if a > 0:
        wob = math.sin(t * 9) * 6 * (1 - ease((t - 1.2) / 1.0))
        e = g.rotate(wob, resample=Image.Resampling.BICUBIC, expand=True)
        e.putalpha(e.getchannel('A').point(lambda v: int(v * a)))
        im.alpha_composite(e, ((W - e.width) // 2, 1110 + int(20 * (1 - a))))
    return im


def s_rejects(t, D):
    i = min(2, int(t // 1.0))
    lt = t - i
    em, name, why = ITEMS[i]
    im = Image.new('RGBA', (W, H), CREAM)
    put(im, f'{i + 1}/3', 330, 34, GOLD, 'sans_m')
    e = A['emoji'][i]
    pop = .85 + .15 * ease(lt / .18)
    e2 = e.resize((int(e.width * pop), int(e.height * pop)), Image.Resampling.BICUBIC)
    cx, cy = W // 2, 720
    # dim the emoji once rejected
    if lt > .62:
        e2 = e2.copy()
        e2.putalpha(e2.getchannel('A').point(lambda v: int(v * .45)))
    im.alpha_composite(e2, (cx - e2.width // 2, cy - e2.height // 2))
    put(im, name, 1000, 104, NAVY, 'serif', fade_in(lt, 0, .12))
    put(im, why, 1150, 52, NAVY, 'sans', fade_in(lt, .3, .15))
    # red X stamps across the emoji
    p = ease((lt - .55) / .12)
    if p > 0:
        L = layer()
        d = ImageDraw.Draw(L)
        r = 210 * p
        for sx, sy in ((1, 1), (1, -1)):
            d.line((cx - r * sx, cy - r * sy, cx + r * sx, cy + r * sy), fill=(*RED, 235), width=26)
        im.alpha_composite(L)
    return im


def s_gift(t, D):
    im = kenburns(A['gift'], t / D, 1.0, 1.06, .5, .7)
    put(im, 'Bu il', 300, 84, NAVY, 'serif', fade_in(t, .25), 30 * (1 - fade_in(t, .25)))
    put(im, 'fərqli olsun.', 410, 112, RED, 'serif', fade_in(t, .6), 30 * (1 - fade_in(t, .6)))
    return im


def s_burc(t, D):
    # flick through 11 signs (0.11 s each), then settle on the last one (Şir)
    k = min(len(BURC) - 1, int(t / .11))
    im = A['burc'][k].copy().convert('RGBA')
    if k == len(BURC) - 1:
        lt = t - .11 * k
        z = 1.0 + .04 * min(1, lt / 1.4)
        big = A['burc'][k]
        cw, ch = W / z, H / z
        im = big.resize((W, H), Image.Resampling.BILINEAR,
                        box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).convert('RGBA')
    im.alpha_composite(wash(140, 580, 90, (0, 0, 0)))
    im.alpha_composite(wash(1460, 1880, 100, (0, 0, 0)))
    put(im, 'Onun bürcünə', 270, 92, CREAM, 'serif', shadow=True)
    put(im, 'uyğun çətir.', 380, 92, CREAM, 'serif', shadow=True)
    name = BURC[k][1]
    put(im, name, 1560, 120 if k == len(BURC) - 1 else 104, CREAM, 'serif', shadow=True)
    if k == len(BURC) - 1:
        put(im, '12 bürc — 12 çətir', 1725, 42, GOLD, 'sans_m', fade_in(t - .11 * k, .4))
    return im


def s_couple(t, D):
    im = kenburns(A['couple'], t / D, 1.06, 1.0, .5, .35)
    im.alpha_composite(wash(1100, 1560, 160))
    put(im, 'Hər yağışda', 1190, 92, CREAM, 'serif', fade_in(t, .2), 30 * (1 - fade_in(t, .2)), shadow=True)
    put(im, 'səni xatırlayacaq.', 1305, 92, CREAM, 'serif', fade_in(t, .65), 30 * (1 - fade_in(t, .65)), shadow=True)
    return im


def s_end(t, D):
    im = Image.new('RGBA', (W, H), CREAM)
    sparkles(im, t + 4, GOLD, .55)
    put(im, 'çətir.az', 700, 158, NAVY, 'serif', fade_in(t, .1, .5))
    a = fade_in(t, .45, .4)
    if a > 0:
        L = layer()
        w = 110 * a
        ImageDraw.Draw(L).line((540 - w, 930, 540 + w, 930), fill=(*GOLD, 255), width=3)
        im.alpha_composite(L)
    put(im, 'Bürcünə uyğun Yeni il hədiyyəsi.', 980, 52, NAVY, 'serif', fade_in(t, .6))
    put(im, 'Tezliklə Bakıda  ·  Sifariş: Direct', 1100, 34, NAVY, 'sans', fade_in(t, .9))
    return im


RENDER = [s_hook, s_rejects, s_gift, s_burc, s_couple, s_end]


def frame(n):
    t = n / FPS
    for k, (s, e) in enumerate(SCENES):
        if s <= t < e or k == len(SCENES) - 1:
            break
    s, e = SCENES[k]
    im = RENDER[k](t - s, e - s)
    # dissolve into the next scene over the last XF seconds
    if k + 1 < len(SCENES) and t > e - XF:
        ns, ne = SCENES[k + 1]
        nxt = RENDER[k + 1](0.0, ne - ns)
        im = Image.blend(im, nxt, ease((t - (e - XF)) / XF))
    return im.convert('RGB')


def video():
    proc = subprocess.Popen([FF, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
                             '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'medium', '-crf', '17',
                             '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
                             '-color_trc', 'bt709', '-colorspace', 'bt709',
                             str(TMP / 'picture.mp4')], stdin=subprocess.PIPE)
    for n in range(N):
        if n % 60 == 0:
            print(f'frame {n}/{N}', flush=True)
        proc.stdin.write(frame(n).tobytes())
    proc.stdin.close()
    assert proc.wait() == 0


def audio():
    """ElevenLabs music bed (music-2) + ElevenLabs 'wrong' buzzer on each X."""
    music, wrong = OUT / 'audio/music-2.mp3', [OUT / 'audio/wrong-1.mp3', OUT / 'audio/wrong-2.mp3']
    inputs = ['-i', TMP / 'picture.mp4', '-i', music]
    parts = ['[1:a]atrim=duration=15,asetpts=PTS-STARTPTS,volume=0.55,'
             'afade=t=out:st=14.3:d=0.7[m]']
    labels = ['[m]']
    # (file, start second, gain): buzzer on each X, sparkle on the reveal and
    # end card, umbrella snap as the zodiac and Bulvar shots open.
    cues = [(wrong[i % 2], t - .04, .6) for i, t in enumerate(THUDS)]
    cues += [(OUT / 'audio/sparkle.mp3', 5.25, .5), (OUT / 'audio/sparkle.mp3', 12.7, .45),
             (OUT / 'audio/umbrella.mp3', 7.95, .7), (OUT / 'audio/umbrella.mp3', 10.55, .55)]
    for i, (f, t, g) in enumerate(cues):
        inputs += ['-i', f]
        parts.append(f'[{i + 2}:a]aformat=sample_rates=44100:channel_layouts=stereo,'
                     f'volume={g},adelay={int(t * 1000)}:all=1[c{i}]')
        labels.append(f'[c{i}]')
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                 'loudnorm=I=-14:TP=-1.5:LRA=9,aformat=sample_rates=48000:channel_layouts=stereo[a]')
    subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', *inputs,
                    '-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[a]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                    '-t', str(DUR), '-movflags', '+faststart',
                    OUT / 'yeni-il-hediyye.mp4'], check=True)


def extras():
    # cover: title over a 3x4 grid of all 12 zodiac umbrellas
    im2 = Image.new('RGBA', (W, H), CREAM)
    put(im2, 'Yeni il hədiyyəsi', 200, 50, GOLD, 'sans_m')
    put(im2, 'Onun bürcünə', 280, 112, NAVY, 'serif')
    put(im2, 'uyğun çətir', 410, 112, RED, 'serif')
    cell, gap, x0, y0 = 290, 12, 93, 580
    for i in range(12):
        tile = A['burc_sq'][i].resize((cell, cell), Image.Resampling.LANCZOS)
        im2.paste(tile, (x0 + (i % 3) * (cell + gap), y0 + (i // 3) * (cell + gap)))
    put(im2, 'çətir.az', 1815, 46, NAVY, 'serif')
    im2.convert('RGB').save(OUT / 'cover.jpg', quality=95, subsampling=0)
    (OUT / 'caption.txt').write_text(
        'Yeni il üçün hədiyyə fikri tükənib? 🎁\n'
        'Gül solur, şokolad bitir, corab… yenə corab 😅\n\n'
        'Bu il fərqli olsun: onun bürcünə uyğun çətir ☂️✨\n'
        '12 bürc — 12 orijinal dizayn. Hər yağışda səni xatırlayacaq.\n\n'
        'Onun bürcü hansıdır? Şərhdə yaz və onu işarələ 👇\n\n'
        'çətir.az — Tezliklə Bakıda\n'
        '📩 Sifariş: WhatsApp / Direct\n\n'
        '#cetiraz #çətir #bürclər #yeniil #yeniilhədiyyəsi #hədiyyəfikri #hədiyyə #bakı #azərbaycan #reels\n',
        encoding='utf-8')


def verify():
    p = json.loads(subprocess.run([PROBE, '-v', 'error', '-show_streams', '-show_format', '-of',
                                   'json', OUT / 'yeni-il-hediyye.mp4'], capture_output=True,
                                  text=True, check=True).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video')
    assert (v['width'], v['height'], v['r_frame_rate']) == (W, H, '30/1')
    print('duration', p['format']['duration'], 'frames', v.get('nb_frames'))
    checks = [1.9, 3.1, 4.75, 7.2, 9.8, 12.3, 14.5]
    sheet = Image.new('RGB', (4 * 270, 2 * 500), NAVY)
    for i, s in enumerate(checks):
        f = TMP / f'check_{s}.png'
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(s), '-i',
                        OUT / 'yeni-il-hediyye.mp4', '-frames:v', '1', f], check=True)
        sheet.paste(Image.open(f).resize((270, 480)), ((i % 4) * 270, (i // 4) * 500 + 10))
    cov = Image.open(OUT / 'cover.jpg').resize((270, 480))
    sheet.paste(cov, (3 * 270, 510))
    sheet.save(TMP / 'contact.jpg', quality=92)


if __name__ == '__main__':
    prepare()
    extras()
    video()
    audio()
    verify()
