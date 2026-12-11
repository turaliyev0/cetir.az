#!/bin/bash
# Rebuild from the 12 original images and the existing rain recording.
# Requires ffmpeg with libx264, Python 3 with Pillow, and the macOS Arial fonts.
# Timing overrides (whole frames): HOOK_FRAMES=60 FLIP_FRAMES=24 END_FRAMES=102 ./build.sh
set -euo pipefail
cd "$(dirname "$0")"
export REEL_DIR="$PWD"
export FFMPEG="${FFMPEG:-$HOME/.local/bin/ffmpeg}"
export REEL_PYTHON="${REEL_PYTHON:-/usr/bin/python3}"
"$REEL_PYTHON" - <<'PY'
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT = Path(os.environ['REEL_DIR'])
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
TMP.mkdir(exist_ok=True)
FF = os.environ['FFMPEG']
if not Path(FF).is_file():
    FF = shutil.which('ffmpeg') or FF
FPS, W, H = 30, 1080, 1920
HOOK = int(os.environ.get('HOOK_FRAMES', '60'))
FLIP = int(os.environ.get('FLIP_FRAMES', '24'))
END = int(os.environ.get('END_FRAMES', '102'))
assert min(HOOK, END) > 0 and FLIP > 1
TOTAL = (HOOK + 12 * FLIP + END) / FPS
FONT = '/System/Library/Fonts/Supplemental/Arial Bold.ttf'
REGULAR = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
font = ImageFont.truetype(FONT, 80)
missing = bytes(font.getmask('\uffff'))
if any(bytes(font.getmask(c)) == missing for c in 'əƏğĞşŞçÇıİöÖüÜ'):
    FONT = REGULAR
font = ImageFont.truetype(FONT, 80)
missing = bytes(font.getmask('\uffff'))
assert all(bytes(font.getmask(c)) != missing for c in 'əƏğĞşŞçÇıİöÖüÜ'), \
    'Font lacks Azerbaijani characters'
NAVY, RED, GOLD, CREAM = '#1f2a4a', '#b81f2e', '#e8b94a', '#f5efe3'
SIGNS = [
    ('01-qoc.png', 'Qoç'), ('02-bugha.png', 'Buğa'),
    ('03-ekizler.png', 'Əkizlər'), ('04-xerceng.png', 'Xərçəng'),
    ('05-shir.png', 'Şir'), ('06-qiz.png', 'Qız'),
    ('07-terezi.png', 'Tərəzi'), ('08-eqreb.png', 'Əqrəb'),
    ('09-oxatan.png', 'Oxatan'), ('10-oglaq.png', 'Oğlaq'),
    ('11-dolca.png', 'Dolça'), ('12-baliqlar.png', 'Balıqlar'),
]
RAW = ROOT / 'posts/05-burcler/raw'
RAIN = ROOT / 'posts/04-reels-gozunu-yum/rain.mp3'
assert all((RAW / name).is_file() for name, _ in SIGNS)
assert RAIN.is_file()

def run(args):
    subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-y', *args], check=True)

def enc():
    return ['-an', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
            '-threads', '4', '-pix_fmt', 'yuv420p', '-r', str(FPS),
            '-video_track_timescale', '15360']

def text(im, message, y, size, fill=CREAM, center=510, regular=False,
         stroke=0, max_width=880):
    # The 510 px center keeps all essential content left of Instagram's controls.
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(REGULAR if regular else FONT, size)
    box = d.textbbox((0, 0), message, font=f, stroke_width=stroke)
    assert box[2] - box[0] <= max_width, (message, box)
    x = center - (box[2] - box[0]) / 2 - box[0]
    d.text((x, y - box[1]), message, font=f, fill=fill,
           stroke_width=stroke, stroke_fill='#111a2d')

