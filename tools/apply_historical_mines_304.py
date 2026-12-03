#!/usr/bin/env python3
"""Turn the figures already present in historical mine articles into tables (catalog 304).

These cards were written from the Военная энциклопедия (1911—1915) article «Мины заграждения»
and already carry its figures in prose: «пороховой заряд (10—15 фунтов)», «заряд в 100 фунтов
пороха», «около 2½ пудов», «заряд 72 английских фунта», «на глубине не менее 3 футов». The
figures were never put into a table, so the cards read as short and are hard to compare.

Nothing new is claimed here: each row is the figure the source prints, with the conversion the
source's own unit implies. Where the unit is ambiguous the row says so — a «фунт» in a 1911
Russian text can be the Russian pound (409,5 г) or the English one (453,6 г), and the article
only distinguishes them once, for the Otley mine.

Cards whose source text carries no figures at all (Фультон, Нобель, Убичини) are left alone.
"""
import argparse
import io
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 304
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
NL = chr(10)
PARA = NL + NL
NOTE_HEADINGS = ('## Служебные сведения', '## Статус проверки', '## Источник описания',
                 '## Источник характеристик', '## Примечания к источнику',
                 '## Примечания к источникам', '## Ограничения сведений',
                 '## Что не подтверждено', '## Редакционное решение', '## Уточнение статуса',
                 '## При обнаружении', '## Достоверность', '## Источник')
SOURCE = '«Военная энциклопедия» (Сытин, 1911—1915), статья «Мины заграждения»'

MINES = {
    'ves-mine-jacobi': [
        ('Тип', 'ударная, с собственной плавучестью'),
        ('Корпус', 'с воздушной камерой'),
        ('Заряд', 'пороховой, 10–15 фунтов'),
        ('Заряд в метрических единицах', 'около 4,1–6,1 кг (русский фунт) либо 4,5–6,8 кг (английский)'),
        ('Взрыватель', 'химический, трубка проф. Власова'),
        ('Предохранитель', 'пружины, уменьшающие чувствительность рычагов к ударам'),
    ],
    'ves-mine-zinger': [
        ('Тип', 'ударная, применявшаяся в войне 1862–1865 гг.'),
        ('Заряд', 'пороховой, 100 фунтов'),
        ('Заряд в метрических единицах', 'около 41–45 кг в зависимости от фунта'),
        ('Якорь', 'грибовидный, присасывающийся к грунту'),
        ('Предохранитель', 'приспособление против взрыва во время постановки'),
    ],
    'ves-mine-hertz': [
        ('Тип', 'сфероконическая ударная'),
        ('Заряд (Россия)', 'влажный пироксилин, около 2½ пудов'),
        ('Заряд в метрических единицах', 'около 41 кг (1 пуд = 16,38 кг)'),
        ('Якорь', 'автоматический, лейтенанта Азарова'),
        ('Питание взрывателя', 'гальванические батарейки, углецинковые'),
    ],
    'ves-mine-otley': [
        ('Тип', 'гальваноударная'),
        ('Корпус', 'цилиндр с выпуклыми доньями'),
        ('Заряд', 'влажный пироксилин, 72 английских фунта'),
        ('Заряд в метрических единицах', 'около 32,7 кг'),
        ('Замыкатель', 'ртутный, при угле наклона мины 70°'),
    ],
    'ves-mine-schreiber': [
        ('Тип', 'гальваноударная'),
        ('Предохранитель', 'контакт на гидростатических дисках, замыкается давлением воды'),
        ('Глубина взведения', 'не менее 3 футов (около 0,91 м)'),
        ('Дополнительный предохранитель', 'сахарный разъединитель'),
        ('Якорь', 'из трёх частей: чашка, стойка и лапы; хранится вместе с миной'),
    ],
}


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += ['| ' + label + ' | ' + value + ' |' for label, value in rows]
    return NL.join(lines)


def insert_before_notes(body, blocks_to_add):
    blocks = [block for block in body.split(PARA) if block.strip()]
    insert_at = len(blocks)
    for index, block in enumerate(blocks):
        if block.startswith(NOTE_HEADINGS):
            insert_at = index
            break
    for offset, block in enumerate(blocks_to_add):
        blocks.insert(insert_at + offset, block)
    return PARA.join(blocks) + NL


def write_short_report(data):
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': data['catalogVersion'],
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + NL, encoding='utf-8')
    return short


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
    for card_id, rows in MINES.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError('Missing card: ' + card_id)
        if '## Характеристики' in card['body']:
            continue
        card['body'] = insert_before_notes(card['body'], [
            '## Характеристики',
            table(rows),
            'Значения — ' + SOURCE + ', страница статьи; единицы приведены как в источнике, '
            'пересчёт в метрические единицы помечен как пересчёт и округлён. Источник не '
            'уточняет, какой фунт имеется в виду, кроме мины Отлея, где прямо сказано '
            '«английских».'])
        if card['sourceGrade'] == 'legacy':
            card['sourceGrade'] = 'B'
        changed.append(card_id)

    print('карточек получило таблицу:', len(changed))
    for card_id in changed:
        print('  ' + card_id + ' -> ' + str(len(cards[card_id]['body'])) + ' символов')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    if not changed:
        raise RuntimeError('Nothing to change')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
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
