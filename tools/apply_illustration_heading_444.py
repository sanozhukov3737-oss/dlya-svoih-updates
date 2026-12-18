#!/usr/bin/env python3
"""Rename the «## Иллюстрация» section to «## Об иллюстрации» and drop process talk (catalog 444).

82 cards carry a section named «## Иллюстрация». Its text explains the illustration rather than
describing the item: «Отдельный подтверждённый наружный вид этого исполнения в карточку не
добавлен», «Лист 143 … в карточку эти снимки не перенесены», «Добавлена иллюстрация наружного вида
по подписи предоставленного PDF». So the heading becomes «## Об иллюстрации».

In four cards the text also told the reader «источник и страница указаны в подписи» — a note about
the app's own captions. The captions under the images already carry source, page and licence, so
these phrases are removed while the rest of the sentence stays:

* `pdf198-3-cf1a8ba4a02e` — «…по подписи предоставленной памятки; источник и страница указаны в
  подписи.» → «…по подписи предоставленной памятки.»;
* `pdf198-2-7696b5ee1458`, `pdf198-5-48859048a05c`, `pdf198-4-7657025b7ae9` — «…предоставленного
  PDF. Источник и страница указаны в подписи; независимая проверка обозначения не выполнена.» →
  «…предоставленного PDF; независимая проверка обозначения не выполнена.»

`tools/test_card_structure.py` (test_no_image_section_that_only_repeats_the_caption) is updated to
the new heading, otherwise the guard would stop matching anything. No text, numbers, sources or
images are changed otherwise.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 444
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

OLD_HEAD = '## Иллюстрация'
NEW_HEAD = '## Об иллюстрации'

PHRASES = [
    ('по подписи предоставленной памятки; источник и страница указаны в подписи.',
     'по подписи предоставленной памятки.'),
    ('по подписи предоставленного PDF. Источник и страница указаны в подписи; независимая проверка '
     'обозначения не выполнена.',
     'по подписи предоставленного PDF; независимая проверка обозначения не выполнена.'),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    renamed = 0
    phrases = 0
    for card in data['cards']:
        body = card['body']
        if OLD_HEAD in body:
            body = body.replace(OLD_HEAD + '\n', NEW_HEAD + '\n')
            renamed += 1
        for old, new in PHRASES:
            if old in body:
                body = body.replace(old, new)
                phrases += 1
        if body != card['body']:
            card['body'] = body
            card['verifiedAt'] = TODAY

    print('переименовано разделов:', renamed)
    print('очищено служебных фраз:', phrases)

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'renamed': renamed, 'phrases': phrases, 'catalogVersion': VERSION,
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
