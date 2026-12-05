#!/usr/bin/env python3
"""Fill seven derivative cards of the УАБ/УАБК/ФАБ line from slides 32—39 (catalog 349).

These seven cards — УАБ-1.5, УАБ-2.0, УАБ-2.5, УАБК-1.5, УАБК-2.0, УАБК-2.5 and ФАБ-8.5 — were
created from «Справочные данные: боеприпасы и взрыватели для применения с БПЛА ВСУ», a handbook
that is named in their sources but is not in the repository. Batch 347 read slides 32—39 of the
provided presentation and filled the separate «-А» cards; the same slides carry the same items, so
those seven cards can be filled too.

The suffix question is the one real difficulty here. The slides print the index with «-А» in the
table heading, while these cards carry it without the suffix — and the slide's own photograph of
УАБ-1.5 shows the marking «УАБ-1.5» without «-А». The numbers are therefore attached to the item,
and each card says so, rather than pretending that a separate execution «without -А» exists in the
source. Nothing on the slides separates a suffixed and an unsuffixed version.

Each card also names the separate «-А» card that batch 347 filled from the same slide, so a reader
sees why two cards carry the same figures: the catalog keeps them as different identifiers, and
merging them is not something this batch does on its own.

Cards deliberately left alone:

* УАБ-0,5 and УАБ-0,75 — these executions are not on the slides at all;
* РБ40-Ф-01 and РБ40-Ф-02 — slide 14 prints one «РБ40-Ф» while the catalog holds two execution cards,
  and nothing on the slide separates them;
* ПТМ-У-01…-04 and ПТМ-УС-05…-08 — slide 18 gives one common data set for the type, not executions.
"""
import argparse
import io
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 349
SQLITE_PIN = (3, 45, 1)
DOC = '«Взрывчатые вещества.PPTX»'
ACCESSED = '2026-10-28'
MAKER = 'ООО «Институт химии высокой энергии»'

H_SECTION = '## Характеристики'


def drop_rows(mass, length, diameter, nsn, charge, fragments, radius, payload):
    return [
        ('Тип', 'обломочный'),
        ('Изготовитель по источнику', MAKER),
        ('Масса изделия', mass),
        ('Длина / диаметр', '%s / %s' % (length, diameter)),
        ('Масса взрывчатого вещества', charge),
        ('Взрывчатое вещество', 'Анемикс-П'),
        ('Масса обломков', fragments),
        ('Радиус поражения', radius),
        ('Носитель', 'БПЛА со сбросом, грузоподъёмность ' + payload),
        ('Подрывник', 'механический, носовой'),
        ('Номенклатурный номер НАТО', nsn),
    ]


def kamikaze_rows(mass, length, nsn, charge, fragments, radius, payload):
    return [
        ('Тип', 'обломочный, исполнение «камикадзе»'),
        ('Изготовитель по источнику', MAKER),
        ('Масса изделия', mass),
        ('Длина', length),
        ('Масса взрывчатого вещества', charge),
        ('Взрывчатое вещество', 'Анемикс-П'),
        ('Масса обломков', fragments),
        ('Радиус поражения', radius),
        ('Носитель', 'камикадзе, грузоподъёмность ' + payload),
        ('Подрывник', 'устройство управления боевой частью с электродетонатором'),
        ('Номенклатурный номер НАТО', nsn),
    ]


SPECS = {
    'handbookref-uab-1-5': (32, 'УАБ-1.5-А', 'pptx-v166-uab-1-5-a', drop_rows(
        '1,5 кг', '330 мм', '82 мм', '1325-61-017-6548 / Л2312063Y',
        '250 г', '730 г', '5 м', 'от 2 кг')),
    'handbookref-uab-2-0': (33, 'УАБ-2.0-А', 'pptx-v166-uab-2-0-a', drop_rows(
        '2,0 кг', '365 мм', '82 мм', '1325-61-017-6549 / Л2312065Y',
        '350 г', '1012 г', '5 м', 'от 2,5 кг')),
    'handbookref-uab-2-5': (34, 'УАБ-2.5-А', 'pptx-v166-uab-2-5-a', drop_rows(
        '2,5 кг', '410 мм', '82 мм', '1325-61-017-6550 / Л2312067Y',
        '445 г', '1350 г', '5 м', 'от 3 кг')),
    'handbookref-uabk-1-5': (36, 'УАБК-1.5-А', 'pptx-v166-uabk-family', kamikaze_rows(
        '1,5 кг', '154 мм', '1325-61-017-6551 / Л2312069Y',
        '250 г', '880 г', '5 м', 'от 2 кг')),
    'handbookref-uabk-2-0': (37, 'УАБК-2.0-А', 'pptx-v166-uabk-family', kamikaze_rows(
        '2,0 кг', '204 мм', '1325-61-017-6552 / Л2312071Y',
        '350 г', '1129 г', '5 м', 'от 2,5 кг')),
    'handbookref-uabk-2-5': (38, 'УАБК-2.5-А', 'pptx-v166-uabk-family', kamikaze_rows(
        '2,5 кг', '254 мм', '1325-61-017-6553 / Л2312073Y',
        '490 г', '1400 г', '5 м', 'от 3 кг')),
    'handbookref-fab-8-5': (39, 'ФАБ-8.5-А', 'handbookref-fab-8-5-a', [
        ('Тип', 'фугасный'),
        ('Изготовитель по источнику', MAKER),
        ('Масса изделия', '8,2 кг'),
        ('Длина / диаметр', '640 мм / диаметр в источнике не указан'),
        ('Масса взрывчатого вещества', '6000 г'),
        ('Взрывчатое вещество', 'Анемикс-П'),
        ('Радиус поражения', '10 м'),
        ('Носитель', 'БПЛА со сбросом, грузоподъёмность от 9 кг'),
        ('Подрывник', 'механический, хвостовой (КД-8)'),
        ('Номенклатурный номер НАТО', '1325-61-017-6554 / Л2312053Y'),
    ]),
}

