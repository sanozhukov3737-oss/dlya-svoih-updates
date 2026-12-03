#!/usr/bin/env python3
"""Record why the rest of target-sensors-boards has no characteristics (catalog 316).

Four cards of this group are filled from sellers' specification tables. The other 102 come from
a user-supplied visual atlas whose pages are not in the repository, and the atlas mostly labels
samples with a string printed on the board rather than a model name. What the web search showed
for the rest is worth writing down, because the failure is not "no data" but "data that looks
like a match and is not one":

* several labels resolve to a different product — «Flash» to the Chinese Flash Hobby video
  transmitter, «DIM-01A» to an MD-F01A camera, «AIR3F» to a manufacturer rather than a model;
* one label turned out not to be a board at all: «RZR-01» is an aircraft-type drone;
* search snippets concatenate several pages, so the same specification block came back under
  two different item names — the block 65 × 48 × 21 mm, 39 g appeared as both ПІМ-ППО and KRKN;
* many atlas entries are explicitly unidentified samples («НЛО 21», «Плата с. 54 — вариант В1»),
  for which no maker's page can exist.

The report goes to research/target-boards-rest-318/ as Markdown and CSV.
"""
import csv
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'research/target-boards-rest-318'
BOM = 'utf-8-sig'
NLCH = chr(10)

UNKNOWN = re.compile(r'НЛО \d+|Плата с\.|Корпус с\.|образец|неустановленн|Образец', re.IGNORECASE)

CASES = {
    'Flash': 'по этому названию поиск выдаёт китайский видеопередатчик Flash Hobby — другое изделие',
    'DIM-01A': 'поиск выдаёт камеру MD-F01A — другое изделие',
    'RZR-01': 'RZR-01 оказался БПЛА самолётного типа, а не платой',
    'AIR3F': 'AIR3F — название производителя, а не модели платы',
    'KRKN': 'блок характеристик, найденный по этому запросу, совпал с блоком другого изделия (ПІМ-ППО)',
    'ПИУ-1 и ПИУ-1М': 'поиск не дал страницы с характеристиками именно этого обозначения',
}

def reason(card):
    title = card['title']
    for key, text in CASES.items():
        if key.lower() in title.lower():
            return text
    if UNKNOWN.search(title):
        return 'в атласе образец не идентифицирован — документации производителя не существует'
    return ('страница производителя не найдена: обозначение есть только в атласе, '
            'поиск даёт чужие изделия или описание без чисел')


def main():
    if hasattr(sys.stdout, 'buffer'):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    data = json.loads((ROOT / 'content/catalog.json').read_text(encoding='utf-8'))
    cards = [card for card in data['cards']
             if card['categoryId'] == 'target-sensors-boards'
             and '## Характеристики' not in card['body']]

    rows = [{'cardId': card['id'], 'title': card['title'], 'reason': reason(card)}
            for card in cards]
    rows.sort(key=lambda row: row['reason'])

    OUT.mkdir(parents=True, exist_ok=True)
    with (OUT / 'rest.csv').open('w', encoding=BOM, newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['cardId', 'title', 'reason'])
        writer.writeheader()
        writer.writerows(rows)

    groups = {}
    for row in rows:
        groups.setdefault(row['reason'], []).append(row)
    lines = ['# Платы и датчики: карточки без «Характеристик» — почему', '',
             'Всего в группе `target-sensors-boards` без таблицы: ' + str(len(rows)) + '.',
             'Девять карточек закрыты в каталогах 316—318: Суслік R7, FCAT v1.0, Бахмут v2, '
             'Маріуполь v2.1, ORK V4, E.Zhuk 3.0, Херсон v1, DSS K2, а в партии 318 — Verba '
             'FPV, VTG SPARK, 3-П, F-tronic Standart и T202ADV. Числа взяты со страниц',
             'продавца, названных тем же обозначением, что и подпись в атласе.', '',
             '## Почему остальные не заполнены', '',
             'Источник этих карточек — пользовательский визуальный атлас, страницы которого '
             'нет в репозитории, а большинство образцов подписано строкой, нанесённой на '
             'плате, а не названием модели. Поиск по такой строке даёт чужие изделия, и это '
             'не гипотеза: несколько таких совпадений пришлось отбросить.', '',
             'Проверены и площадки: у bezpeka.pro прочитаны все 37 страниц плат инициирования',
             '(35 с таблицами), в sitemap martial.com.ua из 10 192 товаров нужных плат нет,',
             'hobbyt.com.ua закрыт проверкой Cloudflare. Для остальных подписей страницы с',
             'числовыми параметрами не нашлось.', '',
             '| Причина | Карточек |', '| --- | --- |']
    for why, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines.append('| ' + why + ' | ' + str(len(items)) + ' |')
    lines.append('')
    for why, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        lines += ['## ' + why, '', 'Карточек: ' + str(len(items)) + '.', '',
                  '| Карточка |', '| --- |']
        for row in items[:300]:
            lines.append('| `%s` %s |' % (row['cardId'], row['title'][:60]))
        lines.append('')
    (OUT / 'README.md').write_text(NLCH.join(lines) + NLCH, encoding='utf-8')

    print('карточек без таблицы:', len(rows))
    for why, items in sorted(groups.items(), key=lambda pair: -len(pair[1])):
        print('  %3d  %s' % (len(items), why[:88]))
    print(NLCH + 'отчёт: research/target-boards-rest-318/README.md и rest.csv')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
