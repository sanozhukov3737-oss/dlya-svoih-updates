#!/usr/bin/env python3
"""Create the missing ОЗМ-25 card from slide 17 of «Взрывчатые вещества.PPTX» (catalog 348).

Batch 347 read the presentation and filled every card that already existed. Slide 17 (ОЗМ-25) and
slide 18 (ПТМ-У) were left alone: the first had no card at all, and for the second the catalog holds
four separate execution cards while the slide gives one common data set. This batch creates the
ОЗМ-25 card; ПТМ-У remains untouched for the reason recorded in research/missing-specifications-347.

Why the card has no picture: slide 17 is a single flat illustration — table, captions, contact line
and the render of the munition are one bitmap. The munition overlaps the caption column, so no crop
removes the captions without cutting the item itself, and the contact line and «Повне ТТХ» button sit
in the same bitmap. Presenting that bitmap as an exterior view would put advertising text into the
card, so the card carries no image, as 100 other cards in the catalog already do. The illustration is
named in the source line instead.

Figures on the slide are given for three explosives, and the three mass columns check out against a
single body: 4781 − 695 = 4086, 5141 − 1055 = 4086, 5036 − 950 = 4086 г. That agreement is recorded
in the card, because it is the one internal check the source allows.

What the slide does not give stays out of the table: no radius of effect, no burst height, no arming
time, no fuze designation, no manufacturer. «ОЗМ» is a series designation of fragmentation mines, so
the card states that the properties of ОЗМ-72 and other executions are not transferred here.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, table, write_short_report

VERSION = 348
SQLITE_PIN = (3, 45, 1)
DOC = '«Взрывчатые вещества.PPTX»'
CARD_ID = 'pptx-v167-ozm-25'
SOURCE_ID = 'pptx-v167-ozm-25-slide17'
ACCESSED = '2026-10-28'

TITLE = 'ОЗМ-25'
SUMMARY = ('ОЗМ-25 — инженерный боеприпас осколочного действия, который по предоставленной '
           'презентации устанавливается с БПЛА или вручную и взводится натяжением нити датчика цели. '
           'На слайде показан вытянутый корпус с конической головной частью и длинным стержнем с '
           'крестовидным диском.')

ROWS = [
    ('Тип', 'инженерный боеприпас осколочного действия'),
    ('Назначение по источнику', 'минирование местности с помощью БПЛА, оснащённого системой сброса, '
                                'и поражение живой силы противника за счёт осколочного действия'),
    ('Длина × диаметр', '800 × 114 мм'),
    ('Масса изделия на УТ-2', '4781 г'),
    ('Масса изделия на ТГ-50', '5141 г'),
    ('Масса изделия на ТНТ', '5036 г'),
    ('Масса взрывчатого вещества УТ-2', '695 г'),
    ('Масса взрывчатого вещества ТГ-50', '1055 г'),
    ('Масса взрывчатого вещества ТНТ', '950 г'),
    ('Взрывчатое вещество', 'УТ-2 / ТГ-50 / ТНТ'),
    ('Способ установки', 'БПЛА либо вручную'),
    ('Способ инициирования', 'натяжение нити датчика цели'),
    ('Минимальная высота сброса с БПЛА', '50 м'),
    ('Номенклатурный номер НАТО', 'в источнике не указан'),
]

BODY = NL.join([
    '## Описание',
    '',
    'ОЗМ-25 — инженерный боеприпас осколочного действия. По предоставленной презентации он '
    'предназначен для минирования местности с помощью БПЛА, оснащённого системой сброса, и для '
    'поражения живой силы противника за счёт осколочного действия. Индекс приведён в заголовке '
    'слайда; изготовитель на слайде не назван, поэтому карточка его не приписывает.',
    '',
    '## Внешний вид',
    '',
    'Вытянутый корпус с конической головной частью, в которой сделаны продольные окна, цилиндрической '
    'средней частью и длинным тонким стержнем, заканчивающимся крестовидным диском. В средней части '
    'видны крепёжные детали и электрические выводы. Корпус оливкового цвета; окраска показана в '
    'предоставленной презентации и отдельно не проверялась.',
    '',
    '## Характеристики',
    '',
    table(ROWS),
    '',
    '## Примечания',
    '',
    'Характеристики переписаны со слайда 17 ' + DOC + '. Данные приведены для трёх взрывчатых '
    'веществ, поэтому масса изделия и масса заряда стоят тремя строками каждое. Слайд позволяет одну '
    'внутреннюю проверку: разность массы изделия и массы заряда одинакова для всех трёх составов — '
    '4781 − 695 = 4086 г, 5141 − 1055 = 4086 г, 5036 − 950 = 4086 г, то есть корпус со снаряжением '
    'весит около 4,1 кг, а разница целиком приходится на заряд.',
    '',
    'Радиус поражения, высота подрыва, время взведения, тип взрывателя и номенклатурный номер НАТО на '
    'слайде не приведены, поэтому этих строк в таблице нет. Минимальная высота сброса 50 м относится '
    'к установке с БПЛА, а не к ручной.',
    '',
    'Изображение в карточку не перенесено: слайд 17 — одна плоская иллюстрация, на которой таблица, '
    'подписи, контактная строка и рендер изделия составляют единый файл, а изделие перекрывается '
    'колонкой подписей. Любой кроп сохранял бы рекламную строку или обрезал сам корпус, поэтому '
    'карточка осталась без изображения.',
    '',
    '«ОЗМ» — обозначение серии осколочных мин. Свойства ОЗМ-72, ОЗМ-72МС и других исполнений на '
    'ОЗМ-25 не переносятся: совпадение начала индекса не означает совпадения изделия, и в каталоге '
    'такие случаи уже встречались.',
])


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError('Expected catalog %d or %d, got %s'
                           % (VERSION - 1, VERSION, data['contentVersion']))

    existing = [c['id'] for c in data['cards'] if c['id'] == CARD_ID
                or c['title'] == TITLE]
    if existing and not args.apply:
        print('карточка уже есть:', existing)
        return 0

    card = {
        'rowid': max(c['rowid'] for c in data['cards']) + 1,
        'id': CARD_ID,
        'section': 'AMMUNITION',
        'categoryId': 'mines-antipersonnel',
        'title': TITLE,
        'summary': SUMMARY,
        'body': BODY,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': None,
        'tags': ['ОЗМ-25', 'ozm-25', 'мина', 'осколочная', 'БПЛА', 'минирование с БПЛА'],
        'countries': ['ua'],
        'images': [],
        'sources': [{
            'id': SOURCE_ID,
            'title': 'Предоставленная презентация ' + DOC + ', слайд 17',
            'url': None,
            'accessedAt': ACCESSED,
        }],
        'searchProjection': 'reader',
    }
    print('карточка:', card['id'], '|', card['title'], '| строк таблицы:', len(ROWS),
          '| rowid:', card['rowid'])
    print('изображений: 0 (причина в примечании карточки)')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    data['cards'] = [c for c in data['cards'] if c['id'] != CARD_ID]
    data['cards'].append(card)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': 1, 'cardId': CARD_ID, 'rows': len(ROWS),
              'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
