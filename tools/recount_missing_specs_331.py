#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 331.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-331/, plus a README that records what the small-arms batch closed
and why one of its cards stayed in the list.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-331'
WAS = 606          # остаток после каталога 330
DOC = '«Сборка Евгений Кравченко.pdf»'

CLOSED = {
    'pdf198-7-07e75c28e8dc': 'PDF-стр. 127 — ТТХ патрона Б-32, калибр 14,5×114 мм',
    'pdf198-7-68d426fba9f1': 'PDF-стр. 128 — ТТХ Patrone 318, 7,92×94 мм',
    'pdf198-7-313c485c17ef': 'PDF-стр. 129 — французская зажигательная пуля Vickers, 11 мм',
    'pdf198-7-ebcc8c6ca3fc': 'PDF-стр. 131 — французская зажигательная пуля Ph, 8 (8.15) мм',
    'pdf198-7-6cfc14f4123e': 'PDF-стр. 134 — бронебойно-зажигательная пуля 7,62×39 обр. 1943 г.',
    'pdf198-7-66f6231d79e2': 'PDF-стр. 135 — трассирующая пуля Т-45, 7,62×39',
}

LISTED = {
    'pdf198-7-b21233d7b443': 'PDF-стр. 126 — перечень тринадцати исполнений 7,62×25 ТТ',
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
    for card_id in list(CLOSED) + list(LISTED):
        assert any(card['id'] == card_id for card in data['cards']), card_id
    leftover = [row for row in rows if row['category'] == 'small-arms-ammunition']
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 330)')
    print('закрыто в 331:', len(CLOSED))
    print('в группе small-arms-ammunition осталось без характеристик:', len(leftover))
    for row in leftover:
        print('  остаток:', row['cardId'], '|', row['title'])

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 331', '',
             'Остаток после 330 был ' + str(WAS) + '. В каталоге 331 таблицы получили '
             + str(len(CLOSED)) + ' карточек группы `small-arms-ammunition`, осталось '
             + str(len(rows)) + '. В самой группе без таблиц осталось ' + str(len(leftover)) + '.',
             '', '## Что закрыто в 331 и по какому листу', '',
             'Все семь карточек ссылаются на ' + DOC + ', который лежит в репозитории. Листы '
             'набраны как изображения без текстового слоя, поэтому блоки параметров прочитаны по '
             'картинке, отдельным снимком при 400—430 dpi.', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Почему понадобился повторный снимок', '',
              'На целой странице вес патрона Patrone 318 читается как «68-69,85,55гр», а у '
              'патрона 14,5×114 слипаются две строки веса. При увеличении видно, что напечатано '
              'два интервала: 68,9-85,55 г и 12,85-14,55 г у Patrone 318, 195-205 г и '
              '62,6-64,6 г у Б-32. В таблицы попали увеличенные значения.', '',
              '## Где лист печатает не то, что ожидается от подписи', '',
              '- у пули Vickers строка «Длительность» напечатана с метрами — «1200 м»; в '
              'дальность она не переписана, потому что лист не поясняет, что это за величина;',
              '',
              '- у пули Ph калибр напечатан в двух записях, «8 (8.15) мм», с точкой внутри '
              'скобок;', '',
              '- у советских пуль БЗ и Т-45 калибр напечатан с точкой — «7.62 мм», — тогда как '
              'на соседних листах стоит запятая; запись листа сохранена;', '',
              '- блок «ТТХ» на листе 14,5×114 относится к патрону Б-32; для пули БС-41, которая '
              'показана там же в разрезе, отдельных параметров лист не печатает;', '',
              '- блок «ТТХ Patrone 318» напечатан один на пять исполнений, поэтому вес патрона и '
              'вес пули стоят интервалами.', '',
              '## Карточка, которая осталась в списке', '',
              '`pdf198-7-b21233d7b443` (7,62×25 ТТ) получила раздел «Исполнения на листе» с '
              'легендой из тринадцати пунктов, но не «Характеристики»: лист печатает только '
              'номера и назначение патронов, без калибра, длины и веса. Раздел «Характеристики» '
              'не заведён, чтобы карточка не выглядела измеренной. Поэтому в этом отчёте она '
              'по-прежнему считается карточкой без характеристик.', '',
              '## Остаток по группам', '',
              '| Категория | Карточек | С источником-ссылкой |', '| --- | --- | --- |']
    for part, count in groups.most_common():
        with_url = sum(1 for row in rows if row['category'] == part and row['hasUrl'] == 'True')
        lines.append('| `' + part + '` | ' + str(count) + ' | ' + str(with_url) + ' |')
    lines += ['', 'Числа взяты из самого каталога; ни одна карточка не получила характеристик, '
                  'которых нет в её источниках.', '']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
