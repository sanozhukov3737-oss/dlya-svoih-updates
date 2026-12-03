#!/usr/bin/env python3
"""Fill nine foreign-grenade cards from «Иностранные гранаты в зоне СВО» (catalog 308).

These nine cards were left empty in catalog 307 because the PDF they cite was not in the
repository. The file has arrived and has a text layer, so the figures are read straight from the
page named in each card's own source entry.

Two things in this source need care, and both are carried into the cards rather than smoothed
over:

* «Масса неснаряжённой гранаты» is the weight of the grenade without its filling, not the
  combat weight; «Масса снаряжённой гранаты» is marked «неизвестно» almost everywhere. The
  earlier draft table used the first figure as total mass, which is how F-1 (Австралия) came out
  as 375 г and GHD-1 as 320 г instead of 480 г.
* The sheet for BR-M75 contradicts itself: the heading calls it «оборонительная», while the
  «Тип» line says «наступательная». The card says so.

Rows the source marks «неизвестно» are not written into the table at all. What the source does
give for such a parameter only as a substance (for example «прессованный тринитротолуол»
without a mass) is kept as a description, with the missing part named.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 308
SQLITE_PIN = (3, 45, 1)
PDF_NAME = 'Иностранные гранаты в зоне сво.pdf'

GRENADES = {
    'pdf198-3-799660b8f4c2': (2, 'F-1 (Австралия)', [
        ('Тип', 'оборонительная (в заголовке листа)'),
        ('Тип и вес взрывчатого вещества', '62 г (RDX, WAX)'),
        ('Масса неснаряжённой гранаты', '375 г'),
        ('Дальность сплошного поражения', '15 м'),
        ('Дальность разлёта осколков', 'до 50 м'),
        ('Запал', 'дистанционного действия, время замедления 4,5–5 с'),
        ('Корпус', 'пластик с готовыми поражающими элементами'),
        ('Цвет', 'хаки'),
        ('Диаметр гранаты', '58 мм'),
        ('Высота невооружённой гранаты', '96 мм'),
    ]),
    'pdf198-3-57d6853cdd15': (3, 'M72 (Бельгия)', [
        ('Тип и вес взрывчатого вещества', '60 г; марка в источнике не указана'),
        ('Масса неснаряжённой гранаты', '230 г'),
        ('Дальность сплошного поражения', '9 м'),
        ('Дальность разлёта осколков', '20 м'),
        ('Средняя дальность броска', '30 м'),
        ('Запал', 'дистанционного действия; время замедления в источнике не указано'),
        ('Корпус', 'пластик с готовыми поражающими элементами'),
        ('Цвет', 'олива'),
        ('Диаметр гранаты', '50 мм'),
        ('Высота невооружённой гранаты', '82 мм'),
    ]),
    'pdf198-3-dc908614efb8': (4, 'Håndgranat M/54', [
        ('Тип', 'наступательная'),
        ('Тип и вес взрывчатого вещества', '147 г (TNT)'),
        ('Масса снаряжённой гранаты', '510 г'),
        ('Запал', 'дистанционного действия, время замедления 3,5–4 с'),
        ('Корпус', 'металл'),
        ('Цвет', 'олива'),
        ('Диаметр гранаты', '61 мм'),
        ('Высота невооружённой гранаты', '95 мм'),
    ]),
    'pdf198-3-994dfdc4f0a5': (7, 'M50 (Финляндия)', [
        ('Тип', 'оборонительная'),
        ('Взрывчатое вещество', 'прессованный тринитротолуол; масса в источнике не указана'),
        ('Дальность сплошного поражения', '15 м'),
        ('Дальность разлёта осколков', 'до 50 м'),
        ('Запал', 'дистанционного действия, время замедления 3–5 с'),
        ('Корпус', 'металл'),
        ('Цвет', 'олива, хаки, оранжевый'),
    ]),
    'pdf198-3-b50891b9a788': (11, 'BR-M75', [
        ('Тип', 'наступательная — так в строке «Тип»; в заголовке листа граната названа '
                 'оборонительной, источник себе противоречит'),
        ('Тип и вес взрывчатого вещества', '45 г (ПВВ)'),
        ('Масса неснаряжённой гранаты', '340 г'),
        ('Дальность сплошного поражения', '10 м'),
        ('Запал', 'дистанционного действия, время замедления 3,5–4 с'),
        ('Корпус', 'металл с готовыми поражающими элементами'),
        ('Цвет', 'чёрный'),
        ('Диаметр гранаты', '58 мм'),
        ('Высота невооружённой гранаты', '89 мм'),
    ]),
    'pdf198-3-bd3d0fb59bf4': (12, 'GHD-1', [
        ('Тип', 'оборонительная'),
        ('Тип и вес взрывчатого вещества', '70 г (А-IX-I)'),
        ('Масса неснаряжённой гранаты', '480 г'),
        ('Дальность сплошного поражения', '15 м'),
        ('Дальность разлёта осколков', 'до 50 м'),
        ('Запал', 'FD-1 или DVM, время замедления 3–5 с'),
        ('Корпус', 'пластик с готовыми поражающими элементами'),
        ('Цвет', 'олива, хаки'),
    ]),
    'pdf198-3-aad3b0a0593b': (13, 'GHD-2', [
        ('Тип', 'оборонительная'),
        ('Тип и вес взрывчатого вещества', '70 г (RDX)'),
        ('Масса неснаряжённой гранаты', '440 г'),
        ('Дальность сплошного поражения', '15 м'),
        ('Дальность разлёта осколков', 'до 50 м'),
        ('Запал', 'AF-13, FD-2, время замедления 3–4,5 с'),
        ('Корпус', 'пластик с готовыми поражающими элементами'),
        ('Цвет', 'олива, хаки'),
    ]),
    'pdf198-3-f8e2441edc1d': (14, 'GHO-1', [
        ('Тип', 'наступательная'),
        ('Тип и вес взрывчатого вещества', '60 г (RDX)'),
        ('Масса неснаряжённой гранаты', '280 г'),
        ('Дальность сплошного поражения', '5 м'),
        ('Дальность разлёта осколков', 'до 25 м'),
        ('Среднее количество осколков', '750 шт.'),
        ('Запал', 'AF-13, FD-1, время замедления 3–4,2 с'),
        ('Корпус', 'пластик с готовыми поражающими элементами из алюминия'),
        ('Цвет', 'олива, хаки'),
        ('Диаметр гранаты', '56 мм'),
        ('Высота невооружённой гранаты', '95 мм'),
    ]),
    'pdf198-3-596321cdcd1e': (15, 'GHO-2', [
        ('Тип', 'оборонительная'),
        ('Тип и вес взрывчатого вещества', '75 г (RDX)'),
        ('Масса неснаряжённой гранаты', '240 г'),
        ('Дальность сплошного поражения', '2 м'),
        ('Дальность разлёта осколков', 'до 15 м'),
        ('Запал', 'AF-13, FD-1, время замедления 3–4,2 с'),
        ('Корпус', 'пластик с готовыми поражающими элементами'),
        ('Цвет', 'олива, хаки'),
        ('Диаметр гранаты', '56 мм'),
        ('Высота невооружённой гранаты', '95 мм'),
    ]),
}

NOTE = {
    'full': ('Значения переписаны со страницы «' + PDF_NAME + '», стр. {page}: она указана в '
             'источнике карточки. Строки, которые источник помечает как «неизвестно», в таблицу '
             'не перенесены. «Дальность сплошного поражения» и «дальность разлёта осколков» — '
             'два разных параметра источника, они не объединены.'),
    'unfilled': (' Здесь приведена масса неснаряжённой гранаты — так она названа в источнике; '
                 'массу снаряжённой гранаты источник указывает как неизвестную.'),
}


OLD_RESERVE = ('Источник является черновиком; его противоречивые числовые данные не '
               'используются.')
NEW_RESERVE = ('Источник — рабочий черновик: часть строк он сам помечает как неизвестные, а по '
               'BR-M75 противоречит себе в типе гранаты. Числа перенесены с указанной страницы '
               'как есть, пометка «неизвестно» в таблицу не попадала.')


def note_for(page, rows):
    text = NOTE['full'].format(page=page)
    if any(label.startswith('Масса неснаряжённой') for label, _ in rows):
        text += NOTE['unfilled']
    return text


def replace_note(body, note):
    mark = 'Значения переписаны со страницы'
    at = body.find(mark)
    if at < 0:
        return body
    end = body.find(NL + NL, at)
    return body[:at] + note + (body[end:] if end > 0 else NL)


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

    changed, missing = [], []
    for card_id, (page, title, rows) in GRENADES.items():
        card = cards.get(card_id)
        if card is None:
            missing.append(card_id)
            continue
        if '## Характеристики' in card['body']:
            card['body'] = replace_note(card['body'], note_for(page, rows))
        else:
            card['body'] = insert_before_notes(card['body'], [
                '## Характеристики', table(rows), note_for(page, rows)])
        card['body'] = card['body'].replace(OLD_RESERVE, NEW_RESERVE)
        changed.append(card_id)

    print('карточек получило таблицу:', len(changed))
    for card_id in changed:
        page, title, rows = GRENADES[card_id]
        print('  %-22s стр. %2d  %-22s %2d строк, %d символов'
              % (card_id, page, title, len(rows), len(cards[card_id]['body'])))
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))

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
