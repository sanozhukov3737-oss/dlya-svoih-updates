#!/usr/bin/env python3
"""Make identical article bodies distinguishable and record the short-article work list (catalog 272).

The quality audit groups cards by identical body text. Three ДЕМЗ hull cards (122, 130 and
152 mm) shared one template that never named the caliber, so nothing in the article told
the three positions apart. The fix uses only data already present in each card — the
caliber from its title — and invents no technical facts.

The short articles reported by the audit are not rewritten here: expanding them requires
the source text, and guessing would break the rule that a card states only what its
sources support. They are written to a report instead.
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 272
SQLITE_PIN = (3, 45, 1)
REPORT = ROOT / 'research/text-quality-272'
CALIBERS = {'demzref-shell-hull-122': '122-мм',
            'demzref-shell-hull-130': '130-мм',
            'demzref-shell-hull-152': '152-мм'}
GENERIC = ('Корпус осколочно-фугасного снаряда из каталога ДЕМЗ. В этой позиции приведён '
           'именно корпус, а не полный артиллерийский выстрел. На странице он входит в '
           'группу изделий отечественных калибров.')
SPECIFIC = ('Корпус {caliber} осколочно-фугасного снаряда из каталога ДЕМЗ. В этой позиции '
            'приведён именно корпус, а не полный артиллерийский выстрел. На странице он '
            'входит в группу изделий отечественных калибров; соседние позиции этой группы '
            'относятся к другим калибрам и оформлены отдельными карточками.')


def main():
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, got {data["contentVersion"]}')
    cards = {card['id']: card for card in data['cards']}
    changed = []
    for card_id, caliber in CALIBERS.items():
        card = cards.get(card_id)
        if card is None:
            raise RuntimeError(f'Missing card: {card_id}')
        if caliber not in card['title']:
            raise RuntimeError(f'Title does not carry the caliber {caliber}: {card_id}')
        if GENERIC in card['body']:
            card['body'] = card['body'].replace(GENERIC, SPECIFIC.format(caliber=caliber), 1)
            changed.append(card_id)
        elif SPECIFIC.format(caliber=caliber) not in card['body']:
            raise RuntimeError(f'Unexpected body, refusing to edit: {card_id}')
    bodies = {}
    duplicates = []
    for card in data['cards']:
        digest = hashlib.sha256(card['body'].encode()).hexdigest()
        if digest in bodies:
            duplicates.append([bodies[digest], card['id']])
        else:
            bodies[digest] = card['id']
    if duplicates:
        raise RuntimeError(f'Articles still share identical bodies: {duplicates}')

    audit = json.loads((ROOT / 'build/audit-271.json').read_text(encoding='utf-8')) \
        if (ROOT / 'build/audit-271.json').is_file() else None
    REPORT.mkdir(parents=True, exist_ok=True)
    short = []
    if audit:
        by_id = {card['id']: card for card in data['cards']}
        for row in audit['shortArticles']:
            card = by_id.get(row['cardId'])
            if card:
                short.append({'cardId': card['id'], 'title': card['title'],
                              'characters': row['characters'],
                              'categoryId': card['categoryId'],
                              'sources': [source['id'] for source in card['sources']]})
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    report = {'bodiesSeparated': changed, 'duplicateBodyGroups': 0,
              'shortArticles': len(short), 'catalogVersion': VERSION}
    (REPORT / 'short-articles.json').write_text(json.dumps({
        'generatedAt': '2026-12-01',
        'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'),
        'cards': short,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    if sqlite3.sqlite_version_info > SQLITE_PIN:
        report['database'] = (f'skipped: SQLite {sqlite3.sqlite_version} is newer than the '
                              '3.45.1 pin; run tools/build_database_wsl.sh')
        print(report['database'], file=sys.stderr)
    else:
        report['build'] = build(PRODUCTION_CATALOG, PRODUCTION_DATABASE)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
