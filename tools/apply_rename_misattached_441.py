#!/usr/bin/env python3
"""Rename the editor's heading «Таблица подключена не к тому изделию» to «## Примечания» (catalog 441).

Batch 377 added a note under the technical heading «## Таблица подключена не к тому изделию» in four
cards:

* `eng-ozm-72` ОЗМ-72 — 1020 мм в блоке «Инженерные боеприпасы иностранных армий» при
  остальных 110 мм (сбой распознавания «102,0 мм»);
* `ref-v9-mvch62` МВЧ-62 — блок «Инженерные боеприпасы иностранных армий» печатает 8,57 кг,
  316 × 84 мм и ВПТМ-80П, а это таблица мины ТМ-62П;
* `pdf198-7-a2d443a53704` T.Mi.Z.42 — первая таблица даёт 5,5 кг, 320 мм и 90 мм, а это мина, в
  которую взрыватель вворачивался;
* `pdf198-7-7b016e016447` МУВ-2 — блок «Инженерные боеприпасы иностранных армий» даёт 3,0 кг,
  325 г и 100 мм, это характеристики мины, а не взрывателя.

The heading is an internal editor's remark that the reader sees as a section title. The text itself
is useful and stays: the heading becomes «## Примечания». In two cards (`eng-ozm-72`,
`ref-v9-mvch62`) that section already exists, so the note is appended to its end instead of adding a
second heading (two «## Примечания» fail `test_no_repeated_section_headings`).
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 441
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'
OLD = '## Таблица подключена не к тому изделию'
NEW = '## Примечания'

CARDS = [
    'eng-ozm-72',
    'ref-v9-mvch62',
    'pdf198-7-a2d443a53704',
    'pdf198-7-7b016e016447',
]


def rename(body):
    blocks = [block for block in body.split(PARA) if block.strip()]
    for index, block in enumerate(blocks):
        if block.strip() == OLD:
            if index + 1 >= len(blocks):
                raise RuntimeError('у пометки нет текста')
            text = blocks[index + 1].strip()
            del blocks[index:index + 2]
            for target, existing in enumerate(blocks):
                if existing.startswith(NEW):
                    blocks[target] = existing.rstrip() + PARA + text
                    break
            else:
                blocks.insert(index, NEW)
                blocks.insert(index + 1, text)
            return PARA.join(blocks) + NL
    raise RuntimeError('заголовок не найден')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in CARDS:
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if OLD not in card['body']:
            raise RuntimeError('%s: заголовка нет' % cid)
        card['body'] = rename(card['body'])
        card['verifiedAt'] = TODAY
        print('%-28s заголовок заменён' % cid)

    left = sum(1 for card in data['cards'] if OLD in card['body'])
    print('осталось вхождений заголовка:', left)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'renamed': len(CARDS), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
