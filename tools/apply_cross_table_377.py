#!/usr/bin/env python3
"""Give every real cross-source disagreement its own section (catalog 377).

`tools/audit_cross_table_values.py` finds 480 parameter names that repeat across the tables of one
card. Only part of them are disagreements, and the audit splits them by nature:

* 278 are not numbers at all (material, colour, fuze lists) — comparing them says nothing;
* 114 are the same value in another unit or another rounding («100 г» / «0,1 кг»);
* 88 are different numbers, and even those are not one thing.

This batch works on the third group. Three cases had to be separated before anything was written:

**Different variants, not a conflict.** In family cards each table belongs to its own model:
`ordnance-v29-ga-0537` has nine tables for nine 105 mm rounds, `pptx-v166-uabk-family` has one per
calibre, `uavref-ibm-3` has «Исполнение с зарядом ТГ-40» and «Исполнение с пробитием 20 мм», and
`pdf198-8-69df8cdc7aa4` compares a small electric interceptor with a large jet one. Their numbers are
*supposed* to differ, so these cards get nothing.

**Genuine conflicts.** The same item, two sources, different numbers — the section «Расхождения
источников» lists the parameter and what each source prints. Nothing is averaged or dropped.

**Tables attached to the wrong item.** Four cards carry a block that cannot describe their own
subject, and those are named instead of being silently repaired:

* `ref-v9-mvch62` — МВЧ-62 is a *fuze* (Пермь, 2017: 0,9 кг, 145 × 90 мм), but the «Инж.
  боеприпасы иностр армий» block under it prints 8,57 кг, 316 × 84 мм — that is the ТМ-62П mine
  table, the same one that stands in `ref-v8-tm-62p`;
* `pdf198-7-7b016e016447` — МУВ-2 is a fuze (43 г, корпус 12,3 мм), while the book block gives
  3,0 кг and 100 мм;
* `pdf198-7-a2d443a53704` — T.Mi.Z.42 is a fuze (22 мм), while the first table gives 5,5 кг and
  320 мм, i.e. the mine it was screwed into;
* `eng-ozm-72` — «диаметр корпуса 1020 мм» in the book block against 110 мм elsewhere; the mine's
  body is about 108 мм, so the printed value is a typo or an OCR slip of «102,0».

The data stays as printed in all four cases; the card only says so.
"""
import argparse
import collections
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, PARA, insert_before_notes, write_short_report
from audit_cross_table_values import classify, parse_table

VERSION = 377
SQLITE_PIN = (3, 45, 1)

# карточки, где одно и то же изделие описано несколькими источниками с разными числами
CONFLICT_IDS = (
    'eng-mm-1', 'eng-mon-50', 'eng-ozm-72', 'eng-pfm-1', 'eng-ptm-3', 'eng-pmn-2',
    'mine-audit-v25-yu-pmr-2', 'ordnance-v29-ga-0113', 'ref-v8-dm77', 'ref-v8-pmn-4',
    'ref-v8-pomz-2', 'ref-v8-pomz-2m', 'ref-v8-tm-46', 'ref-v8-tm-57', 'ref-v8-tm-62p',
    'grenade-f1-soviet', 'ordnance-v27-pg-7vl',
)

