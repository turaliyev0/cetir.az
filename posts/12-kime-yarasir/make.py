#!/usr/bin/env python3
"""Regenerate the six upload-ready slides using system Python and Pillow.

Baseline: output directory absent; five sources are RGB 1122 x 1402.
Pillow 11.3.0 available. No applicable AGENTS.md / CLAUDE.md found.
Didot lacks ə/Ə; Baskerville and Arial passed the missing-glyph comparison.
Run: /usr/bin/python3 posts/12-kime-yarasir/make.py
Only this script's own directory receives output. Sources are opened read-only.
"""
from pathlib import Path
from PIL import Image, ImageCms, ImageDraw, ImageFont, ImageOps

OUT = Path(__file__).resolve().parent
ROOT = OUT.parent.parent
SIZE = (1080, 1350)
NAVY = '#1f2a4a'
CREAM = '#f5efe3'
GOLD = '#e8b94a'
# A deeper gold for small lettering against the pale studio backgrounds.
INK_GOLD = '#84601f'
SERIF = '/System/Library/Fonts/Supplemental/Baskerville.ttc'
SANS = '/System/Library/Fonts/HelveticaNeue.ttc'
# Helvetica Neue collection index 7 is Light; verify the family at runtime.
SANS_INDEX = 7
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
SOURCES = [
    'posts/06-sevgililer/raw/03-tek-cetir-iki-nefer.png',
    'posts/06-sevgililer/raw/01-iki-yarim-urek.png',
    'posts/06-sevgililer/raw/04-kawaii-bulud.png',
    'posts/08-elde-cetir/raw/12-baliqlar.png',
    'posts/06-sevgililer/raw/06-hediyye-qutusu.png',
]
TEXT_BOUNDS = []


def font(size, serif=False):
    return ImageFont.truetype(SERIF if serif else SANS, size,
                              index=0 if serif else SANS_INDEX)


def photo(path):
    with Image.open(ROOT / path) as source:
        image = ImageOps.exif_transpose(source)
        if source.info.get('icc_profile'):
            import io
            image = ImageCms.profileToProfile(
                image, ImageCms.ImageCmsProfile(io.BytesIO(source.info['icc_profile'])),
                ImageCms.createProfile('sRGB'), outputMode='RGB')
        return ImageOps.fit(image.convert('RGB'), SIZE,
                            method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))


def wash(image, color, stops):
    """A smoothly interpolated local gradient; zero outside its text region."""
    layer = Image.new('RGB', SIZE, color)
    mask = Image.new('L', (1, SIZE[1]))
    vals = []
    for y in range(SIZE[1]):
        alpha = 0
        for (a, av), (b, bv) in zip(stops, stops[1:]):
            if a <= y <= b:
                t = (y-a)/(b-a)
                t = t*t*(3-2*t)
                alpha = round(av+(bv-av)*t)
                break
        vals.append(alpha)
    mask.putdata(vals)
    return Image.composite(layer, image, mask.resize(SIZE))


def text(image, value, xy, size, color=NAVY, serif=False, tracking=0):
    draw = ImageDraw.Draw(image)
    face = font(size, serif)
    if tracking:
        width = sum(draw.textlength(c, font=face) for c in value) + tracking*(len(value)-1)
        height = draw.textbbox((0, 0), value, font=face, anchor='lt')[3]
        bounds = (xy[0], xy[1], xy[0]+width, xy[1]+height)
        x = xy[0]
        for char in value:
            # Preserve a common baseline across the individually tracked glyphs.
            draw.text((x, xy[1]), char, font=face, fill=color, anchor='la')
            x += draw.textlength(char, font=face)+tracking
        bounds = (bounds[0], bounds[1], bounds[2], xy[1]+face.getmetrics()[0]+face.getmetrics()[1])
    else:
        bounds = draw.textbbox(xy, value, font=face, anchor='lt')
        draw.text(xy, value, font=face, fill=color, anchor='lt')
    assert bounds[0] >= 70 and bounds[2] <= 1010, (value, bounds)
    assert bounds[1] >= 70 and bounds[3] <= 1230, (value, bounds)
    TEXT_BOUNDS.append((value, bounds))


def header(image, number, dark=False):
    ink = CREAM if dark else NAVY
    text(image, '@cetir.az', (70, 70), 25, ink)
    text(image, f'{number:02d} / 06', (914, 70), 23, ink)
    ImageDraw.Draw(image).line((70, 113, 130, 113), fill=GOLD, width=2)


def save(image, number):
    image.save(OUT / f'{number:02d}.jpg', 'JPEG', quality=92,
               subsampling=0, icc_profile=SRGB, optimize=True)


