#!/usr/bin/env python3
"""Record why the remaining uav-identification cards have no characteristics (catalog 314).

Catalogs 310—314 filled every card in `uav-identification` whose handbook article prints numbers.
This script goes through what is left and writes down the reason for each card, so the group's
state is documented instead of looking like unfinished work.

Four reasons occur, and they are not the same thing:

* no numbers in the article — the handbook really has nothing to copy;
* the heading found near the page names a different drone, so filling would take someone else's
  figures;
* the card's source is not this handbook at all, so its own source has to be found first;
* the article cannot be delimited, which is a limitation of the text layer rather than of the
  source.

The report is written to research/uav-rest-314/ as a table and as CSV for Excel.
"""
import csv
import io
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = ROOT / 'build/sources/txt/uav.txt'
OUT = ROOT / 'research/uav-rest-314'
PDF_NAME = 'Справочник по БПЛА Украины май 2026.pdf'
BOM = 'utf-8-sig'

NLCH = chr(10)
HEAD = re.compile('(?m)^ *(?:БПЛА|БпАК|Дрон|Ударн|Розвід|Безпілот|FPV|Развед|Морськ|Барраж|'
                  'Октокоптер|Квадрокоптер|Бараж)[^' + NLCH + r']{2,90}$')
MEA = re.compile(r'\d+(?:[.,]\d+)?\s*(?:кг|км/ч|км|мм|см|м\b|ч\b|мин|Вт|м/с|мАч|мА\*ч)')
PAGE = re.compile(r'PDF-стр\.\s*(\d+)')


def norm(text):
    text = text.replace('–', '-').replace('—', '-')
    text = ''.join(char for char in unicodedata.normalize('NFD', text)
                   if unicodedata.category(char) != 'Mn')
    return re.sub(r'[^0-9A-ZА-ЯЁ]', '', text.upper())


def build_index(raw):
    text = raw.replace('\f', NLCH)
    pages = raw.split('\f')
    starts, cursor = [], 0
    for part in pages:
        starts.append(cursor)
        cursor += len(part) + 1

    def page_of(position):
        low, high = 0, len(starts) - 1
        while low < high:
            mid = (low + high + 1) // 2
            if starts[mid] <= position:
                low = mid
            else:
                high = mid - 1
        return low + 1

    heads = []
    for match in HEAD.finditer(text):
        line = match.group(0).strip()
        if line.count(' ') > 14 or line.endswith('.'):
            continue
        heads.append((match.start(), match.end(), line))
    return text, page_of, heads


def page_of_card(card):
    for source in card['sources']:
        found = PAGE.search(str(source.get('title')))
        if found and 'БПЛА Украины' in str(source.get('title')):
            return int(found.group(1))
    return None


def classify(card, text, page_of, heads, raw_pages):
    page = page_of_card(card)
    if page is None:
        return 'источник карточки не этот справочник', '', 0
    target = norm(card['title'])
    best, score = None, 0
    tokens = [norm(token) for token in re.findall(r'[A-Za-zА-Яа-яЁё0-9][A-Za-zА-Яа-яЁё0-9\-]{2,}',
                                                  card['title'])]
    for index, head in enumerate(heads):
        if abs(page_of(head[0]) - page) > 1:
            continue
        flat = norm(head[2])
        points = sum(2 for token in tokens if token in flat) + (1 if page_of(head[0]) == page else 0)
        if points > score:
            best, score = index, points
    if best is None:
        # Заголовок не выделился; смотрим сами страницы: есть ли там вообще измерения.
        window = ''
        for number in (page - 1, page, page + 1):
            if 1 <= number <= len(raw_pages):
                window += raw_pages[number - 1]
        if len(MEA.findall(window)) == 0:
            return 'в статье нет ни одного числа', '', 0
        return 'заголовок не выделился, числа на странице есть — нужен ручной разбор', '',             len(MEA.findall(window))
    start = heads[best][1]
    end = heads[best + 1][0] if best + 1 < len(heads) else len(text)
    body = text[start:end]
    heading = heads[best][2]
    hits = len(MEA.findall(body))
    flat = norm(heading)
    if not (target[:12] in flat or flat[:12] in target):
        return 'заголовок на странице о другом аппарате', heading, hits
    if hits == 0:
        return 'в статье нет ни одного числа', heading, 0
    return 'числа есть, но статья не отделяется от соседней', heading, hits


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if not TEXT.exists():
        raise SystemExit('Нет текста PDF: ' + str(TEXT))
    raw = TEXT.read_text(encoding='utf-8')
    text, page_of, heads = build_index(raw)
    data = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))
    cards = [card for card in data['cards']
             if card['categoryId'] == 'uav-identification'
             and '## Характеристики' not in card['body']]

    rows = []
    for card in cards:
        why, heading, hits = classify(card, text, page_of, heads, raw)
        rows.append({'cardId': card['id'], 'title': card['title'],
                     'page': page_of_card(card) or '', 'reason': why,
                     'heading': heading[:70], 'numbersInArticle': hits})
    rows.sort(key=lambda row: (row['reason'], str(row['page'])))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'rest.csv').open('w', encoding=BOM, newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['cardId', 'title', 'page', 'reason',
                                                    'heading', 'numbersInArticle'])
        writer.writeheader()
        writer.writerows(rows)

    groups = {}
    for row in rows:
        groups.setdefault(row['reason'], []).append(row)
    lines = ['# БПЛА: карточки без «Характеристик» — почему', '',
             'Всего в группе `uav-identification` без таблицы: ' + str(len(rows)) + '.',
             'Каталоги 310—314 закрыли все карточки, у которых в статье справочника есть числа.',
             '', '## По причинам', '',
             '| Причина | Карточек |', '| --- | --- |']
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines.append('| ' + reason + ' | ' + str(len(items)) + ' |')
    lines.append('')
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines += ['## ' + reason, '', 'Карточек: ' + str(len(items)) + '.', '',
                  '| Страница | Карточка | Заголовок статьи |', '| --- | --- | --- |']
        for row in items[:400]:
            lines.append('| %s | `%s` %s | %s |' % (row['page'], row['cardId'], row['title'][:52],
                                                    row['heading']))
        lines.append('')
    (OUT / 'README.md').write_text(NLCH.join(lines) + NLCH, encoding='utf-8')

    print('карточек без таблицы:', len(rows))
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        print('  %3d  %s' % (len(items), reason))
    print(NLCH + 'отчёт: research/uav-rest-314/README.md и rest.csv')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
