#!/usr/bin/env python3
"""Fill the drop-munition cards whose figures can be checked, and report the rest (catalog 315).

The 155 cards in `uav-drop-munitions` mostly rest on «Справочные данные: боеприпасы и
взрыватели для применения с БПЛА ВСУ» — a translated handbook that is named in the sources but
is not in the repository, so those cards cannot be checked against it here.

Four cards do have reachable figures:

* ОФСП-1,7 and ОФСП-2,5 cite a ТрО G7 document that is online. Its page 5 holds a table with
  diameter, length, mass, explosive mass, body mass, the reduced casualty area, fuze type,
  arming delay and minimum drop height. pdftotext scrambles that table's columns, so it was read
  with pdfplumber, which returns the cells in place; the layout was then confirmed against the
  word coordinates printed on the page.
* БНПП-40 and БНПП-40М cite the НАСВ conference collection, which turns out to mention the family
  only in passing. Their figures come from the GICHD-style «Посібник з базової ідентифікації
  боєприпасів в Україні» v9, which is already in the repository. That handbook is added to these
  two cards as an explicit source, with its page, rather than being used silently.

Every other card in the group is left without a table; research/uav-drop-rest-315/ records the
reason for each one.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 315
SQLITE_PIN = (3, 45, 1)
TRO = 'Документ ТрО G7 (2022), PDF 5 — таблица характеристик применяемых боеприпасов'
V9 = 'Посібник з базової ідентифікації боєприпасів в Україні v9 (2025)'
ACCESSED = '2026-12-03'

OFFS = {
    'uavref-ofsp-17': (5, [
        ('Тип изделия по источнику', 'ОФСП-1,7-А133'),
        ('Диаметр корпуса', '55 мм'),
        ('Длина', '305 мм либо 340 мм, в зависимости от варианта хвостового оперения'),
        ('Масса', '1,70 кг'),
        ('Масса взрывчатого вещества', '0,400 кг'),
        ('Масса корпуса', '1,070 кг'),
        ('Приведённая площадь поражения (ЖС «стоя», СИБ 2 кл.)', '600 м²'),
        ('Взрыватель', 'А133'),
        ('Время дальнего взведения', '4–7 с'),
        ('Минимальная высота сброса', '250 м'),
    ]),
    'uavref-ofsp-25': (5, [
        ('Тип изделия по источнику', 'ОФСП-2,5-А133'),
        ('Диаметр корпуса', '60 мм'),
        ('Длина', '380 мм'),
        ('Масса', '2,50 кг'),
        ('Масса взрывчатого вещества', '0,600 кг'),
        ('Масса корпуса', '1,600 кг'),
        ('Приведённая площадь поражения (ЖС «стоя», СИБ 2 кл.)', '900 м²'),
        ('Взрыватель', 'А133'),
        ('Время дальнего взведения', '4–7 с'),
        ('Минимальная высота сброса', '250 м'),
    ]),
}

BNPP = {
    'handbookref-bnpp-40': [
        ('Тип по источнику', 'осколочно-фугасный'),
        ('Диаметр', '40 мм'),
        ('Длина', '95 мм'),
        ('Масса', '380 г'),
        ('Взрыватель', 'ПМД-К'),
        ('Страна происхождения по источнику', 'Украина'),
    ],
    'handbookref-bnpp-40m': [
        ('Тип по источнику', 'осколочно-фугасный'),
        ('Диаметр', '40 мм'),
        ('Длина', '95 мм'),
        ('Масса', '380 г'),
        ('Взрыватель', 'ПМД-К'),
        ('Страна происхождения по источнику', 'Украина'),
    ],
}

OFFS_NOTE = ('Значения переписаны из таблицы «' + TRO + '»: она указана в источниках карточки. '
             'Столбцы этой таблицы в текстовом слое сдвинуты, поэтому ячейки читались '
             'по координатам на странице и сверены со строкой «Тип изделия». Приведённая '
             'площадь поражения — параметр источника, а не радиус.')
BNPP_NOTE = ('Числа взяты со страницы 24 «' + V9 + '»; этот справочник добавлен в источники '
             'карточки. Сборник НАСВ, указанный в карточке раньше, упоминает БНПП только '
             'в перечне без характеристик.')


def add_source(card, source_id, title):
    if any(source.get('id') == source_id for source in card['sources']):
        return False
    card['sources'].append({'id': source_id, 'title': title, 'url': None,
                            'accessedAt': ACCESSED})
    return True


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}

    changed = []
    for card_id, (page, rows) in OFFS.items():
        card = cards[card_id]
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики', table(rows), OFFS_NOTE])
        changed.append((card_id, len(rows)))
    for card_id, rows in BNPP.items():
        card = cards[card_id]
        add_source(card, card_id + '-basic-identification-v9',
                   V9 + ', стр. 24 — бомбы для БПЛА, БНПП-40 и БНПП-40М')
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики', table(rows), BNPP_NOTE])
        changed.append((card_id, len(rows)))

    print('карточек получило таблицу:', len(changed))
    for card_id, count in changed:
        print('  %-24s %2d строк, %d символов'
              % (card_id, count, len(cards[card_id]['body'])))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
