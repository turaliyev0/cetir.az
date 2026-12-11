#!/usr/bin/env python3
"""Build the 15-second photographic reel; every write stays beside this file.

Run ./build.sh (or ./build.sh --verify-only for export checks).
Requires system Pillow, Baskerville, Helvetica Neue and ffmpeg/ffprobe.
Sources are read-only. All rendering is local; no generated/downloaded imagery.
The original baseline, taken before implementation, is in tmp/baseline.json.
"""
import argparse
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import subprocess

from PIL import (Image, ImageChops, ImageCms, ImageDraw, ImageEnhance,
                 ImageFilter, ImageFont, ImageOps, ImageStat)

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
TMP = OUT / 'tmp'
W, H, FPS, DURATION = 1080, 1920, 30, 15
CREAM, NAVY, GOLD = '#f5efe3', '#1f2a4a', '#b68a3d'
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
FF = os.environ.get('FFMPEG', '/opt/homebrew/bin/ffmpeg')
PROBE = os.environ.get('FFPROBE', '/opt/homebrew/bin/ffprobe')
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
MAN = 'posts/08-elde-cetir/raw/01-qoc.png'
WOMAN = 'posts/08-elde-cetir/raw/12-baliqlar.png'
COUPLE = 'posts/06-sevgililer/raw/03-tek-cetir-iki-nefer.png'
RAIN = 'posts/04-reels-gozunu-yum/rain.mp3'
SOURCES = [WOMAN, MAN, COUPLE, RAIN]
CHECKS = [1.3, 3.8, 6.3, 8.9, 11.9, 14.2]
# Dissolves are centered on the requested cuts; their overlap is 12 frames.
SHOTS = [
    dict(source=WOMAN, box=(640, 545, 1122, 1402), duration=2.8,
         text='Bakıda yağış yağır.', focal=(.68, .42)),
    dict(source=MAN, box=(700, 700, 1095, 1402), duration=2.8,
         text='Bəziləri qaçır.', focal=(.52, .58)),
    dict(source=MAN, box=(160, 0, 948.625, 1402), duration=3.0,
         text='Bəziləri gözləyir.', focal=(.52, .38)),
    dict(source=WOMAN, box=(165, 0, 953.625, 1402), duration=3.0,
         text='Bəziləri gəzir.', focal=(.47, .40)),
    dict(source=COUPLE, box=(150, 0, 938.625, 1402), duration=3.0,
         text='Bəziləri isə...', focal=(.48, .44)),
]
TEXT_BOUNDS = []


def run(args, capture=False):
    return subprocess.run([str(a) for a in args], check=True,
                          capture_output=capture, text=capture)


def ff(args):
    run([FF, '-hide_banner', '-loglevel', 'error', '-y', *args])


def font(size, serif=True):
    return ImageFont.truetype(SERIF if serif else SANS, size,
                              index=0 if serif else 7)


def text(im, message, xy, size=76, color=CREAM, center=False, serif=True):
    face = font(size, serif)
    d = ImageDraw.Draw(im)
    if center:
        xy = (xy[0] - d.textlength(message, font=face) / 2, xy[1])
    bounds = d.textbbox(xy, message, font=face, anchor='lt')
    assert bounds[0] >= 70 and bounds[2] <= 1010, (message, bounds)
    assert bounds[1] >= 300 and bounds[3] <= 1550, (message, bounds)
    TEXT_BOUNDS.append({'text': message, 'bounds': bounds, 'size': size})
    d.text(xy, message, font=face, fill=color, anchor='lt')


def gradient(y0=1030, y1=1470, strength=142):
    """Wide, feathered local navy wash; no visible rectangle or hard edges."""
    alpha = Image.new('L', (1, H))
    data = []
    for y in range(H):
        distance = abs(y - (y0+y1)/2) / ((y1-y0)/2)
        # A raised cosine returns smoothly to transparency around the text.
        data.append(round(strength * (.5+.5*math.cos(math.pi*distance)))
                    if distance < 1 else 0)
    alpha.putdata(data)
    im = Image.new('RGBA', (W, H), NAVY)
    im.putalpha(alpha.resize((W, H)))
    return im


