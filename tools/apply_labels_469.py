#!/usr/bin/env python3
"""Restore truncated table labels in the UAV handbook cards (catalog 469).

The UAV handbook text layer breaks each bullet after a bullet glyph and reflows the line, so the
198-batch parser cut the first syllables of several parameter names. 39 rows in 17 cards of the
`pdf198-8-*` series read «ксимальная взлетная масса», «ейсерская скорость полета»,
«комендуемая высота полета», «ез аккумуляторной батареи», «имальная дальность полёта» and so on.
The source page prints the full words (e.g. «максимальная взлетная масса», «крейсерская скорость
полета», «рекомендуемая высота полета», «без аккумуляторной батареи»).

Each broken label is rewritten to the wording of the page; the values are not touched. Also one
stray comma is removed from a label in `eng-sh-55-family` («Масса без взрывателя,» → «Масса без
взрывателя»).

No new cards or images.
"""
import argparse
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

VERSION = 469
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'

# фрагмент в начале метки → полное слово
PREFIX = {
    'ксимальная': 'Максимальная',
    'аксимальная': 'Максимальная',
    'мальная': 'Максимальная',
    'имальная': 'Максимальная',
    'симальная': 'Максимальная',
    'нимальная': 'Минимальная',
    'ейсерская': 'Крейсерская',
    'рейсерская': 'Крейсерская',
    'рская': 'Крейсерская',
    'комендуемая': 'Рекомендуемая',
    'ез': 'Без',
    'ьная': 'Максимальная',
}

# отдельные метки, где обрезано не только первое слово
EXACT = {
    'йная скорость с нагрузкой': 'Максимальная скорость с нагрузкой',
    'рская скорость составляет': 'Крейсерская скорость составляет',
}


def fix_label(label):
    parts = label.split(' ', 1)
    head = parts[0]
    rest = parts[1] if len(parts) > 1 else ''
    if label in EXACT:
        return EXACT[label]
    if head in PREFIX:
        new = PREFIX[head]
        return (new + ' ' + rest).strip()
    return label


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    planned = []
    for card in data['cards']:
        for line in card['body'].split('\n'):
            if not line.startswith('| '):
                continue
            cells = [x.strip() for x in line.strip('|').split('|')]
            if len(cells) < 2 or '---' in cells[0] or cells[0] == 'Параметр':
                continue
            fixed = fix_label(cells[0])
            if fixed != cells[0]:
                planned.append((card['id'], cells[0], fixed))
    print('обрезанных меток: %d в %d карточках' % (len(planned), len({p[0] for p in planned})))
    for cid, old, new in planned[:12]:
        print('  %-28s %-34s -> %s' % (cid, old, new))
    sh55 = next((c for c in data['cards'] if c['id'] == 'eng-sh-55-family'), None)
    if sh55 is None:
        raise RuntimeError('нет карточки eng-sh-55-family')
    if '| Масса без взрывателя, |' not in sh55['body']:
        raise RuntimeError('eng-sh-55-family: метка с запятой не найдена')
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    touched = set()
    for card in data['cards']:
        body = card['body']
        if '|' not in body:
            continue
        lines = body.split('\n')
        changed = False
        for i, line in enumerate(lines):
            if not line.startswith('| '):
                continue
            cells = [x.strip() for x in line.strip('|').split('|')]
            if len(cells) < 2 or '---' in cells[0] or cells[0] == 'Параметр':
                continue
            fixed = fix_label(cells[0])
            if fixed != cells[0]:
                cells[0] = fixed
                lines[i] = '| ' + ' | '.join(cells) + ' |'
                changed = True
        if changed:
            card['body'] = '\n'.join(lines)
            card['verifiedAt'] = TODAY
            touched.add(card['id'])
    sh55['body'] = sh55['body'].replace('| Масса без взрывателя, |', '| Масса без взрывателя |')
    sh55['verifiedAt'] = TODAY
    touched.add(sh55['id'])

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (PRODUCTION_DATABASE.parent / 'content-version.txt').write_text(str(VERSION) + NL,
                                                                    encoding='utf-8')
    short = write_short_report(data)
    result = {'labelsFixed': len(planned), 'cardsTouched': len(touched),
              'catalogVersion': VERSION, 'cards': len(data['cards']),
              'images': sum(len(c['images']) for c in data['cards']),
              'shortArticlesLeft': len(short)}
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
