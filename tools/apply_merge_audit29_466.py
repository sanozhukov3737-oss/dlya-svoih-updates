#!/usr/bin/env python3
"""Merge five duplicate pairs of the «Global audit 29» series (catalog 466).

Found while checking cards that share the same image file or the same source URL:

1. `ordnance-v29-ga-0371` «M18A1» duplicates `eng-m18a1` «M18A1 Claymore» — the same two image
   files (Commons photo AHM and the «М18A1 Клэймор для школы» drawing) and the same sources.
   The reviewed card survives; the audit record adds nothing new (inch figures and the M68
   training note are recorded in the merge note).
2. `ordnance-v29-ga-0377` «M86» duplicates `eng-m86-pdm` «M86 Pursuit Deterrent Munition» — the
   same drawing from «М-86 для школы.pdf» and the same TM 43-0001-36 page 3-21.
3. `ordnance-v29-ga-0090` «105 mm ER G3» duplicates `ref-v10-artillery-er-g3-105` — the same KNDS
   family, same figures (18 kg / 13,1 kg / 2,3 kg). The audit image is a 162x373 crop of the same
   KNDS line-up; it is dropped, the surviving card keeps the full 846x541 line-up.
4. `ordnance-v29-ga-0092` «155 LU220» duplicates `ref-v10-artillery-lu220` — same figures
   (940 mm, XF 13 333, 11 kg, 45,3 kg) and the very same KNDS illustration (dHash distance 0 of
   the two 1600x900 files; only the file hash differs). The duplicate file is deleted.
5. `ordnance-v29-ga-0093` «155 mm BONUS» duplicates `artillery-bonus-155` — same figures (44,6 kg
   without fuze, 898 mm with fuze, 6,5 kg per submunition). Its image was a 170x901 strip cut
   from the Wikimedia Commons file «155 bonus.jpg» (CC BY-SA 4.0, Vslv); the original 893x924
   file (external view plus a cutaway with Russian labels) is put into the surviving card as
   `photo-v466-bonus-commons` instead of the strip.

Sources of the removed cards are not moved: every one of them repeats a source already present in
the surviving card (batch 394 rule about source ids). Image files of the removed cards are deleted
only when no surviving card uses the same localPath (the M18A1 and M86 pairs shared their files).

Cards: 2948 -> 2943. The Android counter in PackagedDatabaseTest.kt is updated to 2943L.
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
VERSION = 466
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'

BONUS_SRC_JPG = ROOT / 'build/tmp466-bonus-commons.jpg'
BONUS_IMAGE_ID = 'photo-v466-bonus-commons'
BONUS_CAPTION = ('BONUS: наружный вид (слева) и разрез с подписями (справа). Автор: Vslv. '
                 'Wikimedia Commons, «155 bonus.jpg». CC BY-SA 4.0. Преобразовано в WebP '
                 'без увеличения.')

PAIRS = [
    {
        'keep': 'eng-m18a1',
        'drop': 'ordnance-v29-ga-0371',
        'what': 'то же изделие',
        'check': ('216', '8,5 дюйма', '1,588'),
        'note': ('В партии 29 в каталоге была вторая карточка того же изделия — `%s` («M18A1») с '
                 'теми же двумя изображениями (фото AHM и иллюстрация из памятки) и теми же '
                 'источниками. Она слита с этой карточкой в партии 466. Числа второй записи '
                 'совпадают с таблицей выше и приведены в имперских единицах: ширина 8,5 дюйма, '
                 'высота 3,25 дюйма, толщина 1,375 дюйма, масса без взрывателя 3,5 lb '
                 '(≈1,588 кг). Там же упомянута учебная M68 — отдельное изделие с инертным '
                 'наполнением, воспроизводящее тот же силуэт.'),
    },
    {
        'keep': 'eng-m86-pdm',
        'drop': 'ordnance-v29-ga-0377',
        'what': 'то же изделие',
        'check': ('544,3', '3,203 in', '2,924 in'),
        'note': ('В партии 29 в каталоге была вторая карточка того же изделия — `%s` («M86») с '
                 'той же иллюстрацией из «М-86 для школы.pdf» и тем же источником TM 43-0001-36 '
                 '(с. 3-21). Она слита с этой карточкой в партии 466. Значения второй записи '
                 'совпадают с таблицей выше и приведены в имперских единицах: ≈1,2 lb '
                 '(≈0,544 кг), высота 3,203 дюйма (81,4 мм) и максимальный радиус 2,924 дюйма '
                 '(≈74,3 мм). Там же отмечено, что сокращение PDM относится к американскому '
                 'Pursuit Deterrent Munition и не означает принадлежности к советской серии ПДМ.'),
    },
    {
        'keep': 'ref-v10-artillery-er-g3-105',
        'drop': 'ordnance-v29-ga-0090',
        'what': 'то же семейство',
        'check': ('13,1 кг', '18 кг', '2,3 кг'),
        'note': ('В партии 29 в каталоге была вторая карточка того же семейства — `%s` '
                 '(«105 mm ER G3») с теми же числами (18 кг масса выстрела, 13,1 кг масса '
                 'снаряда, 2,3 кг дымовое наполнение) и тем же источником KNDS. Она слита с '
                 'этой карточкой в партии 466. Её иллюстрация 162×373 была обрезанным '
                 'фрагментом той же заводской линейки и удалена как слишком мелкая; здесь '
                 'остался полный кадр 846×541.'),
    },
    {
        'keep': 'ref-v10-artillery-lu220',
        'drop': 'ordnance-v29-ga-0092',
        'what': 'тот же снаряд',
        'check': ('940 мм', '45,3 кг', '13 333'),
        'note': ('В партии 29 в каталоге была вторая карточка того же снаряда — `%s` '
                 '(«155 LU220») с теми же числами (длина 940 мм, XF 13 333, 11 кг, 45,3 кг) и '
                 'той же официальной иллюстрацией KNDS 1600×900 (отличался только файл '
                 'изображения). Она слита с этой карточкой в партии 466.'),
    },
    {
        'keep': 'artillery-bonus-155',
        'drop': 'ordnance-v29-ga-0093',
        'what': 'тот же снаряд',
        'check': ('44,6 кг', '898 мм', '6,5 кг'),
        'note': ('В партии 29 в каталоге была вторая карточка того же снаряда — `%s` '
                 '(«155 mm BONUS») с теми же числами (44,6 кг без взрывателя, 898 мм со '
                 'взрывателем, 6,5 кг масса боевого элемента) и тем же источником KNDS. Она '
                 'слита с этой карточкой в партии 466. Её изображение было обрезано до узкой '
                 'полоски 170×901 из файла Wikimedia Commons «155 bonus.jpg»; вместо обрезка в '
                 'карточку поставлен полный исходный файл 893×924 (наружный вид и разрез с '
                 'подписями).'),
    },
]

BONUS_SOURCES = [
    {
        'id': 'src-commons-v466-bonus155',
        'title': 'Wikimedia Commons — «155 bonus.jpg»: BONUS, наружный вид и разрез с подписями',
        'url': 'https://commons.wikimedia.org/wiki/File:155_bonus.jpg',
        'accessedAt': TODAY,
    },
    {
        'id': 'license-commons-v466-bonus155',
        'title': 'Условия использования изображения: CC BY-SA 4.0, автор Vslv',
        'url': 'https://creativecommons.org/licenses/by-sa/4.0',
        'accessedAt': TODAY,
    },
]


def add_note(body, note):
    blocks = [b for b in body.split(PARA) if b.strip()]
    for i, b in enumerate(blocks):
        if b.startswith('## Примечания'):
            j = i + 1
            while j < len(blocks) and not blocks[j].startswith('## '):
                j += 1
            if j == i + 1:
                blocks[i] = b.rstrip() + PARA + note
            else:
                blocks.insert(j, note)
            return PARA.join(blocks) + NL
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith(('## Источник', '## Достоверность', '## При обнаружении')):
            at = i
            break
    blocks.insert(at, '## Примечания')
    blocks.insert(at + 1, note)
    return PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    for pair in PAIRS:
        keep, drop = cards.get(pair['keep']), cards.get(pair['drop'])
        if keep is None or drop is None:
            raise RuntimeError('нет пары: %s / %s' % (pair['keep'], pair['drop']))
        if 'слита с этой карточкой в партии 466' in keep['body']:
            raise RuntimeError('карточка уже слита: ' + pair['keep'])
        blob = keep['body'] + drop['body'] + json.dumps(drop['sources'], ensure_ascii=False)
        for token in pair['check']:
            if token not in blob:
                raise RuntimeError('%s / %s: не найдено значение %r' % (pair['keep'], pair['drop'],
                                                                      token))
        print('слияние: %-34s <- %s' % (pair['keep'], pair['drop']))
    if not BONUS_SRC_JPG.is_file():
        raise RuntimeError('нет файла ' + str(BONUS_SRC_JPG))
    print('изображение: %s -> %s' % (BONUS_SRC_JPG.name, BONUS_IMAGE_ID))
    if not args.apply:
        print(NL + 'сухой прогон: каталог и файлы не изменены')
        return 0

    dropped_ids = {p['drop'] for p in PAIRS}
    for pair in PAIRS:
        keep, drop = cards[pair['keep']], cards[pair['drop']]
        keep['body'] = add_note(keep['body'], pair['note'] % pair['drop'])
        keep['verifiedAt'] = TODAY
        if pair['keep'] == 'artillery-bonus-155':
            raster = Image.open(BONUS_SRC_JPG).convert('RGB')
            raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            full_rel = f'images/{BONUS_IMAGE_ID}.webp'
            thumb_rel = f'thumbs/{BONUS_IMAGE_ID}.webp'
            raster.save(ASSETS / full_rel, 'WEBP', quality=90, method=6)
            miniature = raster.copy()
            miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
            miniature.save(ASSETS / thumb_rel, 'WEBP', quality=84, method=6)
            others = [dict(i) for i in keep['images']]
            for pos, image in enumerate(others):
                image['position'] = pos
            others.append({
                'id': BONUS_IMAGE_ID,
                'localPath': full_rel,
                'caption': BONUS_CAPTION,
                'width': raster.width,
                'height': raster.height,
                'position': len(others),
                'thumbnailPath': thumb_rel,
            })
            keep['images'] = others
            have = {s['id'] for s in keep['sources']}
            keep['sources'] = keep['sources'] + [s for s in BONUS_SOURCES if s['id'] not in have]
            print('%-34s + %s (%dx%d)' % (pair['keep'], BONUS_IMAGE_ID, raster.width, raster.height))

    before = len(data['cards'])
    data['cards'] = [c for c in data['cards'] if c['id'] not in dropped_ids]
    print('карточек: %d -> %d' % (before, len(data['cards'])))

    live_paths = set()
    for card in data['cards']:
        for image in card.get('images', []):
            live_paths.add(image['localPath'])
            live_paths.add(image['thumbnailPath'])
    for card_id in sorted(dropped_ids):
        for image in cards[card_id].get('images', []):
            for rel in (image['localPath'], image['thumbnailPath']):
                if rel in live_paths:
                    print('общий файл, оставлен:', rel)
                    continue
                path = ASSETS / rel
                if path.is_file():
                    path.unlink()
                    print('удалён файл:', rel)
                else:
                    print('нет файла:', rel, file=sys.stderr)

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'merged': len(PAIRS), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
