#!/usr/bin/env python3
"""Rename the source ids that came across with a merge — they break catalog updates (catalog 394).

## Why the 0.3.150 build failed on the emulator

The release workflow installs the previous release (0.3.133), launches it, then installs the new APK
and opens it. On that first launch the app sees `bundledVersion 393 > installedVersion 190` and runs
`ContentUpdater.apply` over the existing database:

1. marks every current card `archived = 1`;
2. upserts the cards of the new seed and, per card, wipes and re-inserts its images, sources and
   countries;
3. only **after** that calls `pruneArchived()`, which deletes the cards that are gone together with
   their remaining rows.

In batch 390 two duplicate cards were merged, and their source records were **moved to the surviving
card keeping their old ids** (`ordnance-v27-m57-app-m57-kuba-source-0`, `nato-mines-2024-it-ts50-
methodichka` and so on). In batch 393 the duplicate cards were deleted. On a device that still has
the old card, its source rows survive until `pruneArchived`, so inserting the same source id under the
new card hits `UNIQUE constraint failed: sources.id` — the import throws and the app shows
«Не удалось открыть локальную базу».

The debug instrumented test `bundledCatalogUpdatePassesValidationAndPreservesUserData` did not catch
it: it runs on a fresh database that never contained the vanished card.

## What is done

Eight moved source ids are renamed so they carry the surviving card's id and cannot collide with the
old rows:

| Карточка | Старый id | Новый id |
| --- | --- | --- |
| `ordnance-v30-app-m57-kndr` | `ordnance-v27-m57-app-m57-kuba-source-0` | `ordnance-v30-app-m57-kndr-merged-source-0` |
| … | `…-recheck-pass34`, `…-recheck-pass37`, `…-ru-recheck-pass39` | `…-merged-recheck-pass34/37/39` |
| … | `reference-v186-ordnance-v27-m57-app-m57-kuba` | `ordnance-v30-app-m57-kndr-merged-reference-v186` |
| … | `source-halo-m57` | `ordnance-v30-app-m57-kndr-merged-halo-m57` |
| … | `source-monitor-kp-m57` | `ordnance-v30-app-m57-kndr-merged-monitor-kp` |
| `eng-ts-50` | `nato-mines-2024-it-ts50-methodichka` | `eng-ts-50-merged-nato-2024-methodichka` |

## Проверка

Обновление смоделировано в Python поверх настоящей базы 0.3.133: пометить всё архивным, залить
карточки нового каталога, очистить и заново вставить их изображения, источники и страны, затем
`pruneArchived`. До правки падало на `sources.id`, после — проходит без ошибок. Та же симуляция
против каталога 388 (релиз 0.3.149) до правки давала 8 конфликтов.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 394
SQLITE_PIN = (3, 45, 1)

RENAMES = {
    'ordnance-v30-app-m57-kndr': {
        'ordnance-v27-m57-app-m57-kuba-recheck-pass34':
            'ordnance-v30-app-m57-kndr-merged-recheck-pass34',
        'ordnance-v27-m57-app-m57-kuba-recheck-pass37':
            'ordnance-v30-app-m57-kndr-merged-recheck-pass37',
        'ordnance-v27-m57-app-m57-kuba-ru-recheck-pass39':
            'ordnance-v30-app-m57-kndr-merged-ru-recheck-pass39',
        'ordnance-v27-m57-app-m57-kuba-source-0':
            'ordnance-v30-app-m57-kndr-merged-source-0',
        'reference-v186-ordnance-v27-m57-app-m57-kuba':
            'ordnance-v30-app-m57-kndr-merged-reference-v186',
        'source-halo-m57': 'ordnance-v30-app-m57-kndr-merged-halo-m57',
        'source-monitor-kp-m57': 'ordnance-v30-app-m57-kndr-merged-monitor-kp',
    },
    'eng-ts-50': {
        'nato-mines-2024-it-ts50-methodichka': 'eng-ts-50-merged-nato-2024-methodichka',
    },
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    existing_ids = {source['id'] for card in data['cards'] for source in card['sources']}
    renamed = 0
    for card_id, mapping in RENAMES.items():
        card = cards[card_id]
        for source in card['sources']:
            new_id = mapping.get(source['id'])
            if not new_id:
                continue
            if new_id in existing_ids:
                raise RuntimeError('новый id уже занят: ' + new_id)
            existing_ids.discard(source['id'])
            source['id'] = new_id
            existing_ids.add(new_id)
            renamed += 1
    print('переименовано id источников: %d' % renamed)
    if renamed != sum(len(v) for v in RENAMES.values()):
        raise RuntimeError('переименовано не всё: %d' % renamed)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'renamed': renamed, 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
