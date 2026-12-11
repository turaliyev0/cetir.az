#!/usr/bin/env python3
""""Ucuz çətirin gündəliyi" — flat cartoon reel (20 s, 1080x1920, 30 fps). Run ./build.sh.

 0.0– 2.2  Title: "Ucuz çətirin gündəliyi" (typed out)
 2.2– 5.0  Gün 1  metro: happy cheap umbrella with a "5 AZN" price tag
 5.0– 7.8  Gün 2  Xəzri: it flips inside out and flies away
 7.8–10.6  Gün 3  forgotten on the night bus, a tear
10.6–13.6  Gün 4  in the trash bin, "Son.", fade to black
13.6–17.4  Twist: çətir.az pomegranate umbrella in sunglasses, "Gün 365"
17.4–20.0  End card
All art is drawn in cartoon.py (no generated or downloaded images).
Audio: ElevenLabs music + SFX in audio/; rain bed from reel 04.
"""
import json
import math
import os
from pathlib import Path
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import cartoon as C

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
W, H, FPS, DUR = 1080, 1920, 30, 20.0
N = int(DUR * FPS)
CREAM, NAVY, GOLD, RED = (245, 239, 227), (31, 42, 74), (214, 172, 92), (158, 27, 44)
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
FF = os.environ.get('FFMPEG', '/opt/homebrew/bin/ffmpeg')
PROBE = os.environ.get('FFPROBE', '/opt/homebrew/bin/ffprobe')
RAIN = ROOT / 'posts/04-reels-gozunu-yum/rain.mp3'
PLAYFUL = ROOT / 'posts/15-reels-burc-yagisda/audio/music.mp3'
DAYS = [
    (2.2, 5.0, 'Gün 1', 'Məni 5 manata aldılar.', 'Xoşbəxt idim.'),
    (5.0, 7.8, 'Gün 2', 'Xəzri gəldi.', 'Sonrasını xatırlamıram.'),
    (7.8, 10.6, 'Gün 3', 'Məni avtobusda unutdular.', 'Geri dönmədilər.'),
    (10.6, 13.6, 'Gün 4', 'Son.', ''),
]
TWIST, END = (13.6, 17.4), (17.4, 20.0)
CHEAP = dict(body=(34, 34, 40), edge=(228, 232, 240))
HERO = dict(body=(150, 26, 46), edge=(72, 10, 26), nar=True)
_fonts = {}
A = {}


def font(size, kind='serif'):
    key = (size, kind)
    if key not in _fonts:
        path, idx = {'serif': (SERIF, 0), 'serif_i': (SERIF, 2), 'sans': (SANS, 7),
                     'sans_m': (SANS, 10), 'mono': ('/System/Library/Fonts/Courier.ttc', 0)}[kind]
        _fonts[key] = ImageFont.truetype(path, size, index=idx)
    return _fonts[key]


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def back(x):
    """Ease-out with overshoot (for pops)."""
    x = max(0.0, min(1.0, x))
    c = 1.7
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def layer():
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def put(im, msg, y, size, color, kind='serif', alpha=1.0, rise=0.0, shadow=True, x=None):
    if alpha <= 0 or not msg:
        return
    f = font(size, kind)
    L = layer()
    d = ImageDraw.Draw(L)
    tw = d.textlength(msg, font=f)
    xx = (W - tw) / 2 if x is None else x
    assert xx >= 60 and xx + tw <= W - 60, (msg, tw)
    a = int(255 * alpha)
    if shadow:
        S = layer()
        ImageDraw.Draw(S).text((xx, y + rise + 3), msg, font=f, fill=(0, 0, 0, int(a * .7)))
        im.alpha_composite(S.filter(ImageFilter.GaussianBlur(10)))
    d.text((xx, y + rise), msg, font=f, fill=(*color, a))
    im.alpha_composite(L)


def typed(msg, t, start, cps=22):
    return msg[:int(max(0, t - start) * cps)]


def prepare():
    TMP.mkdir(exist_ok=True)
    A['city'] = C.bg_city()
    A['storm'] = C.bg_storm()
    A['bus'], A['bus_mask'] = C.bg_bus()
    A['alley'] = C.bg_alley()
    A['bin'] = C.bin_front()
    A['gold'] = C.bg_gold()


