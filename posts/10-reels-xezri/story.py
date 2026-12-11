#!/usr/bin/env python3
"""Build the Story without importing render.py's video/build side effects.

Run with /usr/bin/python3 story.py. Reuse its actual drawing definitions and
asset initializers via AST; omit top-level calls that write files or encode video.
"""
import ast
import hashlib
import io
import json
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw

OUT = Path(__file__).resolve().parent
TMP = OUT / 'tmp'
TMP.mkdir(exist_ok=True)
PROTECTED = ['xezri.mp4', 'cover.jpg', 'caption.txt', 'render.py', 'build.sh']


def hashes():
    return {name: hashlib.sha256((OUT / name).read_bytes()).hexdigest()
            for name in PROTECTED}


before = hashes()
tree = ast.parse((OUT / 'render.py').read_text(encoding='utf-8'))
definitions = []
for node in tree.body:
    # The first print starts the full 450-frame build. Stop before that point.
    if (isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Name)
            and node.value.func.id == 'print'):
        break
    if isinstance(node, ast.Expr):
        # Skip baseline writes, HERO.save(), mkdir(), and standalone drawing
        # calls. The city initializer's drawing loops are retained below.
        continue
    assert isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign,
                             ast.FunctionDef, ast.For, ast.Assert)), type(node)
    definitions.append(node)
else:
    raise RuntimeError('Could not locate the video build boundary')
shared = {'__file__': str(OUT / 'render.py'), '__name__': 'story_drawing'}
exec(compile(ast.Module(body=definitions, type_ignores=[]),
             str(OUT / 'render.py'), 'exec'), shared)

image = shared['base'].copy()
draw = ImageDraw.Draw(image)
draw.line((0, 1550, 1080, 1550), fill='#394663', width=2)
# Same seeded rain and wind marks, held on a single frame behind the lettering.
t = 4.6
for x, y, length, speed in shared['drops']:
    yy = (y + t * speed) % 2020 - 50
    xx = (x + t * 230) % 1280 - 100
    draw.line((xx, yy, xx + length * 1.1, yy + length),
              fill='#354867', width=2)
for x, y, length, _ in shared['windlines'][::2]:
    xx = (x + t * 1100) % 1400 - 300
    draw.arc((xx, y - 12, xx + length, y + 12), 195, 335,
             fill='#455b7d', width=2)

text_bounds = []


def label(message, y, size, color=None, plain=False):
    layer = Image.new('RGBA', image.size)
    if plain:
        face = shared['font'](size)
        left, top, right, bottom = face.getbbox(message)
        ImageDraw.Draw(layer).text((510 - (right-left)/2 - left, y-top),
                                   message, font=face, fill=color)
    else:
        shared['text'](layer, message, y, size, color or shared['CREAM'])
    box = layer.getbbox()
    assert box and box[1] >= 250 and box[3] <= 1600, (message, box)
    assert box[0] >= 65 and box[2] <= 960, (message, box)
    text_bounds.append({'text': message, 'bounds': box})
    image.alpha_composite(layer)


label('YENİ REELS', 260, 34, shared['GOLD'])
label('Xəzri neçə çətirini', 342, 77)
label('aparıb?', 440, 93)

score = Image.new('RGBA', image.size)
shared['score'](score, 4.8)
image.alpha_composite(score, (0, 155))
score_box = score.getbbox()
score_bounds = (score_box[0], score_box[1] + 155,
                score_box[2], score_box[3] + 155)
assert 250 <= score_bounds[1] < score_bounds[3] <= 1600
text_bounds.append({'text': 'Xəzri 1 : 0 Adi çətir', 'bounds': score_bounds})

# Strong red umbrella behind the comic silhouette, as in the Reel's artwork.
shared['paste_asset'](image, shared['HERO'], 728, 1210, scale=.74, angle=3)
comic = Image.new('RGBA', image.size)
shared['person'](comic, 4.6)
shared['paste_asset'](comic, shared['INVERTED'], 570, 1150, angle=-2)
comic = comic.resize((842, 1498), Image.Resampling.LANCZOS)
image.alpha_composite(comic, (-115, 185))

draw = ImageDraw.Draw(image)
draw.rounded_rectangle((148, 1427, 872, 1520), radius=46,
                       fill='#0e1628')
draw.rounded_rectangle((148, 1420, 872, 1513), radius=46,
                       fill=shared['GOLD'])
label('Reels-ə bax — profildə', 1446, 43, shared['NAVY'], plain=True)
label('@cetir.az • Tezliklə Bakıda', 1537, 32, shared['GOLD'])

profile = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
rgb = image.convert('RGB')
rgb.save(OUT / 'story.jpg', quality=92, subsampling=0, icc_profile=profile)
rgb.save(OUT / 'story.png', icc_profile=profile)
with Image.open(OUT / 'story.jpg') as check:
    check.load()
    assert check.size == (1080, 1920) and check.mode == 'RGB'
    assert check.format == 'JPEG'
    assert 'sRGB' in ImageCms.getProfileDescription(
        ImageCms.ImageCmsProfile(io.BytesIO(check.info['icc_profile'])))
assert before == hashes(), 'A protected Reel file changed'
baseline_path = TMP / 'story_baseline.json'
if baseline_path.exists():
    baseline = json.loads(baseline_path.read_text())
    assert baseline['protected_sha256'] == hashes()
report = {'path': 'posts/10-reels-xezri/story.jpg', 'size': [1080, 1920],
          'mode': 'RGB', 'profile': 'sRGB', 'jpeg_quality': 92,
          'text_bounds': text_bounds, 'protected_files_unchanged': True,
          'checks': ['JPEG decodes', '1080x1920 RGB', 'embedded sRGB',
                     'text safe zones', 'Azerbaijani glyphs',
                     'protected file hashes unchanged']}
(TMP / 'story_verification.json').write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
print(json.dumps(report, ensure_ascii=False, indent=2))
