#!/usr/bin/env python3
"""Pilot batch: fill drone cards from «Справочник по БПЛА Украины» (catalog 292).

The source is a page-per-drone reference. Most pages are prose, not tables, but the figures sit
next to a «ТТХ» label or as bullet lines («Длина 10 м», «Скорость до 400 км/ч»).

This pilot covers a handful of cards so the owner can judge the result before the same treatment
is applied to hundreds. Dry run by default.
"""
import argparse
import json
import re
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 292
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')
SOURCE = '«Справочник по БПЛА Украины», май 2026'

# cardId -> (page, [rows], prose). Values read off the named page and re-checked in the text.
DRONES = {
    'pdf198-8-a48af9689b76': (115, [
        ('Тип', 'разведывательный БПЛА самолётной схемы'),
        ('Дальность передачи данных', 'до 25 км от центра управления'),
        ('Продолжительность полёта', 'до 3,5 ч'),
        ('Размах крыла', 'более 3 м'),
        ('Управление', 'ручное и автоматическое, включая автоматический взлёт и посадку'),
        ('Полезная нагрузка', 'гиростабилизированная камера и тепловизор')],
        'Sparrow-LE предназначен для воздушной разведки по защищённому цифровому каналу '
        'передачи данных. Планер классической формы с V-образным хвостовым оперением даёт '
        'высокую продолжительность полёта и экономию энергии. Камера и тепловизор управляются '
        'по двум осям и по фокусу; аппарат может оснащаться фотокамерами, ретрансляторами, '
        'дозиметрами и другими датчиками.'),
    'pdf198-8-b049b14f63b1': (654, [
        ('Тип', 'многоцелевой квадрокоптер'),
        ('Производитель', 'Aeryon Labs, Канада'),
        ('Год начала производства', '2013'),
        ('Архитектура', 'открытая, полезная нагрузка заменяется модулями')],
        'Многофункциональный разведывательный беспилотник с открытой архитектурой полезной '
        'нагрузки: модули не требуют адаптации к основным системам управления. Комплектуется '
        'камерами и навигационными устройствами с режимом картографирования AutoGrid. Умеет '
        'отслеживать сигналы сотовых сетей и принимать спутниковый сигнал. Постоянно '
        'установленная камера EO/IR Mk-II видит объекты ночью; дополнительно выбирается одна '
        'из четырёх камер с инфракрасным и дневным обнаружением.'),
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
    for card_id, (page, rows, prose) in DRONES.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        if '## Характеристики' in card['body']:
            continue
        add = [prose, '## Характеристики\n\n' + table(rows),
               f'Сведения — {SOURCE}, страница {page}; значения перенесены из источника без '
               f'пересчёта, отсутствующие в нём поля не заполнялись.']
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