# ---------------------------------------------------------------- scenes
def day_text(im, k, t):
    _, _, day, l1, l2 = DAYS[k]
    put(im, day, 300, 46, GOLD, 'mono', ease(t / .2))
    if k == 3:
        a = ease((t - .5) / .5)
        put(im, l1, 400, 170, CREAM, 'serif', a, 20 * (1 - a))
    else:
        put(im, typed(l1, t, .15, 26), 390, 64, CREAM, 'serif', x=90)
        put(im, l2, 480, 64, GOLD, 'serif_i', ease((t - 1.35) / .25), x=90)


def s_title(t):
    im = Image.new('RGBA', (W, H), (14, 14, 18))
    put(im, typed('Ucuz çətirin', t, .1, 18), 760, 104, CREAM, 'serif', shadow=False, x=170)
    put(im, typed('gündəliyi', t, .8, 18), 890, 132, GOLD, 'serif', shadow=False, x=170)
    if t > 1.4:
        put(im, '(əsl hadisələr əsasında)', 1080, 44, CREAM, 'serif_i', ease((t - 1.4) / .3), shadow=False)
    if int(t * 2.5) % 2 == 0 and t < 1.6:
        ImageDraw.Draw(im).rectangle((170, 1050, 220, 1058), fill=(*CREAM, 220))
    return im


def s_day1(t):
    im = A['city'].copy()
    d = ImageDraw.Draw(im)
    C.rain(d, t, 90)
    hop = abs(math.sin(t * 5.5)) * 46
    cx, cy = 540, 1060 - hop
    C.umbrella(d, cx, cy, 300, eyes='happy', mouth='smile', tilt=6 * math.sin(t * 5.5), **CHEAP)
    C.price_tag(d, cx + 30, cy + 300, .5 * math.sin(t * 4))
    for i in range(5):  # little hearts floating up
        p = (t * .6 + i * .2) % 1
        C.heart(d, 300 + i * 120 + 30 * math.sin(p * 6 + i), 900 - p * 400, 18 * (1 - p * .5), (255, 110, 140))
    return C.finish(im).convert('RGBA')


def s_day2(t):
    im = A['storm'].copy()
    d = ImageDraw.Draw(im)
    C.waves(d, t)
    C.railing(d)
    C.rain(d, t, 120, 2100, slant=.55)
    flip = ease((t - .7) / .25)
    fly = ease((t - 1.15) / 1.3) ** 1.4
    cx = 540 + 980 * fly + 18 * math.sin(t * 40) * (t < .7)
    cy = 1060 - 520 * fly
    tilt = 10 * math.sin(t * 9) + 30 * flip + 540 * fly
    eyes = 'open' if flip < .5 else 'x'
    C.umbrella(d, cx, cy, 300, flip=flip, tilt=tilt, eyes=eyes, mouth='o', broken=flip > .5,
               look=(-1, 0), **CHEAP)
    C.wind(d, t)
    C.leaves(d, t)
    return C.finish(im).convert('RGBA')


def s_day3(t):
    im = A['bus'].copy()
    out = C.bus_outside(t)
    im.paste(out, (0, 0), A['bus_mask'])
    d = ImageDraw.Draw(im)
    sway = 4 * math.sin(t * 3)
    face = C.umbrella(d, 600, 1120 + sway, 230, tilt=-72, eyes='sad', mouth='frown', scale_y=.75,
                      broken=True, **CHEAP)
    # tear rolling down from the lower eye
    p = (t * .9) % 1
    ex, ey = face(.2, 0)
    C.circle(d, ex + 10, ey + 30 + p * 160, 12 * (1 - p * .3), fill=(140, 200, 255))
    return C.finish(im).convert('RGBA')


def s_day4(t):
    im = A['alley'].convert('RGBA')
    d = ImageDraw.Draw(im)
    C.rain(d, t, 90, 1500, color=(150, 160, 190))
    C.umbrella(d, 590, 1110, 260, flip=.12, tilt=-28, eyes='closed', mouth='frown', broken=True, **CHEAP)
    im.alpha_composite(A['bin'])
    # one drop lands on it
    p = min(1, t / .9)
    if t < 1.1:
        C.circle(d, 560, 300 + p * 760, 12, fill=(170, 200, 255))
    out = C.finish(im).convert('RGBA')
    fade = ease((t - 2.1) / .9)
    if fade > 0:
        out.alpha_composite(Image.new('RGBA', (W, H), (0, 0, 0, int(245 * fade))))
    return out


