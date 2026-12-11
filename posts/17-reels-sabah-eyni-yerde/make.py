#!/usr/bin/env python3
""""Sabah, eyni yerdə" — dramatic cartoon reel (35 s, 1080x1920, 30 fps). Run ./build.sh.

 0.0– 5.0  1987, Bulvar, rain: he gives his umbrella to a girl. "Sabah. Eyni yerdə."
 5.0– 9.0  Next day: he waits. "Gəlmədi."
 9.0–18.0  Years montage 1988→2021: hair greys, tree grows, Flame Towers rise (2012+)
18.0–24.0  2024, the last rain; music stops; the umbrella appears over him
24.0–30.0  She is back: "Bağışla… Bir az gecikdim."
30.0–35.0  End card: "Bəzi çətirlər geri qayıdır." çətir.az
The 1987 part is sepia and colour returns as the years pass.
All art is drawn here + ../16-reels-ucuz-cetir/cartoon.py. Audio: ElevenLabs music.
"""
import json
import math
import os
from pathlib import Path
import random
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / '16-reels-ucuz-cetir'))
import cartoon as C  # noqa: E402
from people import man, woman  # noqa: E402

ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
W, H, FPS, DUR = 1080, 1920, 30, 35.0
N = int(DUR * FPS)
S = C.S
CREAM, NAVY, GOLD, RED = (245, 239, 227), (31, 42, 74), (214, 172, 92), (158, 27, 44)
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
FF = os.environ.get('FFMPEG', '/opt/homebrew/bin/ffmpeg')
PROBE = os.environ.get('FFPROBE', '/opt/homebrew/bin/ffprobe')
RAIN = ROOT / 'posts/04-reels-gozunu-yum/rain.mp3'
UMB = dict(body=(150, 26, 46), edge=(72, 10, 26), nar=True, eyes='none', mouth='none')
YEARS = [1988, 1993, 1998, 2003, 2008, 2013, 2017, 2021]
MONTAGE = (9.0, 18.0)
MX = 360            # man sits here on the bench
SEAT = 1400         # bench seat height
_fonts = {}
A = {}


# ---------------------------------------------------------------- helpers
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


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


def lerpc(a, b, u):
    return tuple(int(lerp(x, y, u)) for x, y in zip(a, b))


def put(im, msg, y, size, color, kind='serif', alpha=1.0, rise=0.0, shadow=True):
    if alpha <= 0 or not msg:
        return
    f = font(size, kind)
    L = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(L)
    tw = d.textlength(msg, font=f)
    x = (W - tw) / 2
    assert x >= 60, (msg, tw)
    a = int(255 * alpha)
    if shadow:
        Sh = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(Sh).text((x, y + rise + 3), msg, font=f, fill=(0, 0, 0, int(a * .75)))
        im.alpha_composite(Sh.filter(ImageFilter.GaussianBlur(10)))
    d.text((x, y + rise), msg, font=f, fill=(*color, a))
    im.alpha_composite(L)


def window(t, a, b, fin=.35, fout=.3):
    """Alpha for text visible between a and b."""
    return min(ease((t - a) / fin), 1 - ease((t - (b - fout)) / fout))


# ---------------------------------------------------------------- characters
def cam(im2x, z=1.3, fx=520, fy=1060):
    """Camera: crop the 2x canvas around (fx, fy) at zoom z and downscale to 1080x1920."""
    cw, ch = W / z, H / z
    x0 = min(max(fx - cw / 2, 0), W - cw)
    y0 = min(max(fy - ch / 2, 0), H - ch)
    return im2x.resize((W, H), Image.Resampling.LANCZOS,
                       box=(x0 * S, y0 * S, (x0 + cw) * S, (y0 + ch) * S)).convert('RGBA')


def umbrella_at(d, hx, hy, r=230, tilt=0.0):
    """Umbrella whose shaft is gripped at (hx, hy)."""
    C.umbrella(d, hx, hy - .85 * 1.25 * r, r, tilt=tilt, **UMB)
    return (hx - r, hx + r, hy - .85 * 1.25 * r)


