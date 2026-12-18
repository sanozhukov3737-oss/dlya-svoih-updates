#!/usr/bin/env python3
"""Add the missing initiator boards and their photos from the user-provided «инициашки.xlsx» (catalog 446).

Batch 445 enriched the cards the sheet's models matched. Twelve models of the sheet had no card in
the catalog — they get new cards here, and the photos embedded in the workbook go to them. The same
photos fill the cards that had no picture: the eleven `init-*` cards of batch 445 and twelve atlas
cards whose atlas page image was never added.

New cards (all `target-sensors-boards`, `source-listed`; the sheet has no characteristics for them):

| карточка | строка листа | обозначение в таблице |
| --- | --- | --- |
| `init-60k380` | 36 | 60К380 |
| `init-vibro-v7` | 59 | Vibro v7 |
| `init-moskoliaku-hillyaky` | 91 | Москоляку на Hillyaky |
| `init-u1267-a` | 98 | U-1267-A |
| `init-usa-v1` | 104 | USA v1 |
| `init-usa-v2` | 105 | USA v2 |
| `init-kakashka-bendery` | 107 | Какашка Бендеры |
| `init-pdp` | 127 | ПДП |
| `init-zlyi-doktor` | 128 | ЗЛИЙ ДОКТОР |
| `init-katla-v1-2` | 139 | Катла v1.2-0225 |
| `init-pip-3` | 141 | PIP-3 v6.1 |
| `init-sichen-43` | 142 | CIЧЕНЬ 43 (в таблице латинские C и I) |

Photos: extracted from the workbook (`xl/media`), resized to 1600 px on the long side, saved as webp
with a 256 px thumbnail — the same pipeline as the Wikimedia Commons batches. Each photo carries the
sheet row it is anchored to; captions say the photo comes from the provided table and that the
author and licence are not stated. Not transferred, because the picture clearly shows another item
of the same workbook:

* row 91: image165 — plate marked «TRNK_LBS v3» (the model of row 92);
* row 105: image193, image194, image195 — the MIB plate (row 129 and card `atlas-mib`, where the same
  three photos form the atlas picture);
* row 107: image201, image202 — the SH Electronics Sh.P. V3.2 board (row 108, card `atlas-shpv`);
* row 136: image295 — a black box like TAF-П2 (row 137) rather than the orange Hootronics bodies.

The sheet also names row 60 «Бахмут 135v1»; its two photos match the FCAT 135v1 plate (атлас, с. 40,
card `atlas-fcat135`), not «Бахмут v2». The note is added to `atlas-bakhmut` and `atlas-fcat135`.
"""
import argparse
import io
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

ROOT = Path(__file__).resolve().parents[1]
XLSX = Path(r'C:\Users\user\AppData\Roaming\CherryStudio\Data\Files'
            r'\01a288ad-8742-7069-a3d2-a870a7a345d8.xlsx')
MEDIA = ROOT / 'build' / 'tmp446-media'
VERSION = 446
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-18'
BOOK = 'предоставленная таблица «инициашки.xlsx»'

Image.MAX_IMAGE_PIXELS = None

