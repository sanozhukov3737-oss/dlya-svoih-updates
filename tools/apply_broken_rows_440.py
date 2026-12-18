#!/usr/bin/env python3
"""Repair four tables torn by the PDF line-split parser and tidy double spaces (catalog 440).

Found by the hygiene audit after batch 439. Same class of defect as in batch 434: a PDF line
break split a cell, so part of the value leaked into the parameter column or was lost.

1. `pdf198-4-2f7207415c43` ВЗЗ-2 («Информационно-справочный материал 2025», стр. 82) — the index
   «ВЗЗ-2» and «ПЗ-1» were cut at the hyphen, leaving «Масса комплекта ВЗЗ | 2» and «Масса
   подрывного заряда ПЗ | 1»; the third row lost its parameter. The source prints:
   масса комплекта ВЗЗ-2 — 6,2 кг; масса подрывного заряда ПЗ-1 — 2,4 кг; размеры пробоины в
   стенке резервуара толщиной до 16 мм — 350 × 350 мм; время образования устойчивого пожара —
   1 минута. The caption also named the wrong book (Basic Identification v9), while the card's
   source is «Информационно-справочный материал 2025», стр. 82; fixed.
2. `pdf198-4-cd7cdaec5a07` КФЗ (там же, стр. 86) — «Масса ВВ:» lost its values (З-38 (ТГ-40) —
   1,44 кг; ФЗ-1 (МС-2С) — 1,65 кг), «Время замедления УП | 60» was actually «Время замедления
   УП-60 — 50—80 сек», and three rows for the thickness of the breached obstacles (кирпичная не
   менее 0,63 м; каменная (бетонная) не более 0,4 м; металлическая не менее 0,02 м) were
   dropped. Caption fixed the same way.
3. `pdf198-4-25ff6389505a` КФЗ-Т (там же, стр. 87) — «Масса ВВ:» (З-38 (ТГ-40) — 1,44 кг;
   ФЗ-2 (МС-2С) — 1,35 кг), «Время замедления УП-60 — 50—80 сек», and the crater size row
   «глубина / диаметр, не менее — 0,7 / 1,6 м» missing. Caption fixed.
4. `pdf198-school5-dm12-charge-canadian-source` DM12 — the card describes a 500-gram charge
   (BOMBSBLOCK DM12) from «книга ВВ_ СВ ин.армий», стр. 148—149, but its table carried the
   characteristics of the anti-side DM12 mine from «Инж. боеприпасы иностр армий», стр. 131
   (9,6 кг, граната 3,66 кг, 1,26 кг гексогена, дальность 40 м и т. д.). The mine has its own
   cards (eng-parm-family); the charge's table is rebuilt from the book's own text: 500 г,
   95×62×58 мм, пластифицированный пентрит, RE 1,34, от +63 до −40 °C, маркировка BOMBSBLOCK
   DM12, укупорка 50 зарядов. The old caption named the other book too; fixed.

Additionally 18 table rows in 12 cards carried double spaces («Масса  ВВ», «134  х 76,3  х 56,3
мм», «от 15 мин.  до 370 час»): repeated spaces inside table cells are collapsed to one. No value,
unit or word is changed otherwise. The DM12 mine and DM12B1 charge cards are not touched.
"""
import argparse
import json
import re
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, table, write_short_report

VERSION = 440
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

# --- 1. ВЗЗ-2 -------------------------------------------------------------
VZZ_OLD_TABLE = """| Параметр | Значение |
| --- | --- |
| Масса комплекта ВЗЗ | 2 |
| Масса  подрывного заряда ПЗ | 1 |
| резервуара толщиной до 16 мм | 350  х 350 мм |
| Время образования устойчивого пожара | 1 минута |"""
VZZ_NEW_ROWS = [
    ('Масса комплекта ВЗЗ-2', '6,2 кг'),
    ('Масса подрывного заряда ПЗ-1', '2,4 кг'),
    ('Размеры пробоины в стенке резервуара толщиной до 16 мм', '350 × 350 мм'),
    ('Время образования устойчивого пожара', '1 минута'),
]
VZZ_OLD_CAPTION = ('Сведения — «Basic Identification of Ammunition in Ukraine» v9 (Bomb Techs '
                   'Without Borders, 2025), страница 82; значения перенесены из описания изделия '
                   'без пересчёта, отсутствующие в источнике поля не заполнялись.')
