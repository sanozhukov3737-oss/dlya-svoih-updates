#!/usr/bin/env python3
"""Add three more Wikimedia Commons images for air-munitions cards (catalog 437).

Continuation of batch 436. Three cards get an image, each with an honest caption where the photo
shows the base item or the family rather than the exact variant:

| карточка | файл | что на снимке | лицензия |
| --- | --- | --- | --- |
| `zvo5-2020-blu-110` | Mk_83_bombs_on_USS_Saratoga_(CV-60)_in_1991.jpg | бомбы Mark 83 на авианосце (BLU-110 — проникающая БЧ на базе Mark 83) | Public domain (USN) |
| `zvo-2020-12-jsm` | Joint_Strike_Missile_Mockup_at_JA2016.jpg | макет Joint Strike Missile, JA2016 | CC BY-SA 4.0, Strak Jegan |
| `zvo-2020-12-som-b2` | SOM_cruise_missile_mockup_on_MSPO_2014.jpeg | макет семейства SOM, MSPO 2014; конкретная модификация не указана | CC BY-SA 4.0, Noblemouse |

`zvo-2020-12-spice-250` пропущена: единственное подходящее фото из статьи «Spice (bomb)» снято в
2010 году и показывает другую модификацию семейства, а «Спайс-250» появилась в 2018-м.

Same pipeline as batch 436: Special:FilePath, width 1600, webp + 256 px thumbnail, author and
licence in caption and as a new source, no retouching.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
TODAY = '2026-12-17'
VERSION = 437
SQLITE_PIN = (3, 45, 1)
WORK = ROOT / 'build' / 'catalog437-commons'
MANIFEST = WORK / 'commons-images-v437.json'

ITEMS = [
    {
        'cardId': 'zvo5-2020-blu-110',
        'file': 'Mk_83_bombs_on_USS_Saratoga_(CV-60)_in_1991.jpg',
        'license': 'Public domain',
        'artist': 'USN',
        'page': 'https://commons.wikimedia.org/wiki/File:Mk_83_bombs_on_USS_Saratoga_(CV-60)_'
                'in_1991.jpg',
        'caption': 'Бомбы Mark 83 (454 кг) на авианосце USS Saratoga, 1991 год. Проникающая '
                   'BLU-110 создана на базе этой бомбы; на снимке показана именно Mark 83. Фото: '
                   'ВМС США, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-jsm',
        'file': 'Joint_Strike_Missile_Mockup_at_JA2016.jpg',
        'license': 'CC BY-SA 4.0',
        'artist': 'Strak Jegan',
        'page': 'https://commons.wikimedia.org/wiki/File:Joint_Strike_Missile_Mockup_at_JA2016.jpg',
        'caption': 'Макет ракеты Joint Strike Missile (JSM) на выставке JA2016. Автор: Strak '
                   'Jegan, Wikimedia Commons, CC BY-SA 4.0.',
    },
    {
        'cardId': 'zvo-2020-12-som-b2',
        'file': 'SOM_cruise_missile_mockup_on_MSPO_2014.jpeg',
        'license': 'CC BY-SA 4.0',
        'artist': 'Noblemouse',
        'page': 'https://commons.wikimedia.org/wiki/File:SOM_cruise_missile_mockup_on_MSPO_2014.'
                'jpeg',
        'caption': 'Макет крылатой ракеты семейства SOM на выставке MSPO 2014 в Кельце. Конкретная '
                   'модификация на снимке не указана. Автор: Noblemouse, Wikimedia Commons, '
                   'CC BY-SA 4.0.',
    },
]


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={'User-Agent': 'DLYA-SVOIH-catalog-research/1.0'})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                return response.read()
        except Exception:
            time.sleep(8 * (attempt + 1))
    raise RuntimeError('не удалось скачать ' + url)


def download(file: str) -> Image.Image:
    quoted = urllib.parse.quote(file)
    url = f'https://commons.wikimedia.org/wiki/Special:FilePath/{quoted}?width=1600'
    raster = Image.open(io.BytesIO(fetch(url)))
    raster.load()
    if raster.mode in ('RGBA', 'LA', 'P'):
        background = Image.new('RGBA', raster.size, 'white')
        raster = Image.alpha_composite(background, raster.convert('RGBA')).convert('RGB')
    else:
        raster = raster.convert('RGB')
    raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    return raster


def save_asset(raster: Image.Image, stem: str) -> dict:
    full_rel = f'images/{stem}.webp'
    thumb_rel = f'thumbs/{stem}.webp'
    full = ASSETS / full_rel
    thumb = ASSETS / thumb_rel
    full.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    raster.save(full, 'WEBP', quality=88, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(thumb, 'WEBP', quality=84, method=6)
    return {
        'localPath': full_rel,
        'thumbnailPath': thumb_rel,
        'width': raster.width,
        'height': raster.height,
        'fullSha256': hashlib.sha256(full.read_bytes()).hexdigest(),
        'thumbnailSha256': hashlib.sha256(thumb.read_bytes()).hexdigest(),
    }


def upsert_image(card: dict, item: dict, stem: str, asset: dict) -> None:
    image = {
        'id': stem,
        'localPath': asset['localPath'],
        'caption': item['caption'],
        'width': asset['width'],
        'height': asset['height'],
        'position': max((image['position'] for image in card['images']), default=-1) + 1,
        'thumbnailPath': asset['thumbnailPath'],
    }
    card['images'] = [existing for existing in card['images'] if existing['id'] != image['id']]
    card['images'].append(image)
    card['images'].sort(key=lambda value: (value['position'], value['id']))
    card['thumbnailPath'] = card['images'][0]['thumbnailPath']
    source = {
        'id': f'source-{stem}',
        'title': f'Wikimedia Commons — {item["file"]} (автор: {item["artist"]}, '
                 f'лицензия: {item["license"]})',
        'url': item['page'],
        'accessedAt': TODAY,
    }
    card['sources'] = [existing for existing in card['sources'] if existing['id'] != source['id']]
    card['sources'].append(source)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for item in ITEMS:
        card = cards.get(item['cardId'])
        if card is None:
            raise RuntimeError('нет карточки: ' + item['cardId'])
        if card['images']:
            raise RuntimeError('%s: изображение уже есть' % item['cardId'])

    if not args.apply:
        for item in ITEMS:
            print('%-28s %s' % (item['cardId'], item['file']))
        print('карточек: %d' % len(ITEMS))
        print('сухой прогон: ничего не скачано и не изменено')
        return 0

    WORK.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, item in enumerate(ITEMS):
        raster = download(item['file'])
        time.sleep(2.0)
        short = item['cardId'].replace('pdf198-', 'p').replace('zvo-', 'z').replace('zvo5-', 'z5')
        stem = f'photo-v437-{short}'
        asset = save_asset(raster, stem)
        card = cards[item['cardId']]
        upsert_image(card, item, stem, asset)
        card['verifiedAt'] = TODAY
        entries.append({**item, 'stem': stem, **asset})
        print('%-28s %dx%d' % (item['cardId'], asset['width'], asset['height']))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    MANIFEST.write_text(json.dumps({
        'batch': 'commons-open-license-v437',
        'generatedAt': TODAY,
        'policy': 'Wikimedia Commons files with open licences (CC BY-SA 4.0 / public domain); '
                  'captions state when the photo shows the base item or the family; downscaled to '
                  '1600 px max, no retouching.',
        'entries': entries,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        print('база не собрана: SQLite новее пина 3.45.1 — запусти build_database_wsl.sh',
              file=sys.stderr)
    else:
        print(build(PRODUCTION_CATALOG, PRODUCTION_DATABASE))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