NEW_CARDS = [
    {
        'id': 'init-60k380',
        'title': '60К380',
        'row': 36,
        'summary': ('60К380 — плата инициации (инициатор) для БПЛА из предоставленной таблицы '
                    '«инициашки.xlsx»; характеристики в таблице не заполнены, приведены '
                    'фотографии.'),
        'notes': 'Название приведено по листу «инициашки» (строка 36).',
    },
    {
        'id': 'init-vibro-v7',
        'title': 'Vibro v7',
        'row': 59,
        'summary': ('Vibro v7 — плата инициации (инициатор) для БПЛА из предоставленной таблицы '
                    '«инициашки.xlsx»; характеристики в таблице не заполнены, приведены '
                    'фотографии.'),
        'notes': 'Название приведено по листу «инициашки» (строка 59).',
    },
    {
        'id': 'init-moskoliaku-hillyaky',
        'title': 'Москоляку на Hillyaky',
        'row': 91,
        'summary': ('Москоляку на Hillyaky — обозначение платы инициации из предоставленной '
                    'таблицы «инициашки.xlsx»; характеристики в таблице не заполнены.'),
        'notes': ('Название в таблице разговорное: «Москоляку на Hillyaky!» написано на этикетке '
                  'конденсатора на одном из снимков строки 91. Два других снимка строки в '
                  'карточку не перенесены: image165 — плата с надписью «TRNK_LBS v3» (строка 92), '
                  'фотография 166 однозначно не опознана.'),
    },
    {
        'id': 'init-u1267-a',
        'title': 'U-1267-A',
        'row': 98,
        'summary': ('U-1267-A — плата инициации из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведена фотография.'),
        'notes': ('В таблице обозначение записано как «U-1267-A». Карточка `atlas-u1267` описывает '
                  'U1267 и U1267-K — это соседние строки 96 и 97 той же таблицы.'),
    },
    {
        'id': 'init-usa-v1',
        'title': 'USA v1',
        'row': 104,
        'summary': ('USA v1 — плата инициации из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведены фотографии.'),
        'notes': ('Название приведено по листу «инициашки» (строка 104). На снимках видна надпись '
                  '«Made in the USA».'),
    },
    {
        'id': 'init-usa-v2',
        'title': 'USA v2',
        'row': 105,
        'summary': ('USA v2 — плата инициации из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведены фотографии.'),
        'notes': ('Название приведено по листу «инициашки» (строка 105). На снимках видна надпись '
                  '«Made in the USA». Три снимка из той же строки (плата в корпусе с маркировкой '
                  'MiB) в карточку не перенесены: они совпадают с фотографиями платы MIB (строка '
                  '129, карточка `atlas-mib`).'),
    },
    {
        'id': 'init-kakashka-bendery',
        'title': 'Какашка Бендеры',
        'row': 107,
        'summary': ('Какашка Бендеры — разговорное название изделия из предоставленной таблицы '
                    '«инициашки.xlsx»; характеристики в таблице не заполнены, приведены '
                    'фотографии.'),
        'notes': ('Название в таблице разговорное и записано как в источнике. Два снимка строки '
                  '107 (плата SH Electronics Sh.P. V3.2) в карточку не перенесены: это другое '
                  'изделие — строка 108, карточка `atlas-shpv`.'),
    },
    {
        'id': 'init-pdp',
        'title': 'ПДП',
        'row': 127,
        'summary': ('ПДП — изделие из предоставленной таблицы «инициашки.xlsx»; характеристики в '
                    'таблице не заполнены, приведены фотографии.'),
        'notes': ('На первом снимке видна маркировка «ПДП ТБ 6 год ±3%, ТСЛ 90 діб ±3%». Поля '
                  'таблицы (тип инициации, предохранители, питание, таймеры) для строки 127 не '
                  'заполнены.'),
    },
    {
        'id': 'init-zlyi-doktor',
        'title': 'ЗЛИЙ ДОКТОР',
        'row': 128,
        'summary': ('ЗЛИЙ ДОКТОР — изделие из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведена фотография.'),
        'notes': 'Название приведено по листу «инициашки» (строка 128), заглавными буквами, как в источнике.',
    },
    {
        'id': 'init-katla-v1-2',
        'title': 'Катла v1.2-0225',
        'row': 139,
        'summary': ('Катла v1.2-0225 — плата инициации из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведены фотографии.'),
        'notes': 'На снимках плата с надписью «Катла v1.2-0225». Название приведено по листу «инициашки» (строка 139).',
    },
    {
        'id': 'init-pip-3',
        'title': 'PIP-3 v6.1',
        'row': 141,
        'summary': ('PIP-3 v6.1 — плата инициации из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведены фотографии.'),
        'notes': 'На одном из снимков маркировка «PIP-3 V6.1 110426».',
    },
    {
        'id': 'init-sichen-43',
        'title': 'СІЧЕНЬ 43',
        'row': 142,
        'summary': ('СІЧЕНЬ 43 — изделие из предоставленной таблицы «инициашки.xlsx»; '
                    'характеристики в таблице не заполнены, приведены фотографии.'),
        'notes': ('В таблице обозначение записано с латинскими C и I — «CIЧЕНЬ 43»; в карточке оно '
                  'приведено в украинском написании «СІЧЕНЬ 43».'),
    },
]


