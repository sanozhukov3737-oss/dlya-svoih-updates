#!/usr/bin/env python3
"""Reconnaissance: how much figure-bearing text the drone reference has for each card.

For every drone card without a specification table, find the page in «Справочник по БПЛА
Украины» that describes it and classify what the source offers:

  figures   — a «ТТХ» label or bullet lines carrying numbers (length, speed, range, mass);
  prose     — a describing paragraph without measurable figures;
  absent    — no page mentions the card's designation.

The output is a work list, not a rewrite: it says how many cards can be filled and how many
would only get prose.
"""
import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PDF = ROOT / 'build/sources/pdf/school/Справочник по БПЛА Украины май 2026.pdf'
CATALOG = ROOT / 'content/catalog.json'

FIGURE = re.compile(
    r'(\d+[.,]?\d*)\s*(мм|см|м|км|кг|г|ч|мин|с|км/ч|м/с|м/с²|В|Вт|Вт·ч|мА·ч|балл|дБ|Гц|МГц|ГГц|°C|%)',
    re.I)
TTX = re.compile(r'ТТХ|Тактико-технические характеристики|Тактико – технические', re.I)
BULLET = re.compile(r'^\s*[•\-\u2022▪]\s*\S', re.M)


def norm(text):
    return re.sub(r'\s+', ' ', text.replace('\u00ad', '')).strip()


def card_key(title):
    return re.split(r'[—(]', title)[0].strip().strip('«»"')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--report', type=Path, default=ROOT / 'research/drone-expansion-292/scan.json')
    parser.add_argument('--limit', type=int, default=12)
    args = parser.parse_args()

    import pymupdf
    doc = pymupdf.open(PDF)
    pages = [norm(doc[i].get_text()) for i in range(doc.page_count)]
    catalog = json.loads(CATALOG.read_text(encoding='utf-8'))

    drones = [c for c in catalog['cards']
              if c['section'] == 'SVO' and '## Характеристики' not in c['body']]
    rows = []
    for card in drones:
        key = card_key(card['title'])
        if len(key) < 3:
            rows.append({'cardId': card['id'], 'title': card['title'],
                         'bodyCharacters': len(card['body']), 'status': 'no-key'})
            continue
        # A table of contents names every item on one page, so the first mention is not the
        # description. Prefer the page that carries the designation without being a list.
        candidates = [index + 1 for index, page in enumerate(pages) if key in page]
        describing = []
        for number in candidates:
            page = pages[number - 1]
            dots = page.count('.....')
            initials = page.count('БПЛА') + page.lower().count('дрон')
            if dots >= 3 or initials > 8:
                continue
            describing.append(number)
        found = describing[0] if describing else None
        if found is None:
            rows.append({'cardId': card['id'], 'title': card['title'],
                         'bodyCharacters': len(card['body']), 'status': 'absent'})
            continue
        page = pages[found - 1]
        figure_count = len(FIGURE.findall(page))
        bullets = len(BULLET.findall(doc[found - 1].get_text()))
        if TTX.search(page) or bullets >= 3 or figure_count >= 4:
            status = 'figures'
        elif len(page) > 300:
            status = 'prose'
        else:
            status = 'thin'
        rows.append({'cardId': card['id'], 'title': card['title'], 'page': found,
                     'bodyCharacters': len(card['body']), 'figures': figure_count,
                     'bullets': bullets, 'status': status})

    from collections import Counter
    counts = Counter(row['status'] for row in rows)
    print(f'дронных карточек без таблицы: {len(drones)}')
    for name in ('figures', 'prose', 'thin', 'absent', 'no-key'):
        print(f'  {name:8s} {counts.get(name, 0):4d}')
    print('\nпримеры со цифрами:')
    for row in [r for r in rows if r['status'] == 'figures'][:args.limit]:
        print(f"  стр.{row['page']:3d} | цифр {row['figures']:3d} | маркеров {row['bullets']:2d} | "
              f"{row['bodyCharacters']:4d} симв. | {row['title'][:52]}")
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps({'cards': rows, 'counts': counts},
                                      ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(f'\nотчёт: {args.report}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
