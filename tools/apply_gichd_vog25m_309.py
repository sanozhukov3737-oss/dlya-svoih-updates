#!/usr/bin/env python3
"""Fill the improvised ВОГ-25М card from the GICHD guide it cites (catalog 309).

This was the last card in `grenades` whose source is publicly reachable. The card cites the
GICHD «Explosive Ordnance Guide for Ukraine», Third Edition, page 58, with a URL on gichd.org;
the PDF has a text layer, so the open-format table on that page can be read directly.

The page gives six fields and marks two of them — AUW and DIMENSIONS — as «Unknown». Rows that
the source does not fill are left out of the table, as in catalogs 307 and 308; the footnote
names what is missing, so the card cannot be mistaken for one with a full set of figures.

The two remaining cards of the group, РГД-5Е and РГО-Ф1-Д, cite the ДЕМЗ catalogue, which is not
available; they stay without a table and are recorded as such in the report.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 309
SQLITE_PIN = (3, 45, 1)
CARD_ID = 'ordnance-v27-vog-25m-polevaya-aviatsionnaya-peredelka'
SOURCE = ('GICHD «Explosive Ordnance Guide for Ukraine», третье издание, 2025, стр. 58 '
          '(открытая публикация по URL из источника карточки)')

ROWS = [
    ('Категория по источнику', 'осколочно-фугасная граната (Grenade – HE-Frag)'),
    ('Взрывчатое наполнение', '50 г (A-IX-1), оценка источника'),
    ('Страна происхождения по источнику', 'Чечня / Сирия / Украина'),
    ('Взрыватель', 'УЗРГМ-2'),
]

NOTE = ('Значения переписаны со страницы 58: ' + SOURCE + '. Массу в сборе (AUW) и '
        'габариты источник помечает как «Unknown» — в таблицу такие строки не переносятся. '
        'Там же сказано, что заряд, вероятно, меньше, чем у штатного ВОГ-25М, поскольку часть '
        'объёма занимает детонатор взрывателя УЗРГМ-2, и что неясно, удалён ли метательный '
        'заряд; это оценочные замечания источника, а не измеренные величины.')

UNAVAILABLE = {
    'demzref-rgd5e': 'ДЕМЗ — предоставленный каталог, сентябрь 2026, стр. 15',
    'demzref-rgo-f1-d': 'ДЕМЗ — предоставленный каталог, сентябрь 2026, стр. 14',
}


def replace_note(body, note):
    mark = 'Значения переписаны со страницы'
    at = body.find(mark)
    if at < 0:
        return body
    end = body.find(NL + NL, at)
    return body[:at] + note + (body[end:] if end > 0 else NL)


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
    card = cards.get(CARD_ID)
    if card is None:
        raise RuntimeError('Нет карточки ' + CARD_ID)

    if '## Характеристики' not in card['body']:
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики', table(ROWS), NOTE])
    else:
        card['body'] = replace_note(card['body'], NOTE)
    print('карточка:', card['title'], '| строк в таблице:', len(ROWS),
          '| символов:', len(card['body']))
    for card_id, source in UNAVAILABLE.items():
        print('  без таблицы: %-18s %s' % (card_id, source))
        if cards[card_id]['body'].count('## Характеристики'):
            raise RuntimeError('Ожидалась карточка без таблицы: ' + card_id)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': 1, 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
