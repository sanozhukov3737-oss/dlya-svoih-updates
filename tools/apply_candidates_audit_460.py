#!/usr/bin/env python3
"""Close the candidate cards that open directories confirm (catalog 460).

Point 2 of the remaining work: review the 55 cards with `contentStatus=candidate` against open
directories (CAT-UXO, JMU CISR Munitions Reference Guide, HALO Land Mines Guide 2005, ICBL-CMC
Landmine Monitor, manufacturer pages). Summary of the check (2026-12-20):

* 37 cards are `atlas-unidentified-*` samples from the ZMops-V atlas — no designation to confirm,
  they stay candidates.
* 3 cards are now confirmed and are closed (candidate → source_only / source-listed):
  - `ordnance-v27-ym-4-iran` — CAT-UXO page «Ym 4 landmine» exists; the card also cites the
    Afghanistan Art.7 report and the Iranian export catalogue MINDEX (page now returns 404, the
    record stays as a past source); Landmine Monitor mentions YM-IV in the Iran export booklet.
  - `ordnance-v27-km14-respublika-koreya` — Koryo Pyrotechnics product page is live
    (연습비금속대인지뢰 KM14 — practice non-metal AP mine KM14).
  - `ordnance-v27-km16-respublika-koreya` — Koryo Pyrotechnics page is live (연습대인지뢰 KM16)
    and the USMC photo of the ROK KM16 practice mine (KMEP 24.2, Aug 2024, MarForPac) is cited.
* The other 15 stay candidates on purpose:
  - `generic-designation` (5): Vietnam 100/150/200-mm AT mines, Model 1948 AP, MIN grenade-shaped —
    CISR rows exist and are quoted in the cards, but no national index exists;
  - `designation-conflict` (4): PMB-1/2/3 (FM 3-34.2 lists PMB-1..3, FM 20-32 lists PMA-1..3; HALO
    2005 has no PMB), ALCM-82/ALCM-83 (CISR heading ALCM-82 with ALCM-83 text);
  - `disputed-origin` (2): Z-001M, ПМН-Э — Landmine Monitor (Armenia, 21.11.2025) still calls the
    origin unresolved (`many questions remain`), so the warning badge stays;
  - `candidate-review` (1): МОН-500 — only a mention in FM 3-34.2 table B-5 next to МОН-100/200;
  - `source-confirmed-candidate` (3): УДМ-3, ПРМ-2М, КРАБ-М — only a name in the industry list of
    «Оборонпром», no own record elsewhere.
"""
import argparse
import json
import sqlite3
import sys
from pathlib import Path

from build_catalog import PRODUCTION_CATALOG, PRODUCTION_DATABASE, ASSETS, build  # noqa: F401
from apply_historical_mines_304 import NL, write_short_report

ROOT = Path(__file__).resolve().parents[1]
VERSION = 460
SQLITE_PIN = (3, 45, 1)
TODAY = '2026-12-20'

CLOSE = {
    'ordnance-v27-ym-4-iran',
    'ordnance-v27-km14-respublika-koreya',
    'ordnance-v27-km16-respublika-koreya',
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()

    data = json.loads(PRODUCTION_CATALOG.read_text(encoding='utf-8'))
    cards = {c['id']: c for c in data['cards']}
    changed = []
    for card_id in sorted(CLOSE):
        card = cards[card_id]
        if card.get('contentStatus') != 'candidate':
            raise RuntimeError(f'{card_id}: ожидался contentStatus=candidate, сейчас '
                               f'{card.get("contentStatus")}')
        changed.append(card)
        if args.apply:
            card['contentStatus'] = 'source_only'
            card['modelStatus'] = 'source-listed'
            card['tags'] = [('source-listed' if tag == 'candidate-review' else tag)
                            for tag in card.get('tags', [])]
            if 'source-listed' not in card['tags']:
                card['tags'].append('source-listed')
            card['verifiedAt'] = TODAY
        print('закрывается:', card_id, '|', card['title'])

    left = [c for c in data['cards'] if c.get('contentStatus') == 'candidate'
            and c['id'] not in (CLOSE if args.apply else set())]
    print('кандидатов остаётся:', len(left))
    if not args.apply:
        print(NL + 'сухой прогон: каталог не изменён')
        return 0

    data['contentVersion'] = data['catalogVersion'] = VERSION
    PRODUCTION_CATALOG.write_text(json.dumps(data, ensure_ascii=False, indent=2) + NL,
                                  encoding='utf-8')
    (ASSETS / 'database/content-version.txt').write_text(str(VERSION) + NL, encoding='utf-8')
    short = write_short_report(data)
    result = {'closed': len(changed), 'catalogVersion': VERSION, 'cards': len(data['cards']),
              'candidatesLeft': len(left), 'shortArticlesLeft': len(short)}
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
