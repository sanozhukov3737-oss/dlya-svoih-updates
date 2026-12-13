#!/usr/bin/env python3
"""Normalise the mine handbook's name and drop duplicated source records (catalog 386).

Found while auditing what the reader can actually check.

## Normalise one document's name

The same offline handbook is cited under four spellings:

| Написание | Записей |
| --- | --- |
| «Справочник сапера “Минлей”» | 121 |
| «Справочник сапера Минлей.pdf» | 27 |
| «Справочник сапера Минлей» | 3 |
| «Справочник сапера «Минлей»» | 8 — вложенные кавычки одного вида |

All of them become the dominant form «Справочник сапера “Минлей”»: the file extension inside quotes is
noise, and nested «» are wrong typography that also breaks the reader's eye. Nothing else in the
record changes; page numbers and issue years stay where they are.

## Drop duplicated source records

22 cards list the same source twice — same URL and same title, different record ids, left over from
batches that merged several older records into one card. The duplicate is removed and the surviving
record keeps the fuller of the two descriptions (the one with an accessed date, then the longer
title). Records that share a URL but differ in title are **not** touched: those are different
documents (a first edition and a page-level citation of a second one), and collapsing them would
lose a citation.

This is the same class of defect as the repeated sections of batch 378, so the guard goes into
`tools/test_card_structure.py`: no card may carry two identical source records.
"""
import argparse
import json
import re
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 386
SQLITE_PIN = (3, 45, 1)

HANDBOOK = '«Справочник сапера “Минлей”»'
HANDBOOK_VARIANTS = (
    ('«Справочник сапера Минлей.pdf»', HANDBOOK),
    ('«Справочник сапера Минлей»', HANDBOOK),
    ('«Справочник сапера «Минлей»»', HANDBOOK),
    # последним, иначе предыдущая замена съест эту
    ('«Справочник сапера «Минлей»', HANDBOOK),
)


def normalise(title):
    for old, new in HANDBOOK_VARIANTS:
        title = title.replace(old, new)
    return re.sub(r'“Минлей”»»', '“Минлей”»', title)


# Медицинские карточки не трогаем: `tools/test_medical_reader_revision.py` требует, чтобы набор
# идентификаторов источников, записанный при клинической проверке v190, сохранялся полностью.
# Повторная запись там может быть следом той проверки, а не ошибкой слияния партий.
PROTECTED_SECTIONS = {'MEDICINE'}


def dedupe(card, dry):
    """Убрать записи источника, совпадающие по URL и названию."""
    if card.get('section') in PROTECTED_SECTIONS:
        return []
    sources = card.get('sources', [])
    best = {}
    order = []
    removed = []
    for source in sources:
        key = (source.get('url'), (source.get('title') or '').strip())
        if source.get('url') is None:
            order.append(source)          # офлайн-документы не трогаем: у них нет ключа
            continue
        if key not in best:
            best[key] = source
            order.append(key)
            continue
        kept = best[key]
        # выживает запись с датой обращения, затем с более длинным описанием
        if (source.get('accessedAt') or '') > (kept.get('accessedAt') or '') or \
                (len(source.get('title') or '') > len(kept.get('title') or '')
                 and source.get('accessedAt') == kept.get('accessedAt')):
            removed.append(kept['id'])
            best[key] = source
            order[order.index(key)] = key
        else:
            removed.append(source['id'])
    if not removed:
        return []
    rebuilt = []
    for item in order:
        rebuilt.append(best[item] if isinstance(item, tuple) else item)
    card['sources'] = rebuilt
    return removed


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))

    renamed = 0
    for card in data['cards']:
        for source in card.get('sources', []):
            title = source.get('title') or ''
            fixed = normalise(title)
            if fixed != title:
                source['title'] = fixed
                renamed += 1
    print('названий справочника приведено к одному виду: %d' % renamed)

    dropped, cards_touched = [], []
    for card in data['cards']:
        removed = dedupe(card, not args.apply)
        if removed:
            dropped.extend(removed)
            cards_touched.append(card['id'])
    print('карточек с повторной записью источника: %d, убрано записей: %d'
          % (len(cards_touched), len(dropped)))
    if cards_touched:
        print('  ', ', '.join(cards_touched[:10]))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'titlesNormalised': renamed, 'sourceRecordsRemoved': len(dropped),
              'cardsTouched': len(cards_touched), 'catalogVersion': VERSION,
              'cards': len(data['cards']), 'shortArticlesLeft': len(short)}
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
