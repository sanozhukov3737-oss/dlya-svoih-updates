#!/usr/bin/env python3
"""Correct two captions that cite the wrong Nammo handbook page (catalog 274).

Evidence, gathered from the public Nammo Handbook, Edition 7 (August 2024),
https://www.nammo.com/wp-content/uploads/2024/09/Nammo-Handbook-2024_08_Web.cleaned.pdf:

* the catalog file photo-v153-78423916cd7f6dda.webp matches the picture on the
  "25 mm x 137 TP AND TP-T" page (64x64 normalised difference 0.381) and does not match
  the "25 mm x 137 TP-RRR AND TP-T RRR" page (0.922). The two pages use different
  pictures (0.764 between them), so the file cannot come from the TP-RRR page;
* therefore cards ordnance-v29-ga-0428 (TP-RRR) and ordnance-v29-ga-0430 (TP-T RRR),
  which share that file, cite a page whose picture is not the one shown.

Only the page reference and the explanation change; the licence line and the © Nammo
note stay as written. The other two flagged groups needed no edit: the "25 mm x 137
HEI AND HEI-T" and "25 mm x 137 HEI/SD AND HEI-T/SD" pages carry one identical picture,
and the two 30 mm x 173 HEI pages carry near-identical ones (see
research/text-quality-272/shared-images-verified.json).
"""
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build

VERSION = 274
SQLITE_PIN = (3, 45, 1)
OLD = ('Общая иллюстрация страницы 25mm x 137 TP-RRR and TP-T RRR. Она представляет '
       'семейство; отдельное исполнение на снимке не установлено. © Nammo.')
FIXES = {
    'ordnance-v29-ga-0428': ('Общая иллюстрация страницы 25mm x 137 TP AND TP-T: страница '
                             'с отдельным исполнением TP-RRR содержит другое изображение. '
                             'Отдельное исполнение на этом снимке не установлено. © Nammo.'),
    'ordnance-v29-ga-0430': ('Общая иллюстрация страницы 25mm x 137 TP AND TP-T: страница '
                             'с отдельным исполнением TP-T RRR содержит другое изображение. '
                             'Отдельное исполнение на этом снимке не установлено. © Nammo.'),
}


def main():
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed = []
    for card_id, new in FIXES.items():
        card = cards[card_id]
        hit = False
        for image in card['images']:
            if image['caption'] == OLD:
                image['caption'] = new
                hit = True
        if hit:
            changed.append(card_id)
        elif not any(image['caption'] == new for image in card['images']):
            raise RuntimeError(f'Unexpected caption, refusing to edit: {card_id}')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    report = {'captionsCorrected': changed, 'catalogVersion': VERSION}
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
