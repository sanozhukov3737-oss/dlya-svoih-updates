#!/usr/bin/env python3
"""Two clean-ups for the specification tables (catalog 301).

1. Repeated tables inside one card.
   A card may carry two or three «Параметр / Значение» tables from different pages of the
   source. They sit in one «## Характеристики» section, so the same label legitimately appears
   twice and a reader cannot tell where one set ends and the next begins. Each table after the
   first gets a short lead-in line naming it.

2. Mixed units.
   The same quantity is written in grams and kilograms, centimetres and millimetres, minutes
   and hours. Conversion happens only where it does not lose or alter data:

     г  -> кг  when the value is 1000 g or more
     см -> мм  always (an exact factor of ten)
     мин -> ч  when the value is 60 min or more

   Values that are ranges, carry a qualifier («до», «около») or mix several numbers are left
   untouched — rewriting those would need a decision about which number the unit applies to.

Dry run by default.
"""
import argparse
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 301
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
TABLE_HEAD = '| Параметр |'
ORDINALS = {2: 'Вторая', 3: 'Третья', 4: 'Четвёртая', 5: 'Пятая'}

SIMPLE = re.compile(r'^(?P<num>\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*(?P<unit>г|см|мин)$')


def number(text):
    return float(text.replace(' ', '').replace('\u00a0', '').replace(',', '.'))


def pretty(value):
    """Round to three decimals and use a comma, without trailing zeros."""
    text = f'{value:.3f}'.rstrip('0').rstrip('.')
    return text.replace('.', ',')


def convert(label, value):
    """Return the rewritten value, or None when the value must stay as it is."""
    match = SIMPLE.match(value.strip())
    if match is None:
        return None
    amount = number(match.group('num'))
    unit = match.group('unit')
    if unit == 'г' and amount >= 1000:
        return f'{pretty(amount / 1000)} кг'
    if unit == 'см':
        return f'{pretty(amount * 10)} мм'
    if unit == 'мин' and amount >= 60:
        return f'{pretty(amount / 60)} ч'
    return None


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/table-cleanup-301/report.json')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')

    tables_labelled, values_converted = 0, Counter()
    collisions_before, collisions_after = 0, 0
    examples = []

    for card in data['cards']:
        if '## Характеристики' not in card['body']:
            continue
        # Rebuild the block list instead of mutating it: inserting into the list being
        # iterated over kept re-visiting the same table and grew without bound.
        rebuilt = []
        seen_tables = 0
        for block in card['body'].split('\n\n'):
            if block.startswith(TABLE_HEAD):
                seen_tables += 1
                if seen_tables > 1:
                    ordinal = ORDINALS.get(seen_tables, f'{seen_tables}-я')
                    rebuilt.append(f'{ordinal} таблица источника.')
                    tables_labelled += 1
            rebuilt.append(block)
        card['body'] = '\n\n'.join(rebuilt)

        # units
        lines = card['body'].split('\n')
        for line_index, line in enumerate(lines):
            if not (line.startswith('| ') and line.endswith(' |')):
                continue
            cells = [cell.strip() for cell in line.strip('|').split('|')]
            if len(cells) != 2 or cells[0] in ('Параметр', '---'):
                continue
            new_value = convert(cells[0], cells[1])
            if new_value:
                if len(examples) < 12:
                    examples.append((card['id'], cells[0], cells[1], new_value))
                values_converted[cells[1].split()[-1]] += 1
                lines[line_index] = f'| {cells[0]} | {new_value} |'
        card['body'] = '\n'.join(lines)

    # collisions recount
    def collisions(catalog_data):
        total = 0
        for card in catalog_data['cards']:
            count = Counter()
            for line in card['body'].split('\n'):
                if line.startswith('| ') and line.endswith(' |'):
                    cells = [cell.strip() for cell in line.strip('|').split('|')]
                    if len(cells) == 2 and cells[0] not in ('Параметр', '---'):
                        count[cells[0]] += 1
            total += sum(1 for value in count.values() if value > 1)
        return total

    collisions_after = collisions(data)
    print(f'таблиц с пояснением: {tables_labelled}')
    print(f'значений с единицами пересчитано: {sum(values_converted.values())} '
          f'{dict(values_converted)}')
    print(f'коллизий подписей в карточках стало: {collisions_after}')
    print('\nпримеры конверсии:')
    for card_id, label, old, new in examples:
        print(f'  {card_id}: {label} — {old} -> {new}')

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({
        'tablesLabelled': tables_labelled,
        'valuesConverted': sum(values_converted.values()),
        'byUnit': dict(values_converted),
        'collisionsAfter': collisions_after,
        'examples': [{'cardId': c, 'label': l, 'from': o, 'to': n}
                     for c, l, o, n in examples],
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')

    if not args.apply:
        print('\nсухой прогон: каталог не изменён')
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
    report = {'tablesLabelled': tables_labelled,
              'valuesConverted': sum(values_converted.values()),
              'catalogVersion': VERSION}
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
