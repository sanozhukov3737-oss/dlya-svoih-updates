#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 327.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-327/, plus a README that records what the mines-naval batch closed
and what it deliberately did not touch.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-327'
WAS = 678          # остаток после каталога 326

VES = {
    'ves-mine-bottom': '«Военная энциклопедия», «Мины заграждения» — заряд 30—50 пудов, '
                       'обсервационный взрыв (по описанию карточки)',
    'ves-mine-electrocontact': 'то же издание — заряд 5 пудов, запас плавучести 5—7 пудов',
    'ves-mine-electroimpact': 'то же издание — батарея в мине, 5 свинцовых колпаков со склянками',
    'ves-mine-french': 'то же издание — заряд 2 пуда влажного пироксилина, терочный взрыватель, '
                       'наклон 30°',
    'ves-mine-fulton': 'то же издание — 1804 г., пороховой заряд, состав по рисунку источника',
    'ves-mine-nobel': 'то же издание — 1854 г., состав линий без цифр: источник их не печатает',
    'ves-mine-spherical': 'то же издание — заряд влажного пироксилина 3—4 пуда, соляной '
                          'разъединитель на 5—6 минут',
    'ves-mine-ubichini': 'то же издание — 1870 г., состав прибора взрыва',
}
ISP = {
    'pdf198-4-9259951d9222': '«Информационно-справочный материал 2025», стр. 156 — блок ТТХ '
                              'сплавной речной мины СРМ',
}

READMES = {
    'mine-audit-v26-su-mnp': 'oboron-prom.ru — страница из сети, в репозитории её нет; в самой '
                             'карточке цифр нет',
    'mine-audit-v26-su-mshm': 'gidropribor.ru, страница о салонах 2023 и 2024 — только сеть',
    'mine-audit-v26-su-mtpk-2': 'allmines.net — только сеть',
    'mine-audit-v26-su-plt-4m': 'forum.allmines.net — только сеть',
    'mine-audit-v26-su-plt-5': 'submarine-at-war.ru — только сеть',
    'mine-audit-v26-su-plt-6': 'kpma.smtu.ru — только сеть',
    'mine-audit-v26-su-pmr-2m': 'gidropribor.ru, PDF по ссылке — файла нет в репозитории',
    'mine-audit-v26-su-pmr-2u': 'allmines.net — только сеть',
    'mine-audit-v26-su-udm-m': 'oboron-prom.ru — только сеть',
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
    for card_id in list(VES) + list(ISP) + list(READMES):
        assert any(card['id'] == card_id for card in data['cards']), card_id
    print('каталог', data['catalogVersion'], '| карточек всего', len(data['cards']))
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 326)')
    print('закрыто в 327:', len(VES) + len(ISP))
    print('оставлено на сетевых источниках:', len(READMES))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 327', '',
             'Остаток после 326 был 678. В каталоге 327 таблицы получили 9 карточек группы '
             '`mines-naval`, осталось ' + str(len(rows)) + '.', '',
             '## Что закрыто в 327 и по какому источнику', '',
             '### «Военная энциклопедия» (Сытин, 1911—1915), статья «Мины заграждения»', '',
             'Статья лежит на wikisource, копии в репозитории нет. Но эти карточки писались с '
             'неё и уже несут её цифры прозой: «заряд 30—50 пудов», «заряд в 5 пудов», «запас '
             'плавучести 5—7 пудов», «заряд из 2 пудов влажного пироксилина», «3—4 пуда», '
             '«5—6 минут», «наклон в 30°». Таблица собрана из этих цифр, новых данных в ней нет. '
             'Пересчёт пудов в килограммы (1 пуд = 16,38 кг) помечен в таблице словом '
             '«пересчёт» — это пересчёт, а не печатное значение.', '',
             'Пять карточек той же статьи — Якоби, Зингера, Герца, Отлея и Шрейбера — были '
             'сделаны так же в каталоге 304.', '']
    for card_id, note in VES.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '### «Информационно-справочный материал 2025»', '']
    for card_id, note in ISP.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Почему 9 карточек группы остались без таблиц', '',
              'Все девять ссылаются на страницы в сети, и ни одной из них нет в репозитории. В '
              'самих карточках цифр тоже нет — они описывают место изделия в линии разработок, а '
              'не его ТТХ. Брать цифры с похожей мины того же семейства нельзя: у МНП и МНП-2, у '
              'ПМР-2М и ПМР-2МУ, у УДМ и УДМ-2 разные корпуса и разные характеристики.', '',
              '| Карточка | Источник карточки |', '| --- | --- |']
    for card_id, note in READMES.items():
        lines.append('| `' + card_id + '` | ' + note + ' |')
    lines += ['', '## Остаток по группам', '',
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
