#!/usr/bin/env python3
"""Remove the two archived cards from the catalog: the updater refuses them (catalog 393).

## The problem

Batch 390 merged two duplicate cards (APP M-57 and TS-50) and set `archived: 1` on the duplicates,
believing the app would simply hide them. It does hide them — every query carries
`WHERE c.archived = 0` — but the **catalog validator refuses any archive flag**:

```kotlin
// ContentUpdater.validate()
require(card.rowId > 0 && !card.archived)
```

`importPack` runs that check on the incoming database before applying it. A catalog carrying
`archived: 1` would fail validation on every device, and nobody would get the update. The test suite
did not catch it because no test checked that the catalog is free of archived cards.

The app's own mechanism for a vanished card is different: on import it marks all current cards
`archived = 1` (`archiveCards`), inserts the new catalog, then `pruneArchived()` deletes the ones that
were not in favourites or reading history. So a card that disappeared from the catalog is handled by
the app itself — the package must simply not contain it.

## What is done

The two merged duplicates are **deleted** from `content/catalog.json`:

* `ordnance-v27-m57-app-m57-kuba` — its content lives in `ordnance-v30-app-m57-kndr` (batch 390);
* `nato-mines-2024-it-ts50` — its table lives in `eng-ts-50` (batch 390).

No other card refers to their ids (checked: no body mentions them), so nothing breaks.

`app/src/androidTest/java/ru/dlyasvoih/app/PackagedDatabaseTest.kt` expects the card count —
2928 becomes **2926**.

## Сторож

`tools/test_card_structure.py` gains a check that no card in the catalog is flagged `archived`. This
is the exact rule the Kotlin validator enforces, and it is now enforced on the Python side too, so
the same mistake cannot reach a release again.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 393
SQLITE_PIN = (3, 45, 1)
TEST = Path(__file__).resolve().parents[1] / 'app/src/androidTest/java/ru/dlyasvoih/app/PackagedDatabaseTest.kt'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    archived = [card for card in data['cards'] if card.get('archived')]
    if not archived:
        raise RuntimeError('архивных карточек уже нет')
    print('архивных карточек к удалению: %d — %s'
          % (len(archived), ', '.join(card['id'] for card in archived)))

    ids = {card['id'] for card in archived}
    for card in data['cards']:
        if card['id'] in ids:
            continue
        if any(pid in card['body'] for pid in ids):
            raise RuntimeError('карточка %s ссылается на удаляемую' % card['id'])
    data['cards'] = [card for card in data['cards'] if card['id'] not in ids]
    print('карточек стало: %d' % len(data['cards']))

    test_text = TEST.read_text(encoding='utf-8')
    if 'assertEquals(2928L, cursor.getLong(0))' not in test_text:
        raise RuntimeError('в PackagedDatabaseTest.kt не найдено ожидаемое число карточек')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    TEST.write_text(test_text.replace('assertEquals(2928L, cursor.getLong(0))',
                                      'assertEquals(2926L, cursor.getLong(0))'), encoding='utf-8')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'removed': len(ids), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'shortArticlesLeft': len(short)}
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
