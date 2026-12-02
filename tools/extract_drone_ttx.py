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
# Two filled fields already make a useful table; one row is not worth a section.
MIN_ROWS = 2

TTX = re.compile(r'ТТХ\s*:?|Тактико[\s\-–]+технические\s+характеристики', re.I)
# Longest unit first: «км/ч» must win over «км», otherwise a speed reads as a distance.
# Longest form first, and inflected forms spelled out: «минут» must match before «мин»
# does, otherwise the word boundary after «мин» fails on «минут».
UNIT = (r'раз/с|км/ч|м/с²|м/с|Вт·ч|мА·ч|А·ч|кг/с|МГц|ГГц|мкм|минут\w*|секунд\w*|часов|'
        r'суток|сут|мм|см|км|м²|кг|г|т|ч|мин|с|м|Вт|В|А|балл|дБ|Гц|°C|°|%|га|шт')
NUMBER = (r'(?:до|около|порядка|более|не более|~|≈)?\s*'
          r'\d+(?:[.,]\d+)?(?:\s*[-–—]\s*\d+(?:[.,]\d+)?)?')
# «длина — около 1,45 м» and «Масса боевой части 1,5-2 кг» are both pairs.
# The name is captured loosely and validated in valid_name(): a lowercase name is accepted
# only when it carries one of the parameter words the reference uses in bullet lines.
# Stems harvested from the reference itself: every parameter that appears before a figure.
NAME_WORDS = ('длина', 'ширина', 'высота', 'размах', 'масса', 'вес', 'скорость', 'дальность',
              'радиус', 'продолжительность', 'длительность', 'время', 'потолок', 'точность',
              'грузоподъёмность', 'грузоподъемность', 'нагрузк', 'боекомплект', 'запас',
              'мощность', 'частота', 'ёмкость', 'емкость', 'аккумулятор', 'взлётн', 'взлетн',
              'посадочн', 'полезн', 'стартова', 'круизн', 'маршрут', 'видеосвяз', 'подъём',
              'подъем', 'сваливан')
# A phrase starting with these is a qualifier («с нагрузкой 5 кг»), not a parameter name.
PREPOSITIONS = ('с ', 'со ', 'при ', 'на ', 'в ', 'во ', 'по ', 'не ', 'без ', 'от ', 'до ')
# Two passes: the strict one keeps the name inside one phrase, the loose one adds lowercase
# bullet lines. Running both and merging by position covers both without one swallowing the
# other's text.
PAIR_STRICT = re.compile(r'([А-ЯЁ][А-Яа-яёa-z\s\-–,()/]{2,44}?)\s*(?:[—–:-]\s*)?(' +
                         NUMBER + r')\s*(' + UNIT + r')\b')
PAIR_LOOSE = re.compile(r'([а-яё][а-яё\s\-–,]{2,24}?)\s*(?:[—–:-]\s*)?(' + NUMBER +
                        r')\s*(' + UNIT + r')\b')


def valid_name(name):
    """A name must actually name a measurable parameter.

    Capitalisation alone is not enough: prose like «Рядом находится четыре дрона других типов»
    also starts with a capital and would become a table row. Requiring one of the parameter
    words keeps the rows meaningful and drops sentences.
    """
    if len(name) < 3 or len(name.split()) > 5:
        return False
    low = name.lower()
    if low.startswith(PREPOSITIONS):
        return False
    return any(word in low for word in NAME_WORDS)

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
    matches = [(m.start(), m) for m in PAIR_STRICT.finditer(text)]
    matches += [(m.start(), m) for m in PAIR_LOOSE.finditer(text)]
    for _, match in sorted(matches, key=lambda item: item[0]):
        name = re.sub(r'\s+', ' ', match.group(1)).strip(' -,–')
        value = (match.group(2) + ' ' + match.group(3)).replace('  ', ' ')
        # «длина — около 1,45 м»: the qualifier belongs with the figure, not the name
        qualifier = QUALIFIER.search(name)
        if qualifier:
            value = qualifier.group(0).strip() + ' ' + value
            name = QUALIFIER.sub('', name)
        value = re.sub(r'(\d)\.(\d)', r'\1,\2', value)
        if not valid_name(name):
            continue
        rows.append((name, value))
    # The same figure often appears twice under slightly different names
    # («Скорость полёта 80 км/ч» and «Крейсерская скорость полёта 80 км/ч»). Keep one row:
    # first by parameter name, then by an already-seen value whose name is contained in the
    # longer one.
    seen, seen_values, unique = set(), [], []

    def flat(text):
        return re.sub(r'[^а-яёa-z0-9]', '', text.lower())

    for name, value in rows:
        key = flat(name)
        if not key or key in seen:
            continue
        redundant = False
        for other_key, other_value in seen_values:
            if other_value == value and (other_key in key or key in other_key):
                redundant = True
                break
        if redundant:
            continue
        seen.add(key)
        seen_values.append((key, value))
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
        if len(rows) >= MIN_ROWS:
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
