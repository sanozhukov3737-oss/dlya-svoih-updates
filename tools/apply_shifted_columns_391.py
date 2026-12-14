#!/usr/bin/env python3
"""Repair three cards where a two-block book page was flattened into one table (catalog 391).

Found while checking whether a card's table repeats a parameter. Three cards built from
«Авиабоеприпасы..pdf» carried the same defect, and it is not cosmetic: **a description sat in a
millimetre field, and the real length was lost.**

The book prints each page as several blocks, one per model, with a heading line before each block:

```
80-мм НАРС для постановки радиопомех С-8ПМ
Масса, кг          12,3
Масса БЧ, кг       4,5
Длина ракеты/БЧ, мм 1632
80-мм НАРС с кумулятивно-осколочной боевой частью С-8КО
Масса, кг          11,3
...
```

The transcription flattened all blocks into a single two-column table, so the heading lines landed
in the value column, right after «Длина ракеты/БЧ, мм». The card ended up telling the reader that the
length of С-8ПМ is «80-мм НАРС с кумулятивно-осколочной боевой частью С-8КО», and none of the three
real lengths (1632, 1570, 1700 мм) appeared anywhere.

## Repaired

| Карточка | Что восстановлено |
| --- | --- |
| `pdf198-school5-s-8pm` С-8ПМ | три модели с собственными строками: С-8ПМ (1632 мм, 12,3 кг, 2,0 кг, диполи, АВР-5), С-8КО (1570 мм, 11,3 кг, 0,9 кг, гекфол, В-5КП1), С-8ДМ (1700 мм, 11,6 кг, 2,15 кг, ГАИ-15-30, В-8/У-403) |
| `pdf198-school5-s-13` С-13 | С-13 (2898 мм, 69 кг, 33 кг, 7 кг, снаряжение и взрыватель в источнике не напечатаны), С-13ОФ (2898 мм, те же массы), С-13Т (3100 мм, 75 кг, 37 кг, 1,9—2,4 кг, «смесь») |
| `pdf198-school5-fab-250m62` ФАБ-250М62 | собственные строки ФАБ-250М62 (1795 мм, 268 кг, 97 кг, диаметр 325 мм, взрыватель и снаряжение в источнике не напечатаны) и ОФАБ-250ШН (1966 мм, 268 кг, 93 кг, ТГАФ-5М, АВУ-529, диаметр 325 мм) |

Each card keeps its own main «## Характеристики» table untouched; the repaired block is the section
«По источнику «Авиабоеприпасы»», which now carries one table per model instead of a flattened list.

Where the book prints a field as empty, the card says so («в источнике не напечатано») rather than
inventing a value or dropping the row.

## Сторож

`tools/test_card_structure.py` gains a check that no row of a numeric parameter carries a description
instead of a number — the exact shape of this defect.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 391
SQLITE_PIN = (3, 45, 1)
SECTION = '## По источнику «Авиабоеприпасы»'

REPAIRS = {
    'pdf198-school5-s-8pm': [
        ('С-8ПМ — 80-мм НАРС для постановки радиопомех', [
            ('Масса, кг', '12,3'),
            ('Снаряжение', 'диполи'),
            ('Масса БЧ, кг', '4,5'),
            ('Взрыватель', 'АВР-5'),
            ('Масса снаряжения, кг', '2,0'),
            ('Длина ракеты/БЧ, мм', '1632'),
        ]),
        ('С-8КО — 80-мм НАРС с кумулятивно-осколочной боевой частью', [
            ('Масса, кг', '11,3'),
            ('Снаряжение', 'гекфол'),
            ('Масса БЧ, кг', '3,6'),
            ('Взрыватель', 'В-5КП1'),
            ('Масса снаряжения, кг', '0,9'),
            ('Длина ракеты/БЧ, мм', '1570'),
        ]),
        ('С-8ДМ — 80-мм НАРС с объёмно-детонирующей боевой частью', [
            ('Масса, кг', '11,6'),
            ('Снаряжение', 'ГАИ-15-30'),
            ('Масса БЧ, кг', '3,8'),
            ('Взрыватель', 'В-8, У-403'),
            ('Масса снаряжения, кг', '2,15'),
            ('Длина ракеты/БЧ, мм', '1700'),
        ]),
    ],
    'pdf198-school5-s-13': [
        ('С-13 — 122-мм НАРС с проникающей боевой частью', [
            ('Масса, кг', '69,0'),
            ('Снаряжение', 'в источнике не напечатано'),
            ('Масса БЧ, кг', '33,0'),
            ('Взрыватель', 'в источнике не напечатан'),
            ('Масса снаряжения, кг', '7,0'),
            ('Длина ракеты/БЧ, мм', '2898'),
        ]),
        ('С-13ОФ — 122-мм НАРС с осколочно-фугасной боевой частью', [
            ('Масса, кг', '69,0'),
            ('Снаряжение', 'в источнике не напечатано'),
            ('Масса БЧ, кг', '33,0'),
            ('Взрыватель', 'в источнике не напечатан'),
            ('Масса снаряжения, кг', '7,0'),
            ('Длина ракеты/БЧ, мм', '2898'),
        ]),
        ('С-13Т — 122-мм НАРС с объёмно-детонирующей боевой частью', [
            ('Масса, кг', '75,0'),
            ('Снаряжение', 'смесь'),
            ('Масса БЧ, кг', '37,0'),
            ('Взрыватель', 'в источнике не напечатан'),
            ('Масса снаряжения, кг', '1,9—2,4'),
            ('Длина ракеты/БЧ, мм', '3100'),
        ]),
    ],
    'pdf198-school5-fab-250m62': [
        ('ФАБ-250М62 — фугасная авиабомба', [
            ('Масса, кг', '268,0'),
            ('Взрыватель', 'в источнике не напечатан'),
            ('Масса снаряжения, кг', '97,0'),
            ('Длина, мм', '1795'),
            ('Снаряжение', 'в источнике не напечатано'),
            ('Диаметр корпуса, мм', '325'),
        ]),
        ('ОФАБ-250ШН — осколочно-фугасная авиабомба', [
            ('Масса, кг', '268,0'),
            ('Взрыватель', 'АВУ-529; виды действия: мгновенное, с малым замедлением 1,6—2,6 с, '
                           'со штурмовым замедлением 20—32 с'),
            ('Масса снаряжения, кг', '93,0'),
            ('Длина, мм', '1966'),
            ('Снаряжение', 'ТГАФ-5М'),
            ('Диаметр корпуса, мм', '325'),
        ]),
    ],
}

NOTE = ('Значения — «Авиабоеприпасы..pdf», страница %d; перенесены без пересчёта. Книга печатает '
        'на этой странице несколько блоков, по одному на модель, и каждый со своим заголовком — '
        'поэтому здесь отдельная таблица на модель. Раньше блоки были сведены в один список, из-за '
        'чего заголовки моделей попали в поле «Длина» и настоящие длины в карточке отсутствовали.')

PAGES = {'pdf198-school5-s-8pm': 53, 'pdf198-school5-s-13': 55,
         'pdf198-school5-fab-250m62': 13}


def table(rows):
    lines = ['| Параметр | Значение |', '| --- | --- |']
    lines += ['| %s | %s |' % (key, value) for key, value in rows]
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}
    for cid in REPAIRS:
        if cid not in cards:
            raise RuntimeError('нет карточки: ' + cid)
        if 'НАРС с кумулятивно-осколочной боевой частью С-8КО' in cards[cid]['body'] \
                and cid != 'pdf198-school5-s-8pm':
            pass

    for cid, blocks in REPAIRS.items():
        card = cards[cid]
        if 'исправлено по странице источника' in card['body']:
            raise RuntimeError('%s: уже исправлено' % cid)
        paragraphs = [block.strip() for block in card['body'].split(PARA) if block.strip()]
        start = next((index for index, block in enumerate(paragraphs) if block == SECTION), None)
        if start is None:
            raise RuntimeError('%s: нет раздела «%s»' % (cid, SECTION))
        end = start + 1
        while end < len(paragraphs) and not paragraphs[end].startswith('##'):
            end += 1
        replacement = [SECTION]
        for heading, rows in blocks:
            replacement += ['#### %s' % heading, table(rows)]
        replacement.append(NOTE % PAGES[cid] + ' Таблица исправлена по странице источника.')
        paragraphs[start:end] = replacement
        card['body'] = PARA.join(paragraphs) + NL
        print('%-30s моделей в таблице: %d' % (cid, len(blocks)))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'repaired': len(REPAIRS), 'catalogVersion': VERSION,
              'cards': len(data['cards']), 'shortArticlesLeft': len(short)}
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
