#!/usr/bin/env python3
"""Add characteristics from the owner-supplied «Классификатор боеприпасов» (catalog 281).

The classifier lists, for every round, индексы, masses, снаряжение, взрыватель, капсюль,
категорию опасности and метод утилизации. Up to now those cards said only «Запись
подготовлена по предоставленному PDF» — the numbers were in the document but never read.

Only rounds, shells, bombs and charges are touched. A fuze, primer or bushing is named
*inside* a round's table, so taking its block would attribute the round's figures to the
fuze; those cards keep their current text.

Each article keeps its opening sentence and the source note, and gains a
`## Характеристики` table plus a line pointing at the classifier page. Nothing is inferred:
a field absent from the table stays absent.

Usage:
    python3 tools/apply_classifier_specs_281.py --specs build/classifier-specs.json --check
    python3 tools/apply_classifier_specs_281.py --specs build/classifier-specs.json
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 281
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
HEADING = '## Характеристики'
TABLE_HEADER = ('| Параметр | Значение |', '| --- | --- |')
LABELS = [('выстрел_индекс', 'Индекс выстрела'),
          ('выстрел_масса', 'Масса выстрела'),
          ('снаряд_индекс', 'Индекс снаряда'),
          ('снаряжение', 'Снаряжение'),
          ('снаряд_масса', 'Масса взрывчатого вещества'),
          ('взрыватель_индекс', 'Взрыватель'),
          ('капсюль', 'Капсюль-воспламенитель'),
          ('категория_опасности', 'Категория опасности'),
          ('метод_утилизации', 'Метод утилизации')]


def unit_for(key):
    return ' кг' if key in ('выстрел_масса', 'снаряд_масса') else ''


def tidy(value):
    """Undo the source's hyphenated line breaks and use Russian decimals."""
    text = str(value).replace('|', '/')
    text = re.sub(r'-\s+(?=[а-яё])', '', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return re.sub(r'(\d)\.(\d)', r'\1,\2', text)


def table_for(facts):
    rows = [TABLE_HEADER[0], TABLE_HEADER[1]]
    for key, label in LABELS:
        value = facts.get(key)
        if not value:
            continue
        rows.append(f'| {label} | {tidy(value)}{unit_for(key)} |')
    return '\n'.join(rows)


def rebuild_body(card, facts, page):
    """Keep the original description and reliability notes, insert the table after them."""
    body = card['body']
    blocks = [b for b in body.split('\n\n') if b.strip()]
    kept = [b for b in blocks if not b.startswith(HEADING)]
    table = table_for(facts)
    note = (f'Числовые данные — «Классификатор боеприпасов», страница {page}; '
            f'значения перенесены из таблицы источника без пересчёта. '
            f'Отсутствующие в таблице поля не заполнялись.')
    # Put the table before the closing source note so the article keeps its shape.
    insert_at = len(kept)
    for index, block in enumerate(kept):
        if block.startswith('## Источник') or block.startswith('## Достоверность'):
            insert_at = index
            break
    kept.insert(insert_at, HEADING + '\n\n' + table)
    kept.append(note)
    return '\n\n'.join(kept) + '\n'


MIN_FIELDS = 3


def enough(facts):
    return sum(1 for key, _ in LABELS if facts.get(key)) >= MIN_FIELDS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--specs', type=Path, default=ROOT / 'build/classifier-specs.json')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    specs = json.loads(args.specs.read_text(encoding='utf-8'))['extracted']

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed, already, thin_block = [], [], []
    for row in specs:
        if not enough(row['facts']):
            thin_block.append(row['cardId'])
            continue
        card = cards.get(row['cardId'])
        if card is None:
            raise RuntimeError(f'Missing card: {row["cardId"]}')
        if HEADING in card['body']:
            already.append(card['id'])
            continue
        card['body'] = rebuild_body(card, row['facts'], row['page'])
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
        changed.append(card['id'])
    if args.check:
        print(json.dumps({'wouldChange': len(changed), 'alreadyHasTable': len(already),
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
    SHORT_REPORT.write_text(json.dumps({
        'generatedAt': TODAY,
        'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'),
        'cards': short,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'changed': len(changed), 'alreadyHasTable': len(already),
              'tooFewFields': len(thin_block),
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
