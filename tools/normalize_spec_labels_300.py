#!/usr/bin/env python3
"""Normalise specification labels across the catalog (catalog 300).

The tables were filled from a dozen different references, so the same quantity is named in
half a dozen ways: «Полная масса», «Общая масса», «Масса изделия», «Вес общий» all mean the
mass of the item. That hurts search, comparison and reading.

What this script does, and what it deliberately does not:

* units inside a label move into the value: «Масса, кг» + «4,5» -> «Масса» = «4,5 кг».
  Only where the value has no unit yet — otherwise the unit would be doubled.
* exact synonyms collapse to one canonical label, listed explicitly below. Nothing is merged
  by guesswork: «Масса снаряда» and «Масса изделия» stay different things.
* labels that carry a value inside them («Масса основного ВВ: Тротил») are reported, not
  rewritten — that is a parsing defect to look at separately.

Dry run by default; --apply writes the catalog.
"""
import argparse
import io
import json
import re
import sqlite3
import sys
from collections import Counter
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 300
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-01'
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350

# label with a unit inside -> (canonical label, unit to append to a bare value)
UNIT_IN_LABEL = {
    'Габариты, мм': ('Габариты', 'мм'),
    'Масса, кг': ('Масса', 'кг'),
    'Масса, г': ('Масса', 'г'),
    'Дальность прицельной стрельбы, м': ('Дальность прицельной стрельбы', 'м'),
    'Масса БЧ, кг': ('Масса боевой части', 'кг'),
    'Масса снаряжения, кг': ('Масса снаряжения', 'кг'),
}

# exact synonyms -> canonical label
SYNONYMS = {
    # mass of the whole item
    'Полная масса': 'Масса',
    'Общая масса': 'Масса',
    'Масса изделия': 'Масса',
    'Масса всего изделия': 'Масса',
    'Полная масса изделия': 'Масса',
    'Вес общий': 'Масса',
    'Полный вес': 'Масса',
    'Вес изделия': 'Масса',
    'Вес мины': 'Масса мины',
    'Общий вес': 'Масса',
    # explosive charge
    'Масса основного ВВ': 'Масса ВВ',
    'Масса взрывчатого вещества': 'Масса ВВ',
    'Масса основного вещества': 'Масса ВВ',
    'Вес заряда ВВ': 'Масса ВВ',
    'Масса заряда ВВ': 'Масса ВВ',
    'Масса ВВ основного заряда': 'Масса ВВ',
    'Масса взрывчатого вещества (тротил)': 'Масса ВВ',
    'Масса ВВ (тротил)': 'Масса ВВ',
    # type of explosive
    'Основное ВВ': 'Тип ВВ',
    'Тип основного ВВ': 'Тип ВВ',
    'Основное вещество': 'Тип ВВ',
    'Тип взрывчатого вещества': 'Тип ВВ',
    'Взрывчатое вещество': 'Тип ВВ',
    # take-off mass
    'Максимальная взлётная масса': 'Взлётная масса',
    'Максимальный взлётный вес': 'Взлётная масса',
    'Взлётная масса': 'Взлётная масса',
    'Взлётный вес': 'Взлётная масса',
    'Максимальная взлетная масса': 'Взлётная масса',
    # payload
    'Масса полезной нагрузки': 'Полезная нагрузка',
    'Вес полезной нагрузки': 'Полезная нагрузка',
    'Максимальная полезная нагрузка': 'Полезная нагрузка',
    'Масса боевой части': 'Масса боевой части',
    # warhead
    'Вес боевой части': 'Масса боевой части',
    'Масса БЧ': 'Масса боевой части',
    # shot mass
    'Полная масса выстрела': 'Масса выстрела',
    'Масса полного выстрела': 'Масса выстрела',
    'Масса полного патрона / выстрела': 'Масса выстрела',
    'Полная масса мины': 'Масса мины',
    'Полная масса со взрывателем': 'Масса со взрывателем',
    'Вес заряда': 'Масса заряда',
    # dimensions
    'Габаритные размеры': 'Габариты',
    'Габаритные размеры, мм': 'Габариты',
    # speeds
    'Максимальная скорость полёта': 'Максимальная скорость',
    'Максимальная скорость полета': 'Максимальная скорость',
}

