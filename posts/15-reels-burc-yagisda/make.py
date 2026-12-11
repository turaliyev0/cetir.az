#!/usr/bin/env python3
""""Yağış yağanda bürcün nə edir?" reel (25.5 s, 1080x1920, 30 fps). Run ./build.sh.

 0.0– 2.0  Hook (navy + rain): "Yağış yağanda bürcün nə edir?"
 2.0–23.0  12 signs x 1.75 s: umbrella photo, sign name, one funny line
23.0–25.5  End card: "Səninki düz çıxdı?" + çətir.az
Frames are drawn with Pillow and piped into ffmpeg. Audio: ElevenLabs music
(audio/music.mp3) + ElevenLabs SFX copied from reel 14. Sources are read-only.
"""
import json
import math
import os
from pathlib import Path
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
W, H, FPS = 1080, 1920, 30
HOOK, SIGN, END = 2.0, 1.75, 2.5
DUR = HOOK + 12 * SIGN + END
N = int(round(DUR * FPS))
CREAM, NAVY, GOLD = (245, 239, 227), (31, 42, 74), (214, 172, 92)
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
FF = os.environ.get('FFMPEG', '/opt/homebrew/bin/ffmpeg')
PROBE = os.environ.get('FFPROBE', '/opt/homebrew/bin/ffprobe')
RAW = ROOT / 'posts/05-burcler/raw'
SIGNS = [
    ('01-qoc', 'Qoç', 'Yağışla dava edir.', 'Çətiri sonra açır.'),
    ('02-bugha', 'Buğa', 'Çətirini heç kimə', 'vermir. Heç vaxt.'),
    ('03-ekizler', 'Əkizlər', 'İki çətiri var.', 'İkisi də evdə qalıb.'),
    ('04-xerceng', 'Xərçəng', 'Hamını öz çətirinin', 'altına yığır.'),
    ('05-shir', 'Şir', 'Bu çətir deyil.', 'Tacdır.'),
    ('06-qiz', 'Qız', 'Çətirini qatlamadan', 'evə girmir.'),
    ('07-terezi', 'Tərəzi', 'Hansı çətiri götürsün?', '20 dəqiqədir seçir.'),
    ('08-eqreb', 'Əqrəb', '«Bir dəqiqəlik ver?»', 'Baxışı kifayətdir.'),
    ('09-oxatan', 'Oxatan', 'Çətirsiz çıxıb.', '«Macəradır!»'),
    ('10-oglaq', 'Oğlaq', 'Proqnozu 3 gün', 'əvvəl yoxlayıb.'),
    ('11-dolca', 'Dolça', 'Çətiri açmır.', 'Yağışı müşahidə edir.'),
    ('12-baliqlar', 'Balıqlar', 'Çətir əlində,', 'fikri buludlarda.'),
]
_fonts = {}
A = {}


def font(size, kind='serif'):
    key = (size, kind)
    if key not in _fonts:
        path, idx = {'serif': (SERIF, 0), 'sans': (SANS, 7), 'sans_m': (SANS, 10)}[kind]
        _fonts[key] = ImageFont.truetype(path, size, index=idx)
    return _fonts[key]


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def layer():
    return Image.new('RGBA', (W, H), (0, 0, 0, 0))


def put(im, msg, y, size, color, kind='serif', alpha=1.0, rise=0.0, shadow=True):
    if alpha <= 0:
        return
    f = font(size, kind)
    L = layer()
    d = ImageDraw.Draw(L)
    tw = d.textlength(msg, font=f)
    x = (W - tw) / 2
    assert x >= 60, (msg, tw)
    a = int(255 * alpha)
    if shadow:
        S = layer()
        ImageDraw.Draw(S).text((x, y + rise + 3), msg, font=f, fill=(0, 0, 0, int(a * .6)))
        im.alpha_composite(S.filter(ImageFilter.GaussianBlur(9)))
    d.text((x, y + rise), msg, font=f, fill=(*color, a))
    im.alpha_composite(L)


def wash(y0, y1, strength):
    ys = np.arange(H)
    dist = np.abs(ys - (y0 + y1) / 2) / ((y1 - y0) / 2)
    col = np.where(dist < 1, strength * (.5 + .5 * np.cos(np.pi * np.minimum(dist, 1))), 0)
    im = Image.new('RGBA', (W, H), (0, 0, 0))
    im.putalpha(Image.fromarray(np.repeat(col[:, None], W, 1).astype(np.uint8), 'L'))
    return im