PHOTOS = {
    'init-60k380': [
        ('image293.png', 36),
    ],
    'init-vibro-v7': [
        ('image92.png', 59),
        ('image93.png', 59),
    ],
    'init-moskoliaku-hillyaky': [
        ('image163.png', 91),
        ('image164.png', 91),
    ],
    'init-u1267-a': [
        ('image240.png', 98),
    ],
    'init-usa-v1': [
        ('image189.png', 104),
        ('image190.png', 104),
    ],
    'init-usa-v2': [
        ('image191.png', 105),
        ('image192.png', 105),
    ],
    'init-kakashka-bendery': [
        ('image196.png', 107),
        ('image197.png', 107),
        ('image198.png', 107),
        ('image199.png', 107),
        ('image200.png', 107),
    ],
    'init-pdp': [
        ('image241.jpeg', 127),
        ('image242.png', 127),
        ('image243.jpeg', 127),
        ('image244.png', 127),
    ],
    'init-zlyi-doktor': [
        ('image245.png', 128),
    ],
    'init-katla-v1-2': [
        ('image283.jpeg', 139),
        ('image284.jpeg', 139),
    ],
    'init-pip-3': [
        ('image289.jpeg', 141),
        ('image290.jpeg', 141),
    ],
    'init-sichen-43': [
        ('image291.jpeg', 142),
        ('image292.jpeg', 142),
    ],
    'init-kolibri-p': [
        ('image267.png', 14),
        ('image280.png', 14),
    ],
    'init-jonni-m': [
        ('image33.png', 26),
        ('image34.png', 26),
        ('image35.png', 26),
        ('image36.png', 26),
        ('image37.png', 26),
    ],
    'init-minik-m1': [
        ('image277.png', 68),
        ('image278.jpeg', 68),
        ('image279.png', 68),
    ],
    'init-fs-03': [
        ('image250.png', 130),
        ('image251.png', 130),
    ],
    'init-spalah-m': [
        ('image252.png', 132),
    ],
    'init-laser-deton': [
        ('image257.png', 133),
        ('image258.jpeg', 133),
        ('image259.png', 133),
    ],
    'init-laser-deton-pro': [
        ('image260.png', 134),
        ('image261.png', 134),
        ('image262.png', 134),
    ],
    'init-vytach-ib-2509': [
        ('image263.png', 135),
        ('image264.jpeg', 135),
    ],
    'init-hootronics-3p': [
        ('image269.png', 136),
        ('image270.png', 136),
        ('image271.png', 136),
    ],
    'init-taf-p2': [
        ('image272.png', 137),
    ],
    'init-ma-1': [
        ('image285.jpeg', 140),
        ('image286.jpeg', 140),
        ('image287.jpeg', 140),
        ('image288.jpeg', 140),
    ],
    'atlas-t202': [
        ('image2.png', 3),
        ('image253.png', 4),
        ('image254.png', 4),
        ('image255.png', 5),
        ('image256.jpeg', 5),
    ],
    'atlas-kherson': [
        ('image19.png', 7),
    ],
    'atlas-mariupol': [
        ('image7.png', 9),
        ('image8.png', 10),
        ('image3.png', 10),
        ('image4.png', 10),
        ('image5.png', 10),
        ('image6.png', 10),
    ],
    'atlas-fcat': [
        ('image9.png', 11),
        ('image10.png', 11),
        ('image11.png', 11),
        ('image265.jpeg', 12),
        ('image266.png', 12),
        ('image268.png', 13),
    ],
    'atlas-10mo': [
        ('image48.png', 34),
        ('image49.png', 34),
        ('image50.png', 35),
        ('image51.png', 35),
        ('image52.png', 35),
    ],
    'atlas-verba': [
        ('image56.png', 38),
        ('image57.png', 40),
    ],
    'atlas-u1267': [
        ('image174.png', 95),
        ('image175.png', 95),
        ('image176.png', 96),
        ('image177.png', 96),
    ],
    'atlas-hx1': [
        ('image186.png', 103),
        ('image187.png', 103),
        ('image188.png', 103),
    ],
    'atlas-ftronic': [
        ('image219.png', 115),
        ('image220.png', 115),
    ],
    'atlas-piu-pvo': [
        ('image230.png', 121),
    ],
    'atlas-piu': [
        ('image229.png', 121),
        ('image231.png', 122),
        ('image232.png', 122),
        ('image233.png', 123),
    ],
    'atlas-darts': [
        ('image236.png', 126),
        ('image237.png', 126),
    ],
}


# filename -> row; заполняется из PHOTOS
CARD_ROWS = {}


def photo_caption(title, row, extra=''):
    return ('%s — фотография из предоставленной таблицы «инициашки.xlsx» (лист «инициашки», '
            'строка %d). Автор и лицензия фотографии не указаны.%s' % (title, row, extra))


def other_photo_caption(title, row, index, total):
    return ('%s — фотография %d из %d, предоставленная таблица «инициашки.xlsx» (лист '
            '«инициашки», строка %d). Автор и лицензия фотографии не указаны.'
            % (title, index, total, row))


