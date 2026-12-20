#!/usr/bin/env python3
"""Merge the duplicate 155-mm M825A1 cards (catalog 463).

Batch 462 replaced the tiny strips of eight `ordnance-v29-ga-*` cards with proper TM 43-0001-28
drawings and noticed that 155-mm M825A1 exists in the catalogue twice:

* `ordnance-v29-ga-0059` — «155 мм M825A1 smoke», image `exterior-462-m825a1` (new drawing, PDF 376);
* `ordnance-v29-ga-0085` — «155 мм M825A1», image `exterior-190-95cc11970baf14a5` (the same
  drawing, PDF 376, from batch 190).

Both cards give the same figures (102.6 lb / 34.9 in, WP 12.75 lb, Composition A5 21.2 g), cite
the same TM 43-0001-28 page 3-165 and the same drawing page (PDF 376). The 0085 card is removed;
the 0059 card keeps the newer drawing and gets a note about the merge. No source record of the
removed card is moved: every one of its four sources duplicates a source already present in 0059
(same title and URL), and moving source ids between cards is forbidden by the updater contract
(batch 394). The old image files of 0085 are deleted.

Cards: 2949 -> 2948 (the Android test counter in PackagedDatabaseTest.kt is updated to 2948L).
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 463
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'

KEEP = 'ordnance-v29-ga-0059'
DROP = 'ordnance-v29-ga-0085'

NOTE = ('В каталоге была вторая карточка `%s` («155 мм M825A1») с теми же характеристиками и '
        'рисунком с того же листа TM 43-0001-28 (PDF 376, `exterior-190-95cc11970baf14a5`). '
        'Она слита с этой карточкой в партии 463: обозначение, изготовитель и источник совпадают, '
        'отдельного исполнения вторая запись не описывала. Источники удалённой карточки не '
        'переносились — они дословно повторяли уже указанные здесь (TM 43-0001-28, печатная '
        'с. 3-165 / PDF 376).' % DROP)


def add_note(body, note):
    blocks = [b for b in body.split(PARA) if b.strip()]
    for i, b in enumerate(blocks):
        if b.startswith('## Примечания'):
            blocks[i] = b.rstrip() + PARA + note
            return PARA.join(blocks) + NL
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith(('## Источник', '## Достоверность', '## При обнаружении')):
            at = i
            break
    blocks.insert(at, '## Примечания')
    blocks.insert(at + 1, note)
    return PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    if KEEP not in cards or DROP not in cards:
        raise RuntimeError('нет одной из карточек: %s / %s' % (KEEP, DROP))
    keep, drop = cards[KEEP], cards[DROP]
    if 'Примечания' in keep['body'] and 'слита с этой карточкой' in keep['body']:
        raise RuntimeError('карточка уже слита')
    # sanity: same figures and the same drawing page
    if '34,9 дюйма' not in keep['body'] or '34,9 дюйма' not in drop['body']:
        raise RuntimeError('не совпадают характеристики')
    if 'PDF 376' not in json.dumps(keep['sources'], ensure_ascii=False) or \
       'PDF 376' not in json.dumps(drop['sources'], ensure_ascii=False):
        raise RuntimeError('не совпадает лист TM')

    keep['body'] = add_note(keep['body'], NOTE)
    keep['verifiedAt'] = TODAY
    if 'M825A1' not in keep['tags']:
        keep['tags'].append('M825A1')
    for tag in drop.get('tags', []):
        if tag not in keep['tags'] and not tag.startswith('155 мм M825A1'):
            keep['tags'].append(tag)

    before = len(data['cards'])
    data['cards'] = [c for c in data['cards'] if c['id'] != DROP]
    print('слито: %s <- %s; карточек: %d -> %d' % (KEEP, DROP, before, len(data['cards'])))
    if not args.apply:
        print(NL + 'сухой прогон: каталог и файлы не изменены')
        return 0

    for image in drop.get('images', []):
        for rel in (image['localPath'], image['thumbnailPath']):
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
    result = {'merged': 1, 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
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
