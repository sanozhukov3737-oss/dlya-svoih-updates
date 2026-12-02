#!/usr/bin/env python3
"""Extract parameter/value pairs from the «ТТХ» blocks of the drone reference.

The source writes specifications as prose sentences: «Масса боевой части 1,5-2 кг.
Максимальный взлётный вес 6,5 кг. Оперативный радиус до 30 км.» — a parameter name of one to
four words followed by a number and a unit.

The extractor takes the text after «ТТХ:» up to the next heading, splits it into sentences and
reads every «name + number + unit» it contains. Sentence context is kept in the value so a row
reads like the source: «до 30 км», «4000 м», «220 км/ч».

Dry run prints what it found for a card.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Справочник по БПЛА Украины май 2026.pdf'
CATALOG = ROOT / 'content/catalog.json'

TTX = re.compile(r'ТТХ\s*:?|Тактико[\s\-–]+технические\s+характеристики', re.I)
# Longest unit first: «км/ч» must win over «км», otherwise a speed reads as a distance.
UNIT = (r'раз/с|км/ч|м/с²|м/с|Вт·ч|мА·ч|А·ч|кг/с|МГц|ГГц|мкм|мм|см|км|м²|кг|г|т|ч|мин|с|'
        r'м|Вт|В|А|балл|дБ|Гц|°C|°|%|га|шт')
NUMBER = (r'(?:до|около|порядка|более|не более|~|≈)?\s*'
          r'\d+(?:[.,]\d+)?(?:\s*[-–—]\s*\d+(?:[.,]\d+)?)?')
# «длина — около 1,45 м» and «Масса боевой части 1,5-2 кг» are both pairs.
PAIR = re.compile(r'([А-ЯЁ][А-Яа-яёa-z\s\-–,()/]{2,45}?)\s*(?:[—–:-]\s*)?(' + NUMBER +
                  r')\s*(' + UNIT + r')\b')
QUALIFIER = re.compile(r'\s+(?:до|около|порядка|более|не более|~|≈)$')
TERMINATOR = re.compile(r'(Технические характеристики|Тактико|Характеристики|Наводится|Запуск|'
                        r'Состав|Стоимость|Особенност|Применение|Вооружение|Боевое|Комплект)')


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip().strip('«»"')


def find_page(pages, key):
    """The describing page, not a table-of-contents line."""
    for index, page in enumerate(pages):
        if key not in page:
            continue
        if page.count('.....') >= 3:
            continue
        if page.count('БПЛА') + page.lower().count('дрон') > 8:
            continue
        return index + 1
    return None


def inline_block(page_text, key, other_keys):
    """No «ТТХ» label: the figures sit in the describing prose itself.

    «Размах крыльев 1740 мм, длина фюзеляжа 630 мм. Крейсерская скорость полёта 80 км/ч.»
    A pair still needs a parameter name before a number with a unit, so prose alone does not
    produce rows — only sentences that carry measurements do.
    """
    start = page_text.find(key)
    if start < 0:
        return None
    limit = len(page_text)
    for other in other_keys:
        if other == key:
            continue
        position = page_text.find(other, start + len(key))
        if 0 <= position < limit:
            limit = position
    return page_text[start:limit]


def block_for(page_text, key, other_keys):
    """The ТТХ block that belongs to this designation, not to its neighbour on the page.

    Some pages describe two different drones. Taking the first ТТХ on such a page attributes
    one drone's figures to the other, so the block must start after this designation and end
    before the next designation or the next ТТХ.
    """
    start = page_text.find(key)
    if start < 0:
        return None
    limit = len(page_text)
    for other in other_keys:
        if other == key:
            continue
        position = page_text.find(other, start + len(key))
        if 0 <= position < limit:
            limit = position
    found = TTX.search(page_text, start)
    if not found or found.start() > limit:
        return None
    tail = page_text[found.end():limit]
    stop = TERMINATOR.search(tail, 10)
    return tail[:stop.start()] if stop else tail


def pairs(text):
    rows = []
    for match in PAIR.finditer(text):
        name = re.sub(r'\s+', ' ', match.group(1)).strip(' -,–')
        value = (match.group(2) + ' ' + match.group(3)).replace('  ', ' ')
        # «длина — около 1,45 м»: the qualifier belongs with the figure, not the name
        qualifier = QUALIFIER.search(name)
        if qualifier:
            value = qualifier.group(0).strip() + ' ' + value
            name = QUALIFIER.sub('', name)
        value = re.sub(r'(\d)\.(\d)', r'\1,\2', value)
        if len(name) < 3 or name.lower().startswith('и '):
            continue
        rows.append((name, value))
    # one row per parameter name, first occurrence wins
    seen, unique = set(), []
    for name, value in rows:
        key = name.lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append((name, value))
    return unique


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--card')
    parser.add_argument('--report', type=Path,
                        default=ROOT / 'research/drone-expansion-292/ttx.json')
    parser.add_argument('--limit', type=int, default=5)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [norm(doc[i].get_text()) for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))

    if args.card:
        card = next((c for c in catalog['cards'] if c['id'] == args.card), None)
        if card is None:
            raise SystemExit(f'unknown card: {args.card}')
        page = find_page(pages, card_key(card['title']))
        if page is None:
            raise SystemExit('no describing page')
        others = [card_key(c['title']) for c in catalog['cards']
                  if find_page(pages, card_key(c['title'])) == page]
        text = block_for(pages[page - 1], card_key(card['title']), others)
        print(f'{card["title"]} | стр.{page}')
        print('блок ТТХ:', (text or 'не найден')[:300])
        for name, value in pairs(text or ''):
            print(f'   {name:44s} {value}')
        return 0

    all_keys = [card_key(c['title']) for c in catalog['cards']]
    all_keys = [k for k in all_keys if len(k) >= 3]
    results, missing = [], []
    for card in catalog['cards']:
        if card['section'] != 'SVO' or '## Характеристики' in card['body']:
            continue
        key = card_key(card['title'])
        page = find_page(pages, key) if len(key) >= 3 else None
        if page is None:
            missing.append(card['id'])
            continue
        # The designation often sits at the bottom of a page and its figures on the next one,
        # so the block is read across the page break.
        window = pages[page - 1] + ' ' + (pages[page] if page < len(pages) else '')
        others = [k for k in all_keys if k != key]
        text = block_for(window, key, others) or inline_block(window, key, others)
        rows = pairs(text) if text else []
        if len(rows) >= 3:
            results.append({'cardId': card['id'], 'title': card['title'], 'page': page,
                            'bodyCharacters': len(card['body']), 'facts': rows})
        else:
            missing.append(card['id'])

    print(f'карточек с ТТХ: {len(results)} | без пригодного блока: {len(missing)}')
    for row in results[:args.limit]:
        print(f"\n--- {row['title'][:56]} | стр.{row['page']} | было {row['bodyCharacters']}")
        for name, value in row['facts'][:8]:
            print(f'      {name:42s} {value}')
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'extracted': results, 'withoutTtx': missing},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