def glyph_proof():
    sample = 'ə Ə ğ ş ç ı İ ö ü'
    proof = Image.new('RGB', (1080, 500), CREAM)
    d = ImageDraw.Draw(proof)
    for y, is_serif, name in [(40, True, 'Baskerville'), (270, False, 'Helvetica Neue Light')]:
        f = font(62, is_serif)
        missing = (f.getmask('\uffff').size, bytes(f.getmask('\uffff')))
        for char in sample.replace(' ', ''):
            m = f.getmask(char)
            assert (m.size, bytes(m)) != missing, (name, char)
        d.text((70, y), name, font=font(28), fill=NAVY)
        d.text((70, y+55), sample, font=f, fill=NAVY)
        d.text((70, y+130), 'Yağışlı səhər · İki çətir · DƏNİZ AŞİQİNƏ', font=font(36, is_serif), fill=NAVY)
    proof.save(OUT / 'tmp/font-proof.jpg', quality=95, icc_profile=SRGB)


def main():
    (OUT / 'tmp').mkdir(exist_ok=True)
    assert font(24).getname() == ('Helvetica Neue', 'Light'), font(24).getname()
    glyph_proof()

    im = wash(photo(SOURCES[0]), NAVY, [(0, 175), (110, 155), (260, 100), (330, 0)])
    im = wash(im, NAVY, [(1030, 0), (1150, 100), (1230, 125), (1350, 0)])
    header(im, 1, dark=True)
    text(im, 'Bu çətir', (70, 135), 76, CREAM, serif=True)
    text(im, 'kimə yaraşır?', (70, 213), 76, CREAM, serif=True)
    text(im, 'Sürüşdür və onu işarələ', (70, 1180), 30, CREAM)
    save(im, 1)

    im = wash(photo(SOURCES[1]), CREAM, [(0, 100), (220, 70), (310, 0)])
    header(im, 2)
    text(im, 'SEVGİLİNƏ', (70, 139), 24, INK_GOLD, tracking=3)
    text(im, 'İki çətir, bir ürək.', (70, 194), 65, serif=True)
    text(im, 'Yan-yana açanda tamamlanır.', (72, 272), 29)
    save(im, 2)

    im = wash(photo(SOURCES[2]), CREAM, [(0, 90), (220, 55), (290, 0)])
    header(im, 3)
    text(im, 'BALACA QIZINA', (70, 139), 24, INK_GOLD, tracking=3)
    text(im, 'Yağışlı səhər də', (70, 188), 60, serif=True)
    text(im, 'gülümsəsin.', (70, 251), 60, serif=True)
    save(im, 3)

    im = wash(photo(SOURCES[3]), NAVY, [(0, 70), (95, 15), (125, 0)])
    im = wash(im, NAVY, [(880, 0), (1010, 185), (1210, 220), (1350, 80)])
    header(im, 4, dark=True)
    text(im, 'DƏNİZ AŞİQİNƏ', (70, 1000), 24, GOLD, tracking=3)
    text(im, 'Bulvarda yağışlı', (70, 1060), 64, CREAM, serif=True)
    text(im, 'gəzinti üçün.', (70, 1132), 64, CREAM, serif=True)
    save(im, 4)

    im = wash(photo(SOURCES[4]), CREAM, [(0, 100), (230, 65), (330, 0)])
    header(im, 5)
    text(im, 'QƏRAR VERƏ BİLMƏYƏNƏ', (70, 139), 24, INK_GOLD, tracking=3)
    text(im, 'Hədiyyə qutusunda,', (70, 193), 62, serif=True)
    text(im, 'kartı ilə.', (70, 261), 62, serif=True)
    save(im, 5)

    im = Image.new('RGB', SIZE, CREAM)
    header(im, 6)
    text(im, 'Onu işarələ.', (70, 441), 106, serif=True)
    text(im, 'Qoy bilsin.', (70, 556), 106, serif=True)
    ImageDraw.Draw(im).line((70, 720, 270, 720), fill=GOLD, width=2)
    text(im, '@cetir.az · Tezliklə Bakıda', (70, 773), 34)
    text(im, 'Sifariş: WhatsApp / Direct', (70, 836), 29)
    save(im, 6)

    contact = Image.new('RGB', (1112, 928), NAVY)
    for i in range(6):
        with Image.open(OUT / f'{i+1:02d}.jpg') as slide:
            contact.paste(slide.resize((360, 450), Image.Resampling.LANCZOS),
                          (8+(i % 3)*368, 8+(i//3)*462))
    contact.save(OUT / 'tmp/contact.jpg', quality=92, icc_profile=SRGB)
    print('Created 6 sRGB JPEGs at 1080 x 1350, contact sheet and glyph proof.')
    print('Fonts:', font(24, True).getname(), font(24).getname())
    print('Safe-area text checks passed:', len(TEXT_BOUNDS))


if __name__ == '__main__':
    main()
