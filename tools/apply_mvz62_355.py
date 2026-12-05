#!/usr/bin/env python3
"""Add the МВЗ-62 mine fuze from table 2 of the 2017 Perm textbook (catalog 355).

Source: «Инженерные боеприпасы: учебное пособие» (Пономарёв, Анисимов, Синицын, Яренских; Пермь,
ПВИ войск национальной гвардии, 2017, 151 с.), djvu.online/file/ii9D4FABhZCPY. The scan has no text
layer, so the page was read as an image.

Batch 354 left МВЗ-62 out on purpose: the book prints it only in table 2 on page 126, and a new card
changes the card counter in PackagedDatabaseTest.kt. This batch creates it.

What the source gives and what it does not:

* The book has no section about МВЗ-62. Pages 127—146 describe МВЧ-62, МВП-62М, МВП-62, МВД-62,
  МВШ-62, МВ-62 and МВН-80; МВЗ-62 appears only in the table and in the lists of fuzes used with
  the ТМ-62 family. So the card carries the table row and nothing invented on top of it.
* The МВЗ-62 column repeats the МВЧ-62 figures exactly: 0,9 кг, 10 г тетрила, 145 × 90 мм, часовой
  МДВ, 3—15 кгс, 30—120 с, 150—550 кгс, 8—20 мм. Three cells of the table («Тип», «Материал
  корпуса», «Тип механизма дальнего взведения») are merged across several columns, so those
  wordings describe the series rather than a separate measurement of МВЗ-62. That is stated in
  «## Примечания» instead of being presented as independent data.
* Purpose, kit and the difference from МВЧ-62 are not disclosed by the book, so no such rows are
  filled.

The card is source_only with sourceGrade B: one source, a training manual, and only a table row.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, table, write_short_report

VERSION = 355
SQLITE_PIN = (3, 45, 1)
DOC = '«Инженерные боеприпасы: учебное пособие» (Пермь, 2017)'
ACCESSED = '2026-12-06'
NEW_ID = 'mvz-62'

ROWS = [
    ('Тип', 'механический, нажимной, с механизмом дальнего взведения'),
    ('Материал корпуса', 'металл и пластмасса'),
    ('Масса', '0,9 кг'),
    ('Масса ВВ детонатора (тетрил)', '10 г'),
    ('Диаметр', '145 мм'),
    ('Высота', '90 мм'),
    ('Тип механизма дальнего взведения', 'часовой'),
    ('Усилие прожатия кнопки', '3—15 кгс'),
    ('Время взведения', '30—120 с'),
    ('Усилие срабатывания', '150—550 кгс'),
    ('Ход срабатывания', '8—20 мм'),
    ('Температурный диапазон применения', 'от −50 до +50 °C'),
]

NOTE = ('Строка таблицы 2 на странице 126 %s. Пособие печатает одну таблицу на семь взрывателей '
        'серии ТМ-62, и столбец МВЗ-62 по значениям совпадает со столбцом МВЧ-62. Ячейки «Тип», '
        '«Материал корпуса» и «Тип механизма дальнего взведения» в таблице объединены для '
        'нескольких столбцов, поэтому эти формулировки относятся к серии, а не измерены отдельно '
        'для МВЗ-62. Собственного раздела о МВЗ-62 в книге нет: страницы 127—146 описывают МВЧ-62, '
        'МВП-62М, МВП-62, МВД-62, МВШ-62, МВ-62 и МВН-80. Назначение взрывателя, его комплектность '
        'и отличия от МВЧ-62 источником не раскрыты, поэтому такие строки в карточке не '
        'заполнялись. В каталоге МВЗ-62 уже упоминался в карточках ТМ-62П2 и ТМ-62Т: там указано, '
        'что высота мины 128 мм относится к комплектациям с МВЧ-62, МВЗ-62, МВП-62М и МВП-62.'
        % DOC)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if NEW_ID in {c['id'] for c in data['cards']} or any(c['title'] == 'МВЗ-62'
                                                        for c in data['cards']):
        raise RuntimeError('карточка МВЗ-62 уже есть')

    body = NL.join([
        '## Описание', '',
        'МВЗ-62 — взрыватель к минам серии ТМ-62. Учебное пособие относит его к механическим '
        'нажимным взрывателям с механизмом дальнего взведения и приводит в одной таблице с '
        'МВЧ-62, МВП-62М, МВП-62, МВ-62, МВД-62 и МВШ-62. Отдельного описания устройства, '
        'назначения и порядка применения в книге нет: МВЗ-62 упоминается только в таблице '
        'характеристик и в перечнях взрывателей, с которыми применяются мины ТМ-62.', '',
        '## Происхождение', '',
        'СССР — по предоставленному учебному пособию 2017 года. Страна изготовления отдельно в '
        'тексте не оговаривается; пособие описывает отечественные инженерные боеприпасы.', '',
        '## Характеристики', '', table(ROWS), '',
        '## Примечания', '', NOTE,
    ])
    new_card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': NEW_ID,
        'section': 'AMMUNITION',
        'categoryId': 'mine-fuzes',
        'title': 'МВЗ-62',
        'summary': 'МВЗ-62 — механический нажимной взрыватель с часовым механизмом дальнего '
                   'взведения для мин серии ТМ-62: 0,9 кг, 145 × 90 мм, 10 г тетрила, взведение '
                   '30—120 с.',
        'body': body,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': None,
        'tags': ['МВЗ-62', 'mvz-62', 'взрыватель', 'ТМ-62', 'нажимной'],
        'countries': ['su'],
        'images': [],
        'sources': [{
            'id': NEW_ID + '-pvi-2017',
            'title': 'Учебное пособие «Инженерные боеприпасы» (Пермь, 2017), стр. 126',
            'url': None,
            'accessedAt': ACCESSED,
        }],
        'searchProjection': 'reader',
    }

    print('новая карточка:', new_card['id'], '| строк:', len(ROWS), '| изображений: 0')
    print('намеренно не заполнено: назначение, комплектность, отличия от МВЧ-62 — в книге нет')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['cards'].append(new_card)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': 1, 'rows': len(ROWS), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'cards': len(data['cards'])}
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
