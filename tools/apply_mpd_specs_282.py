#!/usr/bin/env python3
"""Fill cards from the owner-supplied «МПД для БЛА» handbook (catalog 282).

The handbook carries comparison tables (МУВ-2…МУВ-4, КЗ-5…КЗ-7) and per-item figures
(РШГ-2: калибр, вес, длина, скорости и дальности; ЗАБ-2,5М: диаметр, длина, масса,
48 элементов по 2,5 кг). Cards whose page in the handbook holds only a figure caption are
left alone — a caption is not a specification.

Values are copied as printed; a missing field stays missing.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 282
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
HEADING = '## Характеристики'
PAGE = 'МПД для БЛА, «Минно-подрывное дело»'

# Each entry was read off the page named below and re-checked against the printed table.
CARDS = {
    'pdf198-school5-zab-2-5m': {
        'page': 118,
        'rows': [('Тип боевой части', 'зажигательная'),
                 ('Диаметр', '325 мм'),
                 ('Длина', '1492 мм'),
                 ('Масса бомбы', '195 кг'),
                 ('Количество элементов', '48 шт.'),
                 ('Масса одного элемента', '2,5 кг'),
                 ('Носитель', 'РБК-250')],
        'prose': ('ЗАБ-2,5М применяется из разовой бомбовой кассеты РБК-250 — тонкостенной '
                  'авиабомбы для боеприпасов малого калибра. Кассеты предназначены для '
                  'поражения огнём железнодорожных составов, открытых складов имущества и ГСМ, '
                  'строений с лёгкими перекрытиями и автомобильной техники.'),
    },
    'pdf198-school5-ptab-2-5ko': {
        'page': 70,
        'rows': [('Тип', 'противотанковая авиабомба, кумулятивного и осколочного действия'),
                 ('Вариант', 'ПТАБ-2,5М — усовершенствованный российский вариант ПТАБ-2,5')],
        'prose': ('ПТАБ-2,5М предназначена для поражения кумулятивным зарядом боевых '
                  'бронированных машин и осколочного поражения членов их экипажа, а также для '
                  'осколочного поражения военнослужащих в открытых укрытиях и в небронированных '
                  'легковых и грузовых автомобилях.'),
    },
    'pdf198-2-14b17f0bbb34': {
        'page': 80,
        'rows': [('Калибр', '72,5 мм'),
                 ('Вес', '4,0 кг'),
                 ('Длина', '770 мм'),
                 ('Начальная скорость гранаты', '144 м/с'),
                 ('Эффективная дальность стрельбы', '250 м'),
                 ('Максимальная дальность стрельбы', '350 м')],
        'prose': ('РШГ-2 (6Г31) предназначена для поражения живой силы на открытой местности, '
                  'в укрытиях полевого типа, зданиях и сооружениях, легкобронированной и '
                  'небронированной техники. Живую силу в окопах и бункерах поражает при разрыве '
                  'на расстоянии 0,5–1,0 м от окопа или амбразуры, в помещениях объёмом до 200 м³.'),
    },
    'ordnance-v27-kz-6': {
        'page': 45,
        # Колонки КЗ-5/КЗ-6/КЗ-7 в источнике сведены в общий ряд и местами не выровнены
        # (у «Тип ВВ» и «Пробиваемая толщина» значений меньше, чем колонок), поэтому взяты
        # только однозначные величины.
        'rows': [('Тип', 'кумулятивный сосредоточенный заряд'),
                 ('Масса', '3,0 кг (4,8 кг)'),
                 ('Масса ВВ', '1,8 кг'),
                 ('Диаметр', '112 мм'),
                 ('Высота без ножек', '292 мм'),
                 ('Средства взрывания', 'ЗТ, ЗТП, ЭДП, ВЗД и другие'),
                 ('Температурный диапазон', '−50…+50 °C')],
        'prose': ('КЗ-6 предназначен для пробивания элементов конструкций, устройства шурфов и '
                  'повреждения боевой и другой техники. В таблице источника он приведён в одном '
                  'ряду с КЗ-5 и КЗ-7; масса ВВ и тип ВВ у соседних вариантов отличаются, а '
                  'строки пробития в источнике сведены без разделения по колонкам, поэтому здесь '
                  'они не приводятся.'),
    },
    'pdf198-7-7b016e016447': {
        'page': 36,
        'rows': [('Тип', 'механический, с временным предохранителем'),
                 ('Масса взрывателя (неснаряжённого)', '43 г'),
                 ('Диаметр корпуса', '12,3 мм'),
                 ('Длина', '86 мм'),
                 ('Усилие выдёргивания Р-образной чеки', '0,5–1 кг'),
                 ('Усилие выдёргивания Т-образной чеки', '1,5–10 кг'),
                 ('Температурный диапазон', '−40…+40 °C'),
                 ('Тип запала', 'МД-5М, МД-2')],
        'prose': ('МУВ-2 — второй в серии МУВ-2…МУВ-4. В таблице источника серия приведена '
                  'целиком: 31 г у базового МУВ, 43 г у МУВ-2 и 32 г у МУВ-4, диаметр корпуса '
                  '12,3 мм у первых трёх и 17 мм у МУВ-4.'),
    },
}


def build_table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


def rebuild(card, spec):
    blocks = [b for b in card['body'].split('\n\n') if b.strip()]
    kept = [b for b in blocks if not b.startswith(HEADING)]
    insert_at = len(kept)
    for index, block in enumerate(kept):
        if block.startswith('## Источник') or block.startswith('## Достоверность'):
            insert_at = index
            break
    kept.insert(insert_at, spec['prose'])
    kept.insert(insert_at + 1, HEADING + '\n\n' + build_table(spec['rows']))
    kept.append(f'Сведения — {PAGE}, страница {spec["page"]}; значения перенесены из таблицы '
                f'источника без пересчёта, отсутствующие поля не заполнялись.')
    return '\n\n'.join(kept) + '\n'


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
    for card_id, spec in CARDS.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        if HEADING in card['body']:
            continue
        card['body'] = rebuild(card, spec)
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
    SHORT_REPORT.write_text(json.dumps({
        'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'),
        'cards': short,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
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