def extract_media(name):
    cached = MEDIA / name
    if cached.is_file():
        return cached
    if not XLSX.is_file():
        raise RuntimeError('нет медиафайла %s и нет книги %s' % (name, XLSX))
    with zipfile.ZipFile(XLSX) as archive:
        data = archive.read('xl/media/' + name)
    cached.parent.mkdir(parents=True, exist_ok=True)
    cached.write_bytes(data)
    return cached


def save_asset(stem, name):
    source = extract_media(name)
    raster = Image.open(source)
    raster.load()
    if raster.mode in ('RGBA', 'LA', 'P'):
        raster = raster.convert('RGB')
    else:
        raster = raster.convert('RGB')
    if max(raster.size) > 1600:
        raster.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    full_rel = 'images/%s.webp' % stem
    thumb_rel = 'thumbs/%s.webp' % stem
    full = ASSETS / full_rel
    thumb = ASSETS / thumb_rel
    full.parent.mkdir(parents=True, exist_ok=True)
    thumb.parent.mkdir(parents=True, exist_ok=True)
    raster.save(full, 'WEBP', quality=88, method=6)
    miniature = raster.copy()
    miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
    miniature.save(thumb, 'WEBP', quality=84, method=6)
    return full_rel, thumb_rel, raster.width, raster.height


def attach_photos(card, items):
    """items: список (имя файла, строка листа)."""
    images = list(card.get('images') or [])
    start = len(images)
    total = len(items)
    title = card['title']
    for offset, (name, row) in enumerate(items):
        stem = 'photo-v446-%s-%d' % (card['id'], start + offset)
        full_rel, thumb_rel, width, height = save_asset(stem, name)
        caption = (photo_caption(title, row) if total == 1
                   else other_photo_caption(title, row, offset + 1, total))
        images.append({
            'id': stem,
            'localPath': full_rel,
            'caption': caption,
            'width': width,
            'height': height,
            'position': start + offset,
            'thumbnailPath': thumb_rel,
        })
    card['images'] = images
    card['thumbnailPath'] = images[0]['thumbnailPath'] if images else None
    rows = sorted({row for _, row in items})
    if len(rows) == 1:
        rows_text = 'строка %d' % rows[0]
    elif rows == list(range(rows[0], rows[-1] + 1)):
        rows_text = 'строки %d—%d' % (rows[0], rows[-1])
    else:
        rows_text = 'строки ' + ', '.join(str(r) for r in rows)
    source_id = card['id'] + '-initiators-xlsx'
    note_title = ('Предоставленная таблица «инициашки.xlsx», лист «инициашки», %s (фотографии)'
                  % rows_text)
    existing = {s['id']: s for s in card.get('sources', [])}
    if source_id in existing:
        # источник уже записан партией 445 — уточняем, что из него взяты и фотографии
        if 'фотографии' not in existing[source_id].get('title', ''):
            existing[source_id]['title'] = (existing[source_id]['title'] +
                                            '; фотографии из тех же строк')
    else:
        card['sources'].append({
            'id': source_id,
            'title': note_title,
            'url': None,
            'accessedAt': TODAY,
        })
    card['verifiedAt'] = TODAY


def build_new_card(spec, rowid, items):
    rows_text = 'строка %d' % spec['row']
    body = [
        '## Обозначение' + NL + NL +
        '%s — обозначение платы инициации (инициатора) для БПЛА из предоставленной таблицы '
        '«инициашки.xlsx» (лист «инициашки», %s).' % (spec['title'], rows_text),
        '## Описание' + NL + NL +
        'Изделие из предоставленной таблицы инициаторов. В строке %d листа «инициашки» не '
        'заполнено ни одно поле характеристик: ни тип инициации, ни предохранители, ни питание, '
        'ни таймеры. В карточке сохранены обозначение и фотографии из той же книги.'
        % spec['row'],
        '## Примечания' + NL + NL + spec['notes'] +
        ' Фотографии взяты из строки %d листа «инициашки»: их привязка к модели — по расположению '
        'в файле, подписи у снимков в книге отсутствуют.' % spec['row'],
        '## Достоверность' + NL + NL +
        'Обозначение и фотографии взяты из предоставленной сводной таблицы «инициашки.xlsx» без '
        'ссылок на документы изготовителя. Производитель, страна и характеристики независимо не '
        'подтверждены; автор, методика и дата таблицы не указаны.',
    ]
    card = {
        'rowid': rowid,
        'id': spec['id'],
        'section': 'AMMUNITION',
        'categoryId': 'target-sensors-boards',
        'title': spec['title'],
        'summary': spec['summary'],
        'body': PARA.join(body) + NL,
        'thumbnailPath': None,
        'contentStatus': 'source_only',
        'reviewedAt': None,
        'archived': 0,
        'modelStatus': 'source-listed',
        'sourceGrade': 'B',
        'verifiedAt': TODAY,
        'tags': [spec['title'], 'плата инициации', 'инициатор', 'БПЛА', 'инициашки.xlsx'],
        'countries': [],
        'images': [],
        'sources': [],
        'searchProjection': 'reader',
    }
    attach_photos(card, items)
    return card


