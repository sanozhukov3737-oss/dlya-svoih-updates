#!/usr/bin/env python3
"""Bring colloquial section headings in line with the dry technical style (catalog 443).

The card headings are mostly technical («Описание», «Характеристики», «Принцип действия»,
«Применение», «Устройство»), but 20 cards carried conversational forms — «Как работает»,
«Для чего применяется», «Чем отличается …», «Почему семейство вытеснило С-5». They are renamed
to the dry equivalents that already exist elsewhere in the catalog:

| было | стало | карточек |
| --- | --- | --- |
| Как работает | Принцип действия | 3 |
| Что делает | Принцип действия | 1 |
| Для чего применяется | Применение | 10 |
| Как применяется | Применение | 1 |
| Чем М62 отличается от предыдущих поколений | Отличия от предыдущих поколений | 1 |
| Чем отличается от других вариантов | Отличия от других вариантов | 1 |
| Почему семейство вытеснило С-5 | Вытеснение С-5 | 1 |
| Чем отличаются «Фагот» и «Конкурс» | Отличия «Фагота» и «Конкурса» | 2 |
| Чем отличается от неконтактного датчика | Отличия от неконтактного датчика | 1 |

Not touched:

* medical cards (`first-aid-*`): «Чего избегать», «Когда нужна экстренная помощь»,
  «Что передать специалистам», «Почему нужен медицинский осмотр», «Когда вызывать помощь» —
  clinical headings guarded by `test_medical_reader_revision`;
* «Что видно на снимке» in two atlas cards — a descriptive heading of the atlas section.

Only headings change; section text, tables, sources and numbers stay as they are.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 443
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-17'

RENAMES = {
    '## Как работает': '## Принцип действия',
    '## Что делает': '## Принцип действия',
    '## Для чего применяется': '## Применение',
    '## Как применяется': '## Применение',
    '## Чем М62 отличается от предыдущих поколений': '## Отличия от предыдущих поколений',
    '## Чем отличается от других вариантов': '## Отличия от других вариантов',
    '## Почему семейство вытеснило С-5': '## Вытеснение С-5',
    '## Чем отличаются «Фагот» и «Конкурс»': '## Отличия «Фагота» и «Конкурса»',
    '## Чем отличается от неконтактного датчика': '## Отличия от неконтактного датчика',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    counts = {old: 0 for old in RENAMES}
    for card in data['cards']:
        lines = card['body'].split('\n')
        changed = False
        for i, line in enumerate(lines):
            text = line.strip()
            if text in RENAMES:
                lines[i] = RENAMES[text]
                counts[text] += 1
                changed = True
        if changed:
            card['body'] = '\n'.join(lines)
            card['verifiedAt'] = TODAY

    for old, n in counts.items():
        print('%2d  %s -> %s' % (n, old[3:], RENAMES[old][3:]))
    print('всего замен:', sum(counts.values()))

    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'renamed': sum(counts.values()), 'catalogVersion': VERSION,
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
