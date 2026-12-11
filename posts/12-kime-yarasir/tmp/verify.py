"""Read-only delivery checks. Run with /usr/bin/python3."""
from pathlib import Path
from PIL import Image, ImageCms
import io

folder = Path(__file__).resolve().parent.parent
slides = sorted(folder.glob('[0-9][0-9].jpg'))
assert len(slides) == 6
for path in slides:
    with Image.open(path) as image:
        image.load()
        assert image.size == (1080, 1350)
        assert image.mode == 'RGB' and image.format == 'JPEG'
        profile = ImageCms.ImageCmsProfile(io.BytesIO(image.info['icc_profile']))
        assert 'sRGB' in ImageCms.getProfileDescription(profile)
        assert image.quantization[0][0] == 3  # Pillow JPEG quality 92.
    print('PASS', path.name, '1080x1350 RGB JPEG, sRGB, quality 92')

caption = (folder / 'caption.txt').read_text(encoding='utf-8')
for required in [
    'Bu çətir kimə yaraşır? ☂️',
    'Sürüşdür 👉 və onu şərhdə işarələ 💌',
    'orijinal dizaynlı çətirlər',
    'Tezliklə Bakıda',
    '📩 Sifariş: WhatsApp / Direct',
    '#cetiraz #çətir #hədiyyə #bakı #azərbaycan #bulvar #sevgi #hədiyyəfikri',
]:
    assert required in caption, required
print('PASS caption.txt')
with Image.open(folder / 'tmp/contact.jpg') as contact:
    contact.load()
    assert contact.size == (1112, 928)
print('PASS contact.jpg')
print('8 checks passed; 0 failed')