VZZ_NEW_CAPTION = ('Сведения — «Информационно-справочный материал 2025», страница 82; значения '
                   'перенесены из описания изделия без пересчёта, отсутствующие в источнике поля '
                   'не заполнялись.')

# --- 2. КФЗ ---------------------------------------------------------------
KFZ_OLD_TABLE = """| Параметр | Значение |
| --- | --- |
| Масса заряда | 9,4 кг |
| Масса ВВ: | кумулятивного заряда З-38 (ТГ-40) |
| Длина заряда в сборе | 760 мм |
| Размеры образуемого пролома | 0,6 м |
| Время замедления УП | 60 |"""
KFZ_NEW_ROWS = [
    ('Масса заряда', '9,4 кг'),
    ('Масса ВВ кумулятивного заряда З-38 (ТГ-40)', '1,44 кг'),
    ('Масса ВВ фугасного заряда ФЗ-1 (МС-2С)', '1,65 кг'),
    ('Длина заряда в сборе', '760 мм'),
    ('Размеры образуемого пролома', '0,6 м'),
    ('Толщина разрушаемых преград: кирпичной', 'не менее 0,63 м'),
    ('Толщина разрушаемых преград: каменной (бетонной)', 'не более 0,4 м'),
    ('Толщина разрушаемых преград: металлической', 'не менее 0,02 м'),
    ('Время замедления УП-60', '50—80 сек'),
]
KFZ_OLD_CAPTION = ('Сведения — «Basic Identification of Ammunition in Ukraine» v9 (Bomb Techs '
                   'Without Borders, 2025), страница 86; значения перенесены из описания изделия '
                   'без пересчёта, отсутствующие в источнике поля не заполнялись.')
KFZ_NEW_CAPTION = ('Сведения — «Информационно-справочный материал 2025», страница 86; значения '
                   'перенесены из описания изделия без пересчёта, отсутствующие в источнике поля '
                   'не заполнялись.')

# --- 3. КФЗ-Т -------------------------------------------------------------
KFZT_OLD_TABLE = """| Параметр | Значение |
| --- | --- |
| Масса заряда | 9 кг |
| Масса ВВ: | кумулятивного заряда З-38 (ТГ-40) |
| Высота заряда в сборе | 910 мм |
| Время замедления УП | 60 |"""
KFZT_NEW_ROWS = [
    ('Масса заряда', '9 кг'),
    ('Масса ВВ кумулятивного заряда З-38 (ТГ-40)', '1,44 кг'),
    ('Масса ВВ фугасного заряда ФЗ-2 (МС-2С)', '1,35 кг'),
    ('Высота заряда в сборе', '910 мм'),
    ('Размеры воронки в грунтах IV категории: глубина / диаметр, не менее', '0,7 / 1,6 м'),
    ('Время замедления УП-60', '50—80 сек'),
]
KFZT_OLD_CAPTION = ('Сведения — «Basic Identification of Ammunition in Ukraine» v9 (Bomb Techs '
                    'Without Borders, 2025), страница 87; значения перенесены из описания изделия '
                    'без пересчёта, отсутствующие в источнике поля не заполнялись.')
KFZT_NEW_CAPTION = ('Сведения — «Информационно-справочный материал 2025», страница 87; значения '
                    'перенесены из описания изделия без пересчёта, отсутствующие в источнике поля '
                    'не заполнялись.')