def photo(source, box, size):
    with Image.open(ROOT/source) as original:
        im = ImageOps.exif_transpose(original).convert('RGB')
        if original.info.get('icc_profile'):
            im = ImageCms.profileToProfile(
                im, ImageCms.ImageCmsProfile(io.BytesIO(original.info['icc_profile'])),
                ImageCms.createProfile('sRGB'), outputMode='RGB')
        # Float source box + Lanczos preserves the exact 9:16 aspect ratio.
        x0, y0, x1, y1 = box
        bh, bw = y1-y0, x1-x0
        if bw/bh > 9/16:
            exact_w = bh*9/16
            x0 += (bw-exact_w)/2
            x1 = x0+exact_w
        else:
            exact_h = bw*16/9
            y0 += (bh-exact_h)/2
            y1 = y0+exact_h
        assert x0 >= 0 and x1 <= im.width+.01
        assert y0 >= 0 and y1 <= im.height
        im = im.resize(size, Image.Resampling.LANCZOS,
                       box=(x0, y0, x1, y1))
    im = ImageEnhance.Color(im).enhance(.92)
    # Shared subtle grade: cyan/teal shadows, restrained warm highlights.
    red, green, blue = im.split()
    def lut(channel):
        values = []
        for value in range(256):
            u = value/255
            shadow, light = (1-u)**2, u*u
            delta = (-3*shadow+2*light, 1.2*shadow, 4*shadow-2*light)[channel]
            values.append(max(0, min(255, round(value+delta))))
        return values
    return Image.merge('RGB', [p.point(lut(i)) for i, p in enumerate((red, green, blue))])


def prepare():
    TMP.mkdir(exist_ok=True)
    # Keep regeneration self-contained even if disposable intermediates were
    # removed. Preserve the original pre-edit baseline whenever it is present.
    if not (TMP/'baseline.json').exists():
        (TMP/'baseline.json').write_text(json.dumps({
            'baseline': 'Fresh regeneration input snapshot; originals opened read-only.',
            'source_sha256': {s: hashlib.sha256((ROOT/s).read_bytes()).hexdigest()
                              for s in SOURCES},
        }, indent=2))
    missing = bytes(font(76).getmask('\uffff'))
    assert all(bytes(font(76).getmask(c)) != missing for c in 'əƏğĞşŞçÇıİöÖüÜ')
    assert font(32, False).getname() == ('Helvetica Neue', 'Light')
    for i, shot in enumerate(SHOTS):
        # 4x source coordinates make each integer crop step <= .25 output px.
        photo(shot['source'], shot['box'], (W*4, H*4)).save(TMP/f'photo_{i}.png')
        layer = gradient(1030, 1510 if i == 4 else 1490, 153 if i == 4 else 142)
        text(layer, shot['text'], (90, 1200 if i == 4 else 1250))
        layer.save(TMP/f'text_{i}.png')
    layer = Image.new('RGBA', (W, H))
    text(layer, 'birlikdə.', (90, 1296))
    layer.save(TMP/'together.png')
    Image.new('RGB', (W, H), CREAM).save(TMP/'cream.png')
    end = Image.new('RGBA', (W, H))
    text(end, 'çətir.az', (540, 762), 158, NAVY, center=True)
    ImageDraw.Draw(end).line((433, 973, 647, 973), fill=GOLD, width=2)
    text(end, 'Yağışı sevməyə səbəb.', (540, 1021), 49, NAVY, center=True)
    text(end, 'Tezliklə Bakıda', (540, 1138), 32, NAVY, center=True, serif=False)
    end.save(TMP/'end_type.png')
    # Bespoke cover preserves the couple, full heart canopy, and city lights.
    cover = photo(COUPLE, SHOTS[4]['box'], (W, H)).convert('RGBA')
    cover.alpha_composite(gradient(270, 665, 146))
    text(cover, 'Bakıda', (90, 330), 90)
    text(cover, 'yağış yağır.', (90, 431), 90)
    text(cover, 'çətir.az', (90, 1454), 42)
    cover.convert('RGB').save(OUT/'cover.jpg', quality=96, subsampling=0, icc_profile=SRGB)
    (OUT/'caption.txt').write_text(
        'Bakıda yağış yağır.\nHər kəsin bir yolu, hər yağışın bir hekayəsi var. 🌧️\n\n'
        'Sən hansısan? Qaçan, gözləyən, yoxsa gəzən? 👇\n\n'
        'çətir.az — Yağışı sevməyə səbəb.\nTezliklə Bakıda\n\n'
        '#cetiraz #çətir #yağış #bakı #bulvar #azərbaycan #reels\n', encoding='utf-8')
    (TMP/'text_bounds.json').write_text(json.dumps(TEXT_BOUNDS, ensure_ascii=False, indent=2))


