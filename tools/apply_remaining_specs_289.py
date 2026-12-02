#!/usr/bin/env python3
"""Fill the remaining short cards from the owner-supplied references (catalog 289).

Values were read off the named page of each document and re-checked against the printed text:

  книга ВВ_ СВ ин.армий — M186, M37, DM904, MK138, ЭН, M3, DM51, DM19
  Информационно-справочный материал 2025 — ВРМ, УМП, ЭН
  Авиабоеприпасы — КАБ-500С-Э, Б-13Л1, АО-2,5РТМ

Nothing is inferred: if a document lists only part of a specification, only those rows are
written. WHERE a card already has a table, the new set goes into its own block.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 289
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350

NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')

# cardId -> (document, page, rows, prose or None)
DOCS = {
    'pdf198-4-ff81d9300b3f': ('Информационно-справочный материал 2025', 26, [
        ('Тип', 'механический'),
        ('Диаметр корпуса', '42 мм'),
        ('Длина', '154 мм'),
        ('Масса', '0,54 кг'),
        ('Масса ВВ', '27 г'),
        ('Время дальнего взведения', '10–40 мин'),
        ('Усилие срабатывания', '0,6–0,9 кгс')],
        'Взрыватель ВРМ предназначен для инициирования взрыва заряда противодесантной речной '
        'мины ЯРМ при воздействии плавсредства. Состоит из корпуса, втулки, ударника, боевой '
        'пружины, колпачка, тяги, двух шариков, головки с опорной шайбой, сахарного '
        'предохранителя и крышки.'),
    'pdf198-4-655e9aabb243': ('Информационно-справочный материал 2025', 60, [
        ('Тип', 'неконтактный, магнитный'),
        ('Диаметр', '145 мм'),
        ('Длина', '92 мм'),
        ('Масса', '1,35 кг'),
        ('Масса ВВ', '10 г (тетрил)')],
        'Взрыватель входит в состав комплекта управляемого противотанкового минного поля '
        'УМПН-68. Состоит из корпуса, магнитного датчика с электронной схемой и управляемого '
        'предохранительно-детонирующего устройства: при включении пульта через проводную сеть '
        'и грунт заряжаются конденсаторы, и взрыватель переходит в боевое состояние.'),
    'pdf198-school5-m186-charge': ('книга ВВ_ СВ ин.армий', 17, [
        ('Тип', 'катушечный подрывной заряд'),
        ('ВВ', 'Flex-X, эластичное на основе пентрита или гексогена'),
        ('Тротиловый эквивалент', '1,14'),
        ('Длина ленты', '15,24 м (50 футов)'),
        ('Масса на фут ленты', 'около 226,8 г'),
        ('Масса заряда на катушке', '11,34 кг (25 фунтов)')],
        'Идентичен блочному заряду M118, кроме того что здесь листовая взрывчатка Flex-X '
        'представляет собой одну ленту, намотанную на пластмассовой катушке. Запальных гнёзд '
        'заряд не имеет, поэтому подрывание его как единого заряда затруднено: лента обычно '
        'отматывается, отрезается и используется нужной длины.'),
    'pdf198-school5-m37-charge': ('книга ВВ_ СВ ин.армий', 27, [
        ('Тип', 'комплектный подрывной заряд'),
        ('Маркировка на сумке', 'CHARGE ASSEMBLY, DEMOLITION M37'),
        ('Складской номер', 'NSN 8140-00-089-8614, общий для M183 и M37'),
        ('Комплектов в ящике', '2 шт.'),
        ('Вес брутто ящика', '25,86 кг')],
        'Комплект используется прежде всего для уничтожения препятствий или сооружений, когда '
        'требуются большие подрывные заряды; эффективен против препятствий типа '
        'противотанковых надолб.'),
    'pdf198-school5-dm904-charge': ('книга ВВ_ СВ ин.армий', 99, [
        ('Тип', '3-килограммовый подрывной заряд'),
        ('Длина', '22,2 см'),
        ('Ширина', '19,2 см'),
        ('Толщина', '5,5 см'),
        ('Общая масса', '3,6 кг'),
        ('Масса коробки с крышкой', '0,6 кг'),
        ('Масса заряда', '3 кг')],
        'Предназначен для самозатопления небольших кораблей и катеров и для выведения из строя '
        'механизмов более крупных кораблей при угрозе захвата. Представляет собой алюминиевую '
        'коробку DM1 с крышкой, в которую уложены три 1-килограммовых заряда DM31; в крышке '
        'два отверстия диаметром 22 мм.'),
    'pdf198-school5-mk138-charge': ('книга ВВ_ СВ ин.армий', 152, [
        ('Тип', 'ранцевый заряд, комплект'),
        ('Материал сумки', 'брезент'),
        ('Общая масса комплекта', '12,5 кг'),
        ('Масса основного заряда (C4)', '9,0 кг'),
        ('Количество зарядов MK35 MOD1', '10'),
        ('Масса ВВ одного заряда MK-35', '900 г'),
        ('Тротиловый эквивалент', '1,34')],
        'Предназначен для общих взрывных работ, прежде всего для подводного взрывания. '
        'Представляет собой брезентовую сумку с десятью 900-граммовыми брикетами пластичной '
        'взрывчатки C4 (MK 35 MOD 1).'),
    'pdf198-4-fe54c2c03bd1': ('Информационно-справочный материал 2025', 23, [
        ('Тип', 'механический с металлоэлементом'),
        ('Диаметр корпуса', '32 мм'),
        ('Длина', '182 мм'),
        ('Масса', '75 г'),
        ('Время дальнего взведения', 'от 14 мин до 4 ч')],
        'Взрыватель неизвлекаемости ЭН предназначен для установки прилипающих мин БПМ и УПМ в '
        'неизвлекаемое положение: обеспечивает взрыв мины при попытке снять её с места '
        'установки. Состоит из корпуса, резьбовой втулки, ударного механизма и запала МД-5М; '
        'в корпусе есть вырезы, в которые при установке входит раздвоенный конец штока.'),
    'pdf198-school5-lgb-250': ('Авиабоеприпасы', 16, [
        ('Масса', '300,0 кг'),
        ('Масса БЧ / снаряжения', '250,0 / 100,0 кг'),
        ('Длина', '2750 мм'),
        ('Диаметр корпуса', '300 мм'),
        ('Взрыватель', 'контактный с тремя видами замедления'),
        ('Наведение', 'лазерная полуактивная ГСН флюгерного типа')],
        'Оснащена осколочно-фугасной боевой частью и лазерной полуактивной головкой '
        'самонаведения флюгерного типа.'),
    'pdf198-school5-s-5kpb': ('Авиабоеприпасы', 51, [
        ('Калибр', '57 мм'),
        ('Снаряжение', 'окфол, гекфол'),
        ('Взрыватель', 'В-5КП')],
        '57-мм НАРС с кумулятивно-осколочной боевой частью. Масса, масса БЧ, масса снаряжения '
        'и длина ракеты в источнике не заполнены, поэтому в таблице их нет.'),
    'pdf198-school5-m3-charge': ('книга ВВ_ СВ ин.армий', 12, [
        ('Тип', 'блочный подрывной заряд'),
        ('ВВ', 'Композиция C2 или C3'),
        ('Тротиловый коэффициент', '1,2'),
        ('Масса заряда', '1,021 кг (2,25 фунта)')],
        'Изготавливается из пластичной взрывчатки Композиция C2 или C3 — несколько более слабых '
        'аналогов Композиции C4, отличающихся составом пластификаторов. Завёрнут в лощёную '
        'бумагу оливково-серого цвета. Запального гнезда не имеет: оно делается по месту.'),
    'pdf198-school5-no14-mk1-hayrick': ('книга ВВ_ СВ ин.армий', 156, [
        ('Тип', 'кумулятивный удлинённый заряд'),
        ('Материал корпуса', 'сталь'),
        ('Общая масса', '9,3 кг (20,5 фунтов)'),
        ('Масса основного заряда', '5,1 кг (смесь гексогена и тротила)'),
        ('Тротиловый эквивалент', '1,3'),
        ('Длина', '25,2 см'),
        ('Высота', '25,0 см'),
        ('Ширина', '13,3 см'),
        ('Маркировка', 'CHARGE DEMOLITION No 14, 11 lb Mk1 Hayrick')],
        'Предназначен в первую очередь для перебивания силовых элементов металлических мостов '
        '(балок и раскосов мостовых ферм). Конструктивно это ящик из тонколистовой стали; снизу '
        'приварен лист толщиной 4,7 мм, перегнутый вдоль под углом 55 градусов и образующий '
        'облицовку линейной кумулятивной выемки.'),
}


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += [f'| {label} | {value} |' for label, value in rows]
    return '\n'.join(lines)


def insert_before_notes(body, blocks_to_add):
    blocks = [b for b in body.split('\n\n') if b.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(NOTE_HEADINGS):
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
    for card_id, (document, page, rows, prose) in DOCS.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        heading = f'## По источнику «{document}»'
        if heading in card['body']:
            continue
        add = [prose, heading + '\n\n' + table(rows),
               f'Значения — «{document}», страница {page}; перенесены без пересчёта, '
               f'недостающие в источнике поля не заполнялись.']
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
    report = {'changed': len(changed), 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION}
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
