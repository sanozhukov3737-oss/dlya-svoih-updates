#!/usr/bin/env python3
"""Align two captions with their cards' caliber (catalog 273).

ordnance-v29-ga-0057 ("105 мм M60A2 smoke") and ga-0060 ("105 мм M84A1 smoke") carry a
caption that says "155 мм" with the same designation. The title, the summary and the
article body of both cards say 105 мм, so the caption is the outlier — a copy error from
a neighbouring 155 мм card. Only the caliber token is changed; everything else in the
caption, including the note that the file may be a studio render, stays as written.

Run tools/audit_shared_images.py afterwards: it must report no caliber contradictions.
"""
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build

VERSION = 273
SQLITE_PIN = (3, 45, 1)
FIXES = {'ordnance-v29-ga-0057': ('155 мм', '105 мм'),
         'ordnance-v29-ga-0060': ('155 мм', '105 мм')}


def main():
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed = []
    for card_id, (old, new) in FIXES.items():
        card = cards[card_id]
        fixed = 0
        for image in card['images']:
            if old in image['caption']:
                image['caption'] = image['caption'].replace(old, new)
                fixed += 1
        if fixed:
            changed.append(card_id)
        elif not any(new in image['caption'] for image in card['images']):
            raise RuntimeError(f'Unexpected caption, refusing to edit: {card_id}')
        title_caliber = new.split()[0]
        if title_caliber not in card['title']:
            raise RuntimeError(f'Card title does not carry {title_caliber}: {card_id}')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    report = {'captionsAligned': changed, 'catalogVersion': VERSION}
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
