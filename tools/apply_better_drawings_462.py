#!/usr/bin/env python3
"""Replace the tiny «official item» strips with proper TM 43-0001-28 exterior drawings (catalog 462).

The user asked whether the blurry photos can be replaced with better-quality ones. The worst
images in the catalogue were 17 cards of the «Global audit 29» series (`ordnance-v29-ga-*`):
their only picture was a vertical strip 28x140 ... 102x565 px («image from the U.S. Army / JPEO
page»), impossible to recognise. The same TM 43-0001-28, cited by those cards, has full-page
drawings of the same rounds. The drawings were extracted from the TM PDF (bulletpicker scan,
same file as in the exterior-190 series), cropped to the exterior view, rotated/mirrored to read
normally and saved as WebP.

Eight cards get a new exterior drawing (the strip is removed):

| карточка | обозначение | печатная с. | PDF |
| --- | --- | --- | --- |
| ordnance-v29-ga-0060 | 105 мм M84A1 smoke | 3-25 | 230 |
| ordnance-v29-ga-0059 | 155 мм M825A1 smoke | 3-165 | 376 |
| ordnance-v29-ga-0241 | 60 мм M722A1 | 4-14.1 | 420 |
| ordnance-v29-ga-0239 | 60 мм M720A1 | 4-10.1 | 410 |
| ordnance-v29-ga-0057 | 105 мм M60A2 smoke | 3-15 | 220 |
| ordnance-v29-ga-0056 | 155 мм M485A2 illuminating | 3-115 | 326 |
| ordnance-v29-ga-0211 | 120 мм M930 | 4-115 | 530 |
| ordnance-v29-ga-0212 | 120 мм M931 | 4-117 | 532 |

The other nine strips (M1061, PGU-44/B, PGU-45/B, M821A2, M821A4, M816, M769, M1123, M1124) have
no drawing in this TM (or in the open files checked: CPEAE page images are the same tiny strips,
GD-OTS/Nammo handbooks embed the same low-resolution pictures), so they are left as they are.

Captions follow the exterior-190 style: the drawing is named a drawing, not a photograph; US
Army, public domain (work of the US federal government); the image is downscaled, WebP.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 462
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'
WORK = ROOT / 'build/catalog462-drawings'
TM_ARCHIVE = 'https://archive.org/details/milmanual-tm-43-0001-28-army-armunition-data-sheets'
TM_ARCHIVE = 'https://archive.org/details/milmanual-tm-43-0001-28-army-ammunition-data-sheets'

ITEMS = [
    {'cardId': 'ordnance-v29-ga-0060', 'png': 'm84a1.png', 'imageId': 'exterior-462-m84a1',
     'title': 'M84A1', 'what': '105-мм дымовой снаряд', 'printed': '3-25', 'pdf': 230},
    {'cardId': 'ordnance-v29-ga-0059', 'png': 'm825a1.png', 'imageId': 'exterior-462-m825a1',
     'title': 'M825A1', 'what': '155-мм дымовой снаряд', 'printed': '3-165', 'pdf': 376},
    {'cardId': 'ordnance-v29-ga-0241', 'png': 'm722a1.png', 'imageId': 'exterior-462-m722a1',
     'title': 'M722A1', 'what': '60-мм дымовая мина', 'printed': '4-14.1', 'pdf': 420},
    {'cardId': 'ordnance-v29-ga-0239', 'png': 'm720a1.png', 'imageId': 'exterior-462-m720a1',
     'title': 'M720A1', 'what': '60-мм осколочно-фугасная мина', 'printed': '4-10.1', 'pdf': 410},
    {'cardId': 'ordnance-v29-ga-0057', 'png': 'm60a2.png', 'imageId': 'exterior-462-m60a2',
     'title': 'M60A2', 'what': '105-мм дымовой снаряд', 'printed': '3-15', 'pdf': 220},
    {'cardId': 'ordnance-v29-ga-0056', 'png': 'm485a2.png', 'imageId': 'exterior-462-m485a2',
     'title': 'M485A2', 'what': '155-мм осветительный снаряд', 'printed': '3-115', 'pdf': 326},
    {'cardId': 'ordnance-v29-ga-0211', 'png': 'm930.png', 'imageId': 'exterior-462-m930',
     'title': 'M930', 'what': '120-мм осветительная мина', 'printed': '4-115', 'pdf': 530},
    {'cardId': 'ordnance-v29-ga-0212', 'png': 'm931.png', 'imageId': 'exterior-462-m931',
     'title': 'M931', 'what': '120-мм практическая мина', 'printed': '4-117', 'pdf': 532},
]


def caption(item):
    return (f'{item["title"]} — {item["what"]}: наружный рисунок из TM 43-0001-28, печатная с. '
            f'{item["printed"]} (PDF {item["pdf"]}). Не фотография. Армия США; public domain '
            '(произведение федерального правительства США). Извлечён только наружный вид, '
            'размер уменьшен, формат WebP.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    for item in ITEMS:
        card = cards.get(item['cardId'])
        if card is None:
            raise RuntimeError('нет карточки: ' + item['cardId'])
        if not any(i['id'].endswith('-visual-0') for i in card['images']):
            raise RuntimeError(f'{item["cardId"]}: ожидалась картинка *-visual-0')
        if not (WORK / item['png']).is_file():
            raise RuntimeError('нет файла: ' + item['png'])
        print('%-24s %-10s %s' % (item['cardId'], item['title'], item['png']))
    print('карточек:', len(ITEMS))
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    for item in ITEMS:
        card = cards[item['cardId']]
        old = [i for i in card['images'] if i['id'].endswith('-visual-0')]
        for image in old:
            for rel in (image['localPath'], image['thumbnailPath']):
                path = ASSETS / rel
                if path.is_file():
                    path.unlink()
        raster = Image.open(WORK / item['png']).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        image_id = item['imageId']
        full_rel = f'images/{image_id}.webp'
        thumb_rel = f'thumbs/{image_id}.webp'
        raster.save(ASSETS / full_rel, 'WEBP', quality=90, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
        new_image = {
            'id': image_id,
            'localPath': full_rel,
            'caption': caption(item),
            'width': raster.width,
            'height': raster.height,
            'position': 0,
            'thumbnailPath': thumb_rel,
        }
        others = [i for i in card['images'] if i['id'] not in {o['id'] for o in old}]
        card['images'] = [new_image] + others
        card['thumbnailPath'] = thumb_rel
        source = {
            'id': f'{image_id}-source',
            'title': f'TM 43-0001-28, PDF с. {item["pdf"]}: наружная иллюстрация',
            'url': TM_ARCHIVE,
            'accessedAt': TODAY,
        }
        card['sources'] = [s for s in card['sources'] if s['id'] != source['id']] + [source]
        card['verifiedAt'] = TODAY
        print('%-24s -> %s (%dx%d)' % (item['cardId'], image_id, raster.width, raster.height))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': len(ITEMS), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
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
