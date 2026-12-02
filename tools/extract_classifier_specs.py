#!/usr/bin/env python3
"""Extract ТТХ rows for catalog cards from the owner-supplied «Классификатор боеприпасов».

Dry run only: prints what would be written. Nothing is changed.

The document lists, for each round, a block of rows:

    Наименование | Индекс | Элементы конструкции | Материал | Масса, кг |
    Категория опасности | Метод утилизации

with empty cells collapsed, so the text is a linear run of names and values. This script
pulls the block that follows the card's own heading and reads the fields that are actually
present: индексы выстрела/снаряда/взрывателя, их массы, снаряжение, метательный заряд,
капсюль, категория опасности и метод утилизации.

Usage:
    uv run --with pymupdf python tools/extract_classifier_specs.py --limit 10
    uv run --with pymupdf python tools/extract_classifier_specs.py --report build/classifier-specs.json
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Классификатор боеприпасов (1) (1).pdf'
CATALOG = ROOT / 'content/catalog.json'
HEADER = re.compile(r'Наименование\s+Индекс\s+Элементы\s+кон-?\s?струкции')
HEADER_END = re.compile(r'Метод\s+ути-?\s?лизации')
MASS = r'(\d+[.,]\d+)'
CATEGORIES = ('Особо опасный', 'Наименее опасный', 'Опасный', 'Ср. восплам.', 'Малooпасный')


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip()


MUNITION = re.compile(r'(патрон|выстрел|снаряд|мина|бомба|заряд|кассета|ракета)', re.I)
FUZE_WORDS = re.compile(r'(взрыватель|втулка|капсюль|запал|детонатор|трубка|воспламенитель)', re.I)


def is_munition(title):
    """Only rounds, shells and bombs: a fuze is named inside a round table, not its own."""
    return bool(MUNITION.search(title)) and not FUZE_WORDS.search(title)


def caliber(text):
    """`30-мм`, `76-мм`, `122-мм`, `14,5-мм` — the number that must agree on both sides."""
    found = re.search(r'(\d+(?:[.,]\d+)?)\s*-?\s*мм', text)
    return found.group(1).replace(',', '.') if found else None


def block_for(pages, key):
    """Text from the card's heading up to the next rows header."""
    for index, page in enumerate(pages):
        position = page.find(key)
        if position < 0:
            continue
        tail = page[position + len(key):]
        header = HEADER.search(tail)
        if header is None:
            continue
        rest = tail[header.end():]
        # The column list ends with «Метод утилизации», which may be hyphenated.
        end = HEADER_END.search(rest)
        body = rest[end.end():] if end else rest
        nxt = HEADER.search(body)
        if nxt:
            body = body[:nxt.start()]
        return index + 1, norm(body)
    return None, None


def first(pattern, text):
    found = re.search(pattern, text)
    return found.group(1) if found else None


def parse(body):
    """Read the fields the block actually contains; absent ones stay None."""
    facts = {}
    facts['выстрел_индекс'] = first(r'Выстрел\s+(\S+)', body)
    if facts['выстрел_индекс'] in ('-', '–'):
        facts['выстрел_индекс'] = None
    shot = re.search(r'Выстрел\s+(\S+)\s+(?:-\s+-\s+)?' + MASS + r'\s+(.*?)(?:\s(?:Подрыв|Разборка)|$)',
                     body)
    if shot:
        facts['выстрел_масса'] = shot.group(2).replace(',', '.')
        category = re.sub(r'\s+', ' ', shot.group(3)).strip(' -')
        if category:
            facts['категория_опасности'] = category
    facts['снаряд_индекс'] = first(r'Снаряд\s+(\S+)', body)
    снаряжение = re.search(r'Снаряжение\s+([А-ЯA-Zа-яa-z0-9\-+.,() ]+?)\s+' + MASS, body)
    if снаряжение:
        facts['снаряжение'] = снаряжение.group(1).strip()
        facts['снаряд_масса'] = снаряжение.group(2).replace(',', '.')
    facts['взрыватель_индекс'] = first(r'Взрыватель\s+([А-ЯA-Zа-яa-z0-9\-]+)', body)
    if facts['взрыватель_индекс'] in ('-', '–'):
        facts['взрыватель_индекс'] = None
    charge = re.search(r'Метательный заряд\s+(\S+)\s+Порох\s+([^\d]+?)\s+' + MASS, body)
    if charge:
        facts['метательный_заряд'] = charge.group(1)
        facts['порох'] = charge.group(2).strip()
        facts['заряд_масса'] = charge.group(3).replace(',', '.')
    primer = re.search(r'Капсюль-?\s?воспламенитель\s+([А-ЯA-Z0-9][А-ЯA-Z0-9\-—]*(?:\s+или\s+[А-ЯA-Z0-9][А-ЯA-Z0-9\-—]*)?)', body)
    if primer:
        facts['капсюль'] = primer.group(1).strip()
    facts['метод_утилизации'] = 'Подрыв' if 'Подрыв' in body else ('Разборка' if 'Разборка' in body else None)
    return {k: v for k, v in facts.items() if v}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=10)
    parser.add_argument('--report', type=Path)
    parser.add_argument('--min-body', type=int, default=620)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [norm(doc[i].get_text()) for i in range(doc.page_count)]

    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    thin = [c for c in catalog['cards'] if len(c['body']) < args.min_body]
    extracted, missing, rejected, skipped = [], [], [], []
    for card in thin:
        if not is_munition(card['title']):
            skipped.append(card['id'])
            continue
        key = card_key(card['title'])
        if len(key) < 3:
            missing.append(card['id'])
            continue
        page, body = block_for(pages, key)
        if body is None:
            missing.append(card['id'])
            continue
        facts = parse(body)
        if not facts:
            missing.append(card['id'])
            continue
        # Guard against a block belonging to the previous table: the heading on the card
        # and the block must share the caliber, and the block must start with a shot row.
        expected = caliber(card['title'])
        actual = caliber(body[:120])
        looks_like_block = re.match(r'\s*(Выстрел|Патрон|Снаряд|Мина|Бомба)', body) is not None
        if expected and actual and expected != actual:
            rejected.append({'cardId': card['id'], 'reason': 'caliber',
                             'expected': expected, 'found': actual, 'page': page})
            continue
        if not looks_like_block:
            rejected.append({'cardId': card['id'], 'reason': 'block-start',
                             'head': body[:60], 'page': page})
            continue
        extracted.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                          'bodyCharacters': len(card['body']), 'facts': facts})

    print(f'тонких карточек: {len(thin)} | извлечено: {len(extracted)} | '
          f'без данных: {len(missing)} | отклонено: {len(rejected)} | '
          f'не боеприпас: {len(skipped)}')
    for row in rejected[:5]:
        print('   отклонено:', row)
    for row in extracted[:args.limit]:
        print(f"\n--- {row['cardId']} | {row['title'][:52]} (стр. {row['page']}, было {row['bodyCharacters']})")
        for name, value in row['facts'].items():
            print(f'      {name:20s} {value}')
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({'extracted': extracted, 'missing': missing,
                                           'rejected': rejected, 'skipped': skipped,
                                           'minBody': args.min_body},
                                          ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'\nотчёт: {args.report} ({len(extracted)} карточек)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
