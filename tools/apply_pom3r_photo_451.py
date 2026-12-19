#!/usr/bin/env python3
"""Add the user-supplied field photo to the POM-3R card (catalog 451).

The user sent one photograph of a POM-3R mine lying on the ground among leaves: on the dark-green
body the marking «ПОМ-3Р» is legible, on the left the head with the manual igniter (a white
ribbed cap and a cylindrical part) and a thin metal rod are visible. The photo goes to the
`pom-3r` card created in batch 450, which had no illustration.

The image is converted to webp (no upscaling: 1280 px wide) with a 256 px thumbnail, the same way as
batch 449. The caption says the photo was supplied by the user and that the author, place and date
of the shot are not stated. The card gets no other change except the new image and the note that
the marking «ПОМ-3Р» is readable on the body of the photographed sample.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

ROOT = Path(__file__).resolve().parents[1]
SOURCE = Path(r'C:\Users\user\AppData\Roaming\CherryStudio\Data\Files'
              r'\01a28d88-61ab-71c9-b8c1-214a3dfff2bd.jpg')
VERSION = 451
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-19'
CARD_ID = 'pom-3r'
STEM = 'photo-v451-pom-3r-0'
CAPTION = ('ПОМ-3Р — обнаруженный образец на земле: на корпусе читается маркировка «ПОМ-3Р», '
           'слева — головная часть с ручным взрывателем (белый рифлёный колпачок). Фотография '
           'предоставлена пользователем; автор, место и дата съёмки не указаны.')
NOTE = ('На присланной пользователем фотографии на корпусе образца читается маркировка «ПОМ-3Р» '
        'кириллицей; это подтверждает написание обозначения, но не является проверкой '
        'производителя или места находки.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    card = cards.get(CARD_ID)
    if card is None:
        raise RuntimeError('нет карточки: ' + CARD_ID)
    if card.get('images'):
        raise RuntimeError('%s: изображение уже есть' % CARD_ID)
    if not SOURCE.is_file():
        raise RuntimeError('нет присланного файла: %s' % SOURCE)

    raster = Image.open(SOURCE)
    raster.load()
    if raster.mode != 'RGB':
        raster = raster.convert('RGB')
    print('фото: %dx%d' % raster.size)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    full_rel = 'images/%s.webp' % STEM
    thumb_rel = 'thumbs/%s.webp' % STEM
    full = ASSETS / full_rel
    thumb = ASSETS / thumb_rel
    full.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    raster.save(full, 'WEBP', quality=88, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(thumb, 'WEBP', quality=84, method=6)

    card['images'] = [{
        'id': STEM,
        'localPath': full_rel,
        'caption': CAPTION,
        'width': raster.width,
        'height': raster.height,
        'position': 0,
        'thumbnailPath': thumb_rel,
    }]
    card['thumbnailPath'] = thumb_rel

    blocks = [b for b in card['body'].split(PARA) if b.strip()]
    for i, b in enumerate(blocks):
        if b.startswith('## Примечания'):
            blocks[i] = b.rstrip() + PARA + NOTE
            break
    card['body'] = PARA.join(blocks) + NL
    card['verifiedAt'] = TODAY

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'card': CARD_ID, 'image': STEM, 'catalogVersion': VERSION,
              'cards': len(data['cards']),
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
