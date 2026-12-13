#!/usr/bin/env python3
"""Fill the empty country field where the card already names the country (catalog 389).

## The defect

The app builds its country menu and its country filter from `card_countries`, which is filled from
each card's `countries` list. 642 ammunition cards have that list empty. Most of them say honestly
that the country is not established, and those are correct as they are.

But **45 cards name the country in their own table** — «Страна по листу | Россия», «Страна на листе |
Russia», «Страна происхождения | Франция» — and still carry an empty `countries`. The reader can see
the country in the card but cannot find the card through «Страна → Россия», and the card does not
appear in that country's list at all.

| Значение в таблице | Карточек |
| --- | --- |
| Россия | 23 |
| Russia | 12 |
| Франция | 2 |
| СССР | 2 |
| Бельгия (Belgium) | 2 |
| США—Украина | 1 |
| Италия, Чехословакия, прочие | 3 |

## What is done

The country is copied from the card's own table into `countries`, using the same codes the rest of the
catalogue uses (`ru`, `fr`, `su`, `be`, `it`, `cs`, `us`+`ua`). Nothing is inferred: only rows whose
label says «Страна» or «Происхождение» are read, and only values that name a country outright.

Two rows are skipped on purpose:

* «Исходная ссылка, редакция и дата доступа» — this is not a country row at all, the label merely
  matched because of the word before the pipe;
* «Проверяется отдельно для конкретной модели» — a note that the country is undecided.

The card body is not touched: the table already said this, the field was simply out of sync with it.
"""
import argparse
import json
import re
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 389
SQLITE_PIN = (3, 45, 1)

# значение в таблице -> коды стран каталога
CODES = {
    'россия': ['ru'], 'russia': ['ru'],
    'ссср': ['su'], 'ussr': ['su'], 'советский союз': ['su'],
    'франция': ['fr'], 'france': ['fr'],
    'бельгия': ['be'], 'belgium': ['be'], 'бельгия (belgium)': ['be'],
    'италия': ['it'], 'italy': ['it'],
    'чехословакия': ['cs'], 'czechoslovakia': ['cs'],
    'германия': ['de'], 'germany': ['de'],
    'сша': ['us'], 'usa': ['us'],
    'великобритания': ['gb'], 'united kingdom': ['gb'],
    'китай': ['cn'], 'china': ['cn'],
    'швеция': ['se'], 'sweden': ['se'],
    'польша': ['pl'], 'poland': ['pl'],
    'украина': ['ua'], 'ukraine': ['ua'],
}
SKIP_LABELS = ('исходная ссылка', 'редакция')
SKIP_VALUES = ('проверяется', 'не установлен', 'не подтвержд', 'спорн', 'неизвест')

ROW = re.compile(r'\|\s*([^|]*?(?:страна|происхожд)[^|]*?)\s*\|\s*([^|]*?)\s*\|', re.I)


def countries_from_body(body):
    for match in ROW.finditer(body):
        label = match.group(1).strip().lower()
        value = match.group(2).strip()
        if any(skip in label for skip in SKIP_LABELS):
            continue
        if any(skip in value.lower() for skip in SKIP_VALUES):
            continue
        key = value.lower().strip(' .')
        if key in CODES:
            return CODES[key]
        # «США—Украина» и подобные составные значения
        parts = [part.strip(' .').lower() for part in re.split(r'[—–/-]', value) if part.strip()]
        codes = [CODES[part] for part in parts if part in CODES]
        if len(codes) == len(parts) and codes:
            return [code for group in codes for code in group]
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--report', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))

    filled = []
    for card in data['cards']:
        if card.get('countries'):
            continue
        codes = countries_from_body(card['body'])
        if not codes:
            continue
        card['countries'] = codes
        filled.append((card['id'], card['title'], codes))
    print('карточек без стран, где страна есть в таблице: %d' % len(filled))
    if args.report:
        for card_id, title, codes in filled:
            print('   %-42s %-34s %s' % (card_id[:42], title[:34], '+'.join(codes)))

    empty = [card for card in data['cards'] if not card.get('countries')]
    print('карточек без стран остаётся: %d (из них AMMUNITION: %d)'
          % (len(empty), sum(1 for card in empty if card['section'] == 'AMMUNITION')))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'countriesFilled': len(filled), 'catalogVersion': VERSION,
              'cards': len(data['cards']), 'shortArticlesLeft': len(short)}
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        result['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(result['database'], file=sys.stderr)
    else:
        result['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
