#!/usr/bin/env python3
"""Add the POM-3R (ПОМ-3Р) mine and the prospective PTM-5 (ПТМ-5) card (catalog 450).

The user sent a link to the video «POM-3R: A New Russian Mine for UAV Drops» (big tato,
24 October 2026, https://www.youtube.com/watch?v=_YVMZOLfQ0U). Its description names the topics:
how POM-3R differs from POM-3 (head, stabiliser, marking), why enlarged stabilisers are needed for
air drops, what stayed the same (warhead, anchor, general principle), new details (marking on the
head, changed plastic colour, different battery), the self-destruct period per reference data and
why it cannot be relied on, and briefly the prospective PTM-5 mine and how to distinguish it from
PTM-3.

Two new cards:

* `pom-3r` (mines-antipersonnel) — the POM-3 «Medallion» variant adapted for manual laying and
  for dropping from UAVs: updated top cover, ribbon stabiliser, trip / pull-cord arming. First
  reported by Fenix Insight in December 2025; in October 2026 seen near Kupyansk and in Kharkiv
  region. Warhead, anchor and general principle are unchanged, so the POM-3 figures (1,2 кг,
  100 г A-IX-1, 183 × 60 мм per GICHD; 16 м lethal radius and self-destruct 8 or 24 h per CAT-UXO)
  are given in a separate table marked as shared with base POM-3, not as measurements of the new
  variant.
* `ptm-5` (mines-antitank) — the prospective multipurpose mine of the «Нокаут-5» research work
  with the single-use cassette КПТМ-5: announced by «Техмаш» (ТАСС, 16 December 2019) and earlier
  by НИИИ (Интерфакс-АВН, 22 August 2018). No specifications published; the card says so and
  gives the known statements only.

Both the existing `ref-v8-pom-3` and `eng-ptm-3` cards get a «## Смежные записи» section naming
the new card, so a reader who finds one can find the other.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, table, write_short_report

VERSION = 450
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-18'

POM3R_SOURCES = [
    {
        'id': 'pom-3r-fenix-manual-igniter-2025',
        'title': 'Fenix Insight, «Manual igniter for POM-3» — bulletin, 24 ноября 2025',
        'url': 'https://www.fenixinsight.com/blog/bulletins/manual-igniter-for-pom-3',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-fenix-uav-drop-2025',
        'title': 'Fenix Insight, «POM-3 modified for dropping by UAV» — bulletin, 24 ноября 2025',
        'url': 'https://www.fenixinsight.com/blog/bulletins/pom-3-modified-for-dropping-by-uav',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-fenix-adaptor-2026',
        'title': 'Fenix Insight, «Manual ignitor adaptor for POM-3» — bulletin, 8 января 2026',
        'url': 'https://www.fenixinsight.com/blog/bulletins/manual-ignitor-adaptor-for-pom-3',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-fenix-newsletter-2026',
        'title': 'Fenix Insight, «October 2026: Updates on Current, Emerging and Prolific Munitions '
                 'added to METIS» (8 октября 2026): POM-3R, запись OSINT от 2 октября 2026 — '
                 '«POM-3R found near Kupyansk»',
        'url': 'https://www.fenixinsight.com/blog/newsletters/october26-current-emerging-prolific',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-catuxo-2026',
        'title': 'CAT-UXO, «POM-3 Landmine» — открытое описание, в том числе абзац о варианте '
                 'POM-3R (ПОМ-3Р)',
        'url': 'https://cat-uxo.com/explosive-hazards/landmines/pom-3-landmine',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-metis-2026',
        'title': 'METIS (Fenix Insight), запись «POM-3R Anti-Personnel Bounding Fragmentation '
                 'Mine» — открытый обзор',
        'url': 'https://metis.fenixinsight.com/munition/mine/pom-3r-anti-personnel-bounding-'
               'fragmentation-mine',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-linkedin-2026',
        'title': 'Dmytro Bazaliiev, LinkedIn — о применении ПОМ-3Р на восточном фронте '
                 '(Харьковская область), 4 октября 2026',
        'url': 'https://www.linkedin.com/posts/dmytro-bazaliiev-663275388_the-russians-have-'
               'developed-a-hand-launched-activity-7512435494585159680-5m6x',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-youtube-2026',
        'title': 'YouTube, big tato, «POM-3R: A New Russian Mine for UAV Drops» (24 октября 2026) '
                 '— обзор ПОМ-3Р, описание видео',
        'url': 'https://www.youtube.com/watch?v=_YVMZOLfQ0U',
        'accessedAt': TODAY,
    },
    {
        'id': 'pom-3r-gichd-2025',
        'title': 'GICHD, Explosive Ordnance Guide for Ukraine, 3rd edition (2025), стр. 36 — '
                 'данные ПОМ-3',
        'url': 'https://www.gichd.org/fileadmin/user_upload/Explosive_Ordnance_Guide_for_Ukraine__'
               'GICHD___Third_Edition.pdf',
        'accessedAt': TODAY,
    },
]

POM3R_BODY = """## Описание