def navy_base():
    im = Image.new('RGB', (W, H), NAVY)
    # A quiet vignette rather than a flat digital card.
    g = Image.new('L', (W, H))
    pix = g.load()
    for y in range(H):
        for x in range(W):
            dist = ((x - 510) / 1000) ** 2 + ((y - 880) / 1550) ** 2
            pix[x, y] = min(100, int(56 * dist))
    im.paste(Image.new('RGB', (W, H), '#0c1325'), mask=g)
    return im

BASE = navy_base()
rng = random.Random(19)
drops = [(rng.randrange(-60, W + 100), rng.randrange(H),
          rng.randrange(28, 75), rng.randrange(65, 170)) for _ in range(44)]

def rain_base(t):
    im = BASE.copy()
    d = ImageDraw.Draw(im)
    for x, y, length, speed in drops:
        yy = (y + t * speed) % (H + 140) - 70
        xx = x - (t * speed * .15) % 90
        # Low contrast: falling rain stays behind the typography.
        d.line((xx, yy, xx - 11, yy + length), fill='#344362', width=2)
    return im

def rule(im, y):
    d = ImageDraw.Draw(im)
    d.line((375, y, 480, y), fill=GOLD, width=3)
    d.polygon([(510, y-7), (517, y), (510, y+7), (503, y)], fill=GOLD)
    d.line((540, y, 645, y), fill=GOLD, width=3)

hook_type = Image.new('RGBA', (W, H))
d = ImageDraw.Draw(hook_type)
d.rounded_rectangle((344, 480, 676, 540), radius=30, fill=RED)
text(hook_type, 'BÜRCÜNÜ TAP', 495, 31)
# A drawn pause symbol avoids unsupported emoji glyphs in video text.
d.ellipse((457, 615, 563, 721), outline=GOLD, width=3)
d.rounded_rectangle((491, 646, 502, 690), radius=3, fill=GOLD)
d.rounded_rectangle((519, 646, 530, 690), radius=3, fill=GOLD)
text(hook_type, 'Videonu dayandır', 790, 85)
text(hook_type, 'bürcünün çətiri hansıdır?', 920, 62)
rule(hook_type, 1070)
text(hook_type, '12 bürc  •  12 çətir', 1140, 38, regular=True)
text(hook_type, '@cetir.az', 1380, 40, GOLD)

