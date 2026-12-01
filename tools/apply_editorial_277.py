#!/usr/bin/env python3
"""Use the catalog's own heading for the opening section (catalog 277).

The five air-munition cards expanded in 276 opened with «Что это». Every other card in
the catalog that has an opening section calls it «Описание» (2636 of 2872), so the new
cards were the only ones using a different word. Renamed here; nothing else changes.
"""
import json
import sqlite3
import sys

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build, ROOT

VERSION = 277
SQLITE_PIN = (3, 45, 1)
SHORT_REPORT = ROOT / 'research/text-quality-272/short-articles.json'
SHORT_LIMIT = 350
OLD, NEW = '## Что это', '## Описание'
# The S-13 card opens with the history of the requirement, and its second heading is a
# different phrase; it is renamed separately rather than by the prefix rule.
EXPLICIT = {'pdf198-school5-s-13': ('## Что это сейчас', '## Описание')}


def main():
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, '
                           f'got {data["contentVersion"]}')
    changed = []
    for card in data['cards']:
        if card['body'].startswith(OLD + '\n'):
            card['body'] = NEW + card['body'][len(OLD):]
            changed.append(card['id'])
            continue
        pair = EXPLICIT.get(card['id'])
        if pair is not None:
            old, new = pair
            if old + '\n' not in card['body']:
                raise RuntimeError(f'{card["id"]}: {old!r} not found')
            card['body'] = card['body'].replace(old + '\n', new + '\n', 1)
            changed.append(card['id'])
            continue
        if OLD in card['body']:
            raise RuntimeError(f'{card["id"]}: heading in an unexpected position')
    if not changed:
        raise RuntimeError('Nothing to rename; the heading may already be changed')
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    short = [{'cardId': card['id'], 'title': card['title'], 'characters': len(card['body']),
              'categoryId': card['categoryId'],
              'sources': [source['id'] for source in card['sources']]}
             for card in data['cards'] if len(card['body']) < SHORT_LIMIT]
    SHORT_REPORT.write_text(json.dumps({
        'generatedAt': '2026-12-01',
        'catalogVersion': VERSION,
        'note': ('Bodies are shorter than the audit threshold. Expanding them needs the '
                 'source text; no content was invented.'),
        'cards': short,
    }, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    report = {'renamed': changed, 'shortArticlesLeft': len(short), 'catalogVersion': VERSION}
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