# ---------------------------------------------------------------- set
def bg(year):
    """Bulvar at dusk; tree grows and Flame Towers appear after 2012."""
    u = (year - 1987) / (2024 - 1987)
    im = C.vgrad((34, 44, 78), (98, 92, 126), 0, 1180)
    d = ImageDraw.Draw(im)
    if year >= 2012:
        for x, w, h in ((560, 110, 470), (690, 140, 600), (850, 110, 430)):
            base = 1185
            d.polygon(C.sc([(x, base), (x + w, base), (x + w * .9, base - h * .6), (x + w * .55, base - h),
                            (x + w * .15, base - h * .55)]), fill=(52, 44, 84))
            for k in range(7):
                yy = base - 30 - k * h * .12
                d.line(C.sc([(x + 14, yy), (x + w - 14, yy - 8)]), fill=(255, 150, 90), width=3 * S)
    else:  # older, low skyline
        rnd = random.Random(year // 10)
        x = 420
        while x < W:
            w = rnd.randint(70, 140)
            hgt = rnd.randint(60, 180)
            d.rectangle(C.sc([(x, 1185 - hgt), (x + w, 1185)]), fill=(50, 50, 80))
            x += w + 10
    d.rectangle(C.sc([(0, 1180), (W, 1300)]), fill=(36, 70, 96))
    for k in range(3):
        y0 = 1210 + k * 30
        d.line(C.sc([(x, y0 + 6 * math.sin(x / 50 + k)) for x in range(0, W + 20, 20)]),
               fill=(80, 120, 150), width=3 * S)
    d.rectangle(C.sc([(0, 1290), (W, 1300)]), fill=(200, 196, 184))
    for x in range(20, W, 110):
        d.rectangle(C.sc([(x, 1290), (x + 16, 1340)]), fill=(200, 196, 184))
    d.rectangle(C.sc([(0, 1340), (W, H)]), fill=(84, 82, 92))
    for x in range(-200, W, 160):
        d.line(C.sc([(x, 1340), (x + 260, H)]), fill=(74, 72, 82), width=3 * S)
    # tree (grows)
    g = lerp(.45, 1.0, u)
    tx = 900
    d.rectangle(C.sc([(tx - 18 * g, 1560 - 520 * g), (tx + 18 * g, 1560)]), fill=(70, 50, 40))
    for dx, dy, r in ((0, -560, 150), (-110, -480, 120), (110, -470, 120), (-50, -650, 110), (70, -640, 110)):
        C.circle(d, tx + dx * g, 1560 + dy * g, r * g, fill=(46, 84, 64))
    # lamp
    d.rectangle(C.sc([(110, 760), (126, 1560)]), fill=(48, 48, 58))
    C.circle(d, 118, 750, 26, fill=(255, 226, 150))
    glow = Image.new('RGBA', im.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    C.circle(gd, 118, 750, 160, fill=(255, 210, 130, 60))
    gd.ellipse(C.sc([(-120, 1520), (520, 1640)]), fill=(255, 210, 130, 40))
    im = im.convert('RGBA')
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(30)))
    # bench
    d = ImageDraw.Draw(im)
    for y in (1230, 1290):
        d.rounded_rectangle(C.sc([(200, y), (720, y + 26)]), radius=8 * S, fill=(120, 80, 50))
    d.rounded_rectangle(C.sc([(190, SEAT), (730, SEAT + 28)]), radius=8 * S, fill=(136, 92, 58))
    for x in (230, 660):
        d.rectangle(C.sc([(x, SEAT + 28), (x + 20, 1560)]), fill=(40, 40, 46))
    return im.convert('RGB')


def rain(d, t, shelters=(), n=130, speed=1900, heavy=1.0):
    rnd = random.Random(21)
    for _ in range(int(n * heavy)):
        x0, y0, ln = rnd.uniform(-100, W + 100), rnd.uniform(0, H), rnd.uniform(40, 80)
        y = (y0 + t * speed) % (H + 100) - 100
        x = (x0 - t * speed * .12) % (W + 200) - 100
        if any(a < x < b and y + ln > top for a, b, top in shelters):
            continue
        d.line(C.sc([(x, y), (x - ln * .12, y + ln)]), fill=(196, 208, 232), width=3 * S)