def s_twist(t):
    im = A['gold'].copy()
    d = ImageDraw.Draw(im)
    C.wind(d, t, 10, color=(255, 246, 230))
    C.leaves(d, t, color=(190, 90, 40))
    pop = back(t / .45)
    r = 320 * max(.05, pop)
    cy = 1090 - 10 * abs(math.sin(t * 4))
    C.umbrella(d, 540, cy, r, tilt=3 * math.sin(t * 4), eyes='cool', mouth='grin', **HERO)
    for i in range(6):
        a = t * 1.6 + i
        s = 18 + 10 * math.sin(t * 6 + i)
        C.sparkle(d, 540 + 430 * math.cos(a), 1000 + 300 * math.sin(a), s)
    out = C.finish(im).convert('RGBA')
    if t < .15:
        out.alpha_composite(Image.new('RGBA', (W, H), (255, 250, 235, int(255 * (1 - t / .15)))))
    a1, a2, a3 = ease((t - .1) / .3), ease((t - .8) / .3), ease((t - 1.8) / .3)
    put(out, 'Bu arada çətir.az çətiri:', 300, 52, NAVY, 'sans_m', a1, shadow=False)
    put(out, 'Gün 365.', 380, 160, RED, 'serif', a2, 30 * (1 - a2), shadow=False)
    put(out, 'Hələ də ayaqdadır.', 575, 66, NAVY, 'serif_i', a3, 20 * (1 - a3), shadow=False)
    return out


