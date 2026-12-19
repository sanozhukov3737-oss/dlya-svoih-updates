#!/usr/bin/env python3
"""Add two cards for the PFM-2 mine and the BPFM-2 dispenser from the material supplied (catalog 449).

The user sent a post about a new Russian anti-personnel mine and three photos: the mine, the block of
mines, and the cover of its operating manual («Блок с минами ПФМ-2. БПФМ-2. Руководство по
эксплуатации 1»). The material is the basis of two new cards:

* `pfm-2` — противопехотная фугасная мина нажимного действия, listed as the successor of PFM-1
  «Лепесток»; published figures ~90 г total, 30 г explosive (TA-20; other sources name TNT and
  A-IX-2), hydro-mechanical arming delay, self-destruct, for delivery from UAVs;
* `bpfm-2` — блок (кассета) с минами ПФМ-2 на 16 мин для разбрасывания с БПЛА.

Open sources used alongside the post, all verified today:
post Unfair Advantage (8 December 2026); Fenix Insight bulletin (19 November 2026, 30 g solid
TA-20, squared-off profile, VGMS-type fuze «appears to»); Forbes (9 November 2026, NIII, fielded);
CAT-UXO open description (olive plastic, white marking on wing, hydro-mechanical delay, BPFM-2
holds sixteen mines); Muninn UXO (65 × 116 × 23 мм); Asymmetria digest (6 November 2026, TA-20 /
TNT / A-IX-2, hinged pressure cover); Le Parisien (11 November 2026, 6,5 cm, 16 mines, seen near
Kherson); Asymmetria card for BPFM-2 (safe separation ~50—60 см before opening).

What is not confirmed is stated in the cards: the 90 г / 30 г figures are «по публикациям» and
were not independently verified in full; the VGMS attribution is written by the blog with
«appears to»; CAT-UXO measurements are behind a membership, only its open description was used.

Photos: the three user JPEGs are converted to webp (1600 px max, 256 px thumbnail). Captions say the
photo was supplied by the user and that the author and licence are not stated.
"""
import argparse
import io
import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, table, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 449
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-18'
WORK = ROOT / 'build' / 'tmp449'
USER_FILES = Path(r'C:\Users\user\AppData\Roaming\CherryStudio\Data\Files')

PHOTO_SOURCES = {
    'pfm-2': [('pfm2', USER_FILES / '01a28cf5-55ec-723b-96ef-0051fc07452d.jpg')],
    'bpfm-2': [
        ('bpfm2', USER_FILES / '01a28cf5-55eb-72c5-9e67-bd83a11f02b0.jpg'),
        ('manual', USER_FILES / '01a28cfc-6b0b-75ad-a021-d0bf802bf531.jpg'),
    ],
}

CAPTIONS = {
    'pfm2': ('ПФМ-2 — общий вид: крыло-стабилизатор и выступающий металлический взрыватель у '
             'основания корпуса. Фотография предоставлена пользователем; автор и лицензия не '
             'указаны.'),
    'bpfm2': ('БПФМ-2 — блок с минами ПФМ-2: держатель с минами, красная чека, карабин. '
              'Фотография предоставлена пользователем; автор и лицензия не указаны.'),
    'manual': ('Обложка «Руководство по эксплуатации 1»: «Блок с минами ПФМ-2. БПФМ-2». '
               'Фотография предоставлена пользователем; автор и лицензия не указаны.'),
}

SOURCE_PREFIX = 'https://'

