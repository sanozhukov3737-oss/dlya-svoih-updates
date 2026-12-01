#!/usr/bin/env python3
"""Add owner-approved exterior reconstructions to previously empty cards (catalog 261)."""
import hashlib
import json
from pathlib import Path
from PIL import Image
from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build

ROOT = Path(__file__).resolve().parents[1]
AOSEARCH = ROOT.parent / 'aosearch'
VERSION = 261
TODAY = '2026-11-04'
WORK = ROOT / 'build/catalog261-reconstruction-batch'


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (260, VERSION):
        raise RuntimeError(f'Expected catalog 260 or an interrupted 261 build, got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    items = json.loads((AOSEARCH / 'v261_items.json').read_text(encoding='utf-8'))
    approved = [item for item in items if item['cardId']]
    if len(approved) != 37:
        raise RuntimeError(f'Expected 37 matched cards, got {len(approved)}')
    entries = []
    for item in approved:
        card_id = item['cardId']
        name = item['stem']
        if card_id not in cards:
            raise RuntimeError(f'Missing card: {card_id}')
        card = cards[card_id]
        if card['title'] != item['title']:
            raise RuntimeError(f'Title mismatch: {card_id}')
        title = card['title']
        stem = f'reconstruction-v261-{name.replace("_", "-")}'
        interrupted_stem = f'reconstruction-v261-{name}'
        own_stems = {stem, interrupted_stem}
        if card['images'] and any(image['id'] not in own_stems for image in card['images']):
            raise RuntimeError(f'Refusing to replace existing image: {card_id}')
        retry = AOSEARCH / 'v261_retries' / f'{name}.png'
        source_image = retry if retry.exists() else AOSEARCH / 'v261_reconstructions' / f'{name}.png'
        if not source_image.is_file():
            raise RuntimeError(f'Missing approved reconstruction: {source_image}')
        card['sources'] = [source for source in card['sources']
                           if source['id'] not in {f'source-{value}' for value in own_stems}]
        with Image.open(source_image) as source:
            raster = source.convert('RGB')
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
        full_rel = f'images/{stem}.webp'
        thumb_rel = f'thumbs/{stem}.webp'
        full = ASSETS / full_rel
        thumb = ASSETS / thumb_rel
        raster.save(full, 'WEBP', quality=90, method=6)
        miniature = raster.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=84, method=6)
        card['images'] = [{
            'id': stem,
            'localPath': full_rel,
            'caption': f'{title} — иллюстративная реконструкция только внешнего вида по открытому референсу. Не фотография и не рабочий чертёж; внутреннее устройство, маркировка, надписи, логотипы и водяные знаки не воспроизводятся.',
            'width': raster.width,
            'height': raster.height,
            'position': 0,
            'thumbnailPath': thumb_rel,
        }]
        card['thumbnailPath'] = thumb_rel
        source_title = (f'{title} — проверенный открытый референс {item["ref"]}, '
                        'локальная копия партии v261; исходное изображение в каталог не копировалось')
        card['sources'].append({
            'id': f'source-{stem}',
            'title': source_title,
            'url': None,
            'accessedAt': TODAY,
        })
        entries.append({
            'cardId': card_id,
            'imageId': stem,
            'fullSha256': hashlib.sha256(full.read_bytes()).hexdigest(),
            'thumbnailSha256': hashlib.sha256(thumb.read_bytes()).hexdigest(),
            'license': 'AI-assisted original illustrative exterior reconstruction based on open references',
            'sourceReference': item['ref'],
            'sourcePage': 0,
            'status': 'Approved by owner',
        })
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    counts = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    deferred = [{'title': item['title'], 'stem': item['stem'], 'reason': 'No exact card in catalog 260'}
                for item in items if not item['cardId']]
    (WORK / 'reconstruction-batch-v261.json').write_text(json.dumps({
        'batch': 'original-reconstruction-batch-v261',
        'generatedAt': TODAY,
        'entries': entries,
        'deferred': deferred,
        'build': counts,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'added': len(entries), 'deferred': len(deferred),
                      'remainingEmpty': sum(not card['images'] for card in data['cards']),
                      'build': counts}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