def add_note(card, note):
    blocks = [b for b in card['body'].split(PARA) if b.strip()]
    if blocks and blocks[-1].startswith('## Достоверность'):
        blocks.insert(len(blocks) - 1, '## Примечания' + NL + NL + note)
    elif blocks and blocks[-1].startswith('## Источник'):
        blocks.insert(len(blocks) - 1, '## Примечания' + NL + NL + note)
    else:
        blocks.append('## Примечания' + NL + NL + note)
    card['body'] = PARA.join(blocks) + NL


BAKHMUT_NOTE = ('В предоставленной таблице инициаторов (лист «инициашки», строка 60) строка '
                'названа «Бахмут 135v1». Её фотографии совпадают с платой FCAT 135v1 (атлас, '
                'с. 40; карточка atlas-fcat135), а не с «Бахмут v2», поэтому отдельная карточка '
                'по этой строке не заводилась.')
FCAT135_NOTE = ('В предоставленной таблице инициаторов (лист «инициашки», строка 60) эта же '
                'плата названа «Бахмут 135v1»: два снимка строки совпадают с изображением на '
                'с. 40. Строка 61 той же таблицы — «Бахмут v2» — относится к другой плате '
                '(карточка atlas-bakhmut).')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    # проверка входных данных
    for item in NEW_CARDS:
        if item['id'] in cards:
            raise RuntimeError('карточка уже есть: ' + item['id'])
    for cid in PHOTOS:
        if cid not in cards and cid not in {x['id'] for x in NEW_CARDS}:
            raise RuntimeError('нет карточки для фото: ' + cid)

    for cid, items in PHOTOS.items():
        if cid in cards:
            continue
    # карточки, которым фото добавляются (существующие)
    existing_targets = [cid for cid in PHOTOS if cid in cards]
    for cid in existing_targets:
        card = cards[cid]
        if card.get('images'):
            raise RuntimeError('%s: изображения уже есть' % cid)

    next_rowid = max(c['rowid'] for c in data['cards']) + 1
    new_cards = []
    for spec in NEW_CARDS:
        new_cards.append(build_new_card(spec, next_rowid + len(new_cards), PHOTOS[spec['id']]))
    spec_by_id = {s['id']: s for s in NEW_CARDS}
    for card in new_cards:
        print('нов.: %-24s фото: %2d' % (card['id'], len(card['images'])))

    # существующие карточки: только фото (без перезаписи текста)
    for cid in existing_targets:
        card = cards[cid]
        attach_photos(card, PHOTOS[cid])
        print('фото: %-24s %2d' % (cid, len(card['images'])))

    # примечания о строке 60 «Бахмут 135v1»
    if 'Бахмут 135v1' not in cards['atlas-bakhmut']['body']:
        add_note(cards['atlas-bakhmut'], BAKHMUT_NOTE)
        cards['atlas-bakhmut']['verifiedAt'] = TODAY
    if 'Бахмут 135v1' not in cards['atlas-fcat135']['body']:
        blocks = [b for b in cards['atlas-fcat135']['body'].split(PARA) if b.strip()]
        at = len(blocks)
        for i, b in enumerate(blocks):
            if b.startswith('## Источник'):
                at = i
                break
        blocks.insert(at, '## Примечания' + NL + NL + FCAT135_NOTE)
        cards['atlas-fcat135']['body'] = PARA.join(blocks) + NL
        cards['atlas-fcat135']['verifiedAt'] = TODAY
        print('примечание о «Бахмут 135v1» добавлено в atlas-fcat135 и atlas-bakhmut')

    print(NL + 'новых карточек: %d | станет карточек: %d | фото добавлено: %d'
          % (len(new_cards), len(data['cards']) + len(new_cards),
             sum(len(v) for v in PHOTOS.values())))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    data['cards'].extend(new_cards)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': len(new_cards), 'photosAttached': sum(len(v) for v in PHOTOS.values()),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c.get('images') or []) for c in data['cards']),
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
