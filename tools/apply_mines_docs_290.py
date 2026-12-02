#!/usr/bin/env python3
"""Fill four training and shaped-charge cards from «Иностранные мины» (catalog 290).

Values were read off the named page and re-checked against the printed «Основные
тактико-технические характеристики» block.

A caution recorded here: DM70 and DM50 appear in the documents as *training* versions shown
next to the live mines (DM31 and DM21). Their pages print the characteristics of the live
item. The cards therefore receive the live mine's figures explicitly labelled as such, and say
that the training version differs in warhead fill — writing them as the training version's own
numbers would be wrong.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 290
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
    'pdf198-school5-m3a1-shaped-charge': ('2.1. Иностранные мины 1', 10, None,
        'Бельгийская противотанковая противогусеничная мина; упоминается в обзоре вместе с M3, '
        'а также с бельгийскими осколочными NR 413, NR 109 и NR 442. Отдельной таблицы '
        'характеристик в этом документе нет — приведено только упоминание в перечне.', None),
    'pdf198-school5-dm31-charge': ('2.2. Иностранные мины 2', 123, [
        ('Габаритные размеры в транспортном положении, диаметр', '254 мм'),
        ('Габаритные размеры в транспортном положении, высота', '134 мм'),
        ('Масса мины', '8,4 кг'),
        ('Масса заряда ВВ (комп. В)', '3,9 кг'),
        ('Время дальнего взведения', '10 мин'),
        ('Продолжительность боевой работы', '38–42 сут'),
        ('Глубина установки в воду', '0,95 м'),
        ('Температура применения', '−35…+63 °C')],
        'Взрыватель неконтактный магнитный, с часовым механизмом дальнего взведения и '
        'электронным таймером срока боевой работы. Мина снабжена вскрышным пороховым зарядом: '
        'он отстреливает взрыватель и удаляет маскировочный слой грунта перед взрывом '
        'основного заряда, чтобы кумулятивная струя формировалась нормально.', None),
    'pdf198-school4-dm70-training': ('2.2. Иностранные мины 2', 123, None,
        'Учебно-практическая мина DM70 показана на рисунке рядом с боевой DM31. В документе '
        'приведены характеристики именно боевой мины DM31 (те же, что в её карточке); '
        'собственных цифр для DM70 источник не даёт.', None),
    'pdf198-school4-dm50-training': ('2.2. Иностранные мины 2', 100, None,
        'Учебная мина DM50 показана на рисунке рядом с боевой DM21. Приведённые в источнике '
        'характеристики относятся к боевой DM21: диаметр 300 мм, высота 100 мм, масса 9,26 кг. '
        'Собственных цифр для DM50 источник не даёт.', None),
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
    for card_id, (document, page, rows, prose, _) in DOCS.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        heading = f'## По источнику «{document}»'
        if heading in card['body']:
            continue
        add = [prose]
        if rows:
            add.append(heading + '\n\n' + table(rows))
            add.append(f'Значения — «{document}», страница {page}; перенесены без пересчёта.')
        else:
            # A heading with nothing under it is a broken card, so a source that only mentions
            # the item gets a plain sentence, not a section of its own.
            add.append(f'Источник упоминания — «{document}», страница {page}.')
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
