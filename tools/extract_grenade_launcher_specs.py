#!/usr/bin/env python3
"""Read the «Боеприпасы к гранатометным комплексам» tables (catalog 286).

The owner-supplied compilation prints, for each round, a fixed block:

    Тип боевой части …  Калибр, мм …  Масса, кг …  Дальность прицельной стрельбы, м …
    Толщина пробиваемой преграды, мм: гомогенной брони … железобетонной … кирпичной …
    деревоземляной …

Dry run by default: prints what would be written for each matching card.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Гранатометы РФ и гранаты к ним.pdf'
CATALOG = ROOT / 'content/catalog.json'

FIELDS = [
    ('Тип боевой части', r'Тип (?:боевой части|головной части)\s+(.+?)\s+Калибр'),
    ('Калибр, мм', r'Калибр, мм\s+(\d+(?:[.,]\d+)?)'),
    ('Масса, кг', r'Масса, кг\s+(\d+(?:[.,]\d+)?)'),
    ('Дальность прицельной стрельбы, м', r'Дальность прицельной стрельбы, м\s+(\d+)'),
    ('Пробитие гомогенной брони, мм', r'гомогенной брони (?:после преодоления ДЗ )?(?:более\s*)?(\d+)'),
    ('Пробитие железобетона, мм', r'железобетонной (?:более\s*)?(\d+)'),
    ('Пробитие кирпичной кладки, мм', r'кирпичной (?:более\s*)?(\d+)'),
    ('Пробитие деревоземляной преграды, мм', r'деревоземляной (?:более\s*)?(\d+)'),
]


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def page_of(pages, key):
    for index, page in enumerate(pages):
        position = page.find(key)
        if position < 0:
            continue
        tail = page[position:position + 2500]
        if 'Калибр, мм' in tail:
            return index + 1, tail
    return None, None


def parse(block):
    facts = {}
    for label, pattern in FIELDS:
        found = re.search(pattern, block)
        if found:
            value = found.group(1).strip()
            facts[label] = re.sub(r'(\d)\.(\d)', r'\1,\2', value)
    return facts


def card_key(title):
    return re.split(r'[—(]', title)[0].strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path)
    parser.add_argument('--limit', type=int, default=8)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [norm(doc[i].get_text()) for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    extracted, missing = [], []
    for card in catalog['cards']:
        key = card_key(card['title'])
        if len(key) < 4:
            continue
        page, block = page_of(pages, key)
        if block is None:
            continue
        facts = parse(block)
        if len(facts) < 3:
            missing.append({'cardId': card['id'], 'page': page, 'facts': facts})
            continue
        extracted.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                          'hasTable': '## Характеристики' in card['body'],
                          'bodyCharacters': len(card['body']), 'facts': facts})

    print(f'карточек с ТТХ в документе: {len(extracted)} | отброшено: {len(missing)}')
    for row in extracted[:args.limit]:
        print(f"\n--- {row['cardId']} | {row['title'][:50]} | стр.{row['page']} "
              f"| {'есть таблица' if row['hasTable'] else 'без таблицы'}")
        for label, value in row['facts'].items():
            print(f'      {label:38s} {value}')
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps({'extracted': extracted, 'rejected': missing},
                                          ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
