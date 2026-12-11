"""Validate the requested deliverables without changing source posts."""
import array
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import wave

from PIL import Image, ImageFont

OUT = Path(__file__).resolve().parent.parent
ROOT = OUT.parent.parent
checks = []

def check(name, condition):
    assert condition, name
    checks.append(name)

probe = json.loads(subprocess.check_output([
    'ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json',
    str(OUT / 'burcunu-tap.mp4')]))
video = next(s for s in probe['streams'] if s['codec_type'] == 'video')
audio = next(s for s in probe['streams'] if s['codec_type'] == 'audio')
check('H.264, 1080x1920, yuv420p, 30 fps, 450 frames',
      (video['codec_name'], video['width'], video['height'], video['pix_fmt'],
       video['r_frame_rate'], video['nb_frames']) ==
      ('h264', 1080, 1920, 'yuv420p', '30/1', '450'))
check('AAC stereo', audio['codec_name'] == 'aac' and audio['channels'] == 2)
check('15 second duration', float(probe['format']['duration']) == 15)
check('1080x1920 cover', Image.open(OUT / 'cover.jpg').size == (1080, 1920))
check('Four required frames plus Buğa glyph check', all(
    Image.open(OUT / f'tmp/check_{t}.png').size == (1080, 1920)
    for t in ('1', '2.4', '3.2', '6.4', '13.5')))
timeline = json.loads((OUT / 'tmp/timeline.json').read_text())
check('12 labels in requested order', [s['label'] for s in timeline['signs']] ==
      ['Qoç', 'Buğa', 'Əkizlər', 'Xərçəng', 'Şir', 'Qız', 'Tərəzi', 'Əqrəb',
       'Oxatan', 'Oğlaq', 'Dolça', 'Balıqlar'])
with wave.open(str(OUT / 'tmp/ticks.wav'), 'rb') as wav:
    samples = array.array('h', wav.readframes(wav.getnframes()))
    rate = wav.getframerate()
bursts = []
for n, sample in enumerate(samples):
    if sample and (not bursts or n - bursts[-1][-1] > rate * .1):
        bursts.append([n, n])
    elif sample:
        bursts[-1][-1] = n
check('12 ticks at 2.0 + 0.8*i seconds', len(bursts) == 12 and all(
    abs(b[0] / rate - (2 + .8 * i)) < .001 for i, b in enumerate(bursts)))
data = (OUT / 'burcunu-tap.mp4').read_bytes()
pos, atoms = 0, []
while pos < len(data):
    size, kind = struct.unpack('>I4s', data[pos:pos + 8])
    atoms.append((kind.decode(), pos, size))
    pos += size
check('Faststart moov before mdat',
      next(a[1] for a in atoms if a[0] == 'moov') <
      next(a[1] for a in atoms if a[0] == 'mdat'))
files = {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest()
         for p in (ROOT / 'posts').glob('**/*')
         if p.is_file() and OUT not in p.parents}
digest = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
check('All 100 pre-existing post files unchanged', len(files) == 100 and digest ==
      '031bb55a33fcc7d73ae372530f3daf588c46a1ba334303e9bc1e07bd5ea4a26a')
font = ImageFont.truetype(timeline['font_used'], 80)
missing = bytes(font.getmask('\uffff'))
check('Azerbaijani glyphs present', all(bytes(font.getmask(c)) != missing
      for c in 'əƏğĞşŞçÇıİöÖüÜ'))
report = {'passed': len(checks), 'failed': 0, 'checks': checks,
          'duration_s': float(probe['format']['duration']), 'mp4_bytes': len(data),
          'posts_sha256': digest, 'mp4_atoms': atoms}
(OUT / 'tmp/verification.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report, ensure_ascii=False))