PFM2_BODY = """## Описание

ПФМ-2 — российская противопехотная фугасная мина нажимного действия. По публикациям она
продолжает серию ПФМ-1 / ПФМ-1С «Лепесток»: сохраняет плоский асимметричный корпус с
крылом-стабилизатором, но имеет более прямоугольный профиль («squared-off»), заметно более
толстый пластиковый корпус и твёрдый разрывной заряд вместо жидкого взрывчатого вещества VS-6D
у ПФМ-1.

Ни один из открытых источников не является документом изготовителя: часть характеристик
приведена по публикациям OSINT и социальных сетей и независимо не проверена.

## Отличия от ПФМ-1

- Корпус более прямоугольного профиля, толще и прочнее.
- Твёрдое взрывчатое вещество вместо жидкого VS-6D.
- В публикациях прямо указано назначение мины для дистанционного минирования с БПЛА; о
  применении привычных кассет КПФМ для ПКМ-1 в этих описаниях не говорится.
- По описанию CAT-UXO — нажимной взрыватель с гидромеханическим механизмом дальнего взведения;
  блог Fenix Insight предполагает (пишет «appears to») применение варианта взрывателя серии VGMS
  с задержкой взведения и самоликвидацией.

## Характеристики

| Параметр | Значение |
| --- | --- |
| Тип | противопехотная фугасная мина нажимного действия |
| Страна | Россия |
| Масса | около 90 г (по публикации; независимо не подтверждено) |
| Масса взрывчатого вещества | 30 г |
| Взрывчатое вещество | ТА-20; в других публикациях — тротил и A-IX-2 |
| Взрыватель | механический, нажимного действия; по CAT-UXO — с гидромеханическим механизмом дальнего взведения |
| Самоликвидация | предусмотрена (по публикациям; Fenix Insight — «appears to») |
| Длина | 65 мм |
| Ширина | 116 мм |
| Высота | 23 мм |
| Корпус | пластик оливкового цвета; белая маркировка на крыле — обозначение и год изготовления |
| Носитель | БПЛА, через блок БПФМ-2 на 16 мин |

## Применение

По публикациям, мина уже применяется в Украине: осенью 2026 года ПФМ-2 отмечали в районе
Херсона. Предназначена для разбрасывания с беспилотных летательных аппаратов — как через блок
БПФМ-2, так и, по сообщениям, малыми группами с обычных дронов.

## Примечания

Числа собраны из открытых источников: пост Unfair Advantage от 8 декабря 2026 года, блог Fenix
Insight (19 ноября 2026), Forbes (9 ноября 2026), открытое описание CAT-UXO, запись Muninn UXO
(габариты), сводка Asymmetria (6 ноября 2026), Le Parisien (11 ноября 2026). Масса около 90 г и
масса ВВ 30 г приведены как опубликованные и в полном объёме независимо не проверены.
Дополнительные измерения и заметки CAT-UXO и материалы METIS (Fenix Insight) доступны только по
подписке; здесь использованы открытые описания.

## При обнаружении

Не приближайтесь, не трогайте и не перемещайте предмет. Отойдите по уже пройденному пути,
предупредите окружающих и сообщите местным экстренным службам.
"""

PFM2_SOURCES = [
    {
        'id': 'pfm-2-unfair-advantage-2026',
        'title': 'Unfair Advantage, «Противопехотная мина ПФМ-2» — пост 8 декабря 2026 (зеркало '
                 'tg-me)',
        'url': 'https://www.tg-me.com/tg/us/unfair_advantage_tg/msg-2799',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-fenix-bulletin-2026',
        'title': 'Fenix Insight, «PFM-1 anti-personnel mine» — bulletin, 19 ноября 2026 (открытая '
                 'публикация; полные материалы в METIS)',
        'url': 'https://www.fenixinsight.com/blog/bulletins/pfm-1-anti-personnel-mine',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-forbes-2026',
        'title': 'Forbes, «Russia’s Deadliest Antipersonnel Mine Evolves With Drone Tech» '
                 '(9 ноября 2026)',
        'url': 'https://forbesliberia.com/article?slug=russia-s-deadliest-antipersonnel-mine-'
               'evolves-with-drone-tech',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-catuxo-2026',
        'title': 'CAT-UXO, «PFM 2 Landmine» — открытое описание; измерения и заметки EOD по '
                 'подписке',
        'url': 'https://cat-uxo.com/explosive-hazards/landmines/PFM-2-Landmine',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-muninn-2026',
        'title': 'Muninn UXO, «PFM-2» — открытая запись с габаритами; полное описание по '
                 'регистрации',
        'url': 'https://muninn-uxo.com/en/dovidnyk/item/pfm-2/',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-asymmetria-digest-2026',
        'title': 'Asymmetria daily digest, 6 ноября 2026 — пересказ публикации Helvegen о ПФМ-2 и '
                 'БПФМ-2',
        'url': 'https://asymmetria.tech/en/news/2026-11-06.html',
        'accessedAt': TODAY,
    },
    {
        'id': 'pfm-2-leparisien-2026',
        'title': 'Le Parisien, «Guerre en Ukraine : … une nouvelle mine antipersonnelle» '
                 '(11 ноября 2026)',
        'url': 'https://www.leparisien.fr/international/ukraine/guerre-en-ukraine-une-arme-encore-'
               'plus-dangereuse-que-la-precedente-moscou-a-developpe-une-nouvelle-mine-'
               'antipersonnelle-11-11-2026-7TDF4KUSZVFFPAULVFLMVQFGKI.php',
        'accessedAt': TODAY,
    },
]

