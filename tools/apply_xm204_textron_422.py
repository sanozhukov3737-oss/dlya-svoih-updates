#!/usr/bin/env python3
"""Fill the XM204 card from the manufacturer's own data sheet (catalog 422).

The XM204 card had no characteristics table. Textron Systems, the producer named in the card
itself, publishes a two-page sheet for the XM204 Top Attack Munition; it is open, no registration,
and gives the figures the card was missing:

* 4 top attack munitions per DLM (dispenser launcher module);
* 50-metre strike radius from the DLM;
* 38 kg (84 lbs) — the weight of the DLM, carried by two people;
* self-destruct: 4 hours, 48 hours, 15 days;
* 30-minute delay in arming;
* less than five minutes for the emplacement and arming sequence;
* a tantalum penetrator, redundant tracking and targeting sensors, optimised for heavy wheeled
  and tracked vehicles.

The sheet does not give the mass of one munition separately from the module, the calibre or the
penetration depth, so those rows are simply absent instead of being guessed. The 4 December 2025
fielding date already in the card stays as it was.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 422
SQLITE_PIN = (3, 45, 1)
CARD = 'ordnance-v29-ga-0392'
URL = ('https://www.textronsystems.com/sites/default/files/_documents/'
       '007_WEAPONS_XM204_SINGLE_V1_07312024.pdf')
SOURCE_ID = 'ordnance-v29-ga-0392-source-textron-2024'

ROWS = [
    ('Тип', 'противотранспортная мина (top attack munition), устанавливаемая вручную'),
    ('Изготовитель по источнику', 'Textron Systems (Hunt Valley, Мэриленд)'),
    ('Мин в одном модуле DLM', '4'),
    ('Масса модуля DLM', '38 кг (84 фунта), переносится двумя людьми'),
    ('Радиус поражения от DLM', '50 м'),
    ('Боевая часть', 'танталовый проникающий элемент'),
    ('Датчики', 'резервированные датчики сопровождения и наведения'),
    ('Цели', 'тяжёлая колёсная и гусеничная техника, включая основные боевые танки'),
    ('Самоликвидация', '4 часа, 48 часов, 15 суток'),
    ('Задержка взведения', '30 минут'),
    ('Время установки и взведения', 'менее пяти минут'),
    ('Видимость безопасного состояния', 'визуальный индикатор'),
    ('Обучение по источнику', 'требуется 8 часов'),
    ('Транспортировка', 'любым наземным транспортом или грузовым самолётом, возможна '
                         'паллетизация'),
    ('Обслуживание по источнику', 'контракт на обслуживание и запасные части не требуются'),
]

NOTE = ('Значения — лист изготовителя Textron Systems «Top Attack Munition XM204» (2024), '
        'страницы 1—2; перенесены без пересчёта. Масса отдельной мины, калибр и глубина '
        'пробития в листе не напечатаны, поэтому этих строк в таблице нет. Испытание по '
        'основному боевому танку Т-72 на полигоне Юма, упомянутое в листе, относится к '
        'опубликованным изготовителем испытаниям.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    card = cards.get(CARD)
    if card is None:
        raise RuntimeError('нет карточки: ' + CARD)
    if '## Характеристики' in card['body']:
        raise RuntimeError('таблица уже есть')

    card['body'] = insert_before_notes(card['body'],
        ['## Характеристики', table(ROWS), '## Примечания', NOTE])
    if any(source['id'] == SOURCE_ID for source in card['sources']):
        raise RuntimeError('источник уже добавлен')
    card['sources'].append({
        'id': SOURCE_ID,
        'title': 'Textron Systems — XM204 Top Attack Munition, лист изготовителя (2024), '
                 'PDF-стр. 1—2',
        'url': URL,
        'accessedAt': '2026-12-16',
    })
    print('%-28s строк: %d' % (CARD, len(ROWS)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': 1, 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
