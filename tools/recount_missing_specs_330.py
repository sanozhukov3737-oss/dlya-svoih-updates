#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 330.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-330/, plus a README that records what the UAV batch closed and the
places where the sheets needed a decision.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-330'
WAS = 622          # остаток после каталога 329
DOC = '«Классификатор БПЛА ВСУ.pdf»'

CLOSED = {
    'pdf198-school5-fury': 'PDF-стр. 2 — FURY',
    'pdf198-school5-ghost-hunter': 'PDF-стр. 3 — Ghost Hunter',
    'pdf198-school5-shukach': 'PDF-стр. 3 — Шукач',
    'pdf198-school5-shulika-k1': 'PDF-стр. 3 — Shulika-K1',
    'pdf198-school5-sirko-2': 'PDF-стр. 4 — Sirko 2',
    'pdf198-school5-skif-uav': 'PDF-стр. 4 — Скиф',
    'pdf198-school5-wiman-2': 'PDF-стр. 4 — Wiman 2',
    'pdf198-school5-bsh-20': 'PDF-стр. 5 — БШ 20',
    'pdf198-school5-pryvid-c1': 'PDF-стр. 6 — Привид С1',
    'pdf198-school5-puma-le': 'PDF-стр. 7 — Puma LE',
    'pdf198-school5-skynetua': 'PDF-стр. 8 — SkynetUA',
    'pdf198-school5-ua-beta': 'PDF-стр. 8 — UA-BETA',
    'pdf198-school5-leleka-100-eft': 'PDF-стр. 9 — Leleka-100 (EFT)',
    'pdf198-school5-fdg33': 'PDF-стр. 12 — FDG33',
    'pdf198-school5-leleka-100-vtol': 'PDF-стр. 12 — Leleka-100 (VTOL)',
    'pdf198-school5-poseidon-h6': 'PDF-стр. 12 — Poseidon H6',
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
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 329)')
    print('закрыто в 330:', len(CLOSED))
    left = [row for row in rows if row['category'] == 'uav-identification']
    print('в группе uav-identification осталось без характеристик:', len(left))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 330', '',
             'Остаток после 329 был 622. В каталоге 330 таблицы получили 16 карточек группы '
             '`uav-identification`, осталось ' + str(len(rows)) + '. В самой группе осталось без '
             'таблиц ' + str(len(left)) + '.', '',
             '## Что закрыто в 330 и по какому источнику', '',
             'Все шестнадцать карточек ссылаются на ' + DOC + ', который лежит в репозитории. '
             'Листы набраны как изображения без текстового слоя, поэтому таблицы прочитаны по '
             'картинке, каждый блок отдельно, при 430 dpi.', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Почему пришлось читать дважды', '',
              'Первый проход по целым листам дал ошибки двух видов, и обе придётся помнить, если '
              'эту подборку будут проверять заново.', '',
              '**Строки попадали не в ту карточку.** Листы двухколоночные, по четыре блока на '
              'колонку, и при чтении целого листа значения правой колонки легко приписываются '
              'соседнему изделию. В первом проходе Ghost Hunter получил строки Gray Widow.', '',
              '**Мелкие числа терялись.** При чтении целого листа FURY вышел с радиусом 45 км и '
              'изготовителем, которого на листе нет; Sirko 2 — с размахом 0,92 м и длиной '
              'фюзеляжа 0,6 м; Скиф — с размахом 1,3 м и «SILVER AVIATION»; БШ 20 — с потолком '
              '2050 м; Poseidon H6 — с 4 часами автономности вместо 4—8. После перечитывания '
              'каждого блока крупным планом в таблицы попали печатные значения: FURY — 40 км и '
              '«UAVTEK», Sirko 2 — 0,93 м и 0,4 м, Скиф — 1,5 м и «CULVER AVIATION», БШ 20 — '
              '2200 м, Poseidon H6 — 4—8 часов.', '',
              '## Где лист печатает меньше строк, чем у соседей', '',
              '- Shulika-K1 и Привид С1 — без строки «Производитель»; таблица заканчивается '
              'типом двигателя;', '',
              '- БШ 20 — без максимальной скорости, только крейсерская; Привид С1 — без '
              'взлётной массы;', '',
              '- Wiman 2 — вместо изготовителя напечатано «частное пр-во»;', '',
              '- Poseidon H6 — единственный лист подборки с типом двигателя «гибрид»;', '',
              '- SkynetUA — крейсерская скорость напечатана выше максимальной, порядок листа '
              'сохранён в таблице.', '',
              'Ни одна строка не добавлена «по смыслу»: если параметра на листе нет, его нет и '
              'в таблице.', '',
              '## Остаток по группам', '',
              '| Категория | Карточек | С источником-ссылкой |',
              '| --- | --- | --- |']
    for part, count in groups.most_common():
        with_url = sum(1 for row in rows if row['category'] == part and row['hasUrl'] == 'True')
        lines.append('| `' + part + '` | ' + str(count) + ' | ' + str(with_url) + ' |')
    lines += ['', 'Числа взяты из самого каталога; ни одна карточка не получила характеристик, '
                  'которых нет в её источниках.', '']
    (OUT / 'README.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