def s_end(t):
    im = Image.new('RGBA', (W, H), CREAM)
    a1, a2, a3 = ease(t / .35), ease((t - .45) / .35), ease((t - .9) / .4)
    icon = A['icon']
    s = back(t / .5)
    if s > 0:
        ic = icon.resize((max(1, int(icon.width * s)), max(1, int(icon.height * s))), Image.Resampling.BICUBIC)
        im.alpha_composite(ic, ((W - ic.width) // 2, 470 - ic.height // 2))
    put(im, 'Küləyə davamlı.', 780, 96, NAVY, alpha=a1, rise=25 * (1 - a1), shadow=False)
    put(im, 'Bir dəfəlik deyil.', 900, 96, RED, alpha=a2, rise=25 * (1 - a2), shadow=False)
    if a3 > 0:
        ImageDraw.Draw(im).line((440, 1100, 640, 1100), fill=(182, 138, 61, int(255 * a3)), width=3)
    put(im, 'çətir.az', 1140, 120, NAVY, alpha=a3, shadow=False)
    put(im, 'Tezliklə Bakıda  ·  Sifariş: Direct', 1310, 34, NAVY, 'sans', alpha=a3, shadow=False)
    return im


def make_icon():
    im = Image.new('RGBA', (W * C.S, H * C.S), (0, 0, 0, 0))
    C.umbrella(ImageDraw.Draw(im), 540, 900, 300, eyes='cool', mouth='grin', **HERO)
    im = C.finish(im)
    im = im.crop(im.getbbox())
    return im.resize((300, round(im.height * 300 / im.width)), Image.Resampling.LANCZOS)


def frame(n):
    t = n / FPS
    if t < DAYS[0][0]:
        im = s_title(t)
    elif t < TWIST[0]:
        k = next(i for i, d in enumerate(DAYS) if d[0] <= t < d[1])
        lt = t - DAYS[k][0]
        im = [s_day1, s_day2, s_day3, s_day4][k](lt)
        day_text(im, k, lt)
    elif t < END[0]:
        im = s_twist(t - TWIST[0])
    else:
        im = s_end(t - END[0])
    return im.convert('RGB')


def video():
    proc = subprocess.Popen([FF, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
                             '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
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
    cues = [(OUT / 'audio/wind-flip.mp3', 5.45, .8),
            (OUT / 'audio/trash.mp3', 10.7, .8),
            (OUT / 'audio/umbrella.mp3', 13.6, .9),
            (OUT / 'audio/sparkle.mp3', 17.35, .5)]
    inputs = ['-i', TMP / 'picture.mp4', '-i', OUT / 'audio/music.mp3',
              '-stream_loop', '-1', '-i', RAIN, '-ss', '6', '-i', PLAYFUL]
    T = TWIST[0]
    parts = [
        # sad violin for the diary, cut with a short fade just before the twist
        f'[1:a]atrim=duration={T},asetpts=PTS-STARTPTS,volume=0.7,'
        f'afade=t=out:st={T - 0.5}:d=0.45,apad,atrim=duration={DUR}[sad]',
        # rain under the sad part only
        f'[2:a]atrim=duration={T},asetpts=PTS-STARTPTS,volume=0.22,afade=t=in:st=1.8:d=0.6,'
        f'afade=t=out:st={T - 0.5}:d=0.4,apad,atrim=duration={DUR}[rain]',
        # upbeat music from the twist to the end
        f'[3:a]atrim=duration={DUR - T},asetpts=PTS-STARTPTS,volume=0.6,'
        f'afade=t=in:d=0.05,afade=t=out:st={DUR - T - 1}:d=1,adelay={int(T * 1000)}:all=1[fun]',
    ]
    labels = ['[sad]', '[rain]', '[fun]']
    for i, (f, t, g) in enumerate(cues):
        inputs += ['-i', f]
        parts.append(f'[{i + 4}:a]aformat=sample_rates=44100:channel_layouts=stereo,'
                     f'volume={g},adelay={int(t * 1000)}:all=1[c{i}]')
        labels.append(f'[c{i}]')
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                 'loudnorm=I=-14:TP=-2:LRA=9,alimiter=limit=0.85:level=false,'
                 'aformat=sample_rates=48000:channel_layouts=stereo[a]')
    subprocess.run([FF, '-hide_banner', '-loglevel', 'warning', '-y', *inputs,
                    '-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[a]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                    '-t', str(DUR), '-movflags', '+faststart', OUT / 'ucuz-cetir.mp4'], check=True)


def extras():
    im = s_day4(1.5)
    put(im, 'Ucuz çətirin', 300, 104, CREAM, x=110)
    put(im, 'gündəliyi', 420, 140, GOLD, x=110)
    put(im, 'Gün 4: Son.', 610, 54, CREAM, 'mono', x=110)
    im.convert('RGB').save(OUT / 'cover.jpg', quality=95, subsampling=0)
    (OUT / 'caption.txt').write_text(
        'Ucuz çətirin gündəliyi 📓☔\n'
        'Gün 1: alındı. Gün 2: Xəzri. Gün 3: unuduldu. Gün 4: son. 🥲\n\n'
        'Sənin neçə çətirin bu yolu keçib? Şərhdə yaz 👇\n\n'
        'çətir.az — küləyə davamlı, bir dəfəlik deyil.\n'
        'Tezliklə Bakıda · 📩 Sifariş: WhatsApp / Direct\n\n'
        '#cetiraz #çətir #xəzri #bakı #yağış #bakıküləyi #azərbaycan #yumor #cizgifilm #reels\n',
        encoding='utf-8')


def verify():
    p = json.loads(subprocess.run([PROBE, '-v', 'error', '-show_streams', '-show_format', '-of',
                                   'json', OUT / 'ucuz-cetir.mp4'], capture_output=True,
                                  text=True, check=True).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video')
    assert (v['width'], v['height'], v['r_frame_rate']) == (W, H, '30/1')
    print('duration', p['format']['duration'], 'frames', v.get('nb_frames'))
    checks = [1.9, 4.5, 5.5, 6.6, 10.2, 12.0, 15.8, 19.5]
    sheet = Image.new('RGB', (5 * 216, 2 * 400), NAVY)
    for i, s in enumerate(checks):
        f = TMP / f'check_{s}.png'
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(s), '-i',
                        OUT / 'ucuz-cetir.mp4', '-frames:v', '1', f], check=True)
        sheet.paste(Image.open(f).resize((216, 384)), ((i % 5) * 216, (i // 5) * 400 + 8))
    sheet.paste(Image.open(OUT / 'cover.jpg').resize((216, 384)), (3 * 216, 408))
    sheet.save(TMP / 'contact.jpg', quality=92)


if __name__ == '__main__':
    prepare()
    A['icon'] = make_icon()
    extras()
    video()
    audio()
    verify()
