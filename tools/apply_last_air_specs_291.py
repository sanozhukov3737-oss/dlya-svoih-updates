#!/usr/bin/env python3
"""Fill the last air-munition cards that «Авиабоеприпасы» does contain (catalog 291).

Two of the eight remaining cards do have figures in the document, on pages that the earlier
block parser skipped because their tables mix several parameters on one line:

  КАБ-500С-Э — page 26: масса 500 кг, БЧ/снаряжение 300 кг, длина 3000 мм, диаметр 350–400 мм,
               спутниковое наведение ГЛОНАСС/NAVSTAR, фугасно-бетонобойная БЧ;
  АО-2,5РТМ   — page 34: кассета РБК-500 несёт 126 элементов РТМ (против 108 у РТ) по 2,8 кг,
               ТГ-40, ⌀90 мм, длина 150 мм, взрыватель И-352В.

Б-13Л1 is only listed in the table of contents; no page describes it, so it stays short.
МОА и ВОФБЧ в доступных документах отсутствуют.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 291
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')

DOCS = {
    'pdf198-school5-kab-500s-e': (26, [
        ('Масса', '500,0 кг'),
        ('Масса БЧ / снаряжения', '300,0 кг'),
        ('Длина', '3000 мм'),
        ('Диаметр корпуса', '350–400 мм'),
        ('Наведение', 'спутниковая навигационная система ГЛОНАСС / NAVSTAR'),
        ('Боевая часть', 'фугасно-бетонобойная')],
        'Корректируемая авиабомба со спутниковым наведением. Оснащена аппаратурой наведения от '
        'спутниковой навигационной системы ГЛОНАСС/NAVSTAR и фугасно-бетонобойной боевой частью. '
        'Взрыватель и снаряжение в таблице источника не заполнены.'),
    'pdf198-school5-ao-2-5rtm': (34, [
        ('Тип', 'осколочный боевой элемент кассеты'),
        ('Масса элемента', '2,8 кг'),
        ('Диаметр элемента', '90 мм'),
        ('Длина элемента', '150 мм'),
        ('Снаряжение', 'ТГ-40'),
        ('Взрыватель элемента', 'И-352В'),
        ('Кассета', 'РБК-500, масса 504,0 кг, ⌀450 мм, длина 2500 мм'),
        ('Элементов в кассете', '126 (РТМ); для сравнения 108 у АО-2,5РТ'),
        ('Масса боевой части кассеты', '270,0 кг'),
        ('Взрыватель кассеты', 'АТК-ЭБ, ТМ-24Б')],
        'АО-2,5РТМ применяется из разовой бомбовой кассеты РБК-500. От варианта АО-2,5РТ '
        'отличается не габаритами и не снаряжением, а их числом: в кассету помещается 126 '
        'элементов против 108.'),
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
    for card_id, (page, rows, prose) in DOCS.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        if '## Характеристики' in card['body']:
            continue
        add = [prose, '## Характеристики\n\n' + table(rows),
               f'Сведения — «Авиабоеприпасы», страница {page}; значения перенесены из источника '
               f'без пересчёта, незаполненные поля не дополнялись.']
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
