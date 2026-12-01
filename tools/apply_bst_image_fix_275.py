#!/usr/bin/env python3
"""Replace the БСТ card image with the picture the source actually prints (catalog 275).

The owner-supplied PDF «Классификатор боеприпасов (1).pdf»
(SHA-256 d0c0046a0681b20652c8a4d1a2c223533f3188845559be3e9af9ec8e729c0b02) was checked
against the three 14,5-мм cards that shared one image.

Findings:

* the shared file is the base cartridge photo (500x85). The PDF places it twice on
  printed page 171, for МДЗ and for МДЗМ, so one photo for those two cards is what the
  source itself does — no change needed;
* on printed page 172 (PDF page 171) the same base photo is placed for БСТ, but the
  publisher covers the bullet with a second layer (a 324x78 overlay) so the printed
  result shows БСТ with a red bullet. Extracting the embedded image therefore gave the
  МДЗ bullet, not БСТ.

This script renders the page region as printed (base + overlay), crops it, and writes the
БСТ card's own files. The other two cards keep their images.

Usage:
    python3 tools/apply_bst_image_fix_275.py --source "<path to Классификатор боеприпасов (1).pdf>"
    python3 tools/apply_bst_image_fix_275.py --source ... --check   # inspect, write nothing
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build

VERSION = 275
SQLITE_PIN = (3, 45, 1)
CARD = 'pdf198-5-68df4bd31884'
PDF_SHA256 = 'd0c0046a0681b20652c8a4d1a2c223533f3188845559be3e9af9ec8e729c0b02'
# Printed page 172 is index 170 in the PDF; the cartridge occupies this region.
PAGE_INDEX = 170
CLIP = (105, 95, 460, 165)
CAPTION = ('14,5-мм патрон с пулей БСТ: внешний вид по предоставленному PDF «Классификатор '
           'боеприпасов (1).pdf», PDF-стр. 171. В источнике кадр собран из базовой фотографии '
           'патрона и отдельного слоя с красной пулей, поэтому здесь приведён вид страницы '
           'целиком, а не вложенное изображение. Исходная окраска сохранена, разрешение не '
           'увеличено; автор и лицензия отдельной иллюстрации в источнике не указаны.')


def rendered_crop(source, check):
    import pymupdf
    doc = pymupdf.open(source)
    page = doc[PAGE_INDEX]
    pixmap = page.get_pixmap(dpi=400, clip=pymupdf.Rect(*CLIP))
    image = Image.open(BytesIO(pixmap.tobytes('png'))).convert('RGB')
    # Trim the white margins so the result looks like the other card pictures.
    grey = image.convert('L')
    mask = grey.point(lambda value: 255 if value < 245 else 0)
    box = mask.getbbox()
    if box:
        margin = 8
        image = image.crop((max(0, box[0] - margin), max(0, box[1] - margin),
                            min(image.width, box[2] + margin), min(image.height, box[3] + margin)))
    if check:
        print(f'rendered {image.width}x{image.height} from page {PAGE_INDEX + 1}')
        return None
    image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, required=True,
                        help='owner-supplied «Классификатор боеприпасов (1).pdf»')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    if not args.source.is_file():
        raise SystemExit(f'missing source PDF: {args.source}')
    digest = hashlib.sha256(args.source.read_bytes()).hexdigest()
    if digest != PDF_SHA256:
        raise SystemExit(f'unexpected PDF: sha256 {digest} does not match the recorded source')
    image = rendered_crop(args.source, args.check)
    if args.check:
        return 0

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    card = next((item for item in data['cards'] if item['id'] == CARD), None)
    if card is None:
        raise RuntimeError(f'Missing card: {CARD}')
    picture = card['images'][0]
    full = ASSETS / picture['localPath']
    thumb = ASSETS / picture['thumbnailPath']
    image.save(full, 'WEBP', quality=90, method=6)
    miniature = image.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(thumb, 'WEBP', quality=84, method=6)
    picture['caption'] = CAPTION
    picture['width'] = image.width
    picture['height'] = image.height
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    report = {'card': CARD, 'image': picture['localPath'],
              'size': f"{image.width}x{image.height}",
              'fullSha256': hashlib.sha256(full.read_bytes()).hexdigest(),
              'thumbnailSha256': hashlib.sha256(thumb.read_bytes()).hexdigest(),
              'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
