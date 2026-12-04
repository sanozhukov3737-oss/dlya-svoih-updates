#!/usr/bin/env python3
"""Fill the small-arms cards from the pages of the Kravchenko collection they cite (catalog 331).

Seven cards of `small-arms-ammunition` cite «Сборка Евгений Кравченко.pdf» and carry nothing but
the title, the boilerplate «Иллюстрация» line and the source note. Six of the seven pages print a
short parameter block — «Страна / Калибр / Тип / Длина / Вес» on the single-bullet sheets, and a
full «ТТХ» box on the 14,5×114 and Patrone 318 sheets. Those blocks are the only numbers here.

The pages have no text layer, so each one was read as an image. The small blocks were re-read as a
crop at 400—430 dpi: at whole-page resolution «68,9-85,55гр» reads as «68-69,85,55гр» and the two
weights of the 14,5 mm cartridge run together.

What the sheets print is kept as printed, including the mixed decimal marks («7.62 мм» on the two
Soviet bullets, «7,62 мм» elsewhere), the range hyphens and the abbreviations:

* the Vickers sheet prints «Длительность: 1200 м» — a duration label with metres. The row is kept
  in that wording; it is not silently retyped as a range;
* the Ph sheet prints the calibre as «8 (8.15) мм», with a point inside the bracket;
* the 14,5×114 «ТТХ» box belongs to the Б-32 cartridge; БС-41 is shown on the same sheet only as a
  bullet section, so no row was made up for it. The powder line keeps the printed backslash:
  «4\\1 флегматизированный, 4\\7СВ»;
* the Patrone 318 «ТТХ» box covers the cartridge family and prints two ranges — 68,9-85,55 г for
  the cartridge and 12,85-14,55 г for the bullet — because the sheet lists five loadings.

The seventh card, 7,62×25 ТТ, prints no dimensions at all: the sheet is a row of thirteen
cartridges with a numbered legend. Instead of inventing a table, that card gets the legend under
its own heading «Исполнения на листе», and it stays in the «без характеристик» list.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 331
SQLITE_PIN = (3, 45, 1)

# card_id: (PDF-страница, строки)
CARTRIDGES = {
    'pdf198-7-07e75c28e8dc': (127, [
        ('Калибр', '14,5×114 мм'),
        ('Длина патрона', '156 мм'),
        ('Длина гильзы', '114 мм'),
        ('Диаметр дульца', '16,53 мм'),
        ('Диаметр пули', '14,93 мм'),
        ('Длина пули', '66,7 мм'),
        ('Диаметр фланца', '27 мм'),
        ('Вес патрона', '195-205 г'),
        ('Вес заряда', '30 г'),
        ('Марка пороха', '4\\1 флегматизированный, 4\\7СВ (гильза с маркировкой «3В_44»)'),
        ('Вес пули', '62,6-64,6 г'),
        ('Вес зажигательного состава', '1,25-1,45 г'),
        ('Оболочка пули', 'сталь, плакированная томпаком ГОСТ-В-807-41'),
        ('Сердечник пули', 'сталь У12А'),
        ('Начальная скорость', '1000 м/с'),
    ]),
    'pdf198-7-68d426fba9f1': (128, [
        ('Калибр', '7,92×94 мм'),
        ('Вес патрона', '68,9-85,55 г'),
        ('Вес пули', '12,85-14,55 г'),
        ('Вес заряда пороха', '14,9 г'),
        ('Длина патрона', '118 мм'),
        ('Длина гильзы', '94 мм'),
        ('Диаметр дульца', '9,3 мм'),
        ('Диаметр фланца', '21 мм'),
        ('Тип капсюля', 'центробой'),
        ('Способ крепления пули', 'секторный обжим'),
        ('Материал гильзы', 'сталь, латунь'),
        ('Скорость полёта пули', '1210 м/с'),
        ('Сердечник пули', 'вольфрам в свинцовой рубашке'),
        ('Заряд ОВ', 'хлорацетофенон'),
    ]),
    'pdf198-7-313c485c17ef': (129, [
        ('Страна', 'Франция'),
        ('Калибр пули', '11 мм'),
        ('Тип пули', 'зажигательная'),
        ('Длина пули', '35 мм'),
        ('Вес снаряжения', '2 г'),
        ('Длительность', '1200 м'),
    ]),
    'pdf198-7-ebcc8c6ca3fc': (131, [
        ('Страна', 'Франция'),
        ('Калибр пули', '8 (8.15) мм'),
        ('Тип пули', 'зажигательная'),
        ('Длина пули', '37 мм'),
        ('Вес пули', '12,8 г'),
        ('Материал', 'томпак'),
    ]),
    'pdf198-7-6cfc14f4123e': (134, [
        ('Страна', 'СССР'),
        ('Калибр пули', '7.62 мм'),
        ('Тип пули', 'БЗ'),
        ('Длина пули', '27,5 мм'),
        ('Вес пули', '7,7 г'),
    ]),
    'pdf198-7-66f6231d79e2': (135, [
        ('Страна', 'СССР'),
        ('Калибр пули', '7.62 мм'),
        ('Тип пули', 'Т-45'),
        ('Длина пули', '27,7 мм'),
        ('Вес пули', '7,7 г'),
    ]),
}

# Лист без единой цифры: перечень исполнений с легенды.
LISTING = {
    'pdf198-7-b21233d7b443': (126, [
        ('1', 'патрон с бронебойно-зажигательной пулей и стальным сердечником в свинцовой '
              'рубашке'),
        ('2, 3', 'патроны с трассирующей пулей и свинцовым сердечником'),
        ('4', 'образцовый патрон для баллистических испытаний с пулей со стальным сердечником'),
        ('5', 'холостой патрон для имитации стрельбы и подачи сигнала'),
        ('6', 'холостой патрон (коммерческий)'),
        ('7', 'патрон для обучения правилам и приёмам обращения с оружием (ранний)'),
        ('8', 'патрон для обучения правилам и приёмам обращения с оружием (поздний)'),
        ('9, 10', 'патроны для отладки оружия и вновь разрабатываемого оружия'),
        ('11, 12', 'вышибные патроны для огнемёта «РОКС-2»'),
        ('13', 'патрон с пулей со стальным сердечником для снаряжения противопехотной мины '
               '«ПМП»'),
    ]),
}

NOTE = ('Значения переписаны с листа {page} «Сборка Евгений Кравченко.pdf», указанного в '
        'источнике карточки. Лист набран как изображение, без текстового слоя, поэтому блок '
        'прочитан по картинке отдельным снимком крупным планом. Запись чисел оставлена такой, '
        'как на листе: те же десятичные знаки, те же дефисы в интервалах, те же сокращения. '
        'Ни одно значение не пересчитано, не округлено и не переведено в другие единицы. '
        '{extra}')

EXTRA = {
    'pdf198-7-07e75c28e8dc': ('На листе два изделия: патрон Б-32 (и его вариант с латунной '
                              'оболочкой пули) и пуля БС-41 обр. 1941 года в разрезе. Блок '
                              '«ТТХ патрона Б-32» относится к Б-32; для БС-41 отдельных '
                              'параметров лист не печатает, поэтому строк для неё нет.'),
    'pdf198-7-68d426fba9f1': ('Блок «ТТХ Patrone 318» напечатан один на всё семейство, а на '
                              'листе показаны пять исполнений (S.m.K.H.Rs. L\'Spur, Üb, '
                              'Platzpatrone, Kartusche 318z, Exerzierpatrone). Поэтому вес '
                              'патрона и вес пули напечатаны интервалами, а не одним числом.'),
    'pdf198-7-313c485c17ef': ('Строка «Длительность» напечатана на листе с метрами — так и '
                              'перенесена. В дальность или в другое обозначение она здесь не '
                              'переписывается: что именно измеряет эта величина, лист не '
                              'поясняет.'),
    'pdf198-7-ebcc8c6ca3fc': ('Калибр напечатан в двух записях сразу — «8 (8.15) мм» — и '
                              'перенесён в таком виде.'),
    'pdf198-7-6cfc14f4123e': ('Тип пули на листе обозначен сокращением «БЗ» без расшифровки; '
                              'строка оставлена сокращением. Калибр напечатан с точкой — '
                              '«7.62 мм».'),
    'pdf198-7-66f6231d79e2': ('Тип пули на листе обозначен как «Т-45». Калибр напечатан с '
                              'точкой — «7.62 мм»; длина и вес отличаются от соседней карточки '
                              'БЗ на 0,2 мм при том же весе.'),
}

LIST_NOTE = ('Номерные подписи переписаны с листа {page} «Сборка Евгений Кравченко.pdf». Лист '
             'печатает только перечень исполнений и их номера на рисунке: ни калибра в '
             'миллиметрах, ни длины, ни веса пули на нём нет. Поэтому раздела '
             '«Характеристики» в карточке нет, и числа сюда не добавлены. Лист ссылается на '
             'справочник «7,62-мм пистолетный патрон образца 1930 года (7,62х25 «ТТ»)», Москва, '
             '2003 (Минюст РФ, РЦСЭ, А. Ю. Борцов); сама книга в репозитории отсутствует.')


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

    for card_id, (page, rows) in CARTRIDGES.items():
        card = cards.get(card_id)
        if card is None:
            missing.append(card_id)
            continue
        note = NOTE.format(page=page, extra=EXTRA.get(card_id, '')).strip()
        body = strip_section(card['body'])
        card['body'] = insert_before_notes(body, ['## Характеристики', table(rows), note])
        changed.append((card_id, card['title'], len(rows)))

    listed = []
    for card_id, (page, rows) in LISTING.items():
        card = cards.get(card_id)
        if card is None:
            missing.append(card_id)
            continue
        note = LIST_NOTE.format(page=page)
        body = strip_section(card['body'])
        listing = NL.join(['| Номер на листе | Исполнение |', '| --- | --- |']
                          + ['| ' + label + ' | ' + value + ' |' for label, value in rows])
        card['body'] = insert_before_notes(body, ['## Исполнения на листе', listing, note])
        listed.append((card_id, card['title'], len(rows)))

    print('карточек получило таблицу:', len(changed))
    for card_id, title, rows in changed:
        print('  %-30s %-46s %2d строк' % (card_id, title[:46], rows))
    print('карточек получило перечень исполнений:', len(listed))
    for card_id, title, rows in listed:
        print('  %-30s %-46s %2d строк' % (card_id, title[:46], rows))
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))
    if len(changed) != 6 or len(listed) != 1:
        raise RuntimeError('группа расписана не полностью: %d таблиц, %d перечней из 7 карточек'
                           % (len(changed), len(listed)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed) + len(listed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def strip_section(body):
    for mark in ('## Характеристики', '## Исполнения на листе'):
        while mark in body:
            at = body.find(mark)
            end = body.find(NL + '## ', at + len(mark))
            body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


if __name__ == '__main__':
    raise SystemExit(main())
