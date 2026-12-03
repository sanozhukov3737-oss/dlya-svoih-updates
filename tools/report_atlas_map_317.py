#!/usr/bin/env python3
"""Read the atlas labels and pair them with the cards that cite its pages (catalog 317).

The «БРОШКА пиу» atlas was supplied after catalog 316. It answers one question and not another:

* it does answer identity — each page carries the string printed on the board, so a card's page
  can be matched to a label without guessing;
* it carries no figures at all. A scan of all 80 pages finds no millimetres, no currents, no
  timings and no «Характеристики» heading, so the atlas cannot fill a single characteristic
  table. Filling still needs a maker's or seller's page per board.

This script pairs each remaining card of `target-sensors-boards` with the label printed on the
atlas page it cites, and marks whether that label is a name at all or one of the atlas's own
«НЛО» placeholders. That is what a later pass needs in order to search for the right board.

It also re-checks the four cards filled in catalog 316 against the atlas pages they cite.
"""
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / 'build/sources/pdf/open/broshka-piu.pdf'
OUT = ROOT / 'research/target-boards-atlas-317'
BOM = 'utf-8-sig'
NLCH = chr(10)

BOILER = ('АТЛАС ДЛЯ ОПРЕДЕЛЕНИЯ', 'Информация в бюллетене', '@MaGTZ_34', 'пиу НЛО',
          'НЕ ИДЕНТИФИЦИРОВАННОЕ', 'Информационный бюллетень')
NUMBER = re.compile(r'^\d{1,3}$')
CHECKED = {
    'atlas-suslik': 'SUSLIK R7',
    'atlas-fcat': 'FCAT',
    'atlas-bakhmut': 'Бахмут',
    'atlas-mariupol': 'МАРІУПОЛЬ',
}


def page_labels():
    import pymupdf
    document = pymupdf.open(str(PDF))
    labels = {}
    for index in range(document.page_count):
        lines = []
        for line in document[index].get_text().split(NLCH):
            line = re.sub(r'\s+', ' ', line).strip()
            if not line or any(part in line for part in BOILER):
                continue
            # Служебные пометки атласа: одиночные символы и строки без букв и цифр.
            if len(line) < 2 or not re.search(r'[0-9A-Za-zА-Яа-яЁё]', line):
                continue
            lines.append(line)
        # Подписи идут парами «номер — подпись»; номер сам по себе подписью не считается.
        caption = ' ; '.join(part for part in lines if not NUMBER.match(part))
        labels[index + 1] = caption
    return labels


def cited_pages(card):
    pages = []
    for source in card['sources']:
        title = str(source.get('title'))
        if 'БРОШКА' not in title and 'атлас' not in title.lower():
            continue
        found = re.findall(r'с\.\s*(\d+)', title)
        pages += [int(number) for number in found]
    return sorted(set(pages))


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    if not PDF.exists():
        raise SystemExit('Нет атласа: ' + str(PDF))
    labels = page_labels()
    data = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))
    cards = [card for card in data['cards'] if card['categoryId'] == 'target-sensors-boards']

    rows, named, unknown, no_page = [], 0, 0, 0
    for card in cards:
        pages = cited_pages(card)
        caption = ' / '.join(labels.get(page, '') for page in pages if labels.get(page))
        if '## Характеристики' in card['body']:
            state = 'заполнено в 316'
        elif not pages:
            state = 'страница атласа в карточке не указана'
            no_page += 1
        elif not caption or caption == ' ; ':
            state = 'на странице атласа подписи нет'
            no_page += 1
        elif re.search(r'НЛО', card['title']) or re.search(r'НЛО', caption)                 or re.fullmatch(r'[\d ;]+', caption or ' '):
            state = 'подпись — номер образца, названия нет'
            unknown += 1
        else:
            state = 'подпись есть, можно искать по ней'
            named += 1
        rows.append({'cardId': card['id'], 'title': card['title'],
                     'atlasPages': ', '.join(str(page) for page in pages),
                     'atlasCaption': caption[:90], 'state': state})

    rows.sort(key=lambda row: (row['state'], row['atlasPages']))
    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'atlas-map.csv').open('w', encoding=BOM, newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['cardId', 'title', 'atlasPages',
                                                    'atlasCaption', 'state'])
        writer.writeheader()
        writer.writerows(rows)

    lines = ['# Атлас «БРОШКА пиу»: что он даёт и чего в нём нет', '',
             'Атлас получен после каталога 316 и разобран здесь целиком — 80 страниц.', '',
             '## Главное', '',
             'В атласе **нет ни одного числового параметра**: поиск по всем 80 страницам не',
             'находит ни миллиметров, ни токов, ни выдержек, ни заголовка «Характеристики».',
             'Это определитель по внешнему виду: на каждой странице только номер образца и',
             'строка, нанесённая на плате. Значит атлас помогает установить, что за плата перед',
             'нами, но заполнить «Характеристики» по нему нельзя — для этого нужна страница',
             'производителя или продавца по каждому изделию.', '',
             '## Что атлас подтвердил', '',
             'Четыре карточки, заполненные в каталоге 316, сверены с теми страницами, на которые',
             'они ссылаются:', '',
             '| Карточка | Подпись на странице атласа |', '| --- | --- |']
    for card_id, expected in CHECKED.items():
        card = next(item for item in cards if item['id'] == card_id)
        pages = cited_pages(card)
        caption = ' / '.join(labels.get(page, '') for page in pages)
        mark = 'совпадает' if expected.lower() in caption.lower() else 'НЕ совпадает'
        lines.append('| `%s` | %s — %s |' % (card_id, caption[:60] or '—', mark))
    matched = sum(1 for card_id, expected in CHECKED.items()
                  if expected.lower() in
                  ' / '.join(labels.get(page, '') for page in cited_pages(
                      next(item for item in cards if item['id'] == card_id))).lower())
    lines += ['', 'Совпало: ' + str(matched) + ' из ' + str(len(CHECKED)) + '.', '',
              '## Остальные карточки группы', '',
              'Всего карточек группы: ' + str(len(cards)) + '.', '',
              '| Состояние | Карточек |', '| --- | --- |']
    states = {}
    for row in rows:
        states[row['state']] = states.get(row['state'], 0) + 1
    for state, count in sorted(states.items(), key=lambda pair: -pair[1]):
        lines.append('| ' + state + ' | ' + str(count) + ' |')
    lines += ['', 'По первой группе — «подпись есть, можно искать по ней» — дальнейшая работа',
              'сводится к тому, чтобы открыть страницу производителя по каждому названию и',
              'переписать таблицу. По второй группе искать нечего: у образца в атласе нет',
              'названия, только номер.', '',
              '## Таблица по карточкам', '',
              '| Страницы атласа | Карточка | Подпись в атласе | Состояние |',
              '| --- | --- | --- | --- |']
    for row in rows:
        lines.append('| %s | `%s` %s | %s | %s |'
                     % (row['atlasPages'] or '—', row['cardId'], row['title'][:44],
                        row['atlasCaption'] or '—', row['state']))
    lines.append('')
    (OUT / 'README.md').write_text(NLCH.join(lines) + NLCH, encoding='utf-8')

    print('карточек в группе:', len(cards))
    print('сверка с атласом:', matched, 'из', len(CHECKED), 'совпало')
    for state, count in sorted(states.items(), key=lambda pair: -pair[1]):
        print('  %3d  %s' % (count, state))
    print(NLCH + 'отчёт: research/target-boards-atlas-317/README.md и atlas-map.csv')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
