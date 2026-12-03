#!/usr/bin/env python3
"""Last pass on the six remaining short cards (catalog 303).

Each was checked against every available document. What the check found:

  Б-13Л1         — «Авиабоеприпасы», page 61: калибр 122 мм, длина 3178 мм, диаметр 410 мм,
                   масса снаряжённого блока 130,0 кг. The block exists; an earlier pass only saw
                   the contents line. Filled here.
  МОА 45/9, 45/13, 60/9, 60/13, ВОФБЧ-2.5
                 — the handbook lists each by designation, class and manufacturer only. Searches
                   in the open sources returned nothing: BIB v9 has MOA-120/400/900 with
                   «Dimensions: varies», and the 45/9 and 60/13 patterns do not appear anywhere.

So five cards cannot be expanded with facts. Instead of padding them with invented prose they
gain one honest sentence saying what the source does and does not contain — a reader then knows
the thinness is the source's, not an editorial choice.
"""
import argparse
import io
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 303
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
NL = chr(10)
PARA = NL + NL
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')

# Filled with figures.
B13 = ('pdf198-school5-b-13l1', 61, [
    ('Калибр', '122 мм'),
    ('Длина блока', '3178 мм'),
    ('Диаметр блока', '410 мм'),
    ('Масса снаряжённого блока', '130,0 кг'),
], 'Блок орудий Б13Л1 — авиационный блок под 122-мм неуправляемые реактивные снаряды. '
   'В таблице источника масса пустого блока не заполнена, поэтому эта строка не приводится.')

# Nothing to add: the source itself carries no figures.
LIMIT_NOTE = ('Характеристики в карточке отсутствуют не по недосмотру: предоставленный справочник '
              'приводит это изделие только обозначением, классом и изготовителем. Ни масса, ни '
              'габариты, ни состав в нём не указаны. В открытых публикациях этих исполнений также '
              'нет: «Basic Identification of Ammunition in Ukraine» v9 описывает только МОА-120, '
              'МОА-400 и МОА-900, причём с пометкой «Dimensions: varies».')
THIN = ('handbookref-v0fbch-2-5', 'handbookref-vofbch-2-5', 'handbookref-moa-45-9',
        'handbookref-moa-45-13', 'handbookref-moa-60-9', 'handbookref-moa-60-13')


def insert_before_notes(body, blocks_to_add):
    blocks = [block for block in body.split(PARA) if block.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(NOTE_HEADINGS):
            insert_at = index
            break
    for offset, block in enumerate(blocks_to_add):
        blocks.insert(insert_at + offset, block)
    return PARA.join(blocks) + NL


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += ['| ' + label + ' | ' + value + ' |' for label, value in rows]
    return NL.join(lines)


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
    card_id, page, rows, prose = B13
    card = cards[card_id]
    if '## Характеристики' not in card['body']:
        card['body'] = insert_before_notes(card['body'], [
            prose,
            '## Характеристики' + PARA + table(rows),
            'Сведения — «Авиабоеприпасы», страница ' + str(page) + '; значения перенесены из '
            'источника без пересчёта.'])
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
        changed.append(card_id)

    for card_id in THIN:
        card = cards.get(card_id)
        if card is None or LIMIT_NOTE in card['body']:
            continue
        card['body'] = insert_before_notes(card['body'], [LIMIT_NOTE])
        changed.append(card_id)

    print('карточек изменено:', len(changed))
    for card_id in changed:
        print('  ' + card_id + ' -> ' + str(len(cards[card_id]['body'])) + ' символов')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    if not changed:
        raise RuntimeError('Nothing to change')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + NL, encoding='utf-8')
    report = {'changed': changed, 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
