#!/usr/bin/env python3
"""Add the missing medical disclaimer and raise the source grade (catalog 271).

Every MEDICINE card cites official first-aid guidance, but the v190 review replaced
prose in place and left no visible statement that no medical editor approved the text.
Without it the reader sees a badge only at the top of the card, not in the article.
"""
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build

VERSION = 271
SQLITE_PIN = (3, 45, 1)
HEADING = '## Источник и ограничения'
ORGANISATIONS = {
    'www.sja.org.uk': 'St John Ambulance',
    'www.resus.org.uk': 'Resuscitation Council UK',
    'www.nhs.uk': 'NHS',
    'www.eastamb.nhs.uk': 'East of England Ambulance Service',
    'www.redcross.org': 'Международного движения Красного Креста',
    'www.cdc.gov': 'CDC',
    'www.who.int': 'ВОЗ',
    'med-magazin.ua': 'медицинского портала med-magazin.ua',
}
# Organisations whose guidance counts as primary or official for a source grade of A.
OFFICIAL = {'www.sja.org.uk', 'www.resus.org.uk', 'www.nhs.uk', 'www.eastamb.nhs.uk',
            'www.cdc.gov', 'www.who.int'}
DISCLAIMER = (
    'Текст составлен по открытым руководствам {orgs}. Заключение медицинского редактора '
    'не получено: материал не считается проверенным медицинским текстом. Он не заменяет '
    'обучение первой помощи, вызов скорой помощи и указания диспетчера. При расхождении '
    'с официальной инструкцией действуйте по инструкции.')


def hosts(card):
    found = []
    for source in card['sources']:
        url = source.get('url') or ''
        if '://' in url:
            host = url.split('/')[2].lower()
            if host not in found:
                found.append(host)
    return found


def main():
    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    if data['contentVersion'] not in (VERSION - 1, VERSION):
        raise RuntimeError(f'Expected catalog {VERSION - 1} or {VERSION}, got {data["contentVersion"]}')
    medical = [card for card in data['cards'] if card['section'] == 'MEDICINE']
    if not medical:
        raise RuntimeError('No MEDICINE cards found')
    changed, graded, skipped = [], [], []
    for card in medical:
        found = hosts(card)
        names = [ORGANISATIONS[host] for host in found if host in ORGANISATIONS]
        if not names:
            skipped.append(card['id'])
            continue
        if HEADING not in card['body']:
            card['body'] = card['body'].rstrip('\n') + '\n\n' + HEADING + '\n\n' + \
                DISCLAIMER.format(orgs=', '.join(names)) + '\n'
            changed.append(card['id'])
        if any(host in OFFICIAL for host in found):
            if card.get('sourceGrade') != 'A':
                card['sourceGrade'] = 'A'
                graded.append(card['id'])
    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n',
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(f'{VERSION}\n', encoding='utf-8')
    report = {'disclaimersAdded': len(changed), 'gradesRaisedToA': len(graded),
              'skipped': skipped, 'catalogVersion': VERSION}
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
