#!/usr/bin/env python3
"""Record why the rest of uav-drop-munitions has no characteristics (catalog 315).

Only four cards of this group can be checked: two from the ТрО G7 table, two from the
identification handbook in the repository. The other 151 rest on sources that cannot be used
here, and the reasons are not the same:

* the translated handbook «Справочные данные: боеприпасы и взрыватели для применения с БПЛА
  ВСУ» is named in the card but is not in the repository and is not published online, so its
  figures cannot be verified;
* the source is a news article that discusses the company rather than the item;
* the source page is blocked by an anti-bot check, or the document mentions the item only in a
  list without characteristics;
* the ДЕМЗ catalogue is not available at all.

The report goes to research/uav-drop-rest-315/ as Markdown and CSV.
"""
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/uav-drop-rest-315'
BOM = 'utf-8-sig'
NLCH = chr(10)

HANDBOOK = 'Справочные данные: боеприпасы и взрыватели'
DEMZ = 'ДЕМЗ — предоставленный каталог'

REASONS = {
    'handbook': ('справочник не в репозитории и не опубликован — сверить нечем', HANDBOOK),
    'demz': ('каталог ДЕМЗ недоступен', DEMZ),
    'news': ('источник — новостная статья о компании, ТТХ изделия в ней нет', 'LB.ua'),
    'blocked': ('страница источника закрыта антибот-проверкой', 'asv.mil.gov.ua'),
    'list': ('источник упоминает изделие только в перечне, без характеристик', 'НАСВ'),
}


def classify(card):
    titles = [str(source.get('title')) for source in card['sources']]
    joined = ' | '.join(titles)
    if HANDBOOK in joined:
        return REASONS['handbook']
    if DEMZ in joined:
        return REASONS['demz']
    if 'LB.ua' in joined:
        return REASONS['news']
    if 'asv.mil.gov.ua' in joined:
        return REASONS['blocked']
    if 'НАСВ' in joined or 'ЦНИИ ВСУ' in joined:
        return REASONS['list']
    return ('нет источника, пригодного для сверки', '')


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    data = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))
    cards = [card for card in data['cards']
             if card['categoryId'] == 'uav-drop-munitions'
             and '## Характеристики' not in card['body']]

    rows = []
    for card in cards:
        why, source = classify(card)
        rows.append({'cardId': card['id'], 'title': card['title'], 'reason': why,
                     'source': source})
    rows.sort(key=lambda row: (row['reason'], row['cardId']))

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'rest.csv').open('w', encoding=BOM, newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['cardId', 'title', 'reason', 'source'])
        writer.writeheader()
        writer.writerows(rows)

    groups = {}
    for row in rows:
        groups.setdefault(row['reason'], []).append(row)
    lines = ['# БПЛА-боеприпасы: карточки без «Характеристик» — почему', '',
             'Всего в группе `uav-drop-munitions` без таблицы: ' + str(len(rows)) + '.',
             'Четыре карточки закрыты в каталоге 315: ОФСП-1,7 и ОФСП-2,5 — по таблице '
             'документа ТрО G7, БНПП-40 и БНПП-40М — по справочнику идентификации v9.', '',
             '## По причинам', '', '| Причина | Карточек |', '| --- | --- |']
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines.append('| ' + reason + ' | ' + str(len(items)) + ' |')
    lines.append('')
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines += ['## ' + reason, '', 'Карточек: ' + str(len(items)) + '.', '',
                  '| Карточка | Источник |', '| --- | --- |']
        for row in items[:400]:
            lines.append('| `%s` %s | %s |' % (row['cardId'], row['title'][:48],
                                               row['source'][:44]))
        lines.append('')
    (OUT / 'README.md').write_text(NLCH.join(lines) + NLCH, encoding='utf-8')

    print('карточек без таблицы:', len(rows))
    for reason, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        print('  %3d  %s' % (len(items), reason))
    print(NLCH + 'отчёт: research/uav-drop-rest-315/README.md и rest.csv')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
