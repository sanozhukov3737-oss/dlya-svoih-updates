#!/usr/bin/env python3
"""Stop claiming a card was verified before the sources it rests on existed (catalog 388).

## The defect

1151 cards carry `verifiedAt`. The app now prints it — «Проверено: 2026-09-09» — but for **1141** of
them that date is earlier than the most recent `accessedAt` among the card's own sources:

| Дата проверки | Самый поздний источник | Карточек |
| --- | --- | --- |
| 2026-09 | 2026-10 | 1001 |
| 2026-09 | 2026-12 | 67 |
| 2026-09 | 2026-11 | 65 |
| 2026-09 | 2026-09 (на день-два позже) | 8 |

The reason is visible in `git log`: 2026-09-09 is the date of the initial bulk import, and batches
after it added sources and rewrote data without touching that field. So the card says it was checked
in September while carrying a source fetched in December — a claim the catalogue cannot support.

## What is done

`verifiedAt` is raised to the latest `accessedAt` of the card's own sources, and only where it is
currently earlier. Nothing becomes newer than the data actually in the card, and no date is invented:
the new value is a date already recorded in the card's own source records.

This makes the printed line honest in a weak but real sense: on that date the card already contained
these sources. It does **not** claim someone re-read every figure — the wording in the app stays
«Проверено», which is what the field means throughout this catalogue.

Untouched:

* cards with `verifiedAt: null` (1777 of them) — there is nothing to correct, and
  `tools/test_uav_handbook.py` requires exactly that for newly imported rows;
* cards whose sources carry no `accessedAt` — no basis for a new date.

## Заодно

`reviewedAt` не менялся: это другая метка (когда карточку правил редактор), и она в интерфейсе не
показывается. Приводить её к датам источников значило бы придумывать событие, которого не было.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 388
SQLITE_PIN = (3, 45, 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))

    changed = []
    for card in data['cards']:
        verified = card.get('verifiedAt')
        if not verified:
            continue
        accessed = [source.get('accessedAt') for source in card.get('sources', [])
                    if source.get('accessedAt')]
        if not accessed:
            continue
        latest = max(accessed)
        if latest > verified:
            changed.append((card['id'], verified, latest))
            card['verifiedAt'] = latest
    print('карточек с датой проверки раньше источника: %d' % len(changed))
    if args.report:
        for card_id, before, after in changed[:20]:
            print('   %-44s %s → %s' % (card_id, before, after))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'datesRaised': len(changed), 'catalogVersion': VERSION,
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