ПОМ-3Р (POM-3R) — российская противопехотная осколочная выпрыгивающая мина с электронным
взрывателем. Это вариант ПОМ-3 «Медальон», приспособленный для ручной установки и для сброса с
беспилотных летательных аппаратов. Впервые о варианте сообщил Fenix Insight в декабре 2025 года
(устройство для ручного взведения поверх головной части); в октябре 2026 года ПОМ-3Р отмечена
под Купянском, а также в Харьковской области.

По обзору 24 октября 2026 года боевая часть, якорь и общий принцип работы остались такими же,
как у ПОМ-3; изменились голова (верхняя часть), стабилизатор и маркировка, а также пластик и
батарея.

## Отличия от ПОМ-3

- Обновлённая верхняя крышка (голова) с механизмом натяжного действия; взведение —
  вытягиванием нейлоновой нити (шнура) при сбросе или вручную.
- Лента-стабилизатор; по обзору для сброса с воздуха нужны увеличенные стабилизаторы.
- Новое маркирование на голове, изменённый цвет пластика, другая батарея.
- Способ применения: вручную или с БПЛА, тогда как ПОМ-3 штатно разбрасывалась системами
  дистанционного минирования (в том числе «Земледелие»).

## Характеристики

| Параметр | Значение |
| --- | --- |
| Тип | противопехотная осколочная выпрыгивающая мина |
| Страна | Россия |
| Вариант | ПОМ-3 «Медальон», приспособлен для ручной установки и сброса с БПЛА |
| Взрыватель | электронный; неконтактный сейсмический датчик цели |
| Взведение | вытягиванием шнура (нейлоновой нити) при сбросе или вручную |
| Стабилизатор | ленточный; по обзору — увеличенные стабилизаторы |
| Масса | 1,2 кг (данные ПОМ-3 по GICHD; боевая часть, по обзору, не менялась) |
| Масса ВВ | 100 г, A-IX-1 (данные ПОМ-3) |
| Габариты | 183 × 60 мм (GICHD, ПОМ-3); по ARES — высота 200 мм, диаметр 60—70 мм |
| Радиус поражения | 16 м (CAT-UXO, ПОМ-3) |
| Самоликвидация | по справочным данным 8 или 24 ч (CAT-UXO, ПОМ-3); полагаться на неё нельзя |

## Примечания

ПОМ-3Р — новый вариант, поэтому собственных опубликованных измерений у него нет. В таблице выше
масса, ВВ, габариты, радиус поражения и сроки самоликвидации приведены для базовой ПОМ-3
(источники GICHD, CAT-UXO, ARES, уже указанные в карточке ПОМ-3); по обзору от 24 октября 2026
года боевая часть и якорь у варианта не менялись. Фраза «полагаться нельзя» — из того же обзора:
срок самоликвидации по справочным данным и надёжность его срабатывания не гарантированы.

Fenix Insight в ноябре 2025 года отдельно описал полевую доработку обычной ПОМ-3 для сброса с
БПЛА: отрезок ПВХ-трубы, нагретый и надетый на верхний колпак, с вырезом под взрыватель с чекой.
Это не то же самое изделие, что ПОМ-3Р, и в таблице они не смешаны.

## Смежные записи

Базовая мина: «ПОМ-3 «Медальон»» (`ref-v8-pom-3`). Числа по ПОМ-3 и её источники собраны там;
здесь — только отличия варианта и общие с ПОМ-3 данные.

## При обнаружении

