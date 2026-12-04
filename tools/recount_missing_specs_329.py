#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 329.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-329/, plus a README that records what the charges batch closed and
the four places where the pages needed a decision.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-329'
WAS = 649          # остаток после каталога 328
BOOK = '«книга ВВ_ СВ ин.армий.pdf»'

CLOSED = {
    'pdf198-school5-tnt-us-half-pound': 'стр. 9 (печ. 8) — 1/2-фунтовая тротиловая шашка',
    'pdf198-school5-tnt-us-one-pound': 'стр. 10 (печ. 9) — 1-фунтовая тротиловая шашка',
    'pdf198-school5-m2-charge': 'стр. 11 (печ. 10) — блочный заряд М2',
    'pdf198-school5-us-charge-40lb': 'стр. 20 (печ. 19) — 40-фунтовый фугасный заряд',
    'pdf198-school5-m1-military-dynamite': 'стр. 21—22 (печ. 20—21) — военный динамит М1',
    'pdf198-school5-m183-charge': 'стр. 25 (печ. 24) — комплектный заряд М183',
    'pdf198-school5-m1a2-bangalore': 'стр. 27 (печ. 26) — комплект M1A2 «Бангалорская торпеда»',
    'pdf198-school5-dm12b1-charge': 'стр. 65 (печ. 64) — шашка DM12B1',
    'pdf198-school5-dm21a1-charge': 'стр. 65—66 (печ. 64—65) — шашка DM21A1',
    'pdf198-school5-dm32-charge': 'стр. 66 (печ. 65) — заряд DM32',
    'pdf198-school5-dm42-charge': 'стр. 67 (печ. 66) — заряд DM42',
    'pdf198-school5-dm51-charge': 'стр. 67—68 (печ. 66—67) — удлинённый заряд DM51',
    'pdf198-school5-dm61-charge': 'стр. 69—70 (печ. 68—69) — удлинённый заряд DM61',
    'pdf198-school5-dm29-cutting-charge': 'стр. 70 (печ. 69) — режущий заряд DM29',
    'pdf198-school5-dm35-cutting-charge': 'стр. 75 (печ. 74) — режущий заряд DM35',
    'pdf198-school5-dm914-charge': 'стр. 100 (печ. 99) — заряд DM914',
    'pdf198-school5-peto-id51-250': 'стр. 110 (печ. 109) — шашка 250 г модель 1951',
    'pdf198-school5-peto-id50-500': 'стр. 111 (печ. 110) — шашка 500 г модель 1950',
    'pdf198-school5-pain-pss-82': 'стр. 112 (печ. 111) — брикет PAIN 500 г',
    'pdf198-school5-pe4-charge': 'стр. 148 (печ. 147) — заряд P.E.4',
    'pdf198-school5-sprangdeg-m46': 'стр. 123 (печ. 122) — шашка m/46',
    'pdf198-school5-vagbank-25kg': 'стр. 125 (печ. 124) — фугасный заряд 25 кг в мешке',
    'pdf198-school5-vagtrumladdning': 'стр. 125—126 (печ. 124—125) — фугасный цилиндрический заряд',
    'pdf198-school5-slanladdning-1': 'стр. 126—127 (печ. 125—126) — удлинённый заряд 1',
    'pdf198-school5-sprangladdning-2': 'стр. 127—128 (печ. 126—127) — удлинённый заряд 2',
    'pdf198-school5-m46-shaped-charge': 'стр. 128—129 (печ. 127—128) — кумулятивный заряд m/46',
    'pdf198-school5-vagsprangladdning-4x15': 'стр. 130 (печ. 129) — дорожный подрывной комплект',
}


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    data = json.loads(base.CATALOG.read_text(encoding='utf-8'))
    rows = base.rows_from(data['cards'])
    OUT.mkdir(parents=True, exist_ok=True)
    base.write_csv(OUT / 'missing.csv', rows)
    for part, count in Counter(row['category'] for row in rows).most_common():
        if count >= 10:
            base.write_csv(OUT / (part + '.csv'),
                           [row for row in rows if row['category'] == part])
    groups = Counter(row['category'] for row in rows)
    for card_id in CLOSED:
        assert any(card['id'] == card_id for card in data['cards']), card_id
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 328)')
    print('закрыто в 329:', len(CLOSED))
    left = [row for row in rows if row['category'] == 'charges']
    print('в группе charges осталось без характеристик:', len(left))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 329', '',
             'Остаток после 328 был 649. В каталоге 329 таблицы получили 27 карточек группы '
             '`charges`, осталось ' + str(len(rows)) + '. В самой группе осталось без таблиц '
             + str(len(left)) + '.', '',
             '## Что закрыто в 329 и по какому источнику', '',
             'Все двадцать семь карточек ссылаются на страницы ' + BOOK + ', которая лежит в '
             'репозитории. Книга — компиляция национальных разделов, и карточки ей следуют: '
             'стр. 9—27 — заряды США, 65—100 — немецкие DM, 110—112 — французские, 123—130 — '
             'шведские, 148 — табельные заряды Канадской Армии. В примечании каждой карточки '
             'названы PDF-страница и её печатный номер (PDF-страница N печатается как N−1).', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Четыре места, где пришлось решать', '',
              '**Страницы 9 и 10 открываются строками об укупорке, которые стоят выше заголовка '
              'изделия.** У 1/2-фунтовой шашки наверху напечатано «по 200 штук в деревянном '
              'ящике, вес нетто 24,95 кг» и абзац о шашках для практического обучения. 200 шашек '
              'по 226,8 г дали бы 45,36 кг, а не 24,95 кг, — значит, это строки предыдущего '
              'изделия книги. В карточку они не перенесены. У 1-фунтовой шашки строка об '
              'укупорке напечатана ниже её описания, и только она использована.', '',
              '**Шесть изделий занимают две страницы, и цифры разнесены по ним.** DM21A1, DM51, '
              'DM61, шведские заряды 1 и 2, цилиндрический заряд и кумулятивный m/46: в '
              'примечании каждой карточки названы обе страницы, и строки собраны с обеих.', '',
              '**У кумулятивного заряда m/46 размеров в источнике нет.** Книга пишет прямо: '
              '«Сведений о размерах и иных характеристик Руководство не приводит», — и дальше '
              'сама оценивает диаметр 13—15 см, высоту 25—30 см и общий вес 5,5—6,0 кг. Это '
              'догадка книги, а не данные руководства, поэтому в таблицу она не вынесена; в '
              'примечании карточки сказано, что такие оценки есть и почему они не перенесены.', '',
              '**В маркировке DM42 напечатано SK DM32.** Блок маркировки на странице 67 '
              'относится к DM42, но первая его строка напечатана как SK DM32. Строка оставлена '
              'как напечатана, а в примечании сказано, что это печатная описка книги.', '',
              '## Два расхождения внутри источника, которые не сглажены', '',
              '- у DM61 масса заряда в описании секции 800—840 г, а в маркировке напечатано '
              '«900 g» — в таблице стоят оба числа;', '',
              '- у 40-фунтового заряда книга на странице 21 добавляет третий вариант (без '
              'упорного ограничителя, подрыв только шнуром); он не вынесен в таблицу, потому что '
              'карточка указывает страницу 20, и это сказано в примечании.', '',
              '## Остаток по группам', '',
              '| Категория | Карточек | С источником-ссылкой |',
              '| --- | --- | --- |']
    for part, count in groups.most_common():
        with_url = sum(1 for row in rows if row['category'] == part and row['hasUrl'] == 'True')
        lines.append('| `' + part + '` | ' + str(count) + ' | ' + str(with_url) + ' |')
    lines += ['', 'Числа взяты из самого каталога; ни одна карточка не получила '
                  'характеристик, которых нет в её источниках.', '']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