def grade(im, sep):
    """Blend toward warm sepia by sep (0..1)."""
    if sep <= 0:
        return im
    a = np.asarray(im.convert('RGB')).astype(np.float32)
    g = a @ np.array([.299, .587, .114], dtype=np.float32)
    sp = np.stack([g * 1.07 + 18, g * .95 + 6, g * .78 - 4], -1)
    out = a * (1 - sep) + np.clip(sp, 0, 255) * sep
    return Image.fromarray(out.astype(np.uint8)).convert('RGBA')


def subtitle(im, msg, t, a, b, color=CREAM, y=1700):
    put(im, msg, y, 62, color, 'serif_i', window(t, a, b))


# ---------------------------------------------------------------- scenes
def s1(t):  # 1987
    im = A['bg'][1987].copy().convert('RGBA')
    d = ImageDraw.Draw(im)
    give = ease((t - 2.0) / .6)
    leave = ease((t - 4.1) / .9)
    wx = lerp(1250, MX + 330, ease((t - .4) / 1.4)) + 700 * leave
    walk = t * 9 if (t < 1.8 or t > 4.1) else 0
    shelters = []
    if give < 1:
        hand = (lerp(MX + 90, wx - 80, give), lerp(1170, 1190, give))
        woman(d, wx, 0, walk, cover=t < 2.3, mood='surprised' if t > 1.6 else 'neutral')
        man(d, MX, 0, hold=hand, mood='smile' if t > 1.9 else 'neutral')
        shelters.append(umbrella_at(d, *hand, tilt=10 * give))
    else:
        man(d, MX, 0, mood='smile' if t < 4.3 else 'sad')
        hand = (wx - 80, 1190)
        woman(d, wx, 0, walk, hold=hand, mood='smile')
        shelters.append(umbrella_at(d, *hand))
    rain(d, t, shelters)
    out = grade(cam(im), 1.0)
    put(out, '1987', 300, 120, GOLD, 'serif', window(t, .1, 5.0))
    put(out, 'Bakı. Bulvar. Yağış.', 450, 52, CREAM, 'sans_m', window(t, .4, 5.0))
    subtitle(out, '«Al. Sabah qaytararsan.»', t, 2.2, 3.7)
    subtitle(out, '«Sabah. Eyni yerdə.»', t, 3.7, 5.0, GOLD)
    return out


def s2(t):  # next day
    im = A['bg'][1987].copy().convert('RGBA')
    d = ImageDraw.Draw(im)
    man(d, MX, .02, mood='sad')
    rain(d, t + 5)
    out = grade(cam(im), .92)
    put(out, 'Ertəsi gün.', 330, 92, CREAM, 'serif', window(t, .1, 4.0))
    put(out, 'Gəlmədi.', 1650, 110, CREAM, 'serif', window(t, 1.9, 4.0, .6))
    return out


def s3(t):  # years
    D = MONTAGE[1] - MONTAGE[0]
    k = min(len(YEARS) - 1, int(t / (D / len(YEARS))))
    year = YEARS[k]
    age = (year - 1987) / (2024 - 1987)
    im = A['bg'][year].copy().convert('RGBA')
    d = ImageDraw.Draw(im)
    man(d, MX, age, mood='sad', cane=age > .7)
    rain(d, t + 9 + k)
    sep = lerp(.85, .1, k / (len(YEARS) - 1))
    out = grade(cam(im), sep)
    lt = t - k * D / len(YEARS)
    put(out, str(year), 290, 150, GOLD, 'serif', 1.0, 18 * (1 - ease(lt / .2)))
    put(out, 'Hər yağışda gəldi.', 1660, 66, CREAM, 'serif_i', window(t, .4, 4.6))
    put(out, 'Çətirsiz.', 1660, 80, GOLD, 'serif_i', window(t, 5.0, 9.0))
    return out