def encode_shots():
    for i, shot in enumerate(SHOTS):
        frames = round(shot['duration']*FPS)
        fx, fy = shot['focal']
        args = ['-i', TMP/f'photo_{i}.png', '-loop', '1', '-framerate', FPS,
                '-i', TMP/f'text_{i}.png']
        # zoompan runs in RGB to avoid even-coordinate chroma snapping. Its
        # 2160x3840 output is Lanczos-downsampled for smooth subpixel motion.
        filters = [
            f"[0:v]format=gbrp,zoompan=z='1+0.08*on/{frames-1}':"
            f"x='(iw-iw/zoom)*{fx}':y='(ih-ih/zoom)*{fy}':"
            f'd={frames}:s=2160x3840:fps={FPS},'
            f'scale={W}:{H}:flags=lanczos,format=yuv420p,'
            f'noise=c0s=2:c0f=t+u:c0_seed={131+i}[photo]',
            '[1:v]format=rgba,fade=t=in:st=0.30:d=0.30:alpha=1,'
            f'fade=t=out:st={shot["duration"]-.55:.3f}:d=0.30:alpha=1[type]',
            '[photo][type]overlay=0:0:shortest=1[v1]',
        ]
        target = '[v1]'
        if i == 4:
            args += ['-loop', '1', '-framerate', FPS, '-i', TMP/'together.png']
            filters += ['[2:v]format=rgba,fade=t=in:st=0.90:d=0.30:alpha=1,'
                        'fade=t=out:st=2.45:d=0.30:alpha=1[second]',
                        '[v1][second]overlay=0:0:shortest=1[v2]']
            target = '[v2]'
        print(f'Rendering photographic shot {i+1}/5 ({frames} frames)', flush=True)
        ff([*args, '-filter_complex_threads', '2', '-filter_complex', ';'.join(filters),
            '-map', target, '-frames:v', frames, '-an', '-c:v', 'libx264',
            '-preset', 'medium', '-crf', '16', '-threads', '4', '-pix_fmt', 'yuv420p',
            '-video_track_timescale', '15360', TMP/f'shot_{i}.mp4'])
    ff(['-loop', '1', '-framerate', FPS, '-i', TMP/'cream.png',
        '-loop', '1', '-framerate', FPS, '-i', TMP/'end_type.png',
        '-filter_complex_threads', '2', '-filter_complex',
        '[1:v]format=rgba,fade=t=in:st=0.20:d=0.55:alpha=1[type];'
        '[0:v][type]overlay=shortest=1,format=yuv420p[v]',
        '-map', '[v]', '-frames:v', '72', '-an', '-c:v', 'libx264', '-crf', '16',
        '-preset', 'medium', '-threads', '4', TMP/'shot_5.mp4'])


def assemble():
    print('Cross-dissolving six shots and mixing rain, city hum and umbrella opening', flush=True)
    args = []
    for i in range(6):
        args += ['-i', TMP/f'shot_{i}.mp4']
    filters = []
    for i in range(6):
        filters.append(f'[{i}:v]settb=1/30,setpts=PTS-STARTPTS[v{i}]')
    current = 'v0'
    for i, offset in enumerate([2.4, 4.8, 7.4, 10.0, 12.6], 1):
        target = f'x{i}'
        filters.append(f'[{current}][v{i}]xfade=transition=fade:duration=0.4:'
                       f'offset={offset}[{target}]')
        current = target
    ff([*args, '-filter_complex_threads', '2', '-filter_complex', ';'.join(filters),
        '-map', f'[{current}]', '-an', '-frames:v', 450, '-c:v', 'libx264',
        '-crf', '17', '-preset', 'medium', '-threads', '4', '-pix_fmt', 'yuv420p',
        '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709',
        TMP/'picture.mp4'])
    audio = (
        '[1:a]atrim=duration=15,asetpts=PTS-STARTPTS,'
        'loudnorm=I=-24:TP=-5:LRA=7,volume=0.82,'
        'afade=t=in:d=0.5,afade=t=out:st=12.5:d=2.5[rain];'
        'anoisesrc=color=brown:amplitude=0.05:duration=15:sample_rate=48000:seed=131,'
        'highpass=f=35,lowpass=f=180,volume=0.18,'
        'afade=t=in:d=0.7,afade=t=out:st=12.4:d=2.6[city];'
        'anoisesrc=color=white:amplitude=0.9:duration=0.40:sample_rate=48000:seed=132,'
        'highpass=f=65,lowpass=f=700,volume=1.8,'
        'afade=t=in:d=0.025,afade=t=out:st=0.035:d=0.365,'
        'adelay=10200:all=1[open];'
        '[rain][city][open]amix=inputs=3:duration=first:normalize=0,'
        'alimiter=limit=0.79:level=false:latency=true,'
        'aformat=sample_rates=48000:channel_layouts=stereo[a]'
    )
    ff(['-i', TMP/'picture.mp4', '-stream_loop', '-1', '-i', ROOT/RAIN,
        '-filter_complex_threads', '2', '-filter_complex', audio,
        '-map', '0:v', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k',
        '-ar', '48000', '-t', DURATION, '-movflags', '+faststart',
        '-metadata', 'title=Bakıda yağış yağır. | çətir.az',
        '-metadata', 'comment=Photographic reel; no music.', OUT/'yagis.mp4'])


