#!/usr/bin/env python3
"""Fix year-as-mass cells, self-repeating values and one shifted table (catalog 392).

Three defects found while checking that the unit of a value matches its parameter.

## A. Год, превратившийся в массу — 2 карточки

`pdf198-school5-fab-250m62` and `pdf198-school5-rbk-500u` carry «Принята на вооружение | 1,962 кг»
and «… | 1,987 кг». Their own description says «принято на вооружение в 1962 г.» и «в 1987 г.».
The year was read as a decimal mass. Fixed to «1962 г.» and «1987 г.» — the wording the description
already uses.

## B. Значение, повторяющее сам параметр — 12 карточек

| Строка | Карточек |
| --- | --- |
| «Осветительный состав | Осветительный состав» | 11 |
| «Резиновые элементы | Резиновые элементы» | 1 |

The value cell repeats the parameter and says nothing. The source of these cards (TM 43-0001-28) is
not in the repository, so the missing value cannot be recovered; the row is removed and the card gets
a note saying exactly that — the row was a leftover of the first transcription, not a fact.

## C. Сдвинутая таблица «По источнику» — 1 карточка

`pdf198-school5-rbk-500u`, page 39 of «Авиабоеприпасы» prints two columns of parameters side by side
(РБК on the left, ОФАБ-50УД on the right) and fills only two of them:

```
Масса РБК, кг      520
Кол-во БЭ, кг      10
```

The transcription turned the neighbouring parameter names into values:

| Было | Стало |
| --- | --- |
| Масса РБК, кг → Масса ОФАБ-50УД, кг | Масса РБК, кг → 520 |
| Диаметр корпуса РБК, мм → Снаряжение ОФАБ-50УД | Кол-во БЭ, кг → 10 (так напечатано в источнике) |
| Длина РБК, мм → Диаметр ОФАБ-50УД, мм | остальные поля пусты в источнике |
| Взрыватель РБК → Взрыватель ОФАБ-50УД | |

The note under the table already claimed «приведены только заполненные поля» — which was untrue for
this table. Now it is true.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, write_short_report

VERSION = 392
SQLITE_PIN = (3, 45, 1)

YEAR_FIXES = {
    'pdf198-school5-fab-250m62': ('| Принята на вооружение | 1,962 кг |',
                                   '| Принята на вооружение | 1962 г. |', '1,962 кг'),
    'pdf198-school5-rbk-500u': ('| Принята на вооружение | 1,987 кг |',
                                '| Принята на вооружение | 1987 г. |', '1,987 кг'),
}

REPEAT_NOTE = ('Строка «%s» из первичной выгрузки повторяла название параметра вместо значения и '
               'удалена: она ничего не сообщала. Значение в доступных материалах не приведено; '
               'источник этой карточки в проект не передан, поэтому восстановить его нельзя.')

RBK_TABLE_OLD = """| Параметр | Значение |
| --- | --- |
| Масса РБК, кг | Масса ОФАБ-50УД, кг |
| Диаметр корпуса РБК, мм | Снаряжение ОФАБ-50УД |
| Длина РБК, мм | Диаметр ОФАБ-50УД, мм |
| Взрыватель РБК | Взрыватель ОФАБ-50УД |"""

RBK_TABLE_NEW = """| Параметр | Значение |
| --- | --- |
| Масса РБК, кг | 520 |
| Кол-во БЭ, кг | 10 |

В источнике на этой странице напечатаны только эти два значения; остальные графы (масса и диаметр
БЭ, диаметр и длина РБК, взрыватели) оставлены пустыми. Строка «Кол-во БЭ, кг» приведена так, как
напечатана в источнике, вместе с единицей измерения."""


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {card['id']: card for card in data['cards']}

    # --- A: год вместо массы
    for cid, (old, new, marker) in YEAR_FIXES.items():
        card = cards[cid]
        if marker not in card['body']:
            raise RuntimeError('%s: не найден %s' % (cid, marker))
        card['body'] = card['body'].replace(old, new)
        print('%-30s год восстановлен: %s' % (cid, new.split('|')[2].strip()))

    # --- B: значение, равное параметру
    from apply_historical_mines_304 import insert_before_notes
    repeated = 0
    for card in data['cards']:
        blocks = [block.strip() for block in card['body'].split(PARA) if block.strip()]
        removed = []
        for index, block in enumerate(blocks):
            if not block.startswith('|'):
                continue
            lines = block.split(NL)
            kept = lines[:2]
            for line in lines[2:]:
                cells = [cell.strip() for cell in line.strip('|').split('|')]
                if len(cells) >= 2 and cells[1].lower() == cells[0].lower():
                    removed.append(cells[0])
                    continue
                kept.append(line)
            blocks[index] = NL.join(kept)
        if removed:
            notes = PARA.join(REPEAT_NOTE % name for name in removed)
            card['body'] = insert_before_notes(PARA.join(blocks) + NL,
                                               ['## Примечания', notes])
            repeated += len(removed)
    print('строк, повторявших параметр, удалено: %d' % repeated)

    # --- C: сдвинутая таблица РБК-500У
    rbk = cards['pdf198-school5-rbk-500u']
    if RBK_TABLE_OLD not in rbk['body']:
        raise RuntimeError('РБК-500У: сдвинутая таблица не найдена')
    rbk['body'] = rbk['body'].replace(RBK_TABLE_OLD, RBK_TABLE_NEW)
    print('%-30s таблица по источнику восстановлена' % 'pdf198-school5-rbk-500u')

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'yearsFixed': len(YEAR_FIXES), 'repeatedRemoved': repeated, 'tablesRestored': 1,
              'catalogVersion': VERSION, 'cards': len(data['cards']),
              'shortArticlesLeft': len(short)}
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