# --- 4. DM12-заряд --------------------------------------------------------
DM12_OLD_TABLE = """| Параметр | Значение |
| --- | --- |
| Масса общая | 9,6 кг (без станка) |
| Масса боевой части (без гранаты) | 5,94 кг |
| Масса гранаты | 3,66 кг |
| Масса ВВ (гексоген, шифр- R 8020) | 1,26 кг |
| Диаметр гранаты | 128 мм |
| Длина гранаты | 498 мм |
| Длина боевой части | 857 мм |
| Длина   датчика цели | 40 м. Эффективная дальность поражения в диапазоне от 2 до 40 метров |
| Бронепробиваемость | более 100 мм |
| Усилие срабатывания (усилие обрыва световода) | около 5 кг |
| Время приведения в боевое положение | (с момента поворота ручки) около 6,5 минут |
| Время боевой работы | 40 суток (с одним комплектом питания) |"""
DM12_NEW_ROWS = [
    ('Изделие по источнику', '500-граммовый взрывной заряд DM12 из пластичной взрывчатки'),
    ('Форма', 'брикет в обёртке из парафинированной бумаги'),
    ('Масса заряда', '500 г'),
    ('Геометрические размеры', '95 × 62 × 58 мм'),
    ('Взрывчатое вещество', 'пластифицированный пентрит'),
    ('Тротиловый эквивалент (RE)', '1,34'),
    ('Сохранение пластичности', 'от +63 до −40 °C'),
    ('Цвет ВВ', 'светло-красный'),
    ('Обёртка', 'красно-коричневая'),
    ('Запальные гнёзда', 'отсутствуют; гнездо выделывается подручными средствами (карандаш, '
                          'шаблон, отвёртка) в любом месте шашки'),
    ('Маркировка', 'BOMBSBLOCK DM12, 500gr, дата изготовления, номер партии и завод'),
    ('Укупорка', '50 зарядов в деревянном ящике 49 × 29,5 × 24 см, вес брутто 30,39 кг'),
]
DM12_OLD_CAPTION = ('Сведения — «Инженерные боеприпасы иностранных армий» (Новосибирск, '
                    'справочный материал), страница 131; значения перенесены из источника без '
                    'пересчёта.')
DM12_NEW_CAPTION = ('Сведения — «книга ВВ_ СВ ин.армий», страницы 148—149; значения перенесены '
                    'из источника без пересчёта.')
DM12_NOTE = ('Прежняя таблица этой карточки описывала не заряд, а противотанковую противобортовую '
             'мину DM12 (Германия): 9,6 кг, боевая часть 5,94 кг, граната 3,66 кг, 1,26 кг '
             'гексогена, граната 128 × 498 мм, датчик цели 40 м, бронепробиваемость более 100 мм. '
             'Это данные «Инженерные боеприпасы иностранных армий», страница 131, а не «книги ВВ_ '
             'СВ ин.армий», указанной источником карточки. Мина DM12 описана в отдельной '
             'карточке eng-parm-family; здесь оставлен только заряд DM12 (BOMBSBLOCK DM12) со '
             'страниц 148—149 той книги. Заряд и шашка DM12B1 — разные изделия и не объединены.')

SIMPLE = {
    'pdf198-4-2f7207415c43': ('ВЗЗ-2', VZZ_OLD_TABLE, VZZ_NEW_ROWS, VZZ_NEW_CAPTION,
                               'прежние строки были обрезаны по дефису: «Масса комплекта ВЗЗ | 2» '
                               'и «Масса подрывного заряда ПЗ | 1» — это «ВЗЗ-2 — 6,2 кг» и '
                               '«ПЗ-1 — 2,4 кг»; строка «резервуара толщиной до 16 мм» потеряла '
                               'свой параметр. Значения сверены с «Информационно-справочным '
                               'материалом 2025», страница 82; прежняя подпись называла другую '
                               'книгу.'),
    'pdf198-4-cd7cdaec5a07': ('КФЗ', KFZ_OLD_TABLE, KFZ_NEW_ROWS, KFZ_NEW_CAPTION,
                               'прежняя таблица потеряла значения массы ВВ (З-38 (ТГ-40) — 1,44 кг '
                               'и фугасного ФЗ-1 (МС-2С) — 1,65 кг), три строки толщины '
                               'разрушаемых преград и единицы времени замедления (УП-60 — 50—80 '
                               'сек). Восстановлено по «Информационно-справочному материалу 2025», '
                               'страница 86.'),
    'pdf198-4-25ff6389505a': ('КФЗ-Т', KFZT_OLD_TABLE, KFZT_NEW_ROWS, KFZT_NEW_CAPTION,
                               'прежняя таблица потеряла значения массы ВВ (З-38 (ТГ-40) — 1,44 кг '
                               'и ФЗ-2 (МС-2С) — 1,35 кг), строку размеров воронки и единицы '
                               'времени замедления (УП-60 — 50—80 сек). Восстановлено по '
                               '«Информационно-справочному материалу 2025», страница 87.'),
}