def load_sign(name):
    with Image.open(RAW / f'{name}.png') as src:
        im = ImageOps.exif_transpose(src).convert('RGB')
    w, h = im.size
    cw = h * 9 / 16
    x0 = (w - cw) / 2
    return im.resize((1350, 2400), Image.Resampling.LANCZOS, box=(x0, 0, x0 + cw, h))


def rain_layer(seed, n, length, alpha, width):
    rnd = random.Random(seed)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    for _ in range(n):
        x, y = rnd.uniform(-100, W + 100), rnd.uniform(0, H)
        ln = rnd.uniform(*length)
        d.line((x, y, x - ln * .18, y + ln), fill=(220, 230, 255, rnd.randint(*alpha)), width=width)
    return L


def prepare():
    TMP.mkdir(exist_ok=True)
    A['signs'] = [load_sign(s[0]) for s in SIGNS]
    A['rain'] = [(rain_layer(1, 140, (50, 90), (40, 80), 2), 2400),
                 (rain_layer(2, 70, (90, 150), (60, 110), 3), 3300)]
    A['wash_top'] = wash(120, 620, 125)
    A['wash_bot'] = wash(1330, 1900, 150)


def rain(im, t, k=1.0):
    for L, speed in A['rain']:
        off = int((t * speed) % H)
        shifted = Image.new('RGBA', (W, H))
        shifted.paste(L, (int(-off * .18) % 40 - 20, off - H))
        shifted.paste(L, (int(-off * .18) % 40 - 20, off))
        if k < 1:
            shifted.putalpha(shifted.getchannel('A').point(lambda v: int(v * k)))
        im.alpha_composite(shifted)


def s_hook(t):
    im = Image.new('RGBA', (W, H), NAVY)
    rain(im, t)
    a1, a2, a3 = ease(t / .3), ease((t - .35) / .3), ease((t - .9) / .3)
    put(im, 'Yağış yağanda', 700, 92, CREAM, alpha=a1, rise=30 * (1 - a1))
    put(im, 'bürcün', 830, 150, GOLD, alpha=a2, rise=30 * (1 - a2))
    put(im, 'nə edir?', 1010, 150, CREAM, alpha=a2, rise=30 * (1 - a2))
    put(im, 'Özünü tap', 1260, 44, CREAM, 'sans_m', alpha=a3)
    return im


def s_sign(i, t):
    _, name, l1, l2 = SIGNS[i]
    big = A['signs'][i]
    # punch-in on the cut, then slow push
    z = 1.0 + .06 * (1 - ease(t / .25)) + .04 * t / SIGN
    cw, ch = big.width / z, big.height / z
    x0, y0 = (big.width - cw) / 2, (big.height - ch) / 2
    im = big.resize((W, H), Image.Resampling.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch)).convert('RGBA')
    rain(im, t + i * .37, .7)
    im.alpha_composite(A['wash_top'])
    im.alpha_composite(A['wash_bot'])
    put(im, f'{i + 1}/12', 230, 38, GOLD, 'sans_m')
    put(im, name, 300, 140, CREAM)
    a1, a2 = ease((t - .12) / .18), ease((t - .3) / .18)
    put(im, l1, 1480, 70, CREAM, alpha=a1, rise=20 * (1 - a1))
    put(im, l2, 1580, 70, GOLD if i % 2 else CREAM, alpha=a2, rise=20 * (1 - a2))
    return im


def s_end(t):
    im = Image.new('RGBA', (W, H), CREAM)
    a1, a2, a3 = ease(t / .35), ease((t - .5) / .4), ease((t - .9) / .4)
    put(im, 'Səninki', 560, 120, NAVY, alpha=a1, rise=25 * (1 - a1), shadow=False)
    put(im, 'düz çıxdı?', 690, 120, NAVY, alpha=a1, rise=25 * (1 - a1), shadow=False)
    put(im, 'Bürcünü şərhdə yaz', 880, 48, (158, 27, 44), 'sans_m', alpha=a2, shadow=False)
    if a3 > 0:
        L = layer()
        ImageDraw.Draw(L).line((440, 1100, 640, 1100), fill=(182, 138, 61, int(255 * a3)), width=3)
        im.alpha_composite(L)
    put(im, 'çətir.az', 1150, 110, NAVY, alpha=a3, shadow=False)
    put(im, '12 bürc — 12 çətir  ·  Tezliklə Bakıda', 1310, 34, NAVY, 'sans', alpha=a3, shadow=False)
    return im


