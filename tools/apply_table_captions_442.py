#!/usr/bin/env python3
"""Align three table-heading inconsistencies found by the hygiene audit (catalog 442).

1. Four cards carried «## По справочнику «Инженерные боеприпасы иностранных армий»» without the
   qualifier that the other 27 cards of the same book use. The caption under the table in those
   cards names the same book, so the heading is completed to «… (Новосибирск, справочный
   материал)»:
   `pdf198-school4-sd1`, `pdf198-school4-clam-mkiii`, `pdf198-school4-limpet-mkiii`,
   `pdf198-school4-rigid-limpet`.

2. `eng-pmn-2` had the same handbook table twice: «## По памятке «ПМН-2 для школы»» and
   «## По памятке «ПМН-2»» — identical five rows, and the only source is the file «ПМН-2 для
   школы.pdf». The second copy is removed (heading, table and its caption); the first stays.

3. `eng-m16-mine-family` had two headings for the same handbook that after batch 378 read
   «## По справочнику «Противопехотные мины», с. 73, с. 75» (the replacement ran twice over the
   same heading) and «## По справочнику «Противопехотные мины»» (page lost). By
   `build/tmp361/report.json` the first table (103 / 120 мм / 3,57 кг / 575 г) is M16A1, стр. 73,
   and the second (103 / 130 мм / 2,83 кг / 600 г) is M16A2, стр. 75. Headings become
   «… с. 73» and «… с. 75». The numbers are not touched.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 442
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

SHORT = '## По справочнику «Инженерные боеприпасы иностранных армий»'
FULL = '## По справочнику «Инженерные боеприпасы иностранных армий» (Новосибирск, справочный материал)'
SHORT_CARDS = ['pdf198-school4-sd1', 'pdf198-school4-clam-mkiii',
               'pdf198-school4-limpet-mkiii', 'pdf198-school4-rigid-limpet']

PMN2_DUPLICATE = ('## По памятке «ПМН-2»\n\n'
                  '| Параметр | Значение |\n'
                  '| --- | --- |\n'
                  '| Материал корпуса | пластмасса |\n'
                  '| Габаритные размеры | 12 × 5,5 см |\n'
                  '| Масса ВВ | 100 г |\n'
                  '| Окраска корпуса | зелёная или коричневая |\n'
                  '| Усилие срабатывания | 5–25 кг |\n\n'
                  'Значения — «ПМН-2», страница 1, перенесены без пересчёта. Второй набор приведён '
                  'отдельно и не объединён с таблицей выше: если справочная таблица и памятка '
                  'расходятся, оба значения остаются на своих местах.\n\n')

M16_BROKEN = '## По справочнику «Противопехотные мины», с. 73, с. 75'
M16_A1 = '## По справочнику «Противопехотные мины», с. 73'
M16_A2 = '## По справочнику «Противопехотные мины», с. 75'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    for cid in SHORT_CARDS:
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if SHORT not in card['body']:
            raise RuntimeError('%s: заголовок не найден' % cid)
        card['body'] = card['body'].replace(SHORT, FULL, 1)
        card['verifiedAt'] = TODAY
        print('%-32s заголовок дополнен' % cid)

    card = cards.get('eng-pmn-2')
    if card is None:
        raise RuntimeError('нет карточки eng-pmn-2')
    if PMN2_DUPLICATE not in card['body']:
        raise RuntimeError('eng-pmn-2: дублирующий блок не найден')
    card['body'] = card['body'].replace(PMN2_DUPLICATE, '', 1)
    card['verifiedAt'] = TODAY
    print('%-32s дубль «По памятке «ПМН-2»» удалён' % 'eng-pmn-2')

    card = cards.get('eng-m16-mine-family')
    if card is None:
        raise RuntimeError('нет карточки eng-m16-mine-family')
    body = card['body']
    if M16_BROKEN not in body:
        raise RuntimeError('eng-m16-mine-family: не найден заголовок со страницами')
    body = body.replace(M16_BROKEN, M16_A1, 1)
    # второй заголовок без страницы — после первой замены он встречается один раз
    plain = '## По справочнику «Противопехотные мины»\n'
    if body.count(plain) != 1:
        raise RuntimeError('eng-m16-mine-family: второй заголовок не единственный')
    body = body.replace(plain, M16_A2 + '\n', 1)
    card['body'] = body
    card['verifiedAt'] = TODAY
    print('%-32s заголовки: с. 73 (M16A1) и с. 75 (M16A2)' % 'eng-m16-mine-family')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'captionsAligned': 3, 'catalogVersion': VERSION, 'cards': len(data['cards']),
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