BPFM2_BODY = """## Описание

БПФМ-2 — блок с минами ПФМ-2, предназначенный для их разбрасывания с беспилотных летательных
аппаратов. По открытому описанию CAT-UXO это специальный пластиковый контейнер-кассета на 16
мин; он рассчитан на применение с тактическими БПЛА, включая FPV-дроны и более крупные аппараты
самолётного типа.

На фотографии виден блок с шестнадцатью минами в держателе, красной чекой и карабином; рядом —
обложка «Руководство по эксплуатации 1» с надписью «Блок с минами ПФМ-2. БПФМ-2».

## Характеристики

| Параметр | Значение |
| --- | --- |
| Тип | блок (кассета) с противопехотными минами для разбрасывания с БПЛА |
| Страна | Россия |
| Тип мин | противопехотная ПФМ-2 |
| Число мин | 16 |
| Носитель | тактические БПЛА, включая FPV и аппараты самолётного типа |
| Безопасное расстояние отдаления от БПЛА до раскрытия | около 50—60 см |

## Примечания

Число мин взято из открытого описания CAT-UXO и карточки «Асимметрии»; носители — из описания
CAT-UXO. Безопасное расстояние 50—60 см приведено по карточке изделия на сайте «Асимметрии».
Руководство по эксплуатации «БПФМ-2» (издание 1) на присланной фотографии видно только
обложкой; его содержание в открытом доступе не найдено. Мина описана отдельной карточкой
`pfm-2`.

## При обнаружении

Не приближайтесь, не трогайте и не перемещайте предмет. Отойдите по уже пройденному пути,
предупредите окружающих и сообщите местным экстренным службам.
"""

BPFM2_SOURCES = [
    {
        'id': 'bpfm-2-catuxo-2026',
        'title': 'CAT-UXO, «PFM 2 Landmine» — описание блока БПФМ-2 на 16 мин (открытая часть)',
        'url': 'https://cat-uxo.com/explosive-hazards/landmines/PFM-2-Landmine',
        'accessedAt': TODAY,
    },
    {
        'id': 'bpfm-2-asymmetria-2026',
        'title': 'Асимметрия, карточка изделия «БПФМ-2» (открытая часть: 16 мин, безопасное '
                 'расстояние 50—60 см)',
        'url': 'https://asymmetria.tech/preview/mindmap_15262.html',
        'accessedAt': TODAY,
    },
    {
        'id': 'bpfm-2-leparisien-2026',
        'title': 'Le Parisien, «Guerre en Ukraine : … une nouvelle mine antipersonnelle» '
                 '(11 ноября 2026) — 16 мин с одного дрона',
        'url': 'https://www.leparisien.fr/international/ukraine/guerre-en-ukraine-une-arme-encore-'
               'plus-dangereuse-que-la-precedente-moscou-a-developpe-une-nouvelle-mine-'
               'antipersonnelle-11-11-2026-7TDF4KUSZVFFPAULVFLMVQFGKI.php',
        'accessedAt': TODAY,
    },
    {
        'id': 'bpfm-2-unfair-advantage-2026',
        'title': 'Unfair Advantage, «Противопехотная мина ПФМ-2» — пост 8 декабря 2026 (зеркало '
                 'tg-me)',
        'url': 'https://www.tg-me.com/tg/us/unfair_advantage_tg/msg-2799',
        'accessedAt': TODAY,
    },
]

