#!/usr/bin/env python3
"""Fill the MT-LB track card from an open seller's specification (catalog 423).

`demzref-track-mtlb` — «Трак МТ-ЛБ (ДЕМЗ)» — had no characteristics. The ДЕМЗ catalogue itself is
not in the repository, so its page cannot be read. The track link is a standard MT-LB part, and an
open Russian supplier page lists its geometry: track width 400 mm, pitch 113 mm, 216 links for the
classic six-wheel MT-LB and 244 for the lengthened MT-LBu chassis, rubber-metal joint (РМШ), and
the mass of one run of 122 links about 850–875 kg.

The source is a supplier's page, not a manufacturer document, and the card says so. Only what the
page states is written down: it does not give the mass of one link, so that row is absent. The
other four ДЕМЗ track cards (Bradley, M113, M109L, Krab) stay empty — no open source gives their
link dimensions, and the ДЕМЗ catalogue is not in the repository.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, insert_before_notes, table, write_short_report

VERSION = 423
SQLITE_PIN = (3, 45, 1)
CARD = 'demzref-track-mtlb'
URL = ('https://avtozapchasti-optom.ru/product/'
       'gusenicza-rmsh-mtlb-244-traka-novaya-2s1-34-001-alz-shs')
SOURCE_ID = 'demzref-track-mtlb-source-supplier-2026'

ROWS = [
    ('Тип', 'трак гусеничной ленты, соединение резинометаллическое (РМШ)'),
    ('Ширина трака', '400 мм'),
    ('Шаг гусеницы (трака)', '113 мм'),
    ('Число траков в ленте', '216 — классический шестикатковый МТ-ЛБ (МТ-ЛБв); 244 — '
                             'удлинённое семикатковое шасси МТ-ЛБу и 2С1'),
    ('Масса одной гусеницы (122 трака)', 'около 850—875 кг'),
    ('Тип шарнира', 'резинометаллический; палец фиксируется в резиновых втулках, ресурс по '
                    'источнику в 2—3 раза выше открытого шарнира'),
    ('Грунтозацепы', 'литой трак с развитыми грунтозацепами'),
]

NOTE = ('Значения — страница поставщика запчастей для МТ-ЛБ (артикул 2С1.34.001), открытая '
        'публикация; это не документ изготовителя и не страница каталога ДЕМЗ, которого в '
        'проекте нет. Масса отдельного трака в источнике не приведена, поэтому этой строки нет. '
        'Комплект из 244 траков в источнике отнесён к удлинённому шасси МТ-ЛБу и 2С1.')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    card = cards.get(CARD)
    if card is None:
        raise RuntimeError('нет карточки: ' + CARD)
    if '## Характеристики' in card['body']:
        raise RuntimeError('таблица уже есть')

    card['body'] = insert_before_notes(card['body'],
        ['## Характеристики', table(ROWS), '## Примечания', NOTE])
    card['sources'].append({
        'id': SOURCE_ID,
        'title': 'Поставщик запчастей для МТ-ЛБ — гусеница РМШ 2С1.34.001: ширина трака, шаг, '
                 'число траков',
        'url': URL,
        'accessedAt': '2026-12-16',
    })
    print('%-28s строк: %d' % (CARD, len(ROWS)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': 1, 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'shortArticlesLeft': len(short)}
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
