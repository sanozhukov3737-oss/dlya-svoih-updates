#!/usr/bin/env python3
"""Deal with the last four «official item» strips (catalog 473).

Four cards still had the tiny strips from the U.S. Army ammunition pages. A sweep of the later
official books and of DVIDS gave two real replacements and one addition:

| карточка | было | стало |
| --- | --- | --- |
| `ordnance-v29-ga-0266` (81 мм M821A4) | полоска 39×236 (CPEAE, 2015) | фото `photo-v473-m821a4` 102×512 из CPE A&E 2026 Product Portfolio Book, CAS-68 (PDF 99): маркировка «81 M / IMX-104 / CTG M821A4» читается; полоска удалена |
| `ordnance-v29-ga-0265` (81 мм M821A2) | полоска 41×232 | фото `photo-v473-m821a2` 1600×1067 (DVIDS 3153929, 8 февраля 2017, Camp Lejeune; подпись источника прямо называет мину «M821A2 High Explosive mortar round»); полоска удалена |
| `ordnance-v29-ga-0054` (155 мм M1123) | полоска 102×565 | полоска оставлена (лучше нет), добавлена схема-разрез `scheme-v473-illum-155` 408×300 из JPEO A&S Portfolio Book 2025, CAS-29 (PDF 56) |
| `ordnance-v29-ga-0055` (155 мм M1124) | полоска 96×562 | полоска оставлена, та же схема `scheme-v473-illum-155` добавлена вторым изображением (в буклете она напечатана и на стр. M1124, CAS-30 / PDF 57) |

Checked and rejected:

* CPE A&E 2026 Product Portfolio Book (PDF, 428 с.): у M1123 картинка 84×467, у M1124 — 83×461
  (меньше полосок 102×565 и 96×562); на странице «81mm M821/M829 Series HE Cartridges» (PDF 98)
  напечатано чужое фото 120-мм дымовой M933, а M821A2 в книге нет вовсе;
* JPEO A&S Portfolio Book 2025: страницы M1123 и M1124 несут одну и ту же схему-разрез (408×300),
  а полоски — те же изображения, что и на странице CPEAE (102×565 / 96×562);
* PEO Ammunition 2012–2013 (DTIC ADA567897): M821A2 127×251 — та же картинка с белыми полями;
* статья армии США о Pine Bluff Arsenal (2013) про XM1123/XM1124: фото-разрез 640×252, но статья
  не указывает, какой из двух снарядов на нём изображён, — не взято;
* DVIDS 6469665 — сборка свечей подсветки для M1124: на фото работник и свеча, а не снаряд.

The caption of the shared scheme says plainly that the booklet prints the same drawing on both
pages, so it shows the common layout of the 155-mm illuminating projectile rather than the
difference between M1123 and M1124.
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
VERSION = 473
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-21'
WORK = ROOT / 'build' / 'tmp473' / 'final'

CPE26_ARCHIVE = ('https://web.archive.org/web/20260518220807/https://www.cpeae.army.mil/Portals/94/'
                 'Documents/CPE%20AE%202026%20Portfolio%20Book.pdf')
CPE26_TITLE = ('U.S. Army CPE A&E — 2026 Product Portfolio Book, CAS-68 (PDF 99): фото 81-мм мины '
               'M821A4')
DVIDS_PAGE = 'https://www.dvidshub.net/image/3153929/dropping-mortars-with-2-6'
DVIDS_TITLE = ('DVIDS — «Dropping Mortars with 2/6», изображение 3153929 (фото сержанта Anthony '
               'Mesa, КМП США, 08.02.2017): мина M821A2 в руках морского пехотинца')

REPLACE = [
    {
        'cardId': 'ordnance-v29-ga-0266',
        'file': 'm821a4.png',
        'imageId': 'photo-v473-m821a4',
        'caption': 'M821A4 — 81-мм осколочно-фугасная мина: наружный вид образца с маркировкой '
                   '«81 M / IMX-104 / CTG M821A4» и предупреждающей надписью WARNING. Источник: '
                   'U.S. Army CPE A&E — 2026 Product Portfolio Book, CAS-68 (PDF 99); одобрено к '
                   'открытой публикации (PAO Log #130-26). Изображение уменьшено и преобразовано '
                   'в WebP.',
        'source': {
            'id': 'photo-v473-m821a4-source',
            'title': CPE26_TITLE,
            'url': CPE26_ARCHIVE,
            'accessedAt': TODAY,
        },
    },
    {
        'cardId': 'ordnance-v29-ga-0265',
        'file': 'm821a2-dvids.jpg',
        'imageId': 'photo-v473-m821a2',
        'caption': 'M821A2: морской пехотинец держит 81-мм осколочно-фугасную мину M821A2, '
                   'извлекая её из укупорки (Camp Lejeune, 8 февраля 2017). Подпись источника '
                   'прямо называет мину «M821A2 High Explosive mortar round»; видны корпус с '
                   'зелёным пояском, взрыватель и метательные заряды на хвостовике. Фото: сержант '
                   'Anthony Mesa, КМП США; общественное достояние (Public domain), уменьшение и '
                   'WebP без ретуши.',
        'source': {
            'id': 'photo-v473-m821a2-source',
            'title': DVIDS_TITLE,
            'url': DVIDS_PAGE,
            'accessedAt': TODAY,
        },
    },
]

SHARED_SCHEME = {
    'file': 'illum-scheme.png',
    'stem': 'scheme-v473-illum-155',
    'cards': ['ordnance-v29-ga-0054', 'ordnance-v29-ga-0055'],
    # id картинки глобально уникален: у каждой карточки свой id, файл общий
    'imageIds': {'ordnance-v29-ga-0054': 'scheme-v473-illum-155-m1123',
                 'ordnance-v29-ga-0055': 'scheme-v473-illum-155-m1124'},
    'caption': '155-мм осветительный снаряд: схема-разрез из буклета U.S. Army JPEO A&S Portfolio '
               'Book 2025. В буклете одна и та же схема напечатана на страницах обеих моделей — '
               'M1123 (CAS-29, PDF 56) и M1124 (CAS-30, PDF 57), поэтому она показывает общее '
               'устройство 155-мм осветительного снаряда, а не различия этих двух моделей. Не '
               'фотография. Одобрено к открытой публикации (PAO #120-25, 19.11.2024).',
}


def save_webp(src, image_id):
    raster = Image.open(src).convert('RGB')
    full_rel = f'images/{image_id}.webp'
    thumb_rel = f'thumbs/{image_id}.webp'
    raster.save(ASSETS / full_rel, 'WEBP', quality=90, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
    return raster.size, full_rel, thumb_rel


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    for item in REPLACE:
        card = cards.get(item['cardId'])
        if card is None:
            raise RuntimeError('нет карточки: ' + item['cardId'])
        if not any(i['id'].endswith('-visual-0') for i in card['images']):
            raise RuntimeError('%s: ожидалась полоска *-visual-0' % item['cardId'])
        if not (WORK / item['file']).is_file():
            raise RuntimeError('нет файла: ' + item['file'])
        print('замена: %-24s -> %s (%s)' % (item['cardId'], item['imageId'], item['file']))
    for cid in SHARED_SCHEME['cards']:
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if any(i['id'] == SHARED_SCHEME['imageIds'][cid] for i in card['images']):
            raise RuntimeError('%s: схема уже добавлена' % cid)
        print('добавление схемы: %s -> %s' % (cid, SHARED_SCHEME['imageIds'][cid]))
    if not (WORK / SHARED_SCHEME['file']).is_file():
        raise RuntimeError('нет файла: ' + SHARED_SCHEME['file'])
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    for item in REPLACE:
        card = cards[item['cardId']]
        size, full_rel, thumb_rel = save_webp(WORK / item['file'], item['imageId'])
        old = [i for i in card['images'] if i['id'].endswith('-visual-0')]
        for image in old:
            for rel in (image['localPath'], image['thumbnailPath']):
                path = ASSETS / rel
                if path.is_file():
                    path.unlink()
        others = [i for i in card['images'] if i['id'] not in {o['id'] for o in old}]
        new_image = {
            'id': item['imageId'],
            'localPath': full_rel,
            'caption': item['caption'],
            'width': size[0],
            'height': size[1],
            'position': 0,
            'thumbnailPath': thumb_rel,
        }
        for pos, image in enumerate(others):
            image['position'] = pos + 1
        card['images'] = [new_image] + others
        card['thumbnailPath'] = thumb_rel
        card['sources'] = [s for s in card['sources'] if s['id'] != item['source']['id']]
        card['sources'].append(dict(item['source']))
        card['verifiedAt'] = TODAY
        print('%-24s -> %s (%dx%d)' % (item['cardId'], item['imageId'], size[0], size[1]))

    size, full_rel, thumb_rel = save_webp(WORK / SHARED_SCHEME['file'], SHARED_SCHEME['stem'])
    for cid in SHARED_SCHEME['cards']:
        card = cards[cid]
        image_id = SHARED_SCHEME['imageIds'][cid]
        others = [i for i in card['images'] if i['id'] != image_id]
        new_image = {
            'id': image_id,
            'localPath': full_rel,
            'caption': SHARED_SCHEME['caption'],
            'width': size[0],
            'height': size[1],
            'position': len(others),
            'thumbnailPath': thumb_rel,
        }
        card['images'] = others + [new_image]
        card['verifiedAt'] = TODAY
        print('%-24s + %s (%dx%d) pos=%d' % (cid, image_id, size[0], size[1],
                                              new_image['position']))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (PRODUCTION_DATABASE.parent / 'content-version.txt').write_text(str(VERSION) + NL,
                                                                    encoding='utf-8')
    short = write_short_report(data)
    result = {'replaced': len(REPLACE), 'schemeAddedTo': len(SHARED_SCHEME['cards']),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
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
