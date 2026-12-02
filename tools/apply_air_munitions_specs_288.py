#!/usr/bin/env python3
"""Fill air-munition cards from «Авиабоеприпасы» (catalog 288).

tools/extract_air_munitions_specs.py reads the per-item blocks into build/avia-specs.json:
heading with the designation, then parameter lines with the value underneath. This script
writes those pairs into the cards.

The source leaves some cells empty — С-8ОФ has no mass, only снаряжение and взрыватель — so a
card receives only the fields the document filled, and the note says which edition was read.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 288
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
SOURCE = '«Авиабоеприпасы»'
CONTROL = re.compile("[\\x00-\\x08\\x0b\\x0c\\x0e-\\x1f]")
PARAM_WORDS = ('Масса', 'Длина', 'Диаметр', 'Калибр', 'Снаряжение', 'Взрыватель', 'Вес')


def usable(name, value):
    if CONTROL.search(value) or len(value) > 70:
        return False
    return not any(word in value for word in ('взрыватель', 'Взрыватель')) or 'Взрыватель' in name


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


# The same headings ReaderContent treats as service sections; anything placed after them is
# stripped from the article and never reaches the reader.
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')


def insert_before_notes(body, blocks_to_add):
    blocks = [b for b in body.split('\n\n') if b.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(NOTE_HEADINGS):
            insert_at = index
            break
    for offset, block in enumerate(blocks_to_add):
        blocks.insert(insert_at + offset, block)
    return '\n\n'.join(blocks) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--specs', type=Path, default=ROOT / 'build/avia-specs.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text(encoding='utf-8'))['matched']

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
        if len(rows) < 2:
            skipped.append(row['cardId'])
            continue
        heading = f'## По источнику {SOURCE}'
        if heading in card['body']:
            continue
        insert = heading + '\n\n' + table(rows)
        note = (f'Значения — {SOURCE}, страница {row["page"]}, раздел «{row["heading"][:70]}»; '
                f'в источнике часть ячеек пуста, поэтому приведены только заполненные поля.')
        card['body'] = insert_before_notes(card['body'], [insert, note])
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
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