NEW_CARDS = [
    {
        'id': 'pfm-2',
        'title': 'ПФМ-2',
        'category': 'mines-antipersonnel',
        'summary': ('ПФМ-2 — российская противопехотная фугасная мина нажимного действия для '
                    'дистанционного минирования с БПЛА: по опубликованным данным около 90 г, '
                    '30 г твёрдого ВВ (ТА-20), гидромеханическое дальнее взведение, '
                    'самоликвидация. Продолжение ПФМ-1 «Лепесток».'),
        'body': PFM2_BODY,
        'sources': PFM2_SOURCES,
        'tags': ['ПФМ-2', 'PFM-2', 'противопехотная мина', 'нажимного действия', 'БПЛА',
                 'ТА-20', 'дистанционное минирование', 'Россия', 'ПФМ-1', 'Лепесток'],
        'countries': ['ru'],
    },
    {
        'id': 'bpfm-2',
        'title': 'БПФМ-2 — блок с минами ПФМ-2',
        'category': 'munition-components',
        'summary': ('БПФМ-2 — российский пластиковый блок (кассета) с минами ПФМ-2 для '
                    'разбрасывания с БПЛА: по публикациям — 16 мин, рассчитан на FPV- и аппараты '
                    'самолётного типа; на фото — обложка «Руководство по эксплуатации 1».'),
        'body': BPFM2_BODY,
        'sources': BPFM2_SOURCES,
        'tags': ['БПФМ-2', 'BPFM-2', 'блок с минами', 'кассета', 'ПФМ-2', 'БПЛА',
                 'дистанционное минирование', 'Россия'],
        'countries': ['ru'],
    },
]


def prepare_photos():
    WORK.mkdir(parents=True, exist_ok=True)
    for items in PHOTO_SOURCES.values():
        for key, src in items:
            dst = WORK / (key + '.jpg')
            if dst.is_file():
                continue
            if not src.is_file():
                raise RuntimeError('нет присланного файла: %s' % src)
            dst.write_bytes(src.read_bytes())
    return True


def save_photo(key, card_id, position, index, dry=False):
    source = Image.open(WORK / (key + '.jpg'))
    source.load()
    if source.mode != 'RGB':
        source = source.convert('RGB')
    if max(source.size) > 1600:
        source = source.copy()
        source.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    stem = 'photo-v449-%s-%d' % (card_id, index)
    full_rel = 'images/%s.webp' % stem
    thumb_rel = 'thumbs/%s.webp' % stem
    if not dry:
        full = ASSETS / full_rel
        thumb = ASSETS / thumb_rel
        full.parent.mkdir(parents=True, exist_ok=True)
        thumb.parent.mkdir(parents=True, exist_ok=True)
        source.save(full, 'WEBP', quality=88, method=6)
        miniature = source.copy()
        miniature.thumbnail((256, 256), Image.Resampling.LANCZOS)
        miniature.save(thumb, 'WEBP', quality=84, method=6)
    return {
        'id': stem,
        'localPath': full_rel,
        'caption': CAPTIONS[key],
        'width': source.width,
        'height': source.height,
        'position': position,
        'thumbnailPath': thumb_rel,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    existing = {card['id'] for card in data['cards']}
    for card in NEW_CARDS:
        if card['id'] in existing:
            raise RuntimeError('карточка уже есть: ' + card['id'])

    prepare_photos()
    next_rowid = max(card['rowid'] for card in data['cards']) + 1
    prepared = []
    for offset, card in enumerate(NEW_CARDS):
        photos = PHOTO_SOURCES[card['id']]
        images = []
        for index, (key, _) in enumerate(photos):
            images.append(save_photo(key, card['id'], index, index, dry=not args.apply))
        body = card['body'].rstrip() + NL
        new_card = {
            'rowid': next_rowid + offset,
            'id': card['id'],
            'section': 'AMMUNITION',
            'categoryId': card['category'],
            'title': card['title'],
            'summary': card['summary'],
            'body': body,
            'thumbnailPath': images[0]['thumbnailPath'] if images else None,
            'contentStatus': 'source_only',
            'reviewedAt': None,
            'archived': 0,
            'modelStatus': 'source-listed',
            'sourceGrade': 'B',
            'verifiedAt': TODAY,
            'tags': list(card['tags']),
            'countries': list(card['countries']),
            'images': images,
            'sources': [dict(source) for source in card['sources']],
            'searchProjection': 'reader',
        }
        prepared.append(new_card)
        print('%-10s %-42s фото: %d, источников: %d'
              % (new_card['id'], new_card['title'], len(images), len(new_card['sources'])))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    data['cards'].extend(prepared)
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'newCards': len(prepared), 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