Внешний вид не подтверждает безопасность предмета. Остановитесь, не приближайтесь, не трогайте
и не перемещайте его. Предупредите окружающих и сообщите местным экстренным службам.
"""

PTM5_SOURCES = [
    {
        'id': 'ptm-5-tass-2019',
        'title': 'ТАСС, «В России до конца 2020 года создадут многоцелевые мины нового '
                 'поколения» (16 декабря 2019) — гендиректор концерна «Техмаш» Владимир Лепин',
        'url': 'https://tass.ru/armiya-i-opk/7352759',
        'accessedAt': TODAY,
    },
    {
        'id': 'ptm-5-vz-2019',
        'title': 'Взгляд, ««Техмаш» собрался к концу 2020 года разработать мину нового '
                 'поколения» (16 декабря 2019)',
        'url': 'https://vz.ru/news/2019/12/16/1013840.html',
        'accessedAt': TODAY,
    },
    {
        'id': 'ptm-5-vesti-2019',
        'title': 'Вести.ру, ««Нокаут-5»: в России создают мину на все случаи жизни» '
                 '(16 декабря 2019)',
        'url': 'https://www.vesti.ru/article/1288875',
        'accessedAt': TODAY,
    },
    {
        'id': 'ptm-5-interfax-2018',
        'title': 'Интерфакс-АВН / ВПК.name, «Российская армия к 2020г может получить "умные" '
                 'мины…» (22 августа 2018) — гендиректор АО «НИИИ» Игорь Смирнов',
        'url': 'https://vpk.name/news/225347_rossiiskaya_armiya_k_2020g_mozhet_poluchit_umnye_'
               'miny_kotorye_budut_otlichat_grazhdanskie_celi_ot_voennyh.html',
        'accessedAt': TODAY,
    },
    {
        'id': 'ptm-5-soviet-ammo-list',
        'title': 'Боеприпасник (soviet-ammo.ucoz.ru) — перечень кассет: КПТМ-5 создана для мин '
                 'ПТМ-5 «Нокаут-5»; сайт отдаёт только http, поэтому ссылка не указана',
        'url': None,
        'accessedAt': TODAY,
    },
    {
        'id': 'ptm-5-youtube-2026',
        'title': 'YouTube, big tato, «POM-3R: A New Russian Mine for UAV Drops» (24 октября 2026) '
                 '— ПТМ-5 упомянута в описании видео',
        'url': 'https://www.youtube.com/watch?v=_YVMZOLfQ0U',
        'accessedAt': TODAY,
    },
]

PTM5_BODY = """## Описание

ПТМ-5 — перспективная российская многоцелевая мина, разработка которой велась по опытно-
конструкторской работе «Нокаут-5» вместе с разовой минной кассетой КПТМ-5. Заявлено, что мина
предназначена для минирования местности против танков, транспорта и пехоты; по сообщению
2018 года — способна отличать военные цели от гражданских.

Открытых тактико-технических характеристик ПТМ-5 нет: в публикациях 2018—2019 годов есть
только намерения и сроки. В каталоге это отдельная карточка, не ПТМ-3 и не ПТМ-4.

## Характеристики

| Параметр | Значение |
| --- | --- |
| Тип | многоцелевая мина (против пехоты, транспорта и бронетехники) |
| Страна | Россия |
| ОКР | «Нокаут-5» |
| Разработчик по сообщению ТАСС (2019) | концерн «Техмаш» (Ростех) |
| Разработчик по сообщению Интерфакс-АВН (2018) | АО «Научно-исследовательский инженерный институт» (НИИИ) |
| Кассета | КПТМ-5, разовая минная кассета |
| Срок разработки по плану | конец 2020 года (2019) |
| Серийное производство по сообщению 2018 года | с 2020 года |
| Масса, габариты, ВВ | в открытых публикациях не приведены |

## Отличия от ПТМ-3

ПТМ-3 — советская противотанковая магнитная кумулятивная неконтактная мина: масса ~4,9—5 кг,
габариты 330 × 84 × 84 мм (по другой записи 330 × 83 × 83 мм), заряд 1,8 кг ТГ-40. ПТМ-5 —
проект другого изделия по ОКР «Нокаут-5»: заявлена как многоцелевая, то есть и против пехоты,
а не только против техники. Обозначения различаются и путать их нельзя; характеристики ПТМ-5
не опубликованы, поэтому численное сравнение с ПТМ-3 по открытым данным невозможно.

## Примечания

Источники — публикации 2018—2019 годов (ТАСС, Взгляд, Вести.ру — 16 декабря 2019; Интерфакс-АВН
22 августа 2018); ПТМ-5 упомянута также в описании видео big tato от 24 октября 2026 года о
ПОМ-3Р. Позднейших подтверждений принятия ПТМ-5 на вооружение в открытых источниках не найдено.
Заявления о способности отличать гражданские цели от военных принадлежат разработчикам и
независимо не подтверждены. Название «Нокаут-5» основано на том же сообщении ТАСС и перечне
кассет; отдельного документа с ним не найдено.

## Смежные записи

ПТМ-3: `eng-ptm-3`; ПТМ-4: `ref-v8-ptm-4`; кассета КПТМ-3: `pdf198-4-ff16d13a4557`.

## При обнаружении