NOTES = {
    'handbookref-uab-1-5': 'Все исполнения линии УАБ имеют одинаковый диаметр 82 мм и различаются '
                           'длиной и зарядом: 330 мм и 250 г здесь, 365 мм и 350 г у УАБ-2.0, 410 мм и '
                           '445 г у УАБ-2.5.',
    'handbookref-uab-2-0': 'Радиус поражения у этого исполнения тот же, что у УАБ-1.5, — 5 м; он '
                           'вырастает до 7 м только у УАБ-4.0.',
    'handbookref-uab-2-5': 'Требуемая грузоподъёмность носителя выше массы изделия на 0,5 кг — такой '
                           'же запас у двух младших исполнений серии.',
    'handbookref-uabk-1-5': 'Исполнения «камикадзе» отличаются от линии УАБ подрывником: здесь стоит '
                            'устройство управления боевой частью с электродетонатором, а не механический '
                            'носовой подрывник. Длина поэтому меньше — 154 мм против 330 мм у УАБ-1.5. '
                            'Масса обломков при том же заряде выше — 880 г против 730 г; источник этого '
                            'не поясняет.',
    'handbookref-uabk-2-0': 'Диаметр на слайде не напечатан — только длина 204 мм, поэтому в таблице '
                            'нет строки диаметра. Соответствующее исполнение линии УАБ (УАБ-2.0) имеет '
                            'ту же массу и заряд, но длину 365 мм.',
    'handbookref-uabk-2-5': 'Старшее исполнение серии «камикадзе»: 2,5 кг, длина 254 мм, заряд 490 г. '
                            'Радиус поражения у всех трёх исполнений одинаков — 5 м.',
    'handbookref-fab-8-5': 'Диаметр в источнике не указан: на слайде стоит прочерк «640 мм / -». '
                           'Заряд 6000 г при массе изделия 8,2 кг — самое высокое отношение заряда к '
                           'массе среди фугасных исполнений подборки, и радиус поражения 10 м также '
                           'наибольший.',
}


def build_blocks(rows):
    return [H_SECTION, table(rows)]


def fill(cards, card_id, slide, slide_index, twin, rows, missing):
    card = cards.get(card_id)
    if card is None:
        missing.append(card_id)
        return None
    note = ('Характеристики переписаны со слайда %d %s. Слайд печатает индекс в заголовке таблицы с '
            'суффиксом «-А» — «%s», — тогда как эта карточка несёт индекс без суффикса; на самом '
            'корпусе на фотографии того же слайда читается обозначение без «-А». Отдельного '
            'бессуффиксного исполнения слайд не описывает, поэтому числа отнесены к изделию, а не к '
            'двум разным исполнениям. ' % (slide, DOC, slide_index))
    note += ('То же изделие по этому же слайду описано отдельной карточкой `%s`; каталог держит их как '
             'разные идентификаторы, и объединение в эту партию не входит. ' % twin)
    note += NOTES[card_id]
    card['body'] = insert_before_notes(card['body'], build_blocks(rows) + ['## Примечания', note])
    source_id = 'pptx-v167-%s-slide%d' % (card_id.replace('handbookref-', ''), slide)
    if not any(s.get('id') == source_id for s in card['sources']):
        card['sources'].append({
            'id': source_id,
            'title': 'Предоставленная презентация ' + DOC + ', слайд %d' % slide,
            'url': None,
            'accessedAt': ACCESSED,
        })
    return (card_id, card['title'], len(rows))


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
    for card_id, (slide, slide_index, twin, rows) in SPECS.items():
        item = fill(cards, card_id, slide, slide_index, twin, rows, missing)
        if item:
            changed.append(item)

    print('карточек получило таблицу:', len(changed))
    total = 0
    for card_id, title, rows in changed:
        total += rows
        print('  %-24s %-16s %3d строк' % (card_id, title, rows))
    print('строк таблиц всего:', total)
    if missing:
        raise RuntimeError('Нет в каталоге: ' + ', '.join(missing))
    if len(changed) != 7:
        raise RuntimeError('ожидалось 7 карточек, получено %d' % len(changed))
    untouched = ['handbookref-uab-0-5', 'handbookref-uab-0-75', 'handbookref-rb40-f-01',
                 'handbookref-rb40-f-02', 'handbookref-ptm-u-01']
    for card_id in untouched:
        if card_id in cards and '| Параметр |' in cards[card_id]['body']:
            raise RuntimeError('у %s уже есть таблица' % card_id)
    print('намеренно не тронуто карточек линии:', len(untouched))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'changed': len(changed), 'rows': total, 'shortArticlesLeft': len(short),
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
