#!/usr/bin/env python3
"""Put real figures into «## Характеристики» and normalise the last three status values (catalog 385).

## C. Tables without a single number — the audit was right about the symptom, wrong about the cause

55 cards in `AMMUNITION` have a «## Характеристики» table with no digits. Looking at them one by one
splits them into three different situations, and only one is a defect:

* **38 cards are fine.** These are fuzes (ВС-2 and the whole `pdf198-5-*` series) that the
  «Классификатор боеприпасов» describes with a fixed set of qualitative features — положение, тип,
  действие, класс по безопасности, дальнее взведение, установок, самоликвидация. The card even says
  so in the note under the table. There are no numbers in the source, so there must be none here.
* **8 cards carry the real data in the wrong section.** `МВЗ-57`, `МВЭ-72`, `ВЗД`, `ЧМВ`, `МД-9`,
  «Искра», «Эдилин», «Коршун» have «## Характеристики» with one row («Класс | Минный взрыватель»)
  and then «## Дополнительные характеристики» with mass, diameter and purpose. The main section
  looked empty while the substance sat below it. Here the two tables are merged into one
  «## Характеристики», and the class row stays first: it is not wrong, just lonely.
* **9 cards say nothing beyond the title.** `ordnance-v29-ga-0550/551/552` (categories of IED) have a
  single row «Категория | Command-initiated IED», `ref-v211-primasheet/hexomax/kemix-b` have
  «Обозначение» and «Тип», and `ref-v9-ztp`, `ref-v9-koveshnikov` only «Класс». A section called
  «Характеристики» that repeats the title is misleading, so it is renamed to what it actually holds:
  «## Классификация» for the IED categories, «## Обозначение и тип» for the explosives,
  «## Класс и назначение» for the rest. Nothing is deleted.

## D. Three cards had a Russian sentence where a status token belongs

`modelStatus` holds 28 different values across the catalogue, all of them Latin kebab-case
(`verified-model`, `source-listed`, `designation-conflict`…), because the app and the database default
expect tokens. Three cards — `mine-audit-v25-yu-pmb-1/2/3` — carried the human sentence
«Обозначение требует проверки» instead. Their `contentStatus` is already `candidate`, and the
dispute is about the designation, so the token becomes `designation-conflict`, which the app already
knows: it renders as «Проверяется · конфликт названия».

The other unusual values (`reference`, `catalog-method`, `medical_review_required`) are Latin
kebab-case and are left alone: they are tokens, and the app ignores `modelStatus` whenever
`contentStatus` decides the badge.
"""
import argparse
import json
import re
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 385
SQLITE_PIN = (3, 45, 1)

RESTATE = re.compile(r'^(Обозначение|Класс|Тип|Категория|Позиция|Действие|Положение)$')
IED_CATEGORIES = {'ordnance-v29-ga-0550', 'ordnance-v29-ga-0551', 'ordnance-v29-ga-0552'}
EXPLOSIVES = {'ref-v211-primasheet', 'ref-v211-hexomax', 'ref-v211-kemix-b'}
STATUS_FIX = {'mine-audit-v25-yu-pmb-1': 'designation-conflict',
              'mine-audit-v25-yu-pmb-2': 'designation-conflict',
              'mine-audit-v25-yu-pmb-3': 'designation-conflict'}


def table_rows(block):
    return [line for line in block.split('\n') if line.startswith('|')]


def data_rows(block):
    return table_rows(block)[2:]


def analyse(card):
    """Вернуть ('fine'|'merge'|'rename', индекс основной таблицы, блоки)."""
    blocks = [block.strip() for block in card['body'].split(PARA) if block.strip()]
    for index, block in enumerate(blocks):
        if block != '## Характеристики':
            continue
        if index + 1 >= len(blocks) or not blocks[index + 1].startswith('|'):
            return 'fine', index, blocks
        rows = data_rows(blocks[index + 1])
        if any(re.search(r'\d', row) for row in rows):
            return 'fine', index, blocks
        keys = [row.strip('|').split('|')[0].strip() for row in rows]
        if not (len(rows) <= 2 and all(RESTATE.match(key) for key in keys)):
            return 'fine', index, blocks
        following = index + 2 < len(blocks) and blocks[index + 2] == '## Дополнительные характеристики'
        if following and index + 3 < len(blocks) and blocks[index + 3].startswith('|') \
                and data_rows(blocks[index + 3]):
            return 'merge', index, blocks
        return 'rename', index, blocks
    return 'fine', -1, blocks


def renamed_heading(card_id):
    if card_id in IED_CATEGORIES:
        return '## Классификация'
    if card_id in EXPLOSIVES:
        return '## Обозначение и тип'
    return '## Класс и назначение'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    merged, renamed = [], []
    for card in data['cards']:
        if card['section'] != 'AMMUNITION':
            continue
        action, index, blocks = analyse(card)
        if action == 'merge':
            main_rows = table_rows(blocks[index + 1])
            extra_rows = table_rows(blocks[index + 3])
            merged_table = '\n'.join(main_rows + extra_rows[2:])
            new_blocks = blocks[:index + 1] + [merged_table] + blocks[index + 4:]
            card['body'] = PARA.join(new_blocks) + NL
            merged.append(card['id'])
        elif action == 'rename':
            blocks[index] = renamed_heading(card['id'])
            card['body'] = PARA.join(blocks) + NL
            renamed.append(card['id'])
    print('таблицы слиты в «Характеристики»: %d — %s' % (len(merged), ', '.join(merged)))
    print('разделы переименованы честно: %d — %s' % (len(renamed), ', '.join(renamed)))

    for card_id, token in STATUS_FIX.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError('нет карточки: ' + card_id)
        if card.get('modelStatus') != 'Обозначение требует проверки':
            raise RuntimeError('%s: статус уже изменён (%s)' % (card_id, card.get('modelStatus')))
        card['modelStatus'] = token
    print('статусов нормализовано: %d' % len(STATUS_FIX))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'merged': len(merged), 'renamed': len(renamed), 'statusFixed': len(STATUS_FIX),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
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