def frame(n):
    t = n / FPS
    if t < HOOK:
        im = s_hook(t)
    elif t < HOOK + 12 * SIGN:
        i = int((t - HOOK) // SIGN)
        im = s_sign(i, t - HOOK - i * SIGN)
    else:
        im = s_end(t - HOOK - 12 * SIGN)
    return im.convert('RGB')


def video():
    proc = subprocess.Popen([FF, '-hide_banner', '-loglevel', 'error', '-y', '-f', 'rawvideo',
                             '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                             '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
                             '-pix_fmt', 'yuv420p', '-color_primaries', 'bt709',
                             '-color_trc', 'bt709', '-colorspace', 'bt709',
                             str(TMP / 'picture.mp4')], stdin=subprocess.PIPE)
    for n in range(N):
        if n % 90 == 0:
            print(f'frame {n}/{N}', flush=True)
        proc.stdin.write(frame(n).tobytes())
    proc.stdin.close()
    assert proc.wait() == 0


def audio():
    cues = [(OUT / 'audio/umbrella.mp3', HOOK - .05, .7),
            (OUT / 'audio/sparkle.mp3', HOOK + 12 * SIGN - .1, .5)]
    inputs = ['-i', TMP / 'picture.mp4', '-i', OUT / 'audio/music.mp3']
    parts = [f'[1:a]apad,atrim=duration={DUR},asetpts=PTS-STARTPTS,volume=0.6,'
             f'afade=t=out:st={DUR - 1.2}:d=1.2[m]']
    labels = ['[m]']
    for i, (f, t, g) in enumerate(cues):
        inputs += ['-i', f]
        parts.append(f'[{i + 2}:a]aformat=sample_rates=44100:channel_layouts=stereo,'
                     f'volume={g},adelay={int(t * 1000)}:all=1[c{i}]')
        labels.append(f'[c{i}]')
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                 'loudnorm=I=-14:TP=-1.5:LRA=9,alimiter=limit=0.87:level=false,aformat=sample_rates=48000:channel_layouts=stereo[a]')
    subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', *inputs,
                    '-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[a]',
                    '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                    '-t', str(DUR), '-movflags', '+faststart', OUT / 'burc-yagisda.mp4'], check=True)


def extras():
    big = A['signs'][7].resize((W, H), Image.Resampling.LANCZOS).convert('RGBA')
    rain(big, .4, .7)
    big.alpha_composite(A['wash_top'])
    big.alpha_composite(wash(1250, 1900, 170))
    put(big, 'Yağış yağanda', 260, 84, CREAM)
    put(big, 'bürcün nə edir?', 370, 112, GOLD)
    put(big, '12 bürc — 12 xasiyyət', 1500, 54, CREAM, 'sans_m')
    put(big, 'çətir.az', 1640, 60, CREAM)
    big.convert('RGB').save(OUT / 'cover.jpg', quality=95, subsampling=0)
    (OUT / 'caption.txt').write_text(
        'Yağış yağanda bürcün nə edir? ☔\n'
        'Qoç yağışla dava edir, Tərəzi hələ çətir seçir, Əqrəbdən isə çətir istəmə 😅\n\n'
        'Səninki düz çıxdı? Bürcünü şərhdə yaz 👇\n'
        'Hansı dostun budur — onu işarələ!\n\n'
        'çətir.az — 12 bürc, 12 orijinal çətir.\n'
        'Tezliklə Bakıda · 📩 Sifariş: WhatsApp / Direct\n\n'
        '#cetiraz #çətir #bürclər #bürc #yağış #bakı #azərbaycan #yumor #reels\n',
        encoding='utf-8')


def verify():
    p = json.loads(subprocess.run([PROBE, '-v', 'error', '-show_streams', '-show_format', '-of',
                                   'json', OUT / 'burc-yagisda.mp4'], capture_output=True,
                                  text=True, check=True).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video')
    assert (v['width'], v['height'], v['r_frame_rate']) == (W, H, '30/1')
    print('duration', p['format']['duration'], 'frames', v.get('nb_frames'))
    checks = [1.6, 3.2, 7.0, 10.5, 14.0, 17.5, 22.5, 25.0]
    sheet = Image.new('RGB', (5 * 216, 2 * 400), NAVY)
    for i, s in enumerate(checks):
        f = TMP / f'check_{s}.png'
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(s), '-i',
                        OUT / 'burc-yagisda.mp4', '-frames:v', '1', f], check=True)
        sheet.paste(Image.open(f).resize((216, 384)), ((i % 5) * 216, (i // 5) * 400 + 8))
    sheet.paste(Image.open(OUT / 'cover.jpg').resize((216, 384)), (3 * 216, 408))
    sheet.save(TMP / 'contact.jpg', quality=92)


if __name__ == '__main__':
    prepare()
    extras()
    video()
    if (OUT / 'audio/music.mp3').exists():
        audio()
    verify()
