#!/usr/bin/env python3
"""Read the per-item specification blocks from «Авиабоеприпасы».

The document prints, for each item, a heading with its designation followed by a run of
parameter lines with the value underneath:

    80-мм НАРС с осколочно-фугасной боевой частью С-8ОФ
    Масса, кг
    Снаряжение
    гекфол
    Взрыватель
    В-8, ВУ-В8

Some cells are empty in the source itself — the card for such an item gets only the fields the
document actually filled, and the note says so.

Dry run by default.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Авиабоеприпасы..pdf'
CATALOG = ROOT / 'content/catalog.json'

PARAMS = [
    'Масса, кг', 'Масса снаряжения, кг', 'Масса снаряж., кг', 'Масса БЧ, кг',
    'Масса БЧ/снаряжения, кг', 'Масса РБК, кг', 'Масса заряда, кг', 'Масса ВВ в заряде',
    'Масса ВВ головной БЧ, кг', 'Масса ВВ средней БЧ, кг', 'Масса ВВ хвостовой БЧ, кг',
    'Масса головной БЧ, кг', 'Масса средней БЧ, кг', 'Масса хвостовой БЧ, кг',
    'Масса центр. заряда, кг', 'Масса вторичн. заряда, кг', 'Масса БЭ, кг', 'Масса, т',
    'Длина, мм', 'Длина ракеты/БЧ, мм', 'Длина РБК, мм', 'Длина бомбы, мм', 'Длина БЧ, мм',
    'Длина БЭ, мм', 'Диаметр, мм', 'Диаметр корпуса, мм', 'Диаметр корпуса РБК, мм',
    'Диаметр РБК, мм', 'Диаметр БЭ, мм', 'Калибр, мм', 'Снаряжение', 'Снаряжение БЭ',
    'Взрыватель', 'Взрыватель РБК', 'Взрыватель БЭ', 'Радиус сплошного',
]
PARAMS.sort(key=len, reverse=True)
PARAM_SET = set(PARAMS)


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def blocks(pages):
    """Yield (page, designation line, [lines after it])."""
    for index, page in enumerate(pages):
        lines = [line.strip() for line in page.split('\n')]
        start = None
        for position, line in enumerate(lines):
            if start is not None:
                # A new heading starts where a non-parameter line follows a filled block.
                continue
        # simpler: split on lines that are not parameters or values
        current, collected = None, []
        for line in lines:
            if not line or line.startswith('-') or line.isdigit():
                continue
            if line in PARAM_SET:
                collected.append(line)
                continue
            if collected and len(line) < 90 and not re.match(r'^[А-ЯЁ][а-яё]+ [а-яё]', line):
                collected.append(line)
                continue
            if current:
                yield index + 1, current, collected
            current, collected = line, []
        if current:
            yield index + 1, current, collected


def pairs(lines):
    """Parameter followed by its value; a value may be missing in the source."""
    result, index = [], 0
    while index < len(lines):
        name = lines[index]
        if name not in PARAM_SET:
            index += 1
            continue
        value = ''
        if index + 1 < len(lines) and lines[index + 1] not in PARAM_SET:
            value = lines[index + 1]
            index += 2
        else:
            index += 1
        if value:
            result.append((name, re.sub(r'(\d)\.(\d)', r'\1,\2', value)))
    return result


def card_key(title):
    return re.split(r'[—(]', title)[0].strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path)
    parser.add_argument('--limit', type=int, default=6)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [doc[i].get_text() for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))

    entries = []
    for page, heading, collected in blocks(pages):
        found = pairs(collected)
        if len(found) >= 2:
            entries.append({'page': page, 'heading': norm(heading), 'facts': found})

    matched, unmatched = [], []
    for card in catalog['cards']:
        key = card_key(card['title'])
        if len(key) < 3:
            continue
        for entry in entries:
            if key in entry['heading']:
                matched.append({'cardId': card['id'], 'title': card['title'],
                                'page': entry['page'], 'heading': entry['heading'],
                                'bodyCharacters': len(card['body']),
                                'hasTable': '## Характеристики' in card['body'],
                                'facts': entry['facts']})
                break

    print(f'блоков в документе: {len(entries)} | сопоставлено карточек: {len(matched)}')
    for row in matched[:args.limit]:
        print(f"\n--- {row['cardId']} | {row['heading'][:60]} | стр.{row['page']}")
        for name, value in row['facts']:
            print(f'      {name:34s} {value}')
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({'matched': matched}, ensure_ascii=False, indent=2) + '\n',
                               encoding='utf-8')
        print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
