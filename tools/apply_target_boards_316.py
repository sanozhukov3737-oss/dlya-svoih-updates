#!/usr/bin/env python3
"""Fill four initiation-board cards from the makers' published specifications (catalog 316).

The 106 cards in `target-sensors-boards` come from a user-supplied visual atlas of FPV
components whose pages are not in the repository. The atlas names most samples only by a label
printed on the board, so identity had to be established through the web, and that turned out to
be the hard part rather than the arithmetic:

* searching a label often returns a different product with a similar name — «Flash» gives the
  Chinese Flash Hobby VTX, «DIM-01A» gives an MD-F01A camera, «RZR-01» turns out to be an
  aircraft-type drone rather than a board;
* the search snippets concatenate several pages, so the same specification block came back under
  two different item names. One such block (65 × 48 × 21 mm, 39 g) appeared both as ПІМ-ППО and
  as KRKN, which proves the snippet alone cannot be trusted as attribution.

Four cards do have a specification table published under the exact product name, and those are
filled here: Суслік R7, FCAT v1.0, Бахмут v2 and Маріуполь v2.1. Everything else in the group is
recorded in research/target-boards-rest-316/ with the reason.

For Маріуполь the atlas shows both v2.1 and v2.3, so the table states that the figures are for
v2.1 only.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 316
SQLITE_PIN = (3, 45, 1)
SHOP = 'bezpeka.pro'
ACCESSED = '2026-12-03'

BOARDS = {
    'atlas-suslik': ('https://bezpeka.pro/', 'Пристрій безконтактної ініціації боєприпасів Суслік R7', [
        ('Тип срабатывания', 'бесконтактное, с самоликвидацией'),
        ('Предохранитель', 'механический (чека)'),
        ('Питание', 'один элемент CR123A'),
        ('Напряжение питания', '3–5 В'),
        ('Индикация ARM/DISARM', 'светодиодная'),
        ('Индикация состояния', 'световая'),
        ('Подключение детонатора', 'клеммник'),
        ('Таймер безопасности', '10 мин'),
        ('Таймер самоликвидации', '60 суток'),
        ('Размеры', '47 × 22 × 29 мм'),
        ('Ступеней защиты', '5 — за описом виробника: скоба, чека, транзистор та інші'),
    ]),
    'atlas-fcat': ('https://bezpeka.pro/', 'Плата ініціації FCAT v 1.0', [
        ('Тип срабатывания', 'инерционное, по PWM-каналу и самоликвидация'),
        ('Кодифицировано', 'да'),
        ('Предохранитель', 'механический (чека); ARM/DISARM по PWM-каналу'),
        ('Питание', 'автономное, встроенный элемент CR123A 3 В'),
        ('Напряжение питания', '3 В'),
        ('Максимальный ток инициирования', 'более 1500 мА'),
        ('Таймер безопасности', '2 мин после снятия механического предохранителя'),
        ('Индикация', 'зелёный светодиод «ГОТОВНОСТЬ», жёлтый светодиод с бузером «НЕИСПРАВНОСТЬ», красный светодиод «ВЗРЫВ»'),
        ('Подключение детонатора', 'самозажимной клеммник'),
        ('Подключение к полётному контроллеру', 'PWM-вход (SIG) через JST-SH 2–4 pin'),
        ('Режим FailSafe', 'отсутствует'),
        ('Рабочая температура', 'от −20 до +50 °C'),
        ('Размеры', '63 × 46 × 26 мм'),
        ('Вес', '65 г'),
        ('Материал корпуса', 'пластик'),
    ]),
    'atlas-bakhmut': ('https://bezpeka.pro/', 'Плата ініціації Бахмут v2', [
        ('Тип срабатывания', 'инерционное, по PWM-каналу, клеммник под «усы» или другую периферию, '
                           'самоликвидация'),
        ('Предохранитель', 'механический; ARM/DISARM по PWM-каналу'),
        ('Напряжение питания', '3–5 В'),
        ('Максимальный ток инициирования', '1500 мА'),
        ('Таймер безопасности', '2 мин после снятия механического предохранителя'),
        ('Индикация состояния', 'световая'),
        ('Подключение детонатора', 'быстросъёмный клеммник'),
        ('Подключение к полётному контроллеру', 'кабель ST-SH / JST-SH 4 pin, 200 мм, в комплекте'),
    ]),
    'atlas-mariupol': ('https://bezpeka.pro/', 'Плата ініціації Маріуполь v2.1', [
        ('Версия, к которой относятся данные', 'v2.1; в атласе показана также v2.3, её данные здесь не приводятся'),
        ('Тип срабатывания', 'самоликвидация, по PWM-каналу, инерционное, «усы»'),
        ('Кодифицировано', 'нет'),
        ('Предохранитель', 'механический (чека); ARM/DISARM по PWM-каналу'),
        ('Питание', 'автономное, встроенный элемент CR123A 3 В'),
        ('Индикация состояния', 'световая и звуковая'),
        ('Подключение детонатора', 'самозажимной клеммник'),
        ('Материал корпуса', 'литой пластик'),
        ('Подключение к полётному контроллеру', 'JST-SH 2.0/1.0, 4 pin, 200 мм'),
    ]),
}

NOTE = ("Характеристики переписаны со страницы товара «{product}» на сайте " + SHOP + ", "
        "которая названа тем же обозначением, что и карточка атласа. Это данные "
        "производителя или продавца, а не независимое измерение. Параметры, которых в "
        "таблице страницы нет, в карточку не добавлялись.")

GRADE_MARK = 'независимо не подтверждены'
NEW_GRADE = ("Внешний вид описан по изображениям атласа. Характеристики взяты со "
             "страницы продавца, названной тем же обозначением; это данные производителя "
             "или продавца, а не независимая проверка, и совпадение обозначения не заменяет "
             "сличение с конкретным образцом.")


def strip_section(body):
    """Убирает уже вставленный раздел, чтобы повторный прогон не дублировал таблицу."""
    mark = '## Характеристики'
    while mark in body:
        at = body.find(mark)
        end = body.find(NL + '## ', at + len(mark))
        body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


def replace_grade(body, note):
    """Заменяет оговорку в «Достоверности»: она больше не верна для этих карточек."""
    at = body.find('## Достоверность')
    if at < 0:
        return body
    end = body.find(NL + '## ', at + 5)
    section = body[at:end if end > 0 else len(body)]
    if GRADE_MARK not in section:
        return body
    return body[:at] + '## Достоверность' + NL + NL + note + NL + NL +         (body[end + 1:] if end > 0 else '')


def add_source(card, source_id, url, title):
    if any(source.get('id') == source_id for source in card['sources']):
        return
    card['sources'].append({'id': source_id, 'title': title, 'url': url,
                            'accessedAt': ACCESSED})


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
    for card_id, (url, product, rows) in BOARDS.items():
        card = cards[card_id]
        add_source(card, card_id + '-bezpeka', url,
                   SHOP + ' — ' + product + ', технические характеристики товара')
        card['body'] = strip_section(card['body'])
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики', table(rows), NOTE.format(product=product)])
        card['body'] = replace_grade(card['body'], NEW_GRADE)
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
