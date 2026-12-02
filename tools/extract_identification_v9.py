#!/usr/bin/env python3
"""Extract specifications from «Basic Identification of Ammunition in Ukraine» v9 (catalog 296).

Source: Bomb Techs Without Borders, 2025, 442 pages, openly published at
https://static.sappers.org/files/biblioteka/basic-identification_v9.pdf (88 MB).

Each item is a block like:

    OFSP-2.5-A133 (HE-frag)
    Diameter: 60mm
    Length: 380mm
    Weight: 2.5 kg
    Country of origin: russia

Blocks follow each other on the same page, so extraction is bounded by the next
«Name (type)» line. «INFORMATION NEEDED» cells are skipped — the document itself says the value
is unknown.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/open/basic-identification_v9.pdf'
CATALOG = ROOT / 'content/catalog.json'

FIELD = re.compile(r'(Diameter of body|Diameter of warhead|Diameter|Length of body|Length|'
                   r'Wingspan|Width|Height of warhead|Height of body|Height|Weight|'
                   r'Country of origin|Note)\s*:\s*([^:]+?)(?=\s(?:Diameter|Length|Wingspan|'
                   r'Width|Height|Weight|Country|Note|Return to)\b|$)', re.I)
MISSING = re.compile(r'INFORMATION NEEDED', re.I)
HEADING = re.compile(r'([A-ZА-Я0-9][\w\-. /]{1,30}?)\s*\((HE|HE-frag|HEAT|AP|EFP|incendiary|'
                     r'thermobaric|shaped charge|demolition|cratering|smoke|illumination)[^)]*\)')

# Card title prefix -> how it is written in the document.
TRANSLIT = (('ОФСП', 'OFSP'), ('ИБМ', 'IBM'), ('МОА', 'MOA'), ('УАБ', 'UAB'), ('КЗСП', 'KZSP'))


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip().strip('«»"')


def variants(key):
    found = {key}
    for ru, en in TRANSLIT:
        if ru in key:
            found.add(key.replace(ru, en))
    return found


def page_for(pages, key):
    for index, page in enumerate(pages):
        if page.count('.....') >= 3:
            continue
        if any(v in page for v in variants(key)):
            return index + 1
    return None


def fields(block):
    """Read «Field: value» pairs, keeping only clean figures.

    The document sometimes lets a value absorb the next item's heading
    («russia POM-2R BS (fragmentation)»), so a value is cut at the next
    capitalised word followed by a type in brackets.
    """
    rows, seen = [], set()
    for match in FIELD.finditer(block):
        name, value = match.group(1).strip(), match.group(2).strip(' .,;')
        if not value or MISSING.search(value):
            continue
        value = re.split(r'\s(?=[A-ZА-Я0-9][\w\-.]{1,}\s*\()', value)[0]
        value = re.split(r'\s(?:FPV Drones|Return to|UAV |Orion|Forpost|Punisher)', value)[0]
        value = value.strip(' .,;')
        # Numbers with a unit are figures; country of origin is text but a valid row.
        numeric = re.match(r'^[~≈]?\s*\d+[.,]?\d*\s*[-–]?\s*\d*[.,]?\d*\s*'
                           r'(mm|см|мм|kg|г|кг|m|м|%)?$', value)
        geography = name.lower().startswith('country') and re.match(r'^[A-Za-zА-Яа-я ,\-]+$', value)
        if not (numeric or geography):
            continue
        value = re.sub(r'(\d)\.(\d)', r'\1,\2', value)
        if len(value) > 40 or name.lower() in seen:
            continue
        seen.add(name.lower())
        rows.append((name, value))
    return rows


def block_for(page_text, key):
    """Text from this item's heading to the next item heading."""
    position = None
    for v in variants(key):
        position = page_text.find(v)
        if position >= 0:
            break
    if position is None:
        return None
    heading = HEADING.search(page_text, position)
    start = heading.end() if heading else position + len(key)
    following = HEADING.search(page_text, start + 1)
    return page_text[start:following.start()] if following else page_text[start:start + 900]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/identification-v9-296/ttx.json')
    parser.add_argument('--limit', type=int, default=6)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [norm(doc[i].get_text()) for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))

    extracted, missing = [], []
    for card in catalog['cards']:
        if '## Характеристики' in card['body']:
            continue
        key = card_key(card['title'])
        if len(key) < 3:
            continue
        page = page_for(pages, key)
        if page is None:
            missing.append(card['id'])
            continue
        block = block_for(pages[page - 1], key)
        rows = fields(block) if block else []
        if len(rows) < 2:
            missing.append(card['id'])
            continue
        extracted.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                          'bodyCharacters': len(card['body']), 'facts': rows})

    print(f'сопоставлено карточек: {len(extracted)} | без пригодных полей: {len(missing)}')
    for row in extracted[:args.limit]:
        print(f"\n--- {row['title'][:52]} | стр.{row['page']} | было {row['bodyCharacters']}")
        for name, value in row['facts']:
            print(f'      {name:26s} {value}')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'extracted': extracted, 'without': missing},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