def verify():
    probe = json.loads(run([PROBE, '-v', 'error', '-show_streams', '-show_format',
                            '-of', 'json', OUT/'yagis.mp4'], True).stdout)
    v = next(s for s in probe['streams'] if s['codec_type'] == 'video')
    a = next(s for s in probe['streams'] if s['codec_type'] == 'audio')
    assert (v['width'], v['height'], v['codec_name'], v['r_frame_rate'], v['pix_fmt']) == (
        W, H, 'h264', '30/1', 'yuv420p')
    assert int(v['nb_frames']) == 450
    duration = float(probe['format']['duration'])
    assert 14 <= duration <= 16 and a['codec_name'] == 'aac'
    volume = run([FF, '-hide_banner', '-i', OUT/'yagis.mp4', '-af', 'volumedetect',
                  '-vn', '-f', 'null', '-'], True).stderr
    peak = float(re.search(r'max_volume: ([-\d.]+) dB', volume).group(1))
    assert peak <= -1, peak
    raw = (OUT/'yagis.mp4').read_bytes()
    assert 0 < raw.find(b'moov') < raw.find(b'mdat'), 'Missing faststart'
    for t in CHECKS:
        ff(['-ss', t, '-i', OUT/'yagis.mp4', '-frames:v', '1', '-update', '1',
            TMP/f'check_{t:.1f}.png'])
    # These frame numbers are adjacent, well away from text fades/dissolves.
    ff(['-i', OUT/'yagis.mp4', '-vf', "select='between(n,188,189)'", '-fps_mode',
        'passthrough', '-frames:v', '2', TMP/'adjacent_%02d.png'])
    adjacent = [Image.open(TMP/f'adjacent_{n:02d}.png').convert('RGB') for n in (1, 2)]
    diff = ImageChops.difference(*(im.filter(ImageFilter.GaussianBlur(1.2)) for im in adjacent))
    motion_difference = sum(ImageStat.Stat(diff).mean)/3
    assert 0 < motion_difference < 6, ('Static frame or abrupt adjacent-frame change', motion_difference)
    pair = Image.new('RGB', (1080, 970), NAVY)
    for i, im in enumerate(adjacent):
        pair.paste(im.resize((540, 960), Image.Resampling.LANCZOS), (i*540, 10))
    pair.save(TMP/'adjacent_pair.jpg', quality=95, subsampling=0)
    contact = Image.new('RGB', (W, 2*690), NAVY)
    for i, t in enumerate(CHECKS):
        im = Image.open(TMP/f'check_{t:.1f}.png').resize((360, 640), Image.Resampling.LANCZOS)
        # 3 x 2 larger previews make accented lettering readable.
        x, y = (i % 3)*360, (i//3)*690
        contact.paste(im, (x, y+50))
        ImageDraw.Draw(contact).text((x+22, y+12), f'{t:.1f} s', font=font(25), fill=CREAM)
    contact.save(TMP/'contact.jpg', quality=95, subsampling=0, icc_profile=SRGB)
    for entry in json.loads((TMP/'text_bounds.json').read_text()):
        x0, y0, x1, y1 = entry['bounds']
        assert x0 >= 70 and x1 <= 1010 and y0 >= 300 and y1 <= 1550
    with Image.open(OUT/'cover.jpg') as cover:
        assert cover.size == (W, H)
    # Verify originals against the pre-edit baseline, including inspected extras.
    baseline = json.loads((TMP/'baseline.json').read_text())
    for source, digest in baseline['source_sha256'].items():
        assert hashlib.sha256((ROOT/source).read_bytes()).hexdigest() == digest, source
    result = {
        'duration_s': duration, 'max_volume_db': peak, 'sources_used': SOURCES,
        'frames': 450, 'fps': 30, 'dimensions': [W, H], 'faststart': True,
        'checks': CHECKS, 'adjacent_frames': [188, 189],
        'adjacent_blurred_mean_difference_rgb': motion_difference,
        'motion_source_coordinate_precision_output_px': 0.25,
        'notes': 'Five graded photo crops, 1.00–1.08 zoom in 4x RGB source coordinates, '
                 '2x motion render downsampled with Lanczos; 0.4 s dissolves centered on '
                 '2.6/5.0/7.6/10.2/12.8 s. Baskerville cream captions; together line '
                 'fades in 0.6 s after first line. Cream/navy/gold card, Helvetica Neue '
                 'Light footer. Seeded light luma grain, existing rain plus faint brown '
                 'city hum and filtered-noise umbrella whump at 10.2 s; no music. '
                 'Source hashes and text safe areas passed; frames and adjacent pair '
                 'exported for visual QA.'
    }
    (TMP/'probe.json').write_text(json.dumps(probe, indent=2))
    (TMP/'volume.txt').write_text(volume)
    (TMP/'verification.json').write_text(json.dumps(result, ensure_ascii=False, indent=2))
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true')
    args = parser.parse_args()
    if not args.verify_only:
        prepare()
        encode_shots()
        assemble()
    verify()
