#!/usr/bin/env python3
"""Rebuild the «cards without characteristics» list after catalog 324.

Reuses the row extraction from recount_missing_specs_322.py and writes the same columns into
research/missing-specifications-324/, plus a README that records what the mines-antitank batch
closed and what it deliberately did not touch.
"""
import csv  # noqa: F401
import io
import json
import sys
from collections import Counter
from pathlib import Path

import recount_missing_specs_322 as base

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/missing-specifications-324'
WAS = 737          # остаток после каталога 323

CLOSED = {
    'pdf198-school4-m4-at': '«Инж. боеприпасы иностр армий», печ. стр. 8 — ТТХ мины M4',
    'pdf198-school4-m5-at': '«Инж. боеприпасы иностр армий», печ. стр. 11 — ТТХ мины M5',
    'pdf198-school4-m56-at': '«Инж. боеприпасы иностр армий», печ. стр. 28 — ТТХ мины M56',
    'pdf198-school4-m93-hornet': '«Инж. боеприпасы иностр армий», печ. стр. 36 — ТТХ M93 WAM '
                                 '+ печ. стр. 34—35 — четыре типа семейства',
    'pdf198-school4-tellermine43': '«Инж. боеприпасы иностр армий», печ. стр. 124 — ТТХ '
                                   'T.-Mi.-Pilz43',
    'pdf198-school4-pap-mi44': '«Инж. боеприпасы иностр армий», печ. стр. 110 — ТТХ PAP.Mi.44',
    'pdf198-school4-hl-sp-mi-4672': '«Инж. боеприпасы иностр армий», печ. стр. 106 — ТТХ '
                                    'HL.Sp.Mi.4672',
    'pdf198-school4-dm50-training': '«Инж. боеприпасы иностр армий», печ. стр. 101 — ТТХ DM21 '
                                    'с оговоркой, что цифры не принадлежат DM50',
    'pdf198-school4-parm-dm58': '«Инж. боеприпасы иностр армий», печ. стр. 130 — ТТХ DM12 '
                                'с оговоркой, что цифры не принадлежат DM58',
    'pdf198-school4-ep-mkii': '«Инж. боеприпасы иностр армий», печ. стр. 211—212 — ТТХ E.P.Mk.II',
    'pdf198-school4-ep-mkv': '«Инж. боеприпасы иностр армий», печ. стр. 214 — ТТХ E.P.Mk.V',
    'pdf198-school4-gs-mkii': '«Инж. боеприпасы иностр армий», печ. стр. 216 — ТТХ G.S.Mk.II',
    'pdf198-school4-gs-mkiii': '«Инж. боеприпасы иностр армий», печ. стр. 218 — ТТХ G.S.Mk.III',
    'pdf198-school4-gs-mkiv': '«Инж. боеприпасы иностр армий», печ. стр. 225 — ТТХ G.S.Mk.IV',
    'pdf198-school4-gs-mkv': '«Инж. боеприпасы иностр армий», печ. стр. 227 — ТТХ G.S.Mk.V',
    'pdf198-school4-gs-mkvc': '«Инж. боеприпасы иностр армий», печ. стр. 228 — ТТХ G.S.Mk.Vc',
    'pdf198-school4-hawkins-mki': '«Инж. боеприпасы иностр армий», печ. стр. 230 — ТТХ '
                                  'No.75 Mk.I Hawkins',
    'pdf198-school4-hawkins-mkii': '«Инж. боеприпасы иностр армий», печ. стр. 232—233 — ТТХ '
                                   'No.75 Mk.II Hawkins',
    'pdf198-school4-strvmina-m41-47': '«Инж. боеприпасы иностр армий», печ. стр. 263 — ТТХ '
                                       'Stridsvagnsmina m/41-47',
    'pdf198-7-b5a136363fc3': '«Сборка Евгений Кравченко», лист 60 — блок ТТХ плаката Wz.37',
    'pdf198-7-fd87a2e1d5b5': '«Сборка Евгений Кравченко», лист 58 — блок ТТХ плаката ЛМГ',
}

READMES = {
    'eng-pdf-v7-118': '«Информационно-справочный материал 2025» — страница не указана, '
                      'локальной копии листа нет',
    'eng-pdf-v7-119': 'то же издание — страница не указана, локальной копии листа нет',
    'handbookref-ptm-l1-vr-6': '«Справочные данные: боеприпасы и взрыватели для БПЛА ВСУ» — '
                               'файла нет в репозитории',
    'handbookref-ptm-u-01': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-u-02': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-u-03': 'то же справочное издание — файла нет в репозитории',
    'handbookref-ptm-u-04': 'то же справочное издание — файла нет в репозитории',
    'mine-audit-v25-cn-type-84a': 'GlobalSecurity — файл качается из сети',
    'mine-audit-v25-cn-type-84b': 'bits.de, NRANEU/Army materiel databases — только сеть',
    'mine-audit-v25-cn-type-84c': 'bits.de, NRANEU/Army materiel databases — только сеть',
    'mine-audit-v25-de-riegelmine-44': 'archive.org, TM 9-1985-2 — файл качается из сети',
    'mine-audit-v25-fr-m-51': 'GlobalSecurity — файл качается из сети',
    'mine-audit-v25-fr-m-52': 'cat-uxo — только сеть',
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
    print('без характеристик', len(rows), '(было', WAS, 'после каталога 323)')
    print('закрыто в 324:', len(CLOSED))
    print('оставлено на сетевых источниках:', len(READMES))

    lines = ['# Карточки без раздела «Характеристики» — состояние после каталога 324', '',
             'Остаток после 323 был 737. В каталоге 324 таблицы получила 21 карточка группы '
             '`mines-antitank`, осталось ' + str(len(rows)) + '.', '',
             '## Что закрыто в 324 и по какому источнику', '']
    for card_id, note in CLOSED.items():
        lines.append('- `' + card_id + '` — ' + note)
    lines += ['', '## Почему 13 карточек группы остались без таблиц', '',
              'У них нет источника в репозитории: карточки ссылаются на справочное издание по '
              'боеприпасам для БПЛА, на GlobalSecurity, bits.de, archive.org, cat-uxo, на '
              '«Информационно-справочный материал 2025» без номера страницы. Ни один из этих '
              'файлов не лежит в проекте, а брать цифры из головы или переносить их с похожей '
              'мины нельзя.', '',
              '| Карточка | Источник карточки |', '| --- | --- |']
    for card_id, note in READMES.items():
        lines.append('| `' + card_id + '` | ' + note + ' |')
    lines += ['', '## Две карточки, где числа принадлежат не тому изделию', '',
              'DM50 и ÜPARM DM58 — учебные исполнения. Источник печатает цифры только для боевых '
              'мин DM21 и PARM HEAT DM12, поэтому в таблицах этих карточек первая строка — '
              'оговорка, а последняя — то, чем учебное исполнение отличается от боевого по '
              'тексту. Ни одна строка не выдана за характеристику учебной мины.', '',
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