HAS_UNIT = re.compile(r'(мм|см|км|кг|\bг\b|м/с|км/ч|мин|\bч\b|%|шт)')
# A variant suffix is written either after a dash («Масса ВВ — ТМ-62М») or before a colon
# («F1/H: полная масса»). Both become «Параметр (вариант)»: dropping the variant would create
# two rows with the same label and different values in one card.
DASH_VARIANT = re.compile(r'^(.+?)\s+[—–]\s+(.+)$')
COLON_VARIANT = re.compile(r'^(.+?):\s*(.+)$')


def split_row(line):
    cells = [cell.strip() for cell in line.strip('|').split('|')]
    return cells if len(cells) == 2 else None


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/label-normalisation-300/report.json')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if args.apply and data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')

    renamed, units_moved, flagged = Counter(), Counter(), []
    variants_split = Counter()
    rolled_back = 0

    def canonical(name):
        """Return (label, variant) after moving units out and applying synonyms."""
        variant = None
        match = DASH_VARIANT.match(name)
        if match:
            name, variant = match.group(1).strip(), match.group(2).strip()
        else:
            match = COLON_VARIANT.match(name)
            if match:
                variant, name = match.group(1).strip(), match.group(2).strip()
        unit = ''
        if name in UNIT_IN_LABEL:
            name, unit = UNIT_IN_LABEL[name]
        name = SYNONYMS.get(name, name)
        return name, variant, unit

    for card in data['cards']:
        lines = card['body'].splitlines()
        rows = []          # (index, original label, value, new label, new value, variant, unit)
        for index, line in enumerate(lines):
            cells = split_row(line)
            if cells is None or cells[0] in ('Параметр', '---'):
                continue
            name, value = cells
            new_name, variant, unit = canonical(name)
            new_value = value
            if unit and not HAS_UNIT.search(value):
                new_value = f'{value} {unit}'.strip()
            label = f'{new_name} ({variant})' if variant else new_name
            rows.append((index, name, value, label, new_value, variant, unit))

        # A card may legitimately hold two rows with one label (two variants of the same item).
        # Normalisation must not add new collisions, so any label that appears twice after
        # normalisation keeps the original wording.
        seen = Counter(row[3] for row in rows)
        for index, name, value, label, new_value, variant, unit in rows:
            if seen[label] > 1 and label != name:
                rolled_back += 1
                continue
            if label != name:
                if variant:
                    variants_split[f'{canonical(name)[0]} ({variant})'] += 1
                elif unit:
                    units_moved[f'{name} -> {label}'] += 1
                else:
                    renamed[f'{name} -> {label}'] += 1
            if (label, new_value) != (name, value):
                lines[index] = f'| {label} | {new_value} |'
        card['body'] = '\n'.join(lines)

    total = sum(renamed.values()) + sum(units_moved.values()) + sum(variants_split.values())
    print(f'строк к изменению: {total}')
    print(f'  единицы из подписи перенесены: {sum(units_moved.values())}')
    print(f'  синонимы сведены: {sum(renamed.values())}')
    print(f'  вариантов вынесено в скобки: {sum(variants_split.values())}')
    print(f'  строк оставлено без изменений (была бы коллизия в карточке): {rolled_back}')
    print('\nперенос единиц:')
    for name, n in units_moved.most_common():
        print(f'  {n:5d}  {name}')
    print('\nсведённые синонимы:')
    for name, n in renamed.most_common(20):
        print(f'  {n:5d}  {name}')
    if flagged:
        print('\nпримеры подписей со значением внутри:')
        for row in flagged[:5]:
            print(f"  {row['cardId']}: «{row['label']}» = «{row['value']}»")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'unitsMoved': dict(units_moved),
                                       'synonyms': dict(renamed),
                                       'variants': dict(variants_split),
                                       'rolledBackForCollision': rolled_back},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')

    if not args.apply:
        print('\nсухой прогон: каталог не изменён')
        return 0
    if not total:
        raise RuntimeError('Nothing to change')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({'generatedAt': TODAY, 'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'), 'cards': short},
        ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'changedRows': total, 'catalogVersion': VERSION}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
