#!/usr/bin/env python3
"""Add reviewed openly-licensed Wikimedia Commons images for catalog 436.

Thirteen air-munitions cards had no illustration. Each item below was taken from the English
Wikipedia article of the same designation (pageimages) and its Commons file page was checked for an
open licence (public domain of US government or CC BY-SA 4.0). The author and licence are recorded
in the caption and as a new source, wording follows the v201–v206 Commons batches.

| карточка | файл | лицензия |
| --- | --- | --- |
| zvo-2005-11-gbu-12 | GBU-12s_loading_on_F-14.jpg | Public domain (US Navy) |
| zvo-2005-11-gbu-15 | GBU-15_profile_view_picture.jpg | Public domain |
| zvo-2005-11-gbu-16 | US_Navy_030320-N-6817C-025_Aviation_Ordnancemen_assigned_to_the_"Sting…jpg | Public domain (US Navy) |
| zvo-2005-11-gbu-24 | Image-GBU-24_Missile_testmontage-gi_BLU-109_bomb.jpg | Public domain |
| zvo-2020-12-agm-86-calcm | AGM-86_ALCM.JPEG | Public domain (R.L. House, USAF) |
| zvo-2020-12-agm-158-jassm | Agm-158_JASSM.jpg | Public domain (US Air Force) |
| zvo-2020-12-agm-158c-lrasm | A_LRASM_at_NAS_Patuxent_River_2015_Aug._12,_2015.jpg | Public domain (US Navy) |
| zvo5-2020-gbu-57 | USAF_MOP_test_release_crop.jpg | Public domain (DoD) |
| zvo-2020-12-gbu-53-stormbreaker | Stormbreaker_mockup_at_Dubai_Air_Show_2019.jpg | CC BY-SA 4.0, Mztourist |
| zvo-2020-12-agm-179-jagm | AGM-179_JAGM.png | Public domain (US Army) |
| zvo-2020-12-agm-176-griffin | AGM-176_Griffin_launch.jpg | Public domain |
| zvo-2020-12-spear | SPEAR3Deployed.jpg | CC BY-SA 4.0, Bumper12 |
| zvo5-2020-blu-109 | BLU-109_aboard_F-15E.jpg | Public domain (Avriette) |

Files are downscaled to 1600 px on the long side and stored as webp with a 256 px thumbnail, same
as the earlier Commons batches; no retouching.
"""
from __future__ import annotations

import urllib.parse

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
VERSION = 436
SQLITE_PIN = (3, 45, 1)
WORK = ROOT / 'build' / 'catalog436-commons'
MANIFEST = WORK / 'commons-images-v436.json'

