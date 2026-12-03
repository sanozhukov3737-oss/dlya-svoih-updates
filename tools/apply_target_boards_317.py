#!/usr/bin/env python3
"""Fill four more initiation-board cards now that the atlas names them (catalog 317).

The atlas supplied after catalog 316 contributed no figures of its own, but it did give the
string printed on each board. That turned an unsearchable picture into a searchable name, and
four of those names now have a published specification table:

* ORK — a full table for ORK V4; the card covers versions V1–V4, so the note says the figures
  belong to V4 and not to the earlier three;
* E.Zhuk 3.0 — activation types, fuse set, supply voltage, indication and detonator interface;
* Херсон v1 — current above 1500 mA, activation paths and a 30-minute self-destruct; the seller
  marks the item as discontinued, which the note records;
* DSS K2 — supply, weight and dimensions from a second seller, since the first page carries prose
  only.

Attribution rule, same as in catalog 316: a table is used only when the page is titled with the
same designation as the atlas label. Everything else in the group stays in
research/target-boards-atlas-317/.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 317
SQLITE_PIN = (3, 45, 1)
ACCESSED = '2026-12-03'

BOARDS = {
    'atlas-ork': (
        'https://bezpeka.pro/plata-initsiatsii-ork-v4/',
        'Плата ініціації ORK_V4 (кодифікований)',
        [('Тип срабатывания', 'самоликвидация, по PWM-каналу, инерционное, «усы»'),
         ('Кодифицировано', 'да'),
         ('Предохранитель', 'механическая чека'),
         ('Питание', 'встроенный автономный источник'),
         ('Элемент питания', '1/2AA (ER14250), 1200 мА·ч'),
         ('Индикация ARM/DISARM', 'светодиодная, в составе общей индикации'),
         ('Индикация состояния', 'светодиоды режимов работы и заряда батареи'),
         ('Подключение детонатора', 'универсальное, совместимо со всеми видами детонаторов'),
         ('Подключение к полётному контроллеру', 'любой ПК с логическим уровнем или PWM'),
         ('Максимальный ток инициирования', '4000 мА'),
         ('Таймер безопасности', 'программируемый'),
         ('Рабочая температура', 'от −20 до +60 °C'),
         ('Размеры', '52,6 × 41,8 × 23 мм'),
         ('Потребление', 'не более 6 мА'),
         ('Время работы от батареи', '11 ч при максимальном потреблении'),
         ('Интерфейсы', 'PWM, логический уровень'),
         ('Ступеней защиты', '4'),
         ('Напряжение импульса инициирования', '16 В'),
         ('Энергия импульса инициирования', 'около 0,32 Дж (16 В × 4 А × 0,005 с)')],
        'Данные относятся к исполнению ORK V4; карточка охватывает также V1–V3, по которым '
        'источник таблицы не приводит.'),
    'atlas-ezhuk': (
        'https://bezpeka.pro/plata-initsiatsii-dlia-fpv-e.zhuk-3.0/',
        'Плата ініціації для FPV E.Zhuk 3.0',
        [('Тип срабатывания', '«усы», дистанционное, самоликвидация, по PWM-каналу'),
         ('Предохранитель', 'чека (механический), таймер безопасности, проверка разомкнутых '
                            '«усов» при инициализации'),
         ('Питание', '5 В постоянного тока'),
         ('Напряжение питания', '5 В'),
         ('Индикация ARM/DISARM', 'светодиодная: зелёный — ARM, жёлтый — ожидание, красный — подрыв'),
         ('Индикация состояния', 'трёхцветная светодиодная'),
         ('Подключение детонатора', 'PWM')],
        ''),
    'atlas-kherson': (
        'https://bezpeka.pro/plata-initsiatsii-kherson-v1/',
        'Плата ініціації Херсон v1',
        [('Ток инициирования', 'более 1500 мА на электронный детонатор'),
         ('Способ активации', 'инерционная (при ударе, акселерометром) либо ручная по PWM-каналу'),
         ('ARM/DISARM', 'с пульта по PWM-каналу'),
         ('Самоликвидация', 'сигнал на клеммы детонатора подаётся через 30 мин после активации платы'),
         ('Статус по источнику', 'снято с производства')],
        ''),
    'atlas-dss': (
        'https://hobbyt.com.ua/',
        'Плата ініціації DSS K2',
        [('Производитель', 'DSS'),
         ('Модель', 'K2'),
         ('Питание', '12 В — так эта графа названа в источнике («енергоспоживання»)'),
         ('Вес', '32 г'),
         ('Размеры', '52 × 43 × 18 мм')],
        'Числа взяты у второго продавца: на странице bezpeka.pro по этому изделию есть только '
        'описание, без параметров.'),
}

NOTE = ('Характеристики переписаны со страницы товара «{product}» ({site}), названной тем же '
        'обозначением, что и подпись в атласе. Это данные производителя или продавца, а не '
        'независимое измерение. {extra}')


def site_of(url):
    return url.split('/')[2]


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


def replace_grade(body, note):
    mark = 'независимо не подтверждены'
    at = body.find('## Достоверность')
    if at < 0:
        return body
    end = body.find(NL + '## ', at + 5)
    section = body[at:end if end > 0 else len(body)]
    if mark not in section:
        return body
    tail = body[end + 1:] if end > 0 else ''
    return body[:at] + '## Достоверность' + NL + NL + note + NL + NL + tail


GRADE = ('Внешний вид описан по изображениям атласа. Характеристики взяты со страницы '
         'продавца, названной тем же обозначением; это данные производителя или продавца, а не '
         'независимая проверка, и совпадение обозначения не заменяет сличение с конкретным '
         'образцом.')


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
    for card_id, (url, product, rows, extra) in BOARDS.items():
        card = cards[card_id]
        add_source(card, card_id + '-shop', url,
                   site_of(url) + ' — ' + product + ', технические характеристики товара')
        note = NOTE.format(product=product, site=site_of(url), extra=extra).strip()
        card['body'] = strip_section(card['body'])
        card['body'] = insert_before_notes(card['body'], ['## Характеристики',
                                                          table(rows), note])
        card['body'] = replace_grade(card['body'], GRADE)
        changed.append((card_id, len(rows)))

    print('карточек получило таблицу:', len(changed))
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