def s4(t):  # 2024, the last rain; the umbrella arrives at t = 3.0
    im = A['bg'][2024].copy().convert('RGBA')
    d = ImageDraw.Draw(im)
    arrive = ease((t - 2.6) / 1.0)
    shelters = []
    if arrive > 0:
        wx = lerp(1300, MX + 330, arrive)
        hand = (wx - 90, 1190)
        man(d, MX, 1.0, mood='surprised' if arrive > .7 else 'sad', cane=True)
        woman(d, wx, 1.0, walk=t * 7 if arrive < 1 else 0, hold=hand, mood='cry_smile')
        shelters.append(umbrella_at(d, *hand, r=260, tilt=-12 * arrive))
    else:
        man(d, MX, 1.0, mood='closed' if t > 1.2 else 'sad', cane=True)
    rain(d, t + 18, shelters, heavy=1.4)
    out = grade(cam(im), .08)
    put(out, '2024', 300, 150, GOLD, 'serif', window(t, .1, 2.4))
    put(out, 'Son yağış.', 470, 58, CREAM, 'sans_m', window(t, .6, 2.4))
    return out


def s5(t):  # she is back; slow pull-back
    im = A['bg'][2024].copy().convert('RGBA')
    d = ImageDraw.Draw(im)
    wx = MX + 330
    hand = (wx - 90, 1190)
    man(d, MX, 1.0, mood='cry_smile', cane=True)
    woman(d, wx, 1.0, hold=hand, mood='cry_smile')
    sh = umbrella_at(d, *hand, r=260, tilt=-12)
    rain(d, t + 24, [sh], heavy=1.2)
    out = cam(im, lerp(1.5, 1.12, smooth(t / 6)), 540, lerp(1150, 1060, smooth(t / 6)))
    subtitle(out, '«Bağışla…»', t, .3, 2.0)
    subtitle(out, '«Bir az gecikdim.»', t, 2.0, 4.2, GOLD)
    return out


