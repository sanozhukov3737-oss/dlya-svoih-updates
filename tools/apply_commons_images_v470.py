#!/usr/bin/env python3
"""Two more Wikimedia Commons photos for cards without an image (catalog 470).

Continuation of the «cards without an image» line (batches 436—438, 459): a second Commons search
for the remaining 115 image-less cards found two usable files:

| карточка | файл | что на снимке | лицензия |
| --- | --- | --- | --- |
| `zvo-2005-11-gbu-28` | USAF F-15E releases GBU-28.jpg | F-15E 492-й эскадрильи (RAF Lakenheath) после сброса GBU-28; бомба видна целиком под самолётом | Public domain (TSGT Michael Ammons, USAF) |
| `zvo-2020-12-spice-250` | Rafael SPICE250 quad rack mockup ILA2018.jpg | макет четырёх SPICE 250 на подвесном держателе (quad rack) на выставке ILA 2018, перед стендом табличка «SPICE250 Standoff Precision Guided Munition» | CC BY-SA 4.0 (Boevaya mashina) |

Not taken: «GBU-28 profile view picture.jpg» — узкий профиль 735×140 (осталась бы полоской);
«Spice bomb front.JPG», «Spice 1000 Aero India 2015.JPG», «Spice Bomb and Litening Pod.jpg» —
семейство Spice или более крупные модификации, а не Spice-250. По остальным карточкам без
изображений (ФАБ 50М*, артиллерийские взрыватели, выстрелы «Классификатора», морские мины,
BLU-113/116/118/122/137, MPR-500, NEB, GBU-69, AGM-88G AARGM-ER, ASMP-A, ASN4G, BL-120LG,
AR-1B, Smart Glider, M395, ZAPS, MAPG, PZ MI 85M и др.) Commons-поиск снова ничего не дал.

Pipeline как в 436—459: Special:FilePath?width=1600, webp + 256 px миниатюра, автор и лицензия
в подписи и в новом источнике `source-photo-v470-…`, без ретуши.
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
TODAY = '2026-12-20'
VERSION = 470
SQLITE_PIN = (3, 45, 1)
WORK = ROOT / 'build' / 'catalog470-commons'
MANIFEST = WORK / 'commons-images-v470.json'

ITEMS = [
    {
        'cardId': 'zvo-2005-11-gbu-28',
        'file': 'USAF F-15E releases GBU-28.jpg',
        'license': 'Public domain',
        'licenseUrl': None,
        'artist': 'TSGT Michael Ammons, USAF',
        'page': 'https://commons.wikimedia.org/wiki/File:USAF_F-15E_releases_GBU-28.jpg',
        'stem': 'photo-v470-gbu-28',
        'caption': 'GBU-28: бомба видна целиком сразу после сброса с F-15E Strike Eagle (492-я '
                   'истребительная эскадрилья, RAF Lakenheath, Великобритания). Фото: TSGT Michael '
                   'Ammons, ВВС США; общественное достояние (Public domain), уменьшение и WebP без '
                   'ретуши.',
    },
    {
        'cardId': 'zvo-2020-12-spice-250',
        'file': 'Rafael SPICE250 quad rack mockup ILA2018.jpg',
        'license': 'CC BY-SA 4.0',
        'licenseUrl': 'https://creativecommons.org/licenses/by-sa/4.0/',
        'artist': 'Boevaya mashina (Wikimedia Commons)',
        'page': 'https://commons.wikimedia.org/wiki/File:Rafael_SPICE250_quad_rack_mockup_ILA2018.jpg',
        'stem': 'photo-v470-spice-250',
        'caption': 'SPICE 250: макет четырёх бомб на подвесном держателе (quad rack) на выставке '
                   'ILA 2018; на табличке перед стендом надпись «SPICE250 Standoff Precision Guided '
                   'Munition». Это выставочный макет, а не строевой образец. Фото: Boevaya mashina, '
                   'Wikimedia Commons, CC BY-SA 4.0; уменьшение и WebP под той же лицензией, без '
                   'ретуши. Лицензия: https://creativecommons.org/licenses/by-sa/4.0/',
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
        if 'Об иллюстрации' in card['body']:
            raise RuntimeError('%s: есть раздел «Об иллюстрации»' % item['cardId'])

    if not args.apply:
        for item in ITEMS:
            print('%-30s %s' % (item['cardId'], item['file']))
        print('карточек: %d' % len(ITEMS))
        print('сухой прогон: ничего не скачано и не изменено')
        return 0

    WORK.mkdir(parents=True, exist_ok=True)
    entries = []
    for item in ITEMS:
        raster = download(item['file'])
        time.sleep(2.0)
        asset = save_asset(raster, item['stem'])
        card = cards[item['cardId']]
        upsert_image(card, item, item['stem'], asset)
        card['verifiedAt'] = TODAY
        entries.append({**item, **asset})
        print('%-30s %dx%d' % (item['cardId'], asset['width'], asset['height']))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    MANIFEST.write_text(json.dumps({
        'batch': 'commons-open-license-v470',
        'generatedAt': TODAY,
        'policy': 'Wikimedia Commons files with open licences (public domain / CC BY-SA 4.0), '
                  'found via Commons search, downscaled to 1600 px max, no retouching.',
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
