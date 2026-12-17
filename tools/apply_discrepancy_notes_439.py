#!/usr/bin/env python3
"""Add «## Расхождения источников» to five cards where two tables disagree (catalog 439).

`tools/audit_cross_table_values.py` lists 16 cards whose tables hold different numbers for the same
parameter. Most of them are not a discrepancy at all — the tables describe different variants
(Switchblade 300 / 600, the small and the big TRL Drone interceptor, ГОЛКА 9000 / 12000 / 15000 with
two intermediate-detonator versions, AT-2 models) or the card already has its own explanation
(«Таблица подключена не к тому изделию» у T.Mi.Z.42, МУВ-2, МВЧ-62). Five cards keep both sets
side by side without saying that they differ:

| карточка | параметр | таблица «Характеристики» | другая таблица |
| --- | --- | --- | --- |
| `ref-v8-tm-62p3` | габариты | 310 × 85 мм (оси не подписаны) | 32 × 12,8 см — памятка |
| `ref-v8-tm-62p3` | масса ВВ | 6,5 кг | 6,5—7,2 кг — памятка |
| `eng-pk-14-ee` | масса ВВ | 1,7 кг | 1,5 кг — презентация 2023 |
| `eng-pk-14-ee` | диаметр | 160 мм | 15,5 см — презентация 2023 |
| `eng-pk-14-ee` | толщина корпуса | 110 мм | около 12 см — презентация 2023 |
| `grenade-rgn` | масса ВВ | 90—110 г (оценка GICHD) | 114 г — памятка |
| `grenade-rgo` | масса ВВ | 90—110 г (оценка GICHD) | 90 г — памятка |
| `eng-pdf-v7-021` | диаметр | 103,5 мм | 10,5 см — памятка и презентация |

Ни одно значение не усредняется и не отбрасывается: раздел повторяет правило уже существующих
17 карточек с «Расхождения источников».
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 439
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

INTRO = ('Одно и то же изделие описано несколькими источниками, и их числа не совпадают. Ни одно '
         'значение не усреднено и не отброшено: в карточке остаются оба, ниже — какие именно и в '
         'каком разделе карточки.')

DATA = {
    'ref-v8-tm-62p3': [
        ('габариты', 'Таблица «Характеристики»', '310 × 85 мм; оси и комплектация в таблице не '
                                                 'подписаны'),
        ('габариты', 'По памятке «ТМ-62П3 для школы»', '32 × 12,8 см'),
        ('масса ВВ', 'Таблица «Характеристики»', '6 500 г (6,5 кг)'),
        ('масса ВВ', 'По памятке «ТМ-62П3 для школы»', '6,5–7,2 кг'),
    ],
    'eng-pk-14-ee': [
        ('диаметр', 'Таблица «Характеристики»', '160 мм'),
        ('диаметр', 'По презентации «Иностранные инженерные боеприпасы ВСУ» (2023)', '15,5 см'),
        ('толщина корпуса', 'Таблица «Характеристики»', '110 мм'),
        ('толщина корпуса', 'По презентации «Иностранные инженерные боеприпасы ВСУ» (2023)',
         'около 12 см'),
        ('масса ВВ', 'Таблица «Характеристики»', '1,7 кг'),
        ('масса ВВ', 'По презентации «Иностранные инженерные боеприпасы ВСУ» (2023)',
         '1,5 кг; ВВ — гексотол'),
    ],
    'grenade-rgn': [
        ('масса ВВ', 'Таблица «Характеристики»', '90–110 г — оценка GICHD для общей статьи'),
        ('масса ВВ', 'По памятке «РГН для школы»', '114 г'),
    ],
    'grenade-rgo': [
        ('масса ВВ', 'Таблица «Характеристики»', '90–110 г — оценка GICHD для общей статьи'),
        ('масса ВВ', 'По памятке «РГО для школы»', '90 г'),
    ],
    'eng-pdf-v7-021': [
        ('диаметр', 'Таблица «Характеристики»', '103,5 мм'),
        ('диаметр', 'По памятке «DM1274 для школы» и презентации 2023 (DM1399)', '10,5 см'),
    ],
}


def dis_table(rows):
    lines = ['| Параметр | Раздел карточки | Значение |', '| --- | --- | --- |']
    lines += ['| %s | %s | %s |' % (label, where, value) for label, where, value in rows]
    return NL.join(lines)


def insert_before_finding(body, block):
    blocks = [b for b in body.split(PARA) if b.strip()]
    at = len(blocks)
    for index, b in enumerate(blocks):
        if b.startswith(('## При обнаружении', '## Достоверность', '## Источник')):
            at = index
            break
    blocks.insert(at, block)
    return PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid, rows in DATA.items():
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if '## Расхождения источников' in card['body']:
            raise RuntimeError('%s: раздел уже есть' % cid)
        block = '## Расхождения источников' + NL + NL + INTRO + NL + NL + dis_table(rows)
        card['body'] = insert_before_finding(card['body'], block)
        card['verifiedAt'] = TODAY
        print('%-22s строк: %d' % (cid, len(rows)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'updated': len(DATA), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
