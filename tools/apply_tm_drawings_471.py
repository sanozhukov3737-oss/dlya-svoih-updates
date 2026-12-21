#!/usr/bin/env python3
"""Take TM 43-0001-28 exterior drawings for the two remaining mortar strips (catalog 471).

Batch 462 replaced eight of the seventeen tiny «official item» strips (`ordnance-v29-ga-*`) with
TM 43-0001-28 drawings and left nine, saying the TM had no drawing for them. A second look at the
TM explained why: the cards cite the *tabulated data* page (4-66.2 / PDF 477 for M816, 4-30.2 /
PDF 439 for M769), which carries no picture — the drawing sits on the facing page, 4-66.1 / PDF
476 and 4-30.1 / PDF 438.

| карточка | лист | что сделано |
| --- | --- | --- |
| `ordnance-v29-ga-0263` (81 мм M816) | печатная 4-66.1, PDF 476 | полоска 41×235 заменена наружным рисунком `exterior-471-m816` |
| `ordnance-v29-ga-0244` (60 мм M769) | печатная 4-30.1, PDF 438 | цветное фото 93×564 оставлено, рисунок `exterior-471-m769` добавлен вторым изображением |

Checks that did not give anything better:

* JPEO A&S Portfolio Book 2025 — M769: 47×269, M816: 222×52 (те же мелкие файлы, что и полоски);
* PEO Ammo Portfolio 2012–2013 (DTIC ADA567897) — M769: 49×267, M816: 44×246;
* CPEAE «Mortar Ammo» — те же полоски;
* M821A2 и M821A4: в TM 43-0001-28 есть только M821 (4-69) и M821A1 (4-75), а в книгах PEO/JPEO
  те же официальные снимки 127×251 и 138×258, что и полоски (то же разрешение, лишь с белыми
  полями), поэтому обе полоски оставлены как есть;
* M1123 и M1124: в JPEO 2025 на обеих страницах одна и та же схема-разрез 408×300 (общая для
  двух изделий), а на полосках — цветные фото с маркировкой M1123/M1124 (DA56/DA57), поэтому
  полоски оставлены.

The drawing on the M816 sheet keeps the developmental marking «IR ILLUM 81MM CTG XM816»; the caption
says so. Values are not touched; public domain (work of the US federal government).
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
VERSION = 471
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'
WORK = ROOT / 'build/tmp471'
TM_ARCHIVE = ('https://archive.org/details/'
              'milmanual-tm-43-0001-28-army-ammunition-data-sheets')

ITEMS = [
    {
        'cardId': 'ordnance-v29-ga-0263',
        'png': 'final-m816.png',
        'imageId': 'exterior-471-m816',
        'replace': True,
        'pdf': 476,
        'printed': '4-66.1',
        'caption': 'M816 — 81-мм инфракрасная осветительная мина: наружный рисунок из TM 43-0001-28, '
                   'печатная с. 4-66.1 (PDF 476). Не фотография. Маркировка на рисунке — '
                   '«IR ILLUM 81MM CTG XM816»: XM816 — обозначение периода разработки, под которым '
                   'изделие напечатано на листе (заголовок листа — M816). Армия США; public domain '
                   '(произведение федерального правительства США). Извлечён только наружный вид, '
                   'формат WebP.',
    },
    {
        'cardId': 'ordnance-v29-ga-0244',
        'png': 'final-m769.png',
        'imageId': 'exterior-471-m769',
        'replace': False,
        'pdf': 438,
        'printed': '4-30.1',
        'caption': 'M769 — 60-мм учебно-практическая мина: наружный рисунок из TM 43-0001-28, '
                   'печатная с. 4-30.1 (PDF 438), с размером 14.88 MAX и маркировкой CRTG M769. '
                   'Не фотография. Армия США; public domain (произведение федерального '
                   'правительства США). Извлечён только наружный вид, формат WebP.',
    },
]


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
        if not (WORK / item['png']).is_file():
            raise RuntimeError('нет файла: ' + item['png'])
        if item['replace'] and not any(i['id'].endswith('-visual-0') for i in card['images']):
            raise RuntimeError('%s: ожидалась картинка *-visual-0' % item['cardId'])
        if not item['replace'] and any(i['id'] == item['imageId'] for i in card['images']):
            raise RuntimeError('%s: рисунок уже добавлен' % item['cardId'])
        print('%-24s %s (%s)' % (item['cardId'], item['imageId'], item['png']))
    print('карточек:', len(ITEMS))
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    for item in ITEMS:
        card = cards[item['cardId']]
        raster = Image.open(WORK / item['png']).convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        image_id = item['imageId']
        full_rel = f'images/{image_id}.webp'
        thumb_rel = f'thumbs/{image_id}.webp'
        raster.save(ASSETS / full_rel, 'WEBP', quality=90, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
        old = [i for i in card['images'] if item['replace'] and i['id'].endswith('-visual-0')]
        for image in old:
            for rel in (image['localPath'], image['thumbnailPath']):
                path = ASSETS / rel
                if path.is_file():
                    path.unlink()
        others = [i for i in card['images'] if i['id'] not in {o['id'] for o in old}]
        position = 0 if item['replace'] or not others else max(i['position'] for i in others) + 1
        new_image = {
            'id': image_id,
            'localPath': full_rel,
            'caption': item['caption'],
            'width': raster.width,
            'height': raster.height,
            'position': position,
            'thumbnailPath': thumb_rel,
        }
        card['images'] = [new_image] + others
        card['images'].sort(key=lambda value: (value['position'], value['id']))
        card['thumbnailPath'] = card['images'][0]['thumbnailPath']
        source = {
            'id': f'{image_id}-source',
            'title': f'TM 43-0001-28, печатная с. {item["printed"]} (PDF {item["pdf"]}): '
                     f'наружный рисунок',
            'url': TM_ARCHIVE,
            'accessedAt': TODAY,
        }
        card['sources'] = [s for s in card['sources'] if s['id'] != source['id']] + [source]
        card['verifiedAt'] = TODAY
        print('%-24s -> %s (%dx%d) pos=%d' % (item['cardId'], image_id, raster.width,
                                               raster.height, position))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (PRODUCTION_DATABASE.parent / 'content-version.txt').write_text(str(VERSION) + NL,
                                                                    encoding='utf-8')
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