print('Rendering hook and animated rain...', flush=True)
hook_dir = TMP / 'hook_frames'
hook_dir.mkdir(exist_ok=True)
for n in range(HOOK):
    im = rain_base(n / FPS).convert('RGBA')
    alpha = min(1, n / 6)
    scale = .97 + .03 * min(1, n / 7)
    layer = hook_type.copy()
    layer.putalpha(layer.getchannel('A').point(lambda a: int(a * alpha)))
    layer = layer.resize((round(W * scale), round(H * scale)), Image.Resampling.LANCZOS)
    im.alpha_composite(layer, ((W - layer.width)//2, (H - layer.height)//2))
    im.convert('RGB').save(hook_dir / f'{n:04d}.png')
run(['-framerate', str(FPS), '-i', str(hook_dir / '%04d.png'),
     '-frames:v', str(HOOK), *enc(), str(TMP / '00-hook.mp4')])

timeline = []
for i, (name, label) in enumerate(SIGNS):
    print(f'Rendering {i+1:02d}/12: {label}', flush=True)
    source = Image.open(RAW / name).convert('RGB')
    # Blurred, darkened same-image fill; full sharp product stays centered.
    cover = source.resize((1538, H), Image.Resampling.LANCZOS)
    bg = cover.crop((229, 0, 1309, H)).filter(ImageFilter.GaussianBlur(34))
    bg = ImageEnhance.Brightness(bg).enhance(.42)
    bg.save(TMP / f'bg-{i+1:02d}.png')
    overlay = Image.new('RGBA', (W, H))
    od = ImageDraw.Draw(overlay)
    # Quiet UI zones, gold numbering, and a compact label in the safe lower area.
    od.rounded_rectangle((85, 225, 350, 293), radius=34, fill=(15, 23, 42, 190))
    text(overlay, '@cetir.az', 244, 34, GOLD, center=218)
    od.rounded_rectangle((836, 225, 950, 293), radius=34, fill=(15, 23, 42, 190))
    text(overlay, f'{i+1:02d}/12', 248, 28, GOLD, center=893)
    od.rounded_rectangle((275, 1448, 745, 1592), radius=36, fill=(15, 23, 42, 220))
    od.line((450, 1472, 570, 1472), fill=GOLD, width=3)
    text(overlay, label, 1498, 76, stroke=1)
    overlay.save(TMP / f'label-{i+1:02d}.png')
    filters = (
        f'[1:v]zoompan=z=1+0.06*on/{FLIP-1}:x=iw/2-iw/zoom/2:'
        f'y=ih/2-ih/zoom/2:d={FLIP}:s=1080x1350:fps={FPS},setsar=1[sharp];'
        '[0:v][sharp]overlay=x=0:y=285:shortest=1[product];'
        '[product][2:v]overlay=0:0:shortest=1,format=yuv420p[v]'
    )
    run(['-loop', '1', '-framerate', str(FPS), '-i', str(TMP / f'bg-{i+1:02d}.png'),
         '-i', str(RAW / name), '-loop', '1', '-framerate', str(FPS),
         '-i', str(TMP / f'label-{i+1:02d}.png'), '-filter_complex_threads', '1',
         '-filter_complex', filters, '-map', '[v]', '-frames:v', str(FLIP),
         *enc(), str(TMP / f'{i+1:02d}-flip.mp4')])
    timeline.append({'file': name, 'label': label,
                     'start_s': (HOOK + i * FLIP) / FPS,
                     'end_s': (HOOK + (i+1) * FLIP) / FPS})

end_type = Image.new('RGBA', (W, H))
text(end_type, 'ÖZ BÜRCÜNÜ TAPDIN?', 610, 34, GOLD)
rule(end_type, 715)
text(end_type, 'Səninki hansıdır?', 820, 86)
ed = ImageDraw.Draw(end_type)
ed.rounded_rectangle((269, 984, 751, 1110), radius=36, fill=RED)
text(end_type, 'Şərhdə yaz', 1016, 60)
text(end_type, '@cetir.az  •  Tezliklə Bakıda', 1280, 39, GOLD)
end_dir = TMP / 'end_frames'
end_dir.mkdir(exist_ok=True)
for n in range(END):
    im = rain_base((HOOK + 12 * FLIP + n) / FPS).convert('RGBA')
    layer = end_type.copy()
    layer.putalpha(layer.getchannel('A').point(lambda a: int(a * min(1, n / 9))))
    im.alpha_composite(layer)
    im.convert('RGB').save(end_dir / f'{n:04d}.png')
run(['-framerate', str(FPS), '-i', str(end_dir / '%04d.png'),
     '-frames:v', str(END), *enc(), str(TMP / '13-end.mp4')])

# All cuts are frame-exact; concat copies the identically encoded H.264 streams.
parts = ['00-hook.mp4'] + [f'{i+1:02d}-flip.mp4' for i in range(12)] + ['13-end.mp4']
(TMP / 'concat.txt').write_text(''.join(f"file '{p}'\n" for p in parts))
run(['-f', 'concat', '-safe', '0', '-i', str(TMP / 'concat.txt'),
     '-c', 'copy', str(TMP / 'picture.mp4')])

# Synthesize 40 ms ticks at the 12 image starts; no tick at the end card.
import wave
import array
SR = 48000
ticks = array.array('h', [0]) * round(TOTAL * SR)
for i in range(12):
    start = round((HOOK + i * FLIP) / FPS * SR)
    for n in range(round(.04 * SR)):
        t = n / SR
        envelope = min(1, t / .002) * math.exp(-t * 130) * max(0, 1-t/.04)
        ticks[start+n] = round(32767 * .17 * envelope * math.sin(2*math.pi*1200*t))
with wave.open(str(TMP / 'ticks.wav'), 'wb') as wav:
    wav.setnchannels(1)
    wav.setsampwidth(2)
    wav.setframerate(SR)
    wav.writeframes(ticks.tobytes())
# The source rain is unusually quiet; normalize before setting a low bed level.
audio = (f'[1:a]atrim=0:{TOTAL},asetpts=PTS-STARTPTS,'
         'loudnorm=I=-30:TP=-8:LRA=7,volume=0.65,'
         f'afade=t=in:d=0.35,afade=t=out:st={TOTAL-.8}:d=0.8[rain];'
         '[2:a]pan=stereo|c0=c0|c1=c0[ticks];'
         '[rain][ticks]amix=inputs=2:duration=first:normalize=0,'
         'alimiter=limit=0.89:level=false:latency=true[a]')
run(['-i', str(TMP / 'picture.mp4'), '-stream_loop', '-1', '-i', str(RAIN),
     '-i', str(TMP / 'ticks.wav'), '-filter_complex', audio,
     '-map', '0:v:0', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac',
     '-b:a', '192k', '-ar', str(SR), '-t', str(TOTAL), '-movflags', '+faststart',
     '-metadata', 'title=Videonu dayandır — bürcünün çətirini tap | çətir.az',
     str(OUT / 'burcunu-tap.mp4')])

# Dedicated product-led cover, with the same safe typography and brand colors.
cover = Image.open(RAW / SIGNS[0][0]).convert('RGB').resize((1538, H), Image.Resampling.LANCZOS)
cover = cover.crop((229, 0, 1309, H)).convert('RGBA')
shade = Image.new('RGBA', (W, H))
sd = ImageDraw.Draw(shade)
for y in range(H):
    opacity = round(205 * max(0, 1-y/1000) + 38)
    sd.line((0, y, W, y), fill=(22, 31, 55, min(240, opacity)))
cover.alpha_composite(shade)
cd = ImageDraw.Draw(cover)
cd.rounded_rectangle((344, 300, 676, 360), radius=30, fill=RED)
text(cover, 'BÜRCÜNÜ TAP', 315, 31)
text(cover, 'Videonu dayandır', 425, 85, stroke=1)
text(cover, 'bürcünün çətiri hansıdır?', 550, 62, stroke=1)
text(cover, '@cetir.az', 1530, 42, GOLD, stroke=1)
cover.convert('RGB').save(OUT / 'cover.jpg', quality=95, subsampling=0)
(OUT / 'caption.txt').write_text(
    'Videonu dayandır, bürcünün çətirini tap! ☂️\n'
    'Səninki hansıdır? Bürcünü şərhdə yaz 👇\n\n'
    'Bürclərə özəl çətirlər tezliklə Bakıda!\n\n'
    '#cetiraz #çətir #bürclər #bakı #azərbaycan #reels #tezliklə\n', encoding='utf-8')

# Required four frames, plus Buğa to visually check the ğ glyph.
for timestamp in (1, 2.4, 3.2, 6.4, 13.5):
    run(['-ss', str(timestamp), '-i', str(OUT / 'burcunu-tap.mp4'),
         '-frames:v', '1', '-update', '1', str(TMP / f'check_{timestamp:g}.png')])
(TMP / 'timeline.json').write_text(json.dumps({
    'duration_s': TOTAL, 'fps': FPS, 'font_used': FONT, 'regular_font': REGULAR,
    'hook_end_s': HOOK/FPS, 'flip_end_s': (HOOK+12*FLIP)/FPS,
    'signs': timeline, 'tick_starts_s': [s['start_s'] for s in timeline],
    'source_sha256': {name: hashlib.sha256((RAW/name).read_bytes()).hexdigest()
                      for name, _ in SIGNS},
}, ensure_ascii=False, indent=2), encoding='utf-8')
print(f'Created burcunu-tap.mp4 ({TOTAL:.3f}s), cover.jpg, caption.txt', flush=True)
PY
