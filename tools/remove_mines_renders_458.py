#!/usr/bin/env python3
"""Remove the eight illustrative mine renders added in batch 454 (catalog 458).

The user decided the procedurally rendered reconstructions look bad and asked to drop them.
The eight cards keep their text (nothing was changed there in batches 454–457) and return to
the state before batch 454: no image, no `source-reconstruction-v454-*` record. The
`reconstruction-v454-*` files are deleted from `app/src/main/assets/images` and `thumbs`.

The PMA-1A card fix from batch 457 (MRUD table removed, ERDC dimensions 144 x 64 x 35 mm added)
stays: it is a factual correction, not a render.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 458
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'

CARDS = [
    'mine-audit-v26-su-plt-4m',
    'mine-audit-v26-su-plt-5',
    'mine-audit-v26-su-plt-6',
    'ordnance-v27-krab-m-oboznachenie-ne-podtverzhdeno',
    'ordnance-v27-udm-3-oboznachenie-ne-podtverzhdeno',
    'mine-audit-v25-yu-pmb-1',
    'mine-audit-v25-yu-pmb-2',
    'mine-audit-v25-yu-pmb-3',
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    removed = []

    for card_id in CARDS:
        card = cards[card_id]
        keep_images = [i for i in card['images'] if not i['id'].startswith('reconstruction-v454-')]
        keep_sources = [s for s in card['sources']
                        if not s['id'].startswith('source-reconstruction-v454-')]
        gone = [i for i in card['images'] if i not in keep_images]
        if not gone and len(keep_sources) == len(card['sources']):
            raise RuntimeError(f'{card_id}: нечего удалять (ожидались рендеры партии 454)')
        for image in gone:
            removed.append((card_id, image['localPath'], image['thumbnailPath'], image['id']))
        if not args.apply:
            card['images'] = keep_images
            card['sources'] = keep_sources
        else:
            card['images'] = keep_images
            card['sources'] = keep_sources
        card['verifiedAt'] = TODAY

    print('к удалению изображений:', len(removed))
    for card_id, full, thumb, image_id in removed:
        print('  ', card_id, image_id)
    if not args.apply:
        print(NL + 'сухой прогон: каталог и файлы не изменены')
        return 0

    for card_id, full, thumb, image_id in removed:
        for rel in (full, thumb):
            path = ASSETS / rel
            if path.is_file():
                path.unlink()
            else:
                print('нет файла:', rel, file=sys.stderr)

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'removed': len(removed), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
              'cardsWithoutImages': sum(1 for c in data['cards'] if not c['images']),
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
