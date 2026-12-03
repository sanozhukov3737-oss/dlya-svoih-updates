#!/usr/bin/env python3
"""Fill five more initiation-board cards from pages read straight from the shop (catalog 318).

The shop puts a JavaScript challenge before every page. A plain request gets a stub that sets a
cookie and reloads; the value it sets is a constant inside that stub, so sending the cookie
directly returns the real page with its table. tools/collect_board_pages_318.py did that once for
all 37 initiation-board products and stored title and table for each, so the source of every row
below can be re-read from build/board-pages.json.

The atlas label decides which page belongs to which card, not a guess:

* VERBA FPV L1 L2 L2.1 → «Плата ініціації Verba FPV»;
* VTG Spark → «Плата ініціації VTG SPARK»;
* 3-П (v 2.0) → «Плата ініціації для FPV 3-П»;
* F-tronic Standart → «Плата ініціації FPV дрона F-tronic Standart»;
* Т202 → «Плата ініціації для FPV 1MS T202ADV», the base version.

The last one needs a caveat: the shop sells six T202 variants (WING, DD, CR123 ППО, CR123 for
400 MDZh, DEMINING, mini). The table belongs to the base T202ADV only, and the card says so
instead of implying that every T202 looks the same inside.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 318
SQLITE_PIN = (3, 45, 1)
ACCESSED = '2026-12-03'
SHOP = 'https://bezpeka.pro/'

BOARDS = {
    'atlas-verba': ('plata-initsiatsii-verba-fpv', 'Плата ініціації Verba FPV', [
        ('Тип срабатывания', 'дистанционное, самоликвидация, по PWM-каналу'),
        ('Кодифицировано', 'да'),
        ('Предохранитель', 'механическая чека'),
        ('Питание', 'автономное'),
        ('Индикация ARM/DISARM', 'светодиодная'),
        ('Индикация состояния', 'световая'),
        ('Подключение детонатора', 'PWM'),
        ('Максимальный ток инициирования', 'не более 2000 мА'),
        ('Таймер безопасности', '30 с'),
        ('Таймер самоликвидации', '30 мин'),
        ('Размеры', '46 × 27 × 21 мм'),
        ('Ступеней защиты', '3'),
    ], ''),
    'atlas-vtg-spark': ('plata-initsiatsii-vtg-spark', 'Плата ініціації VTG SPARK', [
        ('Тип срабатывания', 'самоликвидация, по PWM-каналу, инерционное'),
        ('Кодифицировано', 'да'),
        ('Предохранитель', 'механический (чека), ARM/DISARM по PWM-каналу'),
        ('Питание', 'встроенный автономный источник'),
        ('Таймер самоликвидации', '30 мин'),
        ('Ступеней защиты', '4'),
    ], ''),
    'atlas-3p': ('plata-initsiatsii-dlia-fpv-3-p', 'Плата ініціації для FPV 3-П', [
        ('Тип срабатывания', 'дистанционное, самоликвидация, по PWM-каналу'),
        ('Предохранитель', 'чека, таймер и ARM/DISARM'),
        ('Питание', 'батарейка AAA (LR03)'),
        ('Напряжение питания', '1,5 В'),
        ('Индикация ARM/DISARM', 'световая и звуковая'),
        ('Подключение детонатора', 'силиконовые провода и WAGO'),
        ('Подключение к полётному контроллеру', 'JST XH 2.54, 6 pin'),
        ('Максимальный ток инициирования', 'не более 3000 мА'),
        ('Таймер безопасности', '2 мин по умолчанию, настраивается'),
        ('Таймер самоликвидации', '30 мин во взведённом состоянии, регулируется'),
        ('Монтажные отверстия', '3 мм'),
        ('Рабочая температура', 'от −30 до +50 °C'),
        ('Размеры', '100 × 33 × 25 мм'),
        ('Потребление', '30 мА'),
        ('Время работы от батареи', 'более 24 ч'),
        ('Интерфейсы', 'Wi-Fi, PWM, OSD (Betaflight)'),
        ('Ступеней защиты', '6'),
        ('Напряжение импульса инициирования', 'около 15 В'),
    ], 'Карточка описывает серию как «3-П — версию v2.0 по подписи атласа»; в источнике '
       'таблицы номер версии не указан, поэтому данные относятся к текущему исполнению '
       'со страницы продавца.'),
    'atlas-ftronic': ('plata-initsiatsii-fpv-drona-f-tronic-standart',
                      'Плата ініціації FPV дрона F-tronic Standart', [
        ('Тип срабатывания', 'самоликвидация, по PWM-каналу, «усы»'),
        ('Кодифицировано', 'нет'),
        ('Предохранитель', 'механическая чека'),
        ('Питание', 'автономное'),
        ('Индикация ARM/DISARM', 'есть'),
        ('Индикация состояния', 'световая'),
        ('Подключение детонатора', 'отдельный разъём под ЭДП'),
        ('Подключение к полётному контроллеру', 'один разъём в комплекте, логический уровень'),
        ('Максимальный ток инициирования', '1600 мА'),
        ('Таймер безопасности', '2 мин после снятия с механического предохранителя'),
        ('Таймер самоликвидации', '20 мин'),
        ('Монтаж', 'крепление на DIN-рейку либо штатные точки'),
        ('Рабочая температура', 'от −25 до +50 °C'),
        ('Время работы от батареи', '5 ч'),
        ('Ступеней защиты', '4'),
    ], ''),
    'atlas-t202': ('plata-initsiatsii-dlia-fpv-1ms-t202adv',
                   'Плата ініціації для FPV 1MS T202ADV', [
        ('Тип срабатывания', 'дистанционное, самоликвидация, инерционное, «усы»'),
        ('Предохранитель', 'чека, таймер и ARM/DISARM'),
        ('Питание', 'элемент CR2032'),
        ('Напряжение питания', '3 В'),
        ('Индикация ARM/DISARM', 'светодиодная'),
        ('Индикация состояния', 'световая'),
        ('Подключение детонатора', 'клеммная колодка'),
        ('Подключение к полётному контроллеру', 'PINIO'),
        ('Таймер безопасности', '120 с'),
    ], 'Данные относятся к базовому исполнению T202ADV. В продаже есть также исполнения '
       'T202ADV WING, DD, CR123 ППО, CR123 для 400 МДЖ, DEMINING и T202 mini — это отдельные '
       'страницы с собственными таблицами, они в карточку не сведены.'),
}

NOTE = ('Характеристики переписаны со страницы товара «{product}» на сайте bezpeka.pro, '
        'названной тем же обозначением, что и подпись в атласе. Это данные производителя или '
        'продавца, а не независимое измерение. {extra}')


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


GRADE_OLD = 'независимо не подтверждены'
GRADE_NEW = ('Внешний вид описан по изображениям атласа. Характеристики взяты со страницы '
             'продавца, названной тем же обозначением; это данные производителя или продавца, '
             'а не независимая проверка, и совпадение обозначения не заменяет сличение с '
             'конкретным образцом.')


def replace_grade(body):
    at = body.find('## Достоверность')
    if at < 0:
        return body
    end = body.find(NL + '## ', at + 5)
    section = body[at:end if end > 0 else len(body)]
    if GRADE_OLD not in section:
        return body
    tail = body[end + 1:] if end > 0 else ''
    return body[:at] + '## Достоверность' + NL + NL + GRADE_NEW + NL + NL + tail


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

    changed = []
    for card_id, (slug, product, rows, extra) in BOARDS.items():
        card = cards[card_id]
        add_source(card, card_id + '-shop', SHOP + slug + '/',
                   'bezpeka.pro — ' + product + ', технические характеристики товара')
        note = NOTE.format(product=product, extra=extra).strip()
        card['body'] = strip_section(card['body'])
        card['body'] = insert_before_notes(card['body'], ['## Характеристики',
                                                          table(rows), note])
        card['body'] = replace_grade(card['body'])
        changed.append((card_id, len(rows)))

    print('карточек получило таблицу:', len(changed))
    for card_id, count in changed:
        print('  %-18s %2d строк' % (card_id, count))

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
