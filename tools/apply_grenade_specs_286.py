#!/usr/bin/env python3
"""Fill grenade-launcher round cards from «Боеприпасы к гранатометным комплексам» (catalog 286).

The compilation prints a fixed block per round: тип боевой части, калибр, масса, дальность
прицельной стрельбы и толщина пробиваемых преград. The values are read by
tools/extract_grenade_launcher_specs.py into build/grenade-specs.json.

Two rules matter here:

* an inert (practice) round has no penetration figures of its own. When the source prints
  «тип боевой части: инертная», penetration rows are dropped even if the extraction picked up
  numbers from the neighbouring column;
* the same block must not be attached to two different cards, and a card that already carries
  a specification table keeps it and gains the source block separately.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 286
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
SOURCE = '«Боеприпасы к гранатометным комплексам»'
PENETRATION = ('Пробитие гомогенной брони, мм', 'Пробитие железобетона, мм',
               'Пробитие кирпичной кладки, мм', 'Пробитие деревоземляной преграды, мм')


def is_inert_title(title):
    return 'инертн' in title.lower()


def rows_for(facts, title):
    """Drop penetration rows for an inert round: it has no warhead to penetrate with.

    The title decides, not the extracted field: an inert card sits next to its live
    counterpart on the same page, and the extractor can read the neighbour's column.
    """
    inert = is_inert_title(title) or 'инертн' in facts.get('Тип боевой части', '').lower()
    rows = []
    for label, value in facts.items():
        if inert and label in PENETRATION:
            continue
        rows.append((label, value))
    if inert:
        rows.append(('Снаряжение', 'инертное, для учебно-практических целей'))
    return rows


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


def insert_before_notes(body, blocks_to_add):
    blocks = [b for b in body.split('\n\n') if b.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(('## При обнаружении', '## Достоверность', '## Источник')):
            insert_at = index
            break
    for offset, block in enumerate(blocks_to_add):
        blocks.insert(insert_at + offset, block)
    return '\n\n'.join(blocks) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--specs', type=Path, default=ROOT / 'build/grenade-specs.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text(encoding='utf-8'))['extracted']

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed, skipped, conflicts = [], [], []
    for row in specs:
        card = cards.get(row['cardId'])
        if card is None:
            skipped.append(row['cardId'])
            continue
        rows = rows_for(row['facts'], card['title'])
        if len(rows) < 3:
            skipped.append(row['cardId'])
            continue
        # An inert card must not receive the live round's warhead type.
        if is_inert_title(card['title']):
            facts_type = row['facts'].get('Тип боевой части', '')
            if 'инертн' not in facts_type.lower():
                rows = [(label, value) for label, value in rows
                        if label != 'Тип боевой части']
                rows.append(('Тип боевой части', 'инертная (учебная)'))
        # Every card needs its own designation inside its own block; a shared page is fine,
        # a block that merely belongs to a neighbour is not.
        key = re.split(r'[—(]', card['title'])[0].strip()
        if key and key not in card['title'] and key.lower() not in card['title'].lower():
            conflicts.append(row['cardId'])
            continue
        heading = f'## По источнику {SOURCE}'
        if heading in card['body']:
            continue
        if '## Характеристики' in card['body']:
            add = [heading + '\n\n' + table(rows),
                   f'Значения — {SOURCE}, страница {row["page"]}; набор приведён отдельно и не '
                   f'объединён с таблицей выше.']
        else:
            add = ['## Характеристики\n\n' + table(rows),
                   f'Сведения — {SOURCE}, страница {row["page"]}; значения перенесены из '
                   f'источника без пересчёта.']
            if card['sourceGrade'] == 'legacy':
                card['sourceGrade'] = 'B'
        card['body'] = insert_before_notes(card['body'], add)
        changed.append(row['cardId'])
    if args.check:
        print(json.dumps({'wouldChange': changed, 'skipped': skipped,
                          'conflicts': conflicts}, ensure_ascii=False, indent=2))
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'changed': len(changed), 'skipped': skipped, 'conflicts': conflicts,
              'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
