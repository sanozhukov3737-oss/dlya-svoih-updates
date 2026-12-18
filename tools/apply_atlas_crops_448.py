#!/usr/bin/env python3
"""Add the atlas page crops for the five atlas cards that still had no illustration (catalog 448).

After batches 446—447 the catalog still had five `atlas-*` cards without a single image:
`atlas-hiliaka`, `atlas-uiv`, `atlas-unidentified-p51-0`, `atlas-unidentified-p71-0`,
`atlas-unidentified-p78-0`. The atlas PDF «БРОШКА пиу.pdf» (copy: build/sources/pdf/open) has their
photos, so the same kind of crop as the other atlas cards is cut here.

| карточка | страница | позиция | файл |
| --- | --- | --- | --- |
| `atlas-hiliaka` | 50 | № 93 (верх) | `atlas-hiliaka-p50-0` |
| `atlas-hiliaka` | 50 | № 94 (низ) | `atlas-hiliaka-p50-1` |
| `atlas-uiv` | 77 | № 148 (низ) | `atlas-uiv-p77-0` |
| `atlas-unidentified-p51-0` | 51 | № 95 (верх) | `atlas-unknown-4-p51-0` |
| `atlas-unidentified-p71-0` | 71 | № 135 (верх) | `atlas-unknown-4-p71-0` |
| `atlas-unidentified-p78-0` | 78 | № 149 (верх) | `atlas-unknown-4-p78-0` |

The crop is made the same way the older atlas images were: the atlas page is rendered at 170 dpi,
the image cell of the row is taken (x 75..1168, rows 107..467 and 468..829 in 110 dpi coordinates
scaled by dpi/110), then trimmed to the non-white content with a small margin, downscaled to 880 px
wide and saved as webp with a 256 px thumbnail. Nothing is retouched; the atlas watermark stays.

For `atlas-unidentified-p51-0` the crop is put at position 0 (before the two workbook photos merged
in batch 447 shifted to 1 and 2), matching the layout of the other unidentified cards that have
both an atlas crop and workbook photos.
"""
import argparse
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

import pymupdf
from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/open/broshka-piu.pdf'
VERSION = 448
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-18'
DPI = 170

# страница PDF (1-based), строка (0 — верх, 1 — низ), имя файла, подпись, position
CROPS = [
    ('atlas-hiliaka', 50, 0, 'atlas-hiliaka-p50-0', 'Хиляка v.3.1 (№ 93); атлас, с. 50.', 0),
    ('atlas-hiliaka', 50, 1, 'atlas-hiliaka-p50-1', 'Хиляка v.3.1* (№ 94); атлас, с. 50.', 1),
    ('atlas-uiv', 77, 1, 'atlas-uiv-p77-0', 'УИВ (№ 148); атлас, с. 77.', 0),
    ('atlas-unidentified-p51-0', 51, 0, 'atlas-unknown-4-p51-0',
     'Москоляку на Хиляку (№ 95); атлас, с. 51.', 0),
    ('atlas-unidentified-p71-0', 71, 0, 'atlas-unknown-4-p71-0', 'НЛО 135; атлас, с. 71.', 0),
    ('atlas-unidentified-p78-0', 78, 0, 'atlas-unknown-4-p78-0', 'НЛО 149; атлас, с. 78.', 0),
]

READY = ROOT / 'build/tmp448-ready'


def crop_cell(page, row):
    scale = DPI / 110.0
    raster = page.get_pixmap(dpi=DPI)
    image = Image.frombytes('RGB', (raster.width, raster.height), raster.samples)
    x0 = int(75 * scale) + 6
    x1 = int(1168 * scale) - 6
    y0 = int((107 if row == 0 else 468) * scale) + 6
    y1 = int((467 if row == 0 else 829) * scale) - 6
    cell = image.crop((x0, y0, x1, y1))
    pixels = cell.load()
    width, height = cell.size
    minx, miny, maxx, maxy = width, height, 0, 0
    for y in range(height):
        for x in range(width):
            r, g, b = pixels[x, y]
            if r < 200 or g < 200 or b < 200:
                minx = min(minx, x)
                maxx = max(maxx, x)
                miny = min(miny, y)
                maxy = max(maxy, y)
    pad = 12
    box = (max(0, minx - pad), max(0, miny - pad),
           min(width, maxx + pad), min(height, maxy + pad))
    return cell.crop(box)


def save_asset(image, stem):
    if image.width > 880:
        image = image.resize((880, round(image.height * 880 / image.width)),
                             Image.Resampling.LANCZOS)
    full_rel = 'images/%s.webp' % stem
    thumb_rel = 'thumbs/%s.webp' % stem
    full = ASSETS / full_rel
    thumb = ASSETS / thumb_rel
    full.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    image.save(full, 'WEBP', quality=88, method=6)
    miniature = image.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(thumb, 'WEBP', quality=84, method=6)
    return full_rel, thumb_rel, image.width, image.height


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    if not PDF.is_file():
        raise RuntimeError('нет PDF атласа: %s' % PDF)
    for card_id, *_ in CROPS:
        if card_id not in cards:
            raise RuntimeError('нет карточки: ' + card_id)

    document = pymupdf.open(PDF)
    READY.mkdir(parents=True, exist_ok=True)
    prepared = []
    for card_id, page_no, row, stem, caption, position in CROPS:
        image = crop_cell(document[page_no - 1], row)
        image.save(READY / (stem + '.png'))
        prepared.append((card_id, stem, caption, position))
        print('%-28s стр. %-3d %-24s %dx%d' % (card_id, page_no, stem, image.width, image.height))

    if not args.apply:
        print(NL + 'сухой прогон: каталог и файлы не изменены')
        return 0

    for card_id, stem, caption, position in prepared:
        card = cards[card_id]
        image = Image.open(READY / (stem + '.png'))
        image = image.convert('RGB')
        full_rel, thumb_rel, width, height = save_asset(image, stem)
        images = list(card.get('images') or [])
        if any(im['id'] == stem for im in images):
            raise RuntimeError('%s: изображение уже есть' % stem)
        for im in images:
            if im['position'] >= position:
                im['position'] += 1
        images.append({
            'id': stem,
            'localPath': full_rel,
            'caption': caption,
            'width': width,
            'height': height,
            'position': position,
            'thumbnailPath': thumb_rel,
        })
        images.sort(key=lambda value: (value['position'], value['id']))
        card['images'] = images
        card['thumbnailPath'] = images[0]['thumbnailPath']
        card['verifiedAt'] = TODAY
        print('%-28s + %s (позиция %d)' % (card_id, stem, position))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'crops': len(prepared), 'cards': len(data['cards']), 'catalogVersion': VERSION,
              'images': sum(len(c.get('images') or []) for c in data['cards']),
              'shortArticlesLeft': len(short)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