CAPTION_FIX = {
    'pdf198-4-cd7cdaec5a07': (KFZ_OLD_CAPTION, KFZ_NEW_CAPTION),
    'pdf198-4-2f7207415c43': (VZZ_OLD_CAPTION, VZZ_NEW_CAPTION),
    'pdf198-4-25ff6389505a': (KFZT_OLD_CAPTION, KFZT_NEW_CAPTION),
}

DOUBLE_SPACE = re.compile(r'[ \t]{2,}')


def add_note(body, note):
    blocks = [b for b in body.split(PARA) if b.strip()]
    for i, b in enumerate(blocks):
        if b.startswith('## Примечания'):
            blocks[i] = b + PARA + note
            return PARA.join(blocks) + NL
    stop = ('## При обнаружении', '## Достоверность', '## Источник')
    at = len(blocks)
    for i, b in enumerate(blocks):
        if b.startswith(stop):
            at = i
            break
    blocks.insert(at, '## Примечания')
    blocks.insert(at + 1, note)
    return PARA.join(blocks) + NL


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    for cid, (name, old, rows, caption, note) in SIMPLE.items():
        card = cards.get(cid)
        if card is None:
            raise RuntimeError('нет карточки: ' + cid)
        if old not in card['body']:
            raise RuntimeError('%s: не найден исходный блок таблицы' % cid)
        card['body'] = card['body'].replace(old, table(rows), 1)
        old_cap, new_cap = CAPTION_FIX[cid]
        if old_cap not in card['body']:
            raise RuntimeError('%s: не найдена подпись источника' % cid)
        card['body'] = card['body'].replace(old_cap, new_cap, 1)
        card['body'] = add_note(card['body'], note)
        card['verifiedAt'] = TODAY
        print('%-28s %-6s строк: %d' % (cid, name, len(rows)))

    # DM12
    card = cards.get('pdf198-school5-dm12-charge-canadian-source')
    if card is None:
        raise RuntimeError('нет карточки DM12')
    if DM12_OLD_TABLE not in card['body']:
        raise RuntimeError('DM12: не найден исходный блок таблицы')
    card['body'] = card['body'].replace(DM12_OLD_TABLE, table(DM12_NEW_ROWS), 1)
    if DM12_OLD_CAPTION not in card['body']:
        raise RuntimeError('DM12: не найдена подпись источника')
    card['body'] = card['body'].replace(DM12_OLD_CAPTION, DM12_NEW_CAPTION, 1)
    card['body'] = add_note(card['body'], DM12_NOTE)
    card['summary'] = ('DM12 — 500-граммовый взрывной заряд из пластичной взрывчатки '
                       '(пластифицированный пентрит, маркировка BOMBSBLOCK DM12): 95 × 62 × 58 мм, '
                       'тротиловый эквивалент 1,34. Это заряд, а не мина DM12 и не шашка DM12B1.')
    card['verifiedAt'] = TODAY
    print('%-28s %-6s строк: %d' % ('pdf198-school5-dm12-charge-canadian-source', 'DM12',
                                     len(DM12_NEW_ROWS)))

    # двойные пробелы в строках таблиц
    fixed_rows = 0
    for card in data['cards']:
        lines = card['body'].split('\n')
        for i, line in enumerate(lines):
            if line.startswith('|') and DOUBLE_SPACE.search(line):
                lines[i] = DOUBLE_SPACE.sub(' ', line)
                fixed_rows += 1
        card['body'] = '\n'.join(lines)
    print('строк таблиц с двойными пробелами: %d' % fixed_rows)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'tablesRepaired': 4, 'spaceRows': fixed_rows, 'catalogVersion': VERSION,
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
