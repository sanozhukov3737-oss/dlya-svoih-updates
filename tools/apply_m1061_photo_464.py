#!/usr/bin/env python3
"""Replace the M1061 strip with the GD-OTS 60mm MAPAM photo (catalog 464).

Continuation of batch 462 (blurry strips): card `ordnance-v29-ga-0238` («60 мм M1061») had only
a 35x181 strip from the U.S. Army PAE page. The card itself cites the GD-OTS Canada brochure
«60mm MAPAM, Advanced Mortar Round» (2-2015), PDF p. 2, where the round is listed with
«US Type Ref. M1061», explosive PBXN-110. The same brochure embeds a 246x1412 product image of the
60mm MAPAM round with the marking «60MM MAPAM PBXN-110 M9815C7 SBD17E01-01». It replaces the strip.

The caption names what the photo shows: the GD-OTS 60mm MAPAM product image (US Type Ref. M1061
per the same brochure); it is a brochure image, not an independent photograph of a U.S. M1061, and
the visible markings identify the MAPAM sample. The old strip files are removed.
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
VERSION = 464
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'
CARD_ID = 'ordnance-v29-ga-0238'
SRC_PNG = ROOT / 'build/tmp462-tm/gd-246x1412.png'
IMAGE_ID = 'photo-v464-m1061-mapam'
BROCHURE = 'https://www.gd-ots.com/wp-content/uploads/2018/12/60mm-MAPAM-Advanced-Mortar-Round.pdf'
CAPTION = ('M1061 — 60-мм мина MAPAM: изображение изделия из брошюры GD-OTS Canada «60mm MAPAM, '
           'Advanced Mortar Round» (2-2015), PDF с. 2; на корпусе маркировка «60MM MAPAM PBXN-110 '
           'M9815C7 SBD17E01-01». В той же брошюре для 60mm MAPAM указано «US Type Ref. M1061» и '
           'ВВ PBXN-110. Это изображение изделия GD-OTS MAPAM из брошюры, а не отдельный снимок '
           'американской M1061; конкретное исполнение и состояние образца по снимку не '
           'устанавливаются. © General Dynamics Ordnance and Tactical Systems Canada. Копия '
           'уменьшена и преобразована в WebP.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    card = next((c for c in data['cards'] if c['id'] == CARD_ID), None)
    if card is None:
        raise RuntimeError('нет карточки ' + CARD_ID)
    if not any(i['id'].endswith('-visual-0') for i in card['images']):
        raise RuntimeError('ожидалась картинка *-visual-0')
    if not SRC_PNG.is_file():
        raise RuntimeError('нет файла ' + str(SRC_PNG))
    print('замена: %s -> %s' % (CARD_ID, IMAGE_ID))
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    old = [i for i in card['images'] if i['id'].endswith('-visual-0')]
    for image in old:
        for rel in (image['localPath'], image['thumbnailPath']):
            path = ASSETS / rel
            if path.is_file():
                path.unlink()
    raster = Image.open(SRC_PNG).convert('RGB')
    raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    full_rel = f'images/{IMAGE_ID}.webp'
    thumb_rel = f'thumbs/{IMAGE_ID}.webp'
    raster.save(ASSETS / full_rel, 'WEBP', quality=90, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
    new_image = {
        'id': IMAGE_ID,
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
        'id': f'{IMAGE_ID}-source',
        'title': 'General Dynamics Ordnance and Tactical Systems Canada — «60mm MAPAM, Advanced '
                 'Mortar Round» (2-2015), PDF с. 2: изображение изделия и «US Type Ref. M1061»',
        'url': BROCHURE,
        'accessedAt': TODAY,
    }
    card['sources'] = [s for s in card['sources'] if s['id'] != source['id']] + [source]
    card['verifiedAt'] = TODAY
    print('новое изображение: %dx%d' % (raster.width, raster.height))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': 1, 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
