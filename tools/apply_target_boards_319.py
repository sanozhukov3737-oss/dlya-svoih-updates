#!/usr/bin/env python3
"""Fill the version groups of two multi-version board cards (catalog 319).

Two cards describe whole families, and the atlas shows several versions of each, but until now
their tables carried a single version's figures:

* «Маріуполь» — the atlas has V1, V1.2, V1.3 on page 33 and V2.3 on page 34; the card had v2.1
  only. The shop publishes a separate table for each, and the versions genuinely differ: v1 and
  v1.2 have a 2-minute safety timer and a 30-minute self-destruct, while the «крылья» versions
  (v1.3 and v2.3) have 4 minutes and 3 hours, plus a different connector.
* «ORK» — the card covers V1–V4, the table was ORK V4. ORK V3 is a separate page: same 4000 mA
  and 4 protection steps, but a 120-second safety timer and a CR123A cell instead of the
  ER14250 of V4.

So each version becomes its own labelled row group instead of one ambiguous value. Rows that are
identical across all versions are stated once, plainly.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 319
SQLITE_PIN = (3, 45, 1)
SHOP = 'https://bezpeka.pro/'

MARIUPOL = [
    ('Общее для всех версий: тип срабатывания',
     'самоликвидация, по PWM-каналу, инерционное, «усы»'),
    ('Общее: кодифицировано', 'нет'),
    ('Общее: предохранитель', 'механический (чека), ARM/DISARM по PWM-каналу'),
    ('Общее: ток инициирования', 'более 1500 мА'),
    ('Общее: корпус', 'литой пластик'),
    ('Общее: рабочая температура', 'от −20 до +50 °C'),
    ('Общее: размеры', '65 × 43 × 23 мм без выступающих элементов'),
    ('v1 и v1.2: питание', 'встроенный CR123A 3 В'),
    ('v1 и v1.2: таймер безопасности', '2 мин после снятия чеки'),
    ('v1 и v1.2: таймер самоликвидации', '30 мин после крайней команды ARM'),
    ('v1 и v1.2: подключение к полётному контроллеру', 'JST-SH 2.0/1.0, 4 pin, 200 мм'),
    ('v2.1: питание', 'встроенный CR123A 3 В'),
    ('v2.1: таймер безопасности', '2 мин после снятия чеки'),
    ('v2.1: таймер самоликвидации', '30 мин после крайней команды ARM'),
    ('v2.1: подключение к полётному контроллеру', 'JST-SH 2.0/1.0, 4 pin, 200 мм'),
    ('v1.3 и v2.3 («крылья»): питание', 'встроенный CR123A 3 В либо от полётного контроллера'),
    ('v1.3 и v2.3 («крылья»): таймер безопасности', '4 мин после снятия чеки'),
    ('v1.3 и v2.3 («крылья»): таймер самоликвидации', '3 ч после крайней команды ARM'),
    ('v1.3 и v2.3 («крылья»): подключение к полётному контроллеру',
     'JST-PH 2.0 на JR 3 pin, 550 мм'),
]

ORK = [
    ('Общее: тип срабатывания', 'самоликвидация, по PWM-каналу, инерционное, «усы»'),
    ('Общее: предохранитель', 'механическая чека'),
    ('Общее: ток инициирования', '4000 мА'),
    ('Общее: подключение детонатора', 'универсальное, совместимо со всеми видами детонаторов'),
    ('Общее: рабочая температура', 'от −20 до +60 °C'),
    ('Общее: индикация', 'светодиодная: режимы работы и заряд батареи'),
    ('V3: питание', 'встроенный CR123A 3 В либо от полётного контроллера'),
    ('V3: таймер безопасности', '120 с'),
    ('V3: разъём для полётного контроллера', 'логический уровень либо PWM-вход'),
    ('V4: питание', 'встроенный автономный источник, элемент 1/2AA (ER14250), 1200 мА·ч'),
    ('V4: таймер безопасности', 'программируемый'),
    ('V4: размеры', '52,6 × 41,8 × 23 мм'),
    ('V4: потребление', 'не более 6 мА'),
    ('V4: время работы от батареи', '11 ч при максимальном потреблении'),
    ('V4: интерфейсы', 'PWM, логический уровень'),
    ('V4: ступеней защиты', '4'),
    ('V4: напряжение импульса инициирования', '16 В'),
    ('V4: энергия импульса инициирования', 'около 0,32 Дж (16 В × 4 А × 0,005 с)'),
]

MARIUPOL_NOTE = (
    'Данные сведены с четырёх страниц товара на сайте bezpeka.pro — «Маріуполь v1», «v1.2», '
    '«v1.3 для крыльев» и «v2.3 для крыльев», а также с ранее использованной страницы «v2.1». '
    'Версии различаются не только обозначением: у «крыльев» вдвое длиннее таймер безопасности '
    'и в шесть раз — таймер самоликвидации, другой разъём. Поэтому параметры, которые '
    'отличаются, подписаны версией, а одинаковые вынесены в строки «Общее».')

ORK_NOTE = (
    'Данные сведены со страниц «ORK V3» и «ORK V4» на сайте bezpeka.pro. Карточка охватывает '
    'V1–V4, но таблицы продавца есть только для V3 и V4; по V1 и V2 числа не приводятся. '
    'Различаются версии таймером безопасности и элементом питания: у V4 программируемый таймер '
    'и элемент ER14250, у V3 — 120 с и CR123A.')

ACCESSED = '2026-12-03'


def add_source(card, source_id, url, title):
    if any(source.get('id') == source_id for source in card['sources']):
        return
    card['sources'].append({'id': source_id, 'title': title, 'url': url,
                            'accessedAt': ACCESSED})


def strip_section(body):
    mark = '## Характеристики'
    while mark in body:
        at = body.find(mark)
        end = body.find(NL + '## ', at + len(mark))
        body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}

    plan = [
        ('atlas-mariupol', 'Маріуполь', MARIUPOL, MARIUPOL_NOTE,
         ['plata-initsiatsii-mariupol-v1', 'plata-initsiatsii-mariupol-v1.2',
          'plata-initsiatsii-mariupol-v1.3-dlia-kryl', 'plata-initsiatsii-mariupol-v2.1',
          'plata-initsiatsii-mariupol-v2.3-dlia-kryl']),
        ('atlas-ork', 'ORK', ORK, ORK_NOTE,
         ['plata-initsiatsii-ork-v3', 'plata-initsiatsii-ork-v4']),
    ]
    changed = []
    for card_id, name, rows, note, slugs in plan:
        card = cards[card_id]
        add_source(card, card_id + '-shop-versions', SHOP + slugs[0] + '/',
                   'bezpeka.pro — платы ініціації ' + name + ', ' + str(len(slugs)) +
                   ' страницы версий с таблицами характеристик')
        card['body'] = strip_section(card['body'])
        card['body'] = insert_before_notes(card['body'], ['## Характеристики',
                                                          table(rows), note])
        changed.append((card_id, len(rows)))

    print('карточек обновлено:', len(changed))
    for card_id, count in changed:
        print('  %-16s %2d строк' % (card_id, count))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
