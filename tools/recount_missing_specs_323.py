#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 323.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-323/, plus a README that records what the mines-antipersonnel
batch closed and what it deliberately did not touch.
"""
import csv
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-323'
WAS = 760          # остаток после каталога 322

CLOSED = {
    'eng-pdf-v7-106': '«Справочник сапера Минлей», стр. 15 — устройство словами, цифр нет',
    'eng-pdf-v7-109': '«Справочник сапера Минлей», стр. 18 — примерные ТТХ',
    'eng-pdf-v7-111': '«Справочник сапера Минлей», стр. 20 — устройство словами, цифр нет',
    'eng-pdf-v7-113': '«Справочник сапера Минлей», стр. 23 — блок «Основные ТТХ»',
    'eng-pdf-v7-116': '«Справочник сапера Минлей», стр. 56 — заряд 75 г, запалы МД-5/МД-2',
    'eng-pdf-v7-117': '«Справочник сапера Минлей», стр. 57 — полный блок «Основные ТТХ»',
    'pdf198-4-6662a9e62376': '«Информационно-справочный материал 2025», стр. 139 — ТТХ ОЗМ-152',
    'pdf198-4-e61bcf1e11af': '«Информационно-справочный материал 2025», стр. 121 — ТТХ ПМП',
    'pdf198-7-992d0f8965ca': '«Сборка Евгений Кравченко», лист 55 — ТТХ M/43',
    'pdf198-7-08662ce72bae': '«Сборка Евгений Кравченко», лист 56 — ТТХ Sch.D.Mi. 44',
    'pdf198-7-ec0c4295acd0': '«Сборка Евгений Кравченко», лист 57 — тот же плакат',
    'pdf198-7-1b1d0b415044': '«Сборка Евгений Кравченко», лист 61 — ТТХ POMZ-37',
    'pdf198-school4-m2-ap-family': '«Инж. боеприпасы иностр армий», стр. 43 — ТТХ серии M2',
    'pdf198-school4-be-schu-mi-w1': '«Инж. боеприпасы иностр армий», стр. 83 — ТТХ W-1',
    'pdf198-school4-dm28-training': '«Инж. боеприпасы иностр армий», стр. 97 — отличия от DM31',
    'pdf198-school4-ap-mkii-gb': '«Инж. боеприпасы иностр армий», стр. 207 — ТТХ Mk.I/Mk.II',
    'pdf198-school4-no5-mki-gb': '«Инж. боеприпасы иностр армий», стр. 209—210 — ТТХ No.5 Mk.I',
    'pdf198-school4-pmru-yu': '«Инж. боеприпасы иностр армий», стр. 306 — ТТХ PMR-U',
    'pdf198-school4-pnm2-yu': '«Инж. боеприпасы иностр армий», стр. 307 — ТТХ PNM-2',
    'pdf198-school4-ppmp2-yu': '«Инж. боеприпасы иностр армий», стр. 311 — ТТХ PPMP-2',
    'pdf198-school4-shr-ii-bg': '«Инж. боеприпасы иностр армий», стр. 277 — ТТХ Шр-II',
    'pdf198-school4-tm-series-yu': '«Инж. боеприпасы иностр армий», стр. 308—309 — ТТХ серии TM',
    'pdf198-school4-mi-apid-51-trap': '«MI APID 51.pdf», стр. 2 — ТТХ MI APID 51',
}

READMES = {
    'demzref-mon50-2m': 'каталог ДЕМЗ (сентябрь 2026) — файла нет в репозитории',
    'demzref-ozm72ms': 'каталог ДЕМЗ (сентябрь 2026) — файла нет в репозитории',
    'handbookref-mon-100-1': '«Справочные данные: боеприпасы и взрыватели для БПЛА ВСУ» — '
                             'файла нет в репозитории',
    'handbookref-ptm-us-05': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-us-06': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-us-07': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-us-08': 'то же справочное издание — файла нет в репозитории',
    'mine-audit-v25-cn-gld-111': 'GlobalSecurity, FM 3-34.2 — файл качается из сети',
    'mine-audit-v25-gb-pad': 'GlobalSecurity, FM 3-34.2 — файл качается из сети',
    'mine-audit-v25-yu-pmb-1': 'GlobalSecurity — файл качается из сети',
    'mine-audit-v25-yu-pmb-2': 'GlobalSecurity — файл качается из сети',
    'mine-audit-v25-yu-pmb-3': 'GlobalSecurity — файл качается из сети',
    'mine-audit-v25-yu-prom-2': 'JMU CISR, munitions guide — файл качается из сети',
    'mine-audit-v25-yu-prom-kd': 'GlobalSecurity — файл качается из сети',
    'ordnance-v27-m57-app-m57-kuba': 'METIS/fenixinsight и HRW — только сеть',
    'ordnance-v27-pmn-e-armeniya': 'Landmine Monitor — только сеть',
    'ordnance-v27-z-001m-armeniya': 'Landmine Monitor — только сеть',
    'ref-v8-za-no69mk1': 'HRW, «Still Killing» — только сеть',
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
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 322)')
    print('закрыто в 323:', len(CLOSED))
    print('оставлено на сетевых источниках:', len(READMES))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 323', '',
             'Остаток после 322 был 760. В каталоге 323 таблицы получили 23 карточки группы '
             '`mines-antipersonnel`, осталось ' + str(len(rows)) + '.', '',
             '## Что закрыто в 323 и по какому источнику', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Почему 18 карточек группы остались без таблиц', '',
              'У них нет источника в репозитории: карточки ссылаются на каталог ДЕМЗ, на '
              'справочное издание по боеприпасам для БПЛА, на GICHD/JMU, GlobalSecurity, '
              'Landmine Monitor и HRW. Ни один из этих файлов не лежит в проекте, а брать цифры '
              'из головы или переносить их с похожей мины нельзя.', '',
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
