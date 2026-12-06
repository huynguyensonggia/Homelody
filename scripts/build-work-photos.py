"""Landscape photo strip under the hero of /lam-viec/ and /en/work/.

Usage: python scripts/build-work-photos.py   (needs Pillow)
1. Put originals (jpg/png/webp, landscape, ideally >= 1600px wide) in public/lam-viec/. They are shown in
   file-name order, so name them 1-ban-cua-so.jpg, 2-may-lanh.jpg, ...
2. Give each one alt text in public/lam-viec/alts.json: {"1-ban-cua-so": {"vi": "...", "en": "..."}}
3. Run this script. It writes assets/images/optimized/work-<name>-<width>.webp (16:10, centre-cropped)
   and rewrites the strip between the <!-- work-strip --> markers in both pages (re-runnable; with no
   photos the strip is removed). Bump work.css ?v= in both pages only when work.css itself changes.
The pages are edited in place: reports/work-pages/generate-pages.cjs predates the FAQ, do not re-run it.
"""
import html
import json
from pathlib import Path
import re
import sys

from PIL import Image, ImageOps

root = Path(__file__).resolve().parents[1]
source = root / 'public/lam-viec'
out = root / 'assets/images/optimized'
WIDTHS, RATIO, QUALITY = [480, 960, 1600], 16 / 10, 78
PAGES = {'vi': (root / 'lam-viec/index.html', 'Ảnh tầng 2 của Homelody'),
         'en': (root / 'en/work/index.html', 'Photos of the upstairs room at Homelody')}
START, END = '<!-- work-strip -->', '<!-- /work-strip -->'

alts_file = source / 'alts.json'
alts = json.loads(alts_file.read_text(encoding='utf-8')) if alts_file.exists() else {}

photos = []
for path in sorted(p for p in source.glob('*') if p.suffix.lower() in {'.jpg', '.jpeg', '.png', '.webp'}):
    image = ImageOps.exif_transpose(Image.open(path)).convert('RGB')
    w, h = image.size
    if w < h:
        sys.exit(f'{path.name} is portrait ({w}x{h}); the strip needs landscape photos')
    if not all(alts.get(path.stem, {}).get(lang) for lang in PAGES):
        sys.exit(f'add vi and en alt text for "{path.stem}" in public/lam-viec/alts.json')
    if w / h > RATIO:   # centre-crop to 16:10 so every tile has the same shape
        cw = round(h * RATIO); image = image.crop(((w - cw) // 2, 0, (w - cw) // 2 + cw, h))
    else:
        ch = round(w / RATIO); image = image.crop((0, (h - ch) // 2, w, (h - ch) // 2 + ch))
    name = 'work-' + re.sub(r'[^a-z0-9-]+', '-', path.stem.lower()).strip('-')
    widths = [x for x in WIDTHS if x <= image.width] or [image.width]
    for width in widths:
        image.resize((width, round(width / RATIO)), Image.LANCZOS).save(
            out / f'{name}-{width}.webp', 'WEBP', quality=QUALITY, method=6)
    photos.append((path.stem, name, widths))
    print(f'{path.name}: {w}x{h} -> {", ".join(map(str, widths))}' + ('  (narrower than 1600px)' if image.width < 1600 else ''))

n = len(photos)
# Rendered width per tile: phones swipe at 82vw; container is 100vw-96px / 100vw-200px / max 1152px.
if n == 1:
    sizes = '(max-width: 767px) calc(100vw - 40px), (max-width: 959px) calc(100vw - 96px), (max-width: 1351px) calc(100vw - 200px), 1152px'
else:
    sizes = (f'(max-width: 767px) 82vw, (max-width: 959px) calc((100vw - {96 + (n - 1) * 16}px) / {n}), '
             f'(max-width: 1351px) calc((100vw - {200 + (n - 1) * 24}px) / {n}), {(1152 - (n - 1) * 24) // n}px')

for lang, (page, label) in PAGES.items():
    text = page.read_text(encoding='utf-8')
    newline = '\r\n' if '\r\n' in text else '\n'
    items = ''.join(
        f'<li><figure><img src="/assets/images/optimized/{name}-{widths[-1]}.webp" '
        f'srcset="{", ".join(f"/assets/images/optimized/{name}-{x}.webp {x}w" for x in widths)}" sizes="{sizes}" '
        f'width="{widths[-1]}" height="{round(widths[-1] / RATIO)}" alt="{html.escape(alts[stem][lang])}" '
        f'loading="lazy" decoding="async"></figure></li>' for stem, name, widths in photos)
    block = (f'{START}{newline}    <section class="work-strip container" aria-label="{label}">'
             f'<ul class="work-strip__list work-strip__list--{n}">{items}</ul></section>{newline}    {END}') if n else f'{START}{END}'
    if START in text:
        text = re.sub(re.escape(START) + r'.*?' + re.escape(END), lambda _: block, text, flags=re.S)
    else:
        hero_end = text.index('</section>', text.index('class="work-intro')) + len('</section>')
        text = text[:hero_end] + newline + '    ' + block + text[hero_end:]
    page.write_text(text, encoding='utf-8', newline='')
    print(f'{page.relative_to(root).as_posix()}: {n} photo(s)')
