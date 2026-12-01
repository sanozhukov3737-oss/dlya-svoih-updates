#!/usr/bin/env python3
"""Add owner-approved exterior reconstructions to previously empty cards (catalog 271).

Batch inputs live inside the repository: content/inputs/v271/items.json and one PNG per
item. Earlier batches read from a scratch folder outside the project (ROOT.parent/aosearch),
which is not reproducible and no longer exists; this script only reads from the repository.

Usage:
    python3 tools/apply_reconstruction_batch271.py           # apply an approved batch
    python3 tools/apply_reconstruction_batch271.py --check   # validate inputs, change nothing
"""
import argparse
import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 271
TODAY = '2026-12-01'
INPUT = ROOT / 'content/inputs/v271'
WORK = ROOT / 'build/catalog271-reconstruction-batch'
SQLITE_PIN = (3, 45, 1)
CAPTION = ('{title} — иллюстративная реконструкция только внешнего вида по открытому '
           'референсу {ref}. Не фотография и не рабочий чертёж; внутреннее устройство, '
           'маркировка, надписи, логотипы и водяные знаки не воспроизводятся.')
FIELDS = ('cardId', 'stem', 'title', 'ref', 'license', 'author', 'sourceUrl')


def load_items():
    path = INPUT / 'items.json'
    if not path.is_file():
        raise RuntimeError(f'Missing batch input: {path}')
    items = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(items, list) or not items:
        raise RuntimeError(f'{path} must hold a non-empty list of approved items')
    for item in items:
        missing = [field for field in FIELDS if not str(item.get(field, '')).strip()]
        if missing:
            raise RuntimeError(f'{item.get("cardId", "?")}: missing {", ".join(missing)}')
        if not item['sourceUrl'].startswith('https://'):
            raise RuntimeError(f'{item["cardId"]}: sourceUrl must use HTTPS')
        picture = INPUT / f'{item["stem"]}.png'
        if not picture.is_file():
            raise RuntimeError(f'{item["cardId"]}: missing reference image {picture}')
        with Image.open(picture) as probe:
            probe.verify()
    if len({item['cardId'] for item in items}) != len(items):
        raise RuntimeError('Duplicate cardId in batch')
    return items


def apply(items):
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or an interrupted {VERSION} build, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    entries = []
    for item in items:
        card_id, name = item['cardId'], item['stem']
        if card_id not in cards:
            raise RuntimeError(f'Missing card: {card_id}')
        card = cards[card_id]
        if card['title'] != item['title']:
            raise RuntimeError(f'Title mismatch: {card_id}: {card["title"]!r} != {item["title"]!r}')
        stem = f'reconstruction-v{VERSION}-{name.replace("_", "-")}'
        own = {stem, f'reconstruction-v{VERSION}-{name}'}
        if card['images'] and any(image['id'] not in own for image in card['images']):
            raise RuntimeError(f'Refusing to replace an existing image: {card_id}')
        with Image.open(INPUT / f'{name}.png') as source:
            raster = source.convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full_rel, thumb_rel = f'images/{stem}.webp', f'thumbs/{stem}.webp'
        full, thumb = ASSETS / full_rel, ASSETS / thumb_rel
        full.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        raster.save(full, 'WEBP', quality=90, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=84, method=6)
        card['images'] = [{
            'id': stem,
            'localPath': full_rel,
            'caption': CAPTION.format(title=card['title'], ref=item['ref']),
            'width': raster.width,
            'height': raster.height,
            'position': 0,
            'thumbnailPath': thumb_rel,
        }]
        card['thumbnailPath'] = thumb_rel
        card['sources'] = [source for source in card['sources']
                           if source['id'] != f'source-{stem}']
        card['sources'].append({
            'id': f'source-{stem}',
            'title': (f'{card["title"]} — открытый референс {item["ref"]}; реконструкция '
                      f'выполнена для этой карточки, автор референса: {item["author"]}, '
                      f'лицензия: {item["license"]}'),
            'url': item['sourceUrl'],
            'accessedAt': TODAY,
        })
        entries.append({
            'cardId': card_id,
            'imageId': stem,
            'fullSha256': hashlib.sha256(full.read_bytes()).hexdigest(),
            'thumbnailSha256': hashlib.sha256(thumb.read_bytes()).hexdigest(),
            'license': item['license'],
            'author': item['author'],
            'sourceReference': item['ref'],
            'sourceUrl': item['sourceUrl'],
            'status': 'Approved by owner',
        })
    data['contentVersion'] = data['catalogVersion'] = VERSION
    return data, entries


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true',
                        help='validate the batch inputs without changing the catalog')
    args = parser.parse_args()
    items = load_items()
    if args.check:
        print(json.dumps({'approved': len(items), 'cards': [item['cardId'] for item in items],
                          'catalogVersion': json.loads(
                              PRODUCTION_CATALOG.read_text(encoding='utf-8'))['contentVersion']},
                         ensure_ascii=False, indent=2))
        return 0
    data, entries = apply(items)
    WORK.mkdir(parents=True, exist_ok=True)
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        counts = {'database': f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              f'3.45.1 pin; run tools/build_database_wsl.sh'}
        print(counts['database'], file=sys.stderr)
        return 0
    counts = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    (WORK / f'reconstruction-batch-v{VERSION}.json').write_text(json.dumps({
        'batch': f'original-reconstruction-batch-v{VERSION}',
        'generatedAt': TODAY,
        'entries': entries,
        'build': counts,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(entries),
                      'remainingEmpty': sum(not card['images'] for card in data['cards']),
                      'build': counts}, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
