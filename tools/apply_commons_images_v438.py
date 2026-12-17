#!/usr/bin/env python3
"""Add six Wikimedia Commons images for remaining cards without photos (catalog 438).

Continuation of batches 436—437. Each file was found either through the English Wikipedia article
of the same designation (pageimages) or through a Commons search, and its licence was read from the
Commons file page:

| карточка | файл | что на снимке | лицензия |
| --- | --- | --- | --- |
| `zvo-2005-11-gbu-10` | GBU-10 profile view picture.jpg | GBU-10 Paveway II, вид сбоку | Public domain (USAF) |
| `zvo-2005-11-gbu-27` | GBU-27 profile view picture.jpg | GBU-27 Paveway III, вид сбоку | Public domain (USAF) |
| `zvo5-2020-blu-111` | US Navy 020305-N-1587C-073 BLU-111 penetrator.jpg | бомбы BLU-111 на авианосце USS John C. Stennis, 2002 | Public domain (US Navy) |
| `zvo-2020-12-agm-183-arrw` | AGM-183A ARRW on a B-52, June 2019 (190612-F-HP195-0014) (cropped).jpg | AGM-183A на B-52, первый вывозной полёт, июнь 2019 | Public domain (USAF / Christopher Okula) |
| `nato-mines-2024-us-m77` | M77 Cluster Munition With Hand.jpg | суббоеприпасы M77, рука для масштаба | Public domain (Jackehammond) |
| `nato-mines-2024-it-vs50` | MAG deminer disarms VS-50 landmine in Dohuk governorate.jpg | сапёр MAG разряжает VS-50, мухафаза Дохук (Ирак) | CC BY 4.0 (MAG — Mines Advisory Group) |

`zvo5-2020-blu-122` не взята: найденный файл «BLU-122 penetration.png» показывает испытание
пробивания (всплеск), а не само изделие, для опознания он не годится. Прочие карточки остатка
(ФАБ 50М*, взрыватели, патроны, BLU-113/116/118/137, GBU-28/69, LRSO, MPR-500, NEB, Smart Glider,
Spike ER2, Ahah/Шахед, ОЗМ-25, ПМБ, МНП и другие) изображений под открытой лицензией не нашли.

Pipeline тот же, что в 436—437: Special:FilePath?width=1600, webp + 256 px миниатюра, автор и
лицензия в подписи и в новом источнике `source-photo-v438-…`, без ретуши.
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
VERSION = 438
SQLITE_PIN = (3, 45, 1)
WORK = ROOT / 'build' / 'catalog438-commons'
MANIFEST = WORK / 'commons-images-v438.json'

ITEMS = [
    {
        'cardId': 'zvo-2005-11-gbu-10',
        'file': 'GBU-10 profile view picture.jpg',
        'license': 'Public domain',
        'artist': 'US Air Force',
        'page': 'https://commons.wikimedia.org/wiki/File:GBU-10_profile_view_picture.jpg',
        'caption': 'Управляемая авиабомба GBU-10 Paveway II, вид сбоку. Фото: ВВС США, Wikimedia '
                   'Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2005-11-gbu-27',
        'file': 'GBU-27 profile view picture.jpg',
        'license': 'Public domain',
        'artist': 'US Air Force',
        'page': 'https://commons.wikimedia.org/wiki/File:GBU-27_profile_view_picture.jpg',
        'caption': 'Управляемая авиабомба GBU-27 Paveway III, вид сбоку. Фото: ВВС США, Wikimedia '
                   'Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo5-2020-blu-111',
        'file': 'US Navy 020305-N-1587C-073 BLU-111 penetrator.jpg',
        'license': 'Public domain',
        'artist': 'U.S. Navy photo by Photographer’s Mate 3rd Class Alta I. Cutler',
        'page': 'https://commons.wikimedia.org/wiki/File:US_Navy_020305-N-1587C-073_BLU-111_'
                'penetrator.jpg',
        'caption': 'Проникающие бомбы BLU-111, подготовленные к подвеске на авианосце USS John C. '
                   'Stennis, 5 марта 2002 года. Фото: ВМС США, Wikimedia Commons, общественное '
                   'достояние.',
    },
    {
        'cardId': 'zvo-2020-12-agm-183-arrw',
        'file': 'AGM-183A ARRW on a B-52, June 2019 (190612-F-HP195-0014) (cropped).jpg',
        'license': 'Public domain',
        'artist': 'U.S. Air Force / Christopher Okula',
        'page': 'https://commons.wikimedia.org/wiki/File:AGM-183A_ARRW_on_a_B-52,_June_2019_'
                '(190612-F-HP195-0014)_(cropped).jpg',
        'caption': 'Прототип AGM-183A ARRW под крылом B-52 перед первым вывозным полётом, авиабаза '
                   'Эдвардс, 12 июня 2019 года. Фото: ВВС США / Christopher Okula, Wikimedia '
                   'Commons, общественное достояние.',
    },
    {
        'cardId': 'nato-mines-2024-us-m77',
        'file': 'M77 Cluster Munition With Hand.jpg',
        'license': 'Public domain',
        'artist': 'Jackehammond',
        'page': 'https://commons.wikimedia.org/wiki/File:M77_Cluster_Munition_With_Hand.jpg',
        'caption': 'Учебные (инертные, с маркировкой INERT) суббоеприпасы M77 из кассетной боевой '
                   'части: корпус, ленточный стабилизатор и взрыватель показаны отдельно; рука для '
                   'масштаба. Автор: Jackehammond, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'nato-mines-2024-it-vs50',
        'file': 'MAG deminer disarms VS-50 landmine in Dohuk governorate.jpg',
        'license': 'CC BY 4.0',
        'artist': 'MAG (Mines Advisory Group)',
        'page': 'https://commons.wikimedia.org/wiki/File:MAG_deminer_disarms_VS-50_landmine_in_'
                'Dohuk_governorate.jpg',
        'caption': 'Сапёр организации MAG (Mines Advisory Group) обезвреживает мину VS-50 в '
                   'мухафазе Дохук (Ирак). Автор: MAG, Wikimedia Commons, CC BY 4.0.',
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
        short = item['cardId'].replace('pdf198-', 'p').replace('zvo-', 'z').replace('zvo5-', 'z5')
        stem = f'photo-v438-{short}'
        asset = save_asset(raster, stem)
        card = cards[item['cardId']]
        upsert_image(card, item, stem, asset)
        card['verifiedAt'] = TODAY
        entries.append({**item, 'stem': stem, **asset})
        print('%-30s %dx%d' % (item['cardId'], asset['width'], asset['height']))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    MANIFEST.write_text(json.dumps({
        'batch': 'commons-open-license-v438',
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
