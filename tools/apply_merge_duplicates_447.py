#!/usr/bin/env python3
"""Merge four duplicate initiator cards into the atlas cards they duplicate (catalog 447).

Batch 446 added twelve `init-*` cards from the workbook «инициашки.xlsx», plus eleven `init-*`
cards in batch 445. Four of the batch-446 cards turned out to be the same samples the catalog
already had as unidentified atlas entries — they were not matched because the workbook gives them
colloquial names, while the atlas cards are titled by page and position:

| новая карточка партии 446 | существующая карточка атласа | строка | атлас |
| --- | --- | --- | --- |
| `init-moskoliaku-hillyaky` | `atlas-unidentified-p51-0` | 91 | с. 51, поз. 1 — № 95 «Москоляку на Хиляку» |
| `init-usa-v1` | `atlas-unidentified-p63-0` | 104 | с. 63, поз. 1 — № 119 «США в1» |
| `init-usa-v2` | `atlas-unidentified-p63-1` | 105 | с. 63, поз. 2 — № 120 «США в2» |
| `init-kakashka-bendery` | `atlas-unidentified-p65-1` | 107 | с. 65, поз. 2 — № 124 «Какашка Бендеры» |

The photos compared by eye match one-to-one; the atlas pages confirm the positions (see
`research/duplicates-447/README.md` for the page references).

The merge keeps the atlas card, because it is the one with the atlas page, the section «Класс по
атласу» and `modelStatus: unidentified`. From the duplicate it receives:

* the section «По предоставленной таблице инициаторов» — the workbook designation and row number;
* the photos (files renamed to `photo-v447-…` so that the image ids are new and the old card can
  be removed cleanly);
* the source record (new id prefixed with the atlas card id — never the old `source.id`);
* the tags and the notes about photos of the same row that belong to other boards.

The four `init-*` cards are removed from the catalog (not archived: `archived != 0` is forbidden by
`build_catalog.validate` and the updater; a card missing from the catalog is deleted on the device).

One more match without a duplicate: `init-vibro-v7` is the atlas sample «VIBR-10001» (с. 44, № 81),
which never got its own atlas card. The card stays; a note and the designation are added to it.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, table, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 447
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-18'
HEADING = '## По предоставленной таблице инициаторов'

MERGE = [
    {
        'atlas': 'atlas-unidentified-p51-0',
        'dup': 'init-moskoliaku-hillyaky',
        'designation': 'Москоляку на Hillyaky',
        'row': 91,
        'atlas_ref': 'с. 51, верхняя позиция (№ 95 «Москоляку на Хиляку»)',
        'notes': ('Название из таблицы разговорное: «Москоляку на Hillyaky!» написано на этикетке '
                  'конденсатора на одном из снимков строки 91. Два других снимка той же строки в '
                  'карточку не перенесены: image165 — плата с надписью «TRNK_LBS v3» (строка 92, '
                  'карточка `atlas-trnk`), фотография 166 однозначно не опознана.'),
        'alt_names': ['Hillyaky', 'Москоляку на Хиляку'],
    },
    {
        'atlas': 'atlas-unidentified-p63-0',
        'dup': 'init-usa-v1',
        'designation': 'США в1 (USA v1)',
        'row': 104,
        'atlas_ref': 'с. 63, верхняя позиция (№ 119 «США в1»)',
        'notes': ('На снимках видна надпись «Made in the USA». В таблице обозначение записано '
                  'латиницей — «USA v1»; в атласе — «США в1» (№ 119).'),
        'alt_names': ['USA v1', 'США в1'],
    },
    {
        'atlas': 'atlas-unidentified-p63-1',
        'dup': 'init-usa-v2',
        'designation': 'США в2 (USA v2)',
        'row': 105,
        'atlas_ref': 'с. 63, нижняя позиция (№ 120 «США в2»)',
        'notes': ('На снимках видна надпись «Made in the USA». В таблице обозначение записано '
                  'латиницей — «USA v2»; в атласе — «США в2» (№ 120). Три снимка из той же строки '
                  '(плата в корпусе с маркировкой MiB) в карточку не перенесены: они совпадают с '
                  'фотографиями платы MIB (строка 129, карточка `atlas-mib`).'),
        'alt_names': ['USA v2', 'США в2'],
    },
    {
        'atlas': 'atlas-unidentified-p65-1',
        'dup': 'init-kakashka-bendery',
        'designation': 'Какашка Бендеры',
        'row': 107,
        'atlas_ref': 'с. 65, нижняя позиция (№ 124 «Какашка Бендеры»)',
        'notes': ('Название в таблице разговорное и записано как в источнике. Два снимка строки '
                  '107 (плата SH Electronics Sh.P. V3.2) в карточку не перенесены: это другое '
                  'изделие — строка 108, карточка `atlas-shpv`.'),
        'alt_names': ['Какашка Бендеры'],
    },
]

VIBRO = {
    'id': 'init-vibro-v7',
    'designation': 'VIBR-10001',
    'row': 59,
    'note': ('В атласе ZMops-V тот же образец, по фотографиям, — № 81 «VIBR-10001» (атлас, '
             'с. 44). Отдельной карточки атласа для него нет, поэтому карточка остаётся одна; '
             'обозначение «VIBR-10001» добавлено для поиска.'),
}


def blocks_of(body):
    return [b for b in body.split(PARA) if b.strip()]


def insert_before(body, block, prefixes):
    blocks = blocks_of(body)
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith(prefixes):
            at = i
            break
    blocks.insert(at, block)
    return PARA.join(blocks) + NL


def add_note(body, note):
    blocks = blocks_of(body)
    for i, b in enumerate(blocks):
        if b.startswith('## Примечания'):
            blocks[i] = b.rstrip() + PARA + note
            return PARA.join(blocks) + NL
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith(('## Источник', '## Достоверность')):
            at = i
            break
    blocks.insert(at, '## Примечания')
    blocks.insert(at + 1, note)
    return PARA.join(blocks) + NL


def move_asset(old_rel, new_rel):
    src = ASSETS / old_rel
    dst = ASSETS / new_rel
    if not src.is_file():
        raise RuntimeError('нет файла ' + old_rel)
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.replace(dst)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    for item in MERGE:
        if item['atlas'] not in cards:
            raise RuntimeError('нет карточки: ' + item['atlas'])
        if item['dup'] not in cards:
            raise RuntimeError('нет карточки: ' + item['dup'])
        if HEADING in cards[item['atlas']]['body']:
            raise RuntimeError('%s: раздел уже есть' % item['atlas'])
    if VIBRO['id'] not in cards:
        raise RuntimeError('нет карточки ' + VIBRO['id'])

    moves = []
    for item in MERGE:
        atlas = cards[item['atlas']]
        dup = cards[item['dup']]

        # 1) фотографии: файлы переименовываются под новым id карточки
        start = len(atlas.get('images') or [])
        total = len(dup.get('images') or [])
        images = list(atlas.get('images') or [])
        for offset, image in enumerate(dup.get('images') or []):
            number = start + offset
            stem = 'photo-v447-%s-%d' % (item['atlas'], number)
            old_rel = image['localPath']
            old_thumb = image['thumbnailPath']
            new_rel = 'images/%s.webp' % stem
            new_thumb = 'thumbs/%s.webp' % stem
            moves.append((old_rel, new_rel))
            moves.append((old_thumb, new_thumb))
            caption = ('%s — %s, фотография %d из %d, предоставленная таблица «инициашки.xlsx» '
                       '(лист «инициашки», строка %d). Автор и лицензия фотографии не указаны.'
                       % (atlas['title'], item['designation'], offset + 1, total, item['row']))
            images.append({
                'id': stem,
                'localPath': new_rel,
                'caption': caption,
                'width': image['width'],
                'height': image['height'],
                'position': number,
                'thumbnailPath': new_thumb,
            })
        atlas['images'] = images
        atlas['thumbnailPath'] = images[0]['thumbnailPath'] if images else None

        # 2) раздел с обозначением из таблицы
        rows = [
            ('Обозначение в таблице', '«%s», строка %d листа «инициашки»' % (item['designation'],
                                                                          item['row'])),
            ('Характеристики в таблице', 'не заполнены (тип инициации, предохранители, питание и '
                                         'таймеры в этой строке пусты)'),
        ]
        block = (HEADING + NL + NL + table(rows) + NL + NL +
                 'Значения — предоставленная таблица «инициашки.xlsx», лист «инициашки», строка %d. '
                 'Раньше по этой строке была отдельная карточка `%s` (партия 446); она слита сюда в '
                 'партии 447, потому что фотографии и страница атласа совпадают: %s.'
                 % (item['row'], item['dup'], item['atlas_ref']))
        atlas['body'] = insert_before(atlas['body'], block, ('## Источник', '## Достоверность'))

        # 3) примечание с тем, что не перенесено
        atlas['body'] = add_note(atlas['body'], item['notes'])

        # 4) источник с новым id (старый id не переносится)
        source_id = item['atlas'] + '-initiators-xlsx'
        if not any(s['id'] == source_id for s in atlas['sources']):
            atlas['sources'].append({
                'id': source_id,
                'title': 'Предоставленная таблица «инициашки.xlsx», лист «инициашки», строка %d '
                         '(обозначение и фотографии)' % item['row'],
                'url': None,
                'accessedAt': TODAY,
            })

        # 5) теги
        extra_tags = [item['designation']] + list(item['alt_names'])
        for tag in extra_tags:
            if tag and tag not in atlas['tags']:
                atlas['tags'].append(tag)
        atlas['verifiedAt'] = TODAY
        print('%-28s <- %-24s фото: %d' % (item['atlas'], item['dup'], total))

    # 6) атласное соответствие VIBR-10001
    vibro = cards[VIBRO['id']]
    if 'VIBR-10001' not in vibro['body']:
        vibro['body'] = add_note(vibro['body'], VIBRO['note'])
    for tag in (VIBRO['designation'], 'VIBR-10001', 'атлас, с. 44'):
        if tag not in vibro['tags']:
            vibro['tags'].append(tag)
    vibro['verifiedAt'] = TODAY
    print('%-28s + примечание про VIBR-10001 (с. 44, № 81)' % VIBRO['id'])

    # 7) удаление четырёх дублирующих карточек
    remove_ids = {item['dup'] for item in MERGE}
    before = len(data['cards'])
    data['cards'] = [card for card in data['cards'] if card['id'] not in remove_ids]
    print('карточек: %d -> %d' % (before, len(data['cards'])))

    if not args.apply:
        print(NL + 'сухой прогон: каталог и файлы не изменены')
        return 0

    for old_rel, new_rel in moves:
        move_asset(old_rel, new_rel)
    print('файлов переименовано:', len(moves))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'merged': len(MERGE), 'cards': len(data['cards']), 'catalogVersion': VERSION,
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