def s6(t):  # end card
    im = Image.new('RGBA', (W, H), CREAM)
    a1, a2, a3 = ease(t / .5), ease((t - .7) / .5), ease((t - 1.6) / .5)
    s = ease(t / .6)
    ic = A['icon']
    if s > 0:
        ic2 = ic.resize((max(1, int(ic.width * s)), max(1, int(ic.height * s))), Image.Resampling.BICUBIC)
        im.alpha_composite(ic2, ((W - ic2.width) // 2, 430 - ic2.height // 2))
    put(im, 'Bəzi çətirlər', 740, 110, NAVY, alpha=a1, rise=25 * (1 - a1), shadow=False)
    put(im, 'geri qayıdır.', 870, 110, RED, alpha=a2, rise=25 * (1 - a2), shadow=False)
    if a3 > 0:
        ImageDraw.Draw(im).line((440, 1080, 640, 1080), fill=(182, 138, 61, int(255 * a3)), width=3)
    put(im, 'çətir.az', 1120, 120, NAVY, alpha=a3, shadow=False)
    put(im, 'İllərlə yanında.', 1290, 50, NAVY, 'serif_i', alpha=a3, shadow=False)
    put(im, 'Tezliklə Bakıda', 1400, 32, NAVY, 'sans', alpha=a3, shadow=False)
    return im


SCENES = [(0, 5, s1), (5, 9, s2), (9, 18, s3), (18, 24, s4), (24, 30, s5), (30, 35, s6)]
XF = .4


def frame(n):
    t = n / FPS
    k = next(i for i, (a, b, _) in enumerate(SCENES) if a <= t < b or i == len(SCENES) - 1)
    a, b, f = SCENES[k]
    im = f(t - a)
    if k + 1 < len(SCENES) and t > b - XF:
        na, nb, nf = SCENES[k + 1]
        im = Image.blend(im, nf(0.0), smooth((t - (b - XF)) / XF))
    return im.convert('RGB')


# ---------------------------------------------------------------- build
def prepare():
    TMP.mkdir(exist_ok=True)
    A['bg'] = {y: bg(y) for y in [1987, *YEARS, 2024]}
    ic = Image.new('RGBA', (W * S, H * S), (0, 0, 0, 0))
    C.umbrella(ImageDraw.Draw(ic), 540, 900, 300, **UMB)
    ic = C.finish(ic)
    ic = ic.crop(ic.getbbox())
    A['icon'] = ic.resize((260, round(ic.height * 260 / ic.width)), Image.Resampling.LANCZOS)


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
    # music silenced for "the last rain" (18.3–21.0), back as the umbrella opens over him
    mus = ('[1:a]apad,atrim=duration=35,asetpts=PTS-STARTPTS,volume=0.75,'
           "volume='if(between(t,18.3,21.0),0,if(between(t,17.6,18.3),(18.3-t)/0.7,"
           "if(between(t,21.0,22.0),(t-21.0),1)))':eval=frame,"
           'afade=t=out:st=33.5:d=1.5[m]')
    rn = ('[2:a]atrim=duration=35,asetpts=PTS-STARTPTS,'
          "volume='0.22+0.28*between(t,18,21)-0.12*between(t,30,35)':eval=frame,"
          'afade=t=in:d=0.5,afade=t=out:st=32:d=2[r]')
    cues = [(OUT / 'audio/umbrella.mp3', 20.95, .9), (OUT / 'audio/sparkle.mp3', 30.2, .4)]
    inputs = ['-i', TMP / 'picture.mp4', '-i', OUT / 'audio/music.mp3', '-stream_loop', '-1', '-i', RAIN]
    parts, labels = [mus, rn], ['[m]', '[r]']
    for i, (f, t, g) in enumerate(cues):
        inputs += ['-i', f]
        parts.append(f'[{i + 3}:a]aformat=sample_rates=44100:channel_layouts=stereo,'
                     f'volume={g},adelay={int(t * 1000)}:all=1[c{i}]')
        labels.append(f'[c{i}]')
    parts.append(f"{''.join(labels)}amix=inputs={len(labels)}:duration=first:normalize=0,"
                 'loudnorm=I=-15:TP=-2:LRA=11,alimiter=limit=0.85:level=false,'
                 'aformat=sample_rates=48000:channel_layouts=stereo[a]')
    r = subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', *inputs,
                        '-filter_complex', ';'.join(parts), '-map', '0:v', '-map', '[a]',
                        '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000',
                        '-t', str(DUR), '-movflags', '+faststart', OUT / 'sabah-eyni-yerde.mp4'],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def extras():
    im = s5(5.0)
    put(im, '«Sabah.', 100, 116, CREAM)
    put(im, 'Eyni yerdə.»', 225, 116, GOLD)
    put(im, '1987 — 2024', 375, 46, CREAM, 'sans_m')
    im.convert('RGB').save(OUT / 'cover.jpg', quality=95, subsampling=0)
    (OUT / 'caption.txt').write_text(
        '1987. Bakı. Bulvar. Yağış. ☔\n'
        '«Al. Sabah qaytararsan.» — «Sabah. Eyni yerdə.»\n\n'
        'O, 37 il hər yağışda həmin skamyaya gəldi. Çətirsiz.\n'
        'Sona qədər bax… 🥹\n\n'
        'Sən 37 il gözləyərdin? 👇\n\n'
        'çətir.az — Bəzi çətirlər geri qayıdır. İllərlə yanında.\n'
        'Tezliklə Bakıda · 📩 Sifariş: WhatsApp / Direct\n\n'
        '#cetiraz #çətir #bakı #bulvar #yağış #sevgi #hekayə #azərbaycan #cizgifilm #reels\n',
        encoding='utf-8')


def verify():
    p = json.loads(subprocess.run([PROBE, '-v', 'error', '-show_streams', '-show_format', '-of',
                                   'json', OUT / 'sabah-eyni-yerde.mp4'], capture_output=True,
                                  text=True, check=True).stdout)
    v = next(s for s in p['streams'] if s['codec_type'] == 'video')
    assert (v['width'], v['height'], v['r_frame_rate']) == (W, H, '30/1')
    print('duration', p['format']['duration'], 'frames', v.get('nb_frames'))
    checks = [1.0, 2.4, 4.5, 7.5, 11.0, 16.5, 19.5, 22.5, 27.5, 33.0]
    sheet = Image.new('RGB', (5 * 216, 2 * 400), NAVY)
    for i, s in enumerate(checks):
        f = TMP / f'check_{s}.png'
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', str(s), '-i',
                        OUT / 'sabah-eyni-yerde.mp4', '-frames:v', '1', f], check=True)
        sheet.paste(Image.open(f).resize((216, 384)), ((i % 5) * 216, (i // 5) * 400 + 8))
    sheet.save(TMP / 'contact.jpg', quality=92)


if __name__ == '__main__':
    prepare()
    extras()
    video()
    audio()
    verify()
