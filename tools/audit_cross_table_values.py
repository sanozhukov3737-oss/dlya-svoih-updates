#!/usr/bin/env python3
"""Compare parameters that repeat across several tables in the same card.

Many cards carry more than one table, because each source is kept as its own block instead of being
merged. That is deliberate, but it produces three different situations under one label:

* **units** — the same value written in another unit («54 мм» / «5,4 см», «100 г» / «0,1 кг»).
  Not a disagreement; just a formatting mismatch.
* **values** — genuinely different numbers for the same parameter («415 г» / «0,4 кг»,
  «121 мм» / «120 мм»). These are real source differences and must stay in the card, but the reader
  needs one place that lists them.
* **text** — the parameter is not numeric (material, colour, fuze list) or the cell carries a
  comment. Comparing those cells is meaningless; they are reported separately and then ignored.

Run without arguments to print the summary; `--markdown` writes the full report used by batch 377.

    python tools/audit_cross_table_values.py --markdown research/cross-table-377/README.md
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'

# базовые единицы: масса в граммах, длина в миллиметрах
UNITS = {'г': ('mass', 1.0), 'кг': ('mass', 1000.0), 'т': ('mass', 1000000.0),
         'мм': ('length', 1.0), 'см': ('length', 10.0), 'м': ('length', 1000.0),
         'км': ('length', 1000000.0)}
NUMBER = re.compile(r'(\d+(?:[.,]\d+)?)\s*(г|кг|т|мм|см|км|м)\b')


def paragraphs(body):
    return [block for block in body.split('\n\n') if block.strip()]


def parse_table(block):
    """Вернуть {параметр: [значения]} для markdown-таблицы или None, если это не таблица."""
    rows = [line for line in block.split('\n') if line.startswith('|')]
    if len(rows) < 3:
        return None
    if '---' not in rows[1]:
        return None
    values = collections.OrderedDict()
    for row in rows[2:]:
        cells = [cell.strip() for cell in row.strip('|').split('|')]
        if len(cells) < 2:
            continue
        key = re.sub(r'\s*\(.*?\)\s*', '', cells[0]).strip().lower()
        if not key:
            continue
        values.setdefault(key, []).append(cells[1])
    return values or None


def normalise(value):
    """Вернуть набор измерений [(длина|масса, базовое значение)] или None, если чисел нет."""
    found = []
    for match in NUMBER.finditer(value):
        amount = float(match.group(1).replace(',', '.'))
        kind, factor = UNITS[match.group(2)]
        found.append((kind, amount * factor))
    if not found:
        return None
    if len({kind for kind, _ in found}) > 1:
        return None          # «12 × 5,5 см» или «120 × 55 мм» — смешанные оси, сравнивать нельзя
    return found


def classify(values):
    measured = [normalise(value) for value in values]
    kinds = {tuple(kind for kind, _ in group) for group in measured if group}
    if any(group is None for group in measured) or len(kinds) > 1:
        return 'text'
    flattened = [tuple(round(number, 3) for _, number in group) for group in measured]
    if len(set(flattened)) == 1:
        return 'units'       # одно и то же число, разное написание
    return 'values'


VARIANT_MARKERS = ('исполнение', 'исполнения', 'вариант', 'модификация')


def variant_card(card, tables_with_heading):
    """Карточка описывает несколько исполнений, поэтому её таблицы и должны различаться."""
    title = card['title'].lower()
    if 'family' in card['id'].lower() or 'family' in title or 'семейств' in title:
        return True
    headings = [heading.lower() for heading, _ in tables_with_heading if heading]
    if len(headings) >= 3 and any(marker in heading for heading in headings
                                  for marker in VARIANT_MARKERS):
        return True
    if len(headings) >= 3 and len({heading for heading in headings}) == len(headings):
        # каждая таблица под своим заголовком с номером страницы/слайда источника
        return all(any(token in heading for token in ('стр.', 'слайд', 'лист', 'вариант', 'исполн'))
                   for heading in headings)
    return False


def audit(cards):
    problems = {'values': [], 'units': [], 'text': [], 'variants': []}
    for card in cards:
        with_heading = []
        heading = None
        for block in paragraphs(card['body']):
            if block.startswith('##'):
                heading = block.lstrip('# ').strip()
            elif (parsed := parse_table(block)) is not None:
                with_heading.append((heading, parsed))
        tables = [parsed for _, parsed in with_heading]
        if len(tables) < 2:
            continue
        if variant_card(card, with_heading):
            problems['variants'].append({'cardId': card['id'], 'title': card['title'],
                                         'tables': len(tables)})
            continue
        repeats = collections.Counter(key for table in tables for key in table)
        for key, count in sorted(repeats.items()):
            if count < 2:
                continue
            groups = [table[key] for table in tables if key in table]
            verdict = classify([value for group in groups for value in group])
            problems[verdict].append({
                'cardId': card['id'], 'title': card['title'], 'parameter': key,
                'occurrences': groups})
    return problems


def summarise(problems, cards_total):
    cards = {item['cardId'] for kind in problems for item in problems[kind]}
    lines = [
        '# Пары одинаковых параметров в разных таблицах одной карточки', '',
        'Отчёт сгенерирован `tools/audit_cross_table_values.py`.', '',
        '| | |', '| --- | --- |',
        '| Карточек в каталоге | %d |' % cards_total,
        '| Карточек с пересечением параметров | %d |' % len(cards),
        '| Совпадает после пересчёта единиц | %d |' % len(problems['units']),
        '| **Числа разные** | **%d** |' % len(problems['values']),
        '| Не числа (материал, окраска, списки) | %d |' % len(problems['text']),
        '| Карточек-семейств с несколькими исполнениями (пропущены) | %d |'
        % len(problems['variants']),
        '',
    ]
    return lines


def report(problems, cards_total):
    lines = summarise(problems, cards_total)
    lines += ['## Числа действительно расходятся', '',
              'Оба значения остаются в карточке: источники разные, сводить их в среднее нельзя.', '']
    by_card = collections.defaultdict(list)
    for item in problems['values']:
        by_card[(item['cardId'], item['title'])].append(item)
    for (card_id, title), items in sorted(by_card.items()):
        lines.append('### `%s` — %s' % (card_id, title))
        lines.append('')
        lines.append('| Параметр | Значения по таблицам |')
        lines.append('| --- | --- |')
        for item in items:
            joined = ' · '.join(' / '.join(group) for group in item['occurrences'])
            lines.append('| %s | %s |' % (item['parameter'], joined))
        lines.append('')
    lines += ['## Одно и то же в разных единицах', '',
              'Расхождения нет, но формулировку в карточке стоит выровнять.', '']
    for item in problems['units'][:40]:
        joined = ' · '.join(' / '.join(group) for group in item['occurrences'])
        lines.append('- `%s` — %s: %s' % (item['cardId'], item['parameter'], joined))
    if len(problems['units']) > 40:
        lines.append('- … ещё %d' % (len(problems['units']) - 40))
    return lines


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--markdown', help='куда записать полный отчёт')
    parser.add_argument('--quiet', action='store_true')
    args = parser.parse_args()

    data = json.loads(CATALOG.read_text(encoding='utf-8'))
    problems = audit(data['cards'])
    summary = summarise(problems, len(data['cards']))
    if not args.quiet:
        print('\n'.join(summary[4:]))
    if args.markdown:
        target = Path(args.markdown)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('\n'.join(report(problems, len(data['cards']))) + '\n', encoding='utf-8')
        print('отчёт: %s' % target)
    return 0


if __name__ == '__main__':
    sys.exit(main())
