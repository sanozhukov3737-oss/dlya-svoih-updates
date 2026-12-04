#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 326.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-326/, plus a README that records what the munition-components batch
closed and how each page was read.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-326'
WAS = 703          # остаток после каталога 325

PLATES = {
    'demzref-shell-hull-122': 'ДЕМЗ, стр. 4 — плашка корпуса 122 мм (Д30)',
    'demzref-shell-hull-125': 'ДЕМЗ, стр. 4 — плашка корпуса 125 мм (2А46)',
    'demzref-shell-hull-130': 'ДЕМЗ, стр. 4 — плашка корпуса 130 мм (М-46)',
    'demzref-shell-hull-152': 'ДЕМЗ, стр. 4 — плашка корпуса 152 мм (Д20)',
    'demzref-shell-hull-m107m1': 'ДЕМЗ, стр. 5 — плашка корпуса 155 мм М107М1',
    'demzref-shell-hull-m795': 'ДЕМЗ, стр. 5 — плашка корпуса 155 мм М795',
    'demzref-shell-hull-ofd155': 'ДЕМЗ, стр. 5 — плашка корпуса 155 мм ОФД 155',
    'demzref-shell-hull-105': 'ДЕМЗ, стр. 6 — плашка корпуса 105 мм',
}
CASES = {
    'demzref-artillery-case-122': 'ДЕМЗ, стр. 81 — таблица характеристик гильзы 122 мм',
    'demzref-artillery-case-152': 'ДЕМЗ, стр. 82 — таблица характеристик гильзы 152 мм',
}
CAPTIONS = {
    'demzref-mortar-hull-120': 'ДЕМЗ, стр. 3 — подписи двух исполнений корпуса 120 мм',
    'demzref-mortar-hull-82': 'ДЕМЗ, стр. 3 — подпись корпуса 82 мм',
    'demzref-mortar-hull-81': 'ДЕМЗ, стр. 3 — подпись корпуса 81 мм',
    'demzref-mortar-hull-60': 'ДЕМЗ, стр. 3 — подпись корпуса 60 мм',
    'demzref-shell-hull-155-he-m1': 'ДЕМЗ, стр. 6 — подпись корпуса 155 НЕ М1 (плашки нет)',
    'demzref-shell-hull-l15a1': 'ДЕМЗ, стр. 6 — подпись корпуса L15A1 (плашки нет)',
    'demzref-mortar-case-120': 'ДЕМЗ, стр. 7 — подпись гильзы вышибного заряда 120 мм',
    'demzref-mortar-case-unindexed': 'ДЕМЗ, стр. 7 — подпись гильзы без калибра и индекса',
    'demzref-primer-m82': 'ДЕМЗ, стр. 7 — подпись праймера М82',
    'demzref-kv4': 'ДЕМЗ, стр. 7 — подпись капсюльной втулки КВ-4',
}
ISP = {
    'pdf198-4-ff16d13a4557': '«Информационно-справочный материал 2025», стр. 115 — ТТХ КПТМ-3',
    'pdf198-4-dfb4f4590f97': '«Информационно-справочный материал 2025», стр. 144 — ТТХ КСФ-1С',
    'pdf198-4-cdd550a04e58': '«Информационно-справочный материал 2025», стр. 146 — ТТХ КСО-1С',
    'pdf198-4-ebc54a331416': '«Информационно-справочный материал 2025», стр. 148 — ТТХ КПОМ-2',
    'pdf198-4-1e9462661dd6': '«Информационно-справочный материал 2025», стр. 149 — ТТХ КРМ-П',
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
    closed = list(PLATES.items()) + list(CASES.items()) + list(CAPTIONS.items()) + list(ISP.items())
    for card_id, _ in closed:
        assert any(card['id'] == card_id for card in data['cards']), card_id
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 325)')
    print('закрыто в 326:', len(closed))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 326', '',
             'Остаток после 325 был 703. В каталоге 326 таблицы получили все 25 карточек группы '
             '`munition-components`, осталось ' + str(len(rows)) + '. Группа закрыта '
             'полностью: локальный источник нашёлся для каждой карточки.', '',
             '## ДЕМЗ, страницы с печатной плашкой', '',
             'На страницах 4, 5 и на левой половине 6 каталога ДЕМЗ под каждым корпусом стоит '
             'плашка из пяти строк: тип орудия, калибр, масса, материал корпуса, материал пояска. '
             'Она перенесена целиком.', '']
    for card_id, note in PLATES.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## ДЕМЗ, страницы с полной таблицей', '']
    for card_id, note in CASES.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## ДЕМЗ, страницы только с подписями', '',
              'Страницы 3, правая половина 6 и страница 7 — фотографии с подписями, без плашек и '
              'без таблиц. У этих карточек в таблицу вынесено только напечатанное: название '
              'изделия и калибр из подписи, — а последняя строка прямо говорит, что массы и '
              'габаритов на странице нет. Ни одно число не подставлено с соседней страницы.', '']
    for card_id, note in CAPTIONS.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## «Информационно-справочный материал 2025»', '']
    for card_id, note in ISP.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Два места, где пришлось решать', '',
              '**Плашка на странице 6 относится не ко всем трём корпусам.** На развороте '
              '«Корпуса артиллерийских снарядов стандарта НАТО» слева стоит 105-мм корпус с '
              'плашкой, а справа — фотографии 155-мм корпусов НЕ М1 и L15A1 без плашек. Поэтому '
              'карточка 105-мм корпуса получила пять строк плашки, а две 155-мм карточки — только '
              'подписи; плашку соседнего калибра в них не переносили.', '',
              '**Допуски напечатаны в одной ячейке с номиналом.** В таблицах гильз 122 и 152 мм '
              'каталог пишет «127,3-1,6 мм», «3,4-1,2 мм» и так далее — знак «-» здесь означает '
              'допуск, а не диапазон. Ячейки перенесены как напечатаны, оговорка стоит в '
              'примечании карточки.', '',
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
