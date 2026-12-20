#!/usr/bin/env python3
"""Replace the PGU-44/B and PGU-45/B strips with the JPEO photo of 105-mm PGU cartridges (catalog 465).

Continuation of batches 462—464 (blurry strips, `*-visual-0`). Two cards of the «Global audit 29»
series still had 36x234 / 35x235 strips from an army web page:

* `ordnance-v29-ga-0031` — «105 мм PGU-44/B»;
* `ordnance-v29-ga-0032` — «105 мм PGU-45/B».

Both cards cite the U.S. Army JPEO A&S Portfolio Book 2025 (CAS-16, PDF 43). Slide 43 of the same
book has a colour photograph of three 105-mm PGU cartridges with visible markings:
«USAF 105MM PRACTICE CTG PGU-43/B INERT FILL», «USAF 105MM HE CARTRIDGE PGU-44/B COMP B»,
«USAF 105MM HF HE CTG PGU-45/B COMP B». The photo is rendered from the PDF at 300 dpi
(964x1265) and replaces the strip on both cards. The CPEAE web page images (PGU44BHE.png 41x240,
PGU45BHE.png 44x242) are the same tiny strips, so they were not used.

Caption states exactly what the photo shows (three rounds with the labels above them), that the
source is the JPEO Portfolio Book 2025 (approved for public release, distribution unlimited,
PAO #120-25, 19 Nov 2024) and that the markings of the specific rounds are visible on the photo.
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
VERSION = 465
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'
SRC_PNG = ROOT / 'build/tmp465/pgu-final.png'
ARCHIVE = ('https://web.archive.org/web/20251105024404/https://jpeoaa.army.mil/Portals/94/'
           'Documents/JPEOAAPortfolioBook_2025.pdf')
TITLE_SRC = ('U.S. Army JPEO A&S — Portfolio Book 2025, CAS-16, PDF 43: фото 105-мм выстрелов '
             'PGU-43/B, PGU-44/B и PGU-45/B')

ITEMS = [
    {'cardId': 'ordnance-v29-ga-0031', 'imageId': 'photo-v465-pgu-44b', 'title': 'PGU-44/B'},
    {'cardId': 'ordnance-v29-ga-0032', 'imageId': 'photo-v465-pgu-45b', 'title': 'PGU-45/B'},
]

CAPTION = ('105-мм выстрелы PGU: слева PGU-43/B (учебный, синяя маркировка «USAF 105MM PRACTICE '
           'CTG PGU-43/B INERT FILL»), в центре PGU-44/B («USAF 105MM HE CARTRIDGE PGU-44/B COMP B»), '
           'справа PGU-45/B («USAF 105MM HF HE CTG PGU-45/B COMP B»); над выстрелами подписаны '
           'взрыватели (M739A1, FMU-153, FMU-160). Фотография с листа «105mm PGU Cartridges», '
           'U.S. Army JPEO A&S Portfolio Book 2025, CAS-16, PDF 43; одобрено к открытой публикации '
           '(distribution unlimited, PAO #120-25, 19.11.2024). Изображение уменьшено и '
           'преобразовано в WebP.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    if not SRC_PNG.is_file():
        raise RuntimeError('нет файла ' + str(SRC_PNG))
    for item in ITEMS:
        card = cards.get(item['cardId'])
        if card is None:
            raise RuntimeError('нет карточки: ' + item['cardId'])
        if not any(i['id'].endswith('-visual-0') for i in card['images']):
            raise RuntimeError(f'{item["cardId"]}: ожидалась картинка *-visual-0')
        print('замена: %-22s -> %s' % (item['cardId'], item['imageId']))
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
        raster = Image.open(SRC_PNG).convert('RGB')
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
            'caption': CAPTION,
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
            'title': TITLE_SRC,
            'url': ARCHIVE,
            'accessedAt': TODAY,
        }
        card['sources'] = [s for s in card['sources'] if s['id'] != source['id']] + [source]
        card['verifiedAt'] = TODAY
        print('%-22s -> %s (%dx%d)' % (item['cardId'], image_id, raster.width, raster.height))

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