# карточки, где блок описывает не то изделие, к которому подключён
MISATTACHED = {
    'ref-v9-mvch62': ('МВЧ-62 — это взрыватель. Блок «По справочнику «Инженерные боеприпасы '
                      'иностранных армий»» печатает 8,57 кг, 316 × 84 мм и взрыватель ВПТМ-80П — '
                      'это таблица мины ТМ-62П, и она же стоит в карточке ТМ-62П. Собственные '
                      'значения взрывателя даны блоком по учебному пособию (Пермь, 2017): 0,9 кг, '
                      '145 × 90 мм. Оба блока оставлены как напечатаны, но первый к МВЧ-62 не '
                      'относится.'),
    'pdf198-7-7b016e016447': ('МУВ-2 — взрыватель: 43 г и корпус 12,3 мм. Блок «По справочнику '
                              '«Инженерные боеприпасы иностранных армий»» даёт 3,0 кг тротила '
                              '325 г и корпус 100 мм — это характеристики мины, в которую '
                              'взрыватель вворачивался, а не самого взрывателя.'),
    'pdf198-7-a2d443a53704': ('T.Mi.Z.42 — взрыватель: по листу плаката 22 мм и 51,2 мм. Первая '
                              'таблица карточки даёт 5,5 кг, 320 мм и 90 мм — это мина, в которую '
                              'он устанавливался, а не взрыватель.'),
    'eng-ozm-72': ('В блоке по справочнику «Инженерные боеприпасы иностранных армий» напечатано '
                   '«диаметр корпуса 1020 мм». При остальных 110 мм в этой же карточке (10,8 см по '
                   'памятке) это опечатка или сбой распознавания «102,0 мм». Значение оставлено '
                   'как в источнике и не заменено.'),
}


def short_label(heading):
    """Заголовок раздела -> подпись раздела в таблице расхождений."""
    if not heading:
        return 'Таблица без заголовка'
    text = heading.strip()
    if text in ('Характеристики', 'Дополнительные характеристики'):
        return 'Таблица «%s»' % text
    return text


def tables_with_heading(body):
    heading, out = None, []
    for block in body.split('\n\n'):
        block = block.strip()
        if block.startswith('##'):
            heading = block.lstrip('# ').strip()
        elif block.startswith('|'):
            parsed = parse_table(block)
            if parsed:
                out.append((heading, parsed))
    return out


def conflicts_of(body):
    """[(параметр, [(подпись источника, значение)])] только для реально разных чисел."""
    tables = tables_with_heading(body)
    repeats = collections.Counter(key for _, table in tables for key in table)
    result = []
    for key, count in repeats.items():
        if count < 2:
            continue
        groups = [(heading, table[key]) for heading, table in tables if key in table]
        values = [value for _, group in groups for value in group]
        if classify(values) != 'values':
            continue
        result.append((key, [(short_label(heading), ' / '.join(group))
                             for heading, group in groups]))
    return sorted(result)


def section(rows):
    lines = ['## Расхождения источников', '',
             'Одно и то же изделие описано несколькими источниками, и их числа не совпадают. '
             'Ни одно значение не усреднено и не отброшено: в карточке остаются оба, ниже — какие '
             'именно и в каком разделе карточки.', '',
             '| Параметр | Раздел карточки | Значение |', '| --- | --- | --- |']
    for key, groups in rows:
        for label, value in groups:
            lines.append('| %s | %s | %s |' % (key, label, value))
    return '\n'.join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}

    missing = [cid for cid in CONFLICT_IDS + tuple(MISATTACHED) if cid not in cards]
    if missing:
        raise RuntimeError('нет карточек: ' + ', '.join(missing))
    done = [cid for cid in CONFLICT_IDS + tuple(MISATTACHED)
            if '## Расхождения источников' in cards[cid]['body']]
    if done:
        raise RuntimeError('раздел уже есть: ' + ', '.join(done))

    written = 0
    for cid in CONFLICT_IDS:
        card = cards[cid]
        rows = conflicts_of(card['body'])
        if not rows:
            print('%-30s пропущена: расхождений не найдено' % cid)
            continue
        blocks = [section(rows)]
        if cid in MISATTACHED:
            blocks += ['## Таблица подключена не к тому изделию', MISATTACHED[cid]]
        card['body'] = insert_before_notes(card['body'], blocks)
        written += 1
        print('%-30s параметров: %d%s' % (cid, len(rows),
                                          ' + пометка' if cid in MISATTACHED else ''))
    for cid, text in MISATTACHED.items():
        if cid in CONFLICT_IDS:
            continue
        card = cards[cid]
        card['body'] = insert_before_notes(
            card['body'], ['## Таблица подключена не к тому изделию', text])
        written += 1
        print('%-30s только пометка' % cid)

    print('карточек изменено:', written)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'cards': written, 'shortArticlesLeft': len(short),
              'catalogVersion': VERSION, 'totalCards': len(data['cards'])}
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
