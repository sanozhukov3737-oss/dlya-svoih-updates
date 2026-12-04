#!/usr/bin/env python3
"""Add parameter tables to six UAV cards of the handbook (catalog 342).

Source: `build/sources/pdf/school/Справочник по БПЛА Украины май 2026.pdf`, which unlike the ДЕМЗ
catalog of batches 338—341 has a text layer. The cards of group `uav-identification` were made from
this handbook earlier, but most of them still have no table because the article of the item carries
prose only, or because the page cited in the card is the page where the *previous* article's «ТТХ»
block stands.

Six cards have their own numbers in the handbook, and those six get a table here:
MQ-35A V-BAT, Fly Eye, VAPOR 55 MX, Cerberus GHL, UJ-23 TOPAZ and Switchblade 300/600.

How the pages were read: the article of each card was located by its heading, read to the next
heading, and every number was taken from that article only. Where the handbook prints the same value
twice with different numbers, both are kept and the difference is recorded in the card:

* page 495 describes Switchblade 300 as «длину 610 мм и весит 2,7 кг (включая чехол для переноски и
  пусковую установку)», while the «ТТХ» block on page 496 gives 495 мм and 2,5 кг; for Switchblade 600
  the text says 23 кг and the block 24,7 кг — the text counts the apparatus, the block a different
  configuration, and the handbook does not say which;
* the «ТТХ» block of Switchblade 600 gives дальность 80 км, while the text on page 495 explains the
  number as 40 км за 20 минут плюс 20 минут барражирования — that is the same 80 км, but the block
  reads as a plain range;
* page 516 gives the V-BAT radius as «до 150 км (максимальная дальность полета свыше 370 км)» in one
  bullet, so the card keeps both numbers in one row rather than inventing two parameters;
* page 523 writes the V-BAT ceiling as «3 657 метров» and the VAPOR dimensions in metres with commas,
  while the same page writes the VAPOR speed in м/с with the км/ч equivalent in brackets.

Pages whose «ТТХ» block belongs to a neighbouring article are *not* used: on page 493 the block belongs
to ScanEagle (the Switchblade heading stands at the bottom of that page), on page 227 to «ТРИ_ВОТА»,
on page 236 to Vampire. Reading the cited page alone would put another item's numbers into the card.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 342
SQLITE_PIN = (3, 45, 1)
DOC = '«Справочник по БПЛА Украины май 2026.pdf»'

H_SECTION = '## Характеристики'

SPECS = {
    'pdf198-8-2c75538b891d': ('513—516', [(H_SECTION + ' (стр. 513—516)', [
        ('Длина аппарата', '2,74 м'),
        ('Размах крыла', '2,96 м'),
        ('Максимальный взлётный вес', '57 кг (включая топливо и нагрузку)'),
        ('Силовая установка', 'двухтактный поршневой двигатель Suter TOA 288 и электромотор 500 Вт'),
        ('Максимальная скорость', 'до 157 км/ч'),
        ('Крейсерская скорость', '90 км/ч'),
        ('Продолжительность полёта', 'до 10 часов'),
        ('Практический потолок', '6 100 м'),
        ('Радиус действия', 'до 150 км (глубокая разведка); максимальная дальность полёта свыше 370 км'),
        ('Груз при использовании как транспортного дрона (ВМС США)',
         'до 22,5 кг между кораблями'),
        ('Площадка для взлёта и посадки', '4×4 или 6×6 м'),
        ('Время сборки расчётом из двух человек', '20—30 минут'),
        ('Оптический зум (в модификациях)', 'до 320×'),
    ])],
        'Аппарат выполнен по схеме «tail-sitter»: взлетает и садится вертикально на собственную хвостовую '
        'часть, в нижней части стоит кольцевой обтекатель с толкающим винтом. Строка радиуса действия '
        'напечатана в источнике одной фразой — «до 150 км (максимальная дальность полета свыше 370 км)», '
        'поэтому оба числа стоят в одной строке, а не разнесены на два параметра. Полезная нагрузка в '
        'стандартном оснащении — электронно-оптические и инфракрасные камеры; модификации с лазерным '
        'целеуказанием несут зум до 320×. Масса груза 22,5 кг относится к транспортным испытаниям ВМС '
        'США, а не к боевой нагрузке.'),

    'pdf198-8-a192872f6eb5': ('540—542', [(H_SECTION + ' (стр. 540—542)', [
        ('Длина', '1,9 м'),
        ('Размах крыла', '3,6 м'),
        ('Взлётный вес', '11 кг'),
        ('Полезная нагрузка', '4 кг'),
        ('Скорость', 'от 50 до 170 км/ч'),
        ('Высота полёта', 'до 4 км'),
        ('Продолжительность полёта', '2—3 часа (в зависимости от разных факторов)'),
        ('Дальность канала связи', '30 км от операторского пульта, при необходимости до 50 км'),
        ('Силовая установка', 'электрический мотор с тянущим воздушным винтом'),
        ('Оперение', 'Т-образное, на сужающейся хвостовой балке'),
    ])],
        'Крыло прямое, размахом 3,6 м; носовая и центральная части фюзеляжа отличаются сравнительно '
        'большим сечением из-за монтажа оборудования. Продолжительность полёта дана не одним числом, а '
        'диапазоном 2—3 часа с оговоркой «в зависимости от разных факторов», и дальность связи — тоже '
        'двумя числами (30 км штатно, 50 км при необходимости), поэтому обе строки записаны как '
        'напечатаны. Масса аппарата 11 кг при полезной нагрузке 4 кг относится уже к польской машине; '
        'одноимённые лёгкие аппараты того же назначения в справочнике имеют другую массу, и путать их '
        'нельзя.'),

    'pdf198-8-5ee7e444dc51': ('521—524', [(H_SECTION + ' (стр. 521—524)', [
        ('Размеры корпуса (длина × ширина × высота)', '1,8 × 0,67 × 0,64 м'),
        ('Диаметр несущего винта', '2,29 м'),
        ('Максимальный взлётный вес', 'до 30,8 кг'),
        ('Полезная нагрузка', 'до 10,9 кг'),
        ('Автономность со стандартным блоком из двух батарей',
         'до 75 минут крейсерского полёта или 60 минут в режиме зависания'),
        ('Автономность с расширенным блоком из трёх батарей',
         'до 105 минут крейсерского полёта или 80 минут в режиме зависания'),
        ('Максимальная скорость', '15 м/с (около 54 км/ч)'),
        ('Радиус действия', 'до 32 км в прямой радиовидимости'),
        ('Максимальная рабочая высота', 'до 3 657 метров над уровнем моря'),
        ('Диапазон температур эксплуатации', 'от −17 °C до +49 °C'),
        ('Допустимая скорость постоянного ветра', 'до 15,4 м/с'),
        ('Вооружение (ударная роль)',
         'до четырёх 40-мм микробоеприпасов Shryke с планирующим крылом и наведением по GPS, '
         'точность 1—2 м'),
    ])],
        'Вертолёт вертикального взлёта и посадки на электромоторах: модульная архитектура позволяет '
        'менять полезную нагрузку в полевых условиях без инструмента, в сложенном виде аппарат '
        'помещается в кейс. Автономность дана в двух вариантах — с двумя и с тремя батареями — и в каждом '
        'различаются крейсерский полёт и зависание, поэтому строки записаны парами. Скорость напечатана '
        'в метрах в секунду с пересчётом в км/ч в скобках; высота — с разделителем разрядов «3 657». '
        'Большая часть страниц статьи (521—524) занята описанием сенсоров Trillium и каналов связи '
        'MANET, чисел там нет.'),

    'pdf198-8-e03fbdb530e3': ('625', [(H_SECTION + ' (стр. 625)', [
        ('Максимальный взлётный вес', '10—14 кг (в зависимости от вооружения и конфигурации '
                                      'аккумуляторной батареи)'),
        ('Длительность полёта', 'от 15 до 25 минут'),
        ('Размеры', '1100×910 мм'),
        ('Вооружение', 'пятизарядный 40-мм гранатомёт HAVOC'),
        ('Масса одной гранаты', 'около 250 г'),
        ('Скорость стрельбы', '120 выстрелов в минуту'),
        ('Боеприпасы', 'стандартные гранатомётные боеприпасы НАТО'),
        ('Разработчик и производитель', 'австралийская компания Skyborne Technologies'),
    ])],
        'Трикоптер ударного назначения; система вооружения с электронным управлением, планер может '
        'наклоняться вверх и вниз, в сложенном виде аппарат размещается в рюкзаке. Взлётный вес дан '
        'диапазоном 10—14 кг с прямой оговоркой, что он зависит от вооружения и конфигурации батареи, — '
        'поэтому одной цифры у этой строки нет. Размеры напечатаны без единицы на первом числе '
        '(«1100х910 мм»), масса гранаты — приблизительная («около 250 гр»). Номенклатурного обозначения '
        'изделия, дальности и высоты применения страница не приводит.'),

    'pdf198-8-3e7365078180': ('85', [(H_SECTION + ' (стр. 85)', [
        ('Максимальный радиус управляемого полёта', '100 км'),
        ('Максимальная автономная дальность полёта', '400 км'),
        ('Максимальная скорость', '800 км/ч'),
        ('Минимальная скорость', '200 км/ч'),
        ('Крейсерская скорость', '600 км/ч'),
        ('Высота полёта, минимальная', '50 м'),
        ('Высота полёта, максимальная', '6 000 м'),
        ('Максимальная продолжительность полёта', '90 минут'),
        ('Время развёртывания комплекса', '5 минут'),
        ('Среднее время подготовки к повторному пуску', '3 минуты'),
        ('Экипаж', '2 человека'),
        ('Производитель', 'ООО «НПП «УКРДЖЕТ» (UKRJET)'),
    ])],
        'Реактивная мишень имитирует самолёты типа Су-27 и МиГ-29 и предназначена для тренировки '
        'подразделений ПВО; может применяться и для выявления войск ПВО противника. Числа взяты из '
        'блока «ТТХ» этой же страницы — единственного места в статье, где они собраны вместе; в тексте '
        'над блоком характеристик нет. Радиус управляемого полёта 100 км и автономная дальность 400 км '
        'относятся к разным режимам, поэтому стоят отдельными строками, а три скорости (800 / 200 / 600 '
        'км/ч) напечатаны в одной строке источника и разнесены по трём строкам таблицы.'),

    'pdf198-8-bf94f333aec1': ('493—496', [
        (H_SECTION + ' (стр. 496, Switchblade 300)', [
            ('Масса', '2,5 кг (в блоке «ТТХ») — 2,7 кг в тексте стр. 495, включая чехол для переноски '
                      'и пусковую установку'),
            ('Длина', '495 мм (в блоке «ТТХ») — 610 мм в тексте стр. 495'),
            ('Скорость полёта', '101 км/ч'),
            ('Скорость атаки', '160 км/ч'),
            ('Дальность управляемого полёта', '10 км'),
            ('Время полёта', 'около 10 минут (ограничено небольшим аккумулятором)'),
            ('Назначение', 'поражение живой силы и незащищённой техники; для разведки непригоден '
                           'из-за малого времени полёта'),
        ]),
        ('## Характеристики (стр. 496, Switchblade 600)', [
            ('Масса', '24,7 кг (в блоке «ТТХ») — 23 кг в тексте стр. 495'),
            ('Длина', '1300 мм'),
            ('Скорость полёта', '113 км/ч'),
            ('Скорость атаки', '185 км/ч'),
            ('Дальность', '80 км (по блоку «ТТХ»); в тексте — 40 км за 20 минут полёта плюс 20 минут '
                          'барражирования, что и даёт 80 км'),
            ('Время подготовки к применению', '10 минут'),
            ('Боевая часть', 'противотанковая, типа «Javelin»'),
            ('Дальность при использовании канала DDL', 'более 90 км'),
        ]),
    ],
        'Две модификации сведены в одну карточку и в одну статью справочника, но печатаются двумя '
        'наборами чисел, поэтому у карточки две таблицы. Числа расходятся между текстом и блоком «ТТХ»: '
        'для Switchblade 300 текст даёт 610 мм и 2,7 кг (с чехлом и пусковой установкой), блок — 495 мм и '
        '2,5 кг; для Switchblade 600 текст даёт 23 кг, блок — 24,7 кг. Каталог не поясняет, что именно '
        'взвешено в каждом случае, поэтому оба числа оставлены в одной строке с указанием, откуда каждое. '
        'Дальность 80 км у Switchblade 600 в тексте разложена на 40 км полёта за 20 минут и 20 минут '
        'барражирования — это то же число, но записанное как режим, а не как радиус.'),
}


def strip_section(body):
    mark = H_SECTION
    while mark in body:
        at = body.find(mark)
        end = body.find(NL + '## ', at + len(mark))
        body = body[:at] + (body[end + 1:] if end > 0 else '')
    return body


def build_blocks(tables):
    blocks = []
    for heading, rows in tables:
        blocks.append(heading)
        blocks.append(table(rows))
    return blocks


def fill(cards, card_id, tables, note, changed, missing):
    card = cards.get(card_id)
    if card is None:
        missing.append(card_id)
        return
    blocks = build_blocks(tables)
    blocks.append(note)
    card['body'] = insert_before_notes(strip_section(card['body']), blocks)
    changed.append((card_id, card['title'], sum(len(rows) for _, rows in tables)))


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError('Expected catalog %d or %d, got %s'
                           % (VERSION - 1, VERSION, data['contentVersion']))
    cards = {card['id']: card for card in data['cards']}

    changed, missing = [], []
    for card_id, (pages, tables, note) in SPECS.items():
        pages_text = ('страниц ' + pages) if ',' in pages or '—' in pages else ('страницы ' + pages)
        intro = ('Характеристики переписаны со ' + pages_text + ' ' + DOC + ' — той статьи, в которой '
                 'источник карточки описывает это изделие. ')
        fill(cards, card_id, tables, intro + note, changed, missing)

    print('карточек получило таблицу:', len(changed))
    total_rows = 0
    for card_id, title, rows in changed:
        total_rows += rows
        print('  %-24s %-44s %3d строк' % (card_id, title[:42], rows))
    print('строк таблиц всего:', total_rows)
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))
    if len(changed) != 6:
        raise RuntimeError('ожидалось 6 карточек, получено %d' % len(changed))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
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
