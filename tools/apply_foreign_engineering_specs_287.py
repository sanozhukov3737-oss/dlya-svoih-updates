#!/usr/bin/env python3
"""Fill cards from «Инженерные боеприпасы иностранных армий» (catalog 287).

The reference prints a «Тактико-технические характеристики» block for most items: one
parameter per line with its value underneath. tools/extract_foreign_engineering_specs.py reads
those pairs; this script writes them.

Same convention as before: a card that already has a specification table keeps it and gains
the source block separately; a card without one gets the ordinary Характеристики section.
A pair whose value still looks like prose rather than a figure is dropped, not guessed at.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 287
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
SOURCE = '«Инженерные боеприпасы иностранных армий» (Новосибирск, справочный материал)'
PARAM_NAMES = ('Тип мины', 'Корпус', 'Масса', 'Вес', 'Высота', 'Диаметр', 'Длина', 'Ширина',
               'Усилие', 'Время', 'Взрыватель', 'Радиус', 'Толщина', 'Чувствительность')


CONTROL = re.compile("[\x00-\x08\x0b\x0c\x0e-\x1f]")


def usable(name, value):
    """Keep short factual values; a paragraph is prose, not a specification row.

    Some PDF pages use control characters as digit placeholders («, кг» instead of
    «1,2 кг»). A value containing them is not a figure, so the row is dropped rather than
    written into the catalog as a broken number.
    """
    if len(value) > 70:
        return False
    if CONTROL.search(value):
        return False
    if any(other in value for other in PARAM_NAMES):
        return False
    return True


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
    parser.add_argument('--specs', type=Path, default=ROOT / 'build/foreign-specs.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text(encoding='utf-8'))['extracted']

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed, skipped = [], []
    for row in specs:
        card = cards.get(row['cardId'])
        if card is None:
            skipped.append(row['cardId'])
            continue
        rows = [(name, value) for name, value in row['facts'] if usable(name, value)]
        if len(rows) < 4:
            skipped.append(row['cardId'])
            continue
        heading = f'## По справочнику {SOURCE}'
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
        print(json.dumps({'wouldChange': len(changed), 'skipped': skipped}, ensure_ascii=False))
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
    report = {'changed': len(changed), 'skipped': skipped,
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
