#!/usr/bin/env python3
"""Add the figures from the owner-supplied school memos (catalog 283).

These eight memos carry concrete numbers, and they do not always agree with the reference
tables already in the cards:

    карточка        уже в каталоге            по памятке
    ОГ-7В           1 760 г, ВВ 210 г         1 700 г, ВВ 370 г
    ОЗМ-72          ВВ 500 г                  ВВ 660 г, 2 400 осколков
    ПГ-7ВЛ          2 600 г, ВВ 1 030 г       2 200 г, ВВ 730 г
    ВОГ-25          250 г                     255 г

The catalog already has a convention for exactly this case (see ПФМ-1): differing sets are
kept side by side and never merged into one imaginary specimen. So each card keeps its
existing table and gains a second, separately labelled one that names its memo. Two cards had
no table at all (ПГ-7ВР, ПОБ) and get the ordinary «Характеристики» section.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 283
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350

# cardId -> (memo name, page, rows, prose, conflict note or None)
MEMOS = {
    'eng-tm-62m': ('ТМ-62М для школы', 1,
                   [('Габаритные размеры', '32 × 12,8 см'),
                    ('Масса ВВ', '7–7,5 кг'),
                    ('Окраска корпуса', 'зелёная'),
                    ('Усилие срабатывания', '150–650 кг')],
                   ('Мина фугасная, контактная, в металлическом корпусе. Предназначена для '
                    'выведения из строя гусеничной и колёсной техники: поражение наносится '
                    'разрушением ходовой части при взрыве заряда в момент наезда колеса или '
                    'катка на нажимную крышку взрывателя.'),
                   'Памятка даёт массу ВВ диапазоном 7–7,5 кг; таблица выше — 7,5 кг. '
                   'Значения совместимы, но записаны раздельно, как в источнике.'),
    'eng-m18a1': ('М18A1 Клэймор для школы', 1,
                  [('Материал корпуса', 'полистирол'),
                   ('Габаритные размеры', '21,6 × 8,6 × 3,5 см'),
                   ('Масса ВВ', '680 г'),
                   ('Окраска корпуса', 'оливково-зелёная'),
                   ('Поражающие элементы', '700 стальных шариков диаметром 5,4 мм'),
                   ('Дальность поражения', 'не более 50 м')],
                  ('Мина осколочная направленного поражения. Предназначена для выведения из '
                   'строя личного состава и лёгкой небронированной техники; поражение наносится '
                   'готовыми шариками. Используется в основном в управляемом варианте.'),
                  'Таблица выше оценивала массу ВВ как спорную (682 г и 1,6 lb в одной таблице); '
                  'памятка даёт 680 г. Оба значения оставлены раздельно.'),
    'ordnance-v27-og-7v': ('ОГ-7В для школы', 1,
                           [('Габаритные размеры', '56,9 × 4 см'),
                            ('Масса гранаты', '1 700 г'),
                            ('Масса ВВ', '370 г'),
                            ('Площадь поражения живой силы', '150 м²'),
                            ('Число осколков', 'около 1 000')],
                           ('Выстрел предназначен для подавления живой силы, в том числе в '
                            'бронежилетах, на открытой местности, в укрытиях полевого типа, '
                            'зданиях, а также для поражения небронированной техники. Граната '
                            'взрывается при встрече с препятствием.'),
                           'Памятка: 1 700 г и ВВ 370 г. Таблица выше: 1 760 г и ВВ 210 г — '
                           'наборы различаются и сохранены раздельно.'),
    'eng-ozm-72': ('ОЗМ-72 для школы', 1,
                   [('Габаритные размеры', '17,2 × 10,8 см'),
                    ('Масса ВВ', '660 г'),
                    ('Готовые осколочные элементы', '2 400 шт.'),
                    ('Радиус сплошного поражения', '25 м'),
                    ('Высота подрыва', '90–110 см от поверхности')],
                   ('Мина выпрыгивающая, кругового поражения, в металлическом корпусе. Поражение '
                    'наносится готовыми элементами (шарики или ролики) при взрыве на высоте '
                    '90–110 см после подбрасывания вышибным зарядом, который срабатывает, когда '
                    'человек, зацепившись за проволочную растяжку, выдёргивает боевую чеку.'),
                   'Памятка: ВВ 660 г и 2 400 элементов. Таблица выше приводит ВВ 500 г по '
                   'другой оценке (NEQ). Наборы различаются и сохранены раздельно.'),
    'ordnance-v27-pg-7vl': ('ПГ-7ВЛ для школы', 1,
                            [('Масса гранаты', '2 200 г'),
                             ('Масса ВВ', '730 г'),
                             ('Габариты (как в источнике)', '9,3 × 70 см'),
                             ('Бронепробиваемость, броня', '500 мм'),
                             ('Бронепробиваемость, кирпич', '1,7 м'),
                             ('Бронепробиваемость, железобетон', '1,2 м')],
                            ('Граната кумулятивная, корпус стальной. Предназначена для борьбы с '
                             'танками всех типов, другой бронированной и небронированной техникой, '
                             'подавления огневых точек и живой силы в зданиях из кирпича, '
                             'железобетона и в деревоземляных укрытиях.'),
                            'Памятка: 2 200 г и ВВ 730 г; таблица выше — 2 600 г и ВВ 1 030 г. '
                            'Габариты в памятке напечатаны как «9,3 × 70 см» — вероятно, 93 × 700 мм, '
                            'но значение приведено как в источнике.'),
    'ordnance-v27-vog-25': ('ВОГ-25 для школы', 1,
                            [('Габаритные размеры', '10,3 × 4 см'),
                             ('Масса гранаты', '255 г'),
                             ('Масса ВВ', '48 г'),
                             ('Радиус сплошного поражения осколками', '7 м'),
                             ('Время самоликвидации', '14–19 с')],
                            ('Выстрел осколочного действия, предназначен для поражения живой силы '
                             'и расчётов огневых средств осколками. Граната взрывается при встрече '
                             'с препятствием. Если граната не взорвалась, при попытке поднять её '
                             'или разобрать она может взорваться в руках.'),
                            'Памятка: 255 г; таблица выше — 250 г. Разница в пределах округления, '
                            'но значения оставлены раздельно.'),
}

# Cards that had no specification table at all.
FRESH = {
    'pdf198-2-7696b5ee1458': ('ПГ-7ВР для школы', 1,
                              [('Тип', 'граната кумулятивная, тандемного типа'),
                               ('Габаритные размеры', '10,5 × 130,6 см'),
                               ('Масса гранаты', '3 100 г'),
                               ('Масса ВВ предзаряда', '200 г'),
                               ('Масса ВВ основного заряда', '1 220 г'),
                               ('Бронепробиваемость, броня', '600 мм после динамической защиты'),
                               ('Бронепробиваемость, кирпич', '2,0 м'),
                               ('Бронепробиваемость, железобетон', '1,5 м')],
                              ('Граната предназначена для борьбы с танками всех типов, в том числе '
                               'оснащёнными динамической защитой, другой бронированной и '
                               'небронированной техникой, подавления огневых точек и живой силы в '
                               'зданиях из кирпича, железобетона и в деревоземляных укрытиях. '
                               'Первый заряд подрывает элемент динамической защиты, расчищая место '
                               'для второго; второй срабатывает после замедления в доли секунды и '
                               'пробивает броню кумулятивной струёй.')),
    'pdf198-4-7657025b7ae9': ('ПОБ для школы', 1,
                              [('Тип', 'выпрыгивающая, кругового поражения'),
                               ('Материал корпуса', 'пластик'),
                               ('Габаритные размеры', '17 × 9 см'),
                               ('Масса ВВ', '510 г'),
                               ('Готовые осколочные элементы', '1 632–1 872 шт.'),
                               ('Радиус сплошного поражения', '25 м'),
                               ('Высота подрыва', '40–60 см от поверхности')],
                              ('Поражение наносится готовыми убойными элементами (плоские '
                               'полуготовые) при взрыве мины на высоте 40–60 см после подбрасывания '
                               'вышибным зарядом, который срабатывает, когда человек, зацепившись за '
                               'проволочную растяжку, выдёргивает боевую чеку взрывателя.')),
}


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


def insert_before_notes(body, blocks_to_add):
    blocks = [b for b in body.split('\n\n') if b.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith('## При обнаружении') or block.startswith('## Достоверность') \
                or block.startswith('## Источник'):
            insert_at = index
            break
    for offset, block in enumerate(blocks_to_add):
        blocks.insert(insert_at + offset, block)
    return '\n\n'.join(blocks) + '\n'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed = []
    for card_id, (memo, page, rows, prose, note) in MEMOS.items():
        card = cards[card_id]
        heading = f'## По памятке «{memo}»'
        if heading in card['body']:
            continue
        add = [prose, heading + '\n\n' + table(rows),
               f'Значения — памятка «{memo}», страница {page}, перенесены без пересчёта. '
               + (note or '')]
        card['body'] = insert_before_notes(card['body'], add)
        changed.append(card_id)
    for card_id, (memo, page, rows, prose) in FRESH.items():
        card = cards[card_id]
        if '## Характеристики' in card['body']:
            continue
        add = [prose, '## Характеристики\n\n' + table(rows),
               f'Сведения — памятка «{memo}», страница {page}; значения перенесены из источника '
               f'без пересчёта.']
        card['body'] = insert_before_notes(card['body'], add)
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
        changed.append(card_id)
    if args.check:
        print(json.dumps({'wouldChange': changed}, ensure_ascii=False, indent=2))
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'changed': changed, 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
