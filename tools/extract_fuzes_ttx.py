#!/usr/bin/env python3
"""Extract ТТХ for charges and grenades from the owner-supplied references.

The «Информационно-справочный материал 2025» prints a block like:

    ТАКТИКО – ТЕХНИЧЕСКИЕ
    ХАРАКТЕРИСТИКИ

    Тип
    - кумулятивный, сосредоточенный.
    Масса
    - 6,5 кг.
    Масса заряда ВВ
    - 4 кг. (ТГ-40)

— a parameter on one line, its value on the next, separated by a dash. «книга ВВ_ СВ ин.армий»
prints tables with «*Параметр - значение» bullet style.

Pages often contain several items, so a block runs from the ТТХ heading to the next heading or
to the next item title. Dry run by default.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'content/catalog.json'

DOCS = {
    'Информационно-справочный материал 2025':
        ROOT / 'build/sources/pdf/school/Информационно-справочный материал 2025.pdf',
    'книга ВВ_ СВ ин.армий':
        ROOT / 'build/sources/pdf/school/книга ВВ_ СВ ин.армий.pdf',
    'Инж. боеприпасы иностр армий':
        ROOT / 'build/sources/pdf/school/Инж. боеприпасы иностр армий.pdf',
}
TTX = re.compile(r'ТАКТИКО\s*[–\-]\s*ТЕХНИЧЕСКИЕ|Тактико[\s\-–]+технические\s+характеристики|'
                 r'ОСНОВНЫЕ (?:ТАКТИКО|ХАРАКТЕРИСТИКИ)|Основные параметры', re.I)
STOP = re.compile(r'(Устройство|Принцип действия|Применение|Порядок|Меры безопасности|'
                  r'Тактико|ТАКТИКО|Технические характеристики|Характеристики)', re.I)
VALUE = re.compile(r'^\s*[-–—•*]\s*(.+)$')
UNIT = re.compile(r'(\d|мм|см|кг|м\b|км|г\b|шт|сек|мин)')


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip().strip('«»"')


def describing_page(pages, key):
    for index, page in enumerate(pages):
        if key in page and page.count('.....') < 3:
            return index + 1
    return None


def block(page_text, key):
    """ТТХ text that follows this designation on the page."""
    start = page_text.find(key)
    if start < 0:
        return None
    found = TTX.search(page_text, start)
    if not found:
        return None
    tail = page_text[found.end():]
    stop = STOP.search(tail, 12)
    return tail[:stop.start()] if stop else tail[:2500]


def pairs(text):
    """Parameter line followed by a dashed value line, or «Параметр - значение» inline.

    The source pads the block with blank lines and spaces, so they are dropped first: without
    that, «Тип» and «- кумулятивный…» land on lines that are never adjacent.
    """
    rows = []
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    index = 0
    while index < len(lines):
        line = lines[index]
        # inline form: «Масса - 6,5 кг.»
        inline = re.match(r'^([А-ЯЁ][^\-–—]{2,44}?)\s*[-–—]\s*(.+)$', line)
        if inline and re.search(r'\d', inline.group(2)):
            name = inline.group(1).strip(' .*•')
            value = inline.group(2).strip(' .')
            if len(name) >= 3:
                rows.append((name, value))
                index += 1
                continue
        # two-line form: name, then «- значение»
        if index + 1 < len(lines):
            next_line = lines[index + 1]
            dashed = VALUE.match(next_line)
            if dashed and re.search(r'\d', dashed.group(1)) and 3 <= len(line) <= 50 \
                    and not VALUE.match(line) and not line.endswith(':'):
                rows.append((line.strip(' .*•'), dashed.group(1).strip(' .')))
                index += 2
                continue
        index += 1
    cleaned = []
    for name, value in rows:
        value = re.sub(r'(\d)\.(\d)', r'\1,\2', value)
        # a value that reads as a sentence is prose that slipped past the stop rule
        if len(value) > 45 or value.count(' ') > 6:
            continue
        if any(word in value.lower() for word in ('в силу', 'поэтому', 'который', 'является')):
            continue
        cleaned.append((name, value))
    seen, unique = set(), []
    for name, value in cleaned:
        if name.lower() in seen:
            continue
        seen.add(name.lower())
        unique.append((name, value))
    return unique


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/fuze-expansion-295/ttx.json')
    parser.add_argument('--limit', type=int, default=6)
    parser.add_argument('--category', default='charges,grenades',
                        help='comma-separated categoryId list')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()

    import pymupdf
    texts = {}
    for name, path in DOCS.items():
        doc = pymupdf.open(path)
        texts[name] = [doc[i].get_text() for i in range(doc.page_count)]

    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))
    categories = tuple(args.category.split(','))
    targets = [c for c in catalog['cards']
               if '## Характеристики' not in c['body'] and c['categoryId'] in categories]

    extracted, missing = [], []
    for card in targets:
        key = card_key(card['title'])
        if len(key) < 3:
            missing.append(card['id'])
            continue
        record = None
        for name, pages in texts.items():
            page = describing_page([norm(p) for p in pages], key)
            if page is None:
                continue
            # The block must come from the raw page: pairs() needs the line breaks.
            flat = norm(pages[page - 1])
            start = flat.find(key)
            found = TTX.search(flat, start if start >= 0 else 0)
            if not found:
                continue
            raw_page = pages[page - 1]
            raw_found = TTX.search(raw_page)
            if not raw_found:
                continue
            tail = raw_page[raw_found.end():]
            stop = STOP.search(tail, 12)
            raw = tail[:stop.start()] if stop else tail[:2500]
            rows = pairs(raw)
            if len(rows) >= 3:
                record = {'cardId': card['id'], 'title': card['title'], 'document': name,
                          'page': page, 'bodyCharacters': len(card['body']), 'facts': rows}
                break
        (extracted if record else missing).append(record if record else card['id'])

    print(f'цель: {len(targets)} | с ТТХ: {len(extracted)} | без: {len(missing)}')
    for row in extracted[:args.limit]:
        print(f"\n--- {row['title'][:52]} | {row['document'][:26]} стр.{row['page']}")
        for name, value in row['facts'][:10]:
            print(f'      {name:38s} {value}')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'extracted': extracted, 'without': missing},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
