#!/usr/bin/env python3
"""Extract cartridge specifications from «Классификатор боеприпасов» (catalog 299).

Small-arms rounds use a different table layout than shells. Instead of «Выстрел … Снаряд …
Снаряжение … Взрыватель …» the rows are:

    Патрон | 7Н6, 7Н6М 13МЖВ | - | - | 10,5 | В штатной упаковке … | Сжигание
    Пуля   | - | - | - | 3,4
    Заряд  | - | Порох | ВУфл 545 или | 1,38

with one cell per line. This script walks those row groups: it takes the indices from the
«Патрон» row, the bullet and charge masses, and the propellant name.

Dry run by default.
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
# Masses may be ranges written with dots: «17,96...18,28».
NUMBER = re.compile(r'^\d+(?:[.,]\d+)?(?:\.{2,3}\d+(?:[.,]\d+)?)?$')
# The next item's designation starts a new block even though no header repeats.
NEXT_ITEM = re.compile(r'\d+\s*-?\s*мм\s+.{0,24}патрон', re.I)
INDEX = re.compile(r'^[0-9А-ЯA-Z][0-9А-ЯA-Z\-\u0410-\u042f]*(?:[,\s]+[0-9А-ЯA-Z][0-9А-ЯA-Z\-]*)*$')
SKIP = ('В штатной', 'упаковке', 'наименее', 'россыпью', 'опасные', 'опас-', 'ные', 'Сжигание',
        'Подрыв', 'Разборка', 'Категория', 'опасности', 'Материал', 'Порох', '-')


def decimal(value):
    """«17.96» -> «17,96»; the dots of a range must survive."""
    return re.sub(r'(?<=\d)\.(?=\d)', ',', value)


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip()


def group(tokens, start_label, stop_labels):
    """Tokens of one row group, from its label to the next label."""
    for position, token in enumerate(tokens):
        if token == start_label:
            collected = []
            for token2 in tokens[position + 1:]:
                if token2 in stop_labels or NEXT_ITEM.search(token2):
                    break
                collected.append(token2)
            return collected
    return []


def fields(tokens):
    rows = []
    cartridge = group(tokens, 'Патрон', ('Пуля', 'Заряд'))
    bullet = group(tokens, 'Пуля', ('Заряд', 'Патрон'))
    charge = group(tokens, 'Заряд', ('Патрон', 'Пуля'))

    # An index is short, mixes digits with letters and is not prose.
    indices = [token for token in cartridge if not NUMBER.match(token)
               and not any(token.startswith(part) for part in SKIP)
               and not NEXT_ITEM.search(token)
               and 2 <= len(token) <= 12 and re.search(r'\d', token)]
    if indices:
        rows.append(('Индекс патрона', ', '.join(indices[:3])))
    masses = [token for token in cartridge if NUMBER.match(token)]
    if masses:
        rows.append(('Масса патрона', decimal(masses[0]) + ' г'))
    bullet_masses = [token for token in bullet if NUMBER.match(token)]
    if bullet_masses:
        rows.append(('Масса пули', decimal(bullet_masses[0]) + ' г'))
    powder = [token for token in charge if re.search(r'[А-Яа-яA-Za-z]', token)
              and not NUMBER.match(token) and token not in ('Порох', 'или', '-')]
    if powder:
        rows.append(('Порох', ' '.join(powder[:3])))
    charge_masses = [token for token in charge if NUMBER.match(token)]
    if charge_masses:
        rows.append(('Масса заряда', decimal(charge_masses[0]) + ' г'))
    if 'Сжигание' in tokens:
        rows.append(('Метод утилизации', 'сжигание'))
    elif 'Подрыв' in tokens:
        rows.append(('Метод утилизации', 'подрыв'))
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/small-arms-299/ttx.json')
    parser.add_argument('--limit', type=int, default=6)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [doc[i].get_text() for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))

    extracted, missing = [], []
    for card in catalog['cards']:
        if '## Характеристики' in card['body']:
            continue
        if card['categoryId'] != 'small-arms-ammunition':
            continue
        key = card_key(card['title'])
        page, tokens = None, None
        for index, page_text in enumerate(pages):
            flat = re.sub(r'\s+', ' ', page_text)
            if key not in flat:
                continue
            half = page_text[page_text.find(key):]
            end = HEADER.search(half)
            if end is None:
                continue
            rest = half[end.end():]
            stop = HEADER_END.search(rest)
            body = rest[stop.end():] if stop else rest
            following = HEADER.search(body)
            if following:
                body = body[:following.start()]
            page = index + 1
            tokens = [line.strip() for line in body.split('\n') if line.strip()]
            break
        rows = fields(tokens) if tokens else []
        if len(rows) < 2:
            missing.append(card['id'])
            continue
        extracted.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                          'bodyCharacters': len(card['body']), 'facts': rows})

    print(f'карточек с ТТХ: {len(extracted)} | без данных: {len(missing)}')
    for row in extracted[:args.limit]:
        print(f"\n--- {row['title'][:52]} | стр.{row['page']} | было {row['bodyCharacters']}")
        for name, value in row['facts']:
            print(f'      {name:22s} {value}')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'extracted': extracted, 'without': missing},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
