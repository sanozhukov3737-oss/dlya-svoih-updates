#!/usr/bin/env python3
"""Add two Wikimedia Commons illustrations for cards that had none (catalog 459).

Point 1 of the remaining work: open-licence photos for the 117 cards without an image. A probe
of the English Wikipedia lead images and Commons search for the most likely candidates (УАБ,
BLU, Shahed, fuzes, mines) found only two usable files:

| карточка | файл | что на снимке | лицензия |
| --- | --- | --- | --- |
| `svo-shahed-136-geran-2` | 2023_IRGC_Aerospace_Force_achievements_Exhibition_in_Qom_(33).jpg | Shahed-136 на выставке ВВС КСИР в Куме, март 2023, вид спереди | CC BY 4.0 (Mohammadreza Jabbari) |
| `zvo-2020-12-lrso` | AGM-181_LRSO_illustration.jpg | официальная иллюстрация ВВС США (художественная визуализация) ракеты LRSO / AGM-181 | Public domain (US Air Force, Aimee Malone) |

Not taken: Spice (bomb) — фото семейства Spice под крылом (не Spice-250, как отмечено в партии
437); AGM-88 HARM (страница AARGM-ER — редирект) и MN 121 (запрос попал на дорожный знак
Миннесоты). Для остальных (ФАБ 50М*, выстрелы, взрыватели, УАБ GBU-28/69, BLU-113/116/118/122/137,
MPR-500, NEB, ASN4G, ASMP-A, Smart Glider, ОЗМ-25, МНП, ПЛТ, PMB и др.) свободных фото нет.

Pipeline тот же, что в 436—438: Special:FilePath?width=1600, webp + 256 px миниатюра, автор и
лицензия в подписи и в новом источнике `source-photo-v459-…`, без ретуши.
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
VERSION = 459
SQLITE_PIN = (3, 45, 1)
WORK = ROOT / 'build' / 'catalog459-commons'
MANIFEST = WORK / 'commons-images-v459.json'

ITEMS = [
    {
        'cardId': 'svo-shahed-136-geran-2',
        'file': '2023_IRGC_Aerospace_Force_achievements_Exhibition_in_Qom_(33).jpg',
        'license': 'CC BY 4.0',
        'licenseUrl': 'https://creativecommons.org/licenses/by/4.0/',
        'artist': 'Mohammadreza Jabbari',
        'page': 'https://commons.wikimedia.org/wiki/File:2023_IRGC_Aerospace_Force_'
                'achievements_Exhibition_in_Qom_(33).jpg',
        'stem': 'photo-v459-shahed-136',
        'caption': 'Shahed-136: выставочный образец на выставке достижений ВВС КСИР в Куме '
                   '(Иран), март 2023 года; вид спереди, на корпусе маркировка с флагом Ирана. '
                   'По подписи Wikimedia Commons это Shahed-136. Фото: Mohammadreza Jabbari, '
                   'CC BY 4.0; уменьшение и WebP под той же лицензией, без увеличения. '
                   'Лицензия: https://creativecommons.org/licenses/by/4.0/',
    },
    {
        'cardId': 'zvo-2020-12-lrso',
        'file': 'AGM-181_LRSO_illustration.jpg',
        'license': 'Public domain',
        'licenseUrl': None,
        'artist': 'US Air Force illustration / Aimee Malone',
        'page': 'https://commons.wikimedia.org/wiki/File:AGM-181_LRSO_illustration.jpg',
        'stem': 'photo-v459-lrso',
        'caption': 'LRSO (AGM-181): официальная иллюстрация ВВС США — художественная визуализация '
                   'ракеты в полёте, не фотография. Автор иллюстрации: Aimee Malone (US Air Force, '
                   'DVIDS). Общественное достояние в США; копия Wikimedia Commons, WebP без '
                   'увеличения.',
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
        'batch': 'commons-open-license-v459',
        'generatedAt': TODAY,
        'policy': 'Wikimedia Commons files with open licences (public domain / CC BY 4.0), '
                  'found via Wikipedia pageimages or Commons search, downscaled to 1600 px max, no '
                  'retouching.',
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
