#!/usr/bin/env python3
"""Write the drone ТТХ found by tools/extract_drone_ttx.py into the cards (catalog 293).

Thirty-four cards have a usable specification block in «Справочник по БПЛА Украины». The
figures go into the ordinary Характеристики section, the existing description and reliability
notes stay, and the note names the page the block was read from.

A card whose extracted set is implausibly short (fewer than three fields) is skipped rather
than given a table of one row.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 294
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
SOURCE = 'информационно-справочный материал'
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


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
    parser.add_argument('--specs', type=Path,
                        default=ROOT / 'research/charges-expansion-293/ttx.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text(encoding='utf-8'))['extracted']
    # A charge card may name its document in the block; keep the per-row document name.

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
        if '## Характеристики' in card['body'] or len(row['facts']) < 3:
            skipped.append(row['cardId'])
            continue
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики\n\n' + table(row['facts']),
            f'Сведения — {SOURCE}, страница {row["page"]}; значения перенесены из блока «ТТХ» '
            f'без пересчёта, отсутствующие в источнике поля не заполнялись.'])
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
        changed.append(row['cardId'])
    if args.check:
        print(json.dumps({'wouldChange': len(changed), 'skipped': len(skipped),
                          'sample': changed[:5]}, ensure_ascii=False, indent=2))
        return 0
    if not changed:
        raise RuntimeError('Nothing to apply')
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
    report = {'changed': len(changed), 'skipped': len(skipped),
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
