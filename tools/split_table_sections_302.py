#!/usr/bin/env python3
"""Give every repeated table in one card its own labelled section (catalog 302).

Catalog 301 put a line «Вторая таблица источника.» between tables that sit in one
«## Характеристики» section. That distinguishes the sets but does not say what they are.

This pass gives each following table its own section, taking the title from the source sentence
that earlier batches left around it:

    ## Характеристики
    ...
    ## По памятке «ТМ-62М для школы»
    ...
    ## По источнику «Инженерные боеприпасы иностранных армий»

A card may already carry such a heading from an earlier batch with the table below it. In that
case the table stays where it is — inserting a second heading in front of it would leave the
original heading empty, which the audit reports as an empty section. Two headings in a row are
collapsed to the one that names a source.

Where no source sentence survives, the section is named «## Дополнительные характеристики»:
honest about being a second set without inventing an attribution.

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

VERSION = 302
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
TABLE_HEAD = '| Параметр |'
NL = chr(10)
PARA = NL + NL
FILLER = re.compile(r'^(Вторая|Третья|Четвёртая|Пятая|Шестая|\d+-я) таблица источника\.$')
SOURCE_LINE = re.compile(r'^(Значения|Сведения) — «([^»]+)»', re.M)
FALLBACK = '## Дополнительные характеристики'
SOURCE_WORDS = ('памятк', 'источник', 'справочник', 'Дополнительные')


def blocks_of(body):
    return [block for block in body.split(PARA) if block.strip()]


def join_blocks(blocks, trailing):
    return PARA.join(blocks) + (NL if trailing else '')


def source_title(note):
    found = SOURCE_LINE.search(note)
    if found is None:
        return None
    name = re.sub(r'\s+', ' ', found.group(2).strip())[:70]
    memo = 'памятк' in found.group(1).lower() or 'памятк' in note[:200].lower()
    return '## ' + ('По памятке' if memo else 'По источнику') + ' «' + name + '»'


def titled_above(result):
    """True when the block just above this table is a heading that names a source."""
    if not result:
        return False
    previous = result[-1]
    return previous.startswith('## ') and any(word in previous for word in SOURCE_WORDS)


def split_tables(body):
    blocks = blocks_of(body)
    result = []
    table_seen = 0
    for index, block in enumerate(blocks):
        if not block.startswith(TABLE_HEAD):
            if not FILLER.match(block.strip()):
                result.append(block)
            continue
        table_seen += 1
        if table_seen == 1 or titled_above(result):
            result.append(block)
            continue
        note = ''
        probe = index + 1
        while probe < len(blocks) and not blocks[probe].startswith((TABLE_HEAD, '## ')) \
                and not FILLER.match(blocks[probe].strip()):
            note += blocks[probe] + ' '
            probe += 1
        heading = source_title(note) or FALLBACK
        if heading in result:
            heading = FALLBACK if FALLBACK not in result else heading
        result.append(heading)
        result.append(block)
    return join_blocks(result, body.endswith(NL))


def collapse_empty(catalog):
    """Drop a heading immediately followed by another heading."""
    removed = 0
    for card in catalog['cards']:
        kept = []
        for block in blocks_of(card['body']):
            if kept and kept[-1].startswith('## ') and block.startswith('## '):
                if any(word in kept[-1] for word in SOURCE_WORDS):
                    removed += 1
                    continue
                if any(word in block for word in SOURCE_WORDS):
                    kept.pop()
                    removed += 1
            kept.append(block)
        card['body'] = join_blocks(kept, card['body'].endswith(NL))
    return removed


def duplicates_inside_sections(catalog):
    total = 0
    for card in catalog['cards']:
        seen = Counter()
        for block in blocks_of(card['body']):
            if block.startswith('## '):
                total += sum(1 for value in seen.values() if value > 1)
                seen = Counter()
                continue
            if not block.startswith(TABLE_HEAD):
                continue
            for line in block.split(NL):
                cells = [cell.strip() for cell in line.strip('|').split('|')]
                if len(cells) == 2 and cells[0] not in ('Параметр', '---'):
                    seen[cells[0]] += 1
        total += sum(1 for value in seen.values() if value > 1)
    return total


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/table-sections-302/report.json')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')

    before = duplicates_inside_sections(data)
    split_cards, headings, samples = 0, Counter(), []
    for card in data['cards']:
        if card['body'].count(TABLE_HEAD) < 2:
            continue
        new_body = split_tables(card['body'])
        if new_body == card['body']:
            continue
        split_cards += 1
        for block in blocks_of(new_body):
            if block.startswith('## ') and any(word in block for word in SOURCE_WORDS):
                headings[block[3:].strip()[:60]] += 1
        if len(samples) < 5:
            samples.append((card['id'], card['body'].count(TABLE_HEAD), new_body.count('## ')))
        card['body'] = new_body
    collapsed = collapse_empty(data)
    after = duplicates_inside_sections(data)

    print(f'карточек разделено по разделам: {split_cards}')
    print(f'пустых разделов убрано: {collapsed}')
    print(f'дублей внутри одного раздела: {before} -> {after}')
    print('\nновые заголовки:')
    for name, count in headings.most_common(10):
        print(f'  {count:4d}  {name}')
    for card_id, tables, sections in samples:
        print(f'  пример {card_id}: таблиц {tables}, разделов стало {sections}')

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'splitCards': split_cards,
                                       'emptyHeadingsRemoved': collapsed,
                                       'headings': dict(headings),
                                       'duplicatesBefore': before,
                                       'duplicatesAfter': after},
                                      ensure_ascii=False, indent=2) + NL, encoding='utf-8')
    print(f'\nотчёт: {args.report}')

    if not args.apply:
        print('\nсухой прогон: каталог не изменён')
        return 0
    if not split_cards and not collapsed:
        raise RuntimeError('Nothing to change')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}' + NL, encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + NL, encoding='utf-8')
    report = {'splitCards': split_cards, 'emptyHeadingsRemoved': collapsed,
              'duplicatesAfter': after, 'catalogVersion': VERSION}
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
