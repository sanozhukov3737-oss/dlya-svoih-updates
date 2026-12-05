#!/usr/bin/env python3
"""Add a «По справочнику "Противопехотные мины"» block to the existing mine cards (catalog 367).

Second part of the work started in batch 366. The «Противопехотные мины» handbook describes
75 items; 66 of them correspond to cards the catalog already holds. For each such card this batch
adds a separate section, following the pattern already used by the ПРОМ-1 card: the book's own
block is printed apart from the figures the card carried before, and the note says it is not
merged into the table above.

What the section brings:

* **страны применения** — «Применялась в …». Nothing in the catalog had this before for mines.
* **числовые ТТХ книги** — as a table, when the book prints them as a list of «параметр – значение».
  Where the book prints them as a table with items in columns (ПМД-6/6М/7), or keeps them in the
  series section (ПМР, Type 58/59, SB-33, MDH-10, МОН-серия без отдельного блока), only the
  countries go into the card and the note points at the page — inventing a per-item table from a
  column layout would repeat the very mistake batches 366 avoided.

Mapping was done by hand, not by fuzzy title matching: latin and cyrillic indices of the same mine
differ (PMA-3 against ПМА-3, PROM-1 against ПРОМ-1, MON-90 against МОН-90), and several entries
share a short index with a different device (M-57 Корея against ТМ-57, MN-1 Куба, «М 3» США,
P-40 Вьетнам against P-40 Италия). Those were left out rather than guessed:

* **M-57 (Корея)** — the catalog's ТМ-57 is a Soviet mine, not the Korean one;
* **MN-1 (Куба)** — the catalog has Manta / MN-103, a different line;
* **P-40** — the book describes two different mines under this index (Вьетнам и Италия), while the
  catalog has one card; adding either set would move data between items;
* **М 3 (США), MD-82B, GORAZDE, M/966-B T1, FFV 013, SHRAPNEL №1** — no card in the catalog;
* **NR 409, PRB M35, P-4-B, P-S-1, «Model 123», АРМ-2** — already done in batch 366.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, NOTE_HEADINGS, table, write_short_report

VERSION = 367
SQLITE_PIN = (3, 45, 1)
DOC = '«Противопехотные мины» (справочное пособие)'
H = '## По справочнику «Противопехотные мины»'

# имя изделия в книге -> [(card_id, пометка)]
PAIRS = {
    'ПМД-6, ПМД-6М, ПМД-7  (СССР)': [
        ('ref-v8-pmd-6', 'В книге три мины серии ПМД сведены в одну таблицу со столбцами; '
                         'карточке соответствует столбец ПМД-6.'),
        ('ref-v8-pmd-6m', 'В книге три мины серии ПМД сведены в одну таблицу со столбцами; '
                          'карточке соответствует столбец ПМД-6М.'),
    ],
    'PP–Mi-D (Чехословакия)': [('mine-audit-v25-cs-pp-mi-d', '')],
    'РМА-1А (Югославия)': [('eng-pma-1a', 'В книге индекс напечатан как «РМА-1А», в каталоге '
                                          'карточка называется ПМА-1А (PMA-1A).')],
    'ПМН (СССР)': [('ref-v8-pmn-4', 'Книга описывает ПМН в отдельном разделе; карточка заведена '
                                    'на ПМН-4, поэтому числа книги сюда не переносились.')],
    'ПМН-2 (СССР, Россия)': [('eng-pmn-2', '')],
    'PMA-3 (Югославия)': [('eng-pma-3', '')],
    'PPM-2 (Германия)': [('eng-ppm-2-dd', '')],
    'VS-MK2 (Италия)': [('eng-vs-mk2-family', '')],
    'VS-50 (Италия)': [('nato-mines-2024-it-vs50', '')],
    'TS-50 (Италия)': [('eng-ts-50', '')],
    'MAI-75 (Румыния)': [('eng-mai-75', '')],
    'SB-33 (Италия)': [('eng-sb-33-family', '')],
    'DM-11 (Германия)': [('eng-li-11-truppmina-10',
                          'Числа книги относятся к немецкому исполнению DM-11.')],
    'FMK-1 (Аргентина)': [('ref-v8-ar-fmk1', '')],
    'PMA-2 (Югославия)': [('eng-pma-2', '')],
    'M14 (США)': [('eng-m14-ap-mine', '')],
    'MN-79 (Вьетнам)': [('ref-v9-vn-mn79', '')],
    'P4 Mk1 (Пакистан)': [('eng-p4-mk1-pk', '')],
    'MI AP DV 59 (Франция)': [('eng-mi-ap-dv-59', '')],
    'TYPE 72 (AP) (Китай)': [('eng-type-72-ap-family', '')],
    'VAR 40 (Италия)': [('eng-var-40-var-100-family',
                         'Числа книги относятся к исполнению VAR 40.')],
    'R2M1, R2M2, R2M2 Variant (ЮАР)': [('ref-v8-za-r2m1',
                                        'Книга даёт общий раздел на серию R2; карточка заведена '
                                        'на R2M1.')],
    'ZAP No 1, ZAP No 2 (Зимбабве)': [
        ('ref-v8-zw-zap1', 'Книга описывает ZAP No 1 и ZAP No 2 вместе.'),
        ('ref-v8-zw-zap2', 'Книга описывает ZAP No 1 и ZAP No 2 вместе.'),
    ],
    'ПOMЗ-2, ПOMЗ-2M (СССР)': [
        ('ref-v8-pomz-2', 'Книга даёт общий раздел на ПОМЗ-2 и ПОМЗ-2М.'),
        ('ref-v8-pomz-2m', 'Книга даёт общий раздел на ПОМЗ-2 и ПОМЗ-2М.'),
    ],
    'PMR-1': [('pdf198-school4-pmr1-yu', '')],
    'PMR-2': [('mine-audit-v25-yu-pmr-2', '')],
    'PMR-2А (Югославия)': [('pdf198-school4-pmr2a-yu', '')],
    'PMR-3 (Югославия)': [('mine-audit-v25-yu-pmr-3', '')],
    'PMR-4 (Югославия)': [('mine-audit-v25-yu-pmr-4', '')],
    'PPMP-2 (Югославия)': [('pdf198-school4-ppmp2-yu', '')],
    'MBV-78A2 (Вьетнам)': [('ref-v9-vn-mbv78a1-a2', '')],
    'NOMZ-2B (Вьетнам)': [('ref-v9-vn-nomz2b', '')],
    'NR-413 (Бельгия)': [('eng-nr-413', '')],
    'Осколочная заградительная мина ОЗМ-72 (СССР, Россия)': [('eng-ozm-72', '')],
    'DM-31 (Германия)': [('eng-pdf-v7-007', '')],
    'M16A1 (США)': [('eng-m16-mine-family',
                     'Книга описывает M16A1 и M16A2 отдельными разделами с разными числами; '
                     'карточка заведена на семейство, поэтому набор приведён один раз.')],
    'M16A2 (США)': [('eng-m16-mine-family',
                     'Второй набор книги — для M16A2: 100 × 110 мм, 2,5 кг, ВВ 170 г (гексоген), '
                     '1200 шариков 6 мм, радиус 20 м, подрыв 0,5—1,5 м.')],
    'PP Mi-Sr (Чехословакия)': [('mine-audit-v25-cs-pp-mi-sr', '')],
    'TYPE 69 (Китай)': [('ref-v9-cn-type69-ap', '')],
    'V-69 (Италия)': [('eng-valmara-family', 'Числа книги относятся к исполнению V-69.')],
    'PROM-1 (Югославия)': [('eng-prom-1', '')],
    'М2А4 (США)': [('mine-audit-v25-us-m2a4', '')],
    'PSM-1 (Болгария)': [('eng-psm-1-bg', '')],
    'МОН-50 (СССР, Россия)': [('eng-mon-50', '')],
    'M18A1 (США)': [('eng-m18a1', '')],
    'MRUD (Югославия)': [('eng-mrud', '')],
    'MINI MS-803 (ЮАР)': [('ref-v8-za-mini-ms803', '')],
    'MON-90 (СССР, Россия)': [('ref-v8-mon-90', '')],
    'МОН-100 (СССР, Россия)': [('ref-v8-mon-100', '')],
    'МОН-200 (СССР, Россия)': [('ref-v8-mon-200', '')],
    'MDH-10 (Вьетнам)': [('ref-v9-vn-mdh10', '')],
    'ZAPS (Зимбабве)': [('ref-v8-zw-zaps', '')],
    'Type 58 (Китай)': [('eng-type-58-ap', '')],
    'GYATA-64 (Венгрия)': [('eng-pdf-v7-128', '')],
    'TYPE 59 (Китай)': [('ref-v8-cn-type59-ap', '')],
    'SHRAPNEL No 2 (ЮАР)': [('ref-v8-za-shrapnel-no2', '')],
    'Type 66 (Китай)': [('ref-v8-cn-type66', '')],
}


PMD_ROWS = {
    'ref-v8-pmd-6': [
        ('Высота мины, мм', '65'), ('Ширина мины, мм', '85'), ('Длина мины, мм', '198'),
        ('Масса мины, г', '400'), ('Масса ВВ (тротил), г', '200'),
        ('Применялась в', 'Афганистан, Ангола, Камбоджа, Эритрея, Эфиопия, Ирак, Мозамбик, '
                          'Намибия, Никарагуа, Руанда, Сомали'),
    ],
    'ref-v8-pmd-6m': [
        ('Высота мины, мм', '67'), ('Ширина мины, мм', '89'), ('Длина мины, мм', '190'),
        ('Масса мины, г', '400'), ('Масса ВВ (тротил), г', '200'),
        ('Применялась в', 'Афганистан, Ангола, Камбоджа, Эритрея, Эфиопия, Ирак, Мозамбик, '
                          'Намибия, Никарагуа, Руанда, Сомали'),
    ],
}


def build_block(entry, extra, card_id=None):
    page = entry['page']
    rows = entry['rows']
    applied = entry['applied']
    if card_id in PMD_ROWS:
        rows = PMD_ROWS[card_id]
        applied = None
    blocks = []
    if rows:
        table_rows = list(rows)
        if applied:
            table_rows.append(('Применялась в', applied))
        blocks.append(H + NL + NL + table(table_rows))
    else:
        lines = []
        if applied:
            lines.append('По источнику мина применялась в: %s.' % applied)
        lines.append('Числовые ТТХ в источнике даны таблицей со столбцами или в разделе серии, '
                     'поэтому отдельной таблицей здесь не повторяются — см. с. %d.' % page)
        blocks.append(H + NL + NL + NL.join(lines))
    note = 'Раздел добавлен из %s, с. %d. ' % (DOC, page)
    if rows:
        note += ('Набор книги приведён отдельно и не объединён с таблицей выше: значения '
                 'перенесены без пересчёта и не сверялись с прежними строками, потому что '
                 'источники описывают разные редакции данных. ')
    if extra:
        note += extra + ' '
    note += 'Тактические рекомендации и порядок обезвреживания в карточку не переносились.'
    return blocks, note


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    report = json.load(open('build/tmp361/report.json', encoding='utf-8'))

    missing_source = [n for n in PAIRS if n not in report]
    if missing_source:
        raise RuntimeError('нет данных книги для: ' + ', '.join(missing_source))
    missing_cards = [cid for lst in PAIRS.values() for cid, _ in lst if cid not in cards]
    if missing_cards:
        raise RuntimeError('нет карточек: ' + ', '.join(sorted(set(missing_cards))))
    done = [cid for lst in PAIRS.values() for cid, _ in lst
            if H in cards[cid]['body']]
    if done:
        raise RuntimeError('раздел уже есть в: ' + ', '.join(done))

    total = 0
    for name, lst in PAIRS.items():
        entry = report[name]
        for cid, extra in lst:
            blocks, note = build_block(entry, extra, cid)
            body = cards[cid]['body']
            card_blocks = [b for b in body.split(NL + NL) if b.strip()]
            at = len(card_blocks)
            for i, b in enumerate(card_blocks):
                if b.startswith('## Примечания'):
                    at = i
                    break
            else:
                for i, b in enumerate(card_blocks):
                    if b.startswith(NOTE_HEADINGS):
                        at = i
                        break
            if at < len(card_blocks) and card_blocks[at].startswith('## Примечания'):
                card_blocks[at] = card_blocks[at] + NL + NL + note
                for off, b in enumerate(blocks):
                    card_blocks.insert(at + off, b)
            else:
                for off, b in enumerate(blocks + ['## Примечания' + NL + NL + note]):
                    card_blocks.insert(at + off, b)
            cards[cid]['body'] = (NL + NL).join(card_blocks) + NL
            sid = cid + '-pp-miny'
            if not any(s['id'] == sid for s in cards[cid]['sources']):
                cards[cid]['sources'].append({
                    'id': sid, 'title': DOC + ', с. %d' % entry['page'],
                    'url': None, 'accessedAt': '2026-12-06'})
            total += 1
    print('обогащено карточек:', total)
    print('изделий книги использовано:', len(PAIRS))
    print('пропущено намеренно: M-57 (Корея), MN-1 (Куба), P-40 (два изделия), М 3 (США), '
          'MD-82B, GORAZDE, M/966-B T1, FFV 013, SHRAPNEL №1, Серия PMR (общий раздел)')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'enriched': total, 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'cards': len(data['cards'])}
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