ITEMS = [
    {
        'cardId': 'zvo-2005-11-gbu-12',
        'file': 'GBU-12s_loading_on_F-14.jpg',
        'license': 'Public domain',
        'artist': 'United States Navy',
        'page': 'https://commons.wikimedia.org/wiki/File:GBU-12s_loading_on_F-14.jpg',
        'caption': 'Управляемые авиабомбы GBU-12 Paveway II на подвеске истребителя F-14. Фото: '
                   'ВМС США, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2005-11-gbu-15',
        'file': 'GBU-15_profile_view_picture.jpg',
        'license': 'Public domain',
        'artist': 'US Air Force',
        'page': 'https://commons.wikimedia.org/wiki/File:GBU-15_profile_view_picture.jpg',
        'caption': 'Управляемая авиабомба GBU-15, вид сбоку. Фото: ВВС США, Wikimedia Commons, '
                   'общественное достояние.',
    },
    {
        'cardId': 'zvo-2005-11-gbu-16',
        'file': "US_Navy_030320-N-6817C-025_Aviation_Ordnancemen_assigned_to_the_\"Stingers\"_of_Strike_Fighter_Squadron_One_One_Three_(VFA_113)_move_a_GBU-16_1000_pound_laser_guided_bomb_across_the_flight_deck_aboard_the_aircraft_car.jpg",
        'license': 'Public domain',
        'artist': 'U.S. Navy',
        'page': 'https://commons.wikimedia.org/wiki/File:' + urllib.parse.quote("US_Navy_030320-N-6817C-025_Aviation_Ordnancemen_assigned_to_the_\"Stingers\"_of_Strike_Fighter_Squadron_One_One_Three_(VFA_113)_move_a_GBU-16_1000_pound_laser_guided_bomb_across_the_flight_deck_aboard_the_aircraft_car.jpg", safe='(),_-.'),
        'caption': 'Подготовка авиабомбы GBU-16 Paveway II на палубе, 2003 год. Фото: ВМС США, '
                   'Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2005-11-gbu-24',
        'file': 'Image-GBU-24_Missile_testmontage-gi_BLU-109_bomb.jpg',
        'license': 'Public domain',
        'artist': 'uploaded by James Efrem Ringold',
        'page': 'https://commons.wikimedia.org/wiki/File:Image-GBU-24_Missile_testmontage-gi_'
                'BLU-109_bomb.jpg',
        'caption': 'GBU-24 Paveway III с боевой частью BLU-109. Фото: Wikimedia Commons, '
                   'общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-agm-86-calcm',
        'file': 'AGM-86_ALCM.JPEG',
        'license': 'Public domain',
        'artist': 'R.L. House, U.S. Air Force',
        'page': 'https://commons.wikimedia.org/wiki/File:AGM-86_ALCM.JPEG',
        'caption': 'Крылатая ракета AGM-86 ALCM на подвеске бомбардировщика. Фото: R.L. House, '
                   'ВВС США, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-agm-158-jassm',
        'file': 'Agm-158_JASSM.jpg',
        'license': 'Public domain',
        'artist': 'U.S. Air Force',
        'page': 'https://commons.wikimedia.org/wiki/File:Agm-158_JASSM.jpg',
        'caption': 'Крылатая ракета AGM-158 JASSM. Фото: ВВС США, Wikimedia Commons, '
                   'общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-agm-158c-lrasm',
        'file': 'A_LRASM_at_NAS_Patuxent_River_2015_Aug._12,_2015.jpg',
        'license': 'Public domain',
        'artist': 'U.S. Navy',
        'page': 'https://commons.wikimedia.org/wiki/File:A_LRASM_at_NAS_Patuxent_River_2015_'
                'Aug._12,_2015.jpg',
        'caption': 'AGM-158C LRASM на испытаниях на авиабазе Патаксент-Ривер, 2015 год. Фото: '
                   'ВМС США, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo5-2020-gbu-57',
        'file': 'USAF_MOP_test_release_crop.jpg',
        'license': 'Public domain',
        'artist': 'DoD photo',
        'page': 'https://commons.wikimedia.org/wiki/File:USAF_MOP_test_release_crop.jpg',
        'caption': 'Сброс авиабомбы GBU-57A/B MOP на испытаниях. Фото: Министерство обороны '
                   'США, Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-gbu-53-stormbreaker',
        'file': 'Stormbreaker_mockup_at_Dubai_Air_Show_2019.jpg',
        'license': 'CC BY-SA 4.0',
        'artist': 'Mztourist',
        'page': 'https://commons.wikimedia.org/wiki/File:Stormbreaker_mockup_at_Dubai_Air_Show_'
                '2019.jpg',
        'caption': 'Макет авиабомбы GBU-53/B StormBreaker на выставке Dubai Air Show 2019. Автор: '
                   'Mztourist, Wikimedia Commons, CC BY-SA 4.0.',
    },
    {
        'cardId': 'zvo-2020-12-agm-179-jagm',
        'file': 'AGM-179_JAGM.png',
        'license': 'Public domain',
        'artist': 'US Army',
        'page': 'https://commons.wikimedia.org/wiki/File:AGM-179_JAGM.png',
        'caption': 'Управляемая ракета AGM-179 JAGM. Фото: Армия США, Wikimedia Commons, '
                   'общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-agm-176-griffin',
        'file': 'AGM-176_Griffin_launch.jpg',
        'license': 'Public domain',
        'artist': 'Unknown author',
        'page': 'https://commons.wikimedia.org/wiki/File:AGM-176_Griffin_launch.jpg',
        'caption': 'Пуск ракеты AGM-176 Griffin. Фото: Wikimedia Commons, общественное достояние.',
    },
    {
        'cardId': 'zvo-2020-12-spear',
        'file': 'SPEAR3Deployed.jpg',
        'license': 'CC BY-SA 4.0',
        'artist': 'Bumper12',
        'page': 'https://commons.wikimedia.org/wiki/File:SPEAR3Deployed.jpg',
        'caption': 'Ракета SPEAR 3 под крылом самолёта. Автор: Bumper12, Wikimedia Commons, '
                   'CC BY-SA 4.0.',
    },
    {
        'cardId': 'zvo5-2020-blu-109',
        'file': 'BLU-109_aboard_F-15E.jpg',
        'license': 'Public domain',
        'artist': 'Avriette at en.wikipedia',
        'page': 'https://commons.wikimedia.org/wiki/File:BLU-109_aboard_F-15E.jpg',
        'caption': 'Авиабомба BLU-109 на подвеске истребителя F-15E. Автор: Avriette, Wikimedia '
                   'Commons, общественное достояние.',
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
            print('%-32s %s' % (item['cardId'], item['file']))
        print('карточек: %d' % len(ITEMS))
        print('сухой прогон: ничего не скачано и не изменено')
        return 0

    WORK.mkdir(parents=True, exist_ok=True)
    entries = []
    for index, item in enumerate(ITEMS):
        raster = download(item['file'])
        time.sleep(2.0)
        short = item['cardId'].replace('pdf198-', 'p').replace('zvo-', 'z').replace('zvo5-', 'z5')
        stem = f'photo-v436-{short}'
        asset = save_asset(raster, stem)
        card = cards[item['cardId']]
        upsert_image(card, item, stem, asset)
        card['verifiedAt'] = TODAY
        entries.append({**item, 'stem': stem, **asset})
        print('%-32s %dx%d' % (item['cardId'], asset['width'], asset['height']))

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    MANIFEST.write_text(json.dumps({
        'batch': 'commons-open-license-v436',
        'generatedAt': TODAY,
        'policy': 'Wikimedia Commons files with open licences (CC BY-SA 4.0 / public domain); '
                  'taken from the article of the same designation and stored without retouching; '
                  'downscaled to 1600 px max.',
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