Внешний вид не подтверждает безопасность предмета. Остановитесь, не приближайтесь, не трогайте
и не перемещайте его. Предупредите окружающих и сообщите местным экстренным службам.
"""

NEW_CARDS = [
    {
        'id': 'pom-3r',
        'title': 'ПОМ-3Р (POM-3R) — вариант ПОМ-3 для ручной установки и сброса с БПЛА',
        'category': 'mines-antipersonnel',
        'summary': ('ПОМ-3Р (POM-3R) — российская противопехотная осколочная выпрыгивающая мина, '
                    'вариант ПОМ-3 «Медальон» с обновлённой головой и ленточным стабилизатором: '
                    'ставится вручную или сбрасывается с БПЛА, взводится вытягиванием шнура; '
                    'боевая часть, якорь и принцип работы — как у ПОМ-3.'),
        'body': POM3R_BODY,
        'sources': POM3R_SOURCES,
        'tags': ['ПОМ-3Р', 'ПОМ-3', 'POM-3R', 'POM-3', 'Медальон', 'противопехотная мина',
                 'осколочная', 'выпрыгивающая', 'БПЛА', 'Россия', 'сброс с БПЛА'],
        'countries': ['ru'],
    },
    {
        'id': 'ptm-5',
        'title': 'ПТМ-5 «Нокаут-5» — перспективная многоцелевая мина',
        'category': 'mines-antitank',
        'summary': ('ПТМ-5 — перспективная российская многоцелевая мина по ОКР «Нокаут-5»: '
                    'заявлена против пехоты, транспорта и бронетехники, с разовой кассетой '
                    'КПТМ-5; открытых характеристик нет.'),
        'body': PTM5_BODY,
        'sources': PTM5_SOURCES,
        'tags': ['ПТМ-5', 'PTM-5', 'Нокаут-5', 'КПТМ-5', 'многоцелевая мина', 'Россия',
                 'перспективная разработка'],
        'countries': ['ru'],
    },
]

POM3_NOTE = ('Вариант: «ПОМ-3Р (POM-3R) — вариант ПОМ-3 для ручной установки и сброса с БПЛА» '
             '(`pom-3r`). У варианта обновлённая голова с натяжным механизмом и ленточным '
             'стабилизатором, взведение вытягиванием шнура; масса, ВВ, габариты и принцип '
             'работы у него те же, что у ПОМ-3, и приведены в этой карточке.')
PTM3_NOTE = ('Не путать с «ПТМ-5 «Нокаут-5»» (`ptm-5`): ПТМ-5 — перспективная многоцелевая мина '
             'по ОКР «Нокаут-5», заявленная также против пехоты; её характеристики не '
             'опубликованы. ПТМ-3 — советская противотанковая мина, описанная в этой карточке.')


def add_adjacent(card, text):
    if '## Смежные записи' in card['body']:
        raise RuntimeError('%s: раздел «Смежные записи» уже есть' % card['id'])
    blocks = [b for b in card['body'].split(PARA) if b.strip()]
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith('## При обнаружении'):
            at = i
            break
    blocks.insert(at, '## Смежные записи' + NL + NL + text)
    card['body'] = PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for card in NEW_CARDS:
        if card['id'] in cards:
            raise RuntimeError('карточка уже есть: ' + card['id'])
    for cid in ('ref-v8-pom-3', 'eng-ptm-3'):
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)

    next_rowid = max(card['rowid'] for card in data['cards']) + 1
    prepared = []
    for offset, card in enumerate(NEW_CARDS):
        new_card = {
            'rowid': next_rowid + offset,
            'id': card['id'],
            'section': 'AMMUNITION',
            'categoryId': card['category'],
            'title': card['title'],
            'summary': card['summary'],
            'body': card['body'].rstrip() + NL,
            'thumbnailPath': None,
            'contentStatus': 'source_only',
            'reviewedAt': None,
            'archived': 0,
            'modelStatus': 'source-listed',
            'sourceGrade': 'B',
            'verifiedAt': TODAY,
            'tags': list(card['tags']),
            'countries': list(card['countries']),
            'images': [],
            'sources': [dict(source) for source in card['sources']],
            'searchProjection': 'reader',
        }
        prepared.append(new_card)
        print('%-10s %-58s источников: %d' % (new_card['id'], new_card['title'][:58],
                                             len(new_card['sources'])))

    add_adjacent(cards['ref-v8-pom-3'], POM3_NOTE)
    cards['ref-v8-pom-3']['verifiedAt'] = TODAY
    add_adjacent(cards['eng-ptm-3'], PTM3_NOTE)
    cards['eng-ptm-3']['verifiedAt'] = TODAY
    print('перекрёстные ссылки: ref-v8-pom-3 и eng-ptm-3')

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
